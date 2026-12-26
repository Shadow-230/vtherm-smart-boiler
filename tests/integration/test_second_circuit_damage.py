"""W32, step 10 (R6.3), what goes wrong around the circuit the boiler mixes itself: a device that
refuses its writes, an error of the plugin's own in a hand-back, a link gone quiet, a store that is
damaged, of other settings, or half readable, and holds of an earlier run that fail on the way.
Circuit 1 goes on, nothing wrong is written, and what is owed stays owed until it is done.

The house: radiators on circuit 1, a floor on circuit 2 with a fixed water of 32 °C, at most 40.
"""

# ruff: noqa: F811

from __future__ import annotations

import copy
from collections.abc import Callable
from itertools import pairwise
from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler import second_drive
from custom_components.vtherm_smart_boiler.repairs import async_create_fix_flow

from .second_circuit_support import (
    EMS_ESP,
    ESPHOME,
    FLOOR_WATER,
    FLOW,
    LOWEST,
    RELEASE,
    SWITCH2,
    WATER2,
    control_store,
    controlling,
    devices,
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
    Rig,
    add_current_entry,
    issue,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    unit_of,
)
from .test_second_circuit_back import (
    ANSWERS,
    BOTH,
    OLD_SWITCH,
    OLD_WATER,
    OWED,
    SPACING,
    _no_wait_for_a_late_report,  # noqa: F401 - used by itself, as there
    _old,
    _with_old,
    kept,
    module,
    nothing_owed,
    off,
    timed,
    told,
)
from .test_second_circuit_left import _answer

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

RESTING = "50.0"  # circuit 1's own value, back once the plugin's lapses
CELSIUS = {"unit_of_measurement": "°C"}


def back(connection: str) -> float:
    """The water a hand-back ends with."""
    return RELEASE if connection == ESPHOME else LOWEST


def write_failed(rig: Rig) -> str:
    return rig.state("binary_sensor", "alarm_write_failed").state


async def _stopped(rig: Rig) -> None:
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()


async def _started(rig: Rig) -> None:
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


# --- a device that refuses every write ---


@BOTH
async def test_a_water_refused_for_an_hour_raises_the_write_alarm_only(
    rig: Rig, connection: str
) -> None:
    """What never went out is not judged as not shown: the circuit is not given back for it."""
    device = await house(rig, connection, device={"fails": {"set_value"}})
    for _ in range(12):
        await rig.advance(300)
        assert write_failed(rig) == "on"
        assert lost(rig) == "off"
        assert second_state(rig)["fault"] is None
    assert set(to(rig, WATER2)) == {FLOOR_WATER}
    assert True not in to(rig, SWITCH2)
    assert to(rig, FLOW)[-1] == EXPECTED
    device.fails = set()
    await rig.advance(60)
    assert write_failed(rig) == "off"
    assert (device.value, device.on) == (FLOOR_WATER, True)
    assert second_state(rig)["phase"] == "heating"


@BOTH
async def test_once_it_takes_a_water_it_is_judged_afresh_from_that_write(
    rig: Rig, connection: str
) -> None:
    device = await house(rig, connection, device={"fails": {"set_value"}})
    await rig.advance(1800)
    device.fails, device.keeps = set(), 45.0  # taken, and never shown
    device.says(45.0)
    await rig.advance(SPACING - 10)
    assert lost(rig) == "off"
    await until(rig, lambda: lost(rig) == "on", 900)
    assert second_state(rig)["fault"] == "not_shown"
    assert controlling(rig)


@BOTH
async def test_a_switch_refused_for_an_hour_raises_the_write_alarm_only(
    rig: Rig, connection: str
) -> None:
    """Never "the boiler does not run it", nor "not taken": it was never switched on."""
    device = await house(rig, connection, device={"fails": {"turn_on"}})
    await rig.advance(3600)
    assert write_failed(rig) == "on"
    assert lost(rig) == "off"
    assert second_state(rig)["fault"] is None
    assert controlling(rig)
    device.fails = set()
    await rig.advance(60)
    assert write_failed(rig) == "off"
    assert device.on
    assert second_state(rig)["phase"] == "heating"


# --- nothing decided: nothing new for circuit 2 ---


@BOTH
async def test_a_link_quiet_for_a_minute_leaves_circuit_2_as_it_is(
    rig: Rig, connection: str
) -> None:
    """Too short for a lost link: nothing is decided, so nothing is switched off or given back."""
    device = await house(rig, connection)
    await rig.advance(300)
    seen = len(writes(rig))
    rig.gateway.connected = False
    await rig.advance(60)
    assert not {(SWITCH2, False), (WATER2, LOWEST)} & set(second_writes(rig, seen))
    rig.gateway.connected = True
    await rig.advance(120)
    assert (device.value, device.on) == (FLOOR_WATER, True)
    assert False not in to(rig, SWITCH2, since=seen)
    assert second_state(rig)["phase"] == "heating"


@BOTH
async def test_a_circuit_the_last_run_did_not_hold_is_not_taken_before_the_rooms_are_known(
    rig: Rig, connection: str
) -> None:
    """A restart gives circuit 1's last command again; of circuit 2 nothing was held, so nothing
    is written until the rooms are recognised."""
    rig.hass.set_state(CoreState.starting)
    devices(rig)
    for name in ("living", "bath"):
        rig.zones.set(name, "off", is_ready=None, specific_states=None)
    options = second_options(rig, connection)
    options["control"]["comfort_correction"] = False
    entry = add_current_entry(rig, options)
    left = {
        "enabled": True,
        "controlling": True,
        "last_command": {"heating": True, "setpoint": 39.0, "at": START.timestamp()},
        "taken_with": copy.deepcopy(dict(entry.options["control"])),
    }
    seed_stores(rig.storage, entry, left, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(70)
    assert set(to(rig, FLOW)) == {39.0}
    assert second_writes(rig) == []
    rig.hass.set_state(CoreState.running)
    room(rig, "living", True)
    room(rig, "bath", True)
    await rig.advance(300)
    assert to(rig, WATER2)[0] == FLOOR_WATER
    assert second_state(rig)["phase"] == "heating"


# --- an error of the plugin's own in a hand-back ---


@BOTH
async def test_an_error_reading_the_hot_water_never_stops_the_hand_back(
    rig: Rig, connection: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    device = await house(rig, connection)
    await rig.advance(300)

    def broken(_now: float) -> bool | None:
        raise RuntimeError("boom")

    monkeypatch.setattr(unit_of(rig)._second, "_draw_now", broken)
    await _stopped(rig)
    assert (device.value, device.on) == (back(connection), True)
    assert nothing_owed(rig)
    assert "boom" in caplog.text


@BOTH
async def test_an_error_in_the_hand_back_of_circuit_2_costs_circuit_1_nothing_and_stays_owed(
    rig: Rig, connection: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    device = await house(rig, connection)
    await rig.advance(300)

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("boom")

    with monkeypatch.context() as patched:
        for name in ("hand_back_writes", "hand_back_module"):
            patched.setattr(second_drive, name, broken)
        await _stopped(rig)
    if connection == ESPHOME:
        assert to(rig, FLOW)[-1] == 50.0  # circuit 1 went back all the same
    assert "held" in kept(rig)
    control_store(rig)["enabled"] = False
    await _started(rig)
    rig.hass.states.async_set(FLOW, RESTING, CELSIUS)
    await rig.advance(300)
    assert (device.value, device.on) == (back(connection), True)
    assert nothing_owed(rig)


# --- a hand-back given up, and control taking the circuit again ---


@ANSWERS
async def test_control_switched_on_takes_up_a_circuit_whose_hand_back_was_given_up(
    rig: Rig, answer: str
) -> None:
    """It holds it again, so nothing is told any more; the next hand-back is a new one, whole."""
    found = await module(rig, answer, idle=True)
    found.switch_says = "off"
    found.report()
    await off(rig)
    await rig.advance(900)
    assert told(rig)
    found.switch_says = None
    room(rig, "bath", True)
    found.on = False
    found.report()
    await rig.switch(True)
    await rig.advance(300)
    assert not told(rig)
    assert "left" not in kept(rig)
    assert second_state(rig)["phase"] == "heating"
    assert (found.value, found.on) == (FLOOR_WATER, True)
    seen = len(writes(rig))
    await off(rig)
    await rig.advance(300)
    assert LOWEST in to(rig, WATER2, since=seen)
    assert (found.value, found.on) == (LOWEST, True)
    assert nothing_owed(rig)


async def test_an_old_module_that_never_takes_the_lowest_water_is_told_and_let_alone(
    rig: Rig,
) -> None:
    before = await _with_old(rig, EMS_ESP, {"left": [_old(EMS_ESP)]}, value=45.0, keeps=45.0)
    await rig.advance(900)
    assert to(rig, OLD_WATER) == [LOWEST] * 3
    assert told(rig)
    assert kept(rig)["left"][0]["gave_up"] is True
    await rig.advance(3600)
    assert len(to(rig, OLD_WATER)) == 3
    assert controlling(rig)
    before.keeps, before.on = None, True
    before.says(LOWEST)  # the user set it: the notice goes by itself
    await rig.advance(60)
    assert not told(rig)
    assert "left" not in kept(rig)


async def test_an_old_pump_put_on_gets_the_lowest_water_once_more_after_it(rig: Rig) -> None:
    """Its command may have carried the old water (the answer "yes")."""
    left = _old(EMS_ESP, pump_with_setpoint=True, heats=False)
    before = await _with_old(rig, EMS_ESP, {"left": [left]}, on=False)
    await rig.advance(300)
    old = [(e, v) for e, v in writes(rig) if e in (OLD_WATER, OLD_SWITCH)]
    assert (OLD_SWITCH, True) in old
    assert old[-1] == (OLD_WATER, LOWEST)
    assert (before.value, before.on) == (LOWEST, True)
    assert "left" not in kept(rig)


# --- a hold whose setpoint is gone, its switch refusing ---


@pytest.mark.parametrize(
    ("connection", "changes", "service", "value"),
    [
        (ESPHOME, {}, "turn_off", False),
        (EMS_ESP, {"pump_with_setpoint": False, "heats": False}, "turn_on", True),
    ],
    ids=["esphome", "ems_esp_no"],
)
async def test_a_switch_left_alone_that_refuses_is_tried_again_until_it_takes_it(
    rig: Rig, connection: str, changes: dict[str, Any], service: str, value: bool
) -> None:
    before = await _with_old(
        rig,
        connection,
        {"left": [_old(connection, **changes)]},
        gone={OLD_WATER},
        fails={service},
        on=not value,
    )
    times = await timed(rig, 1200, OLD_SWITCH)
    assert len(times) >= 3  # a refused command counts for none of its writes
    assert min(b - a for a, b in pairwise(times)) >= SPACING
    assert set(to(rig, OLD_SWITCH)) == {value}
    assert write_failed(rig) == "off"  # not control's own
    assert "left" in kept(rig)
    assert told(rig)
    before.fails = set()
    await rig.advance(400)
    assert before.on is value
    assert "left" not in kept(rig)
    assert not told(rig)


# --- holds of settings that are no more ---


@BOTH
async def test_a_circuit_no_longer_the_boiler_s_to_mix_is_still_handed_back(
    rig: Rig, connection: str
) -> None:
    """The settings changed after a crash: circuit 2 is another kind now, and control runs on
    beside what is owed of it."""
    device = devices(rig, value=FLOOR_WATER, on=True, fails={"set_value"})
    options = second_options(rig, connection)
    options["circuits"][1] = {
        "id": "floor",
        "name": "Ground floor",
        "control": "separate",
        "zones": [rig.zones.entities["bath"]],
    }
    entry = add_current_entry(rig, options)
    control_store(rig, entry).update(enabled=True, second_circuit={"held": held(connection)})
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(600)
    assert controlling(rig)
    assert to(rig, FLOW)
    assert "left" in kept(rig)
    device.fails = set()
    await rig.advance(600)
    assert (device.value, device.on) == (back(connection), True)
    assert FLOOR_WATER not in to(rig, WATER2)
    assert nothing_owed(rig)


@BOTH
async def test_a_rename_touches_only_the_hold_that_names_the_entity(
    rig: Rig, connection: str
) -> None:
    registry = er.async_get(rig.hass)
    registry.async_get_or_create("number", "test", "ow", suggested_object_id="old_flow")
    other = held(connection, setpoint="number.third", switch="switch.third")
    for entity in ("number.third", "switch.third"):
        rig.hass.states.async_set(entity, "unavailable")
    before = await _with_old(
        rig, connection, {"left": [other, _old(connection)]}, control=False, fails={"set_value"}
    )
    await rig.advance(30)
    registry.async_update_entity(OLD_WATER, new_entity_id="number.cellar_flow")
    rig.hass.states.async_remove(OLD_WATER)
    before.water, before.fails = "number.cellar_flow", set()
    before.report()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert before.value == back(connection)
    assert [one["setpoint"] for one in kept(rig)["left"]] == ["number.third"]


# --- a store that is damaged or half readable ---


@BOTH
async def test_a_stored_hold_without_the_highest_water_is_handed_back_all_the_same(
    rig: Rig, connection: str
) -> None:
    before = await _with_old(rig, connection, {"left": [_old(connection, maximum=None)]})
    await rig.advance(300)
    assert to(rig, OLD_WATER)[0] == LOWEST
    assert max(to(rig, OLD_WATER)) <= RELEASE + 10
    assert before.on
    assert "left" not in kept(rig)


@BOTH
async def test_a_stored_lowest_water_above_the_highest_is_held_to_it(
    rig: Rig, connection: str
) -> None:
    """A wrong pair never warms the floor above its highest water."""
    await _with_old(rig, connection, {"left": [_old(connection, lowest=60.0)]})
    await rig.advance(300)
    assert to(rig, OLD_WATER)
    assert max(to(rig, OLD_WATER)) <= 40.0


FAULTS: list[tuple[str, Callable[[dict[str, Any]], Any], bool]] = [
    ("as_stored", lambda fault: fault, True),
    ("no_such_reason", lambda fault: fault | {"reason": "no_such_reason"}, False),
    ("reason_missing", lambda fault: {k: v for k, v in fault.items() if k != "reason"}, False),
    # Only ever told, never a fault the circuit was given back for.
    ("out_of_reach", lambda fault: fault | {"reason": "out_of_reach"}, False),
    ("another_circuit", lambda fault: fault | {"circuit": "attic"}, False),
]


@BOTH
@pytest.mark.parametrize(("damage", "stands"), [(d, s) for _, d, s in FAULTS],
                         ids=[name for name, _, _ in FAULTS])  # fmt: skip
async def test_a_stored_fault_that_cannot_be_read_has_the_circuit_tried_again(
    rig: Rig, connection: str, damage: Callable[[dict[str, Any]], Any], stands: bool
) -> None:
    """The settings are the same: a fault that is whole stands, a damaged one is none."""
    device = await house(rig, connection, device={"keeps": 45.0})
    await until(rig, lambda: lost(rig) == "on")
    device.keeps = None
    device.says(LOWEST)
    await rig.advance(30)
    await _stopped(rig)
    store = control_store(rig)["second_circuit"]
    store["fault"] = damage(store["fault"])
    await _started(rig)
    await rig.advance(120)
    assert controlling(rig)
    assert (lost(rig) == "on") is stands
    assert (second_state(rig)["phase"] == "heating") is not stands


@pytest.mark.parametrize("damaged", ["x", [], 5, None])
async def test_confirmed_with_the_store_damaged_meanwhile_nothing_is_told_and_nothing_fails(
    rig: Rig, damaged: Any
) -> None:
    dialog = await _dialog_without_the_plugin(rig, ESPHOME)
    control_store(rig)["second_circuit"] = damaged
    await _answer(rig, dialog)
    assert issue(rig, OWED) is None
    await _started(rig)
    assert rig.state("sensor", "control_state").state


@BOTH
async def test_confirmed_without_the_plugin_the_hold_of_the_circuit_of_now_stays(
    rig: Rig, connection: str
) -> None:
    """The dialog spoke of the old device; the one of now crashed on since, and is still owed."""
    dialog = await _dialog_without_the_plugin(rig, connection)
    control_store(rig)["second_circuit"]["held"] = held(connection)
    await _answer(rig, dialog)
    assert kept(rig)["held"]["setpoint"] == WATER2
    assert "left" not in kept(rig)
    notice = issue(rig, OWED)
    assert notice is not None
    await _started(rig)
    rig.hass.states.async_set(FLOW, RESTING, CELSIUS)
    await rig.advance(300)
    assert to(rig, WATER2)[0] == LOWEST
    assert nothing_owed(rig)


async def _dialog_without_the_plugin(rig: Rig, connection: str) -> Any:
    """An old hold told, the entry unloaded, and the notice's dialog open."""
    await _with_old(
        rig, connection, {"left": [_old(connection)]}, control=False, fails={"set_value"}
    )
    rig.hass.states.async_set(FLOW, RESTING, CELSIUS)
    await rig.advance(200)
    await _stopped(rig)
    notice = issue(rig, OWED)
    assert notice is not None
    dialog = await async_create_fix_flow(rig.hass, notice.issue_id, notice.data)
    dialog.hass = rig.hass
    return dialog
