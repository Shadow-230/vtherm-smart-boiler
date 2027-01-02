"""W32, Q1 (the owner, 2026-12-24): one repair names the rooms VT counts for its central boiler but
gives nothing of for ten minutes, while another room is known — for information only: control
treats such a room as one that has stopped calling, and nothing is written to the boiler for the
repair.

What it must not do: name a room in the recognition period or while Home Assistant starts (a
reload of VT raises none); name a room VT does not count, or marked "Outside the boiler on purpose"
(today's repair asks about the first, the second is no room); name any room when every room is
silent (the repair of "no zone known" tells alone); stay once the rooms answer, are removed,
are unticked in VT — or the entry stops.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.const import DOMAIN, SIDEBAR_PAGE
from custom_components.vtherm_smart_boiler.core.zone_watch import (
    NO_ZONE_ISSUE_S,
    RECOGNITION_S,
)

from .harness import restart_entry
from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    blockers,
    issue,
    no_zone_issue,
    not_counted_issue,
    options,
    rig,  # noqa: F401
    set_up,
    start,
    started,
    unit_of,
)
from .test_control_clock import set_back, steps

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEY = "rooms_silent"
WAIT = NO_ZONE_ISSUE_S  # ten minutes, the plan's (the owner, 2026-12-24)


def add_room(rig: Rig, zone: str) -> str:
    """A room VT counts for its central boiler, answering and calling."""
    return rig.zones.add(zone, hvac_action="heating", valve_open_percent=60, on_percent=0.6)


def names(*zones: str) -> str:
    """The text of the issue's ``{rooms}``: the rooms' names, in the order of their entities."""
    return ", ".join(f"fake {zone}" for zone in sorted(zones))


def repair(rig: Rig) -> ir.IssueEntry | None:
    return issue(rig, KEY)


def repairs(rig: Rig) -> list[ir.IssueEntry]:
    """Every issue of the entry whose key is the silent rooms' — never more than one."""
    assert rig.entry is not None
    prefix = f"{KEY}_"
    return [
        found
        for (domain, _id), found in ir.async_get(rig.hass).issues.items()
        if domain == DOMAIN and found.issue_id.startswith(prefix)
    ]


def told(rig: Rig) -> str | None:
    """The rooms the repair names now, ``None`` where there is none."""
    found = repair(rig)
    if found is None:
        return None
    assert found.translation_placeholders is not None
    return found.translation_placeholders["rooms"]


def go_silent(rig: Rig, zone: str, state: str = "unavailable") -> None:
    rig.zones.set(zone, state)


def answers(rig: Rig, zone: str) -> None:
    started(rig, zone)


async def house(rig: Rig, *rooms: str, on: bool = True, **control: Any) -> None:
    """The rig's own room ``living`` and ``rooms`` besides, all answering; set up, control on,
    and settled for a while."""
    for room in rooms:
        add_room(rig, room)
    await start(rig, **control)
    if on:
        await rig.switch(True)
    await rig.advance(30)
    assert repair(rig) is None
    assert no_zone_issue(rig) is None


# --- the wait --------------------------------------------------------------------------------


async def test_one_room_silent_is_named_at_ten_minutes_not_before(rig: Rig) -> None:
    """Just under ten minutes: no repair. Just over: one warning naming the room, nothing to fix,
    not kept past a restart. The room answers again: it goes."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT - 10)
    assert repair(rig) is None
    await rig.advance(30)
    found = repair(rig)
    assert found is not None
    assert found.translation_key == KEY
    assert found.severity is ir.IssueSeverity.WARNING
    assert told(rig) == names("kitchen")
    assert len(repairs(rig)) == 1
    assert no_zone_issue(rig) is None  # a room is known: today's repair does not speak
    assert rig.state("binary_sensor", "alarm_no_zone_known").state == "off"
    answers(rig, "kitchen")
    await rig.advance(20)
    assert repair(rig) is None


async def test_a_room_that_answers_before_ten_minutes_raises_nothing(rig: Rig) -> None:
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT - 40)
    answers(rig, "kitchen")
    await rig.advance(WAIT)  # long enough for the first wait to have run, had it not been reset
    assert repair(rig) is None
    # silent again: ten minutes from then
    go_silent(rig, "kitchen")
    await rig.advance(WAIT - 10)
    assert repair(rig) is None
    await rig.advance(30)
    assert told(rig) == names("kitchen")


@pytest.mark.parametrize("shown", ["unavailable", "unknown", "banana"])
async def test_any_state_that_is_no_mode_makes_a_room_silent(rig: Rig, shown: str) -> None:
    """Wrong input: VT's climate unavailable, unknown, or a mode the plugin does not read."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen", shown)
    await rig.advance(WAIT + 30)
    assert told(rig) == names("kitchen")


async def test_a_thermostat_vt_has_not_started_is_silent(rig: Rig) -> None:
    """Missing input: a mode shown, but VT has not started the thermostat (it is not ready)."""
    await house(rig, "kitchen")
    rig.zones.set("kitchen", "heat", is_ready=False)
    await rig.advance(WAIT + 30)
    assert told(rig) == names("kitchen")
    answers(rig, "kitchen")
    await rig.advance(20)
    assert repair(rig) is None


async def test_two_rooms_the_list_follows_who_is_silent(rig: Rig) -> None:
    """One issue, updated as the rooms come and go: each room has its own ten minutes."""
    await house(rig, "kitchen", "bath")
    go_silent(rig, "kitchen")
    await rig.advance(300)
    go_silent(rig, "bath")
    await rig.advance(WAIT - 300 + 30)  # the kitchen has been silent past ten minutes
    assert told(rig) == names("kitchen")
    await rig.advance(300)  # the bath too
    assert told(rig) == names("bath", "kitchen")
    assert len(repairs(rig)) == 1
    answers(rig, "kitchen")
    await rig.advance(20)
    assert told(rig) == names("bath")
    answers(rig, "bath")
    await rig.advance(20)
    assert repair(rig) is None
    assert repairs(rig) == []


async def test_the_list_is_updated_in_place_one_issue_at_a_time(rig: Rig) -> None:
    await house(rig, "kitchen", "bath")
    go_silent(rig, "kitchen")
    go_silent(rig, "bath")
    await rig.advance(WAIT + 30)
    assert told(rig) == names("bath", "kitchen")
    first = repair(rig)
    assert first is not None
    answers(rig, "bath")
    await rig.advance(20)
    second = repair(rig)
    assert second is not None
    assert second.issue_id == first.issue_id
    assert told(rig) == names("kitchen")
    assert len(repairs(rig)) == 1


# --- the rooms that are no rooms --------------------------------------------------------------


async def test_a_room_removed_from_home_assistant_goes_from_the_repair(rig: Rig) -> None:
    await house(rig, "kitchen", "bath")
    go_silent(rig, "kitchen")
    go_silent(rig, "bath")
    await rig.advance(WAIT + 30)
    assert told(rig) == names("bath", "kitchen")
    rig.zones.stop("kitchen")
    er.async_get(rig.hass).async_remove(rig.zones.entities["kitchen"])
    await rig.advance(30)
    assert told(rig) == names("bath")
    rig.zones.stop("bath")
    er.async_get(rig.hass).async_remove(rig.zones.entities["bath"])
    await rig.advance(30)
    assert repair(rig) is None


async def test_a_room_unticked_in_vt_goes_and_todays_repair_asks_about_it(rig: Rig) -> None:
    """VT does not count it any more: no room, no silent room — the repair that asks whether it
    was left out on purpose is the one that stays."""
    await house(rig, "kitchen", "bath")
    go_silent(rig, "kitchen")
    go_silent(rig, "bath")
    await rig.advance(WAIT + 30)
    assert told(rig) == names("bath", "kitchen")
    rig.zones.configure("kitchen", used_by_controls_central_boiler=False)
    await rig.advance(90)
    assert told(rig) == names("bath")
    assert not_counted_issue(rig, rig.zones.entities["kitchen"]) is not None
    rig.zones.configure("bath", used_by_controls_central_boiler=False)
    await rig.advance(90)
    assert repair(rig) is None
    assert not_counted_issue(rig, rig.zones.entities["bath"]) is not None


async def test_a_silent_room_unticked_in_vt_from_the_start_is_never_named(rig: Rig) -> None:
    add_room(rig, "kitchen")
    rig.zones.configure("kitchen", used_by_controls_central_boiler=False)
    go_silent(rig, "kitchen")
    await start(rig)
    await rig.switch(True)
    await rig.advance(2 * WAIT + 120)
    assert repair(rig) is None
    assert no_zone_issue(rig) is None
    assert not_counted_issue(rig, rig.zones.entities["kitchen"]) is not None


@pytest.mark.parametrize("marked", [True, False])
async def test_a_room_outside_the_boiler_on_purpose_is_never_named(rig: Rig, marked: bool) -> None:
    """A thermostat VT does not count, marked "Outside the boiler on purpose" in its circuit, is
    no room: silent for as long as it likes, no repair — and no question about it either. Not
    marked, it has today's repair and none of the new."""
    kitchen = add_room(rig, "kitchen")
    rig.zones.configure("kitchen", used_by_controls_central_boiler=False)
    go_silent(rig, "kitchen")
    entry_options = options(rig.zones)
    if marked:
        entry_options["circuits"] = [{**STRAIGHT_CIRCUIT, "outside_boiler": [kitchen]}]
    await set_up(rig, add_entry(rig, entry_options))
    await rig.switch(True)
    await rig.advance(2 * WAIT + 120)
    assert repair(rig) is None
    assert no_zone_issue(rig) is None
    assert (not_counted_issue(rig, kitchen) is None) is marked


async def test_a_counted_room_the_circuit_marks_outside_is_not_named(rig: Rig) -> None:
    """The repair is for rooms "not marked Outside the boiler on purpose" (the contract): a room
    VT counts again after it was marked — the stored mark remains — is the user's word that it
    is outside, so it is not named while silent."""
    kitchen = add_room(rig, "kitchen")
    go_silent(rig, "kitchen")
    entry_options = options(rig.zones)
    entry_options["circuits"] = [{**STRAIGHT_CIRCUIT, "outside_boiler": [kitchen]}]
    await set_up(rig, add_entry(rig, entry_options))
    await rig.switch(True)
    await rig.advance(2 * WAIT + 120)  # the start's recognition, then the repair's own wait
    assert repair(rig) is None


# --- every room silent ------------------------------------------------------------------------


async def test_every_room_silent_is_todays_repair_alone(rig: Rig) -> None:
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    go_silent(rig, "living")
    await rig.advance(WAIT + 60)
    assert no_zone_issue(rig) is not None
    assert repair(rig) is None
    await rig.advance(2 * WAIT)
    assert repair(rig) is None


async def test_the_last_known_room_going_silent_hands_the_telling_over(rig: Rig) -> None:
    """Kitchen silent for fifteen minutes, named; then the last known room goes silent too: the
    named repair goes, today's rises after its ten minutes; the first room answers again: the
    other repair goes and the silent one is named at once (its wait ran meanwhile)."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(15 * 60)
    assert told(rig) == names("kitchen")
    go_silent(rig, "living")
    await rig.advance(30)
    assert repair(rig) is None
    await rig.advance(WAIT + 30)
    assert no_zone_issue(rig) is not None
    assert repair(rig) is None
    answers(rig, "living")
    await rig.advance(30)
    assert no_zone_issue(rig) is None
    assert told(rig) == names("kitchen")


async def test_every_room_silent_at_once_is_a_reload_and_the_wait_begins_after_it(rig: Rig) -> None:
    """Every room stops at once — as VT reloading does — and one comes back: the other is not
    named after ten minutes (the recognition period runs first), but after the period and the
    ten minutes."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    go_silent(rig, "living")
    await rig.advance(5 * 60)
    answers(rig, "living")
    await rig.advance(WAIT + 60)  # 11 minutes since the kitchen went silent: not named
    assert repair(rig) is None
    await rig.advance(RECOGNITION_S + WAIT - 60)
    assert told(rig) == names("kitchen")


# --- a reload of VT, the start, the recognition period ----------------------------------------


async def test_a_reload_of_vt_raises_none_when_the_rooms_come_back(rig: Rig) -> None:
    await house(rig, "kitchen")
    rig.zones.withdraw()
    go_silent(rig, "kitchen")
    go_silent(rig, "living")
    await rig.advance(180)
    rig.zones.hand_over()
    answers(rig, "living")
    answers(rig, "kitchen")
    await rig.advance(3 * WAIT)
    assert repair(rig) is None
    assert no_zone_issue(rig) is None


async def test_a_room_that_does_not_come_back_from_a_reload_is_named_after_the_recognition_period(
    rig: Rig,
) -> None:
    """VT reloads; one room is back, the other is not. The recognition period runs its course,
    then the ten minutes: the room is named after both, not before."""
    await house(rig, "kitchen")
    rig.zones.withdraw()
    go_silent(rig, "kitchen")
    go_silent(rig, "living")
    await rig.advance(120)
    rig.zones.hand_over()
    answers(rig, "living")
    await rig.advance(RECOGNITION_S + WAIT - 120 - 90)
    assert repair(rig) is None
    await rig.advance(180)
    assert told(rig) == names("kitchen")


async def test_a_repair_that_stands_is_not_doubled_by_a_reload_of_vt(rig: Rig) -> None:
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 60)
    assert told(rig) == names("kitchen")
    rig.zones.withdraw()
    go_silent(rig, "living")
    await rig.advance(60)
    rig.zones.hand_over()
    answers(rig, "living")
    await rig.advance(2 * WAIT + RECOGNITION_S)
    assert len(repairs(rig)) <= 1
    assert told(rig) == names("kitchen")  # the kitchen never came back: named again in the end


@pytest.mark.parametrize("starting", [True, False])
async def test_a_start_names_none_until_the_recognition_period_and_the_wait_have_run(
    rig: Rig, starting: bool
) -> None:
    """The rooms report one by one after a start; one never does. While Home Assistant starts
    nothing runs; once it runs, the recognition period (10 minutes), then ten minutes."""
    add_room(rig, "kitchen")
    go_silent(rig, "kitchen")
    if starting:
        rig.hass.set_state(CoreState.starting)
    await set_up(rig, add_entry(rig, options(rig.zones)))
    await rig.switch(True)
    if starting:
        await rig.advance(3 * WAIT, step=30.0)
        assert repair(rig) is None
        rig.hass.set_state(CoreState.running)
    await rig.advance(RECOGNITION_S + WAIT - 60, step=30.0)
    assert repair(rig) is None
    await rig.advance(120, step=30.0)
    assert told(rig) == names("kitchen")


async def test_a_restart_with_the_repair_standing_starts_the_wait_anew(rig: Rig) -> None:
    """Nothing of the wait is stored: the plugin restarting, the recognition period and ten
    minutes run again; and the room is named again if it is still silent."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 60)
    assert told(rig) == names("kitchen")
    assert rig.entry is not None
    await restart_entry(rig.hass, rig.entry)
    await rig.advance(WAIT - 60)
    assert repair(rig) is None
    await rig.advance(RECOGNITION_S + WAIT)
    assert told(rig) == names("kitchen")


async def test_the_unit_stopping_takes_the_repair_with_it(rig: Rig) -> None:
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 60)
    assert repair(rig) is not None
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert repair(rig) is None


# --- the clock --------------------------------------------------------------------------------


async def test_a_clock_set_back_starts_the_wait_anew(rig: Rig) -> None:
    """Silent for five minutes, then the wall clock set back an hour: the ten minutes count from
    the set-back, not from before it (and not an hour more)."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(300)
    assert repair(rig) is None
    await set_back(rig)
    await steps(rig, WAIT - 30)
    assert repair(rig) is None
    await steps(rig, 60)
    assert told(rig) == names("kitchen")


async def test_a_clock_set_back_leaves_a_standing_repair_as_it_is(rig: Rig) -> None:
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 60)
    assert told(rig) == names("kitchen")
    await set_back(rig)
    await steps(rig, 30)
    assert told(rig) in (None, names("kitchen"))  # held or counted anew: never another list
    await steps(rig, WAIT + 60)
    assert told(rig) == names("kitchen")
    assert len(repairs(rig)) == 1


async def test_a_clock_set_forward_counts_as_time_gone_by(rig: Rig) -> None:
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(120)
    rig.freezer.move_to(datetime.now(UTC) + timedelta(minutes=4))
    await steps(rig, 10)
    assert repair(rig) is None  # six minutes in
    rig.freezer.move_to(datetime.now(UTC) + timedelta(minutes=5))
    await steps(rig, 10)
    assert told(rig) == names("kitchen")


# --- control ----------------------------------------------------------------------------------


async def test_control_switched_off_does_not_stop_the_repair_nor_restart_its_wait(rig: Rig) -> None:
    """The wait is a fact about the rooms, not the session: with control off the repair is
    raised all the same, and switching control on or off neither starts it again nor takes it
    away."""
    await house(rig, "kitchen", on=False)
    go_silent(rig, "kitchen")
    await rig.advance(WAIT - 10)
    assert repair(rig) is None
    await rig.advance(30)
    assert told(rig) == names("kitchen")  # control never switched on
    await rig.switch(True)
    await rig.advance(30)
    assert told(rig) == names("kitchen")
    await rig.switch(False)
    await rig.advance(30)
    assert told(rig) == names("kitchen")
    answers(rig, "kitchen")
    await rig.advance(30)
    assert repair(rig) is None


async def test_switching_control_on_after_the_wait_began_does_not_restart_it(rig: Rig) -> None:
    await house(rig, "kitchen", on=False)
    go_silent(rig, "kitchen")
    await rig.advance(WAIT - 120)
    await rig.switch(True)
    await rig.advance(180)
    assert told(rig) == names("kitchen")


# --- a device that is unavailable is not a room that is silent --------------------------------


async def test_an_unavailable_device_of_a_room_vt_still_tells_of_names_no_room(rig: Rig) -> None:
    """The room's climate answers — started, in its mode, with its data — while its heater, valve
    or relay is unavailable: not VT's silence, no new repair (a room that cannot call is another
    matter)."""
    add_room(rig, "kitchen")
    rig.zones.configure(
        "kitchen",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.kitchen_heater"],
    )
    rig.hass.states.async_set("switch.kitchen_heater", "unavailable")
    await start(rig)
    await rig.switch(True)
    await rig.advance(2 * WAIT + 120)
    assert repair(rig) is None
    assert no_zone_issue(rig) is None
    rig.zones.set("kitchen", "heat", hvac_action="idle", on_percent=0.0)
    await rig.advance(WAIT + 60)
    assert repair(rig) is None


async def test_a_room_off_in_vt_is_not_silent(rig: Rig) -> None:
    """VT gives its mode ("off"): the room answers, it just does not ask."""
    await house(rig, "kitchen")
    rig.zones.set("kitchen", "off", hvac_action="off")
    await rig.advance(2 * WAIT)
    assert repair(rig) is None


# --- the settings ----------------------------------------------------------------------------


async def test_a_setting_that_reloads_the_entry_leaves_one_repair_in_the_end(rig: Rig) -> None:
    """A save of the settings reloads the entry while the repair stands: nothing is stored of the
    wait, so the room is counted afresh — never two repairs, never another list — and named once
    the recognition period and the ten minutes have run."""
    await house(rig, "kitchen", "bath")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 60)
    assert told(rig) == names("kitchen")
    entry = rig.entry
    assert entry is not None
    rig.hass.config_entries.async_update_entry(
        entry, options={**entry.options, "parameters": {"boiler_min_power": 3.0}}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert len(repairs(rig)) <= 1
    for _ in range(5):
        await rig.advance(WAIT, step=30.0)
        assert len(repairs(rig)) <= 1
        assert told(rig) in (None, names("kitchen"))
    assert told(rig) == names("kitchen")


async def test_a_setting_that_reloads_the_entry_with_the_room_back_leaves_none(rig: Rig) -> None:
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 60)
    assert told(rig) == names("kitchen")
    answers(rig, "kitchen")
    entry = rig.entry
    assert entry is not None
    rig.hass.config_entries.async_update_entry(
        entry, options={**entry.options, "parameters": {"boiler_min_power": 3.0}}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(3 * WAIT, step=30.0)
    assert repair(rig) is None


async def test_a_setting_that_does_not_reload_the_entry_keeps_the_repair(rig: Rig) -> None:
    """A preference saved (no reload): the running entry's watch goes on, the repair stands."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 60)
    assert told(rig) == names("kitchen")
    entry = rig.entry
    assert entry is not None
    unit = unit_of(rig)
    rig.hass.config_entries.async_update_entry(
        entry, options={**entry.options, SIDEBAR_PAGE: False}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert unit_of(rig) is unit  # not reloaded
    await rig.advance(60)
    assert told(rig) == names("kitchen")
    assert len(repairs(rig)) == 1


# --- the boiler ------------------------------------------------------------------------------


async def test_what_is_written_to_the_boiler_is_the_same_with_and_without_the_repair(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The repair is for information: the same ten minutes with a room silent, once with the
    repair held back and once with it standing, write the same to the boiler."""
    await house(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(120)
    mark = len(rig.gateway.calls)
    with monkeypatch.context() as held_back:
        held_back.setattr(control_module, "silent_rooms", lambda watch, now: ())
        await rig.advance(WAIT)
        assert repair(rig) is None
    without = rig.gateway.calls[mark:]
    mark = len(rig.gateway.calls)
    await rig.advance(WAIT)
    assert told(rig) == names("kitchen")
    with_repair = rig.gateway.calls[mark:]
    assert without == with_repair
    assert ("setpoint", EXPECTED) in without
    assert ("setpoint", 0.0) not in rig.gateway.calls
    # and what the boiler holds is not handed back for the repair
    state = rig.state("sensor", "control_state")
    assert state.state == "heating"
    assert blockers(rig) == []


async def test_a_silent_room_is_a_room_that_stopped_calling_the_repair_changes_nothing(
    rig: Rig,
) -> None:
    """The kitchen was the only room calling: once silent, the boiler is asked for no heat from it
    — with or without the repair raised at the ten minutes."""
    await house(rig, "kitchen")
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(60)
    assert rig.state("sensor", "control_state").state == "heating"  # the kitchen calls
    go_silent(rig, "kitchen")
    await rig.advance(60)
    assert rig.state("sensor", "control_state").state != "heating"  # nothing calls
    before = rig.state("sensor", "control_state").state
    await rig.advance(WAIT)
    assert told(rig) == names("kitchen")
    assert rig.state("sensor", "control_state").state == before  # raising the repair moved nothing


# --- the repairs name the rooms by name while VT gives nothing (testbed round 2) ---------------


async def test_a_room_vt_stopped_is_named_by_its_name_in_the_repair(rig: Rig) -> None:
    """VT gives nothing of the kitchen — it stopped its thermostat, whose name nobody had asked
    for — while the living room answers: the repair names it by the name VT declared, not by its
    entity ID."""
    add_room(rig, "kitchen")
    rig.zones.thermostats["kitchen"].name = "Kitchen"
    await house(rig)
    rig.zones.stop("kitchen")
    await rig.advance(WAIT + 60)
    assert told(rig) == "Kitchen"
    assert len(repairs(rig)) == 1


async def test_the_repair_of_no_room_answering_names_the_rooms_while_vt_is_reloaded(
    rig: Rig,
) -> None:
    """VT's thermostats all stopped — reloading, or its entries switched off — for longer than
    the recognition period and ten minutes: "no zone known" names the rooms by the names VT
    declared, not by their entity IDs; it goes once the rooms answer."""
    add_room(rig, "kitchen")
    rig.zones.thermostats["kitchen"].name = "Kitchen"
    rig.zones.thermostats["living"].name = "Salon"
    await house(rig)
    rig.zones.withdraw()
    await rig.advance(RECOGNITION_S + 2 * WAIT)
    found = no_zone_issue(rig)
    assert found is not None
    assert found.translation_placeholders == {"zones": "Kitchen, Salon"}
    rig.zones.hand_over()
    for zone in ("kitchen", "living"):
        answers(rig, zone)
    await rig.advance(60)
    assert no_zone_issue(rig) is None
