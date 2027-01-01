"""W66: the limit of open valves with rooms too small to heat alone (``core/valve_guard.py``), pure.

Written from ``docs/en/development/plans/plan-w66-small-rooms.md`` (S1, S2, S3 and the table of its
"Tests"), never from the code. ``GuardRoom.small`` is the mark as it counts at the step: the marked
rooms' openings together count at most as much as those of the unmarked rooms, and nothing beside
none of them. X is 50, Y 25, the wait 2 minutes, a relay's opening time 3 minutes. Each case holds
beside it what the same house does with no mark.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.small_rooms import follow_small_rooms
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardConfig,
    GuardRoom,
    GuardState,
    GuardStatus,
    Opening,
    RoomWay,
    open_sum,
)

from .test_valve_guard import (
    CFG,
    FREE,
    HELD,
    LOCKED,
    MIN,
    OPENING,
    T0,
    T_S,
    cfg,
    relay,
    room,
    step,
    valve,
)

SMALL = GuardStatus.SMALL_ROOMS


def small(rid: str, *openings: Opening, **kw: Any) -> GuardRoom:
    return room(rid, *openings, small=True, **kw)


def outside(rid: str, *openings: Opening, **kw: Any) -> GuardRoom:
    """A room outside the boiler on purpose: it never asks."""
    return room(rid, *openings, asks=False, outside=True, **kw)


def on_for(device: str, seconds: float) -> Opening:
    """A relay that has been on for ``seconds`` at T0."""
    return relay(device, True, on_since=T0 - seconds)


def open_relay(device: str) -> Opening:
    return on_for(device, T_S)


def unmarked(rooms: Sequence[GuardRoom]) -> tuple[GuardRoom, ...]:
    return tuple(replace(one, small=False) for one in rooms)


def judged(rooms: Sequence[GuardRoom], **kw: Any) -> GuardState:
    """The state at T0, the limit running for ten minutes before with the same rooms: a relay then
    counts its time from its own last change."""
    before = step(GuardState(), rooms, T0 - 10 * MIN, **kw)
    return step(before, rooms, T0, **kw)


# --- the plan's table: before a start ------------------------------------------------------------

BATH = small("bath", open_relay("bath-r"))
TOWEL = outside("towel", valve("towel-v", 100))
SHARED = open_relay("shared-r")
SHARED_OFF = relay("shared-r", False)


@dataclass(frozen=True)
class Row:
    name: str
    rooms: tuple[GuardRoom, ...]
    total: float  # S1's sum
    plain: float  # the sum with no mark
    status: GuardStatus
    unmarked: GuardStatus  # what the same rooms give with no mark
    lock: tuple[str, ...] = ()


TABLE = [
    Row("a marked relay, none open", (BATH, room("hall", valve("h", 0))), 0, 100, SMALL, FREE),
    Row("beside a valve at 24", (BATH, room("hall", valve("h", 24))), 48, 124, SMALL, FREE),
    Row("beside a valve at 25", (BATH, room("hall", valve("h", 25))), 50, 125, FREE, FREE),
    Row("beside a valve at 5, shut", (BATH, room("hall", valve("h", 5))), 0, 100, SMALL, FREE),
    Row(
        "beside a valve the plugin holds open",
        (BATH, room("hall", valve("h", 80, held=True))),
        0,
        100,
        SMALL,
        FREE,
    ),
    Row(
        "beside a valve behind a mixing valve closed for safety",
        (BATH, room("hall", valve("h", 80), way=RoomWay.SHUT_SAFETY)),
        0,
        100,
        SMALL,
        FREE,
    ),
    Row(
        "valves 30 and 20: 50 without the mark",
        (small("bath", valve("b", 30)), room("hall", valve("h", 20))),
        40,
        50,
        SMALL,
        FREE,
    ),
    Row(
        "valves 29 and 20: 49 without the mark",
        (small("bath", valve("b", 29)), room("hall", valve("h", 20))),
        40,
        49,
        HELD,
        HELD,
    ),
    Row(
        "valves 10 and 45: the cap does not touch a small mark",
        (small("bath", valve("b", 10)), room("hall", valve("h", 45))),
        55,
        55,
        FREE,
        FREE,
    ),
    Row(
        "a marked relay on for a minute: the marks at once, not an opening",
        (small("bath", on_for("bath-r", 60)), room("hall", valve("h", 0))),
        0,
        0,
        SMALL,
        OPENING,
    ),
    Row(
        "an unmarked relay on for a minute",
        (BATH, room("hall", on_for("hall-r", 60))),
        0,
        100,
        OPENING,
        FREE,
    ),
    Row(
        "an unmarked relay on for three minutes",
        (BATH, room("hall", on_for("hall-r", 180))),
        200,
        200,
        FREE,
        FREE,
    ),
    Row(
        "a second marked room asks, its valve not read",
        (BATH, small("loo", valve("loo-v", None)), room("hall", valve("h", 0), asks=False)),
        0,
        100,
        SMALL,
        FREE,
    ),
    Row(
        "a marked relay off, its room asks: the marks, not too closed",
        (small("bath", relay("bath-r", False)), room("hall", valve("h", 0))),
        0,
        0,
        SMALL,
        HELD,
    ),
    Row(
        "a marked relay off, its room asks no more",
        (small("bath", relay("bath-r", False), asks=False), room("hall", valve("h", 0))),
        0,
        0,
        HELD,
        HELD,
    ),
    Row(
        "a marked relay off, its room asks, beside a valve at 20",
        (small("bath", relay("bath-r", False)), room("hall", valve("h", 20))),
        20,
        20,
        SMALL,
        HELD,
    ),
    Row(
        "the same beside a valve at 24: together 48 when it comes on",
        (small("bath", relay("bath-r", False)), room("hall", valve("h", 24))),
        24,
        24,
        SMALL,
        HELD,
    ),
    Row(
        "the same beside a valve at 25: enough once it comes on, so too closed now",
        (small("bath", relay("bath-r", False)), room("hall", valve("h", 25))),
        25,
        25,
        HELD,
        HELD,
    ),
    Row(
        "the same beside a valve at 30",
        (small("bath", relay("bath-r", False)), room("hall", valve("h", 30))),
        30,
        30,
        HELD,
        HELD,
    ),
    Row(
        "one relay off that a marked room and an unmarked one name, both asking",
        (small("bath", SHARED_OFF), room("hall", SHARED_OFF)),
        0,
        0,
        HELD,
        HELD,
    ),
    Row(
        "the same in the other order, the unmarked room asking nothing",
        (room("hall", SHARED_OFF, asks=False), small("bath", SHARED_OFF)),
        0,
        0,
        HELD,
        HELD,
    ),
    Row(
        "a marked relay off, its room asks, behind a mixing valve closed for safety",
        (
            small("bath", relay("bath-r", False), way=RoomWay.SHUT_SAFETY),
            room("hall", valve("h", 0)),
        ),
        0,
        0,
        HELD,
        HELD,
    ),
    Row(
        "an unmarked relay off, its room asks: as today",
        (
            small("bath", relay("bath-r", False), asks=False),
            room("hall", relay("hall-r", False)),
        ),
        0,
        0,
        HELD,
        HELD,
    ),
    Row(
        "a marked relay not read is not taken as on",
        (small("bath", relay("bath-r", None)), room("hall", valve("h", 0))),
        0,
        0,
        LOCKED,
        LOCKED,
        ("bath",),
    ),
    Row(
        "a second marked room asks, its valve not read; the first one's relay off, still asking",
        (
            small("bath", relay("bath-r", False)),
            small("loo", valve("loo-v", None)),
            room("hall", valve("h", 0), asks=False),
        ),
        0,
        0,
        SMALL,
        LOCKED,
    ),
    Row(
        "the same, the first one asks no more: the lock, where it stands with no mark",
        (
            small("bath", relay("bath-r", False), asks=False),
            small("loo", valve("loo-v", None)),
            room("hall", valve("h", 0), asks=False),
        ),
        0,
        0,
        LOCKED,
        LOCKED,
        ("loo",),
    ),
    Row(
        "a marked valve at 40, a second marked room asks, its valve not read: the lock",
        (
            small("bath", valve("b", 40)),
            small("loo", valve("l", None)),
            room("hall", valve("h", 0)),
        ),
        0,
        40,
        LOCKED,
        LOCKED,
        ("loo",),
    ),
    Row(
        "one relay both rooms name",
        (small("bath", SHARED), room("hall", SHARED)),
        100,
        100,
        FREE,
        FREE,
    ),
    Row(
        "one relay both rooms name, the other order",
        (room("hall", SHARED), small("bath", SHARED)),
        100,
        100,
        FREE,
        FREE,
    ),
    Row(
        "a radiator outside the boiler lifts no cap",
        (BATH, TOWEL, room("hall", valve("h", 0))),
        0,
        200,
        SMALL,
        FREE,
    ),
    Row(
        "nor in the relay's first minute",
        (small("bath", on_for("bath-r", 60)), TOWEL, room("hall", valve("h", 0))),
        0,
        100,
        SMALL,
        FREE,
    ),
    Row(
        "the same radiator beside an unmarked valve",
        (BATH, TOWEL, room("hall", valve("h", 20))),
        140,
        220,
        FREE,
        FREE,
    ),
    Row(
        "the same radiator, the marked relay off: as today",
        (small("bath", relay("bath-r", False)), TOWEL, room("hall", valve("h", 0))),
        100,
        100,
        FREE,
        FREE,
    ),
    Row(
        "one relay a marked room and one outside the boiler name is the marked one's",
        (small("bath", SHARED), outside("towel", SHARED), room("hall", valve("h", 0))),
        0,
        100,
        SMALL,
        FREE,
    ),
    Row(
        "two marked relays, one cap for both: 24",
        (BATH, small("loo", open_relay("loo-r")), room("hall", valve("h", 24))),
        48,
        224,
        SMALL,
        FREE,
    ),
    Row(
        "two marked relays, one cap for both: 25",
        (BATH, small("loo", open_relay("loo-r")), room("hall", valve("h", 25))),
        50,
        225,
        FREE,
        FREE,
    ),
    Row(
        "two marked valves under the cap together",
        (small("bath", valve("b", 10)), small("loo", valve("l", 10)), room("hall", valve("h", 30))),
        50,
        50,
        FREE,
        FREE,
    ),
    Row(
        "two unmarked valves lift it together",
        (BATH, room("hall", valve("h", 13)), room("attic", valve("a", 12))),
        50,
        125,
        FREE,
        FREE,
    ),
]


@pytest.mark.parametrize("row", TABLE, ids=[row.name for row in TABLE])
def test_a_start_with_marked_rooms(row: Row) -> None:
    """S1 and S2, every row of the plan's table: the sum acted on, the sum with no mark, the state;
    and the same rooms with no mark."""
    state = judged(row.rooms)
    assert state.status is row.status
    assert state.sum_pct == pytest.approx(row.total)
    assert state.all_pct == pytest.approx(row.plain)
    assert state.small_rooms == tuple(sorted(r.room_id for r in row.rooms if r.small))
    assert state.lock_rooms == row.lock
    told = row.plain if row.status in (HELD, LOCKED) else row.total
    assert state.told_pct == pytest.approx(told)
    plain = judged(unmarked(row.rooms))
    assert plain.told_pct == plain.sum_pct
    assert plain.status is row.unmarked
    assert plain.sum_pct == pytest.approx(row.plain)
    assert (plain.small_rooms, plain.all_pct) == ((), None)


def test_the_sum_a_user_is_shown() -> None:
    """Too closed and the lock are told with the real openings, never as 0 % beside a marked valve
    at 49; every other state, and one with no mark, with the sum acted on."""
    rooms = (small("bath", valve("b", 49)), room("hall", valve("h", 0)))
    state = judged(rooms)
    assert (state.status, state.sum_pct, state.told_pct) == (HELD, 0.0, 49.0)
    for status in GuardStatus:
        one = GuardState(status=status, sum_pct=10.0, all_pct=49.0)
        assert one.told_pct == (49.0 if status in (HELD, LOCKED) else 10.0), status
        shut = GuardState(status=status, sum_pct=10.0, all_pct=0.0)  # 0 is a sum, not "not known"
        assert shut.told_pct == (0.0 if status in (HELD, LOCKED) else 10.0), status
        assert GuardState(status=status, sum_pct=10.0).told_pct == 10.0
        assert GuardState(status=status).told_pct is None


def test_the_new_state_is_a_hold() -> None:
    assert SMALL.value == "small_rooms"
    assert GuardState(status=SMALL).holding is True


def test_the_marks_start_empty_and_the_tick_on() -> None:
    config = GuardConfig()
    assert (config.small_rooms, config.small_frost_alone) == ((), True)
    state = GuardState()
    assert (state.small_rooms, state.all_pct) == ((), None)


def test_a_limit_that_is_off_tells_no_marks() -> None:
    for config in (None, replace(CFG, on=False)):
        state = judged((BATH,), config=config)
        assert state.holding is False
        assert (state.small_rooms, state.all_pct) == ((), None)


@pytest.mark.parametrize("junk", [None, True, "50", float("nan"), -1, 101, [], {}])
def test_a_marked_valve_that_reads_junk_counts_nothing_and_never_raises(junk: Any) -> None:
    """Negative: it is then not open, so it puts no cap on anything either."""
    rooms = (small("bath", valve("b", junk), asks=False), room("hall", valve("h", 50)))
    state = judged(rooms)
    assert (state.status, state.sum_pct) == (FREE, 50.0)
    rooms = (small("bath", valve("b", junk), asks=False), TOWEL, room("hall", valve("h", 0)))
    assert judged(rooms).status is FREE  # the radiator outside the boiler, as today


# --- with the marks judged before it (S3) --------------------------------------------------------

MARKED = replace(CFG, small_rooms=("bath",))


def with_marks(rooms: Sequence[GuardRoom], ways: Sequence[str] = ()) -> GuardState:
    """The state at T0, the marks judged by ``follow_small_rooms``, the bath's temperature never
    read but for less than an hour."""
    watches: Any = {}
    state = GuardState()
    for now in (T0 - 10 * MIN, T0):
        found, watches = follow_small_rooms(
            watches,
            MARKED,
            rooms,
            (),
            now,
            unread_ways=ways,
            max_age_s=None,
            settled=now == T0,
        )
        state = step(state, found, now, config=MARKED, unread_ways=ways)
    return state


PLAIN_BATH = room("bath", open_relay("bath-r"))
SPARE = room("spare", valve("spare-v", 0), asks=False)


@pytest.mark.parametrize(
    "hall",
    [
        room("hall", relay("hall-r", None)),
        room("hall", tells=False),
        room("hall"),
    ],
    ids=["a relay not read", "a plain over_climate", "a room that names no device"],
)
def test_the_locks_cause_in_an_unmarked_room_lets_the_marked_relay_heat(hall: GuardRoom) -> None:
    """S3: 100, free, no mark counts, while that room asks; once it does not, the marked relay
    waits again."""
    state = with_marks((PLAIN_BATH, SPARE, hall))
    assert (state.status, state.sum_pct) == (FREE, 100.0)
    assert (state.small_rooms, state.all_pct) == ((), None)
    state = with_marks((PLAIN_BATH, SPARE, replace(hall, asks=False)))
    assert (state.status, state.sum_pct) == (SMALL, 0.0)
    assert state.small_rooms == ("bath",)


def test_a_circuits_way_that_cannot_be_read_lets_the_marked_relay_heat() -> None:
    state = with_marks((PLAIN_BATH, SPARE), ways=("tank",))
    assert (state.status, state.sum_pct, state.small_rooms) == (FREE, 100.0, ())
    assert with_marks((PLAIN_BATH, SPARE)).status is SMALL


# --- in a burn -----------------------------------------------------------------------------------


def burn(
    rooms: Sequence[GuardRoom], seconds: Sequence[float], config: GuardConfig = CFG, **kw: Any
) -> list[GuardState]:
    """A burn that began long ago with a hall open wide; from T0 on the rooms are as given: the
    states at the seconds given, the last step heating."""
    wide = (*rooms, room("wide", valve("wide-v", 100)))
    state = step(GuardState(), wide, T0 - 20 * MIN, config=config, heating=True, **kw)
    state = step(state, wide, T0 - 10.0, config=config, heating=True, **kw)
    assert state.status is FREE
    found = []
    for after in seconds:
        state = step(state, rooms, T0 + after, config=config, heating=True, **kw)
        found.append(state)
    return found


def test_a_burn_goes_on_with_half_of_y_unmarked_and_stops_below_it() -> None:
    """S1: beside a marked relay 12.5 goes on for an hour; 12.4 stops after the wait, not before,
    and the state says it is the marks — the start is what they keep away. Unmarked it goes on."""
    goes = (BATH, room("hall", valve("h", 12.5)))
    assert {s.status for s in burn(goes, (0.0, 120.0, 600.0, 3600.0))} == {FREE}
    stops = (BATH, room("hall", valve("h", 12.4)))
    first, before, at = burn(stops, (0.0, 119.0, 120.0))
    assert first.sum_pct == pytest.approx(24.8)
    assert (first.status, before.status, at.status) == (FREE, FREE, SMALL)
    assert {s.status for s in burn(unmarked(stops), (0.0, 120.0, 3600.0))} == {FREE}


@pytest.mark.parametrize("wait_min", [2, 10])
def test_all_unmarked_shut_in_a_burn_stops_after_the_wait_not_at_three_minutes(wait_min) -> None:
    """S1: a marked valve that is open is a way for the water: rule 6b does not see it as shut."""
    rooms = (BATH, room("hall", valve("h", 0)))
    wait = wait_min * MIN
    states = burn(rooms, (0.0, wait - 1.0, wait), cfg(wait_min=wait_min))
    assert [s.status for s in states] == [FREE, FREE, SMALL]
    assert states[-1].shut_since is None


def test_every_valve_shut_stops_at_three_minutes_but_with_a_bypass() -> None:
    """Rule 6b as today, a marked valve shut too; with a bypass the wait alone counts. What the
    stop is named follows whether the marked room still asks (S2)."""
    long = cfg(wait_min=10)
    for asks, name in ((False, HELD), (True, SMALL)):
        rooms = (small("bath", relay("bath-r", False), asks=asks), room("hall", valve("h", 0)))
        states = burn(rooms, (0.0, 179.0, 180.0), long)
        assert [s.status for s in states] == [FREE, FREE, name]
        states = burn(rooms, (0.0, 180.0, 599.0, 600.0), long, bypass=True)
        assert [s.status for s in states] == [FREE, FREE, FREE, name]


def test_a_marked_relay_through_its_cycles_is_one_hold() -> None:
    """S2: five minutes on, ten off, its room asking all the while: one state, its moment the first
    step's; never "too closed", nor an opening as the relay comes on. Unmarked it is all three."""
    for make, statuses in ((small, {SMALL}), (room, {OPENING, FREE, HELD})):
        state, seen = GuardState(), set()
        for index in range(720):
            now = T0 + 10.0 * index
            on = index % 90 < 30
            since = T0 + 900.0 * (index // 90) + (0.0 if on else 300.0)
            rooms = (
                make("bath", relay("bath-r", on, on_since=since)),
                room("hall", valve("h", 0), asks=False),
            )
            state = step(state, rooms, now)
            seen.add(state.status)
            if make is small:
                assert state.since == T0
        assert seen == statuses


def test_a_stop_by_the_marks_asks_for_the_start_sum_again() -> None:
    """After it, 24 unmarked beside the marked relay is no start, 25 is; the hold counts from the
    step that stopped the burn."""
    *_, stopped = burn((BATH, room("hall", valve("h", 0))), (0.0, 120.0))
    assert stopped.status is SMALL
    for percent, status, since in ((24, SMALL, T0 + 120.0), (25, FREE, T0 + 130.0)):
        again = step(stopped, (BATH, room("hall", valve("h", percent))), T0 + 130.0)
        assert (again.status, again.since) == (status, since)


# --- W9 stays physical ---------------------------------------------------------------------------


@pytest.mark.parametrize("row", TABLE, ids=[row.name for row in TABLE])
@pytest.mark.parametrize("heating", [False, True])
def test_open_sum_knows_no_cap(row: Row, heating: bool) -> None:
    """S1: how far the valves stay open is the same, marked or not."""
    for relays_on in (None, (("bath-r", T0 - T_S), ("shared-r", T0 - T_S))):
        kw: dict[str, Any] = {"heating": heating, "relays_on": relays_on, "opening_s": T_S}
        assert open_sum(row.rooms, T0, **kw) == open_sum(unmarked(row.rooms), T0, **kw)


# --- no mark: today's rule, field by field -------------------------------------------------------
#
# A copy of the rule as it stood before W66, kept by hand from W61's rules (``core.valve_guard``, 1
# to 11), so that a change to the code for the marks shows here where no room is marked.


@dataclass
class Today:
    """W61's limit, kept by hand: ``step`` gives the fields of its state."""

    config: GuardConfig
    first: float | None = None
    everything_read: bool = False
    on_from: dict[str, float] | None = None
    below: float | None = None
    shut: float | None = None
    status: GuardStatus = GuardStatus.OFF
    since: float | None = None

    def step(
        self,
        rooms: Sequence[GuardRoom],
        now: float,
        *,
        heating: bool,
        opening_s: float,
        ways: Sequence[str],
        bypass: bool,
    ) -> dict[str, Any]:
        claiming = {r.circuit for r in rooms if r.asks and r.started and r.circuit}
        seen: dict[str, list[tuple[Opening, bool]]] = {}
        for r in rooms:
            reached = r.way is not RoomWay.SHUT_SAFETY
            if r.way is RoomWay.SHUT_IDLE:
                reached = not heating and ((r.asks and r.started) or r.circuit in claiming)
            for o in r.openings:
                seen.setdefault(o.device_id, []).append((o, reached))

        def read(o: Opening) -> bool:
            return o.on is not None if o.relay else o.percent is not None

        unread = {d for d, each in seen.items() if not all(read(o) for o, _ in each)}
        was_on, on_from = self.on_from or {}, {}
        for d, each in seen.items():
            if all(o.relay and o.on for o, _ in each):
                changes = [o.on_since for o, _ in each if o.on_since and o.on_since <= now]
                on_from[d] = max([was_on.get(d, now), *changes])

        def worth(d: str, o: Opening, reached: bool, full: bool) -> float:
            if not reached or o.held or not read(o):
                return 0.0
            if o.relay:
                waited = full or (d in on_from and now - on_from[d] >= opening_s)
                return 100.0 if o.on and waited else 0.0
            assert o.percent is not None
            return o.percent if o.percent > max(5.0, o.shut_at) else 0.0

        def total(full: bool) -> float:
            return sum(min(worth(d, o, r, full) for o, r in each) for d, each in seen.items())

        self.first = now if self.first is None else self.first
        told = all(r.started or r.openings for r in rooms)
        self.everything_read = (
            self.everything_read
            or (bool(seen) and not unread and told)
            or now - self.first >= 600.0
        )
        counted = total(False)
        x, y, w = self.config.start, self.config.stop, self.config.wait_min
        assert x is not None
        assert y is not None
        assert w is not None
        below = heating and self.everything_read and counted < y
        every_way_shut = (
            bool(seen)
            and not unread
            and all(r.tells and r.openings for r in rooms)
            and all(
                any(not r or (not o.held and worth(d, o, r, True) == 0.0) for o, r in each)
                for d, each in seen.items()
            )
        )
        shut = heating and self.everything_read and not bypass and every_way_shut
        self.below = (now if self.below is None else self.below) if below else None
        self.shut = (now if self.shut is None else self.shut) if shut else None
        if heating:
            free = not (
                (self.below is not None and now - self.below >= w * 60.0)
                or (self.shut is not None and now - self.shut >= 180.0)
            )
        else:
            free = counted >= x
        lock: tuple[str, ...] = ()
        if free:
            status = FREE
        elif total(True) >= x:
            status = OPENING
        else:
            dark = {
                r.room_id
                for r in rooms
                if r.asks
                and (
                    not r.tells or not r.openings or any(o.device_id in unread for o in r.openings)
                )
            }
            lock = tuple(sorted(dark))
            status = LOCKED if lock or ways else HELD
        if status is not self.status:
            self.since = now
        self.status, self.on_from = status, on_from
        return {
            "status": status,
            "since": self.since,
            "sum_pct": counted,
            "start": x,
            "stop": y,
            "not_known": tuple(sorted(unread)),
            "lock_rooms": lock,
            "below_since": self.below,
            "started_at": self.first,
            "all_read": self.everything_read,
            "relays_on": tuple(sorted(on_from.items())),
            "shut_since": self.shut,
            "small_rooms": (),
            "all_pct": None,
        }


def random_rooms(rng: random.Random, now: float, before: Sequence[GuardRoom]) -> list[GuardRoom]:
    """A house of up to five rooms, devices shared now and then; most rooms stay as they were."""
    rooms = []
    for index in range(rng.randint(1, 5)):
        if index < len(before) and rng.random() < 0.8:
            rooms.append(before[index])
            continue
        openings = []
        for place in range(rng.choice((0, 1, 1, 1, 2))):
            is_relay = bool((index + place) % 2)
            shared = "shared-relay" if is_relay else "shared-valve"
            device = f"d{index}{place}" if rng.random() < 0.9 else shared
            if is_relay:
                since = rng.choice((None, now, now - 60.0, now - 400.0))
                openings.append(
                    relay(device, rng.choice((True, True, False, None)), on_since=since)
                )
            else:
                percent = rng.choice((None, 0, 3, 5, 6, 10, 12.5, 20, 25, 30, 50, 75, 100))
                shut_at = rng.choice((0.0, 0.0, 10.0))
                openings.append(valve(device, percent, shut_at=shut_at, held=rng.random() < 0.05))
        gone = rng.random() < 0.1
        rooms.append(
            room(
                f"room{index}",
                *openings,
                asks=rng.random() < 0.6 and not gone,
                tells=rng.random() < 0.9,
                started=rng.random() < 0.9,
                outside=gone,
                way=rng.choice((RoomWay.OPEN,) * 6 + (RoomWay.SHUT_IDLE, RoomWay.SHUT_SAFETY)),
                circuit=rng.choice((None, None, "floor", "main")),
            )
        )
    return rooms


def calling(rooms: Sequence[GuardRoom]) -> list[GuardRoom]:
    """The rooms, each relay of a marked room that asks taken as on where it can be read; one an
    unmarked room names too is that room's, and stays as it is."""
    lifted = {o.device_id for r in rooms if r.small and r.asks for o in r.openings if o.relay}
    lifted -= {o.device_id for r in rooms if not r.small and not r.outside for o in r.openings}

    def full(one: Opening) -> Opening:
        if one.device_id in lifted and one.relay and one.on is not None:
            return replace(one, on=True)
        return one

    return [replace(r, openings=tuple(full(o) for o in r.openings)) for r in rooms]


OPTIONS = [cfg(), cfg(wait_min=10), cfg(start=100, stop=40, wait_min=5), cfg(start=20, stop=5)]


@pytest.mark.parametrize("seed", range(80))
def test_with_no_mark_every_state_is_todays_field_by_field(seed: int) -> None:
    """Nothing changes where no room is marked: random houses over an hour and a half against the
    rule as it was, rooms outside the boiler among them."""
    rng = random.Random(seed)
    config = rng.choice(OPTIONS)
    opening_s = rng.choice((0.0, 180.0, 300.0))
    bypass = rng.random() < 0.3
    today, state, now = Today(config), GuardState(), T0
    rooms: list[GuardRoom] = []
    heating = rng.random() < 0.5
    for _ in range(300):
        rooms = random_rooms(rng, now, rooms) if rng.random() < 0.2 else rooms
        rooms = rooms or random_rooms(rng, now, rooms)
        ways = ("tank",) if rng.random() < 0.05 else ()
        expected = today.step(
            rooms, now, heating=heating, opening_s=opening_s, ways=ways, bypass=bypass
        )
        state = step(
            state,
            rooms,
            now,
            heating=heating,
            config=config,
            opening_s=opening_s,
            unread_ways=ways,
            bypass=bypass,
        )
        assert {name: getattr(state, name) for name in expected} == expected
        heating = not state.holding and rng.random() < 0.95
        now += rng.choice((10.0, 10.0, 30.0, 60.0))


@pytest.mark.parametrize("seed", range(80))
def test_the_marks_only_ever_hold_more_and_bring_no_new_lock(seed: int) -> None:
    """S1, S2, before a start in random houses: with marks heating starts only where it would
    without them; the new state stands exactly where the cap decides: the relays of the marked rooms
    that ask taken as on, heating would start or a relay open without the marks, and not with them;
    the lock and "too closed" only where they stand without them, and with the same rooms named."""
    rng = random.Random(1000 + seed)
    seen: set[GuardStatus] = set()
    for _ in range(300):
        rooms = [
            replace(one, small=not one.outside and rng.random() < 0.5)
            for one in random_rooms(rng, T0, ())
        ]
        ways = ("tank",) if rng.random() < 0.1 else ()
        state = judged(rooms, unread_ways=ways)
        plain = judged(unmarked(rooms), unread_ways=ways)
        allowed = {
            FREE: {FREE},
            OPENING: {FREE, OPENING},
            SMALL: {FREE, OPENING, LOCKED, HELD},
            LOCKED: {LOCKED},
            HELD: {HELD},
        }
        assert plain.status in allowed[state.status], rooms
        if state.status not in (FREE, OPENING):
            called = calling(rooms)
            without = judged(unmarked(called), unread_ways=ways).status in (FREE, OPENING)
            capped = judged(called, unread_ways=ways).status not in (FREE, OPENING)
            assert (state.status is SMALL) is (without and capped), rooms
        assert state.lock_rooms == (plain.lock_rooms if state.status is LOCKED else ())
        assert state.sum_pct is not None
        assert plain.sum_pct is not None
        assert state.sum_pct <= plain.sum_pct
        if state.small_rooms:
            assert state.all_pct == plain.sum_pct
        else:
            assert (state.status, state.all_pct) == (plain.status, None)
        seen.add(state.status)
    assert SMALL in seen
    assert FREE in seen
