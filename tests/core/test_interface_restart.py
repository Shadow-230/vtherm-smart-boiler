"""A restart of the boiler's interface (I22.19, the owner's decision of 2026-12-08): what makes a
new restart, the wait for control's commands, the journal's entry, the stop it made, and the
moments kept for the analyses — with their wrong, missing and mixed-up inputs."""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.hand_back import RestartKind, restart_seen
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.interface_restart import (
    AFTER_S,
    BEFORE_S,
    KEPT_MAX,
    QUIET_S,
    WAITING_MAX,
    Restarted,
    RestartWatch,
    commands_sent,
    kept,
    let_go,
    made_the_stop,
    moments_from_stored,
    shown,
    waiting_for_commands,
)
from custom_components.vtherm_smart_boiler.core.journal import (
    Kind,
    entry_from_stored,
    entry_to_stored,
    interface_restarted,
)

T = 1_000_000.0
MIN = 60.0
DAY = 86400.0


def test_the_windows_are_the_plugins_provisional_choice() -> None:
    """Pinned: a change of these is a decision (K4)."""
    assert (QUIET_S, BEFORE_S, AFTER_S) == (10 * MIN, 5 * MIN, MIN)
    assert (KEPT_MAX, WAITING_MAX) == (200, 10)


# --- a new restart -----------------------------------------------------------------------------


def test_the_first_restart_shown_is_new_and_starts_the_quiet() -> None:
    watch, new = shown(RestartWatch(), T)
    assert new
    assert watch == RestartWatch(last=T)


def test_a_change_within_the_quiet_is_the_same_restart() -> None:
    """A counter that goes back right after its rise (an old value sent again), or a second jump
    within ten minutes: the same restart — no second entry."""
    watch, _ = shown(RestartWatch(), T)
    watch, new = shown(watch, T + 5)
    assert not new
    watch, new = shown(watch, T + QUIET_S - 1)
    assert not new
    assert watch.last == T + QUIET_S - 1  # the quiet counts from the last change


def test_an_indicator_changing_all_the_time_is_one_restart() -> None:
    """A sensor picked by mistake — a message counter that changes every few seconds — is one
    restart while it keeps changing, not an entry each time."""
    watch, new = shown(RestartWatch(), T)
    news = [new]
    for k in range(1, 500):
        watch, new = shown(watch, T + 7 * k)
        news.append(new)
    assert news.count(True) == 1


def test_a_restart_after_the_quiet_is_new() -> None:
    watch, _ = shown(RestartWatch(), T)
    _, new = shown(watch, T + QUIET_S)
    assert new


def test_a_clock_set_back_is_a_new_restart() -> None:
    """A moment before the last one: the wall clock set back — it cannot be told, so it counts."""
    watch, _ = shown(RestartWatch(), T)
    watch, new = shown(watch, T - 3600)
    assert new
    assert watch.last == T - 3600


@pytest.mark.parametrize(
    ("before", "after", "kind", "restart"),
    [
        (3.0, 4.0, RestartKind.COUNTER, True),  # one more restart
        (3.0, 6.0, RestartKind.COUNTER, True),  # jumping by more than one: still one change
        (6.0, 3.0, RestartKind.COUNTER, True),  # going back: the counter's reset
        (3.0, 3.0, RestartKind.COUNTER, False),  # the same value sent again
        (5000.0, 12.0, RestartKind.UPTIME, True),  # counting again from its start
        (12.0, 5000.0, RestartKind.UPTIME, False),  # counting on
        (None, 4.0, RestartKind.COUNTER, False),  # back from unavailable: nothing to compare
        (3.0, None, RestartKind.COUNTER, False),  # unavailable, unknown, not a number
    ],
)
def test_what_shows_a_restart_is_controls_own_rule(
    before: float | None, after: float | None, kind: RestartKind, restart: bool
) -> None:
    """The journal and the analyses take control's own rule (Q3.7), so the journal says what
    control saw: a jump by more than one is one restart; a counter going back is its reset."""
    assert restart_seen(before, after, kind) is restart


# --- the wait for control's commands ------------------------------------------------------------


def test_a_restart_waits_for_controls_next_write() -> None:
    """While control holds the boiler: journaled once its commands went out again, with the
    seconds since the restart was shown."""
    watch, over = waiting_for_commands(RestartWatch(last=T), T)
    assert over == ()
    assert watch.waiting == (T,)
    watch, done = commands_sent(watch, T + 27.5)
    assert done == (Restarted(T, 27.5),)
    assert watch.waiting == ()
    assert watch.last == T  # the quiet goes on


def test_two_restarts_before_the_commands_each_get_their_wait() -> None:
    watch, _ = waiting_for_commands(RestartWatch(), T)
    watch, _ = waiting_for_commands(watch, T + 900)
    _, done = commands_sent(watch, T + 930)
    assert done == (Restarted(T, 930.0), Restarted(T + 900, 30.0))


def test_a_write_with_nothing_waiting_journals_nothing() -> None:
    watch = RestartWatch(last=T)
    assert commands_sent(watch, T + 30) == (watch, ())
    assert let_go(watch) == (watch, ())


def test_a_write_before_the_restart_by_the_clock_waits_zero() -> None:
    """A clock set back between the two: never a negative wait."""
    watch, _ = waiting_for_commands(RestartWatch(), T)
    _, done = commands_sent(watch, T - 100)
    assert done == (Restarted(T, 0.0),)


def test_control_letting_go_journals_the_waiting_without_a_duration() -> None:
    """Control handed back, was switched off or stopped before writing again: no duration."""
    watch, _ = waiting_for_commands(RestartWatch(last=T), T)
    watch, done = let_go(watch)
    assert done == (Restarted(T, None),)
    assert watch == RestartWatch(last=T)


def test_the_waiting_are_bounded() -> None:
    """Writes failing for hours while the interface keeps restarting: at most ``WAITING_MAX``
    wait; the oldest beyond is journaled at once, without a duration."""
    watch = RestartWatch()
    spilled: list[Restarted] = []
    for k in range(WAITING_MAX + 3):
        watch, over = waiting_for_commands(watch, T + k * QUIET_S)
        spilled += over
    assert len(watch.waiting) == WAITING_MAX
    assert spilled == [Restarted(T + k * QUIET_S, None) for k in range(3)]
    assert watch.waiting[0] == T + 3 * QUIET_S


# --- the journal's entry -----------------------------------------------------------------------


def test_the_journal_entry_says_when_and_how_long() -> None:
    entry = interface_restarted(T, 27.4)
    assert (entry.at, entry.kind, entry.duration) == (T, Kind.INTERFACE_RESTART, 27.4)
    stored = entry_to_stored(entry)
    assert stored == {"at": T, "kind": "interface_restart", "duration": 27}
    assert entry_from_stored(stored) == interface_restarted(T, 27.0)


def test_the_journal_entry_while_not_controlling_has_no_duration() -> None:
    entry = interface_restarted(T, None)
    stored = entry_to_stored(entry)
    assert stored == {"at": T, "kind": "interface_restart"}
    read = entry_from_stored(stored)
    assert read is not None
    assert read.duration is None


@pytest.mark.parametrize("duration", [-5.0, math.nan, math.inf])
def test_a_wrong_duration_is_kept_out(duration: float) -> None:
    """Negative (a clock set back), NaN or infinite: no duration, never a wrong one."""
    entry = interface_restarted(T, duration)
    assert entry.duration in (None, 0.0)
    assert entry.duration == (0.0 if duration < 0 else None)


@pytest.mark.parametrize(
    "raw",
    [
        {"at": T, "kind": "interface_restart", "duration": "27"},
        {"at": "now", "kind": "interface_restart"},
        {"kind": "interface_restart"},
        {"at": T, "kind": "interface_restarted"},
    ],
)
def test_a_stored_entry_that_cannot_be_read_is_left_out(raw: dict[str, object]) -> None:
    assert entry_from_stored(raw) is None


# --- the stop it made --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("off", "made"),
    [
        (T, True),  # the flame out as the indicator showed it
        (T - BEFORE_S, True),  # out while the device went down, started and came back
        (T - BEFORE_S - 1, False),  # out earlier: something else ended the burn
        (T + AFTER_S, True),  # the boiler noticing the lost commands, the flame reported late
        (T + AFTER_S + 1, False),  # out later: not the restart's
    ],
)
def test_the_stop_a_restart_made(off: float, made: bool) -> None:
    assert made_the_stop((T,), off) is made


def test_no_restart_made_no_stop() -> None:
    assert not made_the_stop((), T)
    assert not made_the_stop((math.nan,), T)
    assert made_the_stop((T - DAY, T + 30), T)  # any of them


# --- kept for the analyses ---------------------------------------------------------------------


def test_the_moments_are_kept_as_long_as_the_history_and_bounded() -> None:
    floor, now = T - 8 * DAY, T
    moments = [floor - 1, floor, T - 10, T - 10, T + 5, math.nan, math.inf, T - 20]
    assert kept(moments, floor, now) == [floor, T - 20, T - 10]
    many = [T - k for k in range(KEPT_MAX + 50)]
    found = kept(many, floor, now)
    assert len(found) == KEPT_MAX
    assert found[-1] == T  # the newest kept
    assert found[0] == T - (KEPT_MAX - 1)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ([T - 10, T - 20], [T - 20, T - 10]),
        ([], []),
        ([T - 10, "x", None, True, [T], {"at": T}, math.nan, T + 99], [T - 10]),
        ([T - 9 * DAY, T - 30], [T - 30]),  # older than the history: gone
    ],
)
def test_the_moments_as_stored(raw: object, expected: list[float]) -> None:
    assert moments_from_stored(raw, T - 8 * DAY, T) == expected


@pytest.mark.parametrize("raw", [None, "T", 12.0, {"at": T}, True])
def test_moments_not_stored_as_a_list_are_not_kept(raw: object) -> None:
    """Not a list — missing, damaged, of another shape: ``None``, the other copy is read."""
    assert moments_from_stored(raw, T - 8 * DAY, T) is None


def test_the_history_carries_the_restarts_through_its_copy_its_cut_and_its_backfill() -> None:
    """The analysis reads them from its copy of the history (the day summaries' starts too)."""
    history = History(interface_restarts=(T - 2 * DAY, T - DAY, T))
    assert history.copy_window(T - 1.5 * DAY, T).interface_restarts == (T - DAY, T)
    older = History(interface_restarts=(T - 3 * DAY, T - DAY))
    history.prepend(older)
    assert history.interface_restarts == (T - 3 * DAY, T - 2 * DAY, T - DAY, T)
    history.drop_before(T - DAY)
    assert history.interface_restarts == (T - DAY, T)
    assert History().copy_window(0.0, T).interface_restarts == ()
