"""W61: the journal's entries for the limit of open valves (``docs/en/development/plans/
plan-w61-enough-flow.md``, W61.11; ``core.journal``): a hold is told once it has stood for two
minutes, dated when it began, with its cause and figures; its end at once with how long it held,
only where its start was told; a change of cause is one end and one start; at most 24 starts a
day, across a restart too; a look that does not tell it leaves it as it was."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.journal import (
    JOURNAL_DAYS,
    JOURNAL_MAX,
    VALVES_PAIRS_PER_DAY,
    VALVES_TOLD_S,
    Cause,
    Entry,
    JournalState,
    Kind,
    Observed,
    ValvesCause,
    ValvesHeld,
    entry_from_stored,
    entry_to_stored,
    follow,
    prune,
    stopped,
    valve_starts,
)

DAY = 86400.0
KINDS = (Kind.VALVES_HELD, Kind.VALVES_HELD_END)

FREE = Observed(
    controlling=True,
    called=False,
    call_reason="valves_too_closed",
    water=None,
    reasons=("valves_too_closed",),
)


def held(cause: ValvesCause = ValvesCause.TOO_CLOSED, *, total: float | None = 30.0) -> Observed:
    """A look where the limit of open valves holds, the sum at ``total`` and 50 % needed."""
    limit = None if total is None else 50.0
    return replace(FREE, valves=ValvesHeld(cause, total, limit))


def free() -> Observed:
    """A look where nothing holds, and that is known."""
    return replace(FREE, valves=None, valves_known=True)


def unknown() -> Observed:
    """A look that does not tell the hold (control's first step not made, or waiting for data)."""
    return replace(FREE, valves=None, valves_known=False)


def play(
    steps: Sequence[tuple[float, Observed]], state: JournalState | None = None
) -> tuple[JournalState, list[Entry]]:
    """The valve entries of the looks, each at its time; the state after them."""
    state = JournalState() if state is None else state
    out: list[Entry] = []
    for at, look in steps:
        state, entries = follow(state, look, at)
        out.extend(e for e in entries if e.kind in KINDS)
    return state, out


def swing(
    start: float, count: int, state: JournalState | None = None
) -> tuple[JournalState, list[Entry], float]:
    """``count`` holds of 130 s each, 10 s apart, from ``start``: the state, the entries, the
    time after the last."""
    steps: list[tuple[float, Observed]] = []
    now = start
    for _ in range(count):
        steps += [(now, held()), (now + 130.0, held()), (now + 131.0, free())]
        now += 140.0
    state, entries = play(steps, state)
    return state, entries, now


# --- the wait of two minutes ---------------------------------------------------------------------


def test_the_wait_is_two_minutes_and_the_cap_24_a_day() -> None:
    assert VALVES_TOLD_S == 120.0
    assert VALVES_PAIRS_PER_DAY == 24


@pytest.mark.parametrize("wait", [0.0, 60.0, 119.0])
def test_a_hold_under_two_minutes_is_no_entry_even_when_it_ends(wait: float) -> None:
    steps = [(0.0, free()), (10.0, held()), (10.0 + wait, held()), (11.0 + wait, free())]
    _state, entries = play(steps)
    assert entries == []


def test_a_hold_of_exactly_120_seconds_is_told() -> None:
    _state, entries = play([(0.0, free()), (10.0, held()), (130.0, held())])
    [start] = entries
    assert start.kind is Kind.VALVES_HELD


def test_a_hold_of_121_seconds_is_told() -> None:
    _state, entries = play([(0.0, free()), (10.0, held()), (131.0, held())])
    [start] = entries
    assert start.kind is Kind.VALVES_HELD


def test_the_start_is_dated_when_the_hold_began_not_when_it_was_told() -> None:
    _state, entries = play([(0.0, free()), (10.0, held()), (70.0, held()), (200.0, held())])
    [start] = entries
    assert start.at == 10.0


def test_a_start_told_at_a_look_stands_before_the_entries_of_that_look() -> None:
    state, _ = play([(0.0, free()), (10.0, held()), (70.0, held())])
    _state, entries = follow(state, replace(held(), called=True, call_reason=None), 200.0)
    kinds = [e.kind for e in entries]
    assert Kind.VALVES_HELD in kinds
    assert Kind.CALL_ON in kinds
    assert next(e.at for e in entries if e.kind is Kind.VALVES_HELD) <= min(
        e.at for e in entries if e.kind is not Kind.VALVES_HELD
    )


def test_a_hold_seen_at_the_first_look_counts_from_that_look() -> None:
    _state, entries = play([(0.0, held()), (119.0, held())])
    assert entries == []
    _state, entries = play([(0.0, held()), (120.0, held())])
    assert [e.at for e in entries] == [0.0]


def test_a_told_hold_is_told_once() -> None:
    _state, entries = play([(0.0, held())] + [(60.0 * k, held()) for k in range(1, 20)])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD]


# --- the start and the end carry dates, figures, duration ---------------------------------------


def test_the_start_and_the_end_carry_the_cause_the_figures_and_the_duration() -> None:
    steps = [(0.0, free()), (10.0, held(total=30.0)), (200.0, held(total=35.0))]
    steps += [(400.0, held(total=40.0)), (500.0, free())]
    _state, entries = play(steps)
    start, end = entries
    assert (start.kind, start.at, start.cause) == (Kind.VALVES_HELD, 10.0, "too_closed")
    assert start.threshold == 50.0
    assert start.value in (30.0, 35.0)  # the sum when it was told, or when it began
    assert (end.kind, end.at, end.cause) == (Kind.VALVES_HELD_END, 500.0, "too_closed")
    assert end.duration == pytest.approx(490.0)
    assert end.threshold == 50.0
    assert end.value == 40.0  # the figures last seen in the hold


def test_the_end_is_at_once_not_after_a_wait() -> None:
    _state, entries = play([(0.0, held()), (130.0, held()), (131.0, free())])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert entries[1].at == 131.0


def test_a_hold_begun_again_after_its_end_is_told_anew() -> None:
    steps = [(0.0, held()), (130.0, held()), (140.0, free())]
    steps += [(200.0, held()), (330.0, held()), (400.0, free())]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [
        Kind.VALVES_HELD,
        Kind.VALVES_HELD_END,
        Kind.VALVES_HELD,
        Kind.VALVES_HELD_END,
    ]
    assert [e.at for e in entries] == [0.0, 140.0, 200.0, 400.0]


@pytest.mark.parametrize("cause", [ValvesCause.TOO_CLOSED, ValvesCause.NOT_KNOWN])
def test_both_causes_are_told_as_themselves(cause: ValvesCause) -> None:
    _state, entries = play([(0.0, held(cause)), (130.0, held(cause)), (140.0, free())])
    assert [e.cause for e in entries] == [cause.value, cause.value]


def test_figures_not_known_are_none_in_the_start_and_the_end() -> None:
    not_known = held(ValvesCause.NOT_KNOWN, total=None)
    _state, entries = play([(0.0, not_known), (130.0, not_known), (200.0, free())])
    start, end = entries
    assert (start.value, start.threshold) == (None, None)
    assert (end.value, end.threshold) == (None, None)
    assert end.duration == pytest.approx(200.0)


def test_a_sum_unknown_in_the_last_look_is_what_the_end_shows() -> None:
    """The end tells the figures as last seen; a sum that went unknown is none, not the old one."""
    steps = [(0.0, held(total=30.0)), (130.0, held(total=30.0))]
    steps += [(200.0, held(ValvesCause.TOO_CLOSED, total=None)), (210.0, free())]
    _state, entries = play(steps)
    assert entries[-1].kind is Kind.VALVES_HELD_END
    assert entries[-1].value is None


# --- a change of cause ---------------------------------------------------------------------


def test_a_change_of_cause_in_a_told_hold_is_one_more_start_after_two_minutes_no_end() -> None:
    """The hold stays one hold: once the new cause has stood for 120 s one more start is told,
    dated when the cause changed — and never an end between."""
    not_known = held(ValvesCause.NOT_KNOWN, total=None)
    steps = [(0.0, held()), (130.0, held()), (200.0, not_known), (319.0, not_known)]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD]  # 119 s of the new cause: not yet
    _state, entries = play([*steps, (320.0, not_known)])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD]
    first, second = entries
    assert (first.at, first.cause) == (0.0, "too_closed")
    assert (second.at, second.cause) == (200.0, "not_known")
    assert (second.value, second.threshold) == (None, None)


def test_the_one_end_tells_the_cause_last_told_and_how_long_from_the_first_start() -> None:
    not_known = held(ValvesCause.NOT_KNOWN, total=None)
    steps = [(0.0, held()), (130.0, held()), (200.0, not_known), (330.0, not_known)]
    _state, entries = play([*steps, (400.0, free())])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    end = entries[2]
    assert (end.at, end.cause) == (400.0, "not_known")
    assert end.duration == pytest.approx(400.0)  # from the first start, at 0


def test_a_change_of_cause_and_back_each_told_is_a_start_each_and_one_end() -> None:
    steps = [(0.0, held()), (130.0, held()), (140.0, held(ValvesCause.NOT_KNOWN))]
    steps += [(270.0, held(ValvesCause.NOT_KNOWN)), (280.0, held(ValvesCause.TOO_CLOSED))]
    steps += [(410.0, held(ValvesCause.TOO_CLOSED)), (500.0, free())]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [
        Kind.VALVES_HELD,
        Kind.VALVES_HELD,
        Kind.VALVES_HELD,
        Kind.VALVES_HELD_END,
    ]
    assert [e.at for e in entries] == [0.0, 140.0, 280.0, 500.0]
    assert [e.cause for e in entries] == ["too_closed", "not_known", "too_closed", "too_closed"]
    assert entries[3].duration == pytest.approx(500.0)


def test_a_cause_that_comes_back_before_it_was_told_tells_nothing() -> None:
    steps = [(0.0, held()), (130.0, held()), (140.0, held(ValvesCause.NOT_KNOWN))]
    steps += [(250.0, held(ValvesCause.NOT_KNOWN)), (255.0, held(ValvesCause.TOO_CLOSED))]
    steps += [(500.0, held(ValvesCause.TOO_CLOSED)), (600.0, free())]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert [e.cause for e in entries] == ["too_closed", "too_closed"]


def test_a_flicker_restarts_the_wait_from_the_latest_change() -> None:
    """Too closed, told; not known from 200, back at 250, not known again from 300: the wait is
    counted from 300, not from 200."""
    nk, tc = held(ValvesCause.NOT_KNOWN), held(ValvesCause.TOO_CLOSED)
    steps = [(0.0, tc), (130.0, tc), (200.0, nk), (250.0, tc), (300.0, nk), (320.0, nk)]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD]
    _state, entries = play([*steps, (419.0, nk)])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD]
    _state, entries = play([*steps, (420.0, nk)])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD]
    assert entries[1].at == 300.0


def test_a_cause_flickering_every_30_seconds_for_an_hour_tells_one_start_and_one_end() -> None:
    nk, tc = held(ValvesCause.NOT_KNOWN), held(ValvesCause.TOO_CLOSED)
    steps: list[tuple[float, Observed]] = [(0.0, tc), (130.0, tc)]
    steps += [(130.0 + 30.0 * k, nk if k % 2 else tc) for k in range(1, 121)]
    _state, entries = play([*steps, (4000.0, free())])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert entries[1].cause == "too_closed"
    assert entries[1].duration == pytest.approx(4000.0)


def test_a_cause_flickering_in_an_untold_hold_tells_one_start() -> None:
    nk, tc = held(ValvesCause.NOT_KNOWN), held(ValvesCause.TOO_CLOSED)
    steps = [(30.0 * k, nk if k % 2 else tc) for k in range(0, 121)]
    _state, entries = play([*steps, (4000.0, free())])
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert entries[0].at == 0.0


def test_a_change_of_cause_before_the_start_was_told_is_no_end() -> None:
    """The hold has stood without a break: one start, with the cause it has when told, and no end
    for a start never told."""
    steps = [(0.0, held(ValvesCause.TOO_CLOSED)), (60.0, held(ValvesCause.NOT_KNOWN))]
    steps += [(130.0, held(ValvesCause.NOT_KNOWN))]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD]
    assert entries[0].cause == "not_known"


def test_the_end_tells_the_last_told_cause_not_a_change_not_told_yet() -> None:
    steps = [(0.0, held(ValvesCause.NOT_KNOWN)), (130.0, held(ValvesCause.NOT_KNOWN))]
    steps += [(140.0, held(ValvesCause.TOO_CLOSED)), (300.0, free())]
    _state, entries = play(steps)
    assert entries[-1].kind is Kind.VALVES_HELD_END
    assert entries[-1].cause == "not_known"  # the change was not told yet: the last told
    assert entries[-1].duration == pytest.approx(300.0)


# --- W66 (S6): a room too small to heat alone waits for others ------------------------------------

HALF_HOUR = 1800.0
DAY_OF_CYCLES_S = 600.0


def small() -> Observed:
    """A look where the marks hold: no figures, as "together 0 %" beside an open relay would
    puzzle."""
    return held(ValvesCause.SMALL_ROOMS, total=None)


def test_a_small_rooms_wait_is_told_after_30_minutes_dated_when_it_began() -> None:
    """S6: not at 29:59, at 30:00 yes, with its cause and no figures; its end at once, with how
    long it held."""
    assert ValvesCause.SMALL_ROOMS.value == "small_rooms"
    steps = [(0.0, free()), (10.0, small()), (10.0 + HALF_HOUR - 1.0, small())]
    _state, entries = play(steps)
    assert entries == []
    _state, entries = play([*steps, (10.0 + HALF_HOUR, small()), (2000.0, free())])
    start, end = entries
    assert (start.kind, start.at, start.cause) == (Kind.VALVES_HELD, 10.0, "small_rooms")
    assert (start.value, start.threshold) == (None, None)
    assert (end.kind, end.at, end.cause) == (Kind.VALVES_HELD_END, 2000.0, "small_rooms")
    assert (end.value, end.threshold) == (None, None)
    assert end.duration == pytest.approx(1990.0)
    for entry in entries:
        assert entry_from_stored(entry_to_stored(entry)) == entry


def test_a_marked_relay_that_calls_in_cycles_for_a_day_tells_nothing() -> None:
    """S6: the reason for the 30 minutes: on for half of each ten-minute cycle. Too closed for the
    same time it is told."""
    for look, told in ((small(), False), (held(), True)):
        steps: list[tuple[float, Observed]] = []
        for cycle in range(144):
            start = cycle * DAY_OF_CYCLES_S
            steps += [(start + 30.0 * k, look) for k in range(10)]
            steps += [(start + 300.0 + 30.0 * k, free()) for k in range(10)]
        _state, entries = play(steps)
        assert bool(entries) is told


@pytest.mark.parametrize("first", [ValvesCause.TOO_CLOSED, ValvesCause.NOT_KNOWN])
def test_a_told_hold_that_becomes_a_small_rooms_wait_tells_it_after_30_minutes(first) -> None:
    """S6: one more start, dated from the change, and one end."""
    steps = [(0.0, held(first)), (120.0, held(first)), (200.0, small())]
    steps += [(200.0 + HALF_HOUR - 1.0, small())]
    _state, entries = play(steps)
    assert [e.cause for e in entries] == [first.value]
    _state, entries = play([*steps, (200.0 + HALF_HOUR, small()), (3000.0, free())])
    assert [(e.kind, e.at, e.cause) for e in entries] == [
        (Kind.VALVES_HELD, 0.0, first.value),
        (Kind.VALVES_HELD, 200.0, "small_rooms"),
        (Kind.VALVES_HELD_END, 3000.0, "small_rooms"),
    ]
    assert entries[1].value is None
    assert entries[2].duration == pytest.approx(3000.0)


@pytest.mark.parametrize("then", [ValvesCause.TOO_CLOSED, ValvesCause.NOT_KNOWN])
def test_a_told_small_rooms_wait_tells_another_cause_after_two_minutes(then) -> None:
    steps = [(0.0, small()), (HALF_HOUR, small()), (2000.0, held(then)), (2119.0, held(then))]
    _state, entries = play(steps)
    assert [e.cause for e in entries] == ["small_rooms"]
    _state, entries = play([*steps, (2120.0, held(then))])
    assert [(e.at, e.cause) for e in entries] == [(0.0, "small_rooms"), (2000.0, then.value)]


@pytest.mark.parametrize("then", [ValvesCause.TOO_CLOSED, ValvesCause.NOT_KNOWN])
def test_an_untold_small_rooms_wait_that_changes_counts_from_the_change(then) -> None:
    """S6: a bath alone for 20 minutes, then another cause: the 20 minutes are not that cause's. It
    is told after two minutes of its own, dated from the change."""
    steps = [(0.0, small()), (1190.0, small()), (1200.0, held(then)), (1319.0, held(then))]
    _state, entries = play(steps)
    assert entries == []
    _state, entries = play([*steps, (1320.0, held(then)), (1400.0, free())])
    start, end = entries
    assert (start.kind, start.at, start.cause) == (Kind.VALVES_HELD, 1200.0, then.value)
    assert (end.cause, end.duration) == (then.value, pytest.approx(200.0))


def test_an_untold_hold_that_becomes_a_small_rooms_wait_is_told_30_minutes_from_its_start() -> None:
    """S6: every other change before the telling as today: one hold, dated when it began."""
    steps = [(0.0, held()), (60.0, small()), (HALF_HOUR - 1.0, small())]
    _state, entries = play(steps)
    assert entries == []
    _state, entries = play([*steps, (HALF_HOUR, small())])
    assert [(e.at, e.cause) for e in entries] == [(0.0, "small_rooms")]


def test_a_small_rooms_wait_swinging_with_another_cause_each_minute() -> None:
    """Negative: neither cause stands long enough, for 29 minutes: nothing is told."""
    steps = [(60.0 * k, held() if k % 2 else small()) for k in range(30)]
    _state, entries = play(steps)
    assert entries == []


@pytest.mark.parametrize("total", [None, 0.0, 12.0])
def test_the_end_of_too_closed_keeps_its_figures_through_a_small_rooms_wait_untold(total) -> None:
    """Told as too closed at 35 %, then a small room waits for 20 minutes, too short to be told:
    the end tells too closed with 35 %, not with the small room's figures."""
    waiting = held(ValvesCause.SMALL_ROOMS, total=total)
    steps = [(0.0, held(total=30.0)), (200.0, held(total=35.0)), (300.0, waiting)]
    _state, entries = play([*steps, (1500.0, waiting), (1510.0, free())])
    assert [e.cause for e in entries] == ["too_closed", "too_closed"]
    assert (entries[1].kind, entries[1].value) == (Kind.VALVES_HELD_END, 35.0)
    assert entries[1].threshold == 50.0


def test_the_end_of_a_small_rooms_wait_keeps_its_own_through_too_closed_untold() -> None:
    """The other way round: a minute of too closed before the end lends it no figures."""
    steps = [(0.0, small()), (HALF_HOUR, small()), (2000.0, held(total=30.0))]
    _state, entries = play([*steps, (2060.0, free())])
    assert [(e.kind, e.cause, e.value) for e in entries] == [
        (Kind.VALVES_HELD, "small_rooms", None),
        (Kind.VALVES_HELD_END, "small_rooms", None),
    ]


def test_back_to_the_told_cause_its_figures_are_followed_again() -> None:
    """Too closed, a small room's wait, too closed again: the end tells the last sum of its own."""
    steps = [(0.0, held(total=30.0)), (200.0, held(total=35.0)), (300.0, small())]
    _state, entries = play([*steps, (400.0, held(total=45.0)), (410.0, free())])
    assert [(e.cause, e.value) for e in entries][-1] == ("too_closed", 45.0)


def test_once_the_new_cause_is_told_the_end_has_its_figures() -> None:
    steps = [(0.0, small()), (HALF_HOUR, small()), (2000.0, held(total=30.0))]
    steps += [(2120.0, held(total=32.0)), (2200.0, held(total=33.0)), (2300.0, free())]
    _state, entries = play(steps)
    assert [(e.kind, e.cause) for e in entries] == [
        (Kind.VALVES_HELD, "small_rooms"),
        (Kind.VALVES_HELD, "too_closed"),
        (Kind.VALVES_HELD_END, "too_closed"),
    ]
    assert entries[1].value in (30.0, 32.0)
    assert entries[2].value == 33.0


def test_between_the_two_older_causes_the_figures_are_followed_as_before() -> None:
    """Point 6 is for a small room's wait alone: what a look of the other cause shows is what the
    end tells, as it was."""
    not_known = held(ValvesCause.NOT_KNOWN, total=None)
    _state, entries = play([(0.0, held()), (130.0, held()), (200.0, not_known), (210.0, free())])
    assert [(e.cause, e.value) for e in entries] == [("too_closed", 30.0), ("too_closed", None)]


def test_a_look_not_known_does_not_restart_the_30_minutes() -> None:
    steps = [(0.0, small()), (900.0, unknown()), (HALF_HOUR, small())]
    _state, entries = play(steps)
    assert [(e.at, e.cause) for e in entries] == [(0.0, "small_rooms")]


def test_the_clock_set_back_in_a_small_rooms_wait_tells_nothing_from_the_future() -> None:
    steps = [(5000.0, small()), (6000.0, small()), (1000.0, small()), (2799.0, small())]
    _state, entries = play(steps)
    assert entries == []
    _state, entries = play([*steps, (2800.0, small())])
    assert [e.at for e in entries] == [1000.0]


def test_a_stop_in_a_small_rooms_wait_ends_it_only_where_it_was_told() -> None:
    state, _ = play([(0.0, small()), (HALF_HOUR - 1.0, small())])
    _state, entries = stopped(state, HALF_HOUR, Cause.RELOAD)
    assert [e.kind for e in entries] == [Kind.STOPPED]
    state, _ = play([(0.0, small()), (HALF_HOUR, small())])
    _state, entries = stopped(state, HALF_HOUR + 10.0, Cause.RELOAD)
    assert (entries[0].kind, entries[0].cause) == (Kind.VALVES_HELD_END, "small_rooms")


# --- not known -----------------------------------------------------------------------------


def test_a_look_that_does_not_tell_it_is_no_end_and_no_start() -> None:
    steps = [(0.0, held()), (130.0, held()), (200.0, unknown()), (260.0, unknown())]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD]


def test_a_told_hold_goes_on_through_a_look_not_known_and_ends_normally_after() -> None:
    steps = [(0.0, held()), (130.0, held()), (200.0, unknown()), (300.0, held()), (400.0, free())]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert entries[1].duration == pytest.approx(400.0)


def test_a_look_not_known_does_not_restart_the_wait_of_a_hold_not_yet_told() -> None:
    steps = [(0.0, held()), (60.0, unknown()), (125.0, held())]
    _state, entries = play(steps)
    assert [(e.kind, e.at) for e in entries] == [(Kind.VALVES_HELD, 0.0)]


def test_a_hold_is_not_told_from_looks_not_known() -> None:
    steps = [(0.0, unknown()), (130.0, unknown()), (300.0, unknown())]
    _state, entries = play(steps)
    assert entries == []


def test_not_known_before_the_hold_begins_the_wait_at_the_first_look_that_tells_it() -> None:
    steps = [(0.0, unknown()), (100.0, held()), (200.0, held())]
    _state, entries = play(steps)
    assert entries == []
    _state, entries = play([*steps, (220.0, held())])
    assert [e.at for e in entries] == [100.0]


def test_not_known_after_the_end_tells_nothing_more() -> None:
    steps = [(0.0, held()), (130.0, held()), (140.0, free()), (200.0, unknown())]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]


def test_an_unknown_look_keeps_the_state_of_the_hold_in_the_journal_state() -> None:
    state, _ = play([(0.0, held()), (130.0, held())])
    kept, entries = follow(state, unknown(), 200.0)
    assert [e for e in entries if e.kind in KINDS] == []
    assert kept.valves == state.valves
    assert kept.valve_starts == state.valve_starts


# --- an untold hold's end, control off -----------------------------------------------------------


def test_the_end_of_a_hold_never_told_is_no_entry() -> None:
    _state, entries = play([(0.0, held()), (100.0, held()), (110.0, free())])
    assert entries == []


def test_control_off_ends_a_told_hold_at_once_and_an_untold_one_silently() -> None:
    off = replace(FREE, controlling=False, called=None, call_reason="not_controlling", valves=None)
    steps = [(0.0, held()), (130.0, held()), (200.0, off)]
    _state, entries = play(steps)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert entries[1].at == 200.0
    _state, entries = play([(0.0, held()), (100.0, held()), (110.0, off)])
    assert entries == []


# --- the day's limit -----------------------------------------------------------------------


def test_24_holds_in_a_day_are_all_told() -> None:
    _state, entries, _now = swing(0.0, 24)
    assert sum(e.kind is Kind.VALVES_HELD for e in entries) == 24
    assert sum(e.kind is Kind.VALVES_HELD_END for e in entries) == 24


def test_the_25th_hold_in_a_day_is_not_told_nor_is_its_end() -> None:
    state, entries, now = swing(0.0, 25)
    assert sum(e.kind is Kind.VALVES_HELD for e in entries) == 24
    assert sum(e.kind is Kind.VALVES_HELD_END for e in entries) == 24
    assert now < DAY
    assert entries[-1].kind is Kind.VALVES_HELD_END
    assert state.valves.told is None


def test_a_muted_hold_stays_untold_through_a_change_of_cause() -> None:
    state, _entries, now = swing(0.0, 24)
    steps = [(now, held()), (now + 130.0, held()), (now + 200.0, held(ValvesCause.NOT_KNOWN))]
    steps += [(now + 400.0, held(ValvesCause.NOT_KNOWN)), (now + 500.0, free())]
    _state, entries = play(steps, state)
    assert entries == []


def test_the_24th_told_hold_changing_its_cause_tells_no_25th_start_and_the_end_still() -> None:
    """A change of cause counts toward the 24 a day: at the limit it is not told, the end is, with
    the cause last told and how long from the first start."""
    state, _entries, now = swing(0.0, 23)
    nk = held(ValvesCause.NOT_KNOWN)
    steps = [(now, held()), (now + 130.0, held()), (now + 200.0, nk), (now + 400.0, nk)]
    state, more = play([*steps, (now + 500.0, free())], state)
    assert [e.kind for e in more] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert more[1].cause == "too_closed"
    assert more[1].duration == pytest.approx(500.0)


def test_the_23rd_hold_changing_its_cause_takes_the_24th_start_and_the_next_change_none() -> None:
    state, _entries, now = swing(0.0, 22)
    nk, tc = held(ValvesCause.NOT_KNOWN), held(ValvesCause.TOO_CLOSED)
    steps = [(now, tc), (now + 130.0, tc), (now + 200.0, nk), (now + 330.0, nk)]
    steps += [(now + 340.0, tc), (now + 470.0, tc), (now + 500.0, free())]
    _state, more = play(steps, state)
    assert [e.kind for e in more] == [Kind.VALVES_HELD, Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert more[1].cause == "not_known"
    assert more[2].cause == "not_known"  # the change back was the 25th start: not told


def test_a_stop_after_a_told_change_ends_with_the_new_cause_and_the_day_counts_both() -> None:
    state, entries, now = swing(0.0, 22)
    nk = held(ValvesCause.NOT_KNOWN)
    state, more = play(
        [(now, held()), (now + 130.0, held()), (now + 200.0, nk), (now + 330.0, nk)], state
    )
    assert [e.kind for e in more] == [Kind.VALVES_HELD, Kind.VALVES_HELD]
    _state, stop = stopped(state, now + 400.0, Cause.RELOAD)
    end = next(e for e in stop if e.kind is Kind.VALVES_HELD_END)
    assert (end.cause, end.duration) == ("not_known", pytest.approx(400.0))
    # The journal after the restart reads 24 starts in the last day: a new hold is not told.
    kept = [*entries, *more, *stop]
    restored = [entry_from_stored(entry_to_stored(e)) for e in kept]
    starts = valve_starts([e for e in restored if e is not None], now + 500.0)
    assert len(starts) == 24
    _state, later = play(
        [(now + 500.0, held()), (now + 640.0, held())], JournalState(valve_starts=starts)
    )
    assert later == []


def test_a_stop_before_the_change_was_told_ends_with_the_cause_told() -> None:
    state, _ = play([(0.0, held()), (130.0, held()), (200.0, held(ValvesCause.NOT_KNOWN))])
    _state, stop = stopped(state, 250.0, Cause.RELOAD)
    end = next(e for e in stop if e.kind is Kind.VALVES_HELD_END)
    assert (end.cause, end.duration) == ("too_closed", pytest.approx(250.0))


def test_the_day_slides_so_a_hold_after_the_first_start_leaves_the_day_is_told() -> None:
    state, entries, now = swing(0.0, 24)
    assert len(entries) == 48
    # The 25th, inside the day: not told.
    state, more = play([(now, held()), (now + 130.0, held()), (now + 131.0, free())], state)
    assert more == []
    # Just after the first start (at 0) is more than a day old: one slot is free.
    later = DAY + 10.0
    state, more = play([(later, held()), (later + 130.0, held()), (later + 131.0, free())], state)
    assert [e.kind for e in more] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    assert more[0].at == later


def test_the_day_slides_only_as_far_as_the_starts_leave_it() -> None:
    """24 starts an hour apart: at DAY + 100 only the first has left the day, so one slot is
    free; the next opens an hour later."""
    state = JournalState(valve_starts=tuple(3600.0 * k for k in range(24)))
    now = DAY + 100.0
    state, more = play([(now, held()), (now + 130.0, held()), (now + 131.0, free())], state)
    assert [e.kind for e in more] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]
    again = now + 200.0
    state, more = play([(again, held()), (again + 130.0, held()), (again + 131.0, free())], state)
    assert more == []
    opened = DAY + 3600.0 + 10.0
    steps = [(opened, held()), (opened + 130.0, held()), (opened + 131.0, free())]
    _state, more = play(steps, state)
    assert [e.kind for e in more] == [Kind.VALVES_HELD, Kind.VALVES_HELD_END]


def test_the_limit_holds_across_a_restart_from_the_stored_entries() -> None:
    _state, entries, now = swing(0.0, 24)
    stored = [entry_from_stored(entry_to_stored(e)) for e in entries]
    restored = [e for e in stored if e is not None]
    starts = valve_starts(restored, now)
    assert len(starts) == 24
    state = JournalState(valve_starts=starts)
    _state, more = play([(now, held()), (now + 130.0, held()), (now + 131.0, free())], state)
    assert more == []


def test_a_restart_with_no_stored_starts_would_tell_again() -> None:
    """The guard of the test above: a state with no starts does tell, so what
    ``valve_starts`` reads back is what holds the limit."""
    _state, entries, now = swing(0.0, 24)
    steps = [(now, held()), (now + 130.0, held())]
    _state, more = play(steps, JournalState())
    assert len(more) == 1
    _state, more = play(steps, JournalState(valve_starts=valve_starts(entries, now)))
    assert more == []


def test_valve_starts_reads_only_starts_of_the_last_day() -> None:
    entries = [
        Entry(100.0, Kind.VALVES_HELD, cause="too_closed"),
        Entry(150.0, Kind.VALVES_HELD_END, cause="too_closed", duration=50.0),
        Entry(DAY + 50.0, Kind.VALVES_HELD, cause="not_known"),
        Entry(DAY + 60.0, Kind.CALL_ON),
        Entry(DAY + 5000.0, Kind.VALVES_HELD, cause="not_known"),  # later than now: clock set back
    ]
    assert valve_starts(entries, DAY + 100.0) == (DAY + 50.0,)
    assert valve_starts([], 0.0) == ()


def test_a_swinging_house_tells_at_most_24_starts_in_any_day_over_three_days() -> None:
    state = JournalState()
    told: list[float] = []
    now = 0.0
    while now < 3 * DAY:
        state, entries = play([(now, held()), (now + 125.0, held()), (now + 126.0, free())], state)
        told += [e.at for e in entries if e.kind is Kind.VALVES_HELD]
        now += 200.0
    assert told
    for first in told:
        assert sum(first <= t < first + DAY for t in told) <= VALVES_PAIRS_PER_DAY
    # It does not stop for good: each day has its 24.
    assert len(told) >= 2 * VALVES_PAIRS_PER_DAY


def test_a_swinging_house_does_not_push_the_other_entries_out_of_the_journal() -> None:
    """14 days of holds are 48 entries a day at most: well under the journal's 2,000."""
    assert JOURNAL_DAYS * 2 * VALVES_PAIRS_PER_DAY < JOURNAL_MAX


# --- the wall clock set back ---------------------------------------------------------------


def test_the_clock_set_back_in_a_told_hold_never_gives_a_negative_duration() -> None:
    steps = [(1000.0, held()), (1130.0, held()), (500.0, free())]
    _state, entries = play(steps)
    end = entries[-1]
    assert end.kind is Kind.VALVES_HELD_END
    assert end.duration is not None
    assert end.duration >= 0.0


def test_the_clock_set_back_in_an_untold_hold_tells_no_start_from_the_future() -> None:
    steps = [(1000.0, held()), (1100.0, held()), (300.0, held()), (350.0, held())]
    _state, entries = play(steps)
    assert entries == []
    _state, entries = play([*steps, (430.0, held())])
    assert all(e.at <= 430.0 for e in entries)
    assert [e.kind for e in entries] == [Kind.VALVES_HELD]


# --- the stop ------------------------------------------------------------------------------


def test_a_stop_in_a_told_hold_ends_it_before_the_stopped_entry() -> None:
    state, _ = play([(0.0, held()), (130.0, held())])
    _state, entries = stopped(state, 300.0, Cause.RELOAD)
    kinds = [e.kind for e in entries]
    assert kinds.index(Kind.VALVES_HELD_END) < kinds.index(Kind.STOPPED)
    end = next(e for e in entries if e.kind is Kind.VALVES_HELD_END)
    assert (end.at, end.cause, end.duration) == (300.0, "too_closed", pytest.approx(300.0))
    assert entries[-1].kind is Kind.STOPPED


def test_a_stop_in_an_untold_hold_has_no_end_entry() -> None:
    state, _ = play([(0.0, held()), (100.0, held())])
    _state, entries = stopped(state, 110.0, Cause.RELOAD)
    assert [e.kind for e in entries] == [Kind.STOPPED]


def test_a_stop_with_no_hold_has_no_end_entry() -> None:
    state, _ = play([(0.0, free()), (100.0, free())])
    _state, entries = stopped(state, 110.0, Cause.HOME_ASSISTANT)
    assert [e.kind for e in entries] == [Kind.STOPPED]


def test_a_second_stop_adds_no_second_end() -> None:
    state, _ = play([(0.0, held()), (130.0, held())])
    state, first = stopped(state, 300.0, Cause.RELOAD)
    _state, second = stopped(state, 310.0, Cause.RELOAD)
    assert second == ()
    assert sum(e.kind is Kind.VALVES_HELD_END for e in first) == 1


# --- the store -----------------------------------------------------------------------------


def test_the_entries_survive_the_store() -> None:
    steps = [(0.0, held(total=32.5)), (130.0, held(total=32.5)), (400.0, free())]
    _state, entries = play(steps)
    for entry in entries:
        stored = entry_to_stored(entry)
        assert stored["kind"] in {"valves_held", "valves_held_end"}
        assert stored["cause"] == "too_closed"
        assert entry_from_stored(stored) == entry
    assert entry_to_stored(entries[0])["value"] == 32.5
    assert entry_to_stored(entries[0])["threshold"] == 50.0
    assert entry_to_stored(entries[1])["duration"] == 400


def test_an_entry_with_no_figures_survives_the_store() -> None:
    entry = Entry(5.0, Kind.VALVES_HELD, cause="not_known")
    stored = entry_to_stored(entry)
    assert "value" not in stored
    assert "threshold" not in stored
    assert entry_from_stored(stored) == entry


def test_an_unknown_cause_is_read_without_a_crash() -> None:
    entry = entry_from_stored({"at": 1.0, "kind": "valves_held", "cause": "from_the_future"})
    assert entry is None or entry.kind is Kind.VALVES_HELD


@pytest.mark.parametrize("cause", [5, 1.5, True, ["too_closed"], {"a": 1}], ids=str)
def test_a_cause_of_the_wrong_type_never_crashes(cause: object) -> None:
    for kind in ("valves_held", "valves_held_end"):
        entry = entry_from_stored({"at": 1.0, "kind": kind, "cause": cause})
        assert entry is None or entry.cause is None or isinstance(entry.cause, str)


@pytest.mark.parametrize(
    "value",
    ["30", math.nan, math.inf, -math.inf, True, False, [30], {"a": 1}],
    ids=["text", "nan", "inf", "-inf", "true", "false", "list", "dict"],
)
@pytest.mark.parametrize("key", ["value", "threshold", "duration"])
def test_figures_of_the_wrong_type_or_not_finite_are_never_kept(key: str, value: object) -> None:
    for kind in ("valves_held", "valves_held_end"):
        entry = entry_from_stored({"at": 1.0, "kind": kind, "cause": "too_closed", key: value})
        if entry is not None:
            got = {"value": entry.value, "threshold": entry.threshold, "duration": entry.duration}
            assert got[key] is None


@pytest.mark.parametrize("at", ["now", None, math.nan, True, -math.inf])
def test_an_entry_with_a_wrong_time_is_left_out(at: object) -> None:
    assert entry_from_stored({"at": at, "kind": "valves_held", "cause": "too_closed"}) is None


def test_entries_from_before_w61_are_read_as_they_were() -> None:
    old = [
        {"at": 1.0, "kind": "cutoff_start", "value": 25.0, "threshold": 20.0},
        {"at": 2.0, "kind": "call_on", "reasons": ["demand"]},
        {"at": 3.0, "kind": "stopped", "cause": "reload"},
    ]
    read = [entry_from_stored(raw) for raw in old]
    entries = [e for e in read if e is not None]
    assert [e.kind for e in entries] == [Kind.CUTOFF_START, Kind.CALL_ON, Kind.STOPPED]
    # A journal from before W61 holds no starts: nothing told in the last day.
    assert valve_starts(entries, 100.0) == ()


def test_the_stored_kinds_are_the_names_the_page_reads() -> None:
    assert Kind.VALVES_HELD.value == "valves_held"
    assert Kind.VALVES_HELD_END.value == "valves_held_end"
    assert ValvesCause.TOO_CLOSED.value == "too_closed"
    assert ValvesCause.NOT_KNOWN.value == "not_known"


# --- the journal's limits ------------------------------------------------------------------


def test_the_valve_entries_are_pruned_by_days_like_any_other() -> None:
    now = 20.0 * DAY
    old = Entry(now - (JOURNAL_DAYS + 1) * DAY, Kind.VALVES_HELD, cause="too_closed")
    old_end = replace(old, at=old.at + 60.0, kind=Kind.VALVES_HELD_END, duration=60.0)
    new = Entry(now - DAY, Kind.VALVES_HELD, cause="too_closed")
    assert prune([old, old_end, new], now) == [new]


def test_the_valve_entries_are_pruned_by_count_keeping_the_newest() -> None:
    now = 10.0 * DAY
    entries = [Entry(now - 5000.0 + k, Kind.CALL_ON) for k in range(JOURNAL_MAX)]
    entries += [Entry(now - 100.0 + k, Kind.VALVES_HELD, cause="too_closed") for k in range(5)]
    kept = prune(entries, now)
    assert len(kept) == JOURNAL_MAX
    assert [e.kind for e in kept[-5:]] == [Kind.VALVES_HELD] * 5
