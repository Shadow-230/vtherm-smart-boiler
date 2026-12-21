"""J4's outdoor cut-off scenarios OC1 to OC6 (``devenv/j4/cutoff.py``, W33, W40) in sequence, each
between the runner's own resets, as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``) with the simulator's gateway and its OpenTherm thermostat, as on instance 1
— nothing connects anywhere. VT's central mode is a stand-in here: its "Frost protection" sets
every room's target to VT's frost preset (7 °C, VT's lowest by default), as VT's own does.

The scenarios pass on the plugin; OC1 fails where the plugin heats above the threshold, and OC5
where the weather entity decides at once for a sensor without a reading (W33-D16)."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from typing import Any

import pytest
from homeassistant.core import ServiceCall

from .harness import VT_HELPER
from .j4_inprocess import Runs, failed, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SCENARIOS = ("OC1", "OC2", "OC3", "OC4", "OC5", "OC6")
CENTRAL_MODE = "select.central_configuration_central_mode"
FROST_PRESET = 7.0  # VT's frost preset by default: its lowest temperature
# Every module that registers scenarios, loaded beside the cut-off's.
OTHER_MODULES = (
    "paths",
    "rooms",
    "tank",
    "mixing",
    "upgrade",
    "vt_boiler",
    "corrections",
    "device_files",
    "ems_esp_mqtt",
    "sidebar",
    "vt_dashboard",
)


async def instance_1(rig: Rig) -> None:
    """Instance 1's gateway with its OpenTherm thermostat, and VT's central mode as a stand-in
    select whose "Frost protection" puts every room's target at the frost preset."""
    await start(rig, sim={"wall_thermostat": "opentherm"}, entry_options={"level": "advanced"})
    targets = list(rig.sim.plant.targets)

    async def select_option(call: ServiceCall) -> None:
        option = str(call.data["option"])
        rig.hass.states.async_set(CENTRAL_MODE, option)
        frost = option == "Frost protection"
        rig.sim.plant.targets[:] = [FROST_PRESET if frost else t for t in targets]
        rig.mirror_zones()

    rig.hass.services.async_register("select", "select_option", select_option)
    rig.hass.states.async_set(CENTRAL_MODE, "Auto")


async def _run(
    sids: tuple[str, ...],
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> Runs:
    cutoff = runner("cutoff")
    monkeypatch.setattr(cutoff, "HELPER", VT_HELPER)  # the harness's VT central boiler
    # L64: on the bench the wait is for the living room's own call — its duty full, its valve on,
    # VT's helper on. Here VT's rooms are the harness's: the climate shows no duty and the
    # simulator's valves are its own, thermostatic, so the room's own call cannot be seen; only
    # VT's helper is waited for (``test_living_calls_*`` hold the bench's wait).
    monkeypatch.setattr(cutoff, "living_calls", lambda r: cutoff.vt_calls(r))
    _ha, done = await in_sequence(
        sids,
        rig,
        runner,
        monkeypatch,
        clients,
        admin,
        started=instance_1,
        modules=("run", "cutoff"),
    )
    return done


async def test_the_cutoff_scenarios_pass_on_the_plugin(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    done = await _run(
        SCENARIOS,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for sid in SCENARIOS:
        passed(done, sid)
    oc2 = [n for n in done["OC2"][1].notes if n.startswith("ok")]
    assert any("VT's frost call for a room at 4 °C: no heat" in n for n in oc2)
    assert any("after the restart: no heat" in n for n in oc2)
    oc4 = [n for n in done["OC4"][1].notes if n.startswith("ok")]
    assert any("no_live_reading on" in n for n in oc4)
    oc6 = [n for n in done["OC6"][1].notes if n.startswith("ok")]
    assert any("the curve never on the sensor" in n for n in oc6)
    # The instance as it was: the option at its defaults, the signals and the outdoor back.
    assert rig.entry is not None
    control = rig.entry.options["control"]
    kept = {key: control.get(key) for key in ("outdoor_cutoff_temperature", "outdoor_cutoff_band")}
    assert kept in (
        {"outdoor_cutoff_temperature": None, "outdoor_cutoff_band": None},
        {"outdoor_cutoff_temperature": 20.0, "outdoor_cutoff_band": 1.0},
    )
    assert control.get("outdoor_cutoff") in (None, True)
    assert not rig.sim.failed
    assert rig.sim.outdoor == 3.0


async def test_oc1_fails_where_the_plugin_heats_above_the_threshold(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    from custom_components.vtherm_smart_boiler.core import controller
    from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffState

    monkeypatch.setattr(controller, "follow_cutoff", lambda *_args, **_kwargs: CutoffState())
    done = await _run(
        ("OC1",),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    fails = failed(done, "OC1")
    assert fails, done["OC1"][1].notes
    assert fails[0].startswith("at 25 °C the cut-off holds heating off"), fails


async def test_oc5_fails_where_the_weather_entity_decides_at_once(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    from dataclasses import replace

    from custom_components.vtherm_smart_boiler import config as plugin_config

    # The curve's hour and the cut-off's stand-in hour are one value, ``outdoor_hold_s`` of the
    # control config the plugin parses from the options: made 0, the weather entity stands in
    # (and is compared) at once.
    parsed_control = plugin_config.parse_control

    def no_hour(*args: Any, **kwargs: Any) -> Any:
        parsed = parsed_control(*args, **kwargs)
        control = replace(parsed.loop.control, outdoor_hold_s=0.0)
        return replace(parsed, loop=replace(parsed.loop, control=control))

    monkeypatch.setattr(plugin_config, "parse_control", no_hour)
    done = await _run(
        ("OC5",),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    fails = failed(done, "OC5")
    assert "the weather entity standing in at 17.5 °C" in fails, done["OC5"][1].notes


async def test_oc6_fails_where_a_restart_forgets_the_rejection(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """W40: a plugin that drops the stored rejection takes the stuck sensor back at once."""
    from custom_components.vtherm_smart_boiler import control
    from custom_components.vtherm_smart_boiler.core.signal_check import NOT_REJECTED

    monkeypatch.setattr(control, "rejection_from_stored", lambda _raw, _now: NOT_REJECTED)
    done = await _run(
        ("OC6",),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    fails = failed(done, "OC6")
    assert any("the curve never on the sensor" in fail for fail in fails), done["OC6"][1].notes


def test_the_scenarios_hold_the_plugins_values(runner: Any) -> None:
    """The option's keys, defaults and refusal as the plugin has them; the scenario's outdoor
    values on the sides of the band they test; the simulator's weather bias."""
    from custom_components.boiler_sim.weather import BIAS_K

    from custom_components.vtherm_smart_boiler.config_flow import CUTOFF_ERRORS
    from custom_components.vtherm_smart_boiler.control_config import CUTOFF_DEFAULTS
    from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import (
        CutoffProblem,
        cutoff_problem,
    )

    cutoff = runner("cutoff")
    assert cutoff.DEFAULTS == dict(CUTOFF_DEFAULTS)
    assert CUTOFF_ERRORS[CutoffProblem.FLOOR] == (cutoff.BAND, cutoff.FLOOR_ERROR)
    refused = cutoff.REFUSED
    assert cutoff_problem(refused[cutoff.THRESHOLD], refused[cutoff.BAND]) is CutoffProblem.FLOOR
    threshold, band = cutoff.DEFAULTS[cutoff.THRESHOLD], cutoff.DEFAULTS[cutoff.BAND]
    assert cutoff.WARM > threshold
    assert threshold - band < cutoff.IN_BAND <= threshold
    assert cutoff.BELOW_BAND <= threshold - band
    assert cutoff.STAND_IN + cutoff.WEATHER_BIAS <= threshold - band  # compared, it releases
    assert cutoff.WEATHER_BIAS == BIAS_K


def test_the_cutoff_scenarios_are_registered_for_the_gateway_beside_every_other(
    runner: Any,
) -> None:
    for name in OTHER_MODULES:
        runner(name)
    cutoff = runner("cutoff")  # its own check raises on a name taken twice
    run = sys.modules["run"]
    for sid in SCENARIOS:
        assert run.SCENARIOS[sid] is getattr(cutoff, sid)
        assert run.scenario_roles(sid) == {"gateway"}


class _Entities:
    """The runner's ``r`` as ``living_calls`` reads it: ``r.ha.state(entity_id)`` answers a state
    dict (or None where the entity is missing), ``r.s(entity_id)`` its state."""

    def __init__(self, states: dict[str, Any]) -> None:
        self.states = states
        self.ha = self

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        return self.states.get(entity_id)

    async def s(self, entity_id: str) -> Any:
        return (self.states.get(entity_id) or {}).get("state")


def _living(
    cutoff: Any, duty: Any, valve: str | None, helper: str | None, climate: bool = True
) -> _Entities:
    """The living room as the bench shows it; ``duty`` of ``...`` is a climate with no duty."""
    states: dict[str, Any] = {}
    if climate:
        attributes = {} if duty is ... else {"on_percent": duty}
        states[f"climate.{cutoff.LIVING}"] = {"state": "heat", "attributes": attributes}
    if valve is not None:
        states[cutoff.LIVING_VALVE] = {"state": valve, "attributes": {}}
    if helper is not None:
        states[cutoff.HELPER] = {"state": helper, "attributes": {}}
    return _Entities(states)


@pytest.mark.parametrize(
    ("duty", "valve", "helper", "calls"),
    [
        # The room's own call: full duty, valve on, VT's helper on.
        (1.0, "on", "on", True),
        (0.99, "on", "on", True),  # VT's full call as mixing.py reads it
        (1, "on", "on", True),
        # L64: another room's short pulse turned the helper on, the living room's new duty
        # came only at VT's next cycle: not its call.
        (0.18, "on", "on", False),
        (0.0, "on", "on", False),
        (0.98, "on", "on", False),
        (1.0, "off", "on", False),
        (0.18, "off", "on", False),
        # The duty full and the valve on, but VT's helper off, unavailable or missing.
        (1.0, "on", "off", False),
        (1.0, "on", "unavailable", False),
        (1.0, "on", None, False),
        # The valve unavailable or missing.
        (1.0, "unavailable", "on", False),
        (1.0, None, "on", False),
        # A climate that shows no duty (over_climate): the valve and the helper decide.
        (..., "on", "on", True),
        (None, "on", "on", True),
        (..., "off", "on", False),
        (..., "on", "off", False),
        # A duty that is no number is no full call: a string, True (a bool is an int in Python),
        # a list, NaN.
        ("1.0", "on", "on", False),
        ("unknown", "on", "on", False),
        (True, "on", "on", False),
        ([1.0], "on", "on", False),
        (float("nan"), "on", "on", False),
    ],
)
async def test_living_calls_only_on_its_own_call(
    runner: Any, duty: Any, valve: str | None, helper: str | None, calls: bool
) -> None:
    cutoff = runner("cutoff")
    assert await cutoff.living_calls(_living(cutoff, duty, valve, helper)) is calls


async def test_living_calls_reads_the_living_room_s_valve_not_another_s(runner: Any) -> None:
    """Another room's valve on and its duty full do not make the living room's call."""
    cutoff = runner("cutoff")
    r = _living(cutoff, 0.18, "off", "on")
    r.states["climate.zone_other"] = {"state": "heat", "attributes": {"on_percent": 1.0}}
    r.states["switch.boiler_sim_zone_other_valve"] = {"state": "on", "attributes": {}}
    assert await cutoff.living_calls(r) is False


async def test_living_calls_without_the_climate_entity_rests_on_the_valve_and_the_helper(
    runner: Any,
) -> None:
    """A climate that is missing shows no duty, as an over_climate does: the valve and VT's
    helper decide, both needed."""
    cutoff = runner("cutoff")
    assert await cutoff.living_calls(_living(cutoff, 1.0, "on", "on", climate=False)) is True
    assert await cutoff.living_calls(_living(cutoff, 1.0, "off", "on", climate=False)) is False
    assert await cutoff.living_calls(_living(cutoff, 1.0, "on", "off", climate=False)) is False
    assert await cutoff.living_calls(_living(cutoff, 1.0, None, None, climate=False)) is False


async def test_room_calls_fails_with_a_clear_note_while_only_the_helper_is_on(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L64 as the scenario meets it: VT's helper on from another room and the living room's duty
    low — ``room_calls`` fails after the wait, its note naming the duty, the valve and the
    helper, and the room was put under its target first."""
    from types import SimpleNamespace

    cutoff = runner("cutoff")
    notes: list[tuple[bool, str]] = []
    sims: list[tuple[Any, ...]] = []

    async def sim(*args: Any, **kwargs: Any) -> None:
        sims.append((args, kwargs))

    async def until(check: Any, wait: float, step: float) -> float | None:
        assert wait == cutoff.VT_CALLS_S + cutoff.FULL_CALL_S
        return 0.0 if await check() else None

    def check(cond: bool, what: str) -> bool:
        notes.append((bool(cond), what))
        return bool(cond)

    entities = _living(cutoff, 0.18, "off", "on")
    r = SimpleNamespace(
        ha=SimpleNamespace(state=entities.state, until=until), s=entities.s, sim=sim, check=check
    )
    monkeypatch.setattr(cutoff, "living_target", lambda: 21.0)
    assert await cutoff.room_calls(r) is False
    assert sims == [
        (("set_room_temperature",), {"zone": cutoff.LIVING, "temperature": 21.0 - cutoff.CALLING_K})
    ]
    ((ok, note),) = notes
    assert not ok
    assert "duty 0.18" in note
    assert "valve off" in note
    assert "helper on" in note


def _clocked_room_calls(
    cutoff: Any, monkeypatch: pytest.MonkeyPatch, call_at: Any
) -> tuple[Any, list[bool], list[tuple[bool, str]]]:
    """``room_calls``'s runner with a clock and a call under the test's control: ``until`` polls
    every ``step`` seconds of the fake clock; the living room's call at each read is
    ``call_at(seconds since the start)``. Returns the runner, the answers ``held`` gave, and the
    checks recorded."""
    from types import SimpleNamespace

    now = [1_000_000.0]
    start = now[0]
    answers: list[bool] = []
    notes: list[tuple[bool, str]] = []

    async def living_calls(r: Any) -> bool:
        return bool(call_at(now[0] - start))

    async def until(check: Any, wait: float, step: float) -> float | None:
        waited = 0.0
        while waited <= wait:
            answer = await check()
            answers.append(answer)
            if answer:
                return waited
            now[0] += step
            waited += step
        return None

    async def sim(*args: Any, **kwargs: Any) -> None:
        pass

    def check(cond: bool, what: str) -> bool:
        notes.append((bool(cond), what))
        return bool(cond)

    entities = _living(cutoff, 1.0, "on", "on")
    r = SimpleNamespace(
        ha=SimpleNamespace(state=entities.state, until=until), s=entities.s, sim=sim, check=check
    )
    monkeypatch.setattr(cutoff, "living_calls", living_calls)
    monkeypatch.setattr(cutoff, "living_target", lambda: 21.0)
    monkeypatch.setattr(cutoff, "time", SimpleNamespace(time=lambda: now[0]))
    return r, answers, notes


async def test_room_calls_passes_once_the_call_has_held_the_full_call_time(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A call present from the first read passes at FULL_CALL_S, not before."""
    cutoff = runner("cutoff")
    r, answers, notes = _clocked_room_calls(cutoff, monkeypatch, lambda t: True)
    assert await cutoff.room_calls(r) is True
    assert answers[-1] is True
    assert not any(answers[:-1])
    # Reads every 5 s from 0: the first answer that passes is the one at FULL_CALL_S.
    assert len(answers) == int(cutoff.FULL_CALL_S / 5) + 1
    assert [ok for ok, _ in notes] == [True]
    assert f"{cutoff.FULL_CALL_S:g} s in a row" in notes[0][1]


async def test_room_calls_does_not_pass_on_one_read_in_the_old_duty_s_on_part(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L52: the call true at one read, gone at the next and never back — no pass."""
    cutoff = runner("cutoff")
    r, answers, notes = _clocked_room_calls(cutoff, monkeypatch, lambda t: t < 1)
    assert await cutoff.room_calls(r) is False
    assert not any(answers)
    assert [ok for ok, _ in notes] == [False]


async def test_room_calls_counts_again_after_a_read_in_the_old_duty_s_on_part(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """True at 0 s, gone at 5 s, back from 10 s: the count starts at 10 s, so the pass is at
    10 s + FULL_CALL_S, not at FULL_CALL_S."""
    cutoff = runner("cutoff")
    r, answers, notes = _clocked_room_calls(cutoff, monkeypatch, lambda t: t < 1 or t >= 10)
    assert await cutoff.room_calls(r) is True
    assert not any(answers[:-1])
    assert len(answers) == int((10 + cutoff.FULL_CALL_S) / 5) + 1
    assert "(80 s)" in notes[0][1]


async def test_room_calls_counts_again_from_the_return_of_a_dropped_call(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The call holds 55 s (under FULL_CALL_S), drops for the reads at 60 s and is back at 65 s:
    the pass is FULL_CALL_S after 65 s, not at 70 s."""
    cutoff = runner("cutoff")
    assert cutoff.FULL_CALL_S > 60
    r, answers, notes = _clocked_room_calls(cutoff, monkeypatch, lambda t: t < 59 or t >= 64)
    assert await cutoff.room_calls(r) is True
    assert not any(answers[:-1])
    assert len(answers) == int((65 + cutoff.FULL_CALL_S) / 5) + 1
    assert "(135 s)" in notes[0][1]


async def test_room_calls_fails_where_the_call_never_holds_long_enough(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A call that drops for a read every 65 s never reaches FULL_CALL_S: a failed check."""
    cutoff = runner("cutoff")
    r, answers, notes = _clocked_room_calls(cutoff, monkeypatch, lambda t: t % 65 < 60)
    assert await cutoff.room_calls(r) is False
    assert not any(answers)
    assert [ok for ok, _ in notes] == [False]
