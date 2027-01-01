"""W66: which marks "too small to heat alone" count at a step (``core/small_rooms.py``), pure.

Written from ``docs/en/development/plans/plan-w66-small-rooms.md`` (S3, S4) with the owner's changes
of 2027-01-01 — near freezing is below 7 °C and over at 9 °C for every room, nothing read of VT's
presets —, never from the code. A mark counts where the returned room is ``small``. The house:
``bath``, marked, a relay that is on; ``hall``, not marked, a shut valve that reads; the limit of
open valves on.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.limits import (
    FROST_ALARM_LIMIT,
    FROST_ALARM_RELEASE,
    handed_back_in_frost,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.small_rooms import FrostWatch, follow_small_rooms
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardConfig,
    GuardRoom,
    GuardState,
    GuardStatus,
    RoomWay,
)

from .test_valve_guard import CFG, HOUR, MIN, T0, relay, room, step, valve

MARKED = replace(CFG, small_rooms=("bath",))
TICK_OFF = replace(MARKED, small_frost_alone=False)
MAX_AGE_S = 900.0
NEAR, NOT_NEAR, NOTHING = True, False, None

type Watches = Mapping[str, FrostWatch]


def zone(temperature: Any, now: float, zone_id: str = "bath", **kw: Any) -> ZoneState:
    """A room VT has started, read now; ``room_sensor_lost=True``: its thermometer not trusted."""
    kw.setdefault("reported_at", now)
    kw.setdefault("heating_enabled", True)
    return ZoneState(zone_id, temperature=temperature, **kw)


def bath(**kw: Any) -> GuardRoom:
    return room("bath", relay("bath-r"), **kw)


def hall(**kw: Any) -> GuardRoom:
    kw.setdefault("asks", False)
    return room("hall", valve("hall-v", 0), **kw)


def marks(
    watches: Watches,
    zones: Sequence[ZoneState],
    now: float,
    *,
    rooms: Sequence[GuardRoom] | None = None,
    option: GuardConfig | None = MARKED,
    unread_ways: Sequence[str] = (),
    max_age_s: float | None = MAX_AGE_S,
    settled: bool = True,
) -> tuple[set[str], dict[str, FrostWatch]]:
    """The rooms whose mark counts at this step, and the watches after it. The function changes
    nothing of the rooms but ``small``, and keeps their order."""
    given = (bath(), hall()) if rooms is None else tuple(rooms)
    found, after = follow_small_rooms(
        watches,
        option,
        given,
        zones,
        now,
        unread_ways=unread_ways,
        max_age_s=max_age_s,
        settled=settled,
    )
    assert [replace(one, small=False) for one in found] == list(given)
    return {one.room_id for one in found if one.small}, after


def near(watches: Watches) -> bool | None:
    return watches["bath"].near


BEFORE = {
    NOTHING: {},
    NEAR: {"bath": FrostWatch(near=True)},
    NOT_NEAR: {"bath": FrostWatch(near=False)},
}

# --- S4: every cell of the table, at its edges ---------------------------------------------------

LOST = {"room_sensor_lost": True}
STALE = {"reported_at": T0 - MAX_AGE_S - 1.0}
# (reading, the zone's fields, near after the step: nothing known before, near before, not near
# before, and whether the hour runs where the room is not near after it).
CELLS = [
    ("below 7, trusted", 6.9, {}, NEAR, NEAR, NEAR),
    ("below 7, not trusted", 6.9, LOST, NEAR, NEAR, NEAR),
    ("far below 7, trusted", -30.0, {}, NEAR, NEAR, NEAR),
    ("7, trusted", 7.0, {}, NEAR, NEAR, NOT_NEAR),
    ("below 9, trusted", 8.9, {}, NEAR, NEAR, NOT_NEAR),
    ("9, trusted", 9.0, {}, NOT_NEAR, NOT_NEAR, NOT_NEAR),
    ("45, trusted", 45.0, {}, NOT_NEAR, NOT_NEAR, NOT_NEAR),
    ("7, not trusted", 7.0, LOST, NEAR, NEAR, NOT_NEAR),
    ("below 9, not trusted", 8.9, LOST, NEAR, NEAR, NOT_NEAR),
    ("9, not trusted", 9.0, LOST, NOTHING, NEAR, NOT_NEAR),
    ("20, not trusted", 20.0, LOST, NOTHING, NEAR, NOT_NEAR),
    ("no temperature", None, {}, NOTHING, NEAR, NOT_NEAR),
    ("an integer too large", 10**400, {}, NOTHING, NEAR, NOT_NEAR),
    ("a flag", True, {}, NOTHING, NEAR, NOT_NEAR),
    ("a text", "3.0", {}, NOTHING, NEAR, NOT_NEAR),
    ("no temperature, not trusted", None, LOST, NOTHING, NEAR, NOT_NEAR),
    ("20, not fresh", 20.0, STALE, NOTHING, NEAR, NOT_NEAR),
    ("3, not fresh: no frost is known", 3.0, STALE, NOTHING, NEAR, NOT_NEAR),
    ("never read", 3.0, {"reported_at": None}, NOTHING, NEAR, NOT_NEAR),
    ("no number", math.nan, {}, NOTHING, NEAR, NOT_NEAR),
    ("-31, a broken sensor", -31.0, {}, NOTHING, NEAR, NOT_NEAR),
    ("46, a broken sensor", 46.0, {}, NOTHING, NEAR, NOT_NEAR),
    ("infinite", math.inf, {}, NOTHING, NEAR, NOT_NEAR),
    ("minus infinite", -math.inf, {}, NOTHING, NEAR, NOT_NEAR),
]


def cell_params() -> list[Any]:
    return [
        pytest.param(t, kw, before, after, id=f"{name} / {before_name}")
        for name, t, kw, *row in CELLS
        for (before_name, before), after in zip(
            (("nothing known", NOTHING), ("near", NEAR), ("not near", NOT_NEAR)), row, strict=True
        )
    ]


@pytest.mark.parametrize(("temperature", "kw", "before", "after"), cell_params())
def test_every_cell_of_the_frost_table(temperature, kw, before, after) -> None:
    """S4: near or not after one step, and with it whether the mark counts; "nothing known" counts
    as marked."""
    counts, watches = marks(BEFORE[before], [zone(temperature, T0, **kw)], T0)
    assert near(watches) is after
    assert counts == (set() if after is NEAR else {"bath"})


RUNS = [
    (name, t, kw, before)
    for name, t, kw, *row in CELLS
    for before, after in zip((NOTHING, NEAR, NOT_NEAR), row, strict=True)
    if after is not NEAR and not (not kw and t in (7.0, 8.9, 9.0, 45.0))  # trusted: none runs
]


@pytest.mark.parametrize(
    ("temperature", "kw", "before"),
    [pytest.param(t, kw, before, id=f"{name} / {before}") for name, t, kw, before in RUNS],
)
def test_after_an_hour_in_such_a_cell_the_room_is_near(temperature, kw, before) -> None:
    """S4: nobody can tell whether it freezes: the mark counts up to 3599 s and not from 3600 s.
    Then a trusted 8 °C keeps it near and a trusted 9 °C ends that."""
    aged = {
        k: (v - T0 if k == "reported_at" and v is not None else v) for k, v in kw.items()
    }  # a stale reading stays as stale

    def at(now: float) -> ZoneState:
        fields = dict(aged)
        if fields.get("reported_at") is not None:
            fields["reported_at"] += now
        return zone(temperature, now, **fields)

    watches: Watches = BEFORE[before]
    for passed in (0.0, 10.0, HOUR / 2, HOUR - 1.0):
        counts, watches = marks(watches, [at(T0 + passed)], T0 + passed)
        assert counts == {"bath"}, passed
    counts, watches = marks(watches, [at(T0 + HOUR)], T0 + HOUR)
    assert counts == set()
    assert near(watches) is True
    later = T0 + HOUR + 10.0
    counts, watches = marks(watches, [zone(8.0, later)], later)
    assert (counts, near(watches)) == (set(), True)
    counts, watches = marks(watches, [zone(9.0, later + 10.0)], later + 10.0)
    assert (counts, near(watches)) == ({"bath"}, False)


@pytest.mark.parametrize("temperature", [7.0, 8.9, 9.0, 20.0])
def test_a_trusted_reading_runs_no_hour(temperature: float) -> None:
    """The other side: a room read and trusted, not near, stays marked for a day."""
    watches: Watches = BEFORE[NOT_NEAR]
    for passed in (0.0, HOUR - 1.0, HOUR, 2 * HOUR, 24 * HOUR):
        counts, watches = marks(watches, [zone(temperature, T0 + passed)], T0 + passed)
        assert counts == {"bath"}, passed


def test_equal_is_equal_with_floating_point_dust() -> None:
    """S4: a reading turned from 44.6 °F or 48.2 °F with its floating point is not below 7 or
    9 °C."""
    dust = 1e-12
    counts, _ = marks(BEFORE[NOT_NEAR], [zone(7.0 - dust, T0)], T0)
    assert counts == {"bath"}
    counts, _ = marks(BEFORE[NEAR], [zone(9.0 - dust, T0)], T0)
    assert counts == {"bath"}


def test_the_frost_alarms_own_limits_are_as_they_were() -> None:
    """The mark's 7 and 9 °C are its own: the alarm "handed back in frost" stays at 5 and 7 °C."""
    assert (FROST_ALARM_LIMIT, FROST_ALARM_RELEASE) == (5.0, 7.0)

    def alarm(temperature: float, active: bool) -> bool | None:
        return handed_back_in_frost(
            [zone(temperature, T0)],
            T0,
            MAX_AGE_S,
            heating_stops=True,
            controlling=False,
            active=active,
        )

    assert [alarm(t, False) for t in (4.9, 5.0, 6.9)] == [True, False, False]
    assert [alarm(t, True) for t in (6.9, 7.0, 8.9)] == [True, False, False]


# --- S4: the hour --------------------------------------------------------------------------------


def test_a_trusted_reading_between_two_silences_starts_the_hour_anew() -> None:
    """S4: the hour runs from the first step of an unbroken row."""
    _, watches = marks({}, [zone(None, T0)], T0)
    back = T0 + 3000.0
    counts, watches = marks(watches, [zone(20.0, back)], back)
    assert (counts, near(watches)) == ({"bath"}, False)
    gone = back + 10.0
    _, watches = marks(watches, [zone(None, gone)], gone)
    counts, watches = marks(watches, [zone(None, gone + HOUR - 1.0)], gone + HOUR - 1.0)
    assert counts == {"bath"}  # T0 + an hour is long over
    counts, _ = marks(watches, [zone(None, gone + HOUR)], gone + HOUR)
    assert counts == set()


def test_one_silence_of_changing_kinds_is_one_hour() -> None:
    """None, then not trusted, then implausible, then not fresh: still the same row of cells."""
    readings = [
        (0.0, zone(None, T0)),
        (900.0, zone(20.0, T0 + 900.0, room_sensor_lost=True)),
        (1800.0, zone(46.0, T0 + 1800.0)),
        (HOUR - 1.0, zone(20.0, T0)),
    ]
    watches: Watches = {}
    for passed, one in readings:
        counts, watches = marks(watches, [one], T0 + passed)
        assert counts == {"bath"}, passed
    counts, _ = marks(watches, [zone(20.0, T0)], T0 + HOUR)
    assert counts == set()


def test_a_start_with_no_temperature_and_vt_reloading_in_between_is_the_same_hour() -> None:
    """A room VT has handed back for its reload, or that is not among the zones at all, tells
    nothing: the hour that runs goes on."""
    gone = ZoneState("bath", started=False, room_sensor_lost=True)
    silent = [
        (0.0, [zone(None, T0)], (bath(), hall())),
        (600.0, [gone], (room("bath", started=False), hall())),
        (1200.0, [], (room("bath", started=False), hall())),
        (HOUR - 1.0, [zone(None, T0 + HOUR - 1.0)], (bath(), hall())),
    ]
    watches: Watches = {}
    for passed, zones, rooms in silent:
        counts, watches = marks(watches, zones, T0 + passed, rooms=rooms)
        assert counts == {"bath"}, passed
    counts, _ = marks(watches, [zone(None, T0 + HOUR)], T0 + HOUR)
    assert counts == set()


def test_the_clock_set_back_in_the_hour_counts_from_now() -> None:
    """S4: no wait grows longer than the hour, and none ends at once."""
    _, watches = marks({}, [zone(None, T0)], T0)
    _, watches = marks(watches, [zone(None, T0 + 3000.0)], T0 + 3000.0)
    back = T0 - 1000.0
    counts, watches = marks(watches, [zone(None, back)], back)
    assert counts == {"bath"}
    counts, watches = marks(watches, [zone(None, back + HOUR - 1.0)], back + HOUR - 1.0)
    assert counts == {"bath"}
    counts, _ = marks(watches, [zone(None, back + HOUR)], back + HOUR)
    assert counts == set()


@pytest.mark.parametrize("temperature", [None, 6.9, 8.0, 9.0, 20.0])
@pytest.mark.parametrize("before", [NOTHING, NEAR, NOT_NEAR])
def test_the_same_now_twice_gives_the_same_answer(temperature, before) -> None:
    """Control judges a step that ends a burn twice."""
    zones = [zone(temperature, T0)]
    once = marks(BEFORE[before], zones, T0)
    assert marks(once[1], zones, T0) == once


# --- S4: the tick, and the mark taken off --------------------------------------------------------


def test_with_the_tick_off_the_mark_always_holds() -> None:
    """At 3 °C, and after hours with no temperature; no watch is kept. With it on, both end the
    mark."""
    for temperature in (3.0, None):
        watches: Watches = {}
        with_tick: Watches = {}
        for passed in (0.0, HOUR, 5 * HOUR):
            one = [zone(temperature, T0 + passed)]
            counts, watches = marks(watches, one, T0 + passed, option=TICK_OFF)
            assert (counts, dict(watches)) == ({"bath"}, {}), (temperature, passed)
            counts, with_tick = marks(with_tick, one, T0 + passed)
        assert counts == set(), temperature


def test_a_mark_taken_off_leaves_no_watch() -> None:
    """A watch is kept for the marked rooms alone: marked again later, nothing is known of it."""
    both = replace(MARKED, small_rooms=("bath", "loo"))
    rooms = (bath(), room("loo", relay("loo-r")), hall())
    zones = [zone(20.0, T0), zone(4.0, T0, "loo")]
    counts, watches = marks({}, zones, T0, rooms=rooms, option=both)
    assert counts == {"bath"}
    assert set(watches) == {"bath", "loo"}
    counts, watches = marks(watches, zones, T0 + 10.0, rooms=rooms)
    assert counts == {"bath"}
    assert set(watches) == {"bath"}


# --- S3: when no mark counts at all --------------------------------------------------------------

WARM = [zone(20.0, T0), zone(20.0, T0, "hall")]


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
    assert marks({}, WARM, T0, rooms=(bath(), *others))[0] == counts


def test_every_room_marked_marks_none() -> None:
    both = replace(MARKED, small_rooms=("bath", "hall"))
    assert marks({}, WARM, T0, option=both)[0] == set()


@pytest.mark.parametrize("openings", [(), (valve("hall-v", 0),)], ids=["no device", "a shut valve"])
def test_a_room_vt_has_not_started_is_one_to_wait_for_only_for_ten_minutes(openings) -> None:
    """S3: after a start the marks count beside an unmarked room VT has not started, whether its
    device is named or not; once the ten minutes are over, only a room VT has started counts — else
    the last other room, disabled in VT, would hold the marked ones until a restart."""
    idle = room("hall", *openings, asks=False, started=False)
    assert marks({}, WARM, T0, rooms=(bath(), idle), settled=False)[0] == {"bath"}
    assert marks({}, WARM, T0, rooms=(bath(), idle), settled=True)[0] == set()
    beside = (bath(), idle, room("attic", valve("attic-v", 0), asks=False))
    assert marks({}, WARM, T0, rooms=beside, settled=True)[0] == {"bath"}
    # One outside the boiler on purpose is never waited for, started or not.
    outside = (bath(), replace(idle, outside=True))
    assert marks({}, WARM, T0, rooms=outside, settled=False)[0] == set()


def test_a_marked_room_vt_has_not_started_is_none_to_wait_for() -> None:
    both = replace(MARKED, small_rooms=("bath", "loo"))
    rooms = (bath(), room("loo", asks=False, started=False))
    assert marks({}, WARM, T0, rooms=rooms, option=both, settled=False)[0] == set()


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
        assert marks({}, WARM, T0, rooms=rooms)[0] == counts, asks


def test_the_locks_cause_in_a_marked_room_or_outside_the_boiler_changes_nothing() -> None:
    both = replace(MARKED, small_rooms=("bath", "loo"))
    zones = [*WARM, zone(20.0, T0, "loo")]
    rooms = (bath(), room("loo", valve("loo-v", None)), hall())
    assert marks({}, zones, T0, rooms=rooms, option=both)[0] == {"bath", "loo"}
    rooms = (bath(), room("towel", valve("towel-v", None), asks=False, outside=True), hall())
    assert marks({}, WARM, T0, rooms=rooms)[0] == {"bath"}


def test_a_circuits_way_that_cannot_be_read_takes_the_marks_off() -> None:
    assert marks({}, WARM, T0, unread_ways=("tank",))[0] == set()
    assert marks({}, WARM, T0, unread_ways=())[0] == {"bath"}


def test_near_is_followed_while_s3_holds_the_marks_off() -> None:
    """Kept in memory also then: 8 °C is near afterwards, as the room was at 4 °C meanwhile."""
    alone = (bath(),)
    counts, watches = marks(BEFORE[NOT_NEAR], [zone(4.0, T0)], T0, rooms=alone)
    assert counts == set()
    after = T0 + 10.0
    counts, watches = marks(watches, [zone(8.0, after)], after)
    assert (counts, near(watches)) == (set(), True)


# --- wrong, missing and mixed-up rooms -----------------------------------------------------------


def test_a_marked_room_nobody_knows_does_nothing() -> None:
    """Removed in VT: its mark does nothing, and the other marks still count."""
    option = replace(MARKED, small_rooms=("bath", "gone"))
    assert marks({}, WARM, T0, option=option)[0] == {"bath"}
    only = replace(MARKED, small_rooms=("gone",))
    for passed in (0.0, HOUR, 2 * HOUR):
        assert marks({}, WARM, T0 + passed, option=only)[0] == set()


def test_a_room_outside_the_boiler_is_never_marked() -> None:
    option = replace(MARKED, small_rooms=("bath", "towel"))
    rooms = (bath(), room("towel", valve("towel-v", 100), asks=False, outside=True), hall())
    assert marks({}, WARM, T0, rooms=rooms, option=option)[0] == {"bath"}


def test_a_marked_room_on_two_circuits_is_marked_on_both() -> None:
    rooms = (
        bath(circuit="floor", way=RoomWay.SHUT_IDLE),
        hall(),
        room("bath", valve("bath-v", 40), circuit="radiators"),
    )
    found, _ = follow_small_rooms(
        {}, MARKED, rooms, WARM, T0, unread_ways=(), max_age_s=MAX_AGE_S, settled=True
    )
    assert [one.small for one in found] == [True, False, True]


@pytest.mark.parametrize(
    "option",
    [None, CFG, replace(MARKED, on=False), replace(CFG, small_rooms=(), small_frost_alone=False)],
    ids=["no option", "no marks", "the limit off", "no marks, the tick off"],
)
def test_without_the_limit_or_a_mark_the_rooms_come_back_as_given(option) -> None:
    rooms = (bath(), hall())
    found, watches = follow_small_rooms(
        BEFORE[NEAR],
        option,
        rooms,
        [zone(3.0, T0)],
        T0,
        unread_ways=(),
        max_age_s=MAX_AGE_S,
        settled=True,
    )
    assert found == rooms
    assert watches == {}


def test_marks_beside_a_limit_that_cannot_be_used_hold_nothing() -> None:
    """A stored number out of its bounds: the limit holds nothing, the marks neither."""
    broken = replace(MARKED, start=math.nan)
    rooms, _ = follow_small_rooms(
        {}, broken, (bath(), hall()), WARM, T0, unread_ways=(), max_age_s=None, settled=True
    )
    state = step(GuardState(), rooms, T0, config=broken)
    assert state.status is GuardStatus.INVALID
    assert state.holding is False


@pytest.mark.parametrize("now", [0.0, -1.0, T0, 1e12])
def test_no_reading_raises_whatever_the_clock(now: float) -> None:
    """Never raises: every cell beside every watch, and a watch from the future."""
    future = {"bath": FrostWatch(near=None, unread_since=now + 10 * MIN)}
    for _, temperature, kw, *_row in CELLS:
        for before in (*BEFORE.values(), future):
            counts, watches = marks(before, [zone(temperature, now, **kw)], now)
            assert counts <= {"bath"}
            assert set(watches) == {"bath"}


def test_without_a_longest_age_a_reading_is_fresh_while_it_was_read() -> None:
    old = [zone(3.0, T0, reported_at=T0 - 24 * HOUR)]
    assert marks({}, old, T0, max_age_s=None)[0] == set()
    assert marks({}, old, T0, max_age_s=MAX_AGE_S)[0] == {"bath"}
