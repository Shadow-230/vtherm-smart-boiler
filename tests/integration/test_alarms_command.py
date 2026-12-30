"""The alarms and warnings for the VTherm Dashboard's Overview
(``docs/en/development/plans/plan-vd-vtherm-dashboard.md``, VD3): ``vtherm_smart_boiler/alarms``
answers the alarms active now — alarms above warnings, each with its reason — the ones that
cannot be judged, and the check points (the boiler link, the signals, the boiler's fault, the
pressure, control's state, the verdict), all from what the plugin already knows: no alarm logic
of its own, and unknown — never "OK" — where it does not know."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control import ControlAlarm
from custom_components.vtherm_smart_boiler.core.alarms import (
    RECENT_WINDOW,
    Alarm,
    AlarmKind,
    Level,
    Shortfall,
)
from custom_components.vtherm_smart_boiler.core.controller import ControlMode
from custom_components.vtherm_smart_boiler.core.diagnosis import (
    Diagnosis,
    DiagnosisResult,
    Reason,
    ReasonCode,
    ReasonKind,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.why import Fact, Unit, Why
from custom_components.vtherm_smart_boiler.websocket_api import async_setup_websocket

from .harness import BOILER_ENTITIES, FakeBoiler, analyse_now
from .test_alarms import LOW_WATER, set_pressure
from .test_control import (  # the rig fixture comes with them
    SIGNALS,
    Rig,
    add_entry,
    not_started,
    options,
    restorable,
    rig,  # noqa: F401
    set_up,
    start,
    start_with_stored,
    started,
)
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CHECKS = ["link", "signals", "boiler_fault", "pressure", "control", "verdict"]
PRESSURE = BOILER_ENTITIES[Signal.PRESSURE]


async def alarms(rig: Rig, hass_ws_client: Any) -> dict[str, Any]:
    """The command's answer, on a connection of its own: the rig's clock moves in jumps a
    connection left open does not outlive."""
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("alarms")
    assert reply["success"] is True, reply
    result: dict[str, Any] = reply["result"]
    assert set(result) == {"alarms", "unknown", "shortfalls", "checks"}
    assert [check["key"] for check in result["checks"]] == CHECKS
    for check in result["checks"]:
        assert set(check) == {"key", "state", "codes", "value"}
        assert check["state"] in {"ok", "problem", "unknown", "off", "not_set_up"}
    return result


def check(result: dict[str, Any], key: str) -> dict[str, Any]:
    return next(found for found in result["checks"] if found["key"] == key)


async def with_pressure_and_fault(rig: Rig) -> None:
    """Control through the gateway, with the water pressure (1.5 bar) and the boiler's own
    low-water-pressure fault (off) mapped, "add water" below 0.8 bar."""
    rig.boiler = FakeBoiler(rig.hass, (*SIGNALS, Signal.PRESSURE))
    set_pressure(rig, 1.5)
    rig.hass.states.async_set(LOW_WATER, "off")
    rig.live()
    entry_options = options(rig.zones)
    entry_options["signals"][Signal.PRESSURE.value] = PRESSURE
    entry_options["signals"][Signal.LOW_PRESSURE_FAULT.value] = LOW_WATER
    entry_options["monitor"] = entry_options["monitor"] | {"add_water_below": 0.8}
    await set_up(rig, add_entry(rig, entry_options))


async def test_nothing_running_answers_not_running(hass: Any, hass_ws_client: Any) -> None:
    async_setup_websocket(hass)
    client = await connect(hass, hass_ws_client)
    reply = await client.ask("alarms")
    assert reply["success"] is False
    assert reply["error"]["code"] == "not_running"


async def test_none_active_is_all_well(rig: Rig, hass_ws_client: Any) -> None:
    await start(rig)
    result = await alarms(rig, hass_ws_client)
    assert result["alarms"] == []
    assert check(result, "link")["state"] == "ok"
    assert check(result, "signals") == {"key": "signals", "state": "ok", "codes": [], "value": None}
    # Neither the pressure nor a fault of the boiler's is mapped here: not set up, not "OK".
    assert check(result, "boiler_fault")["state"] == "not_set_up"
    assert check(result, "pressure")["state"] == "not_set_up"
    # Control set up and switched off: off, with its mode.
    assert check(result, "control") == {
        "key": "control", "state": "off", "codes": ["disabled"], "value": None,
    }  # fmt: skip

    await rig.switch(True)
    await rig.advance(60)
    result = await alarms(rig, hass_ws_client)
    assert result["alarms"] == []
    assert check(result, "control") == {
        "key": "control", "state": "ok", "codes": ["heating"], "value": None,
    }  # fmt: skip


SAMPLES = ("samples", "samples_needed", "samples_window", "samples_hours")


def entity_of(rig: Rig, key: str) -> str:
    """The entity of one of the plugin's own keys."""
    assert rig.entry is not None
    found = er.async_get(rig.hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{rig.entry.entry_id}_{key}"
    )
    assert found is not None
    return found


async def test_an_alarm_above_a_warning(rig: Rig, hass_ws_client: Any) -> None:
    """The plugin's own levels (the journal's): a monitor alarm by its level, the long burn and
    the outdoor sensor warnings, control's alarms alarms. Alarms first, then warnings, each by
    key; the reason, the limit (in Home Assistant's unit) and the evidence with each. An alarm
    that cannot be judged is listed apart — only one whose entity this run has."""
    await with_pressure_and_fault(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    data = coordinator.data
    coordinator.data = replace(
        data,
        alarms={
            AlarmKind.FLUE_GAS_HIGH: Alarm(
                AlarmKind.FLUE_GAS_HIGH, True, Level.WARNING, value=92.0, limit=90.0
            ),
            AlarmKind.PRESSURE_LOW: Alarm(
                AlarmKind.PRESSURE_LOW, True, Level.ALARM, value=0.5, limit=0.8, reason="held"
            ),
            AlarmKind.UNSTABLE_IGNITION: Alarm(AlarmKind.UNSTABLE_IGNITION, False),
            # I31.10: short of still readings in the recent window.
            AlarmKind.PRESSURE_FALLING: Alarm(
                AlarmKind.PRESSURE_FALLING,
                None,
                limit=0.2,
                reason="unknown_input",
                shortfall=Shortfall(RECENT_WINDOW, 7, 15, 72.0),
            ),
            # Not set up here (no circuit maximum): no entity, so not listed as unknown.
            AlarmKind.CIRCUIT_TOO_HOT: Alarm(AlarmKind.CIRCUIT_TOO_HOT, None),
        },
    )
    coordinator.whys["alarm_pressure_low"] = Why(facts=(Fact("flow", 42.0, Unit.TEMPERATURE),))
    result = await alarms(rig, hass_ws_client)
    assert [(a["key"], a["level"]) for a in result["alarms"]] == [
        ("alarm_pressure_low", "alarm"),
        ("alarm_flue_gas_high", "warning"),
    ]
    low, flue = result["alarms"]
    assert set(low) == {"key", "level", "entity_id", "reason", "finding", "limit", "since", "why"}
    assert (low["reason"], low["limit"], low["finding"]) == ("held", 0.8, None)
    assert low["why"] == {"facts": [["flow", 42.0, "temperature"]], "rows": []}
    assert (flue["reason"], flue["limit"], flue["why"]) == (None, 90.0, None)
    assert "alarm_pressure_falling" in result["unknown"]
    assert "alarm_circuit_too_hot" not in result["unknown"]
    # I31.10: what it lacks, for it alone — the other unknown ones have no samples to count.
    assert result["shortfalls"] == {
        "alarm_pressure_falling": {"window": "recent", "samples": 7, "needed": 15, "hours": 72.0}
    }
    coordinator.async_update_listeners()
    await rig.hass.async_block_till_done()
    falling = rig.hass.states.get(entity_of(rig, "alarm_pressure_falling"))
    assert falling is not None
    assert {k: falling.attributes.get(k) for k in SAMPLES} == {
        "samples": 7, "samples_needed": 15, "samples_window": "recent", "samples_hours": 72,
    }  # fmt: skip
    low_state = rig.hass.states.get(entity_of(rig, "alarm_pressure_low"))
    assert low_state is not None
    assert not set(SAMPLES) & set(low_state.attributes)
    assert low["entity_id"] is not None  # its entity, for its own name

    # A control alarm is an alarm, before the monitor's alarms by its key.
    assert coordinator.control is not None
    status = coordinator.control.status
    coordinator.control._status = replace(status, alarms=(ControlAlarm.COMMANDS_LOST,))
    result = await alarms(rig, hass_ws_client)
    assert [(a["key"], a["level"]) for a in result["alarms"]] == [
        ("alarm_commands_lost", "alarm"),
        ("alarm_pressure_low", "alarm"),
        ("alarm_flue_gas_high", "warning"),
    ]
    assert check(result, "control")["state"] == "problem"


async def test_each_check_point(rig: Rig, hass_ws_client: Any) -> None:
    await with_pressure_and_fault(rig)
    result = await alarms(rig, hass_ws_client)
    assert check(result, "pressure") == {
        "key": "pressure", "state": "ok", "codes": [], "value": 1.5,
    }  # fmt: skip
    assert check(result, "boiler_fault") == {
        "key": "boiler_fault", "state": "ok", "codes": [], "value": None,
    }  # fmt: skip

    # The pressure under "add water" for five minutes, and the boiler's own fault on.
    set_pressure(rig, 0.5)
    rig.hass.states.async_set(LOW_WATER, "on")
    await rig.advance(400)
    result = await alarms(rig, hass_ws_client)
    pressure = check(result, "pressure")
    assert (pressure["state"], pressure["value"]) == ("problem", 0.5)
    assert "alarm_pressure_low" in pressure["codes"]
    assert check(result, "boiler_fault") == {
        "key": "boiler_fault", "state": "problem", "codes": ["low_pressure_fault"], "value": None,
    }  # fmt: skip
    assert "alarm_pressure_low" in [a["key"] for a in result["alarms"]]

    # The flame not reported: the boiler link and the signals say which.
    rig.flame_reported = False
    rig.hass.states.async_set(rig.boiler.entity(Signal.FLAME), "unavailable")
    await rig.advance(30)
    result = await alarms(rig, hass_ws_client)
    assert check(result, "link")["state"] == "problem"
    assert "flame" in check(result, "link")["codes"]
    assert check(result, "signals")["state"] == "problem"
    assert "flame" in check(result, "signals")["codes"]


async def _refuse(rig: Rig, monkeypatch: pytest.MonkeyPatch, *blockers: str) -> None:
    """Control's own look at what keeps it from running finds ``blockers`` too from now on."""
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    monkeypatch.setattr(unit, "_run_blockers", lambda _now: list(blockers))
    await rig.advance(60)


async def test_control_that_a_blocker_keeps_from_running_is_a_problem_never_ok(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Control switched on, with no alarm of its own: a blocker — or two — is a problem the check
    point names after its mode; fine again once it is gone. Home Assistant starting alone passes
    by itself: not known, and named."""
    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert check(await alarms(rig, hass_ws_client), "control")["state"] == "ok"

    await _refuse(rig, monkeypatch, "vt_central_boiler_not_set")
    result = await alarms(rig, hass_ws_client)
    assert result["alarms"] == []
    assert check(result, "control") == {
        "key": "control",
        "state": "problem",
        "codes": ["not_allowed", "vt_central_boiler_not_set"],
        "value": None,
    }

    await _refuse(rig, monkeypatch, "ha_starting", "monitor_failed")
    found = check(await alarms(rig, hass_ws_client), "control")
    assert found["state"] == "problem"
    assert found["codes"] == ["not_allowed", "ha_starting", "monitor_failed"]

    await _refuse(rig, monkeypatch, "ha_starting")
    found = check(await alarms(rig, hass_ws_client), "control")
    assert (found["state"], found["codes"]) == ("unknown", ["not_allowed", "ha_starting"])

    # VT may never hand its thermostats over: a problem once Home Assistant runs.
    await _refuse(rig, monkeypatch, "vt_central_boiler_unknown")
    found = check(await alarms(rig, hass_ws_client), "control")
    assert found["state"] == "problem"
    assert found["codes"] == ["not_allowed", "vt_central_boiler_unknown"]

    await _refuse(rig, monkeypatch)
    found = check(await alarms(rig, hass_ws_client), "control")
    assert found["state"] == "ok"
    assert len(found["codes"]) == 1


async def test_control_at_home_assistants_own_start_is_not_known_never_a_problem(
    rig: Rig, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    """A real start with control on and no command to restore: Home Assistant starting, and VT's
    settings not known, as VT hands its thermostats over only at its end. Both are named, neither
    is a problem; once both are over, control's own state is told again."""
    rig.hass.set_state(CoreState.starting)
    rig.zones.withdraw()
    not_started(rig)
    stored = restorable(rig, controlling=False, last_command=None)
    await start_with_stored(rig, hass_storage, stored, "0.2.2")
    await rig.advance(10)
    found = check(await alarms(rig, hass_ws_client), "control")
    assert found["state"] == "unknown"
    assert found["codes"][0] == "not_allowed"
    assert set(found["codes"][1:]) == {"ha_starting", "vt_central_boiler_unknown"}

    rig.hass.set_state(CoreState.running)
    rig.zones.hand_over()
    started(rig)
    await rig.advance(60)
    found = check(await alarms(rig, hass_ws_client), "control")
    assert "not_allowed" not in found["codes"]


async def test_a_blocker_while_control_is_off_leaves_the_check_point_off(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user's own "off" is no fault: the blocker is told once control is switched on."""
    await start(rig)
    await _refuse(rig, monkeypatch, "vt_central_boiler_not_set")
    found = check(await alarms(rig, hass_ws_client), "control")
    assert (found["state"], found["codes"]) == ("off", ["disabled"])


async def test_control_handed_back_for_good_is_a_problem_also_once_its_alarm_is_gone(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The boiler given back until control is switched off and on: the check point names the alarm
    that did it, whether or not that alarm is still on."""
    await start(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    status = unit.status
    for raised in (frozenset({ControlAlarm.OUTSIDE_CHANGE}), frozenset()):
        unit._status = replace(
            status,
            enabled=True,
            mode=ControlMode.HANDED_BACK,
            latched_by=("outside_change",),
            alarms=raised,
        )
        found = check(await alarms(rig, hass_ws_client), "control")
        assert (found["state"], found["codes"]) == ("problem", ["handed_back", "outside_change"])


async def test_unknown_data_is_unknown_never_ok(rig: Rig, hass_ws_client: Any) -> None:
    await with_pressure_and_fault(rig)
    set_pressure(rig, None)
    rig.hass.states.async_set(LOW_WATER, "unavailable")
    await rig.advance(30)
    result = await alarms(rig, hass_ws_client)
    assert check(result, "pressure") == {
        "key": "pressure", "state": "unknown", "codes": [], "value": None,
    }  # fmt: skip
    # Unknown counts as no fault for control; here it is unknown, not "OK".
    assert check(result, "boiler_fault")["state"] == "unknown"
    assert check(result, "verdict")["state"] == "unknown"  # no analysis to go on yet

    # No look at the boiler at all yet: every check from the monitor unknown, nothing raised.
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    coordinator.data = None
    result = await alarms(rig, hass_ws_client)
    assert result["alarms"] == []
    for key in ("link", "signals", "boiler_fault", "pressure", "verdict"):
        assert check(result, key)["state"] == "unknown", key


async def found_problems(rig: Rig) -> None:
    """The monitor's diagnosis "worth a look", with two problems and a finding that is none."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    await analyse_now(coordinator)
    data = coordinator.data
    analysis = data.analysis or coordinator.analysis
    assert analysis is not None
    reasons = (
        Reason(ReasonCode.FREQUENT_STARTS, ReasonKind.PROBLEM, 4.0, 3.0),
        Reason(ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER, ReasonKind.INFO, 0.5, 0.3),
        Reason(ReasonCode.START_LOSS_HIGH, ReasonKind.PROBLEM, 0.012, 0.01),
    )
    found = DiagnosisResult(Diagnosis.WORTH_A_LOOK, reasons)
    coordinator.data = replace(data, analysis=replace(analysis, diagnosis=found))


async def test_a_diagnosis_worth_a_look_names_its_problems(rig: Rig, hass_ws_client: Any) -> None:
    """I31.2 (the owner, 2026-12-11): the Overview says where to look — the diagnosis's check
    point names, after its verdict, the problems it found, never a finding that is none."""
    await start(rig)
    await found_problems(rig)
    result = await alarms(rig, hass_ws_client)
    assert check(result, "verdict") == {
        "key": "verdict",
        "state": "problem",
        "codes": ["worth_a_look", "frequent_starts", "start_loss_high"],
        "value": None,
    }
