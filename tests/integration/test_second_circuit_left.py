"""W32, step 10 (R6.3) and the points of its second look ("Fix 11"), through ``control.py``: a
module's pump judged by its own report; a circuit the boiler does not say it has, or whose device
connects late, beside a circuit 1 that goes on; what the notices say, and only where it is so; a
hold of an earlier run whose entities stay away, lose one of the two, or are renamed; and a
confirmation given while the notice turns into another one. Written from the plan and the interface
sheet, not from the code.

The house: radiators on circuit 1, a floor on circuit 2 with a fixed water of 32 °C, at most 40.
"""

# ruff: noqa: F811

from __future__ import annotations

import copy
import logging
from itertools import pairwise
from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.repairs import async_create_fix_flow

from .second_circuit_support import (
    CH,
    EMS_ESP,
    ESPHOME,
    FLOOR_MAX,
    FLOOR_WATER,
    FLOW,
    LOWEST,
    RELEASE,
    SWITCH2,
    WATER2,
    Second,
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
    FakeNumber,
    Rig,
    add_current_entry,
    issue,
    rig,  # noqa: F401
    seed_stores,
    set_up,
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
    confirm,
    kept,
    module,
    nothing_owed,
    off,
    restart,
    timed,
    told,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

LOST = "second_circuit_lost"
NEW_WATER, NEW_SWITCH = "number.cellar_flow", "switch.cellar"
CONFIRMED = "second_circuit_lost_module"
UNCONFIRMED = f"{CONFIRMED}_unconfirmed"


def lost_text(rig: Rig) -> str | None:
    """Which text the notice of the circuit given back alone has now."""
    notice = issue(rig, LOST)
    return None if notice is None else notice.translation_key


def alarm(rig: Rig, name: str) -> str:
    return rig.state("binary_sensor", f"alarm_{name}").state


# --- 1: the pump is judged by its own report ---


@ANSWERS
@pytest.mark.parametrize("says", ["off", "unknown"])
async def test_a_pump_that_never_reports_on_is_told_twice_then_the_user_is(
    rig: Rig, answer: str, says: str
) -> None:
    """The command goes through, and the switch goes on saying "off", or nothing at all."""
    found = await module(rig, answer, idle=True)
    found.switch_says = says
    found.report()
    seen = len(writes(rig))
    await off(rig)
    first = [0.0] * len(to(rig, SWITCH2, since=seen))
    times = first + [10 + at for at in await timed(rig, 900, SWITCH2)]
    assert to(rig, SWITCH2, since=seen) == [True, True]
    assert min(b - a for a, b in pairwise(times)) >= SPACING
    assert told(rig)
    assert "left" in kept(rig)
    done = len(second_writes(rig))
    await rig.advance(3600)
    assert len(second_writes(rig)) == done  # and it is let alone
    assert told(rig)
    found.switch_says = None  # it runs after all: the notice goes by itself
    found.report()
    await rig.advance(200)
    assert not told(rig)
    assert nothing_owed(rig)


@ANSWERS
async def test_a_pump_that_reports_on_late_is_told_once_and_nobody_else_is(
    rig: Rig, answer: str
) -> None:
    found = await module(rig, answer, idle=True)
    found.switch_says = "off"
    found.report()
    seen = len(writes(rig))
    await off(rig)
    await rig.advance(SPACING - 20)
    assert not nothing_owed(rig)  # owed until its own report
    assert not told(rig)
    found.switch_says = None
    found.report()
    await rig.advance(60)
    assert to(rig, SWITCH2, since=seen) == [True]
    assert nothing_owed(rig)
    assert not told(rig)


@ANSWERS
async def test_a_stop_leaves_a_pump_not_reported_on_to_the_next_run(rig: Rig, answer: str) -> None:
    """Its two minutes do not fit into a stop; the count of its commands goes on over it."""
    found = await module(rig, answer, idle=True)
    found.switch_says = "off"
    found.report()
    seen = len(writes(rig))
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    assert not nothing_owed(rig)
    assert to(rig, SWITCH2, since=seen).count(True) == 1
    control_store(rig)["enabled"] = False
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    rig.hass.states.async_set(FLOW, "50.0", {"unit_of_measurement": "°C"})
    await rig.advance(900)
    assert to(rig, SWITCH2, since=seen) == [True, True]
    assert told(rig)


@ANSWERS
async def test_given_back_alone_a_pump_not_reported_on_is_told_twice_and_not_called_on(
    rig: Rig, answer: str
) -> None:
    """The boiler's water is capped only while the module's own is not the lowest."""
    found = await house(
        rig,
        EMS_ESP,
        device={"keeps": 45.0, "switch_says": "off"},
        second_pump_with_setpoint=answer,
    )
    await until(rig, lambda: lost(rig) == "on")
    found.keeps = None
    found.says(LOWEST)
    await rig.advance(1800)
    assert to(rig, SWITCH2) == [True, True]
    assert second_state(rig)["phase"] == "giving_back"
    assert lost_text(rig) == UNCONFIRMED
    assert controlling(rig)


# --- 2: circuit 2 missing or silent never costs circuit 1 anything ---


async def _circuit_1(rig: Rig, *, asks: bool, **device: Any) -> list[tuple[int, str, float | bool]]:
    """Circuit 1's writes by step, VT calling for the boiler and the radiators not."""
    devices(rig, **device)
    room(rig, "living", False)
    room(rig, "bath", asks)
    rig.zones.set_helper("on")
    await set_up(rig, add_current_entry(rig, second_options(rig, ESPHOME)))
    seen = len(writes(rig))
    await rig.switch(True)
    found: list[tuple[int, str, float | bool]] = []
    for step in range(60):
        found += [(step, e, v) for e, v in writes(rig, seen) if e in (FLOW, CH)]
        seen = len(writes(rig))
        await rig.advance(10)
    await rig.switch(False)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_remove(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    return found


@pytest.mark.parametrize("says", ["off", None, "unknown"])
async def test_circuit_1_decides_as_if_a_circuit_out_of_reach_asked_for_nothing(
    rig: Rig, says: str | None
) -> None:
    quiet = await _circuit_1(rig, asks=False, present=says)
    assert {entity for _step, entity, _value in quiet} == {FLOW, CH}
    assert await _circuit_1(rig, asks=True, present=says) == quiet


async def test_out_of_reach_the_circuit_gets_its_off_where_no_room_of_it_calls(rig: Rig) -> None:
    """Its boiler may still run it; where the boiler says it has no such circuit, not even that."""
    device = await house(rig, ESPHOME, device={"present": None, "on": True})
    room(rig, "bath", False)
    await rig.advance(1500)
    assert set(second_writes(rig)) == {(SWITCH2, False)}
    assert not device.on


@pytest.mark.parametrize("late", ["present", "all"])
async def test_an_interface_that_connects_a_minute_late_after_a_restart_is_no_fault(
    rig: Rig, late: str
) -> None:
    """The last run held both circuits, heating: circuit 2 is never switched off meanwhile, nor
    told as lost, and goes on once the interface is there."""
    rig.hass.set_state(CoreState.starting)
    device = devices(rig, value=FLOOR_WATER, on=True, present=None)
    if late == "all":
        device.gone = {WATER2, SWITCH2}
        device.report()
    entry_options = second_options(rig, ESPHOME)
    entry_options["control"]["comfort_correction"] = False
    entry = add_current_entry(rig, entry_options)
    left = {
        "enabled": True,
        "controlling": True,
        "last_command": {"heating": True, "setpoint": 39.0, "at": START.timestamp()},
        "taken_with": copy.deepcopy(dict(entry.options["control"])),
        "second_circuit": {"held": held(ESPHOME)},
    }
    seed_stores(rig.storage, entry, left, "0.2.2")
    await set_up(rig, entry)
    rig.hass.set_state(CoreState.running)
    await rig.advance(60)
    device.present, device.gone = "on", set()
    device.report()
    await rig.advance(300)
    assert False not in to(rig, SWITCH2)
    assert False not in to(rig, CH)
    assert controlling(rig)
    assert lost(rig) == "off"
    assert (device.value, device.on) == (FLOOR_WATER, True)
    assert second_state(rig)["phase"] == "heating"


async def test_a_no_that_lasts_gives_a_held_circuit_back_and_a_short_one_does_not(
    rig: Rig,
) -> None:
    device = await house(rig, ESPHOME)
    await rig.advance(120)
    seen = len(writes(rig))
    for _ in range(4):
        device.present = "off"
        device.report()
        await rig.advance(100)
        device.present = "on"
        device.report()
        await rig.advance(30)
    assert lost(rig) == "off"
    assert not {(SWITCH2, False), (WATER2, LOWEST)} & set(second_writes(rig, seen))
    device.present = "off"
    device.report()
    await rig.advance(180)
    assert second_state(rig)["fault"] == "not_present"
    assert lost_text(rig) == LOST  # given back, not "cannot be set now"
    assert second_writes(rig, seen)[-3:] == [
        (WATER2, LOWEST),
        (SWITCH2, True),
        (WATER2, RELEASE),
    ]
    assert controlling(rig)


async def test_the_reason_changing_from_silence_to_a_no_is_told_as_it_is(rig: Rig) -> None:
    device = await house(rig, ESPHOME, device={"present": None})
    await rig.advance(300)
    assert second_state(rig)["fault"] == "out_of_reach"
    device.present = "off"
    device.report()
    await rig.advance(200)
    assert second_state(rig)["fault"] == "not_present"
    assert lost(rig) == "on"
    assert set(second_writes(rig)) <= {(SWITCH2, False)}
    device.present = "on"
    device.report()
    await rig.advance(60)
    assert second_state(rig)["phase"] == "heating"
    assert issue(rig, LOST) is None


# --- 3: the notice says only what is so ---


@pytest.mark.parametrize("later", [45.0, 20.0])  # above the circuit's highest, and below it
@pytest.mark.parametrize("zero", [False, True], ids=["old_water", "zero"])
async def test_left_with_its_pump_on_is_said_only_while_the_module_reports_both(
    rig: Rig, zero: bool, later: float
) -> None:
    confirmed = f"{CONFIRMED}_zero" if zero else CONFIRMED
    found = await house(rig, EMS_ESP, device={"keeps": 0.0 if zero else 45.0})
    await until(rig, lambda: lost(rig) == "on")
    assert lost_text(rig) == f"{confirmed}_unconfirmed"
    found.keeps, found.on = None, True
    found.says(LOWEST)
    await rig.advance(200)
    assert lost_text(rig) == confirmed
    found.switch_says = "off"  # the pump reports off
    found.report()
    await rig.advance(30)
    assert lost_text(rig) == f"{confirmed}_unconfirmed"
    found.switch_says = None
    found.report()
    await rig.advance(30)
    assert lost_text(rig) == confirmed
    found.keeps = later  # its water is another one again, whatever it is given
    found.says(later)
    await rig.advance(30)
    assert lost_text(rig) == f"{confirmed}_unconfirmed"
    assert to(rig, FLOW)[-1] <= FLOOR_MAX


@pytest.mark.parametrize("language", ["en", "pl"])
def test_each_text_of_the_notice_says_its_own(language: str) -> None:
    """The texts that confirm send nobody to the module's pump, the others do; those of a 0 name
    the other answer, and the one of a circuit never taken speaks of no module."""
    import json
    from pathlib import Path

    folder = Path(control_module.__file__).parent / "translations"
    issues = json.loads((folder / f"{language}.json").read_text(encoding="utf-8"))["issues"]
    texts = {
        key: issues[key]["description"]
        for key in (
            CONFIRMED,
            UNCONFIRMED,
            f"{CONFIRMED}_zero",
            f"{CONFIRMED}_zero_unconfirmed",
            "second_circuit_out_of_reach",
        )
    }
    assert len(set(texts.values())) == len(texts)
    for text in texts.values():
        assert "{circuit}" in text
        assert "{reason}" in text
    if language == "en":
        for key, text in texts.items():
            assert ("could not confirm" in text) is key.endswith("_unconfirmed"), key
            assert ("answer “No”" in text) is ("_zero" in key), key
        assert "module" not in texts["second_circuit_out_of_reach"]


# --- 4: an old hold whose entities stay away, control running through the new ones ---


@BOTH
async def test_an_old_hold_out_of_reach_for_hours_is_told_and_costs_control_no_alarm(
    rig: Rig, connection: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        before = await _with_old(rig, connection, {"left": [_old(connection)]}, available=False)
        await rig.advance(control_module.SECOND_OWED_S - 30)
        assert not told(rig)
        for _ in range(10):
            await rig.advance(1800)
            assert alarm(rig, "write_failed") == "off"
            assert second_state(rig)["phase"] == "heating"
            assert told(rig)  # also while control is on
    assert controlling(rig)
    assert not to(rig, OLD_WATER, OLD_SWITCH)
    assert len([r for r in caplog.records if OLD_WATER in r.getMessage()]) == 1
    before.available = True
    before.report()
    await rig.advance(400)
    assert not told(rig)
    assert "left" not in kept(rig)
    assert (before.value, before.on) == (RELEASE if connection == ESPHOME else LOWEST, True)


@BOTH
async def test_an_old_hold_refused_is_tried_every_five_minutes_after_the_third_time(
    rig: Rig, connection: str
) -> None:
    await _with_old(rig, connection, {"left": [_old(connection)]}, fails={"set_value"})
    times = await timed(rig, 3600, OLD_WATER)
    gaps = [b - a for a, b in pairwise(times)]
    assert len(gaps) >= 5
    assert min(gaps[:2]) >= SPACING
    assert min(gaps[3:]) >= 300
    assert alarm(rig, "write_failed") == "off"
    assert not to(rig, WATER2, since=0)[1:] or set(to(rig, WATER2)) == {FLOOR_WATER}


@BOTH
async def test_the_user_s_word_ends_the_old_hold_while_control_goes_on(
    rig: Rig, connection: str
) -> None:
    await _with_old(rig, connection, {"left": [_old(connection)]}, available=False)
    await rig.advance(300)
    assert told(rig)
    seen = len(writes(rig))
    await confirm(rig)
    await rig.advance(600)
    assert not told(rig)
    assert "left" not in kept(rig)
    assert controlling(rig)
    assert second_state(rig)["phase"] == "heating"
    assert LOWEST not in to(rig, WATER2, since=seen)  # what control holds now it goes on holding
    assert False not in to(rig, SWITCH2, since=seen)


# --- 5: only the setpoint's entity is gone, the switch is there ---


@pytest.mark.parametrize("control", [True, False])
async def test_with_the_answer_no_the_pump_is_left_on_before_the_hold_is_dropped(
    rig: Rig, control: bool
) -> None:
    left = _old(EMS_ESP, pump_with_setpoint=False, heats=False)
    before = await _with_old(
        rig, EMS_ESP, {"left": [left]}, control=control, gone={OLD_WATER}, on=False
    )
    await rig.advance(300)
    assert to(rig, OLD_SWITCH) == [True]
    assert before.on
    assert not to(rig, OLD_WATER)
    assert "left" not in kept(rig)
    assert not told(rig)


async def test_with_the_answer_no_a_pump_that_does_not_report_on_is_told_twice_then_the_user(
    rig: Rig,
) -> None:
    left = _old(EMS_ESP, pump_with_setpoint=False)
    await _with_old(rig, EMS_ESP, {"left": [left]}, gone={OLD_WATER}, switch_says="off")
    times = await timed(rig, 1800, OLD_SWITCH)
    assert len(to(rig, OLD_SWITCH)) == 2
    assert all(b - a >= SPACING for a, b in pairwise(times))
    assert told(rig)
    assert "left" in kept(rig)


@pytest.mark.parametrize("control", [True, False])
async def test_with_the_answer_yes_the_pump_is_not_touched_and_the_user_is_told(
    rig: Rig, control: bool
) -> None:
    """Its command could carry a water nobody knows any more: in the notice, not the log alone."""
    left = _old(EMS_ESP, pump_with_setpoint=True)
    await _with_old(rig, EMS_ESP, {"left": [left]}, control=control, gone={OLD_WATER})
    if not control:
        rig.hass.states.async_set(FLOW, "50.0", {"unit_of_measurement": "°C"})
    await rig.advance(1800)
    assert not to(rig, OLD_WATER, OLD_SWITCH)
    assert told(rig)
    await restart(rig)
    await rig.advance(300)
    assert told(rig)  # over a restart too
    await confirm(rig)
    await rig.advance(300)
    assert not told(rig)
    assert "left" not in kept(rig)
    assert controlling(rig) is control


async def test_over_esphome_the_circuit_is_switched_off_and_the_hold_dropped(rig: Rig) -> None:
    before = await _with_old(rig, ESPHOME, {"left": [_old(ESPHOME)]}, gone={OLD_WATER})
    await rig.advance(300)
    assert to(rig, OLD_SWITCH) == [False]
    assert not before.on
    assert "left" not in kept(rig)
    assert not told(rig)
    assert second_state(rig)["phase"] == "heating"  # the circuit of now is not switched off
    assert False not in to(rig, SWITCH2)


# --- 6: the entities of an owed hold renamed ---


def _rename(rig: Rig, before: Second) -> None:
    """The user renames both entities of the old device in Home Assistant."""
    registry = er.async_get(rig.hass)
    registry.async_update_entity(OLD_WATER, new_entity_id=NEW_WATER)
    registry.async_update_entity(OLD_SWITCH, new_entity_id=NEW_SWITCH)
    rig.hass.states.async_remove(OLD_WATER)
    rig.hass.states.async_remove(OLD_SWITCH)
    before.water, before.switch = NEW_WATER, NEW_SWITCH
    before.report()


@BOTH
@pytest.mark.parametrize("control", [True, False])
@pytest.mark.parametrize("restarted", [False, True])
async def test_a_rename_of_an_owed_hold_s_entities_is_followed_over_a_restart_too(
    rig: Rig, connection: str, control: bool, restarted: bool, caplog: pytest.LogCaptureFixture
) -> None:
    registry = er.async_get(rig.hass)
    registry.async_get_or_create("number", "test", "ow", suggested_object_id="old_flow")
    registry.async_get_or_create("switch", "test", "os", suggested_object_id="old")
    before = await _with_old(
        rig, connection, {"left": [_old(connection)]}, control=control, fails={"set_value"}
    )
    await rig.advance(60)
    _rename(rig, before)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    seen = len(writes(rig))
    if restarted:
        await restart(rig)
        [stored] = kept(rig)["left"]
        assert (stored["setpoint"], stored["switch"]) == (NEW_WATER, NEW_SWITCH)
    before.fails = set()
    await rig.advance(600)
    assert not to(rig, OLD_WATER, OLD_SWITCH, since=seen)
    assert to(rig, NEW_WATER, since=seen)[0] == LOWEST
    assert (before.value, before.on) == (RELEASE if connection == ESPHOME else LOWEST, True)
    assert "left" not in kept(rig)
    assert "no longer has" not in caplog.text  # never taken for a deleted one


# --- 7: a confirmation settles what its dialog showed ---


async def _both_owed(rig: Rig) -> tuple[Second, FakeNumber, Any]:
    """An old hold told while control runs, its dialog opened; then control goes off, and the
    boiler keeps its water: the notice is now about the boiler's own hand-back."""
    before = await _with_old(rig, ESPHOME, {"left": [_old(ESPHOME)]}, fails={"set_value"})
    await rig.advance(300)
    assert told(rig)
    notice = issue(rig, OWED)
    assert notice is not None
    dialog = await async_create_fix_flow(rig.hass, notice.issue_id, notice.data)
    dialog.hass = rig.hass
    number = FakeNumber(rig.hass, refuse=50.0, value=EXPECTED)
    number.register()  # the boiler refuses the value it is handed back with
    await rig.switch(False)
    await until(rig, lambda: (found := issue(rig, OWED)) is not None
                and found.translation_key == OWED, 600)  # fmt: skip
    return before, number, dialog


async def _answer(rig: Rig, dialog: Any) -> None:
    """The dialog confirmed; Home Assistant then removes the notice it was opened from."""
    result = await dialog.async_step_confirm({})
    assert result["type"] == "create_entry"
    assert rig.entry is not None
    ir.async_delete_issue(rig.hass, DOMAIN, f"{OWED}_{rig.entry.entry_id}")
    await rig.hass.async_block_till_done()


async def test_a_confirmation_of_circuit_2_never_settles_the_boiler_s_own_hand_back(
    rig: Rig,
) -> None:
    before, number, dialog = await _both_owed(rig)
    await _answer(rig, dialog)
    await rig.advance(30)
    assert "left" not in kept(rig)  # that one is settled
    assert control_store(rig)["hand_back_pending"] is True
    notice = issue(rig, OWED)
    assert notice is not None
    assert notice.translation_key == OWED  # still told: the boiler's own
    seen = len(writes(rig))
    number.refuse = None
    await rig.advance(300)
    assert to(rig, FLOW, since=seen)[-1] == 50.0  # and made
    assert control_store(rig)["hand_back_pending"] is False
    assert issue(rig, OWED) is None
    assert not to(rig, OLD_WATER, since=seen)
    assert before.value == FLOOR_WATER


async def test_a_confirmation_of_the_boiler_s_hand_back_leaves_circuit_2_owed_and_told(
    rig: Rig,
) -> None:
    before, _number, _dialog = await _both_owed(rig)
    notice = issue(rig, OWED)
    assert notice is not None
    dialog = await async_create_fix_flow(rig.hass, notice.issue_id, notice.data)
    dialog.hass = rig.hass
    await _answer(rig, dialog)
    await rig.advance(30)
    assert control_store(rig)["hand_back_pending"] is False
    assert "left" in kept(rig)
    notice = issue(rig, OWED)
    assert notice is not None
    assert notice.translation_key == "hand_back_owed_second"
    before.fails = set()
    await rig.advance(600)
    assert (before.value, before.on) == (RELEASE, True)
    assert issue(rig, OWED) is None


@BOTH
async def test_confirmed_with_the_plugin_not_running_only_the_circuit_shown_is_settled(
    rig: Rig, connection: str
) -> None:
    """The entry unloaded: the dialog speaks from the store, and another hold stays in it."""
    before = await _with_old(
        rig, connection, {"left": [_old(connection)]}, control=False, fails={"set_value"}
    )
    rig.hass.states.async_set(FLOW, "50.0", {"unit_of_measurement": "°C"})
    await rig.advance(200)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    notice = issue(rig, OWED)
    assert notice is not None
    dialog = await async_create_fix_flow(rig.hass, notice.issue_id, notice.data)
    dialog.hass = rig.hass
    control_store(rig)["second_circuit"]["left"].append(
        held(connection, setpoint="number.third", switch="switch.third")
    )
    await _answer(rig, dialog)
    assert [one["setpoint"] for one in kept(rig)["left"]] == ["number.third"]
    notice = issue(rig, OWED)
    assert notice is not None  # of the one still owed
    assert notice.translation_key == "hand_back_owed_second"
    assert before.value == FLOOR_WATER


# --- "Fix 12", 1: a hand-back that falls into a long draw of hot water ---


@ANSWERS
async def test_a_hand_back_in_a_draw_stays_owed_judges_nothing_and_ends_after_it(
    rig: Rig, answer: str
) -> None:
    """The module shows its old water and its pump off for the whole draw, as a boiler heating the
    tank may leave it; after it, it takes the lowest water and the hand-back ends."""
    found = await module(rig, answer, idle=True)
    found.keeps, found.switch_says = 45.0, "off"
    found.says(45.0)
    rig.dhw = True
    await rig.advance(20)
    seen = len(writes(rig))
    await off(rig)
    await rig.advance(1800)
    assert "held" in kept(rig)  # owed, and stored
    assert to(rig, WATER2, since=seen) == [LOWEST]
    assert to(rig, SWITCH2, since=seen) in ([], [True])
    rig.dhw = False
    found.keeps, found.switch_says = None, None
    found.says(LOWEST)  # what it was given in the draw shows now
    await rig.advance(400)
    assert (found.value, found.on) == (LOWEST, True)
    assert nothing_owed(rig)
    assert not told(rig)


@ANSWERS
async def test_a_stop_in_a_draw_leaves_the_hand_back_to_the_next_run(rig: Rig, answer: str) -> None:
    found = await module(rig, answer, idle=True)
    rig.dhw = True
    await rig.advance(20)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    assert "held" in kept(rig)
    control_store(rig)["enabled"] = False
    rig.dhw = False
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    rig.hass.states.async_set(FLOW, "50.0", {"unit_of_measurement": "°C"})
    await rig.advance(600)
    assert (found.value, found.on) == (LOWEST, True)
    assert nothing_owed(rig)
    assert not told(rig)


# --- 2: whatever of circuit 2 is out of reach is told, while it is to heat ---


@BOTH
@pytest.mark.parametrize("entity", [WATER2, SWITCH2])
async def test_an_entity_lost_while_the_circuit_heats_is_told_after_three_minutes(
    rig: Rig, connection: str, entity: str
) -> None:
    device = await house(rig, connection)
    await rig.advance(300)
    seen = len(writes(rig))
    device.gone = {entity}
    device.report()
    await rig.advance(control_module.SECOND_OWED_S - 30)
    assert lost(rig) == "off"
    await rig.advance(60)
    assert lost(rig) == "on"
    assert lost_text(rig) == "second_circuit_out_of_reach"
    assert controlling(rig)
    assert LOWEST not in to(rig, WATER2, since=seen)  # nothing is given back
    assert entity not in {written for written, _value in writes(rig, seen)}
    device.gone = set()
    device.report()
    await rig.advance(60)
    assert lost(rig) == "off"
    assert issue(rig, LOST) is None
    assert second_state(rig)["phase"] == "heating"


@BOTH
@pytest.mark.parametrize("entity", [WATER2, SWITCH2])
async def test_a_short_loss_or_one_nobody_misses_is_not_told(
    rig: Rig, connection: str, entity: str
) -> None:
    """Three minutes in a row count, and only while the circuit is asked for."""
    device = await house(rig, connection)
    await rig.advance(300)
    for _ in range(3):
        device.gone = {entity}
        device.report()
        await rig.advance(120)
        device.gone = set()
        device.report()
        await rig.advance(30)
        assert lost(rig) == "off"
    room(rig, "bath", False)
    await until(rig, lambda: not device.on, 1200)
    device.gone = {entity}
    device.report()
    await rig.advance(900)
    assert lost(rig) == "off"
    assert issue(rig, LOST) is None
    room(rig, "bath", True)
    await rig.advance(control_module.SECOND_OWED_S + 60)
    assert lost(rig) == "on"


# --- 3: an old hold that shares an entity with what control sets now ---


@BOTH
async def test_an_old_hold_never_writes_the_switch_the_circuit_has_now(
    rig: Rig, connection: str
) -> None:
    """The setpoint changed, the switch kept: the old water is handed back, and the switch, off as
    nobody calls, is control's alone."""
    before = await _with_old(
        rig,
        connection,
        {"left": [_old(connection, switch=SWITCH2)]},
        fails={"set_value"},
        switch="switch.nobody_s",
    )
    room(rig, "bath", False)
    await until(rig, lambda: to(rig, SWITCH2)[-1:] == [False], 1500)
    seen = len(writes(rig))
    before.fails = set()
    await rig.advance(900)
    assert "left" not in kept(rig)
    assert before.value == (RELEASE if connection == ESPHOME else LOWEST)
    assert True not in to(rig, SWITCH2, since=seen)
    assert not told(rig)
    assert controlling(rig)


@pytest.mark.parametrize(
    ("connection", "changes"),
    [(ESPHOME, {}), (EMS_ESP, {"pump_with_setpoint": False})],
    ids=["esphome", "ems_esp_no"],
)
async def test_an_old_hold_never_writes_the_setpoint_the_circuit_has_now(
    rig: Rig, connection: str, changes: dict[str, Any]
) -> None:
    """The switch changed, the setpoint kept: only the old switch is left as any hand-back does."""
    left = _old(connection, setpoint=WATER2, heats=False, **changes)
    before = await _with_old(
        rig,
        connection,
        {"left": [left]},
        on=False,
        water="number.nobody_s",
        fails={"turn_on"},  # so that it is still owed as control takes the circuit
    )
    await rig.advance(60)
    assert controlling(rig)
    assert "left" in kept(rig)
    seen = len(writes(rig))
    before.fails = set()
    await rig.advance(600)
    assert set(to(rig, WATER2, since=seen)) <= {FLOOR_WATER}
    assert False not in to(rig, SWITCH2)
    assert to(rig, OLD_SWITCH, since=seen) == [True]
    assert before.on
    assert "left" not in kept(rig)
    assert not told(rig)
    assert second_state(rig)["phase"] == "heating"


async def test_with_the_answer_yes_an_old_pump_beside_the_setpoint_of_now_is_the_user_s(
    rig: Rig,
) -> None:
    """Its command could carry a water that is not control's: not touched, and told."""
    left = _old(EMS_ESP, setpoint=WATER2, pump_with_setpoint=True)
    before = await _with_old(
        rig, EMS_ESP, {"left": [left]}, on=False, water="number.nobody_s", fails={"turn_on"}
    )
    await rig.advance(60)
    assert controlling(rig)
    assert "left" in kept(rig)
    seen = len(writes(rig))
    before.fails = set()
    await rig.advance(600)
    assert not to(rig, OLD_SWITCH, since=seen)
    assert set(to(rig, WATER2, since=seen)) <= {FLOOR_WATER}
    assert told(rig)
    await confirm(rig)
    await rig.advance(300)
    assert not told(rig)
    assert set(to(rig, WATER2, since=seen)) <= {FLOOR_WATER}
    assert controlling(rig)


@BOTH
async def test_an_old_hold_with_nothing_of_its_own_left_is_done_without_a_write(
    rig: Rig, connection: str
) -> None:
    """Its device refuses until control has taken the circuit; then the hold is simply done."""
    left = _old(connection, setpoint=WATER2, switch=SWITCH2)
    refused = {"set_value"}
    await _with_old(rig, connection, {"left": [left]}, refused=refused)
    await rig.advance(30)
    assert controlling(rig)
    seen = len(writes(rig))
    refused.clear()
    await rig.advance(600)
    assert set(to(rig, WATER2, since=seen)) == {FLOOR_WATER}
    assert False not in to(rig, SWITCH2)
    assert "left" not in kept(rig)
    assert not told(rig)
    assert second_state(rig)["phase"] == "heating"


@pytest.mark.parametrize("shared", ["setpoint", "switch"])
async def test_an_old_hold_never_writes_circuit_1_s_own_entity_and_follows_the_other(
    rig: Rig, shared: str
) -> None:
    """What was circuit 2's then is the boiler's now: its water, or its heating switch. The other
    entity of the hold refuses until control holds the boiler."""
    if shared == "setpoint":
        left = _old(ESPHOME, setpoint=FLOW)
        own = {"water": "number.nobody_s", "fails": {"turn_on"}, "on": False}
    else:
        left = _old(ESPHOME, switch=CH)
        own = {"switch": "switch.nobody_s", "fails": {"set_value"}}
    before = await _with_old(rig, ESPHOME, {"left": [left]}, **own)
    await rig.advance(60)
    assert controlling(rig)
    assert "left" in kept(rig)
    seen = len(writes(rig))
    before.fails = set()
    await rig.advance(900)
    assert set(to(rig, FLOW, since=seen)) <= {EXPECTED}
    assert to(rig, FLOW)[-1] == EXPECTED
    assert False not in to(rig, CH)
    if shared == "switch":
        assert before.value == RELEASE
        assert len(to(rig, CH, since=seen)) <= 3  # control's own, every five minutes
    else:
        assert before.on
    assert not told(rig)
    assert "left" not in kept(rig)
    assert controlling(rig)


# --- 4: what circuit 1 may be read back through ---


@BOTH
async def test_control_runs_with_its_read_back_named_as_a_circuit_s_return_sensor(
    rig: Rig, connection: str
) -> None:
    devices(rig)
    options = second_options(rig, connection)
    options["circuits"][0]["return_entity"] = options["control"]["confirmed_entity"]
    await set_up(rig, add_current_entry(rig, options))
    await rig.switch(True)
    await rig.advance(300)
    assert controlling(rig)
    assert to(rig, FLOW)[-1] == EXPECTED
    assert second_state(rig)["phase"] == "heating"


# --- nothing of a normal house changes ---


@BOTH
async def test_a_device_in_order_is_handed_back_at_once_with_no_notice_at_all(
    rig: Rig, connection: str
) -> None:
    device = await house(rig, connection)
    await rig.advance(300)
    assert to(rig, FLOW)[-1] == EXPECTED
    await off(rig)
    await rig.advance(20)
    assert (device.value, device.on) == (RELEASE if connection == ESPHOME else LOWEST, True)
    await rig.advance(600)
    assert nothing_owed(rig)
    assert not told(rig)
    assert issue(rig, LOST) is None
