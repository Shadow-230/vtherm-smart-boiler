"""W67: the limit of open valves where a room near freezing lifts it (``core/valve_guard.py``).

Written from ``docs/en/development/plans/plan-w67-limits-near-freezing.md`` (F2 to F5 and the
"Interfaces": ``follow_guard(..., may_lift=)``, ``GuardState.lifted_by``), never from the code.
``may_lift`` names the rooms near freezing that ask (``lifting_rooms``); the guard judges whether
their own way is open: their own opening counts above 0 or cannot be told (it "has a way"), or a
relay of theirs is on and still opening. Then, and only then, ``lifted_by`` names them, the status
is ``free`` or ``opening`` and no mark counts; otherwise every rule stands whole. X is 50, Y 25,
the wait 2 minutes, a relay's opening time 3 minutes.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardConfig,
    GuardRoom,
    GuardState,
    GuardStatus,
    RoomWay,
    follow_guard,
)

from .test_valve_guard import CFG, FREE, HELD, LOCKED, OPENING, T0, T_S, relay, room, valve
from .test_valve_guard_small import SMALL, on_for, small

COLD = "cold"
WAIT_S = 120.0  # the wait before the stop


def lifted(
    previous: GuardState,
    rooms: Sequence[GuardRoom],
    t: float,
    *,
    may_lift: Sequence[str] = (COLD,),
    heating: bool = False,
    config: GuardConfig | None = CFG,
    unread_ways: Sequence[str] = (),
    bypass: bool = False,
) -> GuardState:
    return follow_guard(
        previous,
        config,
        rooms,
        t,
        heating=heating,
        opening_s=T_S,
        unread_ways=unread_ways,
        bypass=bypass,
        may_lift=may_lift,
    )


def first(rooms: Sequence[GuardRoom], **kw: Any) -> GuardState:
    return lifted(GuardState(), rooms, T0, **kw)


def hall(percent: Any = 0, **kw: Any) -> GuardRoom:
    kw.setdefault("asks", False)
    return room("hall", valve("hall-v", percent), **kw)


def cold(*openings: Any, **kw: Any) -> GuardRoom:
    return room(COLD, *openings, **kw)


def test_the_state_starts_with_nothing_lifted() -> None:
    assert GuardState().lifted_by == ()
    assert GuardConfig().frost_kept == ()
    assert not hasattr(GuardConfig(), "small_frost_alone")


# --- F2: its own way is not surely shut ---------------------------------------------------------

# (name, the cold room, whether it lifts before a start, the status then, the status with no lift)
WAYS: list[tuple[str, GuardRoom, bool, GuardStatus, GuardStatus]] = [
    ("valve at 0", cold(valve("cold-v", 0)), False, HELD, HELD),
    ("valve at 5: shut", cold(valve("cold-v", 5)), False, HELD, HELD),
    ("valve at 5.1", cold(valve("cold-v", 5.1)), True, FREE, HELD),
    ("valve at 6", cold(valve("cold-v", 6)), True, FREE, HELD),
    ("valve at 10", cold(valve("cold-v", 10)), True, FREE, HELD),
    ("valve at VT's closed position", cold(valve("cold-v", 30, shut_at=30)), False, HELD, HELD),
    ("valve above VT's closed position", cold(valve("cold-v", 35, shut_at=30)), True, FREE, HELD),
    ("valve below VT's closed position", cold(valve("cold-v", 25, shut_at=30)), False, HELD, HELD),
    ("valve the plugin holds open", cold(valve("cold-v", 40, held=True)), False, HELD, HELD),
    ("two valves, both shut", cold(valve("a", 0), valve("b", 5)), False, HELD, HELD),
    ("two valves, one open", cold(valve("a", 0), valve("b", 10)), True, FREE, HELD),
    ("a valve not read", cold(valve("cold-v", None)), True, FREE, LOCKED),
    ("a valve not a number", cold(valve("cold-v", float("nan"))), True, FREE, LOCKED),
    ("one valve shut, one not read", cold(valve("a", 0), valve("b", None)), True, FREE, LOCKED),
    ("names no device", cold(), True, FREE, LOCKED),
    ("never tells its opening", cold(tells=False), True, FREE, LOCKED),
    ("a relay off", cold(relay("cold-r", False)), False, HELD, HELD),
    ("a relay found on counts its opening time from this step", cold(on_for("cold-r", T_S)),
     True, OPENING, OPENING),
    ("a relay on, still opening", cold(on_for("cold-r", 60.0)), True, OPENING, OPENING),
    ("a relay not read", cold(relay("cold-r", None)), True, FREE, LOCKED),
    ("behind a mixing valve closed for safety", cold(valve("cold-v", 10), way=RoomWay.SHUT_SAFETY),
     False, HELD, HELD),
    ("behind a mixing valve closed as no room claims its water, before a start",
     cold(valve("cold-v", 10), way=RoomWay.SHUT_IDLE), True, FREE, HELD),
]  # fmt: skip


@pytest.mark.parametrize(
    ("one", "lifts", "status", "unlifted"),
    [pytest.param(*row[1:], id=row[0]) for row in WAYS],
)
def test_the_room_lifts_the_limits_only_where_its_own_way_is_not_surely_shut(
    one, lifts, status, unlifted
) -> None:
    """Before a start, beside an unlit hall: with the lift named, and the same with none."""
    state = first([one, hall()])
    assert state.lifted_by == ((COLD,) if lifts else ())
    assert state.status is status
    assert state.holding is (status is not FREE)
    plain = first([one, hall()], may_lift=())
    assert plain.lifted_by == ()
    assert plain.status is unlifted
    if not lifts:
        assert state == plain  # nothing lifted: every rule stands whole


def test_a_relay_only_opening_is_an_ordinary_start_and_on_a_first_sight_too() -> None:
    """Just on: opening, as rule 7; found on at the first step it counts from that step."""
    state = first([cold(relay("cold-r", True)), hall()])
    assert (state.status, state.lifted_by) == (OPENING, (COLD,))
    later = lifted(state, [cold(relay("cold-r", True)), hall()], T0 + T_S)
    assert (later.status, later.lifted_by) == (FREE, (COLD,))


def test_behind_a_mixing_valve_closed_as_idle_the_water_does_not_pass_in_a_burn() -> None:
    """Rule 10: as no room claims its water it counts 0 while the plugin heats."""
    rooms = [cold(valve("cold-v", 10), way=RoomWay.SHUT_IDLE), hall()]
    state = first(rooms, heating=True)
    assert state.lifted_by == ()


def test_a_device_two_rooms_name_counts_at_the_lower_reading() -> None:
    """Rule 2: one valve, read 10 by one room and 3 by the other: 3 is shut; both at 10 is open."""
    shared = room("other", valve("shared", 3), asks=False)
    assert first([cold(valve("shared", 10)), shared]).lifted_by == ()
    assert first(
        [cold(valve("shared", 10)), room("other", valve("shared", 10), asks=False)]
    ).lifted_by == (COLD,)


def test_a_room_the_guard_does_not_know_lifts_nothing() -> None:
    rooms = [cold(valve("cold-v", 0)), hall()]
    assert first(rooms, may_lift=("ghost",)) == first(rooms, may_lift=())
    assert first(rooms, may_lift=("ghost", "")).lifted_by == ()


def test_only_the_rooms_named_may_lift() -> None:
    """The hall's valve is open, the cold room's shut: the hall is not near freezing."""
    state = first([cold(valve("cold-v", 0)), hall(10)], may_lift=())
    assert state.lifted_by == ()
    state = first([cold(valve("cold-v", 0)), room("hall", valve("hall-v", 10))], may_lift=(COLD,))
    assert state.lifted_by == ()
    assert state.status is HELD


def test_two_rooms_lift_together_and_only_those_with_a_way_are_named() -> None:
    rooms = [
        room("b", valve("b-v", 10)),
        room("a", valve("a-v", 20)),
        room("c", valve("c-v", 0)),
        hall(),
    ]
    state = first(rooms, may_lift=("c", "b", "a"))
    assert state.lifted_by == ("a", "b")  # sorted
    assert first(rooms, may_lift=("a", "b")).lifted_by == ("a", "b")
    assert first(rooms, may_lift=("c",)).lifted_by == ()


def test_one_room_is_enough_and_the_other_can_be_off_the_list() -> None:
    rooms = [room("a", valve("a-v", 10)), room("b", valve("b-v", 0)), hall()]
    assert first(rooms, may_lift=("a",)).lifted_by == ("a",)
    assert first(rooms, may_lift=("a", "b")).lifted_by == ("a",)


# --- F3: while the limits are lifted ------------------------------------------------------------


def test_a_sum_of_6_is_free_before_a_start_with_the_sum_told_as_it_is() -> None:
    state = first([cold(valve("cold-v", 6)), hall()])
    assert state.status is FREE
    assert state.lifted_by == (COLD,)
    assert (state.sum_pct, state.start, state.stop) == (6.0, 50.0, 25.0)
    assert state.small_rooms == ()
    assert state.all_pct is None
    assert state.holding is False
    assert state.lock_rooms == ()
    held = first([cold(valve("cold-v", 6)), hall()], may_lift=())
    assert (held.status, held.sum_pct) == (HELD, 6.0)


def test_a_sum_of_6_goes_on_being_free_after_an_hour_of_burn() -> None:
    """Neither wait runs: the sum stands below Y for an hour and the burn is not cut."""
    rooms = [cold(valve("cold-v", 6)), hall()]
    state = GuardState()
    for index in range(0, 361):
        now = T0 + 10.0 * index
        state = lifted(state, rooms, now, heating=True)
        assert state.status is FREE, index
        assert state.below_since is None
        assert state.shut_since is None
    assert state.lifted_by == (COLD,)
    state = GuardState()
    for index in range(0, 13):
        state = lifted(state, rooms, T0 + 10.0 * index, heating=True, may_lift=())
    assert state.status is HELD  # the same house with no lift ends after the wait


def test_the_cold_rooms_valve_shut_and_another_room_at_10_is_held() -> None:
    """Its own way is shut: the limit stands, whatever the others do."""
    state = first([cold(valve("cold-v", 0)), room("hall", valve("hall-v", 10))])
    assert (state.status, state.lifted_by, state.sum_pct) == (HELD, (), 10.0)


def test_a_valve_not_read_elsewhere_locks_as_ever_while_the_cold_room_is_shut() -> None:
    rooms = [cold(valve("cold-v", 0)), room("hall", valve("hall-v", None))]
    state = first(rooms)
    assert state.status is LOCKED
    assert state.lock_rooms == ("hall",)
    assert state.lifted_by == ()
    assert state == first(rooms, may_lift=())


def test_the_same_lock_is_lifted_where_the_cold_room_has_a_way() -> None:
    """Nothing is locked then: the lock's cause is in the rest of the house, and the cold room
    may get its heat."""
    rooms = [cold(valve("cold-v", 10)), room("hall", valve("hall-v", None))]
    state = first(rooms)
    assert (state.status, state.lifted_by, state.lock_rooms) == (FREE, (COLD,), ())
    for heating in (False, True):
        state = first(rooms, heating=heating)
        assert state.status is FREE
        assert state.holding is False


def test_a_circuits_way_not_read_locks_as_ever_and_is_lifted_with_a_way() -> None:
    shut = [cold(valve("cold-v", 0)), hall()]
    assert first(shut, unread_ways=("tank",)).status is LOCKED
    assert first(shut, unread_ways=("tank",)).lifted_by == ()
    opened = [cold(valve("cold-v", 10)), hall()]
    assert first(opened, unread_ways=("tank",)).status is FREE


def test_the_cold_room_and_a_lock_in_its_own_room_that_cannot_be_read() -> None:
    """A room that asks and names no device is in a lock with no mark: near freezing it has a
    way, and is free."""
    state = first([cold(), hall()])
    assert (state.status, state.lifted_by, state.lock_rooms) == (FREE, (COLD,), ())


def test_a_relay_just_on_is_opening_before_a_start_and_free_in_a_burn() -> None:
    rooms = [cold(relay("cold-r", True, on_since=T0 - 10.0)), hall()]
    before = first(rooms)
    assert (before.status, before.lifted_by) == (OPENING, (COLD,))
    assert before.holding is True
    burning = first(rooms, heating=True)
    assert (burning.status, burning.lifted_by) == (FREE, (COLD,))


def test_in_a_burn_a_way_only_opening_stops_no_wait_and_one_that_is_open_does() -> None:
    """F3: another room's valve at 8 % keeps the call up, below Y. The cold room's relay is on but
    still opening: the wait of rule 6 runs as without the lift; once the relay has opened, it
    ends."""
    rooms = [cold(relay("cold-r", True, on_since=T0)), hall(8, asks=True)]
    state = first(rooms, heating=True)
    assert (state.status, state.lifted_by, state.below_since) == (FREE, (COLD,), T0)
    state = lifted(state, rooms, T0 + 100.0, heating=True)
    assert (state.status, state.lifted_by, state.below_since) == (FREE, (COLD,), T0)
    state = lifted(state, rooms, T0 + T_S + 1.0, heating=True)
    assert (state.status, state.lifted_by, state.below_since) == (FREE, (COLD,), None)


def test_in_a_burn_the_wait_run_in_an_opening_part_holds_in_the_off_part() -> None:
    """The relay on for a minute, off again: the wait went on through the minute, so once it is
    over the room's off part holds; and the lift in a later opening part does not start it again."""
    on = [cold(relay("cold-r", True, on_since=T0)), hall(8, asks=True)]
    off = [cold(relay("cold-r", False, on_since=T0 + 60.0)), hall(8, asks=True)]
    state = first(on, heating=True)
    state = lifted(state, off, T0 + 60.0, heating=True)
    assert (state.status, state.lifted_by) == (FREE, ())
    state = lifted(state, off, T0 + WAIT_S + 10.0, heating=True)
    assert (state.status, state.lifted_by) == (HELD, ())
    again = [cold(relay("cold-r", True, on_since=T0 + 200.0)), hall(8, asks=True)]
    state = lifted(state, again, T0 + 210.0, heating=False)
    assert (state.status, state.lifted_by) == (OPENING, (COLD,))  # no start: it is still opening


def test_a_cold_room_on_two_circuits_lifts_by_the_one_that_is_open() -> None:
    """One circuit closed for safety and one open: its water passes there, so it lifts. Its only
    circuit closed for safety: no water reaches it, nothing lifts."""
    both = [
        cold(valve("cold-v1", 10), way=RoomWay.SHUT_SAFETY, circuit="floor"),
        cold(valve("cold-v2", 10), circuit="radiators"),
        hall(),
    ]
    state = first(both)
    assert (state.status, state.lifted_by) == (FREE, (COLD,))
    only_shut = [cold(valve("cold-v1", 10), way=RoomWay.SHUT_SAFETY, circuit="floor"), hall()]
    shut = first(only_shut)
    assert shut.lifted_by == ()
    assert shut == first(only_shut, may_lift=())


def test_a_marked_relay_alone_is_free_where_the_limits_are_lifted() -> None:
    """No mark counts then, and the hold by the marks' alone is gone."""
    marked = [small(COLD, on_for("cold-r", T_S)), hall()]
    state = first(marked)
    # A relay found on counts its opening time from this step (rule 3): opening, then free.
    assert state.status is OPENING
    assert state.small_rooms == ()
    assert state.all_pct is None
    assert state.lifted_by == (COLD,)
    later = lifted(state, marked, T0 + T_S)
    assert later.status is FREE
    assert (later.small_rooms, later.all_pct, later.lifted_by) == ((), None, (COLD,))
    unlifted = first(marked, may_lift=())
    assert unlifted.status is not FREE
    assert unlifted.lifted_by == ()


def test_a_marked_room_on_the_list_is_held_by_its_mark_as_w66_says() -> None:
    """The list keeps the limits: the room is not named to lift, so the mark counts."""
    marked = [small(COLD, on_for("cold-r", T_S)), hall()]
    state = first(marked, may_lift=())
    assert (state.status, state.small_rooms) == (SMALL, (COLD,))


def test_the_marks_of_other_rooms_do_not_count_either_while_it_lifts() -> None:
    """One room's lift is the whole limits'. A second marked room's mark is not counted."""
    rooms = [
        cold(valve("cold-v", 10)),
        small("loo", on_for("loo-r", T_S)),
        hall(),
    ]
    state = first(rooms)
    assert (state.status, state.small_rooms, state.all_pct) == (FREE, (), None)


def test_a_bypass_changes_nothing_while_lifted() -> None:
    """Rule 6b is left out with a bypass; lifted, neither wait runs in any case."""
    rooms = [cold(valve("cold-v", 10)), hall()]
    for heating in (False, True):
        plain = first(rooms, heating=heating)
        bypass = first(rooms, heating=heating, bypass=True)
        assert (
            (bypass.status, bypass.lifted_by) == (plain.status, plain.lifted_by) == (FREE, (COLD,))
        )


def test_while_lifted_the_state_is_never_anything_but_free_or_opening() -> None:
    """Every sort of own way beside every kind of rest of the house."""
    colds = [row[1] for row in WAYS]
    rests = [
        [hall()],
        [hall(0), room("other", valve("other-v", None))],
        [room("other", valve("other-v", 60))],
        [small("bath", on_for("bath-r", T_S)), hall()],
    ]
    for one in colds:
        for rest in rests:
            for heating in (False, True):
                state = first([one, *rest], heating=heating)
                if state.lifted_by:
                    assert state.status in (FREE, OPENING)
                    assert state.small_rooms == ()
                    assert state.all_pct is None


# --- F4: the lift ends --------------------------------------------------------------------------


def burn(rooms_by: Any, start: float, end: float, state: GuardState, **kw: Any) -> GuardState:
    t = start
    while t <= end + 1e-9:
        state = lifted(state, rooms_by(t), t, heating=True, **kw)
        t += 10.0
    return state


def test_a_lift_that_ends_in_a_burn_gives_the_wait_its_full_length() -> None:
    """The sum is 10, below Y: free for the wait from the moment the lift ends, then held — a
    burn is not cut at once, and the time of the lift does not count."""
    rooms = [cold(valve("cold-v", 10)), hall()]
    state = burn(lambda _t: rooms, T0, T0 + 1800.0, GuardState())
    assert (state.status, state.lifted_by) == (FREE, (COLD,))
    end = T0 + 1810.0
    ended = state
    for passed in range(0, int(WAIT_S) + 1, 10):
        ended = lifted(ended, rooms, end + passed, heating=True, may_lift=())
        assert ended.lifted_by == ()
        assert ended.status is (FREE if passed < WAIT_S else HELD), passed
    assert ended.below_since == end


def test_a_lift_that_ends_before_a_start_asks_the_start_sum_at_once() -> None:
    rooms = [cold(valve("cold-v", 10)), hall()]
    state = first(rooms)
    assert state.status is FREE
    state = lifted(state, rooms, T0 + 10.0, may_lift=())
    assert (state.status, state.lifted_by) == (HELD, ())
    enough = [cold(valve("cold-v", 50)), hall()]
    assert lifted(state, enough, T0 + 20.0, may_lift=()).status is FREE


def test_a_lift_that_comes_back_in_the_wait_starts_the_wait_anew() -> None:
    """Neither wait runs while lifted: the part of the wait that had run does not count again."""
    rooms = [cold(valve("cold-v", 10)), hall()]
    state = burn(lambda _t: rooms, T0, T0 + 100.0, GuardState(), may_lift=())
    assert state.status is FREE  # 100 s of the 120
    state = lifted(state, rooms, T0 + 110.0, heating=True)
    assert (state.status, state.below_since) == (FREE, None)
    # Had the wait gone on through the lift, it would be over at the very next step.
    state = lifted(state, rooms, T0 + 120.0, heating=True, may_lift=())
    assert state.status is FREE
    state = lifted(state, rooms, T0 + 230.0, heating=True, may_lift=())
    assert state.status is FREE
    state = lifted(state, rooms, T0 + 240.0, heating=True, may_lift=())
    assert state.status is HELD


def test_a_cold_room_whose_valve_shuts_in_a_burn_ends_the_lift_and_the_burn_after_the_wait() -> (
    None
):
    """The room still asks and is below 7 °C, but its own valve is shut: nothing lifts."""
    open_rooms = [cold(valve("cold-v", 10)), hall()]
    shut_rooms = [cold(valve("cold-v", 0)), hall()]
    state = burn(lambda _t: open_rooms, T0, T0 + 600.0, GuardState())
    end = T0 + 610.0
    state = lifted(state, shut_rooms, end, heating=True)
    assert (state.status, state.lifted_by) == (FREE, ())
    state = lifted(state, shut_rooms, end + WAIT_S, heating=True)
    assert state.status is HELD


# --- L63: a way that is only opening puts the hold off by one opening time at most ---------------


HOUR_S = 3600.0
BURN_AT_S = 100.0  # seconds after T0 at which the calling room's valve is at 8 %


def opening_now(t: float, *, name: str = COLD) -> GuardRoom:
    """A cold room whose relay was switched on 50 seconds ago: its way is opening, always."""
    return room(name, relay(f"{name}-r", True, on_since=t - 50.0))


def in_a_burn(
    later: float,
    *,
    opening_s: Any = T_S,
    wait_min: float = 2.0,
    may_lift: Sequence[str] = (COLD,),
) -> tuple[GuardState, GuardState]:
    """A burn whose sum fell below Y at ``T0`` with a way opening, and the state ``later`` seconds
    on, its way still only opening. Returns both."""
    config = replace(CFG, wait_min=wait_min)

    def at(previous: GuardState, t: float) -> GuardState:
        return follow_guard(
            previous,
            config,
            [opening_now(t), hall(8, asks=True)],
            t,
            heating=True,
            opening_s=opening_s,
            may_lift=may_lift,
        )

    first_state = at(GuardState(), T0)
    return first_state, at(first_state, T0 + later)


@pytest.mark.parametrize(
    ("wait_min", "opening_s"),
    [(2, 180.0), (2, 60.0), (10, 180.0), (1, 300.0), (15, 600.0), (2, 55.0)],
)
def test_the_exact_edge_of_the_wait_plus_the_opening_time(wait_min, opening_s) -> None:
    """A hair before the wait and one opening time: free, and nothing held yet. At it: held, as
    ``opening`` — the room's way is still opening, so nothing lights —, the wait's start kept."""
    edge = wait_min * 60.0 + opening_s
    started, before = in_a_burn(edge - 1e-3, wait_min=wait_min, opening_s=opening_s)
    assert started.status is FREE
    assert started.below_since == T0
    assert (before.status, before.lifted_by, before.below_since) == (FREE, (COLD,), T0)
    assert before.holding is False
    _, at = in_a_burn(edge, wait_min=wait_min, opening_s=opening_s)
    assert (at.status, at.lifted_by, at.below_since) == (OPENING, (COLD,), T0)
    assert at.holding is True
    assert at.sum_pct == 8.0
    _, after = in_a_burn(edge + 600.0, wait_min=wait_min, opening_s=opening_s)
    assert after.status is OPENING


@pytest.mark.parametrize("wait_min", [1, 2, 10])
def test_without_an_opening_way_the_hold_comes_at_the_wait_alone(wait_min) -> None:
    """The contrast: the cold room's relay off, so nothing lifts and nothing is opening: held at the
    wait, not a second later."""
    config = replace(CFG, wait_min=wait_min)
    shut = [cold(relay("cold-r", False, on_since=T0 - 500.0)), hall(8, asks=True)]
    state = lifted(GuardState(), shut, T0, heating=True, config=config)
    wait = wait_min * 60.0
    before = lifted(state, shut, T0 + wait - 1e-3, heating=True, config=config)
    assert (before.status, before.lifted_by) == (FREE, ())
    held = lifted(state, shut, T0 + wait, heating=True, config=config)
    assert (held.status, held.lifted_by) == (HELD, ())


def test_an_opening_time_of_zero_adds_nothing_and_a_relay_on_is_a_way_at_once() -> None:
    """With no time to open, a relay that is on is open: a way, no wait runs; off, the wait
    alone."""

    def at(previous: GuardState, rooms: Sequence[GuardRoom], t: float) -> GuardState:
        return follow_guard(previous, CFG, rooms, t, heating=True, opening_s=0.0, may_lift=(COLD,))

    on = [cold(relay("cold-r", True, on_since=T0)), hall(8, asks=True)]
    state = at(GuardState(), on, T0)
    assert (state.status, state.lifted_by, state.below_since) == (FREE, (COLD,), None)
    off = [cold(relay("cold-r", False, on_since=T0 + 10.0)), hall(8, asks=True)]
    held = at(state, off, T0 + 10.0)
    assert (held.status, held.lifted_by, held.below_since) == (FREE, (), T0 + 10.0)
    end = T0 + 10.0 + WAIT_S
    assert at(held, off, end - 1e-3).status is FREE
    done = at(held, off, end)
    assert (done.status, done.lifted_by) == (HELD, ())


@pytest.mark.parametrize(
    "opening_s",
    [float("inf"), float("-inf"), float("nan"), -1.0, -180.0, "180", None, True, [180.0]],
    ids=repr,
)
def test_an_opening_time_that_is_no_usable_number_counts_as_the_default_and_holds_all_the_same(
    opening_s,
) -> None:
    """An infinite or NaN opening time, a negative one, text: never raises, and a way only opening
    does not keep the burn for ever: the hold comes at the wait and the default 3 minutes."""
    edge = WAIT_S + T_S
    _, before = in_a_burn(edge - 1e-3, opening_s=opening_s)
    assert before.status is FREE
    _, at = in_a_burn(edge, opening_s=opening_s)
    assert (at.status, at.lifted_by) == (OPENING, (COLD,))
    _, far = in_a_burn(10 * HOUR_S, opening_s=opening_s)
    assert far.status is OPENING


@pytest.mark.parametrize("vt_delay", [None, 0, 1e12, float("inf"), float("nan"), "5", -5, True])
@pytest.mark.parametrize("own", [None, 0, 3, 10, 11, 1e12, float("inf"), float("nan"), "3", True])
def test_no_opening_time_that_control_works_out_is_longer_than_ten_minutes(vt_delay, own) -> None:
    """What reaches the guard as its opening time is at most the form's top (10 minutes), whatever
    VT's delay or the stored field are: the hold cannot be put off beyond that."""
    from custom_components.vtherm_smart_boiler.core.valve_guard import opening_time_s

    found = opening_time_s(vt_delay, own)
    assert 0.0 <= found <= 600.0


def test_one_way_open_and_one_opening_run_no_wait_and_the_wait_begins_at_the_last_one() -> None:
    """The cold room's relay has opened, another cold room's is opening: a way is there, so no wait
    runs and nothing is held, however long. Once the open one goes off, the wait begins, and the
    one still opening puts the hold off by its opening time."""
    both = (COLD, "other")

    def at(previous: GuardState, t: float, *, open_one: bool) -> GuardState:
        first = relay("cold-r", open_one, on_since=T0 - 200.0 if open_one else gone)
        rooms = [cold(first), opening_now(t, name="other"), hall(8, asks=True)]
        return lifted(previous, rooms, t, heating=True, may_lift=both)

    gone = T0 + 3610.0
    state = GuardState()
    for index in range(0, 361):
        state = at(state, T0 + 10.0 * index, open_one=True)
        assert state.status is FREE, index
        assert state.lifted_by == both
        if index * 10.0 >= T_S:  # the first relay was first seen on at T0: open after 3 minutes
            assert state.below_since is None
            assert state.shut_since is None
    state = at(state, gone, open_one=False)
    assert (state.status, state.lifted_by, state.below_since) == (FREE, ("other",), gone)
    edge = gone + WAIT_S + T_S
    assert at(state, edge - 1e-3, open_one=False).status is FREE
    held = at(state, edge, open_one=False)
    assert (held.status, held.lifted_by) == (OPENING, ("other",))


def test_two_opening_ways_in_turn_hold_the_burn_at_the_wait_plus_one_opening_time() -> None:
    """Two cold rooms' relays take turns, 90 seconds on each of 180: there is always one opening,
    never an open one. The burn is held at 100 + W + T, not later, and stays held."""
    plan = [("a", 90.0, 180.0, 0.0), ("b", 90.0, 180.0, 90.0)]
    ended = burn_in_a_closed_loop(plan, ("a", "b"))
    assert ended == T0 + BURN_AT_S + WAIT_S + T_S


def burn_in_a_closed_loop(plan: Sequence[tuple[str, float, float, float]], names: Sequence[str]):
    """A burn of cold rooms on relays (``plan``: name, on seconds, period, shift) beside a calling
    room at 60 %, at 8 % from ``BURN_AT_S``, followed for 4000 seconds with the caller's ``heating``
    as the guard left it. Returns when the guard stopped being free; once it has, it is never free
    again."""
    state, ended = GuardState(), None
    for index in range(0, 400):
        t = T0 + 10.0 * index
        rooms = []
        for name, on_s, period, shift in plan:
            phase = (t - T0 + shift) % period
            on = phase < on_s
            since = t - phase if on else t - phase + on_s
            rooms.append(room(name, relay(f"{name}-dev", on, on_since=since)))
        rooms.append(hall(8 if t - T0 >= BURN_AT_S else 60, asks=True))
        state = lifted(state, rooms, t, heating=state.status is FREE or index == 0, may_lift=names)
        if state.status is not FREE and ended is None:
            ended = t
        assert (ended is None) == (state.status is FREE), index
    return ended


@pytest.mark.parametrize("seed", range(40))
def test_random_relays_on_for_less_than_their_time_always_end_a_burn_and_never_light_it_again(
    seed,
) -> None:
    """A spread of cold rooms on relays whose every on part is shorter than the opening time
    (lengths, periods and shifts drawn), a calling room at 8 %: in a closed loop the burn ends at
    the wait and one opening time after the sum fell below Y, at the latest, and is never free
    again."""
    rng = random.Random(seed)
    plan = [
        (f"r{index}", rng.uniform(20.0, 170.0), rng.uniform(171.0, 600.0), rng.uniform(0, 600))
        for index in range(rng.randint(1, 4))
    ]
    ended = burn_in_a_closed_loop(plan, tuple(name for name, *_ in plan))
    assert ended is not None
    assert T0 + BURN_AT_S + WAIT_S <= ended <= T0 + BURN_AT_S + WAIT_S + T_S, ended - T0


# --- nothing lifted: the guard as it was --------------------------------------------------------


def random_rooms(rng: random.Random) -> list[GuardRoom]:
    def opening(index: int) -> Any:
        kind = rng.choice(("valve", "valve", "relay", "none"))
        if kind == "none":
            return None
        if kind == "relay":
            return relay(
                f"r{index}",
                rng.choice((True, True, False, None)),
                on_since=T0 - rng.choice((0, 60, 400)),
            )
        percent = rng.choice((0, 3, 5, 5.1, 10, 24, 30, 60, 100, None))
        return valve(f"v{index}", percent, shut_at=rng.choice((0.0, 0.0, 30.0)))

    rooms: list[GuardRoom] = []
    for index in range(rng.randint(1, 5)):
        one = opening(index)
        rooms.append(
            GuardRoom(
                f"room{index}",
                openings=() if one is None else (one,),
                tells=rng.random() > 0.1,
                asks=rng.random() > 0.3,
                way=rng.choice(
                    (RoomWay.OPEN, RoomWay.OPEN, RoomWay.SHUT_SAFETY, RoomWay.SHUT_IDLE)
                ),
                started=rng.random() > 0.1,
                outside=rng.random() < 0.1,
                small=rng.random() < 0.3,
            )
        )
    return rooms


def surely_shut(one: GuardRoom, heating: bool) -> bool:
    """A room with nothing that could be a way: read and shut, or behind water that does not
    pass."""
    if one.way is RoomWay.SHUT_SAFETY or (one.way is RoomWay.SHUT_IDLE and heating):
        return True
    if not one.tells or not one.openings:
        return False
    for opening in one.openings:
        if opening.relay:
            if opening.on is not False:
                return False
        else:
            percent = opening.percent
            if percent is None or percent > max(5.0, opening.shut_at):
                return False
    return True


@pytest.mark.parametrize("seed", range(30))
def test_with_nothing_that_may_lift_follow_guard_gives_what_it_gave_without_the_argument(
    seed: int,
) -> None:
    """Over a spread of rooms, sums and times: no argument, an empty one, rooms that are not there
    and rooms whose own way is surely shut give the very same state."""
    rng = random.Random(seed)
    previous = GuardState()
    for index in range(40):
        rooms = random_rooms(rng)
        now = T0 + 20.0 * index
        heating = rng.random() < 0.5
        kwargs: dict[str, Any] = {
            "heating": heating,
            "opening_s": T_S,
            "unread_ways": rng.choice(((), ("tank",))),
            "bypass": rng.random() < 0.2,
        }
        ever = follow_guard(previous, CFG, rooms, now, **kwargs)
        assert follow_guard(previous, CFG, rooms, now, may_lift=(), **kwargs) == ever
        shut = tuple(one.room_id for one in rooms if surely_shut(one, heating))
        assert follow_guard(previous, CFG, rooms, now, may_lift=("ghost", *shut), **kwargs) == ever
        assert ever.lifted_by == ()
        previous = ever


@pytest.mark.parametrize("seed", range(30))
def test_lifted_it_is_only_ever_free_or_opening_and_always_of_the_rooms_named(seed: int) -> None:
    rng = random.Random(1000 + seed)
    previous = GuardState()
    for index in range(40):
        rooms = random_rooms(rng)
        now = T0 + 20.0 * index
        heating = rng.random() < 0.5
        kwargs: dict[str, Any] = {
            "heating": heating,
            "opening_s": T_S,
            "unread_ways": rng.choice(((), ("tank",))),
            "bypass": rng.random() < 0.2,
        }
        named = tuple(one.room_id for one in rooms if rng.random() < 0.5)
        ever = follow_guard(previous, CFG, rooms, now, **kwargs)
        state = follow_guard(previous, CFG, rooms, now, may_lift=named, **kwargs)
        assert set(state.lifted_by) <= set(named)
        assert state.lifted_by == tuple(sorted(state.lifted_by))
        if state.lifted_by:
            assert state.status in (FREE, OPENING)
            assert state.small_rooms == ()
            assert state.all_pct is None
            assert (state.start, state.stop) == (ever.start, ever.stop)
            if not heating:
                assert state.below_since is None
                assert state.shut_since is None
            if not any(one.small for one in rooms):
                assert state.sum_pct == ever.sum_pct
            if state.status is OPENING:
                assert not heating
            if heating:
                assert state.status is FREE
        else:
            assert state == ever
        previous = state


def test_the_property_runs_see_some_lifts_and_some_none() -> None:
    """The spread is no empty one: some seeds lift, some do not."""
    seen = set()
    for seed in range(30):
        rng = random.Random(1000 + seed)
        for _ in range(40):
            rooms = random_rooms(rng)
            state = follow_guard(
                GuardState(), CFG, rooms, T0, heating=False, opening_s=T_S,
                may_lift=tuple(one.room_id for one in rooms),
            )  # fmt: skip
            seen.add(bool(state.lifted_by))
    assert seen == {True, False}


# --- wrong and mixed-up input -------------------------------------------------------------------


@pytest.mark.parametrize("named", [("",), (COLD, COLD), ("Cold",), ("cold ",)], ids=repr)
def test_a_list_that_names_a_room_wrongly_lifts_no_more_than_the_room_itself(named) -> None:
    """Twice, in another case, or blank: never raises; the room named twice is one."""
    rooms = [cold(valve("cold-v", 10)), hall()]
    state = first(rooms, may_lift=named)
    assert set(state.lifted_by) <= {COLD}
    assert len(state.lifted_by) == len(set(state.lifted_by))


@pytest.mark.parametrize(
    "config",
    [None, replace(CFG, on=False), replace(CFG, start=float("nan")), replace(CFG, wait_min=0)],
    ids=["none", "off", "nan", "bad wait"],
)
def test_with_the_limit_off_or_unusable_nothing_is_lifted(config) -> None:
    state = first([cold(valve("cold-v", 10)), hall()], config=config)
    assert state.lifted_by == ()
    assert state.status in (GuardStatus.OFF, GuardStatus.INVALID)
    assert state.holding is False


def test_the_clock_set_back_does_not_bring_a_lift_in_a_burn_to_an_end() -> None:
    rooms = [cold(valve("cold-v", 10)), hall()]
    state = burn(lambda _t: rooms, T0, T0 + 600.0, GuardState())
    back = lifted(state, rooms, T0 - 1000.0, heating=True)
    assert (back.status, back.lifted_by) == (FREE, (COLD,))
    assert back.since is not None
    assert back.since <= T0 - 1000.0


def test_a_valve_not_read_in_a_room_that_does_not_ask_lifts_nothing_and_locks_nothing() -> None:
    """Another room's dead valve, while it asks nothing: no lock; the cold room shut: held."""
    rooms = [room("other", valve("other-v", None), asks=False), cold(valve("cold-v", 0)), hall()]
    state = first(rooms)
    assert (state.status, state.lifted_by, state.lock_rooms) == (HELD, (), ())
