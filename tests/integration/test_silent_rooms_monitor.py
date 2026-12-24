"""W32, Q1 and its fix: the repair that names the rooms VT counts but gives nothing of for ten
minutes is told in a house that is only monitored too (no control configured), with the waits the
control unit has: ten minutes, none in the recognition period or while Home Assistant starts, none
for a room marked "Outside the boiler on purpose", and with every room silent today's "no zone
known" repair alone. Nothing is written to the boiler.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest
from homeassistant.core import CoreState

from custom_components.vtherm_smart_boiler.core.zone_watch import NO_ZONE_ISSUE_S, RECOGNITION_S

from .test_control import (  # the rig fixture comes with them
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    issue,
    no_zone_issue,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_silent_rooms import KEY, WAIT, add_room, answers, go_silent, names, repair, told

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def monitored(rig: Rig, *rooms: str, marked: tuple[str, ...] = ()) -> None:
    """The rig's own room ``living`` and ``rooms`` besides, all answering, and an entry with no
    control section: only the monitor runs. ``marked``: rooms the circuit marks outside."""
    entities = {room: add_room(rig, room) for room in rooms}
    entry_options = options(rig.zones)
    entry_options.pop("control")
    if marked:
        entry_options["circuits"] = [
            {**STRAIGHT_CIRCUIT, "outside_boiler": [entities[room] for room in marked]}
        ]
    await set_up(rig, add_entry(rig, entry_options))
    await rig.advance(30)
    assert repair(rig) is None


async def test_a_monitor_names_a_silent_room_at_ten_minutes_not_before(rig: Rig) -> None:
    await monitored(rig, "kitchen")
    assert rig.gateway.calls == []
    go_silent(rig, "kitchen")
    await rig.advance(WAIT - 40)  # the monitor looks every 30 s
    assert repair(rig) is None
    await rig.advance(100)
    found = repair(rig)
    assert found is not None
    assert found.translation_key == KEY
    assert told(rig) == names("kitchen")
    assert no_zone_issue(rig) is None  # a room is known: today's repair does not speak
    answers(rig, "kitchen")
    await rig.advance(30)
    assert repair(rig) is None
    assert rig.gateway.calls == []  # nothing is written for it


async def test_a_monitor_lists_every_silent_room_and_updates_the_list(rig: Rig) -> None:
    await monitored(rig, "kitchen", "attic")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 30)
    assert told(rig) == names("kitchen")
    go_silent(rig, "attic")
    await rig.advance(WAIT + 30)
    assert told(rig) == names("kitchen", "attic")
    answers(rig, "kitchen")
    await rig.advance(30)
    assert told(rig) == names("attic")


async def test_a_monitor_never_names_a_room_marked_outside_though_vt_counts_it(rig: Rig) -> None:
    """The mark is the user's word that the room is outside: silent as long as it likes, no
    repair; the same room unmarked is named."""
    await monitored(rig, "kitchen", "attic", marked=("kitchen",))
    go_silent(rig, "kitchen")
    go_silent(rig, "attic")
    await rig.advance(2 * WAIT + 120)
    assert told(rig) == names("attic")


async def test_a_monitor_names_none_where_the_only_silent_room_is_marked_outside(rig: Rig) -> None:
    await monitored(rig, "kitchen", marked=("kitchen",))
    go_silent(rig, "kitchen")
    await rig.advance(2 * WAIT + 120)
    assert repair(rig) is None
    assert no_zone_issue(rig) is None


async def test_a_monitor_with_every_room_silent_leaves_todays_repair_alone(rig: Rig) -> None:
    await monitored(rig, "kitchen")
    go_silent(rig, "kitchen")
    go_silent(rig, "living")
    await rig.advance(WAIT + 60)
    assert no_zone_issue(rig) is not None
    assert repair(rig) is None


async def test_a_monitor_names_none_while_home_assistant_starts_or_in_the_recognition_period(
    rig: Rig,
) -> None:
    """The wait counts from the end of the start's recognition period, as the control unit's
    does: a room silent from the very start is named only after both."""
    add_room(rig, "kitchen")
    go_silent(rig, "kitchen")
    rig.hass.set_state(CoreState.starting)
    entry_options = options(rig.zones)
    entry_options.pop("control")
    await set_up(rig, add_entry(rig, entry_options))
    await rig.advance(2 * WAIT)
    assert repair(rig) is None  # Home Assistant still starting: nothing counted
    rig.hass.set_state(CoreState.running)
    await rig.advance(RECOGNITION_S - 60)
    assert repair(rig) is None
    await rig.advance(NO_ZONE_ISSUE_S + 120)
    assert told(rig) == names("kitchen")


async def test_a_monitor_stopping_takes_the_repair_with_it(rig: Rig) -> None:
    await monitored(rig, "kitchen")
    go_silent(rig, "kitchen")
    await rig.advance(WAIT + 30)
    assert repair(rig) is not None
    assert rig.entry is not None
    await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert issue(rig, KEY) is None
