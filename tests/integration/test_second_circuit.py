"""W32, step 10 (R6.3) through ``control.py``: a circuit the boiler mixes itself — what is written
to which entity, in which order, and what never is, over ESPHome and on EMS-ESP without the
boiler's control unit. Written from the plan (R6.3, "After the approval", "Layout 6") and the
interface sheet, not from the code.

The house: radiators on circuit 1, a floor on circuit 2 with a fixed water of 32 °C, at most 40.
"""

# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler import second_drive

from .second_circuit_support import (
    ACTIVE,
    CH,
    EMS_ESP,
    ESPHOME,
    EXCESS,
    FLOOR_MAX,
    FLOOR_NAME,
    FLOOR_WATER,
    FLOW,
    LOWEST,
    PRESENT,
    RELEASE,
    SWITCH2,
    WATER2,
    Second,
    control_store,
    controlling,
    devices,
    floor_circuit,
    held,
    house,
    lost,
    room,
    second_options,
    second_state,
    second_writes,
    to,
    until,
    writes,
)
from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    START,
    STRAIGHT_CIRCUIT,
    Rig,
    add_current_entry,
    issue,
    options,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    vt_central_boiler,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

BOTH = pytest.mark.parametrize("connection", [ESPHOME, EMS_ESP])
GIVEN_BACK = {
    # The lowest water, the switch on, then the release, never above the floor's highest.
    ESPHOME: [(WATER2, LOWEST), (SWITCH2, True), (WATER2, RELEASE)],
    # The lowest water; the module's pump is left running, and nothing takes the circuit over.
    EMS_ESP: [(WATER2, LOWEST)],
}


@pytest.fixture(autouse=True)
def _no_wait_for_a_late_report(monkeypatch: pytest.MonkeyPatch) -> None:
    """A stop waits up to ``STOP_REPORT_WAIT_S`` for a device that reports late; under the
    frozen clock of these tests that wait would never end."""
    monkeypatch.setattr(control_module, "STOP_REPORT_WAIT_S", 0.0)


def nothing_unsafe(rig: Rig) -> None:
    """What must hold in every test: no water above the floor's highest to circuit 2, nothing to
    what the boiler only reports, and no service control did not declare."""
    assert all(value <= FLOOR_MAX for value in to(rig, WATER2))
    assert not to(rig, PRESENT, ACTIVE)
    assert rig.entry is not None
    if (control := getattr(rig.entry, "runtime_data", None)) is not None:
        allowed = control.control.allowed_services | {("weather", "get_forecasts")}
        assert rig.plugin_calls() <= allowed


# --- control takes both circuits ---


async def test_over_esphome_circuit_1_goes_first_then_circuit_2_s_water_then_its_switch(
    rig: Rig,
) -> None:
    await house(rig, ESPHOME)
    await rig.advance(20)
    sent = writes(rig)
    assert [e for e, _value in sent[:2]] == [FLOW, CH] or [e for e, _ in sent[:2]] == [CH, FLOW]
    assert sent[2:4] == [(WATER2, FLOOR_WATER), (SWITCH2, True)]
    assert to(rig, FLOW)[0] == EXPECTED  # the floor's water has no part in circuit 1's
    assert second_state(rig) == {
        "circuit": "floor",
        "phase": "heating",
        "target": FLOOR_WATER,
        "read_back": FLOOR_WATER,
        "fault": None,
    }
    assert lost(rig) == "off"
    nothing_unsafe(rig)


async def test_on_ems_esp_the_pump_waits_for_the_module_to_report_the_water(rig: Rig) -> None:
    """The pump's command carries the setpoint last reported: sent before, it would bring the old
    one back."""
    module = await house(rig, EMS_ESP, device={"late": True})
    await rig.advance(40)
    assert writes(rig)[0][0] == FLOW
    assert to(rig, WATER2)[0] == FLOOR_WATER
    assert not to(rig, SWITCH2)
    assert second_state(rig)["phase"] == "waiting"
    module.report()
    await rig.advance(20)
    assert to(rig, SWITCH2) == [True]
    assert second_state(rig)["phase"] == "heating"
    nothing_unsafe(rig)


@BOTH
async def test_with_control_off_nothing_is_written_to_either_circuit(
    rig: Rig, connection: str
) -> None:
    await house(rig, connection, control=False)
    await rig.advance(600)
    assert writes(rig) == []


@BOTH
async def test_only_the_floor_calling(rig: Rig, connection: str) -> None:
    """ESPHome: circuit 1's heating off, circuit 2's on, and circuit 1 never asked for the floor's
    sake. EMS-ESP: nobody else tells the boiler what the module needs, so it is asked for the
    floor's water and the excess."""
    devices(rig)
    room(rig, "living", False)
    await set_up(rig, add_current_entry(rig, second_options(rig, connection)))
    await rig.switch(True)
    await rig.advance(120)
    assert (to(rig, WATER2)[-1], to(rig, SWITCH2)[-1]) == (FLOOR_WATER, True)
    if connection == ESPHOME:
        assert set(to(rig, CH)) == {False}
    else:
        assert to(rig, FLOW)[-1] == FLOOR_WATER + EXCESS
    nothing_unsafe(rig)


@BOTH
async def test_only_the_radiators_calling_never_switches_the_floor_s_circuit_on(
    rig: Rig, connection: str
) -> None:
    devices(rig)
    room(rig, "bath", False)
    await set_up(rig, add_current_entry(rig, second_options(rig, connection)))
    await rig.switch(True)
    await rig.advance(600)
    assert True not in to(rig, SWITCH2)
    assert to(rig, FLOW)[-1] == EXPECTED
    assert second_state(rig)["phase"] == "idle"
    nothing_unsafe(rig)


@BOTH
async def test_the_floor_s_room_no_longer_calling_switches_its_circuit_off_alone(
    rig: Rig, connection: str
) -> None:
    await house(rig, connection)
    await rig.advance(60)
    assert to(rig, SWITCH2)[-1] is True
    room(rig, "bath", False)
    await until(rig, lambda: to(rig, SWITCH2)[-1] is False, 1200)
    assert controlling(rig)
    assert to(rig, FLOW)[-1] == EXPECTED
    if connection == ESPHOME:
        assert to(rig, CH)[-1] is True
    room(rig, "bath", True)
    await rig.advance(60)
    assert to(rig, SWITCH2)[-1] is True
    assert lost(rig) == "off"
    nothing_unsafe(rig)


async def test_vt_not_calling_leaves_both_circuits_off_whichever_room_calls(rig: Rig) -> None:
    devices(rig)
    rig.zones.set_helper("off")
    await set_up(rig, add_current_entry(rig, second_options(rig, ESPHOME)))
    await rig.switch(True)
    await rig.advance(600)
    assert True not in to(rig, SWITCH2)
    assert True not in to(rig, CH)
    nothing_unsafe(rig)


async def test_vt_ending_its_call_switches_both_circuits_off(rig: Rig) -> None:
    await house(rig, ESPHOME)
    await rig.advance(60)
    rig.zones.set_helper("off")
    await rig.advance(300)
    assert to(rig, SWITCH2)[-1] is False
    assert to(rig, CH)[-1] is False
    assert lost(rig) == "off"


async def test_vt_calling_with_no_room_calling_after_a_start_enables_both(rig: Rig) -> None:
    devices(rig)
    room(rig, "living", False)
    room(rig, "bath", False)
    rig.zones.set_helper("on")
    await set_up(rig, add_current_entry(rig, second_options(rig, ESPHOME)))
    await rig.switch(True)
    await rig.advance(300)
    assert to(rig, SWITCH2)[-1] is True
    assert to(rig, CH)[-1] is True


async def test_vt_calling_once_the_rooms_have_paused_keeps_the_circuits_enabled_last(
    rig: Rig,
) -> None:
    """The burner is not switched off and on with the rooms' cycles."""
    await house(rig, ESPHOME)
    await rig.advance(60)
    room(rig, "living", False)
    room(rig, "bath", False)
    rig.zones.set_helper("on")
    await rig.advance(3600)
    assert False not in to(rig, SWITCH2)
    assert False not in to(rig, CH)


# --- circuit 1 beside a circuit 2 that fails ---

TROUBLES: dict[str, dict[str, Any]] = {
    "none": {},
    "keeps_its_own": {"keeps": 45.0},
    "shows_nothing": {"keeps": "unknown"},
    "nan": {"keeps": "nan"},
    "zero": {"keeps": 0.0},
    "refuses_water": {"fails": {"set_value"}},
    "refuses_switch": {"fails": {"turn_on", "turn_off"}},
    "never_runs": {"runs": False},
    "unavailable": {"available": False},
}


async def _circuit_1(rig: Rig, trouble: dict[str, Any]) -> list[tuple[int, str, float | bool]]:
    """Circuit 1's writes by the step they went out at, with circuit 2's device in trouble."""
    await house(rig, ESPHOME, control=False, device=copy.deepcopy(trouble))
    assert rig.entry is not None
    found: list[tuple[int, str, float | bool]] = []
    seen = len(writes(rig))
    await rig.switch(True)
    for step in range(90):
        found += [(step, e, v) for e, v in writes(rig, seen) if e in (FLOW, CH)]
        seen = len(writes(rig))
        if step == 45:
            rig.outdoor = -3.0  # the curve moves while circuit 2 fails
        await rig.advance(10)
    await rig.switch(False)
    assert await rig.hass.config_entries.async_remove(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.outdoor = 5.0
    rig.live()
    return found


@pytest.mark.parametrize("trouble", [t for t in TROUBLES if t != "none"])
async def test_over_esphome_circuit_1_is_the_same_write_for_write_whatever_circuit_2_does(
    rig: Rig, trouble: str
) -> None:
    alone = await _circuit_1(rig, {})
    assert {entity for _step, entity, _value in alone} == {FLOW, CH}
    assert await _circuit_1(rig, TROUBLES[trouble]) == alone


# --- the boiler's water on EMS-ESP ---


async def test_on_ems_esp_the_boiler_is_never_below_the_floor_s_need_while_it_calls(
    rig: Rig,
) -> None:
    rig.outdoor = 18.0  # the radiators' curve far below the floor's need
    rig.live()
    await house(rig, EMS_ESP)
    await rig.advance(900)
    assert set(to(rig, FLOW)) == {FLOOR_WATER + EXCESS}
    nothing_unsafe(rig)


async def test_on_ems_esp_given_back_the_boiler_is_capped_until_the_lowest_water_is_reported(
    rig: Rig,
) -> None:
    """Nothing takes the circuit over: the lowest water, the pump left on, and the boiler's water
    at or below the floor's highest until the module's own report confirms the lowest water."""
    rig.outdoor = -10.0
    rig.live()
    module = await house(rig, EMS_ESP)
    await rig.advance(900)
    assert to(rig, FLOW)[-1] > FLOOR_MAX  # the radiators' curve
    module.keeps = 45.0  # the module goes back to a value of its own
    module.says(45.0)
    await until(rig, lambda: lost(rig) == "on")
    seen = len(writes(rig))
    await rig.advance(300)
    assert to(rig, FLOW, since=seen)
    assert max(to(rig, FLOW, since=seen)) <= FLOOR_MAX
    assert set(to(rig, WATER2, since=seen)) == {LOWEST}
    assert set(to(rig, SWITCH2)) == {True}  # never off
    assert controlling(rig)
    module.keeps = None
    module.says(LOWEST)
    await rig.advance(1800)  # back up at the ramp
    assert to(rig, FLOW)[-1] > FLOOR_MAX
    assert lost(rig) == "on"
    nothing_unsafe(rig)


# --- control lets go ---


async def _holding(rig: Rig, connection: str, **changes: Any) -> tuple[Second, int]:
    device = await house(rig, connection, **changes)
    await rig.advance(60)
    assert second_state(rig)["phase"] == "heating"
    return device, len(writes(rig))


def _handed_back_after_circuit_1(rig: Rig, connection: str, since: int) -> None:
    """Circuit 1's own hand-back whole, then circuit 2's, in the plan's order, and no more."""
    sent = writes(rig, since)
    first = [n for n, (entity, _value) in enumerate(sent) if entity in (FLOW, CH)]
    second = [n for n, (entity, _value) in enumerate(sent) if entity in (WATER2, SWITCH2)]
    assert max(first) < min(second)
    assert second_writes(rig, since) == GIVEN_BACK[connection]


@BOTH
async def test_switched_off_circuit_2_is_handed_back_after_circuit_1(
    rig: Rig, connection: str
) -> None:
    _device, seen = await _holding(rig, connection)
    await rig.switch(False)
    _handed_back_after_circuit_1(rig, connection, seen)
    done = len(second_writes(rig))
    await rig.advance(600)
    assert len(second_writes(rig)) == done  # and is let alone
    assert "held" not in control_store(rig).get("second_circuit", {})
    nothing_unsafe(rig)


@BOTH
@pytest.mark.parametrize("how", ["unload", "stop"])
async def test_an_unload_and_home_assistant_s_stop_hand_it_back(
    rig: Rig, connection: str, how: str
) -> None:
    _device, seen = await _holding(rig, connection)
    assert rig.entry is not None
    if how == "unload":
        assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    else:
        await rig.hass.async_stop()
    _handed_back_after_circuit_1(rig, connection, seen)


@BOTH
async def test_a_reload_hands_it_back_and_takes_it_again(rig: Rig, connection: str) -> None:
    _device, seen = await _holding(rig, connection)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.advance(60)
    sent = second_writes(rig, seen)
    back = GIVEN_BACK[connection]
    assert sent[: len(back)] == back
    assert (WATER2, FLOOR_WATER) in sent[len(back) :]
    assert second_state(rig)["phase"] == "heating"
    assert lost(rig) == "off"


@BOTH
async def test_a_settings_save_hands_it_back_and_takes_it_anew(rig: Rig, connection: str) -> None:
    _device, seen = await _holding(rig, connection)
    assert rig.entry is not None
    changed = copy.deepcopy(dict(rig.entry.options))
    changed["circuits"][1]["water_temperature"] = 30
    rig.hass.config_entries.async_update_entry(rig.entry, options=changed)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(60)
    sent = second_writes(rig, seen)
    back = GIVEN_BACK[connection]
    assert sent[: len(back)] == back
    assert (WATER2, 30.0) in sent[len(back) :]
    assert (WATER2, FLOOR_WATER) not in sent[len(back) :]
    assert second_state(rig)["target"] == 30.0


async def test_the_circuit_removed_from_the_settings_is_handed_back_and_left(rig: Rig) -> None:
    _device, seen = await _holding(rig, ESPHOME)
    assert rig.entry is not None
    changed = copy.deepcopy(dict(rig.entry.options))
    del changed["circuits"][1]
    rig.hass.config_entries.async_update_entry(rig.entry, options=changed)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(300)
    assert second_writes(rig, seen) == GIVEN_BACK[ESPHOME]


@BOTH
async def test_a_blocker_that_ends_control_hands_circuit_2_back_too(
    rig: Rig, connection: str
) -> None:
    _device, seen = await _holding(rig, connection)
    vt_central_boiler(rig, False)  # VT's central boiler unticked
    await until(rig, lambda: not controlling(rig))
    await rig.advance(20)
    assert second_writes(rig, seen)[-len(GIVEN_BACK[connection]) :] == GIVEN_BACK[connection]
    nothing_unsafe(rig)


@BOTH
async def test_a_failing_hand_back_is_owed_and_made_again(rig: Rig, connection: str) -> None:
    device, _seen = await _holding(rig, connection)
    device.fails = {"set_value"}
    await rig.switch(False)
    assert "held" in control_store(rig)["second_circuit"]
    device.fails = set()
    seen = len(writes(rig))
    await rig.advance(60)
    assert second_writes(rig, seen) == GIVEN_BACK[connection]
    await rig.advance(60)
    assert "held" not in control_store(rig).get("second_circuit", {})


# --- a restart in the middle ---


CRASHED: dict[str, Any] = {"value": FLOOR_WATER, "on": True}


@BOTH
async def test_a_hold_is_stored_at_once_so_that_a_crash_is_handed_back(
    rig: Rig, connection: str
) -> None:
    await house(rig, connection)
    await rig.advance(10)
    kept = control_store(rig)["second_circuit"]["held"]
    assert (kept["setpoint"], kept["switch"], kept["target"]) == (WATER2, SWITCH2, FLOOR_WATER)


@BOTH
async def test_after_a_crash_with_control_off_the_hold_is_handed_back(
    rig: Rig, connection: str
) -> None:
    await house(
        rig, connection, control=False, stored={"held": held(connection)}, device=dict(CRASHED)
    )
    await rig.switch(False)
    await rig.advance(180)
    assert writes(rig) == second_writes(rig) == GIVEN_BACK[connection]
    assert "held" not in control_store(rig).get("second_circuit", {})


@BOTH
async def test_after_a_crash_with_control_on_it_is_never_switched_off_and_goes_on(
    rig: Rig, connection: str
) -> None:
    """Nothing of circuit 1's to give again: both are handed back first, as circuit 1 is today,
    then taken anew."""
    await house(rig, connection, stored={"held": held(connection)}, device=dict(CRASHED))
    await rig.advance(120)
    back = GIVEN_BACK[connection]
    assert second_writes(rig)[: len(back)] == back
    assert set(to(rig, WATER2)[len([w for w in back if w[0] == WATER2]) :]) == {FLOOR_WATER}
    assert False not in to(rig, SWITCH2)
    assert second_state(rig)["phase"] == "heating"


@BOTH
async def test_a_restart_that_gives_the_last_command_again_keeps_circuit_2_as_it_was(
    rig: Rig, connection: str
) -> None:
    """Circuit 1's last command goes out again at once, with no hand-back first; circuit 2 is held
    with it: nothing but its own water, and nothing new, until the rooms are recognised."""
    rig.hass.set_state(CoreState.starting)
    devices(rig, **CRASHED)
    for name in ("living", "bath"):
        rig.zones.set(name, "off", is_ready=None, specific_states=None)  # VT has not started them
    entry_options = second_options(rig, connection)
    entry_options["control"]["comfort_correction"] = False  # as every saved section answers it
    entry = add_current_entry(rig, entry_options)
    left = {
        "enabled": True,
        "controlling": True,
        "last_command": {"heating": True, "setpoint": 39.0, "at": START.timestamp()},
        "taken_with": copy.deepcopy(dict(entry.options["control"])),
        "second_circuit": {"held": held(connection)},
    }
    seed_stores(rig.storage, entry, left, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(70)
    assert set(to(rig, FLOW)) == {39.0}
    assert set(to(rig, WATER2)) <= {FLOOR_WATER}
    assert False not in to(rig, SWITCH2)
    rig.hass.set_state(CoreState.running)
    room(rig, "living", True)
    room(rig, "bath", True)
    await rig.advance(300)
    assert set(to(rig, WATER2)) == {FLOOR_WATER}
    assert False not in to(rig, SWITCH2)
    assert second_state(rig)["phase"] == "heating"
    assert lost(rig) == "off"


@BOTH
@pytest.mark.parametrize("on", [True, False])
async def test_a_hold_through_earlier_entities_is_handed_back_through_them(
    rig: Rig, connection: str, on: bool
) -> None:
    """The settings were changed while Home Assistant was off: the old entities get the hand-back,
    the new ones are the only ones set after it."""
    old = {"setpoint": "number.old_flow", "switch": "switch.old"}
    given: list[tuple[str, Any]] = []
    devices(rig)

    async def take(call: Any) -> None:
        entity = call.data["entity_id"]
        if call.service == "set_value":
            given.append((entity, call.data["value"]))
            rig.hass.states.async_set(
                entity, str(call.data["value"]), {"unit_of_measurement": "°C"}
            )
        else:
            given.append((entity, call.service == "turn_on"))
            rig.hass.states.async_set(entity, "on" if call.service == "turn_on" else "off")

    for domain, service in (("number", "set_value"), ("switch", "turn_on"), ("switch", "turn_off")):
        rig.hass.services.async_register(domain, service, take)
    rig.hass.states.async_set("number.old_flow", "32.0", {"unit_of_measurement": "°C"})
    rig.hass.states.async_set("switch.old", "on")
    entry = add_current_entry(rig, second_options(rig, connection))
    control_store(rig, entry)["second_circuit"] = {"held": held(connection, **old)}
    await set_up(rig, entry)
    await rig.switch(on)
    await rig.advance(180)
    back = [(e.replace(WATER2, "number.old_flow").replace(SWITCH2, "switch.old"), v)
            for e, v in GIVEN_BACK[connection]]  # fmt: skip
    assert [w for w in given if "old" in w[0]] == back
    assert ((WATER2, FLOOR_WATER) in given) is on
    assert "left" not in control_store(rig).get("second_circuit", {})


@pytest.mark.parametrize(
    "stored",
    [
        "held",
        [],
        7,
        {"held": "yes"},
        {"held": {}},
        {"held": held(ESPHOME, setpoint=None)},
        {"held": held(ESPHOME, switch="")},
        {"held": held(ESPHOME, device="opentherm_gw")},
        {"held": held(ESPHOME, lowest=None)},
        {"held": held(ESPHOME, lowest="nan")},
        {"left": {"setpoint": 5}},
        {"fault": "not_shown"},
        {"fault": {"reason": "no_such_reason", "circuit": "floor", "settings": "x"}},
        {"fault": {"reason": "not_shown", "circuit": "floor", "settings": "other settings"}},
    ],
    ids=str,
)
async def test_stored_state_that_cannot_be_read_never_stops_control(rig: Rig, stored: Any) -> None:
    await house(rig, ESPHOME, stored=stored)
    await rig.advance(60)
    assert controlling(rig)
    assert to(rig, FLOW)[0] == EXPECTED
    assert second_state(rig)["phase"] == "heating"
    assert set(to(rig, WATER2)) == {FLOOR_WATER}
    nothing_unsafe(rig)


@BOTH
@pytest.mark.parametrize("target", [None, "nan", "warm", 95.0, -5])
async def test_a_stored_water_that_is_wrong_is_never_sent(
    rig: Rig, connection: str, target: Any
) -> None:
    await house(
        rig, connection, stored={"held": held(connection, target=target)}, device=dict(CRASHED)
    )
    await rig.advance(60)
    assert set(to(rig, WATER2)) <= {FLOOR_WATER, LOWEST, RELEASE}
    assert to(rig, WATER2)[-1] == FLOOR_WATER
    nothing_unsafe(rig)


# --- the circuit given back alone, and what is told ---

FAULTS: list[tuple[str, dict[str, Any], str]] = [
    (ESPHOME, {"keeps": 45.0}, "not_shown"),
    (EMS_ESP, {"keeps": 45.0}, "not_shown"),
    (ESPHOME, {"runs": False}, "not_active"),
]


@pytest.mark.parametrize(("connection", "device", "reason"), FAULTS)
async def test_given_back_alone_it_is_told_everywhere_and_control_goes_on(
    rig: Rig, connection: str, device: dict[str, Any], reason: str
) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    from .test_llm import answer, expose, exposure

    found2 = await house(rig, connection, device=dict(device))
    took = await until(rig, lambda: lost(rig) == "on")
    assert took >= 120  # the time a write has to show
    assert controlling(rig)
    if connection == EMS_ESP:  # done only once the module reports the lowest water
        assert second_state(rig)["phase"] == "giving_back"
        found2.keeps = None
        found2.says(LOWEST)
    await rig.advance(30)
    assert second_state(rig)["phase"] == "given_back"
    assert second_state(rig)["fault"] == reason
    alarm = rig.state("binary_sensor", "alarm_second_circuit_lost")
    assert alarm.attributes["status"] == reason
    if connection == ESPHOME:
        assert second_writes(rig)[-3:] == GIVEN_BACK[ESPHOME]
        repair, severity = issue(rig, "second_circuit_lost"), ir.IssueSeverity.WARNING
        key = "second_circuit_lost"
    else:
        # The pump on once the module has reported the lowest water, never off.
        assert to(rig, WATER2)[-1] == LOWEST
        assert set(to(rig, SWITCH2)) == {True}
        repair, severity = issue(rig, "second_circuit_lost"), ir.IssueSeverity.ERROR
        key = "second_circuit_lost_module"
    assert repair is not None
    assert (repair.translation_key, repair.severity) == (key, severity)
    assert repair.translation_placeholders is not None
    assert repair.translation_placeholders["circuit"] == FLOOR_NAME
    assert repair.translation_placeholders["reason"] not in ("", reason)  # in words

    assert rig.entry is not None
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    told = (await answer(rig.hass, "boiler_status"))["control"]["second_circuit"]
    assert (told["circuit"], told["phase"], told["given_back_for"]) == (
        FLOOR_NAME,
        "given_back",
        reason,
    )
    assert told["given_back_for_text"] not in (None, "", reason)
    assert told["phase_text"] not in (None, "", "given_back")
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert found["control"]["status"]["second_circuit"]["fault"] == reason
    assert found["control"]["second_circuit"]["circuit_id"] == "floor"
    text = str(found)
    assert WATER2 not in text  # redacted, as every entity is
    assert SWITCH2 not in text
    assert "alarm_second_circuit_lost" in str(rig.entry.runtime_data.journal.entries)


async def test_without_such_a_circuit_nothing_of_it_is_told(rig: Rig) -> None:
    from .test_llm import answer, expose, exposure

    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    await rig.switch(True)
    await rig.advance(60)
    assert "second_circuit" not in rig.state("sensor", "control_state").attributes
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    assert "second_circuit" not in (await answer(rig.hass, "boiler_status"))["control"]


@BOTH
async def test_a_fault_lasts_until_control_is_switched_off_and_on(
    rig: Rig, connection: str
) -> None:
    device = await house(rig, connection, device={"keeps": 45.0})
    await until(rig, lambda: lost(rig) == "on")
    device.keeps = None
    device.says(LOWEST)
    seen = len(writes(rig))
    await rig.advance(3600)
    assert (WATER2, FLOOR_WATER) not in writes(rig, seen)
    assert lost(rig) == "on"
    await rig.switch(False)
    await rig.switch(True)
    await rig.advance(60)
    assert second_state(rig)["phase"] == "heating"
    assert to(rig, WATER2)[-1] == FLOOR_WATER
    assert lost(rig) == "off"
    assert issue(rig, "second_circuit_lost") is None


@BOTH
@pytest.mark.parametrize("changed", [False, True])
async def test_a_fault_survives_a_restart_and_ends_with_a_settings_change(
    rig: Rig, connection: str, changed: bool
) -> None:
    device = await house(rig, connection, device={"keeps": 45.0})
    await until(rig, lambda: lost(rig) == "on")
    device.keeps = None
    device.says(LOWEST)
    await rig.advance(30)
    seen = len(writes(rig))
    assert rig.entry is not None
    if changed:
        settings = copy.deepcopy(dict(rig.entry.options))
        settings["circuits"][1]["water_temperature"] = 31
        rig.hass.config_entries.async_update_entry(rig.entry, options=settings)
    else:
        assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    assert controlling(rig)
    assert ((WATER2, 31.0) in writes(rig, seen)) is changed
    assert (WATER2, FLOOR_WATER) not in writes(rig, seen)
    assert (lost(rig) == "off") is changed
    assert (issue(rig, "second_circuit_lost") is None) is changed


async def test_a_hot_water_draw_judges_nothing(rig: Rig) -> None:
    device, _seen = await _holding(rig, ESPHOME)
    rig.dhw = True
    device.runs = False
    device.says(60.0)
    await rig.advance(900)
    assert lost(rig) == "off"


async def test_an_error_of_the_plugin_s_own_gives_circuit_2_back_alone(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _device, seen = await _holding(rig, ESPHOME)

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(second_drive, "follow_second", broken)
    await rig.advance(120)
    assert second_writes(rig, seen)[:3] == GIVEN_BACK[ESPHOME]
    assert controlling(rig)
    assert second_state(rig)["fault"] == "internal_error"
    assert lost(rig) == "on"
    assert rig.state("binary_sensor", "alarm_control_error").state == "off"


# --- a write that fails, an entity out of reach, renamed or removed ---


@BOTH
async def test_a_water_that_cannot_be_written_never_switches_the_circuit_on(
    rig: Rig, connection: str
) -> None:
    device = await house(rig, connection, device={"fails": {"set_value"}})
    await rig.advance(60)
    assert len(to(rig, WATER2)) >= 3  # tried again at each step
    assert not to(rig, SWITCH2)
    assert rig.state("binary_sensor", "alarm_write_failed").state == "on"
    assert controlling(rig)
    assert to(rig, FLOW)
    device.fails = set()
    await rig.advance(40)
    assert to(rig, SWITCH2)[-1] is True
    assert rig.state("binary_sensor", "alarm_write_failed").state == "off"
    nothing_unsafe(rig)


@BOTH
@pytest.mark.parametrize("state", ["unavailable", "removed"])
async def test_an_entity_out_of_reach_is_not_written_and_costs_circuit_1_nothing(
    rig: Rig, connection: str, state: str
) -> None:
    device, _seen = await _holding(rig, connection)
    if state == "removed":
        rig.hass.states.async_remove(WATER2)
    else:
        device.available = False
        device.report()
    await rig.advance(20)
    seen = len(writes(rig))
    await rig.advance(600)
    assert not to(rig, WATER2, since=seen)
    assert controlling(rig)
    assert second_state(rig)["phase"] == "out_of_reach"
    device.available = True
    device.report()
    await rig.advance(60)
    assert second_state(rig)["phase"] == "heating"
    assert to(rig, WATER2)[-1] == FLOOR_WATER


@BOTH
async def test_an_entity_in_fahrenheit_gets_its_own_unit(rig: Rig, connection: str) -> None:
    attributes = {"unit_of_measurement": "°F", "min": 41, "max": 176, "step": 0.1}
    await house(rig, connection, device={"value": 68.0, "attributes": attributes})
    await rig.advance(60)
    assert to(rig, WATER2)[0] == pytest.approx(89.6)
    assert second_state(rig)["read_back"] == pytest.approx(FLOOR_WATER)
    assert second_state(rig)["phase"] == "heating"
    await rig.switch(False)
    assert max(to(rig, WATER2)) <= 104.0  # 40 °C


async def test_an_entity_in_no_temperature_unit_is_never_written(rig: Rig) -> None:
    attributes = {"unit_of_measurement": "%", "min": 0, "max": 100, "step": 1}
    await house(rig, ESPHOME, device={"attributes": attributes})
    await rig.advance(600)
    assert not to(rig, WATER2)
    assert True not in to(rig, SWITCH2)
    assert controlling(rig)
    assert second_state(rig)["fault"] == "no_value"


async def test_control_state_shows_the_water_in_home_assistant_s_unit(rig: Rig) -> None:
    from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await house(rig, ESPHOME)
    await rig.advance(60)
    assert second_state(rig)["target"] == pytest.approx(89.6)
    assert second_state(rig)["read_back"] == pytest.approx(89.6)


@BOTH
async def test_renamed_entities_are_followed_and_handed_back_under_their_new_names(
    rig: Rig, connection: str
) -> None:
    registry = er.async_get(rig.hass)
    registry.async_get_or_create("number", "test", "w", suggested_object_id="ch2_flow")
    registry.async_get_or_create("switch", "test", "s", suggested_object_id="ch2")
    device, _seen = await _holding(rig, connection)
    device.water, device.switch = "number.floor_flow", "switch.floor"
    registry.async_update_entity(WATER2, new_entity_id=device.water)
    registry.async_update_entity(SWITCH2, new_entity_id=device.switch)
    rig.hass.states.async_remove(WATER2)
    rig.hass.states.async_remove(SWITCH2)
    device.report()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry is not None
    circuit = rig.entry.options["circuits"][1]
    assert (circuit["second_setpoint"], circuit["second_switch"]) == (device.water, device.switch)
    seen = len(writes(rig))
    await rig.advance(400)
    assert to(rig, device.water, since=seen)
    assert not to(rig, WATER2, SWITCH2, since=seen)
    assert lost(rig) == "off"
    seen = len(writes(rig))
    await rig.switch(False)
    back = [(device.water if e == WATER2 else device.switch, v) for e, v in GIVEN_BACK[connection]]
    assert second_writes(rig, seen) == back


@pytest.mark.parametrize("entity", [WATER2, SWITCH2, PRESENT, ACTIVE])
async def test_an_entity_removed_from_home_assistant_is_told(rig: Rig, entity: str) -> None:
    registry = er.async_get(rig.hass)
    domain, name = entity.split(".")
    registry.async_get_or_create(domain, "test", name, suggested_object_id=name)
    await _holding(rig, ESPHOME)
    before = set(ir.async_get(rig.hass).issues)
    registry.async_remove(entity)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    new = set(ir.async_get(rig.hass).issues) - before
    placeholders = [str(ir.async_get(rig.hass).issues[key].translation_placeholders) for key in new]
    assert any(entity in text for text in placeholders)
    assert controlling(rig)


# --- the boiler says whether it has the circuit (ESPHome) ---


@pytest.mark.parametrize("says", ["off", "unknown", "unavailable", "2", None])
async def test_not_said_that_there_is_a_second_circuit_costs_circuit_1_nothing(
    rig: Rig, says: str | None
) -> None:
    """It never blocks control: circuit 1 goes on, circuit 2 gets nothing but its "off", is told
    after a while — a "no" as such, a missing word as one out of reach —, and is taken by itself
    once the boiler says that it has it."""
    assert rig.hass.state is CoreState.running
    device = await house(rig, ESPHOME, device={"present": says})
    await rig.advance(100)
    assert lost(rig) == "off"  # its interface may still be connecting
    await rig.advance(1800)
    assert controlling(rig)
    assert not rig.state("binary_sensor", "control").attributes["blockers"]
    assert to(rig, FLOW)[-1] == EXPECTED
    assert set(to(rig, CH)) == {True}
    assert set(second_writes(rig)) <= {(SWITCH2, False)}
    assert lost(rig) == "on"
    reason = "not_present" if says == "off" else "out_of_reach"
    assert second_state(rig)["fault"] == reason
    notice = issue(rig, "second_circuit_lost")
    assert notice is not None
    assert notice.translation_key == "second_circuit_out_of_reach"  # nothing was given back
    assert notice.translation_placeholders is not None
    assert notice.translation_placeholders["circuit"] == FLOOR_NAME
    assert notice.translation_placeholders["reason"] not in ("", reason)
    device.present = "on"
    device.report()
    await rig.advance(60)
    assert (device.value, device.on) == (FLOOR_WATER, True)
    assert second_state(rig)["phase"] == "heating"
    assert lost(rig) == "off"
    assert issue(rig, "second_circuit_lost") is None


async def test_the_boiler_saying_no_later_gives_circuit_2_back_alone(rig: Rig) -> None:
    device, seen = await _holding(rig, ESPHOME)
    device.present = "off"
    device.report()
    await rig.advance(100)
    assert lost(rig) == "off"
    assert not second_writes(rig, seen)
    await rig.advance(60)
    assert second_state(rig)["fault"] == "not_present"
    assert second_writes(rig, seen) == GIVEN_BACK[ESPHOME]
    await rig.advance(600)
    assert controlling(rig)
    assert "second_circuit_not_present" not in (
        rig.state("binary_sensor", "control").attributes["blockers"] or []
    )


@pytest.mark.parametrize("says", ["unknown", "unavailable", None])
async def test_the_boiler_s_word_lost_later_changes_nothing(rig: Rig, says: str | None) -> None:
    device, _seen = await _holding(rig, ESPHOME)
    device.present = says
    device.report()
    await rig.advance(900)
    assert lost(rig) == "off"
    assert second_state(rig)["phase"] == "heating"


# --- what refuses control, by name ---


@pytest.mark.parametrize(
    ("connection", "changes", "blocker"),
    [
        ("opentherm_gw", {}, "second_circuit_gateway_faulty"),
        (EMS_ESP, {"boiler_controls_circuit": None}, "second_circuit_control_unit_not_answered"),
        (EMS_ESP, {"boiler_controls_circuit": "yes"}, "second_circuit_control_unit"),
        (ESPHOME, {"second_switch": None}, "second_circuit_entities"),
        (ESPHOME, {"second_setpoint": FLOW}, "second_circuit_entities"),
        (EMS_ESP, {"second_setpoint": FLOW}, "second_circuit_entities"),
        (ESPHOME, {"second_switch": CH}, "second_circuit_entities"),
        (ESPHOME, {"second_present": ACTIVE}, "second_circuit_entities"),
        (ESPHOME, {"max_flow": None}, "second_circuit_without_max_flow"),
        # No room of it marked underfloor: not said, or said to feed a floor all the same.
        (ESPHOME, {"underfloor": None}, "second_circuit_floor_not_answered"),
        (EMS_ESP, {"underfloor": None}, "second_circuit_floor_not_answered"),
        (
            EMS_ESP,
            {"underfloor": None, "unmixed_underfloor": "yes", "max_flow": None},
            "second_circuit_without_max_flow",
        ),
    ],
)
async def test_what_refuses_control_names_the_circuit_and_nothing_is_written(
    rig: Rig, connection: str, changes: dict[str, Any], blocker: str
) -> None:
    devices(rig)
    if connection == "opentherm_gw":
        entry_options = options(rig.zones)
        entry_options["circuits"] = [
            STRAIGHT_CIRCUIT | {"zones": [rig.zones.entities["living"]]},
            floor_circuit(rig, ESPHOME),
        ]
    else:
        entry_options = second_options(rig, connection, **changes)
        circuit = entry_options["circuits"][1]
        for key in [k for k, v in circuit.items() if v is None]:
            del circuit[key]
    await set_up(rig, add_current_entry(rig, entry_options))
    with pytest.raises(HomeAssistantError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == f"blocked_{blocker}"
    assert refused.value.translation_placeholders is not None
    assert FLOOR_NAME in refused.value.translation_placeholders["circuits"]
    await rig.advance(300)
    assert writes(rig) == []
    assert not controlling(rig)


# --- what Control state says while the circuit the boiler mixes heats alone (the page reads it) ---


async def test_control_state_says_what_the_page_reads_for_the_second_circuit_alone(
    rig: Rig,
) -> None:
    """Only the floor calls, over ESPHome: Control state is `heating`, nobody's water sets the
    boiler's, the heating command is off, and the second circuit says it heats, with its target.
    The page tells "the second circuit alone" from exactly these, so the plugin must keep saying
    them together."""
    devices(rig)
    room(rig, "living", False)
    await set_up(rig, add_current_entry(rig, second_options(rig, ESPHOME)))
    await rig.switch(True)
    await rig.advance(120)
    control = rig.state("sensor", "control_state")
    assert control.state == "heating"
    assert control.attributes["water_basis"] == "nobody"
    assert control.attributes["water_groups"] == []
    assert control.attributes["water_rooms"] == []
    assert control.attributes["heating_on"] is False
    second = control.attributes["second_circuit"]
    assert second["circuit"] == "floor"
    assert second["phase"] == "heating"
    assert second["target"] == FLOOR_WATER
    assert set(to(rig, CH)) == {False}  # the boiler is told the same: circuit 1 off
    assert to(rig, SWITCH2)[-1] is True
    nothing_unsafe(rig)
