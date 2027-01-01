"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", "Not shown, or
refused"; the contract ``research/2026-12-31-plan-w61/contract-wave2.md``, section 4.1): whether the
running VT asks a central boiler decider, as ``boiler_decider.vt_asks_decider`` tells it from
``vtherm_api``'s public interface alone, and the reading of the way an own-way circuit's entity
tells (``transport.entities.read_way_open``).

Written from the plan and the contract, not from the code. ``request_central_boiler_decision``
raises ``CentralBoilerDeciderNotSupportedError`` where the running VT does not consult a decider:
no. ``CentralBoilerDeciderNotConfiguredError``, or no error: yes — VT asks one, only its central
boiler is not set up now. An older ``vtherm_api`` without the method, no VT, a VT that has not
made its API yet, and any other error: no — never a raise, never a bare API made for the question.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from vtherm_api.central_boiler import (
    CentralBoilerDeciderAlreadyRegisteredError,
    CentralBoilerDeciderError,
    CentralBoilerDeciderNotConfiguredError,
    CentralBoilerDeciderNotSupportedError,
)
from vtherm_api.vtherm_api import VThermAPI

from custom_components.vtherm_smart_boiler.boiler_decider import vt_asks_decider
from custom_components.vtherm_smart_boiler.const import VT_DOMAIN
from custom_components.vtherm_smart_boiler.transport.entities import read_way_open

# --- the way's entity ---------------------------------------------------------------------------

WAY = "binary_sensor.way"


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("on", True),
        ("open", True),
        ("off", False),
        ("closed", False),
        ("opening", False),  # a valve on its way: not open yet
        ("closing", False),  # on its way shut
        ("stopped", False),
        ("unavailable", None),
        ("unknown", None),
        ("banana", False),  # a text this reading does not know: not open, never "unread"
        ("", False),
        ("1", False),  # a number is no "on"
        ("0", False),
        ("100", False),
        ("true", False),
        ("yes", False),
        ("open_please", False),
        ("not_open", False),
    ],
)
async def test_the_ways_state_is_read_as_open_shut_or_not_known(
    hass: HomeAssistant, state: str, expected: bool | None
) -> None:
    """R8: only "on" or "open" is an open way; "unavailable" and "unknown" cannot be read; any
    other state — "opening" too — is not open."""
    hass.states.async_set(WAY, state)
    assert read_way_open(hass, WAY) is expected


@pytest.mark.parametrize(
    "entity_id",
    [
        "binary_sensor.tank_way",
        "switch.tank_way",
        "input_boolean.tank_way",
        "valve.tank_way",
    ],
)
async def test_an_entity_of_every_allowed_domain_is_read_alike(
    hass: HomeAssistant, entity_id: str
) -> None:
    """The four domains the form allows read the same: on or open, and the others."""
    for state, expected in (("on", True), ("open", True), ("off", False), ("closed", False)):
        hass.states.async_set(entity_id, state)
        assert read_way_open(hass, entity_id) is expected, (entity_id, state)
    hass.states.async_set(entity_id, "unavailable")
    assert read_way_open(hass, entity_id) is None


async def test_an_entity_that_does_not_exist_cannot_be_read(hass: HomeAssistant) -> None:
    assert read_way_open(hass, "binary_sensor.nowhere") is None
    hass.states.async_set(WAY, "on")
    hass.states.async_remove(WAY)
    assert read_way_open(hass, WAY) is None  # removed after it was read once


@pytest.mark.parametrize("entity_id", ["", "not an id", "binary_sensor.", ".x", "a.b.c"])
async def test_an_entity_id_that_is_no_entity_id_cannot_be_read_and_raises_nothing(
    hass: HomeAssistant, entity_id: str
) -> None:
    assert read_way_open(hass, entity_id) is None


async def test_the_state_is_read_at_each_call(hass: HomeAssistant) -> None:
    hass.states.async_set(WAY, "open")
    assert read_way_open(hass, WAY) is True
    hass.states.async_set(WAY, "closing")
    assert read_way_open(hass, WAY) is False
    hass.states.async_set(WAY, "unavailable")
    assert read_way_open(hass, WAY) is None
    hass.states.async_set(WAY, "on")
    assert read_way_open(hass, WAY) is True


async def test_attributes_never_change_the_reading(hass: HomeAssistant) -> None:
    """A valve's position does not turn "closed" into open: only the state counts."""
    hass.states.async_set("valve.tank", "closed", {"current_position": 100})
    assert read_way_open(hass, "valve.tank") is False
    hass.states.async_set("valve.tank", "open", {"current_position": 0})
    assert read_way_open(hass, "valve.tank") is True


# --- whether VT asks a decider ------------------------------------------------------------------


@pytest.fixture(autouse=True)
def fresh_api() -> Iterator[None]:
    yield
    VThermAPI.reset_vtherm_api()


def vt_running(hass: HomeAssistant) -> VThermAPI:
    """VT set up, its API made."""
    hass.config.components.add(VT_DOMAIN)
    return VThermAPI.get_vtherm_api(hass)


def answering(api: VThermAPI, *, raises: BaseException | None = None) -> list[int]:
    """``request_central_boiler_decision`` of ``api`` that raises ``raises`` or returns; the
    list counts the calls."""
    calls: list[int] = []

    def request() -> None:
        calls.append(1)
        if raises is not None:
            raise raises

    api.request_central_boiler_decision = request  # type: ignore[method-assign]
    return calls


async def test_a_vt_that_does_not_consult_a_decider_asks_none(hass: HomeAssistant) -> None:
    """The refusal of VT 13.0.2 and older: "not supported"."""
    api = vt_running(hass)
    calls = answering(api, raises=CentralBoilerDeciderNotSupportedError("not supported"))
    assert vt_asks_decider(hass) is False
    assert calls == [1]


async def test_a_vt_whose_central_boiler_is_not_set_up_yet_still_asks_one(
    hass: HomeAssistant,
) -> None:
    """ "Not configured": VT consults a decider, only its central boiler has no commands now or is
    reloading: yes."""
    api = vt_running(hass)
    calls = answering(api, raises=CentralBoilerDeciderNotConfiguredError("not configured"))
    assert vt_asks_decider(hass) is True
    assert calls == [1]


async def test_a_vt_that_takes_the_request_asks_one(hass: HomeAssistant) -> None:
    api = vt_running(hass)
    calls = answering(api)
    assert vt_asks_decider(hass) is True
    assert calls == [1]


@pytest.mark.parametrize(
    "error",
    [
        CentralBoilerDeciderAlreadyRegisteredError("another"),
        CentralBoilerDeciderError("base"),
        RuntimeError("called from another thread"),
        ValueError("no"),
        TypeError("no"),
        KeyError("no"),
        AttributeError("no"),
        OSError("no"),
        Exception("no"),
    ],
    ids=lambda error: type(error).__name__,
)
async def test_any_other_error_is_no_decider_and_never_raised(
    hass: HomeAssistant, error: BaseException
) -> None:
    """Unexpected: the more cautious answer — VT asks none, the switch stays hidden — and
    nothing raised at the form."""
    api = vt_running(hass)
    answering(api, raises=error)
    assert vt_asks_decider(hass) is False


async def test_an_older_vtherm_api_without_the_method_asks_none(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``vtherm_api`` older than 0.15.0 has no such method: no decider, no error."""
    vt_running(hass)
    for owner in VThermAPI.__mro__:
        if "request_central_boiler_decision" in vars(owner):
            monkeypatch.delattr(owner, "request_central_boiler_decision")
    assert not hasattr(VThermAPI, "request_central_boiler_decision")
    assert vt_asks_decider(hass) is False


@pytest.mark.parametrize("member", [None, "request", 5, True])
async def test_a_method_that_is_no_function_asks_none(hass: HomeAssistant, member: Any) -> None:
    api = vt_running(hass)
    api.request_central_boiler_decision = member  # type: ignore[method-assign,assignment]
    assert vt_asks_decider(hass) is False


async def test_no_vt_asks_none_and_makes_no_api(hass: HomeAssistant) -> None:
    """VT not loaded: no decider, and no bare API left in VT's place: ``get_vtherm_api`` would
    create one."""
    assert VT_DOMAIN not in hass.config.components
    assert vt_asks_decider(hass) is False
    assert hass.data.get(VT_DOMAIN) is None


async def test_a_vt_that_has_not_made_its_api_yet_asks_none_and_makes_none(
    hass: HomeAssistant,
) -> None:
    hass.config.components.add(VT_DOMAIN)
    assert vt_asks_decider(hass) is False
    assert not hass.data.get(VT_DOMAIN)


async def test_an_api_that_cannot_be_got_asks_none(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    vt_running(hass)

    def broken(_hass: HomeAssistant | None = None) -> Any:
        raise RuntimeError("no API")

    monkeypatch.setattr(VThermAPI, "get_vtherm_api", staticmethod(broken))
    assert vt_asks_decider(hass) is False


async def test_no_api_object_asks_none(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    vt_running(hass)
    monkeypatch.setattr(VThermAPI, "get_vtherm_api", staticmethod(lambda _hass=None: None))
    assert vt_asks_decider(hass) is False


async def test_the_bare_api_of_the_installed_vtherm_api_asks_none(hass: HomeAssistant) -> None:
    """The real method on a bare API — a VT core that does not consult a decider gives it no
    runtime — raises "not supported": no decider."""
    vt_running(hass)
    assert vt_asks_decider(hass) is False


class Runtime:
    """What a VT core that consults a decider gives ``vtherm_api`` as its central boiler."""

    def __init__(self, configured: bool) -> None:
        self.is_configured = configured
        self.requested = 0

    def request_decision(self) -> None:
        self.requested += 1


@pytest.mark.parametrize("configured", [True, False])
async def test_a_runtime_that_consults_a_decider_asks_one_configured_or_not(
    hass: HomeAssistant, configured: bool
) -> None:
    """The real method of ``vtherm_api`` 0.15.0 with a runtime behind it: yes either way."""
    api = vt_running(hass)
    runtime = Runtime(configured)
    api._get_central_boiler_runtime = lambda: runtime  # type: ignore[method-assign]
    assert vt_asks_decider(hass) is True
    assert runtime.requested == (1 if configured else 0)


async def test_an_unexpected_error_is_not_told_as_a_failure_of_the_form(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Never a raise; at most a line at debug level (no error in the log of an ordinary form)."""
    api = vt_running(hass)
    answering(api, raises=RuntimeError("no"))
    caplog.set_level(logging.DEBUG)
    assert vt_asks_decider(hass) is False
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


async def test_it_answers_a_plain_bool_each_time(hass: HomeAssistant) -> None:
    api = vt_running(hass)
    for error in (
        CentralBoilerDeciderNotSupportedError("a"),
        None,
        CentralBoilerDeciderNotConfiguredError("b"),
        RuntimeError("c"),
    ):
        answering(api, raises=error)
        assert type(vt_asks_decider(hass)) is bool
