"""W32, step 10 (R6.3) and its nine later points ("Fix 10"), through ``control.py``: how the circuit
the boiler mixes itself is left — the module's pump on with the lowest water, or the user told —,
what a 0 of a module means, what is owed over a restart and through entities of before, and a
circuit out of reach or beside a boiler in fault. Written from the plan and the interface sheet,
not from the code.

The house: radiators on circuit 1, a floor on circuit 2 with a fixed water of 32 °C, at most 40.
"""

# ruff: noqa: F811

from __future__ import annotations

import asyncio
import copy
import logging
from itertools import pairwise
from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.repairs import async_create_fix_flow

from .harness import issues_as_loaded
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
    Rig,
    add_current_entry,
    issue,
    rig,  # noqa: F401
    seed_stores,
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

BOTH = pytest.mark.parametrize("connection", [ESPHOME, EMS_ESP])
# EMS-ESP's question whether the pump's command carries the setpoint: yes (or not known), no.
ANSWERS = pytest.mark.parametrize("answer", ["yes", "no"])
SPACING = 120.0  # the time a write has to show
OWED = "hand_back_owed"
OLD_WATER, OLD_SWITCH = "number.old_flow", "switch.old"
FAULT = "binary_sensor.boiler_fault"


@pytest.fixture(autouse=True)
def _no_wait_for_a_late_report(monkeypatch: pytest.MonkeyPatch) -> None:
    """A stop waits up to ``STOP_REPORT_WAIT_S`` for a device that reports late; under the
    frozen clock of these tests that wait would never end."""
    monkeypatch.setattr(control_module, "STOP_REPORT_WAIT_S", 0.0)


async def module(rig: Rig, answer: str, *, idle: bool, **device: Any) -> Second:
    """EMS-ESP, control on for five minutes; ``idle``: the floor's room calls no more, so its
    pump is off by the plugin's own command."""
    found = await house(rig, EMS_ESP, device=device, second_pump_with_setpoint=answer)
    await rig.advance(300)
    assert found.on
    if idle:
        room(rig, "bath", False)
        await until(rig, lambda: to(rig, SWITCH2)[-1] is False, 1200)
        await rig.advance(60)
        assert not found.on
    return found


async def off(rig: Rig) -> None:
    """Control switched off, and circuit 1's setpoint back at its own value from before, as an
    EMS-ESP's is once the plugin's lapses: what is told then is circuit 2's alone."""
    await rig.switch(False)
    rig.hass.states.async_set(FLOW, "50.0", {"unit_of_measurement": "°C"})


def told(rig: Rig) -> bool:
    """The hand-back that is still owed is told: the alarm and the notice, never one alone."""
    alarm = rig.state("binary_sensor", "alarm_hand_back_failed").state == "on"
    notice = issue(rig, OWED)
    assert alarm is (notice is not None)
    if notice is not None:
        assert notice.translation_key == "hand_back_owed_second"
        assert notice.is_fixable
        assert notice.severity is ir.IssueSeverity.ERROR
    return alarm


def kept(rig: Rig) -> dict[str, Any]:
    """What the store holds of circuit 2."""
    found: dict[str, Any] = control_store(rig).get("second_circuit") or {}
    return found


def nothing_owed(rig: Rig) -> bool:
    return not {"held", "left"} & set(kept(rig))


async def timed(rig: Rig, seconds: float, *entities: str) -> list[float]:
    """When something was written to ``entities`` in the next ``seconds``."""
    found: list[float] = []
    for step in range(int(seconds / 10)):
        seen = len(writes(rig))
        await rig.advance(10)
        found += [step * 10.0] * len(to(rig, *entities, since=seen))
    return found


async def restart(rig: Rig) -> None:
    """Home Assistant restarting: the entry's run ends, the notices come back as it loads them."""
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    issues_as_loaded(rig.hass)
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def confirm(rig: Rig) -> None:
    """The user confirms in the notice that the circuit was set by hand."""
    notice = issue(rig, OWED)
    assert notice is not None
    fix = await async_create_fix_flow(rig.hass, notice.issue_id, notice.data)
    fix.hass = rig.hass
    result = await fix.async_step_confirm({})
    assert result["type"] == "create_entry"
    await rig.hass.async_block_till_done()


# --- 1: handed back, a module ends with the lowest water and its pump on ---


@ANSWERS
@pytest.mark.parametrize("idle", [False, True], ids=["heating", "idle"])
@pytest.mark.parametrize("how", ["off", "unload"])
async def test_handed_back_the_module_ends_at_the_lowest_water_with_its_pump_on(
    rig: Rig, answer: str, idle: bool, how: str
) -> None:
    """Also where its pump was off for want of a call: nothing takes the circuit over, so its
    floor's own valve and thermostat must find water moving."""
    found = await module(rig, answer, idle=idle)
    seen = len(writes(rig))
    if how == "off":
        await off(rig)
        await rig.advance(300)
        assert not told(rig)
    else:
        assert rig.entry is not None
        assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    assert (found.value, found.on) == (LOWEST, True)
    assert False not in to(rig, SWITCH2, since=seen)
    assert set(to(rig, WATER2, since=seen)) == {LOWEST}
    assert nothing_owed(rig)
    if how == "off":
        done = len(second_writes(rig))
        await rig.advance(3600)
        assert len(second_writes(rig)) == done  # and is let alone


async def test_with_the_answer_yes_a_0_lets_the_pump_on_after_two_minutes(rig: Rig) -> None:
    """The lowest water goes out once more after it: the pump's command may have carried the 0."""
    found = await module(rig, "yes", idle=True)
    found.zero_while_off = True
    found.report()
    seen = len(writes(rig))
    await off(rig)
    await rig.advance(SPACING - 20)
    assert second_writes(rig, seen) == [(WATER2, LOWEST)]
    assert "held" in kept(rig)  # owed meanwhile
    await rig.advance(60)
    assert second_writes(rig, seen) == [(WATER2, LOWEST), (SWITCH2, True), (WATER2, LOWEST)]
    await rig.advance(60)
    assert nothing_owed(rig)
    assert not told(rig)


async def test_with_the_answer_no_a_0_lets_the_pump_on_at_once(rig: Rig) -> None:
    found = await module(rig, "no", idle=True)
    found.zero_while_off = True
    found.report()
    seen = len(writes(rig))
    await off(rig)
    assert second_writes(rig, seen) == [(WATER2, LOWEST), (SWITCH2, True)]
    await rig.advance(30)
    assert nothing_owed(rig)


@pytest.mark.parametrize("shows", [45.0, "unknown", "nan", "unavailable"])
async def test_with_the_answer_yes_a_water_unknown_or_too_warm_never_lets_the_pump_on(
    rig: Rig, shows: Any
) -> None:
    """Its command could carry that water to the floor: the lowest goes out three times at most,
    then the user is told, until the module shows itself set."""
    found = await module(rig, "yes", idle=True)
    found.keeps = shows
    found.says(shows)
    seen = len(writes(rig))
    await off(rig)
    times = [0.0, *await timed(rig, 1800, WATER2)]
    assert not to(rig, SWITCH2, since=seen)
    assert len(to(rig, WATER2, since=seen)) <= 3
    assert set(to(rig, WATER2, since=seen)) <= {LOWEST}
    if shows != "unavailable":
        assert len(times) == 3
        assert min(b - a for a, b in pairwise(times)) >= SPACING - 10
    assert told(rig)
    assert not nothing_owed(rig)
    # Set by hand on the module: the notice goes by itself.
    found.keeps, found.on = None, True
    found.says(LOWEST)
    await rig.advance(200)
    assert not told(rig)
    assert nothing_owed(rig)


@pytest.mark.parametrize("shows", [45.0, "unknown", "nan"])
async def test_with_the_answer_no_the_pump_goes_on_whatever_the_module_shows(
    rig: Rig, shows: Any
) -> None:
    found = await module(rig, "no", idle=True)
    found.keeps = shows
    found.says(shows)
    seen = len(writes(rig))
    await off(rig)
    await rig.advance(300)
    assert to(rig, SWITCH2, since=seen) == [True]
    assert to(rig, WATER2, since=seen)[0] == LOWEST


# --- 2 and 3: a 0 of a module, and the pump at once ---


@ANSWERS
async def test_a_0_while_the_floor_does_not_call_is_judged_by_nobody(rig: Rig, answer: str) -> None:
    found = await module(rig, answer, idle=True)
    found.says(0.0)
    await rig.advance(3 * 3600)
    assert lost(rig) == "off"
    assert issue(rig, "second_circuit_lost") is None
    assert second_state(rig)["phase"] == "idle"
    assert controlling(rig)


async def test_a_module_that_shows_water_only_with_its_pump_on_heats_at_once_the_next_time(
    rig: Rig,
) -> None:
    found = await house(
        rig, EMS_ESP, device={"zero_while_off": True}, second_pump_with_setpoint="no"
    )
    first = await until(rig, lambda: found.on)
    assert first >= 2 * SPACING  # tried, once its water was not shown
    await rig.advance(120)
    for _start in range(2):
        room(rig, "bath", False)
        await until(rig, lambda: not found.on, 1200)
        await rig.advance(1800)
        room(rig, "bath", True)
        assert await until(rig, lambda: found.on) <= 20
        await rig.advance(600)
        assert second_state(rig)["phase"] == "heating"
    assert lost(rig) == "off"


async def test_a_0_with_the_answer_yes_is_told_with_the_other_answer_which_then_works(
    rig: Rig,
) -> None:
    found = await house(rig, EMS_ESP, device={"zero_while_off": True})
    await until(rig, lambda: lost(rig) == "on")
    assert not found.on  # never for the heat: its command could have carried the 0
    notice = issue(rig, "second_circuit_lost")
    assert notice is not None
    assert notice.translation_key == "second_circuit_lost_module_zero_unconfirmed"
    await rig.advance(300)
    assert (found.value, found.on) == (LOWEST, True)  # given back with its pump on
    notice = issue(rig, "second_circuit_lost")
    assert notice is not None
    assert notice.translation_key == "second_circuit_lost_module_zero"  # the module reports both
    assert rig.entry is not None
    changed = copy.deepcopy(dict(rig.entry.options))
    changed["circuits"][1]["second_pump_with_setpoint"] = "no"
    found.on = False
    found.report()
    rig.hass.config_entries.async_update_entry(rig.entry, options=changed)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert second_state(rig)["phase"] == "heating"
    assert (found.value, found.on) == (FLOOR_WATER, True)
    assert lost(rig) == "off"
    assert issue(rig, "second_circuit_lost") is None


async def test_a_module_too_warm_is_not_told_with_the_other_answer(rig: Rig) -> None:
    await house(rig, EMS_ESP, device={"keeps": 45.0})
    await until(rig, lambda: lost(rig) == "on")
    notice = issue(rig, "second_circuit_lost")
    assert notice is not None
    assert notice.translation_key == "second_circuit_lost_module_unconfirmed"


# --- 4: given back alone, against a controller that fights ---


@ANSWERS
async def test_given_back_the_lowest_water_goes_out_three_times_and_the_cap_and_the_fault_stay(
    rig: Rig, answer: str
) -> None:
    rig.outdoor = -10.0  # the radiators' curve far above the floor's highest
    rig.live()
    found = await module(rig, answer, idle=False)
    found.keeps = 45.0
    found.says(45.0)
    await until(rig, lambda: lost(rig) == "on")
    seen = len(writes(rig))
    for _turn in range(6):  # the other controller lets go for a while, and is back
        await rig.advance(900)
        assert max(to(rig, FLOW)[-3:]) <= FLOOR_MAX
        found.says(LOWEST)
        await rig.advance(30)
        found.says(45.0)
    assert to(rig, WATER2).count(LOWEST) <= 3
    assert set(to(rig, WATER2, since=seen)) <= {LOWEST}
    assert False not in to(rig, SWITCH2)
    await rig.advance(300)
    assert to(rig, FLOW)[-1] <= FLOOR_MAX
    assert lost(rig) == "on"
    assert issue(rig, "second_circuit_lost") is not None
    assert controlling(rig)


# --- 5: a hand-back that failed, or is owed, is told until it is done ---


@BOTH
async def test_a_hand_back_that_fails_is_told_with_control_off_and_gone_once_done(
    rig: Rig, connection: str
) -> None:
    found = await house(rig, connection)
    await rig.advance(120)
    found.fails = {"set_value", "turn_on"}
    await off(rig)
    await rig.advance(10)
    assert told(rig)
    await rig.advance(3600)  # control being off never clears it
    assert told(rig)
    found.fails = set()
    await until(rig, lambda: not told(rig) and nothing_owed(rig), 400)
    assert (found.value, found.on) == (RELEASE if connection == ESPHOME else LOWEST, True)
    assert nothing_owed(rig)


@BOTH
async def test_a_hand_back_that_fails_is_told_over_a_restart_too(rig: Rig, connection: str) -> None:
    found = await house(rig, connection)
    await rig.advance(120)
    found.fails = {"set_value", "turn_on"}
    await off(rig)
    await rig.advance(30)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    notice = issue(rig, OWED)
    assert notice is not None
    assert notice.is_persistent  # Home Assistant shows it also while the plugin does not run
    assert not nothing_owed(rig)
    issues_as_loaded(rig.hass)
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.advance(200)
    assert told(rig)
    seen = len(writes(rig))
    found.fails = set()
    await until(rig, lambda: not told(rig) and nothing_owed(rig), 400)
    assert to(rig, WATER2, since=seen)[0] == LOWEST
    assert found.on
    assert nothing_owed(rig)
    await restart(rig)
    await rig.advance(200)
    assert not told(rig)


@BOTH
async def test_a_device_not_there_yet_at_the_start_is_told_only_once_it_stays_so(
    rig: Rig, connection: str
) -> None:
    """Control off, and what the last run held to be handed back: its device may still connect."""
    found = await house(
        rig,
        connection,
        control=False,
        stored={"held": held(connection)},
        device={"value": FLOOR_WATER, "on": True, "fails": {"set_value"}},
    )
    await rig.advance(40)
    assert not told(rig)
    await rig.advance(60)
    assert told(rig)
    found.fails = set()
    await until(rig, lambda: not told(rig) and nothing_owed(rig), 400)
    assert nothing_owed(rig)


async def test_a_hand_back_owed_with_no_write_failed_is_told_after_three_minutes(rig: Rig) -> None:
    found = await module(rig, "yes", idle=True)
    found.keeps = "unknown"  # its writes go through, and it says nothing
    found.says("unknown")
    await off(rig)
    await rig.advance(control_module.SECOND_OWED_S - 20)
    assert not told(rig)
    await rig.advance(40)
    assert told(rig)


@BOTH
async def test_the_user_s_word_ends_a_hand_back_that_cannot_be_made(
    rig: Rig, connection: str
) -> None:
    found = await house(rig, connection)
    await rig.advance(120)
    found.fails = {"set_value", "turn_on"}
    await off(rig)
    await rig.advance(30)
    assert told(rig)
    await confirm(rig)
    await rig.advance(10)
    assert not told(rig)
    assert nothing_owed(rig)
    found.fails = set()
    seen = len(writes(rig))
    await rig.advance(1800)
    assert not second_writes(rig, seen)
    await rig.switch(True)  # and control may take the circuit again
    await rig.advance(120)
    assert second_state(rig)["phase"] == "heating"


@BOTH
async def test_control_taking_the_circuit_again_ends_what_was_told(
    rig: Rig, connection: str
) -> None:
    found = await house(rig, connection)
    await rig.advance(120)
    found.fails = {"set_value", "turn_on"}
    await off(rig)
    await rig.advance(30)
    assert told(rig)
    found.fails = set()
    await rig.switch(True)
    await rig.advance(180)
    assert not told(rig)
    assert second_state(rig)["phase"] == "heating"
    assert (found.value, found.on) == (FLOOR_WATER, True)


# --- 6: a hold through entities of before ---


def _old(connection: str, **changes: Any) -> dict[str, Any]:
    return held(connection, **({"setpoint": OLD_WATER, "switch": OLD_SWITCH} | changes))


async def _with_old(
    rig: Rig,
    connection: str,
    stored: Any,
    *,
    control: bool = True,
    there: bool = True,
    refused: set[str] | None = None,
    **old: Any,
) -> Second:
    """The house of now, with what an earlier run held through the old device; ``there``: Home
    Assistant still has its entities; ``refused``: the services circuit 2's device of now refuses,
    emptied by the caller. The old device."""
    found = devices(rig, fails=set() if refused is None else refused)
    shown = {"value": FLOOR_WATER, "on": True} | old
    before = Second(rig.hass, **({"water": OLD_WATER, "switch": OLD_SWITCH} | shown))
    found.old = before
    if there:
        before.report()
    entry = add_current_entry(rig, second_options(rig, connection))
    control_store(rig, entry).update(enabled=control, second_circuit=stored)
    await set_up(rig, entry)
    await rig.switch(control)
    return before


@BOTH
@pytest.mark.parametrize("listed", [True, False], ids=["a_list", "one_mapping"])
async def test_what_an_earlier_run_left_to_hand_back_is_handed_back(
    rig: Rig, connection: str, listed: bool
) -> None:
    """Stored as a list; one mapping, as before it, is read as well."""
    left = _old(connection)
    before = await _with_old(rig, connection, {"left": [left] if listed else left})
    await rig.advance(300)
    assert (before.value, before.on) == (RELEASE if connection == ESPHOME else LOWEST, True)
    assert to(rig, OLD_WATER)[0] == LOWEST
    assert False not in to(rig, OLD_SWITCH)
    assert "left" not in kept(rig)
    assert second_state(rig)["phase"] == "heating"  # the circuit of now goes on beside it


async def test_what_cannot_be_read_of_the_list_never_costs_the_rest(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    wrong = [None, 5, "held", [], {}, _old(EMS_ESP, lowest="nan"), _old(EMS_ESP, device="x")]
    before = await _with_old(rig, EMS_ESP, {"left": [*wrong, _old(EMS_ESP)]})
    await rig.advance(300)
    assert (before.value, before.on) == (LOWEST, True)
    assert controlling(rig)
    assert "left" not in kept(rig)
    assert "cannot be read" in caplog.text


@pytest.mark.parametrize("given", [None, "nan", -5, 99, True, "two", 2])
async def test_a_stored_count_of_writes_that_is_wrong_never_makes_more_of_them(
    rig: Rig, given: Any
) -> None:
    left = _old(EMS_ESP, given=given, given_at=START.timestamp())
    await _with_old(rig, EMS_ESP, {"left": [left]}, keeps=45.0)
    await rig.advance(3600)
    assert len(to(rig, OLD_WATER)) <= (1 if given in (2, 99) else 3)
    assert set(to(rig, OLD_WATER)) <= {LOWEST}
    assert not to(rig, OLD_SWITCH)  # it reports 45 °C all along


@BOTH
@pytest.mark.parametrize("control", [True, False])
async def test_a_hold_through_entities_deleted_is_told_once_and_dropped(
    rig: Rig, connection: str, control: bool, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        await _with_old(rig, connection, {"left": [_old(connection)]}, control=control, there=False)
        await rig.advance(1800)
    assert not to(rig, OLD_WATER, OLD_SWITCH)
    assert len([r for r in caplog.records if OLD_WATER in r.getMessage()]) == 1
    assert "left" not in kept(rig)
    assert not told(rig)
    assert controlling(rig) is control
    # It blocks no save: the new settings run.
    assert rig.entry is not None
    changed = copy.deepcopy(dict(rig.entry.options))
    changed["circuits"][1]["water_temperature"] = 30
    rig.hass.config_entries.async_update_entry(rig.entry, options=changed)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    await rig.switch(True)
    await rig.advance(120)
    assert second_state(rig)["target"] == 30.0


@BOTH
@pytest.mark.parametrize("how", ["unavailable", "registered", "starting"])
async def test_a_hold_through_entities_not_there_just_now_is_kept_and_made_later(
    rig: Rig, connection: str, how: str
) -> None:
    """Unavailable; known to Home Assistant only by its registry; or Home Assistant starting."""
    if how == "registered":
        er.async_get(rig.hass).async_get_or_create(
            "number", "test", "old", suggested_object_id="old_flow"
        )
    elif how == "starting":
        rig.hass.set_state(CoreState.starting)
    before = await _with_old(
        rig,
        connection,
        {"left": [_old(connection)]},
        control=False,
        there=how == "unavailable",
        available=how != "unavailable",
    )
    await rig.advance(600)
    assert "left" in kept(rig)
    before.available = True
    before.report()
    rig.hass.set_state(CoreState.running)
    await rig.advance(600)
    assert (before.value, before.on) == (RELEASE if connection == ESPHOME else LOWEST, True)
    assert "left" not in kept(rig)
    assert not told(rig)


@BOTH
async def test_an_earlier_device_that_refuses_is_asked_no_oftener_than_every_two_minutes(
    rig: Rig, connection: str
) -> None:
    before = await _with_old(rig, connection, {"left": [_old(connection)]}, fails={"set_value"})
    times = await timed(rig, 1800, OLD_WATER)
    assert len(times) >= 2
    assert min(b - a for a, b in pairwise(times)) >= SPACING
    assert controlling(rig)
    assert second_state(rig)["phase"] == "heating"
    before.fails = set()
    await rig.advance(600)
    assert "left" not in kept(rig)


# --- 7: circuit 2 out of reach ---


@BOTH
@pytest.mark.parametrize("gone", ["unavailable", "removed"])
@pytest.mark.parametrize("who", ["room", "vt"])
async def test_with_its_setpoint_out_of_reach_its_off_still_goes_out_and_never_an_on(
    rig: Rig, connection: str, gone: str, who: str
) -> None:
    found = await house(rig, connection)
    await rig.advance(120)
    if gone == "removed":
        found.gone = {WATER2}
    else:
        found.available = False
    found.report()
    await rig.advance(60)
    seen = len(writes(rig))
    if who == "room":
        room(rig, "bath", False)
    else:
        rig.zones.set_helper("off")
    await until(rig, lambda: not found.on, 1200)
    room(rig, "bath", True)
    if who == "vt":
        rig.zones.set_helper("on")
    await rig.advance(900)
    assert set(to(rig, SWITCH2, since=seen)) == {False}
    assert not to(rig, WATER2, since=seen)
    assert controlling(rig)
    assert to(rig, FLOW, since=seen)  # circuit 1 goes on
    found.available, found.gone = True, set()
    found.report()
    await rig.advance(180)
    assert (found.value, found.on) == (FLOOR_WATER, True)


@BOTH
@pytest.mark.parametrize("gone", [(WATER2,), (SWITCH2,), (WATER2, SWITCH2)])
async def test_an_entity_of_circuit_2_missing_from_the_start_never_stops_circuit_1(
    rig: Rig, connection: str, gone: tuple[str, ...]
) -> None:
    """It is told as out of reach after three minutes, gives nothing back, and ends by itself."""
    found = await house(rig, connection, device={"gone": set(gone)})
    await rig.advance(control_module.SECOND_OWED_S - 30)
    assert lost(rig) == "off", second_state(rig)["fault"]
    await rig.advance(430)
    assert controlling(rig)
    assert to(rig, FLOW)[-1] == EXPECTED
    assert not found.on
    assert not {WATER2, SWITCH2} & set(gone) & {entity for entity, _ in second_writes(rig)}
    assert LOWEST not in to(rig, WATER2)
    assert lost(rig) == "on"
    assert second_state(rig)["fault"] == "out_of_reach"
    notice = issue(rig, "second_circuit_lost")
    assert notice is not None
    assert notice.translation_key == "second_circuit_out_of_reach"
    found.gone = set()
    found.report()
    await rig.advance(300)
    assert lost(rig) == "off"
    assert issue(rig, "second_circuit_lost") is None
    assert (found.value, found.on) == (FLOOR_WATER, True)
    assert second_state(rig)["phase"] == "heating"


# --- 9: the boiler's fault while the rooms are still being recognised ---


@BOTH
@pytest.mark.parametrize("fault", [True, False])
async def test_the_boiler_s_fault_in_the_recognition_period_switches_circuit_2_off_too(
    rig: Rig, connection: str, fault: bool
) -> None:
    rig.hass.set_state(CoreState.starting)
    found = devices(rig, value=FLOOR_WATER, on=True)
    rig.hass.states.async_set(FAULT, "off")
    for name in ("living", "bath"):
        rig.zones.set(name, "off", is_ready=None, specific_states=None)  # VT has not started them
    entry_options = second_options(rig, connection)
    entry_options["control"]["comfort_correction"] = False
    entry_options["signals"][Signal.LOW_PRESSURE_FAULT.value] = FAULT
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
    rig.hass.states.async_set(FAULT, "on" if fault else "off")
    await rig.advance(330)  # a fault counts once it has lasted five minutes
    reasons = rig.state("sensor", "control_state").attributes["reasons"]
    assert "zones_recognition" in reasons
    assert ("boiler_fault" in reasons) is fault
    assert found.on is not fault
    if connection == ESPHOME:
        assert to(rig, CH)[-1] is not fault
    if not fault:
        assert False not in to(rig, SWITCH2)
        return
    count = to(rig, SWITCH2).count(True)
    await rig.advance(120)
    assert to(rig, SWITCH2).count(True) == count  # and stays off while the fault does
    rig.hass.states.async_set(FAULT, "off")
    rig.hass.set_state(CoreState.running)
    room(rig, "living", True)
    room(rig, "bath", True)
    await rig.advance(400)
    assert (found.value, found.on) == (FLOOR_WATER, True)
    assert lost(rig) == "off"


# --- a stop and a reload, within their time ---


async def _ticks(rig: Rig, task: asyncio.Future[Any], limit_s: int) -> int:
    """The clock run a second at a time until ``task`` is done; how long that took."""
    for second in range(limit_s):
        for _ in range(50):
            await asyncio.sleep(0)
        if task.done():
            return second
        rig.freezer.tick(1.0)
        async_fire_time_changed(rig.hass)
    raise AssertionError(f"not over within {limit_s} s")


@BOTH
async def test_a_stop_with_a_device_that_never_answers_is_over_in_time_and_leaves_it_owed(
    rig: Rig, connection: str
) -> None:
    """Home Assistant gives every shutdown job 20 s together; circuit 1's hand-back comes first
    and is whole."""
    found = await house(rig, connection)
    await rig.advance(120)
    seen = len(writes(rig))
    found.hangs = asyncio.Event()
    assert rig.entry is not None
    stop = asyncio.ensure_future(rig.hass.config_entries.async_unload(rig.entry.entry_id))
    assert await _ticks(rig, stop, 60) <= control_module.STOP_BUDGET_S
    assert await stop
    first = [value for entity, value in writes(rig, seen) if entity in (FLOW, CH)]
    if connection == ESPHOME:
        assert first  # circuit 1's whole hand-back before circuit 2 is even tried
        assert writes(rig, seen)[0][0] in (FLOW, CH)
    assert not nothing_owed(rig)
    notice = issue(rig, OWED)
    assert notice is not None
    assert notice.is_persistent
    if connection == ESPHOME:  # an EMS-ESP's own release shows later: circuit 1's is told first
        assert notice.translation_key == "hand_back_owed_second"
    found.hangs.set()
    found.hangs = None
    # The next run makes it, and then goes on.
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.advance(300)
    assert not told(rig)
    assert second_state(rig)["phase"] == "heating"
    assert (found.value, found.on) == (FLOOR_WATER, True)


async def test_a_stop_waits_for_no_module_and_the_next_run_puts_its_pump_on(rig: Rig) -> None:
    """The module shows 0 while its pump is off: its two minutes do not fit into a stop."""
    found = await module(rig, "yes", idle=True)
    found.zero_while_off = True
    found.report()
    seen = len(writes(rig))
    assert rig.entry is not None
    stop = asyncio.ensure_future(rig.hass.config_entries.async_unload(rig.entry.entry_id))
    assert await _ticks(rig, stop, 60) <= control_module.STOP_BUDGET_S
    assert second_writes(rig, seen) == [(WATER2, LOWEST)]
    assert not nothing_owed(rig)
    control_store(rig)["enabled"] = False
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.advance(400)
    assert (found.value, found.on) == (LOWEST, True)
    assert nothing_owed(rig)
    assert len(to(rig, WATER2, since=seen)) <= 3
