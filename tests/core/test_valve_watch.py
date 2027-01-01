"""W61, third wave: what the guard's watch tells (``core/valve_watch.py``), pure.

Written from ``docs/en/development/plans/plan-w61-enough-flow.md`` (R5, R6, R11, and "Tests" →
"The guard, the times, the rooms, in core" and "At control's level": the lock, the ten cycles,
"R11's hour") and the third wave's contract, section 3 with "Changes after agent E's report" —
never from the code. What the contract fixes and these tests rely on:

- ``lock_cause(guard, rooms, unread_ways)`` and ``follow_lock(previous, guard, rooms,
  unread_ways, now)``: the lock's alarm is on once the lock stood for ``LOCK_TOLD_S`` without a
  break and not before ``READ_ALL_S`` after the guard's start; it ends once everything it names
  was read for ``LOCK_TOLD_S`` without a break (a plain thermostat never is), or the lock was away
  for ``LOCK_GONE_S`` without a break, or the guard is off; an empty list of rooms is never
  "read"; a start later than now counts from now.
- ``follow_lost`` / ``lost_openings``: a device not readable for ``OPENING_LOST_S``, leaving out
  the ones the lock's alarm names.
- ``follow_long_hold`` / ``long_held`` with ``WaitingRoom`` and ``LongHold``: a room that asks and
  stays ``LONG_HOLD_K`` or more short (or whose temperature is not trusted) for ``LONG_HOLD_S``
  while the guard or VT's delay after it holds and nothing heats; a break in its asking no longer
  than its cycle is bridged; VT not calling either for longer than its cycle starts it anew.

Each rule has positive tests and negative ones at every place data enters: the clock (set back,
NaN, missing), the lists (empty, a room named twice), the readings, the rooms that come and go.
The lock's cases are real runs: the guard is followed by ``follow_guard`` beside the watch.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.valve_guard import (
    READ_ALL_S,
    GuardConfig,
    GuardRoom,
    GuardState,
    GuardStatus,
    Opening,
    follow_guard,
)
from custom_components.vtherm_smart_boiler.core.valve_watch import (
    CYCLE_DEFAULT_S,
    LOCK_GONE_S,
    LOCK_TOLD_S,
    LONG_HOLD_K,
    LONG_HOLD_S,
    LONG_HOLD_SMALL_S,
    OPENING_LOST_S,
    LockCause,
    LockWatch,
    LongHold,
    WaitingRoom,
    follow_lock,
    follow_long_hold,
    follow_lost,
    lock_cause,
    long_held,
    lost_openings,
)

MIN = 60.0
HOUR = 3600.0
T0 = 1_000_000.0  # a realistic clock
T_S = 180.0  # the opening time, 3 minutes
CFG = GuardConfig(on=True, start=50.0, stop=25.0, opening_min=3, wait_min=2)

JUNK_TIMES: list[Any] = [None, math.nan, math.inf, -math.inf]


# --- helpers ------------------------------------------------------------------------------------


def valve(dev: str, pct: Any) -> Opening:
    return Opening(dev, percent=pct)


def relay(dev: str, on: Any = True) -> Opening:
    return Opening(dev, relay=True, on=on)


def room(rid: str, *openings: Opening, asks: bool = True) -> GuardRoom:
    """A room whose type tells an opening."""
    return GuardRoom(rid, openings=tuple(openings), tells=True, asks=asks)


def plain(rid: str, asks: bool = True) -> GuardRoom:
    """A plain thermostat: it asks, and can never tell an opening."""
    return GuardRoom(rid, openings=(), tells=False, asks=asks)


class Run:
    """The guard and the lock's watch followed together, step by step, as control does."""

    def __init__(self, opening_s: float = T_S) -> None:
        self.guard = GuardState()
        self.watch = LockWatch()
        self.opening_s = opening_s
        self.log: list[tuple[float, bool]] = []

    def step(
        self,
        t: float,
        rooms: Sequence[GuardRoom],
        *,
        unread: Sequence[str] = (),
        heating: bool = False,
        config: GuardConfig | None = CFG,
    ) -> LockWatch:
        self.guard = follow_guard(
            self.guard, config, rooms, t, heating=heating, opening_s=self.opening_s,
            unread_ways=unread,
        )  # fmt: skip
        self.watch = follow_lock(self.watch, self.guard, rooms, unread, t)
        self.log.append((t, self.watch.on))
        return self.watch

    def walk(
        self,
        t_from: float,
        t_to: float,
        rooms: Sequence[GuardRoom] | Callable[[float], Sequence[GuardRoom]],
        *,
        every: float = 10.0,
        **kw: Any,
    ) -> None:
        t = t_from
        while t <= t_to + 1e-9:
            self.step(t, rooms(t) if callable(rooms) else rooms, **kw)
            t += every

    def edges(self) -> tuple[list[float], list[float]]:
        """The times at which the alarm came on, and at which it ended."""
        rises: list[float] = []
        falls: list[float] = []
        last = False
        for t, on in self.log:
            if on and not last:
                rises.append(t)
            if last and not on:
                falls.append(t)
            last = on
        return rises, falls


def locked(
    started_at: float | None = T0,
    rooms: tuple[str, ...] = ("p",),
    not_known: tuple[str, ...] = (),
) -> GuardState:
    """A guard state by hand, for the edges: locked by ``rooms``."""
    return GuardState(
        status=GuardStatus.LOCKED,
        since=started_at,
        sum_pct=0.0,
        start=50.0,
        stop=25.0,
        not_known=not_known,
        lock_rooms=rooms,
        started_at=started_at,
        all_read=True,
    )


def calm(started_at: float | None = T0, status: GuardStatus = GuardStatus.HELD) -> GuardState:
    """A guard state by hand that does not lock."""
    return GuardState(
        status=status,
        since=started_at,
        sum_pct=0.0,
        start=50.0,
        stop=25.0,
        started_at=started_at,
        all_read=True,
    )


# --- the numbers --------------------------------------------------------------------------------


def test_the_provisional_numbers_are_the_plans() -> None:
    """R11: 2 minutes told, 10 minutes away or lost, an hour of waiting; the lock's start after
    R6's 10 minutes."""
    assert LOCK_TOLD_S == 120.0
    assert LOCK_GONE_S == 600.0
    assert OPENING_LOST_S == 600.0
    assert LONG_HOLD_S == 3600.0
    assert LONG_HOLD_K == 1.0
    assert CYCLE_DEFAULT_S == 600.0
    assert READ_ALL_S == 600.0


# --- lock_cause ---------------------------------------------------------------------------------


def test_the_cause_of_a_plain_thermostat_names_the_room_alone() -> None:
    rooms = [plain("p")]
    guard = follow_guard(GuardState(), CFG, rooms, T0, heating=False, opening_s=T_S)
    assert guard.status is GuardStatus.LOCKED
    cause = lock_cause(guard, rooms, ())
    assert cause.rooms == ("p",)
    assert not cause.devices
    assert not cause.circuits
    assert cause


def test_the_cause_of_a_head_names_its_room_and_the_device_that_cannot_be_read() -> None:
    """Two valves, one dead: the room and the dead one — not the valve that reads."""
    rooms = [room("h", valve("d1", None), valve("d2", 10.0))]
    guard = follow_guard(GuardState(), CFG, rooms, T0, heating=False, opening_s=T_S)
    assert guard.status is GuardStatus.LOCKED
    cause = lock_cause(guard, rooms, ())
    assert cause.rooms == ("h",)
    assert cause.devices == ("d1",)


def test_a_room_that_does_not_ask_is_not_named_nor_its_devices() -> None:
    """Only the asking rooms of the lock count: a dead valve of a room that wants no heat is not
    the cause."""
    rooms = [plain("p"), room("q", valve("d9", None), asks=False)]
    guard = follow_guard(GuardState(), CFG, rooms, T0, heating=False, opening_s=T_S)
    cause = lock_cause(guard, rooms, ())
    assert cause.rooms == ("p",)
    assert "d9" not in cause.devices


def test_a_device_two_rooms_name_is_named_once() -> None:
    rooms = [room("h", valve("d1", None)), room("g", valve("d1", None))]
    guard = follow_guard(GuardState(), CFG, rooms, T0, heating=False, opening_s=T_S)
    cause = lock_cause(guard, rooms, ())
    assert sorted(cause.rooms) == ["g", "h"]
    assert cause.devices == ("d1",)


def test_the_cause_names_the_circuits_whose_way_cannot_be_read() -> None:
    """R8: a circuit's way that cannot be read locks by itself: the circuit, no room."""
    rooms = [room("h", valve("d1", 10.0), asks=False)]
    guard = follow_guard(
        GuardState(), CFG, rooms, T0, heating=False, opening_s=T_S, unread_ways=("c2", "c1", "c1")
    )
    assert guard.status is GuardStatus.LOCKED
    cause = lock_cause(guard, rooms, ("c2", "c1", "c1"))
    assert sorted(cause.circuits) == ["c1", "c2"]
    assert len(cause.circuits) == len(set(cause.circuits))
    assert not cause.rooms


def test_nothing_locked_names_nothing() -> None:
    """Change 4: a cause that names nothing is false in a boolean sense."""
    rooms = [room("h", valve("d1", 10.0))]
    guard = follow_guard(GuardState(), CFG, rooms, T0, heating=False, opening_s=T_S)
    assert guard.status is GuardStatus.HELD
    assert not lock_cause(guard, rooms, ())
    assert not LockCause()
    assert not lock_cause(GuardState(), [], ())


def test_the_cause_survives_wrong_input() -> None:
    """Negative: no rooms, a locked room that is not among them, a room named twice, an empty or
    a repeated list of circuits — a cause, never an error."""
    guard = locked(rooms=("gone", "p"), not_known=("ghost",))
    cause = lock_cause(guard, [], ())
    assert "gone" in cause.rooms
    twice = lock_cause(guard, [plain("p"), plain("p")], ())
    assert sorted(set(twice.rooms)) == ["gone", "p"]
    assert isinstance(lock_cause(guard, [plain("p")], ["c", "c", "c"]), LockCause)
    assert isinstance(lock_cause(GuardState(), [plain("p")], []), LockCause)


# --- the lock's alarm: when it comes ------------------------------------------------------------


def test_the_alarm_comes_after_two_minutes_of_the_lock_not_before() -> None:
    """R11: a plain thermostat that asks, after the start's 10 minutes: one second before the
    end nothing, at the end the alarm."""
    run = Run()
    run.step(T0, [plain("p", asks=False)])  # the start, nothing asks
    s = T0 + READ_ALL_S + 100.0
    assert run.step(s, [plain("p")]).on is False
    assert run.step(s + LOCK_TOLD_S - 1.0, [plain("p")]).on is False
    assert run.step(s + LOCK_TOLD_S, [plain("p")]).on is True


def test_a_break_in_the_lock_starts_the_two_minutes_again() -> None:
    run = Run()
    run.step(T0, [plain("p", asks=False)])
    s = T0 + READ_ALL_S + 100.0
    run.step(s, [plain("p")])
    run.step(s + 110.0, [plain("p")])
    run.step(s + 111.0, [plain("p", asks=False)])  # nothing asks for a moment
    s2 = s + 120.0
    run.step(s2, [plain("p")])
    assert run.step(s2 + LOCK_TOLD_S - 1.0, [plain("p")]).on is False
    assert run.step(s2 + LOCK_TOLD_S, [plain("p")]).on is True


def test_the_alarm_is_not_given_before_ten_minutes_after_a_start() -> None:
    """R6: a lock from the very first step: the alarm at ``READ_ALL_S``, not at 2 minutes."""
    run = Run()
    rooms = [plain("p")]
    run.step(T0, rooms)
    assert run.guard.status is GuardStatus.LOCKED
    assert run.step(T0 + LOCK_TOLD_S, rooms).on is False
    assert run.step(T0 + READ_ALL_S - 1.0, rooms).on is False
    assert run.step(T0 + READ_ALL_S, rooms).on is True


def test_the_alarm_stays_while_the_lock_stands_for_twelve_hours() -> None:
    run = Run()
    rooms = [plain("p")]
    run.walk(T0, T0 + 12 * HOUR, rooms, every=60.0)
    rises, falls = run.edges()
    assert rises == [T0 + READ_ALL_S]
    assert falls == []
    assert run.watch.on is True


def test_the_alarm_names_what_locks() -> None:
    run = Run()
    rooms = [plain("p"), room("h", valve("d1", None), valve("d2", 10.0))]
    run.walk(T0, T0 + READ_ALL_S + 1.0, rooms, every=30.0)
    assert run.watch.on is True
    assert sorted(run.watch.cause.rooms) == ["h", "p"]
    assert run.watch.cause.devices == ("d1",)


def test_the_alarm_names_a_circuit_whose_way_cannot_be_read() -> None:
    run = Run()
    rooms = [room("h", valve("d1", 10.0), asks=False)]
    run.walk(T0, T0 + READ_ALL_S + 1.0, rooms, every=30.0, unread=("c1",))
    assert run.watch.on is True
    assert run.watch.cause.circuits == ("c1",)


def test_the_cause_follows_the_lock_while_it_stands() -> None:
    """Change 1: a room or device that can be read again leaves the cause, a new one comes in."""
    run = Run()
    both = [plain("p"), room("h", valve("d1", None))]
    run.walk(T0, T0 + READ_ALL_S + 10.0, both, every=30.0)
    assert sorted(run.watch.cause.rooms) == ["h", "p"]
    t = T0 + READ_ALL_S + 40.0
    healed = [plain("p"), room("h", valve("d1", 10.0))]
    run.step(t, healed)
    assert run.watch.on is True  # the plain thermostat still locks
    assert run.watch.cause.rooms == ("p",)
    assert not run.watch.cause.devices
    run.step(t + 10.0, [plain("p"), plain("n"), room("h", valve("d1", 10.0))])
    assert sorted(run.watch.cause.rooms) == ["n", "p"]


# --- an ordinary start is no lock ---------------------------------------------------------------


@pytest.mark.parametrize("opening_s", [T_S, 600.0], ids=["t3", "t10"])
def test_a_plain_thermostat_beside_a_relay_that_opens_gives_no_alarm(opening_s: float) -> None:
    """R5, R12: the plain head asks while a relay is on and opening, T 3 and 10 minutes: an
    ordinary start — the guard is no lock, so there is no alarm, at any time."""
    run = Run(opening_s)
    rooms = [plain("p"), room("r", relay("rl", True))]
    run.walk(T0, T0 + 2 * HOUR, rooms, every=10.0)
    assert {GuardStatus.LOCKED} & {run.guard.status} == set()
    assert run.edges() == ([], [])
    assert run.watch.on is False


def test_the_relay_still_opening_is_never_a_lock_on_the_way() -> None:
    run = Run(600.0)
    rooms = [plain("p"), room("r", relay("rl", True))]
    t = T0
    while t < T0 + 600.0:
        run.step(t, rooms)
        assert run.guard.status is not GuardStatus.LOCKED, t
        t += 10.0


def test_ten_cycles_with_the_relays_off_parts_and_heat_for_five_minutes_of_each() -> None:
    """Plan, "The lock": a plain thermostat that asks all the time beside a relay that is on for 5
    minutes of each 10, the boiler heating while the guard lets it. At most one alarm, at most one
    end — and after the asking stops, the end."""
    run = Run()
    end = T0 + 10 * 600.0
    t = T0
    while t < end:
        r = relay("rl", (t - T0) % 600.0 < 300.0)
        run.step(t, [plain("p"), room("r", r)], heating=run.guard.status is GuardStatus.FREE)
        t += 10.0
    run.walk(end, end + 2 * HOUR, [plain("p", asks=False)], every=60.0)
    rises, falls = run.edges()
    assert len(rises) <= 1
    assert len(falls) <= 1
    assert len(rises) == len(falls)
    assert run.watch.on is False


# --- the ten cycles -----------------------------------------------------------------------------


def test_ten_cycles_of_a_plain_thermostat_asking_part_of_each_give_one_alarm_and_one_end() -> None:
    """R11: a plain thermostat asks for 5 minutes of each 10-minute cycle. The lock comes and goes
    with each cycle, away for 5 minutes, so the alarm stays: one alarm, one end, and the end 10
    minutes after the asking has stopped for good."""
    run = Run()
    end = T0 + 10 * 600.0
    t = T0
    while t < end:
        run.step(t, [plain("p", asks=(t - T0) % 600.0 < 300.0)])
        t += 10.0
    assert run.watch.on is True  # through the last cycle's off part
    last_ask = end - 300.0 - 10.0
    t = end
    while t <= end + 2 * HOUR:
        run.step(t, [plain("p", asks=False)])
        t += 10.0
    rises, falls = run.edges()
    assert len(rises) == 1
    assert T0 + READ_ALL_S <= rises[0] <= T0 + 2 * 600.0
    assert len(falls) == 1
    assert falls[0] >= last_ask + LOCK_GONE_S
    assert falls[0] <= end - 300.0 + LOCK_GONE_S


def test_a_head_that_reads_for_a_minute_of_each_cycle_does_not_end_the_alarm() -> None:
    """R11: a head whose valve cannot be read for 9 minutes of each 10 and reads in the 10th: the
    alarm comes once and stays — a minute read is not the 2 minutes that end it — and ends 2
    minutes after the head reads for good."""
    run = Run()
    end = T0 + 10 * 600.0

    def head(t: float) -> list[GuardRoom]:
        reading = 10.0 if (t - T0) % 600.0 < 60.0 else None
        return [room("h", valve("d1", reading))]

    run.walk(T0, end - 10.0, head, every=10.0)
    assert run.watch.on is True
    rises, falls = run.edges()
    assert len(rises) == 1
    assert T0 + READ_ALL_S <= rises[0] <= T0 + 780.0
    assert falls == []
    # From the end of the cycles the head reads for good (the guard holds, and the room asks).
    healed = [room("h", valve("d1", 10.0))]
    t = end
    run.step(end - 10.0, head(end - 10.0))  # the last locked step
    while t <= end + 5 * MIN:
        run.step(t, healed)
        t += 10.0
    rises, falls = run.edges()
    assert len(rises) == 1
    assert falls == [end + LOCK_TOLD_S]


# --- the alarm's end ----------------------------------------------------------------------------


def _on_for_a_head() -> tuple[Run, float]:
    """A run in which a head's dead valve has locked for long enough: the alarm is on. Returns the
    run and the time of the last step."""
    run = Run()
    rooms = [room("h", valve("d1", None))]
    run.walk(T0, T0 + READ_ALL_S + 300.0, rooms, every=30.0)
    assert run.watch.on is True
    return run, T0 + READ_ALL_S + 300.0


def test_a_new_battery_ends_the_alarm_after_two_minutes() -> None:
    run, t = _on_for_a_head()
    healed = [room("h", valve("d1", 10.0))]
    t += 30.0
    assert run.step(t, healed).on is True  # the first step that reads
    assert run.step(t + LOCK_TOLD_S - 1.0, healed).on is True
    assert run.step(t + LOCK_TOLD_S, healed).on is False


def test_a_break_in_the_reading_starts_the_two_minutes_again() -> None:
    run, t = _on_for_a_head()
    healed = [room("h", valve("d1", 10.0))]
    lost = [room("h", valve("d1", None))]
    t += 30.0
    run.step(t, healed)
    run.step(t + 100.0, healed)
    run.step(t + 101.0, lost)  # the head is lost again
    t2 = t + 110.0
    run.step(t2, healed)
    assert run.step(t2 + LOCK_TOLD_S - 1.0, healed).on is True
    assert run.step(t2 + LOCK_TOLD_S, healed).on is False


def test_a_plain_thermostat_ends_the_alarm_only_by_the_ten_minutes() -> None:
    """The plain head never tells an opening: no reading ends the alarm. The lock gone (it no
    longer asks), the 10 minutes do: one second before, on; at the end, off."""
    run = Run()
    run.walk(T0, T0 + READ_ALL_S + 300.0, [plain("p")], every=30.0)
    assert run.watch.on is True
    t = T0 + READ_ALL_S + 330.0  # the first step without the lock
    quiet = [plain("p", asks=False)]
    assert run.step(t, quiet).on is True
    assert run.step(t + LOCK_TOLD_S + 1.0, quiet).on is True  # 2 minutes are no reading
    assert run.step(t + LOCK_GONE_S - 1.0, quiet).on is True
    assert run.step(t + LOCK_GONE_S, quiet).on is False


def test_the_lock_coming_back_starts_the_ten_minutes_again() -> None:
    run = Run()
    run.walk(T0, T0 + READ_ALL_S + 300.0, [plain("p")], every=30.0)
    t = T0 + READ_ALL_S + 330.0
    run.step(t, [plain("p", asks=False)])
    run.step(t + 500.0, [plain("p", asks=False)])
    run.step(t + 510.0, [plain("p")])  # it asks again: locked
    run.step(t + 520.0, [plain("p", asks=False)])
    assert run.step(t + 520.0 + LOCK_GONE_S - 1.0, [plain("p", asks=False)]).on is True
    assert run.step(t + 520.0 + LOCK_GONE_S, [plain("p", asks=False)]).on is False


def test_a_room_that_stops_asking_with_its_valve_still_dead_ends_only_by_the_ten_minutes() -> None:
    """The lock is gone, but what the alarm names cannot be read: not "read", so not the 2
    minutes — the 10."""
    run, t = _on_for_a_head()
    quiet = [room("h", valve("d1", None), asks=False)]
    t += 30.0
    assert run.step(t, quiet).on is True
    assert run.step(t + LOCK_TOLD_S, quiet).on is True
    assert run.step(t + LOCK_GONE_S - 1.0, quiet).on is True
    assert run.step(t + LOCK_GONE_S, quiet).on is False


def test_a_room_that_stops_asking_with_its_valve_read_again_ends_it_in_two_minutes() -> None:
    run, t = _on_for_a_head()
    quiet = [room("h", valve("d1", 10.0), asks=False)]
    t += 30.0
    assert run.step(t, quiet).on is True
    assert run.step(t + LOCK_TOLD_S - 1.0, quiet).on is True
    assert run.step(t + LOCK_TOLD_S, quiet).on is False


def test_a_room_that_names_no_device_is_never_read() -> None:
    """A room of a type that tells an opening but names no device: it cannot be read."""
    run = Run()
    empty = GuardRoom("e", openings=(), tells=True, asks=True)
    run.walk(T0, T0 + READ_ALL_S + 300.0, [empty], every=30.0)
    assert run.watch.on is True
    t = T0 + READ_ALL_S + 330.0
    quiet = [GuardRoom("e", openings=(), tells=True, asks=False)]
    assert run.step(t, quiet).on is True
    assert run.step(t + LOCK_TOLD_S + 1.0, quiet).on is True
    assert run.step(t + LOCK_GONE_S, quiet).on is False


def test_a_room_taken_out_of_vt_counts_as_read() -> None:
    """A named room no longer among the rooms: read. The others read: two minutes end it."""
    run = Run()
    run.walk(T0, T0 + READ_ALL_S + 300.0, [plain("p"), room("h", valve("d1", 10.0))], every=30.0)
    assert run.watch.on is True
    assert run.watch.cause.rooms == ("p",)
    t = T0 + READ_ALL_S + 330.0
    others = [room("h", valve("d1", 10.0))]  # "p" is gone from VT
    assert run.step(t, others).on is True
    assert run.step(t + LOCK_TOLD_S - 1.0, others).on is True
    assert run.step(t + LOCK_TOLD_S, others).on is False


def test_vt_reloading_with_no_rooms_at_all_is_never_read() -> None:
    """An empty list of rooms is no reading: the alarm stays through 2 minutes and 9 minutes 59
    seconds of it, and the 10 minutes end it (the lock is gone meanwhile)."""
    run = Run()
    run.walk(T0, T0 + READ_ALL_S + 300.0, [plain("p")], every=30.0)
    assert run.watch.on is True
    t = T0 + READ_ALL_S + 330.0
    assert run.step(t, []).on is True
    assert run.step(t + LOCK_TOLD_S, []).on is True
    assert run.step(t + LOCK_TOLD_S + 1.0, []).on is True
    assert run.step(t + LOCK_GONE_S - 1.0, []).on is True
    assert run.step(t + LOCK_GONE_S, []).on is False


def test_a_reload_of_vt_of_a_few_minutes_does_not_end_the_alarm_or_repeat_it() -> None:
    """A reload of 3 minutes with no rooms, the same lock after it: one alarm, no end."""
    run = Run()
    t = T0
    run.walk(t, t + READ_ALL_S + 300.0, [plain("p")], every=30.0)
    t += READ_ALL_S + 330.0
    run.walk(t, t + 3 * MIN, [], every=30.0)
    run.walk(t + 3 * MIN + 30.0, t + 2 * HOUR, [plain("p")], every=60.0)
    rises, falls = run.edges()
    assert len(rises) == 1
    assert falls == []


def test_a_reload_of_vt_before_the_alarm_does_not_count_the_time_it_was_away() -> None:
    """The lock's two minutes run without a break: a reload in the middle breaks them."""
    run = Run()
    run.step(T0, [plain("p", asks=False)])
    s = T0 + READ_ALL_S + 100.0
    run.step(s, [plain("p")])
    run.step(s + 60.0, [])  # VT reloads
    run.step(s + 70.0, [plain("p")])
    assert run.step(s + 70.0 + LOCK_TOLD_S - 1.0, [plain("p")]).on is False
    assert run.step(s + 70.0 + LOCK_TOLD_S, [plain("p")]).on is True


def test_the_alarm_ends_at_once_with_the_guard_off() -> None:
    run = Run()
    run.walk(T0, T0 + READ_ALL_S + 300.0, [plain("p")], every=30.0)
    assert run.watch.on is True
    t = T0 + READ_ALL_S + 330.0
    assert run.step(t, [plain("p")], config=None).on is False
    assert run.guard.status is GuardStatus.OFF


def test_a_circuit_read_again_ends_the_alarm_in_two_minutes_and_one_not_read_does_not() -> None:
    """R8: a circuit's way that cannot be read. While it cannot, the 2 minutes do not end it."""
    run = Run()
    rooms = [room("h", valve("d1", 60.0))]  # the sum reaches X: the lock is the circuit's alone
    run.walk(T0, T0 + READ_ALL_S + 300.0, [room("h", valve("d1", 10.0), asks=False)],
             every=30.0, unread=("c1",))  # fmt: skip
    assert run.watch.on is True
    t = T0 + READ_ALL_S + 330.0
    # The way is still not read but the lock is gone (the rooms open it): not a reading.
    assert run.step(t, rooms, unread=("c1",)).on is True
    assert run.step(t + LOCK_TOLD_S + 1.0, rooms, unread=("c1",)).on is True
    # The way can be read again.
    t2 = t + LOCK_TOLD_S + 10.0
    assert run.step(t2, rooms).on is True
    assert run.step(t2 + LOCK_TOLD_S - 1.0, rooms).on is True
    assert run.step(t2 + LOCK_TOLD_S, rooms).on is False


def test_the_cause_stays_as_last_named_while_the_lock_is_away() -> None:
    run, t = _on_for_a_head()
    before = run.watch.cause
    assert before.devices == ("d1",)
    run.step(t + 30.0, [room("h", valve("d1", None), asks=False)])
    assert run.watch.on is True
    assert run.watch.cause == before


# --- the lock's alarm: the clock and wrong input ------------------------------------------------


def test_a_lock_that_began_after_now_counts_from_now() -> None:
    """The clock set back: a start later than now counts from now."""
    now = T0 + 5_000.0
    previous = LockWatch(on=False, locked_since=now + 1_000.0)
    guard = locked(started_at=now - 5_000.0)
    watch = follow_lock(previous, guard, [plain("p")], (), now)
    assert watch.on is False
    assert follow_lock(watch, guard, [plain("p")], (), now + LOCK_TOLD_S - 1.0).on is False
    assert follow_lock(watch, guard, [plain("p")], (), now + LOCK_TOLD_S).on is True


def test_a_guard_started_after_now_counts_from_now() -> None:
    """The guard's start later than now: the 10 minutes run from now, not from a future."""
    now = T0 + 5_000.0
    previous = LockWatch(on=False, locked_since=now - 1_000.0)
    guard = locked(started_at=now + 5_000.0)
    assert follow_lock(previous, guard, [plain("p")], (), now).on is False
    control = locked(started_at=now - READ_ALL_S)
    assert follow_lock(previous, control, [plain("p")], (), now).on is True


def test_the_ten_minutes_away_set_back_count_from_now() -> None:
    now = T0 + 5_000.0
    cause = LockCause(rooms=("p",))
    previous = LockWatch(on=True, locked_since=now - 2_000.0, gone_since=now + 3_000.0, cause=cause)
    guard = calm()
    watch = follow_lock(previous, guard, [plain("p", asks=False)], (), now)
    assert watch.on is True
    assert follow_lock(watch, guard, [plain("p", asks=False)], (), now + LOCK_GONE_S - 1.0).on
    assert not follow_lock(watch, guard, [plain("p", asks=False)], (), now + LOCK_GONE_S).on


def test_the_reading_set_back_counts_from_now() -> None:
    now = T0 + 5_000.0
    cause = LockCause(rooms=("h",), devices=("d1",))
    previous = LockWatch(on=True, locked_since=now - 2_000.0, read_since=now + 3_000.0, cause=cause)
    rooms = [room("h", valve("d1", 10.0))]
    watch = follow_lock(previous, calm(), rooms, (), now)
    assert watch.on is True
    assert follow_lock(watch, calm(), rooms, (), now + LOCK_TOLD_S - 1.0).on is True
    assert follow_lock(watch, calm(), rooms, (), now + LOCK_TOLD_S).on is False


@pytest.mark.parametrize("now", JUNK_TIMES)
@pytest.mark.parametrize(
    "previous",
    [
        LockWatch(),
        LockWatch(on=True, locked_since=T0, cause=LockCause(rooms=("p",))),
        LockWatch(on=True, locked_since=math.nan, gone_since=math.nan, read_since=math.nan),
        LockWatch(on=False, locked_since=math.inf),
    ],
    ids=["fresh", "on", "nan_fields", "inf"],
)
@pytest.mark.parametrize("guard", [locked(), calm(), GuardState(), locked(started_at=None)])
def test_a_clock_that_is_no_time_raises_nothing(now: Any, previous: LockWatch, guard: Any) -> None:
    """Negative: now missing, NaN, infinite; the watch's own fields NaN; a guard never followed."""
    result = follow_lock(previous, guard, [plain("p")], (), now)
    assert isinstance(result, LockWatch)
    assert isinstance(result.on, bool)


@pytest.mark.parametrize(
    "rooms",
    [[], [plain("p"), plain("p")], [room("h", valve("d1", math.nan)), room("h")], [plain("zz")]],
    ids=["empty", "twice", "contradicting", "unrelated"],
)
@pytest.mark.parametrize("unread", [(), ("c1", "c1"), []])
def test_wrong_lists_raise_nothing(rooms: list[GuardRoom], unread: Sequence[str]) -> None:
    """Negative: no rooms, a room named twice, two answers for one room, a lock naming a room
    that is not listed, circuits named twice."""
    for guard in (locked(rooms=("p", "h", "gone")), calm(), GuardState()):
        watch = follow_lock(
            LockWatch(on=True, cause=LockCause(rooms=("p",))), guard, rooms, unread, T0
        )
        assert isinstance(watch, LockWatch)
        assert isinstance(lock_cause(guard, rooms, unread), LockCause)


# --- a device lost for 10 minutes ---------------------------------------------------------------


def test_a_device_is_lost_since_it_was_first_not_read() -> None:
    since = follow_lost({}, ["d1"], T0)
    assert since == {"d1": T0}
    later = follow_lost(since, ["d1", "d2"], T0 + 100.0)
    assert later == {"d1": T0, "d2": T0 + 100.0}


def test_a_device_read_again_is_dropped_and_lost_again_it_starts_anew() -> None:
    since = follow_lost({}, ["d1"], T0)
    since = follow_lost(since, [], T0 + 300.0)
    assert since == {}
    assert follow_lost(since, ["d1"], T0 + 400.0) == {"d1": T0 + 400.0}


def test_a_device_named_twice_and_an_empty_list() -> None:
    assert follow_lost({}, ["d1", "d1"], T0) == {"d1": T0}
    assert follow_lost({"d1": T0}, [], T0 + 5.0) == {}
    assert follow_lost({}, [], T0) == {}


def test_a_clock_set_back_counts_a_device_lost_from_now() -> None:
    since = follow_lost({"d1": T0 + 10_000.0}, ["d1"], T0)
    assert since == {"d1": T0}


@pytest.mark.parametrize("junk", [math.nan, None, "soon", math.inf, -math.inf])
def test_a_wrong_time_kept_raises_nothing(junk: Any) -> None:
    """Negative: what was kept for a device is no time; it is still lost, and never an error."""
    since = follow_lost({"d1": junk, "d2": T0}, ["d1", "d2"], T0 + 50.0)
    assert set(since) == {"d1", "d2"}
    assert since["d2"] == T0
    assert isinstance(lost_openings(since, T0 + 50.0), tuple)


@pytest.mark.parametrize("now", JUNK_TIMES)
def test_a_clock_that_is_no_time_raises_nothing_for_the_devices_either(now: Any) -> None:
    assert isinstance(follow_lost({"d1": T0}, ["d1"], now), dict)
    assert isinstance(lost_openings({"d1": T0}, now), tuple)


def test_a_device_not_read_for_ten_minutes_is_told_one_second_after_not_before() -> None:
    since = {"d1": T0}
    assert lost_openings(since, T0 + OPENING_LOST_S - 1.0) == ()
    assert lost_openings(since, T0 + OPENING_LOST_S) == ("d1",)
    assert lost_openings(since, T0 + OPENING_LOST_S + 1.0) == ("d1",)


def test_the_devices_the_lock_names_are_left_out() -> None:
    """R11: a device the lock's alarm already names is not told a second time."""
    since = {"d1": T0, "d2": T0 - 5.0, "d3": T0 + 590.0}
    late = T0 + OPENING_LOST_S
    assert lost_openings(since, late) == ("d1", "d2")
    assert lost_openings(since, late, told=["d1"]) == ("d2",)
    assert lost_openings(since, late, told=("d1", "d2", "zz")) == ()
    assert lost_openings({}, late) == ()


def test_a_device_lost_after_now_is_not_yet_told() -> None:
    assert lost_openings({"d1": T0 + 1_000.0}, T0) == ()


def test_a_run_of_a_dead_valve_is_told_after_ten_minutes_and_a_flickering_one_never() -> None:
    """Through the steps: a valve dead all along is told at 10 minutes; one that comes back every
    9 minutes is not."""
    dead: dict[str, float] = {}
    flicker: dict[str, float] = {}
    told_dead = told_flicker = None
    for i in range(0, 2 * 60 * 60 // 30 + 1):
        t = T0 + i * 30.0
        dead = follow_lost(dead, ["d1"], t)
        flicker = follow_lost(flicker, ["d2"] if (t - T0) % 540.0 < 510.0 else [], t)
        if told_dead is None and lost_openings(dead, t):
            told_dead = t
        if lost_openings(flicker, t):
            told_flicker = t
    assert told_dead == T0 + OPENING_LOST_S
    assert told_flicker is None


# --- the long hold: helpers ---------------------------------------------------------------------


def wr(
    rid: str = "a",
    *,
    asks: bool = True,
    short: Any = 1.5,
    trusted: bool = True,
    cycle: Any = 600.0,
) -> WaitingRoom:
    return WaitingRoom(rid, asks, short, trusted, cycle)


class Hour:
    """``follow_long_hold`` followed step by step."""

    def __init__(self) -> None:
        self.state = LongHold({}, {}, None)

    def step(
        self,
        t: float,
        *rooms: WaitingRoom,
        holds: bool = True,
        heating: bool = False,
        would_call: bool | None = None,
    ) -> tuple[str, ...]:
        self.state = follow_long_hold(
            self.state, list(rooms), t, holds=holds, heating=heating, would_call=would_call
        )
        return long_held(self.state, t)

    def walk(
        self, t_from: float, t_to: float, *rooms: WaitingRoom, every: float = 30.0, **kw: Any
    ) -> tuple[str, ...]:
        """Steps ``every`` seconds from ``t_from`` to ``t_to``; the last answer."""
        out: tuple[str, ...] = ()
        t = t_from
        while t <= t_to + 1e-9:
            out = self.step(t, *rooms, **kw)
            t += every
        return out


def test_an_hour_of_waiting_is_told_at_its_end_not_before() -> None:
    h = Hour()
    assert h.walk(0.0, LONG_HOLD_S - 60.0, wr()) == ()
    assert h.step(LONG_HOLD_S - 1.0, wr()) == ()
    assert h.step(LONG_HOLD_S, wr()) == ("a",)
    assert h.step(LONG_HOLD_S + 30.0, wr()) == ("a",)


def test_a_fresh_state_tells_nothing() -> None:
    assert long_held(LongHold({}, {}, None), T0) == ()
    assert long_held(LongHold({}, {}, None), math.nan) == ()


def test_a_room_that_does_not_ask_never_waits() -> None:
    h = Hour()
    assert h.walk(0.0, 2 * LONG_HOLD_S, wr(asks=False)) == ()


def test_heat_sends_the_hour_away_and_it_starts_anew_after_it() -> None:
    """A burn at 59 minutes: the hour is gone. The new one counts from the step after the burn."""
    h = Hour()
    h.walk(0.0, 59 * MIN - 30.0, wr())
    assert h.step(59 * MIN, wr(), heating=True) == ()  # a burn
    assert h.step(59 * MIN + 30.0, wr()) == ()
    new_end = 59 * MIN + 30.0 + LONG_HOLD_S
    assert h.walk(59 * MIN + 60.0, new_end - 30.0, wr()) == ()  # an hour not yet
    assert h.step(new_end - 1.0, wr()) == ()
    assert h.step(new_end, wr()) == ("a",)


def test_no_hold_sends_the_hour_away() -> None:
    """The guard lets go (no hold): the hour is gone at once, not bridged."""
    h = Hour()
    h.walk(0.0, 30 * MIN, wr())
    assert h.step(30 * MIN + 30.0, wr(), holds=False) == ()
    assert h.walk(31 * MIN, LONG_HOLD_S + 30 * MIN, wr()) == ()
    new_end = 31 * MIN + LONG_HOLD_S
    assert h.step(new_end - 1.0, wr()) == ()
    assert h.step(new_end, wr()) == ("a",)


@pytest.mark.parametrize(
    ("short", "told"),
    [(0.5, False), (0.9, False), (0.99, False), (1.0, True), (1.1, True), (4.0, True)],
)
def test_a_room_counts_from_one_kelvin_short(short: float, told: bool) -> None:
    """0.9 and 1.0 K: the edge of ``LONG_HOLD_K``."""
    h = Hour()
    h.walk(0.0, LONG_HOLD_S - 60.0, wr(short=short))
    assert h.step(LONG_HOLD_S, wr(short=short)) == (("a",) if told else ())


def test_a_room_that_is_no_longer_short_loses_its_hour() -> None:
    h = Hour()
    h.walk(0.0, 30 * MIN, wr(short=1.5))
    assert h.step(30 * MIN + 30.0, wr(short=0.9)) == ()
    assert h.walk(31 * MIN, 31 * MIN + LONG_HOLD_S - 60.0, wr(short=1.5)) == ()
    assert h.step(31 * MIN + LONG_HOLD_S - 1.0, wr(short=1.5)) == ()
    assert h.step(31 * MIN + LONG_HOLD_S, wr(short=1.5)) == ("a",)


@pytest.mark.parametrize("short", [None, 0.0, -2.0, 0.3, 5.0])
def test_a_temperature_not_trusted_counts_whatever_it_reads(short: Any) -> None:
    """R11: "or its temperature is not trusted": an hour of asking, trusted or not."""
    h = Hour()
    h.walk(0.0, LONG_HOLD_S - 60.0, wr(short=short, trusted=False))
    assert h.step(LONG_HOLD_S - 1.0, wr(short=short, trusted=False)) == ()
    assert h.step(LONG_HOLD_S, wr(short=short, trusted=False)) == ("a",)


def test_a_temperature_trusted_again_and_not_short_loses_the_hour() -> None:
    h = Hour()
    h.walk(0.0, 30 * MIN, wr(short=None, trusted=False))
    assert h.step(30 * MIN + 30.0, wr(short=0.2, trusted=True)) == ()
    assert h.walk(31 * MIN, 31 * MIN + LONG_HOLD_S - 60.0, wr(short=None, trusted=False)) == ()
    assert h.step(31 * MIN + LONG_HOLD_S, wr(short=None, trusted=False)) == ("a",)


@pytest.mark.parametrize(
    ("cycle", "label"), [(600.0, "600"), (300.0, "300"), (1200.0, "1200"), (None, "none")]
)
def test_a_break_in_asking_no_longer_than_the_cycle_is_bridged(cycle: Any, label: str) -> None:
    """The off part of a relay room's cycle: its ask goes for a little less than the cycle and
    the hour goes on. A cycle not known counts as the default."""
    length = CYCLE_DEFAULT_S if cycle is None else cycle
    gap = length - 5.0
    h = Hour()
    h.walk(0.0, 20 * MIN, wr(cycle=cycle))
    last = 20 * MIN
    h.walk(last + 5.0, last + gap - 5.0, wr(asks=False, cycle=cycle), every=5.0)
    h.step(last + gap, wr(cycle=cycle))
    assert h.walk(last + gap + 5.0, LONG_HOLD_S - 5.0, wr(cycle=cycle), every=5.0) == ()
    assert h.step(LONG_HOLD_S, wr(cycle=cycle)) == ("a",), label


@pytest.mark.parametrize(
    ("cycle", "label"), [(600.0, "600"), (300.0, "300"), (1200.0, "1200"), (None, "none")]
)
def test_a_break_in_asking_longer_than_the_cycle_loses_the_hour(cycle: Any, label: str) -> None:
    """A little more than the cycle with no ask, every step seen: the hour is gone, and the new
    one counts from the step that asks again."""
    length = CYCLE_DEFAULT_S if cycle is None else cycle
    gap = length + 5.0
    h = Hour()
    h.walk(0.0, 20 * MIN, wr(cycle=cycle))
    last = 20 * MIN
    h.walk(last + 5.0, last + gap - 5.0, wr(asks=False, cycle=cycle), every=5.0)
    h.step(last + gap, wr(cycle=cycle))
    assert h.walk(last + gap + 5.0, LONG_HOLD_S + 5.0, wr(cycle=cycle), every=5.0) == (), label
    end = last + gap + LONG_HOLD_S
    assert h.walk(LONG_HOLD_S + 10.0, end - 5.0, wr(cycle=cycle), every=5.0) == (), label
    assert h.step(end, wr(cycle=cycle)) == ("a",), label


def test_a_relay_room_with_off_parts_waits_its_hour() -> None:
    """R11, "a relay's off parts": it asks 5 minutes of each 10 — the hour is not broken."""
    h = Hour()
    out: tuple[str, ...] = ()
    t = 0.0
    while t <= LONG_HOLD_S:
        out = h.step(t, wr(asks=t % 600.0 < 300.0, short=1.2))
        if t < LONG_HOLD_S:
            assert out == (), t
        t += 30.0
    assert out == ("a",)


def test_a_hold_of_several_kinds_in_turn_is_one_hour() -> None:
    """The guard, then a pause, then VT's delay after them: ``holds`` stays true throughout and the
    hour runs on, with no heat."""
    h = Hour()
    assert h.walk(0.0, 20 * MIN, wr(), holds=True, would_call=True) == ()
    assert h.walk(20 * MIN + 30.0, 28 * MIN, wr(), holds=True, would_call=False) == ()  # 8 min
    assert h.walk(28 * MIN + 30.0, LONG_HOLD_S - 60.0, wr(), holds=True, would_call=None) == ()
    assert h.step(LONG_HOLD_S, wr(), holds=True, would_call=None) == ("a",)


def test_the_hour_of_each_room_is_its_own() -> None:
    h = Hour()
    h.walk(0.0, 10 * MIN, wr("a"), wr("b"))
    h.walk(10 * MIN + 30.0, 30 * MIN, wr("a"), wr("b", short=0.5))  # b is satisfied
    h.walk(30 * MIN + 30.0, 40 * MIN, wr("a"), wr("b"))  # b again
    assert h.walk(40 * MIN + 30.0, LONG_HOLD_S - 30.0, wr("a"), wr("b")) == ()
    assert h.step(LONG_HOLD_S, wr("a"), wr("b")) == ("a",)
    t = 30 * MIN + 30.0 + LONG_HOLD_S
    assert h.walk(LONG_HOLD_S + 30.0, t, wr("a"), wr("b")) == ("a", "b")


def test_a_room_that_is_taken_away_is_forgotten() -> None:
    """A room that leaves the list for longer than its cycle loses its hour, and is not told
    while it is away."""
    h = Hour()
    h.walk(0.0, 30 * MIN, wr("a"), wr("b"))
    t = 30 * MIN + 30.0
    while t < 2 * LONG_HOLD_S:
        assert "b" not in h.step(t, wr("a")), t
        t += 60.0
    assert h.step(2 * LONG_HOLD_S, wr("a"), wr("b")) == ("a",)


def test_a_room_named_twice_is_named_once() -> None:
    h = Hour()
    out = h.walk(0.0, LONG_HOLD_S, wr(), wr())
    assert out == ("a",)
    h = Hour()
    out = h.walk(0.0, LONG_HOLD_S, wr(asks=False), wr(asks=True))
    assert len(out) == len(set(out))
    assert set(out) <= {"a"}


def test_no_rooms_and_every_room_gone_tell_nothing() -> None:
    h = Hour()
    assert h.walk(0.0, 30 * MIN, wr()) == ()
    assert h.walk(30 * MIN + 30.0, 2 * LONG_HOLD_S, every=60.0) == ()
    assert h.state.since == {}


# --- the long hold: VT not calling either ---------------------------------------------------------


def _hold_with_would_call_false(gap: float) -> tuple[Hour, float]:
    """Asking from 0; at 20 minutes VT would not call for ``gap`` seconds, then it would. Every
    second counts: the steps are 1 s apart through the gap. Returns the run and the time of its
    first step with VT's call back."""
    h = Hour()
    h.walk(0.0, 20 * MIN, wr(), would_call=True)
    t = 20 * MIN + 1.0
    end = 20 * MIN + gap
    while t < end:
        h.step(t, wr(), would_call=False)
        t += 1.0
    h.step(end, wr(), would_call=True)
    return h, end


def test_vt_not_calling_for_longer_than_a_cycle_starts_the_hour_anew() -> None:
    h, end = _hold_with_would_call_false(605.0)
    assert h.walk(end + 30.0, LONG_HOLD_S + 60.0, wr(), would_call=True) == ()
    # The hour counts from after the gap, and is told at the latest an hour and a cycle later.
    assert h.walk(LONG_HOLD_S + 90.0, end + LONG_HOLD_S + 30.0, wr(), would_call=True) == ("a",)


def test_vt_not_calling_for_less_than_a_cycle_goes_on_with_the_hour() -> None:
    h, end = _hold_with_would_call_false(595.0)
    assert h.walk(end + 30.0, LONG_HOLD_S - 30.0, wr(), would_call=True) == ()
    assert h.step(LONG_HOLD_S, wr(), would_call=True) == ("a",)


@pytest.mark.parametrize("answer", [True, None])
def test_vt_calling_or_not_known_never_starts_the_hour_anew(answer: bool | None) -> None:
    h = Hour()
    assert h.walk(0.0, LONG_HOLD_S - 30.0, wr(), would_call=answer) == ()
    assert h.step(LONG_HOLD_S, wr(), would_call=answer) == ("a",)


def test_vt_not_known_is_no_not_calling() -> None:
    """Negative: an answer that is missing for a long time is not "VT would not call"."""
    h = Hour()
    h.walk(0.0, 8 * MIN, wr(), would_call=False)  # 8 minutes: under a cycle
    assert h.walk(8 * MIN + 30.0, LONG_HOLD_S - 30.0, wr(), would_call=None) == ()
    assert h.step(LONG_HOLD_S, wr(), would_call=None) == ("a",)


def test_the_cycle_of_each_room_judges_its_own_not_calling() -> None:
    """A room with a 5-minute cycle starts anew after 10 minutes of "VT would not call", one with
    a 20-minute cycle does not."""
    h = Hour()
    fast, slow = "fast", "slow"
    h.walk(0.0, 20 * MIN, wr(fast, cycle=300.0), wr(slow, cycle=1200.0), would_call=True)
    t = 20 * MIN + 1.0
    while t < 30 * MIN:
        h.step(t, wr(fast, cycle=300.0), wr(slow, cycle=1200.0), would_call=False)
        t += 1.0
    h.step(30 * MIN, wr(fast, cycle=300.0), wr(slow, cycle=1200.0), would_call=True)
    end_first = LONG_HOLD_S
    out = h.walk(
        30 * MIN + 30.0, end_first, wr(fast, cycle=300.0), wr(slow, cycle=1200.0), would_call=True
    )
    assert out == (slow,)


# --- the long hold: the clock and wrong input -----------------------------------------------------


def test_a_clock_set_back_counts_the_hour_from_now() -> None:
    now = 6_400.0
    state = LongHold({"a": 10_000.0}, {"a": 10_000.0}, None)
    assert long_held(state, now) == ()
    h = Hour()
    h.state = state
    h.step(now, wr())
    assert h.walk(now + 30.0, now + LONG_HOLD_S - 30.0, wr()) == ()
    assert h.step(now + LONG_HOLD_S - 1.0, wr()) == ()
    assert h.step(now + LONG_HOLD_S, wr()) == ("a",)


def test_a_room_too_small_to_heat_alone_is_told_after_twelve_hours() -> None:
    """W66: its usual wait is no warning. The mark counting now decides: taken off, or lifted near
    freezing, the same wait is told at once, as its hour is long over; the other room's hour stays
    an hour."""
    assert LONG_HOLD_SMALL_S == 12 * HOUR
    h = Hour()
    h.walk(0.0, LONG_HOLD_S, wr("bath"), wr("hall"))
    assert long_held(h.state, LONG_HOLD_S, ("bath",)) == ("hall",)
    assert long_held(h.state, LONG_HOLD_S) == ("bath", "hall")
    h.walk(LONG_HOLD_S + 30.0, 12 * HOUR, wr("bath"), wr("hall"))
    assert long_held(h.state, 12 * HOUR - 1.0, ("bath",)) == ("hall",)
    assert long_held(h.state, 12 * HOUR, ("bath",)) == ("bath", "hall")
    assert long_held(h.state, 12 * HOUR, ("bath", "hall")) == ("bath", "hall")


def test_heat_sends_the_small_rooms_twelve_hours_away_too() -> None:
    h = Hour()
    h.walk(0.0, 11 * HOUR, wr("bath"))
    h.step(11 * HOUR + 30.0, wr("bath"), heating=True)
    start = 11 * HOUR + 60.0
    h.walk(start, start + 12 * HOUR, wr("bath"))
    assert long_held(h.state, start + 12 * HOUR - 1.0, ("bath",)) == ()
    assert long_held(h.state, start + 12 * HOUR, ("bath",)) == ("bath",)


@pytest.mark.parametrize("names", [(), ("gone",), ("bath", "bath"), frozenset({"bath"})])
@pytest.mark.parametrize("now", [*JUNK_TIMES, 0.0, 13 * HOUR])
def test_small_rooms_unknown_or_named_twice_raise_nothing(names: Any, now: Any) -> None:
    """Negative: a name nobody waits under tells nothing of it, and frees no other room."""
    state = LongHold({"bath": 0.0, "hall": math.nan}, {"bath": 0.0}, None)
    told = long_held(state, now, names)
    assert told == (("bath",) if now == 13 * HOUR else ())


@pytest.mark.parametrize("now", JUNK_TIMES)
def test_a_clock_that_is_no_time_raises_nothing_for_the_hour(now: Any) -> None:
    state = LongHold({"a": 0.0}, {"a": 0.0}, None)
    assert isinstance(
        follow_long_hold(state, [wr()], now, holds=True, heating=False, would_call=None), LongHold
    )
    assert isinstance(long_held(state, now), tuple)
    assert isinstance(
        follow_long_hold(
            LongHold({}, {}, None), [wr()], now, holds=True, heating=False, would_call=False
        ),
        LongHold,
    )


@pytest.mark.parametrize("short", [None, math.nan, math.inf, -math.inf, "hot", True])
@pytest.mark.parametrize("trusted", [True, False])
@pytest.mark.parametrize("cycle", [None, math.nan, 0.0, -5.0, math.inf, "slow"])
def test_rooms_with_wrong_readings_raise_nothing(short: Any, trusted: bool, cycle: Any) -> None:
    h = Hour()
    for t in (0.0, 600.0, 1200.0, LONG_HOLD_S + 600.0):
        out = h.step(t, wr(short=short, trusted=trusted, cycle=cycle), wr("b", short=1.5))
        assert isinstance(out, tuple)
    assert isinstance(
        h.step(
            LONG_HOLD_S + 630.0, wr(short=short, trusted=trusted, cycle=cycle), would_call=False
        ),
        tuple,
    )


def test_the_flags_wrong_raise_nothing() -> None:
    h = Hour()
    for holds, heating, would in ((True, True, False), (False, False, None), (True, False, True)):
        assert isinstance(h.step(0.0, wr(), holds=holds, heating=heating, would_call=would), tuple)


def test_state_with_wrong_values_raises_nothing() -> None:
    state = LongHold({"a": math.nan, "b": None, "c": "x"}, {"a": math.nan, "z": None}, math.nan)  # type: ignore[dict-item]
    for t in (0.0, T0):
        assert isinstance(
            follow_long_hold(
                state, [wr(), wr("b"), wr("c")], t, holds=True, heating=False, would_call=False
            ),
            LongHold,
        )
        assert isinstance(long_held(state, t), tuple)
