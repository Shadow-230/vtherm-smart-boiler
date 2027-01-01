"""W61.13: the fixes after the second look, at control's level (``core.controller.decide``;
``research/2026-12-31-plan-w61/fixes-5-second-look.md``, points 1, 2, 4 and 7; the plan's R2 to R8,
R19, R20, "Who wins" and "Restart, unload, crash").

Written from the fixes' list and the plan, not from the code.

- 1. A mixed circuit whose rooms VT does not tell counts as open for ten minutes only: from the
  room of the circuit VT told last in this run, or from the guard's first step where it told none.
- 2. A tank's burn kept through a restart goes on, for at most ten minutes, while the request of a
  circuit with its own way, or the entity that tells its way, cannot be read yet.
- 4. A contradictory store (the rooms' flag true, the kept heating off) starts nothing, unless the
  house has a second circuit the boiler mixes itself.
- 7. The comfort correction under the guard: no move away from 0, each step back towards 0 passes;
  hot water and the outdoor cut-off still freeze it.

The fix changes what the old tests in ``test_controller_valve_guard_restart.py`` pinned; these
are the new ones.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    BoilerCommand,
    ControlState,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardConfig, GuardStatus

from .test_controller_mixing import room as mixed_room
from .test_controller_mixing import step as mixed_step
from .test_controller_valve_guard_restart import (
    CORRECTION,
    FLOOR_SAFE,
    HEAT_KEPT,
    MIXED,
    TANK_ASKS,
    TANK_QUIET,
    kept_step,
    mixed_start,
    short_room,
)
from .test_controller_valve_guard_rooms import mixed_rooms
from .valve_guard_support import (
    CUT,
    GUARD,
    PATHS,
    PLAIN_TANK,
    TANK,
    TANK_WAY,
    WATER,
    WITH_KEPT,
    guard_room,
    heats,
    off,
    run,
    step,
    valve,
    zone,
)

MIN = 60.0
HOUR = 3600.0
TEN_MIN = 10 * MIN


def grid(end: float, *edges: float, start: float = 0.0) -> list[float]:
    """Steps every 10 s from ``start`` to ``end``, and every second within 3 s of each edge."""
    times = set(range(int(start), int(end) + 1, 10))
    for edge in edges:
        times |= set(range(int(edge) - 3, int(edge) + 4))
    return sorted(float(t) for t in times if start <= t <= end)


def by_time(steps, decisions) -> dict[float, object]:
    return {s.now: d for s, d in zip(steps, decisions, strict=True)}


# --- 1. a mixed circuit whose rooms VT does not tell ---------------------------------------------


def floor_silent(t: float) -> ZoneState:
    """The floor's room as VT tells it while it reloads: not started."""
    return ZoneState("bath", heating_enabled=False, started=False, reported_at=t)


def burn_step(t: float, floor: str, **kw):
    """The living room calls at 10 %, the floor's valve reads 80 %; the floor's room is told
    (``told``, calling), told and satisfied (``quiet``) or not started (``silent``)."""
    rooms = {
        "told": mixed_room(t, "bath", True),
        "quiet": mixed_room(t, "bath", False),
        "silent": floor_silent(t),
    }
    return mixed_step(
        t,
        zones=(mixed_room(t, "living", True), rooms[floor]),
        openings=mixed_rooms(10.0, 80.0),
        **kw,
    )


def restart_steps(times, **kw):
    """A kept burn through a restart: the floor's room never told, Home Assistant starting for the
    first ten minutes."""
    return [mixed_start(t, "not_started", starting=t < TEN_MIN, **kw) for t in times]


def test_a_kept_burn_counts_the_silent_floor_open_for_ten_minutes_and_then_stops() -> None:
    """Point 1: living room at 10 %, the floor's 80 % never told, the burn kept through a restart.
    The floor counts as an open way until 10 minutes after the guard's first step (sum 90, heat
    goes on), then it is shut (sum 10, below Y), and after W, 2 minutes, heating is off."""
    steps = restart_steps(grid(1000.0, TEN_MIN))
    _state, decisions = run(steps, MIXED)
    seen = by_time(steps, decisions)
    assert all(
        seen[t].guard.sum_pct == pytest.approx(90.0) and heats(seen[t]) for t in seen if t <= 598.0
    )
    assert all(seen[t].guard.sum_pct == pytest.approx(10.0) for t in seen if t >= 602.0)
    assert all(heats(seen[t]) for t in seen if t <= 710.0)  # W runs from 10 minutes on
    assert all(off(seen[t]) for t in seen if t >= 740.0)
    assert seen[1000.0].guard.status is GuardStatus.HELD
    assert Reason.VALVES_TOO_CLOSED in seen[1000.0].reasons


def test_a_kept_burn_behind_a_mixing_valve_goes_on_through_the_recognition_period() -> None:
    """Point 1: nothing of the burn is judged as shut in the first ten minutes: every step up to the
    last one of the period writes the kept "heat"."""
    steps = restart_steps(grid(590.0))
    _state, decisions = run(steps, MIXED)
    assert all(d.command == HEAT_KEPT for d in decisions)
    assert decisions[-1].guard.sum_pct == pytest.approx(90.0)


def test_a_burn_running_on_its_own_stops_once_the_floors_rooms_stay_silent() -> None:
    """Point 1: a burn that began with both rooms told; VT tells nothing of the floor's rooms after
    t = 60 s. The floor's 80 % counts open while its last call is held (the claim's 15 minutes,
    to 960 s) and for 10 minutes after the last word (660 s), whichever is longer; then it is shut:
    sum 10, and after W heating stops — not never. Up to 10 minutes it is open in any case."""
    steps = [burn_step(t, "told") for t in grid(60.0)]
    steps += [burn_step(t, "silent") for t in grid(1500.0, 660.0, start=70.0)]
    _state, decisions = run(steps, MIXED)
    seen = by_time(steps, decisions)
    assert all(heats(d) for t, d in seen.items() if t <= 770.0)
    assert all(seen[t].guard.sum_pct == pytest.approx(90.0) for t in seen if t <= 650.0)
    assert all(seen[t].guard.sum_pct == pytest.approx(10.0) for t in seen if t >= 975.0)
    assert all(off(d) for t, d in seen.items() if t >= 1100.0)
    assert Reason.VALVES_TOO_CLOSED in seen[1500.0].reasons


def test_a_room_of_the_circuit_told_again_within_ten_minutes_stops_nothing() -> None:
    """Point 1: the floor's rooms are silent from 70 s; at 500 s one is told again and calls: the
    circuit is judged as told, the way is open while it calls, and the burn never stops."""
    steps = [burn_step(t, "told") for t in grid(60.0)]
    steps += [burn_step(t, "silent") for t in grid(490.0, start=70.0)]
    steps += [burn_step(t, "told") for t in grid(1800.0, start=500.0)]
    _state, decisions = run(steps, MIXED)
    assert all(heats(d) for d in decisions)
    assert all(d.guard.sum_pct == pytest.approx(90.0) for d in decisions)


def test_a_told_and_satisfied_room_counts_its_floor_shut_once_its_claim_is_over() -> None:
    """Point 1 is for rooms not told at all: once VT tells one of them and it asks nothing, no
    water is wanted through the floor: its 80 % counts 0 — as before the fix — as soon as the
    last call's hold of 15 minutes is over (960 s)."""
    steps = [burn_step(t, "told") for t in grid(60.0)]
    steps += [burn_step(t, "quiet") for t in grid(1300.0, start=70.0)]
    _state, decisions = run(steps, MIXED)
    assert decisions[-1].guard.sum_pct == pytest.approx(10.0)
    assert off(decisions[-1])


def test_a_silent_room_beside_a_told_and_satisfied_one_of_the_same_circuit_counts_0() -> None:
    """Point 1 waits for not one of the circuit's rooms to be started. With two rooms on the floor,
    one told and satisfied, one silent: the circuit is told, wants no water, its valves count 0
    (once the last call's hold is over)."""
    floor = MixingCircuit("floor", maximum=40.0, fixed=25.0, zones=frozenset({"bath", "hall"}))
    house = replace(MIXED, mixing=(floor,))
    openings = (
        guard_room("living", valve("l-v", 10.0)),
        guard_room("bath", valve("b-v", 80.0), circuit="floor"),
        guard_room("hall", valve("h-v", 80.0), circuit="floor"),
    )

    def both(t: float, *, hall: bool):
        zones = (
            mixed_room(t, "living", True),
            mixed_room(t, "bath", False),
            mixed_room(t, "hall", True)
            if hall
            else ZoneState("hall", heating_enabled=False, started=False, reported_at=t),
        )
        return mixed_step(t, zones=zones, openings=openings)

    steps = [both(t, hall=True) for t in grid(60.0)]
    steps += [both(t, hall=False) for t in grid(1300.0, start=70.0)]
    _state, decisions = run(steps, house)
    assert decisions[-1].guard.sum_pct == pytest.approx(10.0)


def test_a_mixed_circuit_closed_for_safety_counts_0_from_the_first_step_in_silence() -> None:
    """Point 1 changes only the way that was open: one closed for safety never counts, not for the
    first ten minutes either — the kept burn stops at W."""
    steps = restart_steps(grid(300.0), mixing_closed=FLOOR_SAFE)
    _state, decisions = run(steps, MIXED)
    seen = by_time(steps, decisions)
    assert all(seen[t].guard.sum_pct == pytest.approx(10.0) for t in seen)
    assert all(heats(d) for t, d in seen.items() if t <= 110.0)
    assert off(seen[300.0])


@pytest.mark.parametrize("rooms", [False, None], ids=["rooms_not_heated", "flag_missing"])
def test_with_no_burn_kept_the_silent_floor_is_never_counted_open(rooms) -> None:
    """Point 1 is for a burn only: a kept "off" starts nothing at 10 % + a silent floor, in the
    first ten minutes or after."""
    off_kept = BoilerCommand(False, 30.0)
    steps = [
        mixed_start(t, "not_started", kept=off_kept, rooms=rooms, starting=t < TEN_MIN)
        for t in grid(1000.0, TEN_MIN)
    ]
    _state, decisions = run(steps, MIXED)
    assert not any(heats(d) for d in decisions)
    assert decisions[-1].guard.sum_pct == pytest.approx(10.0)


def test_a_clock_set_back_while_the_floors_rooms_are_silent_shuts_its_way_in_time() -> None:
    """A clock set back while the floor's rooms are silent: what began later than now counts from
    now, never longer than set. VT last told the floor at 1060 s; the clock goes back to 500 s: the
    floor stays open to the hold of its last call (1400 s) and shuts after it, not never."""
    steps = [burn_step(t, "told") for t in grid(1060.0, start=1000.0)]
    steps += [burn_step(t, "silent") for t in grid(1800.0, 1400.0, start=500.0)]
    _state, decisions = run(steps, MIXED)
    seen = {}
    for one, decision in zip(steps, decisions, strict=True):
        seen[one.now] = decision  # the later steps of the same time replace the earlier ones
    assert all(
        seen[t].guard.sum_pct == pytest.approx(90.0) and heats(seen[t])
        for t in seen
        if 500.0 <= t <= 1098.0
    )
    assert all(seen[t].guard.sum_pct == pytest.approx(10.0) for t in seen if t >= 1410.0)
    assert off(seen[1800.0])


def test_a_kept_burn_with_the_clock_set_back_counts_its_ten_minutes_from_now() -> None:
    """Never told, the guard's first step at 1000 s and the clock set back to 300 s: the floor is
    open until 10 minutes after the set-back (900 s), not for ever and not shorter."""
    steps = restart_steps_running(grid(1050.0, start=1000.0))
    steps += restart_steps_running(grid(1500.0, 900.0, start=300.0))
    _state, decisions = run(steps, MIXED)
    seen = {}
    for one, decision in zip(steps, decisions, strict=True):
        seen[one.now] = decision
    assert all(seen[t].guard.sum_pct == pytest.approx(90.0) for t in seen if 300.0 <= t <= 898.0)
    assert all(seen[t].guard.sum_pct == pytest.approx(10.0) for t in seen if t >= 902.0)


def restart_steps_running(times, **kw):
    """The kept burn, the floor never told, Home Assistant still starting (a long start)."""
    return [mixed_start(t, "not_started", starting=True, **kw) for t in times]


def test_the_limit_off_the_silent_floor_changes_nothing_of_what_is_written() -> None:
    """With the limit off, or switched off in its option, the same steps write the kept "heat" all
    along: the ten minutes are the guard's."""
    steps = restart_steps(grid(1500.0, TEN_MIN))
    for house in (
        replace(MIXED, valve_guard=None),
        replace(MIXED, valve_guard=GuardConfig(on=False)),
    ):
        _state, decisions = run(steps, house)
        assert all(heats(d) for d in decisions), house.valve_guard


# --- 2. a tank's burn kept through a restart -----------------------------------------------------

TANK_B = OtherAutomation("tank_b", requests=True, needed=40.0, own_way=True)


def unread_steps(times, kept, request_at, *, rooms=False, percent=30.0, ways=None, until=590.0):
    """The steps of a start: the kept burn was the tank's (``rooms`` false), the rooms' valves read
    ``percent``, the tank's request as ``request_at(t)`` says; Home Assistant starts to ``until``.
    """
    steps = []
    for t in times:
        kw = {"circuit_requests": request_at(t)}
        if ways is not None:
            kw["circuit_ways"] = ways(t)
        opening = percent(t) if callable(percent) else percent  # a function: the valves change
        steps.append(kept_step(t, opening, kept, rooms, starting=t <= until, **kw))
    return steps


def decisions_of(steps, config):
    _state, decisions = run(steps, config)
    return by_time(steps, decisions)


def with_tanks(config, *tanks):
    return replace(config, other_automation=tanks)


@WITH_KEPT
def test_a_tanks_kept_heat_goes_on_while_its_request_is_unread_and_on_once_it_reads_on(
    config, kept
) -> None:
    """Point 2: the tank's request cannot be read for 60 s, then it reads "on": not one "off" is
    written, in the recognition period or after it. The rooms' valves (30 of 50) stay held."""
    steps = unread_steps(grid(900.0), kept, lambda t: {"tank": None if t <= 60.0 else True})
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(heats(d) for d in seen.values())
    assert all(d.held is not None for d in seen.values())  # "Heating held" stays on
    assert seen[900.0].guard.status is GuardStatus.HELD


@WITH_KEPT
def test_a_tanks_kept_heat_goes_off_at_the_step_its_request_reads_off(config, kept) -> None:
    """Point 2: unread for 60 s, then "off": heat goes on to that step and is off at it, stays off
    to the period's end, with the guard's reason."""
    steps = unread_steps(grid(590.0), kept, lambda t: {"tank": None if t <= 60.0 else False})
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(heats(d) for t, d in seen.items() if t <= 60.0)
    assert all(off(d) for t, d in seen.items() if t >= 70.0)
    assert Reason.VALVES_TOO_CLOSED in seen[70.0].reasons


@WITH_KEPT
@pytest.mark.parametrize("until", [590.0, 1300.0], ids=["period_ends", "long_start"])
@pytest.mark.parametrize("unread", ["request", "way"])
def test_a_tanks_kept_heat_is_off_ten_minutes_after_the_first_step_where_it_stays_unread(
    config, kept, until, unread
) -> None:
    """Point 2: the request (or the entity that tells the tank's way) is never read: heat goes on
    in the recognition period, for 10 minutes after the first step at most and no longer — also
    where Home Assistant goes on starting for longer. A period over sooner ends it with itself."""
    if unread == "request":
        tanks, request, ways = TANK, (lambda t: {"tank": None}), None
    else:
        tanks, request = TANK_WAY, (lambda t: TANK_ASKS)
        ways = lambda t: {"tank": None}  # noqa: E731
    steps = unread_steps(grid(1300.0, TEN_MIN), kept, request, ways=ways, until=until)
    seen = decisions_of(steps, with_tanks(config, tanks))
    last = min(until, 598.0)
    assert all(heats(d) for t, d in seen.items() if t <= last)
    assert all(off(d) for t, d in seen.items() if t > last + 3.0)


@WITH_KEPT
def test_the_ten_minutes_of_an_unread_request_begin_at_the_first_step_not_at_the_period_s_end(
    config, kept
) -> None:
    """Point 2: the first step is at 1000 s of the clock: the tank's unread heat goes on to 1600 s
    and not longer (a start at a late clock counts the same ten minutes)."""
    steps = unread_steps(
        grid(1700.0, 1600.0, start=1000.0), kept, lambda t: {"tank": None}, until=1700.0
    )
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(heats(d) for t, d in seen.items() if t <= 1598.0)
    assert all(off(d) for t, d in seen.items() if t >= 1602.0)


@WITH_KEPT
def test_an_unread_request_with_the_clock_set_back_counts_from_now(config, kept) -> None:
    """Point 2, "the clock set back": the first step at 1000 s, the clock then at 200 s: a wait that
    began later than now counts from now, so the heat goes on to 800 s and not for longer."""
    steps = unread_steps(grid(1050.0, start=1000.0), kept, lambda t: {"tank": None}, until=2000.0)
    steps += unread_steps(
        grid(1000.0, 800.0, start=200.0), kept, lambda t: {"tank": None}, until=2000.0
    )
    _state, decisions = run(steps, with_tanks(config, TANK))
    seen = {}
    for one, decision in zip(steps, decisions, strict=True):
        seen[one.now] = decision
    assert all(heats(d) for t, d in seen.items() if 200.0 <= t <= 798.0)
    assert all(off(d) for t, d in seen.items() if 802.0 <= t < 1000.0)


@WITH_KEPT
def test_a_request_that_flips_between_unread_and_on_never_writes_off_in_the_period(
    config, kept
) -> None:
    """Point 2: not known, on, not known, on ... each step: the heat goes on all through the period.
    After it a step of the request unread is "off", one that reads on heats."""
    flips = lambda t: {"tank": True if int(t) // 10 % 2 else None}  # noqa: E731
    steps = unread_steps(grid(1000.0, TEN_MIN), kept, flips)
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(heats(d) for t, d in seen.items() if t <= 590.0)
    late = [t for t in seen if t >= 620.0]
    assert all(off(seen[t]) for t in late if flips(t)["tank"] is None)
    assert any(heats(seen[t]) for t in late if flips(t)["tank"] is True)


# --- 2. a request lost again after it passed, and the rooms' valves meanwhile ---------------------

LONG_START = 1300.0  # Home Assistant goes on starting: the ten minutes bind, not the period


def open_between(start: float, end: float):
    """The rooms' valves: 30 of 50 (held), open at 60 (the guard free) from ``start`` to ``end``."""
    return lambda t: 60.0 if start <= t <= end else 30.0


@WITH_KEPT
@pytest.mark.parametrize("until", [590.0, LONG_START], ids=["period_ends", "long_start"])
@pytest.mark.parametrize("lost", ["request", "way"])
def test_a_request_read_on_and_then_lost_for_good_keeps_the_heat_ten_minutes_at_most(
    config, kept, until, lost
) -> None:
    """Outcome 1: the tank passed ("on", way open), then its request (or the way's entity) cannot be
    read for good: the heat goes on to ten minutes after the first step, or the period's end, and
    then it is off."""
    if lost == "request":
        tank, request = TANK, (lambda t: {"tank": True if t <= 60.0 else None})
        ways = None
    else:
        tank, request = TANK_WAY, (lambda t: TANK_ASKS)
        ways = lambda t: {"tank": True if t <= 60.0 else None}  # noqa: E731
    steps = unread_steps(grid(LONG_START, TEN_MIN), kept, request, ways=ways, until=until)
    seen = decisions_of(steps, with_tanks(config, tank))
    assert all(heats(d) for t, d in seen.items() if t <= min(until, 598.0))
    assert all(off(d) for t, d in seen.items() if t >= 602.0)


@WITH_KEPT
def test_a_request_lost_again_is_off_once_the_rooms_had_the_heat_too(config, kept) -> None:
    """Outcome 2: "on", then the rooms' valves open (the guard free) for some steps, then shut again
    with the request unread: off at that step — the heat was the rooms' as well — and an unread
    request never brings it back in the period."""
    steps = unread_steps(
        grid(590.0),
        kept,
        lambda t: {"tank": True if t <= 200.0 else None},
        percent=open_between(70.0, 200.0),
    )
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(heats(d) for t, d in seen.items() if t <= 200.0)
    assert all(off(d) for t, d in seen.items() if t >= 210.0)


@WITH_KEPT
@pytest.mark.parametrize("read_as", ["request_off", "way_shut"])
def test_a_tank_read_off_while_the_rooms_had_the_heat_is_no_tank_burn_any_more(
    config, kept, read_as
) -> None:
    """Outcomes 3 and 4: unread, then read "off" (or its way read shut) while the rooms' valves are
    open and VT's call keeps the heat; then the valves shut and the request (or way) is unread
    again: no heat for the tank any more — off as the guard holds."""
    if read_as == "request_off":
        tank = TANK

        def request(t):
            return {"tank": False if 70.0 <= t <= 200.0 else None}

        ways = None
    else:
        tank = TANK_WAY

        def request(t):
            return TANK_ASKS

        def ways(t):
            return {"tank": False if 70.0 <= t <= 200.0 else None}

    steps = unread_steps(grid(590.0), kept, request, ways=ways, percent=open_between(70.0, 200.0))
    seen = decisions_of(steps, with_tanks(config, tank))
    assert all(heats(d) for t, d in seen.items() if t <= 200.0)
    assert all(off(d) for t, d in seen.items() if t >= 210.0)
    # Held for the valves; a way entity unread locks the same way (R5).
    assert seen[590.0].guard.status in (GuardStatus.HELD, GuardStatus.LOCKED)


@WITH_KEPT
@pytest.mark.parametrize(
    "pattern",
    [
        lambda t: None,
        lambda t: False if int(t) // 10 % 2 else None,
        lambda t: None if int(t) // 10 % 2 else False,
    ],
    ids=["unread", "off_unread_off", "unread_off_unread"],
)
def test_heat_written_off_once_is_not_brought_back_by_an_unread_request(
    config, kept, pattern
) -> None:
    """Outcome 5: the request reads "off" at 70 s and the heat is written off; an unread request —
    or one flipping off, unread, off — never brings it back in the period."""

    def request(t):
        if t <= 60.0:
            return {"tank": None}
        return {"tank": False if t <= 70.0 else pattern(t)}

    steps = unread_steps(grid(590.0), kept, request)
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(heats(d) for t, d in seen.items() if t <= 60.0)
    assert all(off(d) for t, d in seen.items() if t >= 70.0)


@WITH_KEPT
def test_with_two_tanks_the_one_that_passed_reading_off_leaves_the_heat_to_the_unread_one(
    config, kept
) -> None:
    """Outcome 6: one tank passes and then reads "off" while the other is unread: the heat goes on
    within the ten minutes, and not beyond. Both read "off": off at that step."""
    one = lambda t: {"tank": t <= 60.0, "tank_b": None}  # noqa: E731
    steps = unread_steps(grid(LONG_START, TEN_MIN), kept, one, until=LONG_START)
    seen = decisions_of(steps, with_tanks(config, TANK, TANK_B))
    assert all(heats(d) for t, d in seen.items() if t <= 598.0)
    assert all(off(d) for t, d in seen.items() if t >= 602.0)
    both = lambda t: {"tank": t <= 60.0, "tank_b": None if t <= 60.0 else False}  # noqa: E731
    steps = unread_steps(grid(590.0), kept, both)
    seen = decisions_of(steps, with_tanks(config, TANK, TANK_B))
    assert all(heats(d) for t, d in seen.items() if t <= 60.0)
    assert all(off(d) for t, d in seen.items() if t >= 70.0)


@WITH_KEPT
def test_a_tank_whose_way_is_read_shut_is_off_at_once_and_an_unread_way_goes_on(
    config, kept
) -> None:
    """Point 2: it asks and its way is read as shut (no other passes): off at the step. Its way
    unread for 60 s then open: the heat goes on all through."""
    shut = decisions_of(
        unread_steps(grid(300.0), kept, lambda t: TANK_ASKS, ways=lambda t: {"tank": False}),
        with_tanks(config, TANK_WAY),
    )
    assert all(off(d) for d in shut.values())
    opens = decisions_of(
        unread_steps(
            grid(900.0),
            kept,
            lambda t: TANK_ASKS,
            ways=lambda t: {"tank": None if t <= 60.0 else True},
        ),
        with_tanks(config, TANK_WAY),
    )
    assert all(heats(d) for d in opens.values())


@WITH_KEPT
def test_an_unread_way_turned_shut_stops_the_kept_heat_at_that_step(config, kept) -> None:
    steps = unread_steps(
        grid(590.0),
        kept,
        lambda t: TANK_ASKS,
        ways=lambda t: {"tank": None if t <= 60.0 else False},
    )
    seen = decisions_of(steps, with_tanks(config, TANK_WAY))
    assert all(heats(d) for t, d in seen.items() if t <= 60.0)
    assert all(off(d) for t, d in seen.items() if t >= 70.0)


@WITH_KEPT
@pytest.mark.parametrize(
    ("first", "second", "goes_on"),
    [
        (None, False, True),
        (False, None, True),
        (None, True, True),
        (True, None, True),
        (False, False, False),
        (None, None, True),
    ],
    ids=["unread_off", "off_unread", "unread_on", "on_unread", "both_off", "both_unread"],
)
def test_with_two_tanks_the_kept_heat_stops_only_where_none_can_still_ask(
    config, kept, first, second, goes_on
) -> None:
    """Point 2: it stops at once where every such circuit's request reads "off"; while one reads
    "on" or cannot be read yet it goes on."""
    steps = unread_steps(grid(590.0), kept, lambda t: {"tank": first, "tank_b": second})
    seen = decisions_of(steps, with_tanks(config, TANK, TANK_B))
    assert all(heats(d) is goes_on for d in seen.values())


@PATHS
@pytest.mark.parametrize("rooms", [False, None], ids=["rooms_not_heated", "flag_missing"])
@pytest.mark.parametrize("request_of", ["unread", "flips", "on"])
def test_a_kept_off_starts_nothing_while_the_tank_s_request_is_unread(
    config, rooms, request_of
) -> None:
    """Point 2, negative: what was kept was "off": nothing starts from a tank whose request
    cannot be read, whatever it does next, in the recognition period."""
    kept = BoilerCommand(False, 30.0 if config is WATER else None)
    request = {
        "unread": lambda t: {"tank": None},
        "flips": lambda t: {"tank": None if int(t) // 10 % 2 else True},
        "on": lambda t: {"tank": True},
    }[request_of]
    steps = unread_steps(grid(590.0), kept, request, rooms=rooms)
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert not any(heats(d) for d in seen.values())


@WITH_KEPT
@pytest.mark.parametrize("rooms", [True, None], ids=["rooms_heated", "flag_missing"])
def test_a_kept_burn_of_the_rooms_is_as_before_beside_an_unread_tank(config, kept, rooms) -> None:
    """Point 2 is for a burn that was the tank's: one of the rooms (the flag true, or none with
    "heat" kept) goes on between Y and X whatever the request reads, and stops at W below Y."""
    steps = unread_steps(grid(900.0), kept, lambda t: {"tank": None}, rooms=rooms)
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(heats(d) for d in seen.values())
    low = unread_steps(grid(300.0), kept, lambda t: {"tank": None}, rooms=rooms, percent=10.0)
    seen = decisions_of(low, with_tanks(config, TANK))
    assert heats(seen[100.0])
    assert off(seen[300.0])  # W, not the unread request's ten minutes


@WITH_KEPT
@pytest.mark.parametrize("request_of", [None, True, False])
def test_a_tank_without_its_own_way_never_keeps_the_heat_on(config, kept, request_of) -> None:
    """Point 2 is for a circuit with its own way for the water (R8): one without the tick is held as
    the rooms are, so its kept heat is off at once, read or not."""
    steps = unread_steps(grid(300.0), kept, lambda t: {"tank": request_of})
    seen = decisions_of(steps, with_tanks(config, PLAIN_TANK))
    assert all(off(d) for d in seen.values())


@WITH_KEPT
@pytest.mark.parametrize("request_of", [None, True, False])
@pytest.mark.parametrize("option", ["absent", "off"])
def test_with_the_limit_off_the_request_changes_nothing_of_what_is_written(
    config, kept, request_of, option
) -> None:
    """With the limit off the kept "heat" is judged by no guard: the same command goes on every
    step, whatever the tank's request reads."""
    guard = None if option == "absent" else GuardConfig(on=False)
    house = replace(with_tanks(config, TANK), valve_guard=guard)
    steps = unread_steps(grid(590.0), kept, lambda t: {"tank": request_of})
    seen = decisions_of(steps, house)
    assert all(d.command == kept for d in seen.values())


@PATHS
def test_a_request_that_is_no_boolean_is_unread_and_no_more(config) -> None:
    """Wrong input: a request that reads neither on nor off (a text) is not "on": it does not pass
    the guard: nothing keeps the tank's burn on for longer than ten minutes."""
    kept = BoilerCommand(True, 45.0 if config is WATER else None)
    steps = unread_steps(grid(1000.0, TEN_MIN), kept, lambda t: {"tank": "on"}, until=1000.0)
    seen = decisions_of(steps, with_tanks(config, TANK))
    assert all(off(d) for t, d in seen.items() if t >= 602.0)


# --- 4. a contradictory store starts nothing ------------------------------------------------------


def contradiction_steps(percent, kept, rooms, *, times=None, **kw):
    """A start whose store says "off" kept and the rooms heated (which cannot be): the period to
    590 s, then running."""
    return [
        kept_step(t, percent, kept, rooms, starting=t < TEN_MIN, **kw) for t in times or grid(900.0)
    ]


@PATHS
@pytest.mark.parametrize("percent", [0.0, 30.0, 40.0, 49.0])
def test_a_kept_off_with_the_rooms_flag_true_starts_nothing_below_x(config, percent) -> None:
    """Point 4: no second circuit: a kept "off" is believed, the flag is not; below X nothing
    starts, in the period or after it, and the guard holds."""
    kept = BoilerCommand(False, 30.0 if config is WATER else None)
    _state, decisions = run(contradiction_steps(percent, kept, True), config)
    assert not any(heats(d) for d in decisions)
    assert decisions[-1].guard.status is GuardStatus.HELD


@PATHS
def test_a_kept_off_with_the_rooms_flag_true_starts_at_x_as_any_start_does_after_the_period(
    config,
) -> None:
    """Point 4: the store is no burn, it is no block either: with the valves at 60 the rooms start
    by the ordinary rule once the recognition period is over, and not in it."""
    kept = BoilerCommand(False, 30.0 if config is WATER else None)
    steps = contradiction_steps(60.0, kept, True)
    seen = decisions_of(steps, config)
    assert not any(heats(d) for t, d in seen.items() if t < TEN_MIN)
    assert heats(seen[900.0])


@PATHS
def test_the_rooms_flag_true_with_nothing_kept_is_no_burn(config) -> None:
    """Point 4, missing input: the flag but no command kept: no burn, nothing starts at 40."""
    steps = contradiction_steps(40.0, None, True)
    _state, decisions = run(steps, config)
    assert not any(heats(d) for d in decisions)


@PATHS
def test_a_kept_off_with_the_rooms_flag_true_starts_nothing_beside_a_tank(config) -> None:
    """Point 4: a house with a passing tank (quiet) and a kept "off" with the rooms flag true: the
    rooms at 30 are no burn, so nothing heats."""
    kept = BoilerCommand(False, 30.0 if config is WATER else None)
    steps = contradiction_steps(30.0, kept, True, circuit_requests=TANK_QUIET)
    _state, decisions = run(steps, with_tanks(config, TANK))
    assert not any(heats(d) for d in decisions)


def test_a_kept_off_with_the_rooms_flag_true_is_no_burn_behind_a_mixing_valve_the_plugin_runs() -> (
    None
):
    """Point 4: the mixing valve the plugin runs is not a second circuit the boiler mixes itself:
    the kept "off" stands, the floor's silent 80 % does not count as an open way (it would if the
    flag were believed), and at 10 % nothing starts."""
    off_kept = BoilerCommand(False, 30.0)
    steps = [
        mixed_start(t, "not_started", kept=off_kept, rooms=True, starting=t < TEN_MIN)
        for t in grid(900.0)
    ]
    _state, decisions = run(steps, MIXED)
    assert not any(heats(d) for d in decisions)
    assert decisions[-1].guard.sum_pct == pytest.approx(10.0)


@PATHS
def test_a_kept_heat_with_the_rooms_flag_true_is_a_burn_as_before(config) -> None:
    """Point 4 leaves the burn alone: "heat" kept and the flag true at 40 goes on, as it did."""
    kept = BoilerCommand(True, 45.0 if config is WATER else None)
    _state, decisions = run(contradiction_steps(40.0, kept, True), config)
    assert all(heats(d) for d in decisions)


# --- 7. the comfort correction under the guard --------------------------------------------------

# A tank with its own way and no need of its own water: its need would hold the setpoint at a
# floor, and a lower limit blocks the trim (I13.3).
LOW_TANK = replace(TANK, needed=None)
GUARDED = replace(CORRECTION, valve_guard=GUARD, other_automation=(LOW_TANK,))
HOLD_ESTABLISHED_S = 150.0  # W is 2 minutes: after it the valves at 10 % are held


def advance(state, config, t0, seconds, percent, zone_at, *, tank=True, flame=True, **kw):
    """The steps on from ``t0`` for ``seconds``: the state, the time, the decisions."""
    decisions = []
    t = t0
    end = t0 + seconds
    while t < end:
        t += 10.0
        extra = {"circuit_requests": TANK_ASKS} if tank else {}
        inputs = step(t, percent, zones=(zone_at(t),), flame=flame, **extra, **kw)
        state, decision = decide(state, inputs, config)
        decisions.append(decision)
    return state, t, decisions


def satisfied_room(t: float) -> ZoneState:
    return zone(t, False, temperature=21.0, target=21.0)


def raised():
    """Two hours of rooms short and fully open, the valves at 60 of 50: the correction has risen."""
    state, t, _ = advance(ControlState(), GUARDED, 0.0, 2 * HOUR, 60.0, short_room)
    assert state.correction > 0.0
    return state, t


def lowered():
    """The correction trimmed below 0: rooms satisfied, heat flowing, the guard free."""
    state, t, _ = advance(
        ControlState(), GUARDED, 0.0, 3 * HOUR, 60.0, satisfied_room, outdoor_sensor=5.0
    )
    assert state.correction < 0.0, "the scenario did not trim"
    return state, t


def held_at(state, t):
    """The same, the valves gone to 10 of 50 for W and beyond, the rooms as they were: the guard
    holds them (the tank goes on burning)."""
    state, t, decisions = advance(state, GUARDED, t, HOLD_ESTABLISHED_S, 10.0, short_room)
    assert decisions[-1].guard.status is GuardStatus.HELD
    return state, t


def test_the_correction_does_not_rise_further_while_the_guard_holds() -> None:
    """Point 7: no move away from 0: rooms still short and fully open, the guard holding them
    (valves at 10, a tank burning, heat flowing): the correction stays where it is."""
    state, t = held_at(*raised())
    held, _t, decisions = advance(state, GUARDED, t, HOUR, 10.0, short_room)
    assert decisions[-1].guard.status is GuardStatus.HELD
    assert held.correction == pytest.approx(state.correction)


def test_the_correction_steps_back_towards_0_while_the_guard_holds() -> None:
    """Point 7: the rooms are satisfied; each step back towards 0 passes under the guard: the
    correction falls to 0 and stops there; without the guard holding it goes on below 0 (a trim)."""
    state, t = held_at(*raised())
    held, _t, decisions = advance(state, GUARDED, t, 2 * HOUR, 10.0, satisfied_room)
    assert decisions[-1].guard.status is GuardStatus.HELD
    assert held.correction == 0.0
    free, _t, _ = advance(state, GUARDED, t, 2 * HOUR, 60.0, satisfied_room)
    assert free.correction < 0.0
    correction = [d.correction for d in decisions]
    assert all(a >= b for a, b in pairwise(correction))  # never up


def test_the_correction_does_not_turn_round_on_its_way_back_under_the_guard() -> None:
    """Point 7: on the way back the rooms are short again: the correction does not rise again
    while the guard holds — it stays where it had come to."""
    state, t = held_at(*raised())
    middle, t, _ = advance(state, GUARDED, t, 15 * MIN, 10.0, satisfied_room)
    assert 0.0 < middle.correction < state.correction
    held, _t, _ = advance(middle, GUARDED, t, HOUR, 10.0, short_room)
    assert held.correction == pytest.approx(middle.correction)


def test_a_correction_below_0_steps_back_while_the_guard_holds_and_goes_no_deeper() -> None:
    """Point 7: a trim: the rooms short again, the guard holding: the correction comes back
    towards 0. With the rooms satisfied and trusted and heat flowing for the tank, no deeper."""
    state, t = lowered()
    depth = state.correction
    state, t = held_at(state, t)
    deeper, _t, decisions = advance(state, GUARDED, t, 2 * HOUR, 10.0, satisfied_room)
    assert decisions[-1].guard.status is GuardStatus.HELD
    assert deeper.correction == pytest.approx(state.correction)
    assert deeper.correction <= 0.0
    back, _t, _ = advance(state, GUARDED, t, HOUR, 10.0, short_room)
    assert depth <= state.correction < back.correction <= 0.0


@pytest.mark.parametrize("percent", [10.0, 60.0], ids=["guard_holds", "guard_free"])
def test_hot_water_freezes_the_correction_under_the_guard_as_before(percent) -> None:
    """Point 7: hot water running freezes it either way, a step back included."""
    state, t = raised()
    frozen, _t, _ = advance(state, GUARDED, t, 2 * HOUR, percent, satisfied_room, dhw=True)
    assert frozen.correction == pytest.approx(state.correction)
    thawed, _t, _ = advance(state, GUARDED, t, 2 * HOUR, percent, satisfied_room)
    assert thawed.correction < state.correction


def test_the_outdoor_cut_off_freezes_the_correction_as_before() -> None:
    """Point 7: while the outdoor cut-off holds (the guard free, the valves at 60) the correction
    stands still, a step back included."""
    house = replace(GUARDED, outdoor_cutoff=CUT)
    state, t, _ = advance(
        ControlState(), GUARDED, 0.0, 2 * HOUR, 60.0, short_room, outdoor_sensor=25.0
    )
    assert state.correction > 0.0
    frozen, _t, decisions = advance(
        state, house, t, 2 * HOUR, 60.0, satisfied_room, outdoor_sensor=25.0
    )
    assert decisions[-1].cutoff.holding
    assert decisions[-1].guard.status is not GuardStatus.HELD
    assert frozen.correction == pytest.approx(state.correction)


def test_the_correction_with_the_limit_off_is_as_before() -> None:
    """With the limit off, nothing of point 7 changes what a step does: the same steps, with and
    without the option switched off, end at the same correction."""
    state, t = raised()
    plain = replace(GUARDED, valve_guard=None)
    off_option = replace(GUARDED, valve_guard=GuardConfig(on=False))
    ended = [
        advance(state, house, t, HOUR, 10.0, satisfied_room)[0].correction
        for house in (plain, off_option)
    ]
    assert ended[0] == pytest.approx(ended[1])
