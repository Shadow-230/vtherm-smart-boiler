"""W66: which marks "too small to heat alone" count at a step (``core/small_rooms.py``), pure.

Written from ``docs/en/development/plans/plan-w66-small-rooms.md`` (S3) with the changes of
``plan-w67-limits-near-freezing.md``: the judging of near freezing (S4) and the tick went to
``core/near_freezing.py`` (``test_near_freezing.py``), so ``follow_small_rooms(option, rooms, *,
unread_ways, settled)`` judges S3 alone and returns the rooms; never from the code. A mark counts
where the returned room is ``small``. The house: ``bath``, marked, a relay that is on; ``hall``, not
marked, a shut valve that reads; the limit of open valves on.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.limits import (
    FROST_ALARM_LIMIT,
    FROST_ALARM_RELEASE,
)
from custom_components.vtherm_smart_boiler.core.small_rooms import follow_small_rooms
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardConfig,
    GuardRoom,
    GuardState,
    GuardStatus,
    RoomWay,
)

from .test_valve_guard import CFG, T0, relay, room, step, valve

MARKED = replace(CFG, small_rooms=("bath",))


def bath(**kw) -> GuardRoom:
    return room("bath", relay("bath-r"), **kw)


def hall(**kw) -> GuardRoom:
    kw.setdefault("asks", False)
    return room("hall", valve("hall-v", 0), **kw)


def marks(
    rooms: Sequence[GuardRoom] | None = None,
    *,
    option: GuardConfig | None = MARKED,
    unread_ways: Sequence[str] = (),
    settled: bool = True,
) -> set[str]:
    """The rooms whose mark counts at this step. The function changes nothing of the rooms but
    ``small``, and keeps their order."""
    given = (bath(), hall()) if rooms is None else tuple(rooms)
    found = follow_small_rooms(option, given, unread_ways=unread_ways, settled=settled)
    assert [replace(one, small=False) for one in found] == list(given)
    return {one.room_id for one in found if one.small}


def test_the_tick_and_the_frost_watch_are_gone_from_the_small_rooms() -> None:
    """Near freezing is no matter of the marks any more: the module judges S3 alone."""
    from custom_components.vtherm_smart_boiler.core import small_rooms

    assert not hasattr(small_rooms, "FrostWatch")
    assert not hasattr(small_rooms, "SMALL_FROST_BELOW")
    assert not hasattr(GuardConfig(), "small_frost_alone")


def test_the_frost_alarms_own_limits_are_as_they_were() -> None:
    """The frost alarm "handed back in frost" stays at 5 and 7 °C, beside the limits' 7 and 9."""
    assert (FROST_ALARM_LIMIT, FROST_ALARM_RELEASE) == (5.0, 7.0)


def test_a_mark_counts_whatever_the_cold_and_the_lift_is_the_guards() -> None:
    """Whether a room is cold is not looked at here: nothing but the rooms is given."""
    assert marks() == {"bath"}


# --- S3: when no mark counts at all --------------------------------------------------------------


@pytest.mark.parametrize(
    ("others", "counts"),
    [
        ((hall(),), {"bath"}),
        ((), set()),
        ((hall(outside=True),), set()),
        ((room("hall", tells=False, asks=False),), set()),
        ((room("hall", asks=False),), set()),
        ((hall(outside=True), room("attic", valve("attic-v", 0), asks=False)), {"bath"}),
    ],
    ids=[
        "one that tells",
        "none",
        "only one outside the boiler",
        "only one that never tells",
        "only one that names no device",
        "one that tells beside one outside",
    ],
)
def test_no_mark_counts_where_no_unmarked_room_is_left_to_wait_for(others, counts) -> None:
    """S3, first: nothing could ever start otherwise."""
    assert marks((bath(), *others)) == counts


def test_every_room_marked_marks_none() -> None:
    both = replace(MARKED, small_rooms=("bath", "hall"))
    assert marks(option=both) == set()


@pytest.mark.parametrize("openings", [(), (valve("hall-v", 0),)], ids=["no device", "a shut valve"])
def test_a_room_vt_has_not_started_is_one_to_wait_for_only_for_ten_minutes(openings) -> None:
    """S3: after a start the marks count beside an unmarked room VT has not started, whether its
    device is named or not; once the ten minutes are over, only a room VT has started counts — else
    the last other room, disabled in VT, would hold the marked ones until a restart."""
    idle = room("hall", *openings, asks=False, started=False)
    assert marks((bath(), idle), settled=False) == {"bath"}
    assert marks((bath(), idle), settled=True) == set()
    beside = (bath(), idle, room("attic", valve("attic-v", 0), asks=False))
    assert marks(beside, settled=True) == {"bath"}
    # One outside the boiler on purpose is never waited for, started or not.
    outside = (bath(), replace(idle, outside=True))
    assert marks(outside, settled=False) == set()


def test_a_marked_room_vt_has_not_started_is_none_to_wait_for() -> None:
    both = replace(MARKED, small_rooms=("bath", "loo"))
    rooms = (bath(), room("loo", asks=False, started=False))
    assert marks(rooms, option=both, settled=False) == set()


DEAD = [
    ("a valve that cannot be read", (valve("hall-v", None),), {}),
    ("a relay that cannot be read", (relay("hall-r", None),), {}),
    ("one of two valves", (valve("hall-v", 30), valve("hall-w", math.nan)), {}),
    ("one that never tells", (), {"tells": False}),
    ("one that names no device", (), {}),
]


@pytest.mark.parametrize(
    ("openings", "kw"), [row[1:] for row in DEAD], ids=[row[0] for row in DEAD]
)
def test_the_locks_cause_in_an_unmarked_room_that_asks_takes_the_marks_off(openings, kw) -> None:
    """S3, second: an open relay of a marked room then still lets the house heat. While that room
    does not ask, the marks count. ``spare`` tells its opening, so the first rule of S3 is not at
    work."""
    spare = room("spare", valve("spare-v", 0), asks=False)
    for asks, counts in ((True, set()), (False, {"bath"})):
        rooms = (bath(), spare, room("hall", *openings, asks=asks, **kw))
        assert marks(rooms) == counts, asks


def test_the_locks_cause_in_a_marked_room_or_outside_the_boiler_changes_nothing() -> None:
    both = replace(MARKED, small_rooms=("bath", "loo"))
    rooms = (bath(), room("loo", valve("loo-v", None)), hall())
    assert marks(rooms, option=both) == {"bath", "loo"}
    rooms = (bath(), room("towel", valve("towel-v", None), asks=False, outside=True), hall())
    assert marks(rooms) == {"bath"}


def test_a_circuits_way_that_cannot_be_read_takes_the_marks_off() -> None:
    assert marks(unread_ways=("tank",)) == set()
    assert marks(unread_ways=()) == {"bath"}


# --- wrong, missing and mixed-up rooms -----------------------------------------------------------


def test_a_marked_room_nobody_knows_does_nothing() -> None:
    """Removed in VT: its mark does nothing, and the other marks still count."""
    option = replace(MARKED, small_rooms=("bath", "gone"))
    assert marks(option=option) == {"bath"}
    only = replace(MARKED, small_rooms=("gone",))
    assert marks(option=only) == set()


def test_a_room_outside_the_boiler_is_never_marked() -> None:
    option = replace(MARKED, small_rooms=("bath", "towel"))
    rooms = (bath(), room("towel", valve("towel-v", 100), asks=False, outside=True), hall())
    assert marks(rooms, option=option) == {"bath"}


def test_a_marked_room_on_two_circuits_is_marked_on_both() -> None:
    rooms = (
        bath(circuit="floor", way=RoomWay.SHUT_IDLE),
        hall(),
        room("bath", valve("bath-v", 40), circuit="radiators"),
    )
    found = follow_small_rooms(MARKED, rooms, unread_ways=(), settled=True)
    assert [one.small for one in found] == [True, False, True]


@pytest.mark.parametrize(
    "option",
    [None, CFG, replace(MARKED, on=False)],
    ids=["no option", "no marks", "the limit off"],
)
def test_without_the_limit_or_a_mark_the_rooms_come_back_as_given(option) -> None:
    rooms = (bath(), hall())
    assert follow_small_rooms(option, rooms, unread_ways=(), settled=True) == rooms


def test_marks_beside_a_limit_that_cannot_be_used_hold_nothing() -> None:
    """A stored number out of its bounds: the limit holds nothing, the marks neither."""
    broken = replace(MARKED, start=math.nan)
    rooms = follow_small_rooms(broken, (bath(), hall()), unread_ways=(), settled=True)
    assert [one.small for one in rooms] == [False, False]
    state = step(GuardState(), rooms, T0, config=broken)
    assert state.status is GuardStatus.INVALID
    assert state.holding is False


def test_a_list_with_a_room_twice_or_a_blank_is_no_reason_to_fail() -> None:
    option = replace(MARKED, small_rooms=("bath", "bath", ""))
    assert marks(option=option) == {"bath"}
    assert follow_small_rooms(MARKED, (), unread_ways=(), settled=True) == ()
    assert marks(unread_ways=("a", "a")) == set()


def test_the_same_rooms_twice_give_the_same_answer() -> None:
    """Control judges a step that ends a burn twice."""
    rooms = (bath(), hall())
    once = follow_small_rooms(MARKED, rooms, unread_ways=(), settled=True)
    assert follow_small_rooms(MARKED, rooms, unread_ways=(), settled=True) == once
