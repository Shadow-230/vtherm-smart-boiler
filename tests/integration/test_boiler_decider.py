"""W61.8 (``plan-w61-enough-flow.md``, "Smart Boiler as Versatile Thermostat's decider", R21 to
R26, facts 11 to 13a, 24 and 25): the plugin as the decider VT asks before its boiler's command.

Written from the plan and ``vtherm_api`` 0.15.0's own contract, not from the code: a stand-in for
VT's side on the package's own ``VThermAPI`` (VT 13.0.2 asks no decider; the real one is tested
in the last part and must be seen to refuse). The stand-in's central boiler asks the decider
after the request returns, as VT 14 does, or inside the call (a variant); it can also be not
configured, or not there (not supported).

What goes through a control step — ``decider.follow`` called after each step, the reasons, the
sensor — is a later test file's. Here ``follow`` is called directly.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryDisabler,
    ConfigEntryState,
)
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from pytest_homeassistant.common import (
    MockConfigEntry,
    MockModule,
    mock_integration,
    mock_platform,
)
from vtherm_api import (
    CentralBoilerDeciderAlreadyRegisteredError,
    CentralBoilerDeciderNotConfiguredError,
    CentralBoilerDeciderNotSupportedError,
    CentralBoilerDecisionRequest,
)
from vtherm_api.const import VTHERM_API_NAME
from vtherm_api.vtherm_api import VThermAPI

from custom_components.vtherm_smart_boiler.boiler_decider import (
    BoilerDecider,
    DeciderState,
    vt_asks_decider,
)
from custom_components.vtherm_smart_boiler.const import DOMAIN, VT_DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .conftest import requires_vendor
from .test_control import Rig, add_current_entry, options, rig, set_up  # noqa: F401
from .valve_hook_bed import vt_asks_a_boiler_decider

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

LOGGER = "custom_components.vtherm_smart_boiler.boiler_decider"
NOW = 1_000_000.0
ZBD = "vtherm_zone_boiler_demand"
ZBD_FIRST_NAME = "vtherm_fine_grained_demand"
ZBD_DOMAINS = [ZBD, ZBD_FIRST_NAME]


# --- VT's side, as vtherm_api 0.15.0 describes it ---------------------------------------------


class Core:
    """VT 14's central boiler: what ``vtherm_api`` calls the runtime. It decides after a request
    returns to the loop, never inside the call — ``inside`` makes it decide at once in a request
    the plugin made with a decider registered (the registration's own is always after). Asked from
    inside the decider's answer, it refuses with ``RuntimeError``, as the contract says."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: VtApi,
        *,
        configured: bool = True,
        inside: bool = False,
        threshold: bool = True,
    ) -> None:
        self.hass = hass
        self.api = api
        self.configured = configured
        self.inside = inside
        self.threshold = threshold  # what VT's own thresholds say
        self.requests = 0
        self.decisions = 0
        self.answers: list[Any] = []  # what the decider said, one for each question
        self.heat: bool = threshold  # what VT's boiler does now
        self.refused_in_answer = 0
        self._in_answer = False

    @property
    def is_configured(self) -> bool:
        return self.configured

    def request_decision(self) -> None:
        if self._in_answer:
            self.refused_in_answer += 1
            raise RuntimeError("asked from inside the decider's answer")
        self.requests += 1
        if self.inside and self.api.get_central_boiler_decider() is not None:
            self.decide()
        else:
            self.hass.loop.call_soon(self.decide)

    def decide(self) -> None:
        self.decisions += 1
        decider = self.api.get_central_boiler_decider()
        answer: Any = None
        if decider is not None:
            request = CentralBoilerDecisionRequest(threshold_decision=self.threshold, is_on=None)
            self._in_answer = True
            try:
                answer = decider.decide_central_boiler(request)
            except Exception:  # the contract: the thresholds decide
                answer = None
            finally:
                self._in_answer = False
            self.answers.append(answer)
        self.heat = answer if isinstance(answer, bool) else self.threshold

    def set_threshold(self, value: bool) -> None:
        """VT's counts changed: it asks the decider again, by itself."""
        self.threshold = value
        self.request_decision()

    def set_configured(self, value: bool) -> None:
        """Its central boiler gets its commands (or loses them); once it can, it decides."""
        self.configured = value
        if value:
            self.request_decision()


class VtApi(VThermAPI):
    """The package's API with a core behind it, and faults to make on demand."""

    def __init__(self) -> None:
        super().__init__()
        self.core: Core | None = None
        self.plugin_requests = 0  # the plugin's own ``request_central_boiler_decision`` calls
        self.request_error: Exception | None = None
        self.register_error: Exception | None = None
        self.remove_error: Exception | None = None
        self.holder_hidden = 0  # the next reads of the holder find nothing (a race)

    def _get_central_boiler_runtime(self) -> Core | None:  # type: ignore[override]
        return self.core

    def request_central_boiler_decision(self) -> None:
        self.plugin_requests += 1
        if self.request_error is not None:
            raise self.request_error
        super().request_central_boiler_decision()

    def register_central_boiler_decider(self, decider: Any) -> Any:
        if self.register_error is not None:
            raise self.register_error
        remove = super().register_central_boiler_decider(decider)

        def remove_it() -> None:
            if self.remove_error is not None:
                raise self.remove_error
            remove()

        return remove_it

    def get_central_boiler_decider(self) -> Any:
        if self.holder_hidden > 0:
            self.holder_hidden -= 1
            return None
        return super().get_central_boiler_decider()


class OldApi:
    """``vtherm_api`` before the decider: nothing of it (but the registries the package's own
    reset empties)."""

    def __init__(self) -> None:
        self._prop_algorithm_registry: dict[str, Any] = {}
        self._feature_manager_registry: dict[str, Any] = {}
        self._ui_plugin_registry: dict[str, Any] = {}

    def get_feature_manager_factories(self) -> list[Any]:
        return []


def install_vt(
    hass: HomeAssistant, *, core: bool = True, api: Any = None, **core_options: Any
) -> Any:
    """VT loaded, with its API where the plugin finds it (``hass.data`` under VT's domain and
    ``vtherm_api``'s own name), and a central boiler behind it."""
    hass.config.components.add(VT_DOMAIN)
    found = VtApi() if api is None else api
    if core and isinstance(found, VtApi):
        found.core = Core(hass, found, **core_options)
    hass.data[VT_DOMAIN] = {VTHERM_API_NAME: found}
    VThermAPI.get_vtherm_api(hass)  # the package's own, which now holds the Home Assistant
    return found


def vt_reloads(hass: HomeAssistant, **core_options: Any) -> VtApi:
    """VT made a new API and a new central boiler, as after its reload."""
    fresh = VtApi()
    fresh.core = Core(hass, fresh, **core_options)
    hass.data[VT_DOMAIN][VTHERM_API_NAME] = fresh
    return fresh


def other_decider(module: str = "custom_components.another_plugin.decider") -> Any:
    """A decider of another plugin: named by its module, as VT's own log names it."""
    return type(
        "Decider",
        (),
        {"__module__": module, "decide_central_boiler": lambda self, request: None},
    )()


def zbd_decider(domain: str = ZBD) -> Any:
    return other_decider(f"custom_components.{domain}.decider")


class ZbdFlow(config_entries.ConfigFlow):
    """What Home Assistant needs of an integration to keep an entry of it."""

    VERSION = 1


@pytest.fixture(autouse=True)
def fresh_api():
    yield
    VThermAPI.reset_vtherm_api()
    for domain in ZBD_DOMAINS:  # a flow handler a test made
        config_entries.HANDLERS.pop(domain, None)


@pytest.fixture
def vt(hass: HomeAssistant) -> VtApi:
    return install_vt(hass)


@pytest.fixture(params=["after", "inside"])
def any_vt(hass: HomeAssistant, request: pytest.FixtureRequest) -> VtApi:
    """VT asking the decider after the request returns, and inside the call."""
    return install_vt(hass, inside=request.param == "inside")


def make(
    hass: HomeAssistant, *, wanted: bool = True, vt_heat: Callable[[], bool | None] | None = None
) -> BoilerDecider:
    return BoilerDecider(hass, wanted=wanted, vt_heat=vt_heat or (lambda: None))


def asked(threshold: Any = True) -> Any:
    return CentralBoilerDecisionRequest(threshold_decision=threshold, is_on=None)


async def settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done()


def said(caplog: pytest.LogCaptureFixture, level: int = logging.INFO) -> list[str]:
    """The decider's own log lines of exactly this level."""
    return [r.getMessage() for r in caplog.records if r.name == LOGGER and r.levelno == level]


def warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == LOGGER and r.levelno >= 30]


class Zbd:
    """Zone Boiler Demand as a loadable integration: its setup registers its decider at its end
    (fact 25) and notes who held the place when it began; its unload removes it."""

    def __init__(self, hass: HomeAssistant, domain: str = ZBD, *, fails: bool = False) -> None:
        self.hass = hass
        self.domain = domain
        self.fails = fails
        self.places: list[Any] = []  # the holder of the place as each setup found it
        self.decider = zbd_decider(domain)
        self.remove: Callable[[], None] | None = None
        mock_integration(
            hass,
            MockModule(
                domain, async_setup_entry=self._setup_entry, async_unload_entry=self._unload_entry
            ),
        )
        mock_platform(hass, f"{domain}.config_flow", None)
        config_entries.HANDLERS[domain] = ZbdFlow

    async def _setup_entry(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        api = VThermAPI.get_vtherm_api(hass)
        self.places.append(api.get_central_boiler_decider())
        if self.fails:
            raise RuntimeError("Zone Boiler Demand cannot be set up")
        self.remove = api.register_central_boiler_decider(self.decider)

    async def _unload_entry(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        if self.remove is not None:
            self.remove()
            self.remove = None

    def entry(self, **changes: Any) -> MockConfigEntry:
        return MockConfigEntry(domain=self.domain, title="Zone Boiler Demand", **changes)


# --- Registration (R21) ------------------------------------------------------------------------


async def test_it_takes_the_free_place_and_vt_asks_it_at_once(hass: HomeAssistant, vt: VtApi):
    """R21: registered at ``start``; VT decides at the registration by itself, and asks with its
    thresholds' answer, which is then kept (R18). The plugin makes no request of its own."""
    decider = make(hass)
    assert decider.state is DeciderState.OFF
    assert decider.would_call is None  # VT has asked nothing yet
    decider.start()
    assert vt.get_central_boiler_decider() is decider
    assert decider.state is DeciderState.US
    await settle(hass)
    assert vt.core is not None
    assert vt.core.answers == [None]  # nothing held: VT's thresholds decide
    assert decider.would_call is True
    assert vt.plugin_requests == 0


async def test_start_returns_what_takes_it_away(hass: HomeAssistant, vt: VtApi):
    """The returned callable goes into ``entry.async_on_unload``: it removes the registration."""
    decider = make(hass)
    take_away = decider.start()
    assert vt.get_central_boiler_decider() is decider
    take_away()
    assert vt.get_central_boiler_decider() is None
    assert decider.state is DeciderState.OFF


async def test_not_wanted_registers_nothing_and_follows_nothing(hass: HomeAssistant, vt: VtApi):
    """Control off, or neither the guard nor the cut-off on: no place taken, no listener, no
    answer but ``None``, no request — whatever control tells."""
    decider = make(hass, wanted=False)
    decider.start()
    decider.follow(True, NOW)
    await settle(hass)
    assert vt.get_central_boiler_decider() is None
    assert decider.state is DeciderState.OFF
    assert decider.decide_central_boiler(asked()) is None
    assert vt.core is not None
    assert (vt.core.requests, vt.plugin_requests) == (0, 0)
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.REMOVED, MockConfigEntry(domain=ZBD)
    )
    assert vt.get_central_boiler_decider() is None


async def test_started_twice_registers_once(hass: HomeAssistant, vt: VtApi):
    decider = make(hass)
    decider.start()
    decider.start()
    await settle(hass)
    assert vt.get_central_boiler_decider() is decider
    assert vt.core is not None
    assert vt.core.requests == 1


async def test_a_hold_told_before_the_start_is_kept_for_vts_first_question(
    hass: HomeAssistant, vt: VtApi
):
    """Before ``start`` ``follow`` only remembers: nothing is registered or requested; the
    registration then finds VT's first question answered ``False``."""
    decider = make(hass)
    decider.follow(True, NOW)
    assert vt.get_central_boiler_decider() is None
    assert vt.plugin_requests == 0
    decider.start()
    await settle(hass)
    assert vt.core is not None
    assert vt.core.answers == [False]
    assert vt.core.heat is False
    assert vt.plugin_requests == 0


async def test_without_vt_it_waits_creates_no_bare_api_and_registers_when_vt_comes(
    hass: HomeAssistant,
):
    """VT not loaded: the plugin calls ``get_vtherm_api`` only once VT's instance exists, so it
    leaves none behind. VT then comes, and the next step registers, with the hold in force."""
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    assert decider.state is DeciderState.WAITING
    assert hass.data.get(VT_DOMAIN) is None
    assert decider.would_call is None
    api = install_vt(hass)
    decider.follow(True, NOW)
    assert api.get_central_boiler_decider() is decider
    await settle(hass)
    assert api.core is not None
    assert api.core.answers == [False]


async def test_vt_loaded_without_its_api_or_the_api_without_vt_loaded_is_waiting(
    hass: HomeAssistant,
):
    """Each half alone is no VT: the component loaded and no API stored (none is made); an API
    stored and the component not loaded."""
    hass.config.components.add(VT_DOMAIN)
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.WAITING
    assert hass.data.get(VT_DOMAIN) is None
    hass.config.components.remove(VT_DOMAIN)
    hass.data[VT_DOMAIN] = {VTHERM_API_NAME: VtApi()}
    decider.follow(None, NOW)
    assert decider.state is DeciderState.WAITING
    api = hass.data[VT_DOMAIN][VTHERM_API_NAME]
    assert api.get_central_boiler_decider() is None


async def test_a_vt_that_asks_no_decider_is_told_nothing_and_logged_once(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
):
    """VT 13 and older: registration is refused as not supported. No decider, no error, one line
    in the log however many steps follow; the plugin's helper is the answer to R18."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    api = install_vt(hass, core=False)
    helper: list[bool | None] = [True]
    decider = make(hass, vt_heat=lambda: helper[0])
    decider.start()
    assert decider.state is DeciderState.NOT_SUPPORTED
    for held in (True, None, False, True, True):
        decider.follow(held, NOW)
    assert api.get_central_boiler_decider() is None
    assert api.plugin_requests == 0
    assert len(said(caplog)) == 1
    assert warned(caplog) == []
    assert decider.would_call is True
    helper[0] = False
    assert decider.would_call is False
    helper[0] = None
    assert decider.would_call is None


@pytest.mark.parametrize("stand_in", ["no methods", "not callable", "one method only"])
async def test_an_older_vtherm_api_without_the_methods_is_not_supported(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, stand_in: str
):
    """``vtherm_api`` before 0.15: found by the missing methods, never by import. No error."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    api = OldApi()
    if stand_in == "not callable":
        api.register_central_boiler_decider = 5  # type: ignore[attr-defined]
        api.get_central_boiler_decider = "x"  # type: ignore[attr-defined]
    elif stand_in == "one method only":
        api.get_central_boiler_decider = lambda: None  # type: ignore[attr-defined]
    install_vt(hass, api=api)
    decider = make(hass, vt_heat=lambda: True)
    decider.start()
    decider.follow(True, NOW)
    assert decider.state is DeciderState.NOT_SUPPORTED
    assert decider.would_call is True
    assert len(said(caplog)) == 1
    assert warned(caplog) == []


async def test_vt_reachable_but_not_configured_still_registers_and_is_asked_when_it_can(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
):
    """The central boiler has no commands, or its configuration is reloading: registration is
    accepted, the plugin's own request is refused as "not configured" and caught (R24), and VT
    asks by itself once it can — with the answer already in place."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    api = install_vt(hass, configured=False)
    assert api.core is not None
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.US
    decider.follow(True, NOW)
    assert api.plugin_requests == 1  # tried once, refused
    decider.follow(True, NOW)
    decider.follow(True, NOW)
    assert api.plugin_requests == 1  # not tried again: VT asks by itself
    assert api.core.answers == []
    assert warned(caplog) == []
    api.core.set_configured(True)
    await settle(hass)
    assert api.core.answers == [False]
    assert api.core.heat is False


async def test_the_core_gone_after_registering_is_refused_as_not_supported_and_caught(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    decider = make(hass)
    decider.start()
    await settle(hass)
    vt.core = None  # asks nobody now
    decider.follow(True, NOW)
    assert vt.plugin_requests == 1
    assert warned(caplog) == []
    assert decider.decide_central_boiler(asked()) is False  # memory, for when VT asks again


async def test_an_unexpected_error_in_the_registration_is_caught_warned_once_and_tried_again(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    """Never into VT, never into control: ``WAITING``, one warning then debug lines, and the next
    step registers once the fault is gone."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    vt.register_error = RuntimeError("boom")
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.WAITING
    decider.follow(True, NOW)
    decider.follow(True, NOW)
    assert len(warned(caplog)) == 1
    assert vt.get_central_boiler_decider() is None
    vt.register_error = None
    decider.follow(True, NOW)
    assert decider.state is DeciderState.US
    assert vt.get_central_boiler_decider() is decider
    await settle(hass)
    assert vt.core is not None
    assert vt.core.answers == [False]


async def test_a_registration_refused_as_not_supported_after_the_place_looked_free(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    vt.register_error = CentralBoilerDeciderNotSupportedError("no")
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    assert decider.state is DeciderState.NOT_SUPPORTED
    assert len(said(caplog)) == 1
    assert warned(caplog) == []


async def test_a_race_for_the_place_keeps_the_other_and_names_it(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    """The place looked free and was taken before the registration: VT refuses ("already
    registered"), the other stays, the plugin names it once and asks nothing."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    other = other_decider()
    vt.register_central_boiler_decider(other)
    vt.holder_hidden = 1
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.OTHER
    assert vt.get_central_boiler_decider() is other
    assert len(said(caplog)) == 1
    assert "another_plugin" in said(caplog)[0]
    assert warned(caplog) == []


# --- The answer (R22, R23) --------------------------------------------------------------------


async def test_the_answer_is_false_only_while_the_plugin_holds(hass: HomeAssistant, vt: VtApi):
    """R22: ``False`` where heating is held, else ``None``; ``None`` before any step and where
    control does not know."""
    decider = make(hass)
    decider.start()
    assert decider.decide_central_boiler(asked()) is None  # before the first step
    for held, expected in (
        (None, None),
        (True, False),
        (True, False),
        (False, None),
        (True, False),
        (None, None),  # a failed step: VT's thresholds decide
        (True, False),
        (False, None),
    ):
        decider.follow(held, NOW)
        assert decider.decide_central_boiler(asked()) is expected, held


REQUESTS: dict[str, Callable[[], Any]] = {
    "true": lambda: asked(True),
    "false": lambda: asked(False),
    "none": lambda: asked(None),
    "a number": lambda: asked(1),
    "text": lambda: asked("yes"),
    "nan": lambda: asked(math.nan),
    "an empty object": lambda: object(),
    "nothing": lambda: None,
    "a wrong attribute": lambda: SimpleNamespace(threshold=True),
    "a property that raises": lambda: type(
        "Bad", (), {"threshold_decision": property(lambda self: 1 / 0)}
    )(),
}


@pytest.mark.parametrize("request_kind", REQUESTS)
@pytest.mark.parametrize("held", [True, False, None])
@pytest.mark.parametrize(
    "state",
    [
        "fresh",
        "started",
        "stopped",
        "not wanted",
        "us",
        "zone boiler demand",
        "other",
        "not supported",
        "waiting",
        "not configured",
    ],
)
async def test_the_answer_is_never_true_and_never_raises_from_any_state(
    hass: HomeAssistant, state: str, held: bool | None, request_kind: str
):
    """R23: VT obeys ``True`` even in "Stopped". From every state, with any held or unknown, and
    an odd request — wrong type, missing attribute, one that raises, none at all — the answer is
    ``False`` or ``None``, the memory is never filled from nonsense, and nothing is raised."""
    if state == "waiting":
        decider = make(hass)
    elif state == "not supported":
        install_vt(hass, core=False)
        decider = make(hass)
    elif state == "zone boiler demand":
        install_vt(hass)
        MockConfigEntry(domain=ZBD).add_to_hass(hass)
        decider = make(hass)
    elif state == "other":
        api = install_vt(hass)
        api.register_central_boiler_decider(other_decider())
        decider = make(hass)
    elif state == "not configured":
        install_vt(hass, configured=False)
        decider = make(hass)
    else:
        install_vt(hass)
        decider = make(hass, wanted=state != "not wanted")
    if state != "fresh":
        decider.start()
    decider.follow(held, NOW)
    if state == "stopped":
        decider.stop()
    for _ in range(2):
        answer = decider.decide_central_boiler(REQUESTS[request_kind]())
        assert answer is not True
        assert answer in (False, None)
    if state in ("stopped", "not wanted") or held is not True:
        assert answer is None
    elif state in ("fresh", "started", "us", "not configured"):
        assert answer is False  # a hold is kept from the moment it is told
    assert decider.would_call in (True, False, None)


async def test_a_held_state_that_is_not_a_yes_is_no_hold(hass: HomeAssistant, vt: VtApi):
    """Only ``True`` holds: anything else control might hand over by mistake is a "not known"."""
    decider = make(hass)
    decider.start()
    for odd in (1, "on", "True", 0.5, [True], object()):
        decider.follow(odd, NOW)  # type: ignore[arg-type]
        assert decider.decide_central_boiler(asked()) is None, odd


async def test_follow_never_raises_on_an_odd_time(hass: HomeAssistant, vt: VtApi):
    decider = make(hass)
    decider.start()
    for now in (math.nan, math.inf, -1.0, 0.0):
        decider.follow(True, now)
        decider.follow(False, now)
    decider.follow(True, None)  # type: ignore[arg-type]


async def test_a_decision_asks_vt_nothing_and_keeps_only_what_its_thresholds_said(
    hass: HomeAssistant, vt: VtApi
):
    """``vtherm_api``'s contract: the decider answers from memory, never requests a decision (VT
    would refuse it from inside the answer, or queue an endless chain)."""
    decider = make(hass)
    decider.start()
    await settle(hass)
    assert vt.core is not None
    decider.follow(True, NOW)
    requests = vt.core.requests
    for threshold in (True, False, True) * 20:
        vt.core.threshold = threshold
        vt.core.decide()
    assert vt.core.refused_in_answer == 0
    assert vt.core.requests == requests
    assert vt.plugin_requests == 1  # the one of the change to "held"
    assert decider.would_call is True


# --- Asked anew (R24) -------------------------------------------------------------------------


async def test_vt_is_asked_anew_exactly_when_the_answer_changes(hass: HomeAssistant, any_vt: VtApi):
    """R24, in both orders of VT's deciding: a request for each change of the answer (held or
    not), none for a repeat, none for the unknown that leaves the answer as it was; and the
    answer is in place when VT asks (inside the call it sees the new one at once)."""
    decider = make(hass)
    decider.start()
    await settle(hass)
    core = any_vt.core
    assert core is not None
    base = len(core.answers)
    steps = (
        (True, 1, False),  # changed: the answer is now "no"
        (True, 0, False),
        (True, 0, False),
        (False, 1, None),  # changed back
        (False, 0, None),
        (None, 0, None),  # not known: the answer was None already
        (True, 1, False),
        (None, 1, None),  # a failed step ends the "no"
        (None, 0, None),
    )
    for held, new_requests, expected in steps:
        before = any_vt.plugin_requests
        decider.follow(held, NOW)
        assert any_vt.plugin_requests - before == new_requests, (held, expected)
        await settle(hass)
        if new_requests:
            assert core.answers[-1] is expected
            assert core.heat is (expected if expected is not None else core.threshold)
    assert len(core.answers) - base == 4
    assert core.refused_in_answer == 0


async def test_no_loop_many_steps_make_as_many_requests_as_changes(
    hass: HomeAssistant, any_vt: VtApi
):
    decider = make(hass)
    decider.start()
    await settle(hass)
    core = any_vt.core
    assert core is not None
    for index in range(100):
        decider.follow(index % 2 == 0, NOW + index)
        decider.follow(index % 2 == 0, NOW + index)
    await settle(hass)
    assert any_vt.plugin_requests == 100
    assert core.decisions <= 1 + 100
    assert core.refused_in_answer == 0


async def test_an_unexpected_error_in_the_request_is_caught_and_tried_again_at_each_step(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    """Not a refusal (those are known and wait for VT): anything else leaves the request owed, so
    the next step asks again — and again — until it goes through; the warning is given once."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    decider = make(hass)
    decider.start()
    await settle(hass)
    vt.request_error = RuntimeError("from another thread")
    decider.follow(True, NOW)
    decider.follow(True, NOW)
    decider.follow(True, NOW)
    assert vt.plugin_requests == 3
    assert len(warned(caplog)) == 1
    vt.request_error = None
    decider.follow(True, NOW)
    assert vt.plugin_requests == 4
    await settle(hass)
    assert vt.core is not None
    assert vt.core.answers[-1] is False
    decider.follow(True, NOW)
    assert vt.plugin_requests == 4  # done: no more


async def test_it_registers_again_with_a_hold_and_asks_nothing_more(hass: HomeAssistant, vt: VtApi):
    """After a registration VT decides by itself: a hold already in force is in its first
    question, and the plugin makes no request of its own for it."""
    decider = make(hass)
    decider.start()
    await settle(hass)
    decider.follow(True, NOW)
    await settle(hass)
    vt._central_boiler_decider = None  # lost: as VT's own reset leaves it
    assert vt.core is not None
    before = vt.plugin_requests
    decider.follow(True, NOW)
    await settle(hass)
    assert vt.get_central_boiler_decider() is decider
    assert vt.plugin_requests == before
    assert vt.core.answers[-1] is False


# --- The place kept, lost, taken by another (R21, the table) -----------------------------------


async def test_another_plugin_in_the_place_first_is_kept_and_named_once(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    """Another decider there: refused, kept, tried again when nobody is registered. No request, no
    registration, no answer needed; one line naming the plugin, however many steps."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    other = other_decider()
    vt.register_central_boiler_decider(other)
    decider = make(hass, vt_heat=lambda: True)
    decider.start()
    for held in (True, False, True, None):
        decider.follow(held, NOW)
    assert decider.state is DeciderState.OTHER
    assert vt.get_central_boiler_decider() is other
    assert vt.plugin_requests == 0
    assert decider.would_call is None  # not known: VT's helper and the rooms decide there
    assert len(said(caplog)) == 1
    assert "custom_components.another_plugin.decider.Decider" in said(caplog)[0]


async def test_it_registers_once_the_other_plugin_has_gone_and_the_first_question_has_the_hold(
    hass: HomeAssistant, vt: VtApi
):
    other = other_decider()
    remove_other = vt.register_central_boiler_decider(other)
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    remove_other()
    assert decider.state is DeciderState.OTHER  # it looks at the next step
    decider.follow(True, NOW)
    assert decider.state is DeciderState.US
    assert vt.get_central_boiler_decider() is decider
    await settle(hass)
    assert vt.core is not None
    assert vt.core.answers[-1] is False


async def test_another_plugin_that_comes_later_is_refused_and_the_plugin_stays(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    with pytest.raises(CentralBoilerDeciderAlreadyRegisteredError):
        vt.register_central_boiler_decider(other_decider())
    decider.follow(True, NOW)
    assert vt.get_central_boiler_decider() is decider
    assert decider.state is DeciderState.US


async def test_another_plugin_in_the_place_after_a_reset_is_found_at_the_next_step(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    """VT's reset cleared the registration and another plugin took the place: the plugin does not
    remove what is not its own, names the other once, would_call is unknown."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    decider = make(hass)
    decider.start()
    await settle(hass)
    assert decider.would_call is True
    other = other_decider()
    vt._central_boiler_decider = other
    decider.follow(True, NOW)
    assert decider.state is DeciderState.OTHER
    assert vt.get_central_boiler_decider() is other
    assert decider.would_call is None
    decider.follow(False, NOW)
    assert vt.get_central_boiler_decider() is other
    assert len([line for line in said(caplog) if "Another plugin" in line]) == 1


async def test_the_registration_lost_without_another_is_made_again(hass: HomeAssistant, vt: VtApi):
    decider = make(hass)
    decider.start()
    vt._central_boiler_decider = None
    assert decider.state is DeciderState.US  # it looks at the next step only
    decider.follow(None, NOW)
    assert vt.get_central_boiler_decider() is decider
    assert decider.state is DeciderState.US


async def test_vt_reloading_makes_a_new_api_during_a_hold_and_the_plugin_follows(
    hass: HomeAssistant, vt: VtApi
):
    """VT's reload leaves a new API object: the old registration is worth nothing and is taken
    away; the new one gets it, and its first question — VT decides by itself at the registration
    — has the hold."""
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    await settle(hass)
    fresh = vt_reloads(hass)
    decider.follow(True, NOW)
    assert fresh.get_central_boiler_decider() is decider
    assert vt.get_central_boiler_decider() is None
    await settle(hass)
    assert fresh.core is not None
    assert fresh.core.answers == [False]
    assert fresh.core.heat is False
    assert fresh.plugin_requests == 0
    decider.follow(False, NOW)  # and it follows the new one from here
    await settle(hass)
    assert fresh.core.answers[-1] is None


async def test_a_new_api_with_another_plugin_already_registered_leaves_the_place_to_it(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    fresh = vt_reloads(hass)
    other = other_decider()
    fresh.register_central_boiler_decider(other)
    decider.follow(True, NOW)
    assert fresh.get_central_boiler_decider() is other
    assert decider.state is DeciderState.OTHER
    assert decider.would_call is None


async def test_vt_gone_during_a_reload_is_waiting_and_the_hold_is_remembered(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    hass.config.components.remove(VT_DOMAIN)
    hass.data.pop(VT_DOMAIN)
    decider.follow(True, NOW)  # nothing to ask, nothing raised
    assert decider.state is DeciderState.WAITING
    assert decider.would_call is None
    fresh = install_vt(hass)
    decider.follow(True, NOW)
    assert fresh.get_central_boiler_decider() is decider
    await settle(hass)
    assert fresh.core is not None
    assert fresh.core.answers == [False]


# --- R18: whether VT would call ----------------------------------------------------------------


async def test_would_call_is_what_vts_thresholds_said_at_its_last_question(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass, vt_heat=lambda: None)
    decider.start()
    assert decider.would_call is None  # asked nothing yet
    await settle(hass)
    assert decider.would_call is True
    assert vt.core is not None
    vt.core.set_threshold(False)
    assert decider.would_call is True  # VT has not asked yet
    await settle(hass)
    assert decider.would_call is False
    decider.follow(True, NOW)  # a hold changes what VT is told, not what its thresholds say
    await settle(hass)
    assert decider.would_call is False
    vt.core.set_threshold(True)
    await settle(hass)
    assert decider.would_call is True


@pytest.mark.parametrize("odd", [1, 0, "yes", None, math.nan])
async def test_would_call_is_not_known_from_a_threshold_that_is_no_bool(
    hass: HomeAssistant, vt: VtApi, odd: Any
):
    decider = make(hass)
    decider.start()
    decider.decide_central_boiler(asked(True))
    assert decider.would_call is True
    decider.decide_central_boiler(asked(odd))
    assert decider.would_call is None


async def test_would_call_is_not_known_beside_zbd_another_plugin_and_before_the_first_look(
    hass: HomeAssistant, vt: VtApi
):
    """Where SB is not the decider its helper does not stand for VT's thresholds (it may be off
    by SB's own "no" or ZBD's): only a VT that asks nobody gives its helper."""
    never_used = make(hass, vt_heat=lambda: True)
    assert never_used.would_call is None
    vt.register_central_boiler_decider(other_decider())
    other = make(hass, vt_heat=lambda: True)
    other.start()
    assert other.state is DeciderState.OTHER
    assert other.would_call is None
    vt._central_boiler_decider = None
    MockConfigEntry(domain=ZBD).add_to_hass(hass)
    beside_zbd = make(hass, vt_heat=lambda: True)
    beside_zbd.start()
    assert beside_zbd.state is DeciderState.ZONE_BOILER_DEMAND
    assert beside_zbd.would_call is None


async def test_would_call_is_cleared_when_the_place_is_lost_or_the_plugin_stops(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    await settle(hass)
    assert decider.would_call is True
    decider.stop()
    assert decider.would_call is None
    again = make(hass)
    again.start()
    await settle(hass)
    assert again.would_call is True
    vt._central_boiler_decider = other_decider()
    again.follow(None, NOW)
    assert again.would_call is None


async def test_would_call_after_a_new_api_waits_for_vts_question_there(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    await settle(hass)
    assert decider.would_call is True
    vt_reloads(hass, threshold=False)
    decider.follow(None, NOW)
    assert decider.would_call is None  # cleared with the old registration
    await settle(hass)
    assert decider.would_call is False


async def test_would_call_in_a_vt_without_a_decider_reads_its_helper_and_never_raises(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
):
    """Each value of the helper as control reads it: on, off, not known; one that raises is
    "not known", warned once."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    install_vt(hass, core=False)
    seen: list[Any] = [True, False, None, RuntimeError("no state"), RuntimeError("again")]

    def helper() -> bool | None:
        value = seen.pop(0)
        if isinstance(value, Exception):
            raise value
        return value

    decider = make(hass, vt_heat=helper)
    decider.start()
    assert [decider.would_call for _ in range(5)] == [True, False, None, None, None]
    assert len(warned(caplog)) == 1


# --- The log (once) ----------------------------------------------------------------------------


async def test_each_state_is_logged_once_in_a_run_not_at_every_step(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.INFO, logger=LOGGER)
    decider = make(hass)
    decider.start()
    first = other_decider("custom_components.first.decider")
    second = other_decider("custom_components.second.decider")
    for _ in range(3):
        vt._central_boiler_decider = first
        decider.follow(True, NOW)
        decider.follow(True, NOW)
        vt._central_boiler_decider = None
        decider.follow(True, NOW)
        decider.follow(True, NOW)
    vt._central_boiler_decider = second
    decider.follow(True, NOW)
    lines = said(caplog)
    assert len([line for line in lines if "first" in line]) == 1
    assert len([line for line in lines if "second" in line]) == 1
    assert len([line for line in lines if "now tells" in line]) == 1


async def test_a_log_line_names_no_entity_or_installation_data(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    vt.register_central_boiler_decider(other_decider())
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    lines = [r.getMessage() for r in caplog.records if r.name == LOGGER]
    assert lines
    for line in lines:
        assert "entity" not in line.lower()
        assert "{" not in line


# --- Zone Boiler Demand (fact 24, 25, the table of R21) ---------------------------------------


@pytest.mark.parametrize("domain", ZBD_DOMAINS)
async def test_zbd_set_up_at_the_start_means_the_plugin_never_registers(
    hass: HomeAssistant, vt: VtApi, domain: str
):
    """ZBD there first, also under its first name, its decider in the place: the plugin keeps
    away — no registration, no request, would_call unknown — and VT's answers come from ZBD."""
    zbd = Zbd(hass, domain)
    entry = zbd.entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert vt.get_central_boiler_decider() is zbd.decider
    decider = make(hass, vt_heat=lambda: True)
    decider.start()
    decider.follow(True, NOW)
    decider.follow(False, NOW)
    await settle(hass)
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    assert vt.get_central_boiler_decider() is zbd.decider
    assert vt.plugin_requests == 0
    assert decider.would_call is None


@pytest.mark.parametrize("domain", ZBD_DOMAINS)
async def test_a_zbd_entry_not_yet_set_up_is_enough_to_keep_away(
    hass: HomeAssistant, vt: VtApi, domain: str
):
    """The entry exists and is enabled; its own setup has not begun (or never succeeds): the
    plugin does not take the place it would have to leave at once."""
    MockConfigEntry(domain=domain).add_to_hass(hass)
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    assert vt.get_central_boiler_decider() is None
    decider.follow(True, NOW)
    assert vt.get_central_boiler_decider() is None


async def test_a_disabled_or_ignored_zbd_entry_does_not_count(hass: HomeAssistant, vt: VtApi):
    from homeassistant.config_entries import SOURCE_IGNORE

    MockConfigEntry(domain=ZBD, disabled_by=ConfigEntryDisabler.USER).add_to_hass(hass)
    MockConfigEntry(domain=ZBD_FIRST_NAME, source=SOURCE_IGNORE).add_to_hass(hass)
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.US
    assert vt.get_central_boiler_decider() is decider


@pytest.mark.parametrize("domain", ZBD_DOMAINS)
async def test_zbd_added_finds_the_place_free_before_its_own_setup_begins(
    hass: HomeAssistant, vt: VtApi, domain: str
):
    """Fact 24: Home Assistant announces a new entry before it sets it up, and the plugin leaves
    the place then — ZBD's setup finds it free and registers without a refusal. Until it does VT's
    thresholds decide; the hold goes on in control."""
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    await settle(hass)
    assert vt.get_central_boiler_decider() is decider
    zbd = Zbd(hass, domain)
    entry = zbd.entry()
    await hass.config_entries.async_add(entry)
    await settle(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert zbd.places == [None]  # the place was free when ZBD's setup began
    assert vt.get_central_boiler_decider() is zbd.decider
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    decider.follow(False, NOW)
    decider.follow(True, NOW)
    assert vt.get_central_boiler_decider() is zbd.decider
    assert vt.plugin_requests == 1  # the one of the first change to "held", before ZBD came


async def test_zbd_added_leaves_vts_thresholds_deciding_until_it_registers(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    await settle(hass)
    assert vt.core is not None
    assert vt.core.heat is False
    entry = Zbd(hass).entry()
    entry.add_to_hass(hass)
    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.ADDED, entry)
    assert vt.get_central_boiler_decider() is None
    await settle(hass)
    assert vt.core.heat is vt.core.threshold  # no "no" left behind for VT
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND


async def test_zbd_switched_on_leaves_the_place_before_its_setup(hass: HomeAssistant, vt: VtApi):
    zbd = Zbd(hass)
    entry = zbd.entry(disabled_by=ConfigEntryDisabler.USER)
    entry.add_to_hass(hass)
    decider = make(hass)
    decider.start()
    assert vt.get_central_boiler_decider() is decider
    assert await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    await settle(hass)
    assert zbd.places == [None]
    assert vt.get_central_boiler_decider() is zbd.decider
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND


async def test_zbd_switched_off_is_still_in_the_place_at_the_announcement_and_not_another_plugin(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    """The announcement comes before ZBD's unload, so the place is still its: the plugin does not
    take it, does not call it "another plugin", and takes the place once it is free, at a step
    at the latest."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    zbd = Zbd(hass)
    entry = zbd.entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    # The announcement alone, as Home Assistant sends it before the unload.
    entry.disabled_by = ConfigEntryDisabler.USER
    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, entry)
    assert vt.get_central_boiler_decider() is zbd.decider
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    decider.follow(True, NOW)
    assert vt.get_central_boiler_decider() is zbd.decider
    assert vt.plugin_requests == 0
    # Now the unload, which frees the place.
    entry.disabled_by = None
    assert await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    await settle(hass)
    decider.follow(True, NOW)
    assert decider.state is DeciderState.US
    assert vt.get_central_boiler_decider() is decider
    await settle(hass)
    assert vt.core is not None
    assert vt.core.answers[-1] is False
    assert [line for line in said(caplog) if "Another plugin" in line] == []


async def test_zbd_removed_registers_at_the_announcement_without_a_step(
    hass: HomeAssistant, vt: VtApi
):
    zbd = Zbd(hass)
    entry = zbd.entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)  # held, and VT is told by ZBD alone
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    await hass.config_entries.async_remove(entry.entry_id)
    assert vt.get_central_boiler_decider() is decider  # no step ran
    assert decider.state is DeciderState.US
    await settle(hass)
    assert vt.core is not None
    assert vt.core.answers[-1] is False
    assert vt.plugin_requests == 0


async def test_zbd_that_fails_is_still_there_for_the_plugin_which_holds_and_does_not_register(
    hass: HomeAssistant, vt: VtApi
):
    """ZBD's setup raises: its entry stands, the place is free, and the plugin does not take it
    (ZBD may be set right and reload): the boiler is held by the plugin all the same, VT's helper
    may stay on — nothing raised, nothing asked."""
    zbd = Zbd(hass, fails=True)
    entry = zbd.entry()
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    decider.follow(None, NOW)
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    assert vt.get_central_boiler_decider() is None
    assert vt.plugin_requests == 0
    assert vt.core is not None
    assert vt.core.heat is vt.core.threshold


async def test_zbd_in_an_api_without_a_decider_is_not_supported_first(hass: HomeAssistant):
    """Where the API has no decider, ZBD cannot tell VT either: the plugin says so, not "ZBD is
    there"."""
    install_vt(hass, api=OldApi())
    MockConfigEntry(domain=ZBD).add_to_hass(hass)
    decider = make(hass, vt_heat=lambda: False)
    decider.start()
    assert decider.state is DeciderState.NOT_SUPPORTED
    assert decider.would_call is False


async def test_only_zbds_entries_make_the_plugin_look_at_the_place(hass: HomeAssistant, vt: VtApi):
    """The changed-entry signal of any other integration is no reason to register."""
    decider = make(hass)
    decider.start()
    vt._central_boiler_decider = None  # lost
    for domain in ("versatile_thermostat", DOMAIN, "mqtt", "vtherm_zone_boiler_demand_other"):
        for change in ConfigEntryChange:
            async_dispatcher_send(
                hass, SIGNAL_CONFIG_ENTRY_CHANGED, change, MockConfigEntry(domain=domain)
            )
    assert vt.get_central_boiler_decider() is None
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.REMOVED, MockConfigEntry(domain=ZBD)
    )
    assert vt.get_central_boiler_decider() is decider


async def test_the_signal_is_not_followed_after_the_stop(hass: HomeAssistant, vt: VtApi):
    decider = make(hass)
    decider.start()
    decider.stop()
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.REMOVED, MockConfigEntry(domain=ZBD)
    )
    assert vt.get_central_boiler_decider() is None
    assert decider.state is DeciderState.OFF


# --- Unload, a failed unload, stop (VT is never left with a "no") ------------------------------


async def test_stop_gives_vt_back_to_its_thresholds_and_a_second_stop_does_nothing(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    await settle(hass)
    assert vt.core is not None
    assert vt.core.heat is False
    decider.stop()
    await settle(hass)
    assert vt.get_central_boiler_decider() is None
    assert vt.core.heat is vt.core.threshold  # VT is not left with a "no"
    requests = vt.core.requests
    decider.stop()
    assert vt.core.requests == requests
    assert decider.decide_central_boiler(asked()) is None


async def test_nothing_follows_after_the_stop_and_it_does_not_start_again(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    decider.stop()
    decider.follow(True, NOW)
    decider.start()
    await settle(hass)
    assert vt.get_central_boiler_decider() is None
    assert decider.state is DeciderState.OFF
    assert decider.decide_central_boiler(asked()) is None
    assert vt.plugin_requests == 0


async def test_stop_where_the_registration_cannot_be_removed_leaves_no_no_in_the_answer(
    hass: HomeAssistant, vt: VtApi, caplog: pytest.LogCaptureFixture
):
    """Removal fails: nothing raised, one warning, and if VT asks once more the answer is
    ``None``: the hold's "no" is cleared first."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    await settle(hass)
    vt.remove_error = RuntimeError("no")
    decider.stop()
    assert len(warned(caplog)) == 1
    assert vt.get_central_boiler_decider() is decider  # the fault left it
    assert vt.core is not None
    vt.core.decide()
    assert vt.core.answers[-1] is None
    assert vt.core.heat is vt.core.threshold


async def test_stop_leaves_another_plugins_registration_alone(hass: HomeAssistant, vt: VtApi):
    other = other_decider()
    vt.register_central_boiler_decider(other)
    decider = make(hass)
    decider.start()
    decider.stop()
    assert vt.get_central_boiler_decider() is other


async def test_stop_after_another_took_the_place_removes_nothing_of_theirs(
    hass: HomeAssistant, vt: VtApi
):
    decider = make(hass)
    decider.start()
    other = other_decider()
    vt._central_boiler_decider = other
    decider.stop()
    assert vt.get_central_boiler_decider() is other


async def test_a_stop_that_never_started_or_has_no_vt_does_not_raise(hass: HomeAssistant):
    make(hass).stop()
    decider = make(hass)
    decider.start()  # no VT
    decider.follow(True, NOW)
    decider.stop()
    assert decider.state is DeciderState.OFF


# --- vt_asks_decider: the settings' question ----------------------------------------------------


async def test_vt_asks_decider_says_no_without_vt_and_leaves_no_api(hass: HomeAssistant):
    assert vt_asks_decider(hass) is False
    assert hass.data.get(VT_DOMAIN) is None


async def test_vt_asks_decider_says_yes_where_vt_asks(hass: HomeAssistant):
    install_vt(hass)
    assert vt_asks_decider(hass) is True


async def test_vt_asks_decider_says_yes_while_its_boiler_is_not_configured(hass: HomeAssistant):
    """ "Not configured" says VT asks a decider: it only has no boiler to command just now."""
    install_vt(hass, configured=False)
    assert vt_asks_decider(hass) is True


async def test_vt_asks_decider_says_no_where_vt_asks_nobody(hass: HomeAssistant):
    install_vt(hass, core=False)
    assert vt_asks_decider(hass) is False


@pytest.mark.parametrize("stand_in", ["old", "not callable"])
async def test_vt_asks_decider_says_no_for_an_older_api(hass: HomeAssistant, stand_in: str):
    api = OldApi()
    if stand_in == "not callable":
        api.request_central_boiler_decision = "x"  # type: ignore[attr-defined]
    install_vt(hass, api=api)
    assert vt_asks_decider(hass) is False


@pytest.mark.parametrize("error", [RuntimeError("thread"), ValueError("x"), TypeError("y")])
async def test_vt_asks_decider_says_no_on_anything_unexpected_and_never_raises(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, error: Exception
):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    api = install_vt(hass)
    api.request_error = error
    assert vt_asks_decider(hass) is False
    assert warned(caplog) == []


async def test_vt_asks_decider_api_refusing_in_both_ways_as_vt_does(hass: HomeAssistant):
    api = install_vt(hass)
    api.request_error = CentralBoilerDeciderNotSupportedError("no")
    assert vt_asks_decider(hass) is False
    api.request_error = CentralBoilerDeciderNotConfiguredError("no")
    assert vt_asks_decider(hass) is True


# --- The entry: wanted by the guard or the cut-off, set up last, gone with the entry ------------

CUTOFF = {"on": {}, "off": {"outdoor_cutoff": False}, "unusable": {"outdoor_cutoff_band": "wide"}}
GUARD = {"off": {}, "on": {"valve_guard": True}, "unusable": {"valve_guard": "yes"}}


def entry_decider(rig: Rig) -> BoilerDecider:
    assert rig.entry is not None
    decider = rig.entry.runtime_data.boiler_decider
    assert decider is not None
    return decider


@pytest.mark.parametrize(
    ("cutoff", "guard", "wanted"),
    [
        ("on", "off", True),  # the defaults: the cut-off alone
        ("off", "off", False),
        ("unusable", "off", False),
        ("off", "on", True),
        ("on", "on", True),
        ("unusable", "on", True),
        ("off", "unusable", False),
        ("on", "unusable", True),
        ("unusable", "unusable", False),
    ],
)
async def test_the_guard_and_the_cutoff_are_the_two_things_that_make_it_wanted(
    rig: Rig, cutoff: str, guard: str, wanted: bool
):
    """R21: the guard of open valves or the outdoor cut-off on and usable. Neither — or one the
    plugin cannot use, which holds nothing — and the plugin does not take VT's one place."""
    api = install_vt(rig.hass)
    await set_up(rig, add_current_entry(rig, options(rig.zones, **CUTOFF[cutoff], **GUARD[guard])))
    decider = entry_decider(rig)
    held = api.get_central_boiler_decider()
    if wanted:
        assert held is decider
        assert decider.state is DeciderState.US
    else:
        assert held is None
        assert decider.state is DeciderState.OFF


@pytest.mark.parametrize("marks", [["climate.fake_living"], "climate.fake_living", None], ids=repr)
@pytest.mark.parametrize("guard", ["off", "on"])
async def test_a_list_of_small_rooms_makes_it_wanted_only_through_the_limit(
    rig: Rig, guard: str, marks: Any
):
    """W66: the marks are a part of the limit: with it off they want nothing, and a list that
    cannot be used does not take VT's answer away with it on."""
    api = install_vt(rig.hass)
    section = CUTOFF["off"] | GUARD[guard] | {"valve_guard_small_rooms": marks}
    await set_up(rig, add_current_entry(rig, options(rig.zones, **section)))
    held = api.get_central_boiler_decider()
    assert held is (entry_decider(rig) if guard == "on" else None)


async def test_without_control_there_is_no_decider_and_the_place_stays_free(rig: Rig):
    api = install_vt(rig.hass)
    stored = options(rig.zones)
    del stored["control"]
    await set_up(rig, add_current_entry(rig, stored))
    assert rig.entry is not None
    assert rig.entry.runtime_data.boiler_decider is None
    assert api.get_central_boiler_decider() is None


async def test_the_entry_registers_and_unload_takes_the_registration_away(rig: Rig):
    api = install_vt(rig.hass)
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    decider = entry_decider(rig)
    assert api.get_central_boiler_decider() is decider
    decider.follow(True, NOW)
    await settle(rig.hass)
    assert api.core is not None
    assert api.core.heat is False
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await settle(rig.hass)
    assert api.get_central_boiler_decider() is None
    assert decider.state is DeciderState.OFF
    assert api.core.heat is api.core.threshold


async def test_a_reload_gives_vt_a_new_decider_with_no_no_until_a_step_says_so(rig: Rig):
    """SB's settings saved: the unload lets VT's thresholds decide; the new run registers again
    and answers ``None`` until its own first step holds something."""
    api = install_vt(rig.hass)
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    first = entry_decider(rig)
    first.follow(True, NOW)
    await settle(rig.hass)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await settle(rig.hass)
    second = entry_decider(rig)
    assert second is not first
    assert api.get_central_boiler_decider() is second
    assert first.state is DeciderState.OFF
    assert api.core is not None
    assert api.core.answers[-1] is None
    assert api.core.heat is api.core.threshold
    second.follow(True, NOW)
    await settle(rig.hass)
    assert api.core.answers[-1] is False


async def test_the_entry_removed_leaves_no_no(rig: Rig):
    api = install_vt(rig.hass)
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    entry_decider(rig).follow(True, NOW)
    await settle(rig.hass)
    assert rig.entry is not None
    await rig.hass.config_entries.async_remove(rig.entry.entry_id)
    await settle(rig.hass)
    assert api.get_central_boiler_decider() is None
    assert api.core is not None
    assert api.core.heat is api.core.threshold


async def test_a_failed_unload_still_leaves_vt_with_no_no(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
):
    """The unload fails after the hand-back: Home Assistant skips the entry's own unload list, and
    VT must not stay told "no heat" until a restart."""
    api = install_vt(rig.hass)
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    decider = entry_decider(rig)
    decider.follow(True, NOW)
    await settle(rig.hass)
    assert api.core is not None
    assert api.core.heat is False

    async def fail(*_args: Any, **_kwargs: Any) -> bool:
        raise RuntimeError("the platforms do not unload")

    monkeypatch.setattr(rig.hass.config_entries, "async_unload_platforms", fail)
    assert rig.entry is not None
    assert not await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await settle(rig.hass)
    assert rig.entry.state is ConfigEntryState.FAILED_UNLOAD
    assert api.get_central_boiler_decider() is None
    assert api.core.heat is api.core.threshold
    assert decider.decide_central_boiler(asked()) is None


async def test_a_failed_setup_never_registers_and_a_retry_registers_once(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
):
    """The registration is the setup's last step, after everything that can fail: a setup that
    fails leaves VT's place free and no listener behind."""
    api = install_vt(rig.hass)

    async def fail(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("the setup breaks")

    with monkeypatch.context() as patch:
        patch.setattr(
            "custom_components.vtherm_smart_boiler.hot_water_request.HotWaterRequest.async_load",
            fail,
        )
        entry = add_current_entry(rig, options(rig.zones))
        assert not await rig.hass.config_entries.async_setup(entry.entry_id)
        await settle(rig.hass)
        assert entry.state is ConfigEntryState.SETUP_ERROR
        assert api.get_central_boiler_decider() is None
        assert api.core is not None
        assert api.core.answers == []
        async_dispatcher_send(
            rig.hass,
            SIGNAL_CONFIG_ENTRY_CHANGED,
            ConfigEntryChange.REMOVED,
            MockConfigEntry(domain=ZBD),
        )
        assert api.get_central_boiler_decider() is None
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await settle(rig.hass)
    rig.entry = entry
    assert api.get_central_boiler_decider() is entry_decider(rig)
    assert api.core.answers == [None]


async def test_zbd_there_before_the_entry_means_the_entry_never_registers(rig: Rig):
    api = install_vt(rig.hass)
    zbd = Zbd(rig.hass)
    zbd_entry = zbd.entry()
    zbd_entry.add_to_hass(rig.hass)
    assert await rig.hass.config_entries.async_setup(zbd_entry.entry_id)
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    decider = entry_decider(rig)
    assert decider.state is DeciderState.ZONE_BOILER_DEMAND
    assert api.get_central_boiler_decider() is zbd.decider
    decider.follow(True, NOW)
    assert api.plugin_requests == 0


async def test_in_a_vt_that_asks_no_decider_the_entry_gives_its_helper_as_whether_vt_calls(
    rig: Rig,
):
    """The helper control reads is the one the decider was given (R18): on, off, gone, unusable."""
    install_vt(rig.hass, core=False)
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    decider = entry_decider(rig)
    assert decider.state is DeciderState.NOT_SUPPORTED
    helper = rig.zones.helper
    rig.zones.set_helper("on")
    assert decider.would_call is True
    rig.zones.set_helper("off")
    assert decider.would_call is False
    rig.zones.set_helper(STATE_UNAVAILABLE)
    assert decider.would_call is None
    rig.zones.set_helper("heating")  # not a state a helper can have
    assert decider.would_call is None
    rig.zones.set_helper(None)  # the helper is gone
    assert rig.hass.states.get(helper) is None
    assert decider.would_call is None


async def test_the_entry_without_vt_waits_and_stays_running(rig: Rig):
    """VT not loaded at all: the entry runs, the decider waits and creates no API."""
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    decider = entry_decider(rig)
    assert decider.state is DeciderState.WAITING
    assert rig.hass.data.get(VT_DOMAIN) is None
    decider.follow(True, NOW)
    assert rig.entry is not None
    assert rig.entry.runtime_data.control is not None


# --- The real VT: it asks no decider, or it does ------------------------------------------------


@requires_vendor
async def test_the_real_vt_refuses_and_the_plugin_says_so_once(
    hass: HomeAssistant,
    freezer: Any,
    hass_storage: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
):
    """The pinned VT (13.0.2) asks no decider: ``vtherm_api`` refuses a registration as not
    supported. No decider, no error, one line in the log however many steps follow, and R18 reads
    VT's helper. Only where the vendored VT refuses one: VT 14 asks, and the test after it."""
    from .test_vendor import VT_HELPER, controlling_with_the_plugin, steady_room

    if vt_asks_a_boiler_decider():
        pytest.skip("this VT asks a central boiler decider: the next test is its counterpart")
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    entry, _boiler = await controlling_with_the_plugin(hass, hass_storage, steady_room())
    decider = entry.runtime_data.boiler_decider
    assert decider is not None  # the cut-off is on by default
    api = VThermAPI.get_vtherm_api(hass)
    assert decider.state is DeciderState.NOT_SUPPORTED
    assert api.get_central_boiler_decider() is None
    assert vt_asks_decider(hass) is False
    with pytest.raises(CentralBoilerDeciderNotSupportedError):
        api.register_central_boiler_decider(other_decider())
    with pytest.raises(CentralBoilerDeciderNotSupportedError):
        api.request_central_boiler_decision()
    for held in (True, False, None, True):
        decider.follow(held, NOW)
    assert decider.state is DeciderState.NOT_SUPPORTED
    assert len(said(caplog)) == 1
    assert warned(caplog) == []
    helper = hass.states.get(VT_HELPER)
    assert helper is not None
    assert decider.would_call is {"on": True, "off": False}.get(helper.state)


@requires_vendor
async def test_the_real_vt_that_asks_a_decider_takes_the_plugin_and_its_no_turns_vts_helper_off(
    hass: HomeAssistant,
    freezer: Any,
    hass_storage: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
):
    """A VT that asks a decider (VT 14) takes the plugin's registration: the plugin is the
    decider, the question is answered, VT's thresholds are what it keeps of them (R18). Its "no"
    — the plugin holds heating back — turns VT's helper off although VT's thresholds say heat,
    at once and with no refusal in the log; "no" ended, VT's thresholds decide again and the
    helper is on. The plugin never answers "yes"."""
    from .test_vendor import VT_HELPER, controlling_with_the_plugin, later, steady_room

    if not vt_asks_a_boiler_decider():
        pytest.skip("this VT asks no central boiler decider: the test before it is its counterpart")
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    entry, boiler = await controlling_with_the_plugin(hass, hass_storage, steady_room())
    decider = entry.runtime_data.boiler_decider
    assert decider is not None  # the cut-off is on by default
    api = VThermAPI.get_vtherm_api(hass)
    assert decider.state is DeciderState.US
    assert api.get_central_boiler_decider() is decider
    assert vt_asks_decider(hass) is True
    assert warned(caplog) == []

    async def helper_comes_to(state: str) -> bool:
        for _ in range(20):
            helper = hass.states.get(VT_HELPER)
            if helper is not None and helper.state == state:
                return True
            await later(hass, freezer, 30.0)
        return False

    await hass.services.async_call(  # VT's own count: one device calls
        "number",
        "set_value",
        {"entity_id": "number.central_number_activation_threshold", "value": 1},
        blocking=True,
    )
    assert await helper_comes_to("on")
    assert decider.would_call is True  # VT's thresholds say heat
    boiler.set_many({Signal.OUTDOOR: 25.0})  # a warm day: the outdoor cut-off holds heating back
    assert await helper_comes_to("off")
    assert api.get_central_boiler_decider() is decider
    assert decider.would_call is not None  # VT's thresholds, as its last question gave them
    boiler.set_many({Signal.OUTDOOR: 0.0})
    assert await helper_comes_to("on")
    assert warned(caplog) == []
