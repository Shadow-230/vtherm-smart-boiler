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
    COUNT_QUIET_S,
    KEPT_MAX,
    QUIET_S,
    WAITING_MAX,
    RestartCount,
    Restarted,
    RestartTotals,
    RestartWatch,
    commands_sent,
    count_for,
    count_from_stored,
    count_restart,
    count_to_stored,
    kept,
    let_go,
    made_the_stop,
    moments_from_stored,
    shown,
    tidy_count,
    totals,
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


# --- W29: the count of the interface's restarts (the user's, on the page) ----------------------

ENTITY = "sensor.gateway_reboot_count"
OTHER = "sensor.other_counter"


def fresh(since: float = T - 2 * DAY, entity: str = ENTITY) -> RestartCount:
    return RestartCount(entity=entity, since=since)


def folded(changes: list[float], count: RestartCount | None = None) -> RestartCount:
    """The count after each change in ``changes`` was shown, in order, as control reports them."""
    count = fresh() if count is None else count
    for at in changes:
        count = count_restart(count, at)
    return count


def test_the_count_has_its_own_quiet_and_the_journals_stays() -> None:
    """Pinned: a change of these is a decision (K4). The count's quiet is the journal's length,
    but it is its own: it counts from the last restart counted, not from the last change."""
    assert COUNT_QUIET_S == 10 * MIN
    assert QUIET_S == 10 * MIN
    assert KEPT_MAX == 200  # nothing of what was there changed


def test_a_change_every_six_minutes_for_three_hours_is_sixteen_counted_and_one_in_the_journal() -> (
    None
):
    """The plan's case: 31 changes in 3 hours. The journal's quiet slides with each change, so
    the gateway restarting all day is one entry there; the count's quiet runs from the last
    restart counted, so every second change counts: 16. The last restart is the 31st."""
    changes = [T + k * 6 * MIN for k in range(31)]
    watch = RestartWatch()
    new_for_the_journal = 0
    for at in changes:
        watch, new = shown(watch, at)
        new_for_the_journal += new
    assert new_for_the_journal == 1  # the journal and the breaks: one restart
    count = folded(changes, fresh(since=T - DAY))
    assert len(count.moments) == 16
    assert count.moments[:3] == (T, T + 12 * MIN, T + 24 * MIN)
    assert count.moments[-1] == T + 180 * MIN
    assert count.last == changes[-1] == T + 180 * MIN  # the latest change, counted or not
    assert totals(count, T + 180 * MIN) == RestartTotals(
        last_24h=16, last_7d=16, more=False, last=T + 180 * MIN, since=T - DAY
    )


@pytest.mark.parametrize(
    ("gap", "counted"),
    [
        (0.0, 1),  # the same moment again
        (1.0, 1),
        (9 * MIN + 59, 1),
        (10 * MIN, 2),
        (10 * MIN + 1, 2),
        (DAY, 2),
    ],
)
def test_a_second_change_counts_once_ten_minutes_have_passed_since_the_last_counted(
    gap: float, counted: int
) -> None:
    count = folded([T, T + gap])
    assert len(count.moments) == counted
    assert count.last == T + gap  # the latest change, counted or not


def test_the_quiet_runs_from_the_last_counted_change_not_from_the_last_change() -> None:
    """Changes at 0, 9 min 59 s and 19 min 58 s: the second is inside the quiet of the first;
    the third is more than ten minutes after the first, though under ten after the second."""
    count = folded([T, T + 9 * MIN + 59, T + 19 * MIN + 58])
    assert count.moments == (T, T + 19 * MIN + 58)
    assert count.last == T + 19 * MIN + 58


def test_the_first_change_is_always_counted() -> None:
    count = folded([T])
    assert count.moments == (T,)
    assert count.last == T
    assert (count.entity, count.since) == (ENTITY, T - 2 * DAY)


def test_counting_changes_nothing_it_was_given() -> None:
    """A frozen value: the count before a change is the count before."""
    before = fresh()
    after = count_restart(before, T)
    assert before.moments == ()
    assert before.last is None
    assert after is not before


def test_a_count_with_no_restart_is_nought_with_no_last_restart() -> None:
    assert totals(fresh(), T) == RestartTotals(
        last_24h=0, last_7d=0, more=False, last=None, since=T - 2 * DAY
    )


def test_a_restart_now_is_in_both_windows() -> None:
    count = folded([T])
    assert totals(count, T) == RestartTotals(
        last_24h=1, last_7d=1, more=False, last=T, since=T - 2 * DAY
    )


def test_the_windows_end_now_and_take_in_a_moment_exactly_24_hours_or_7_days_old() -> None:
    """In: exactly 24 h and 7 days old. Out: a second older. A moment later than now is in
    neither: the windows end now."""
    now = T
    count = RestartCount(
        entity=ENTITY,
        since=now - 9 * DAY,
        moments=(
            now - 7 * DAY - 1,  # out of both
            now - 7 * DAY,  # in the 7 days, exactly
            now - DAY - 1,  # out of the 24 hours, in the 7 days
            now - DAY,  # in the 24 hours, exactly
            now - 10,
        ),
        last=now - 10,
    )
    found = totals(count, now)
    assert (found.last_24h, found.last_7d) == (2, 4)
    later = RestartCount(entity=ENTITY, since=now - DAY, moments=(now + 60,), last=now + 60)
    assert (totals(later, now).last_24h, totals(later, now).last_7d) == (0, 0)


@pytest.mark.parametrize(
    ("moments", "last_7d", "more"),
    [(199, 199, False), (200, 200, True)],
)
def test_two_hundred_inside_the_seven_days_read_as_two_hundred_or_more(
    moments: int, last_7d: int, more: bool
) -> None:
    count = folded([T - (moments - k) * COUNT_QUIET_S for k in range(moments)])
    assert len(count.moments) == moments
    found = totals(tidy_count(count, T), T)
    assert (found.last_7d, found.more) == (last_7d, more)


def test_the_oldest_of_two_hundred_and_one_is_dropped_and_the_rest_read_as_more() -> None:
    count = folded([T - (201 - k) * COUNT_QUIET_S for k in range(201)])
    kept_count = tidy_count(count, T)
    assert len(kept_count.moments) == KEPT_MAX
    assert kept_count.moments[-1] == T - COUNT_QUIET_S
    assert kept_count.moments[0] == T - 200 * COUNT_QUIET_S  # the first, T - 201 ..., is gone
    found = totals(kept_count, T)
    assert found.more
    assert found.last_7d == KEPT_MAX
    assert found.last_24h == 144  # one in ten minutes, the most a day can hold


def test_two_hundred_kept_but_one_of_them_older_than_seven_days_is_not_more() -> None:
    """The 200 kept reach back past the 7 days (they are kept 8 days): only 199 lie inside the
    window, so it is not "200 or more"."""
    old = [T - 7 * DAY - 1] + [T - 7 * DAY + k * COUNT_QUIET_S for k in range(199)]
    count = RestartCount(entity=ENTITY, since=T - 9 * DAY, moments=tuple(old), last=old[-1])
    found = totals(count, T)
    assert (found.last_7d, found.more) == (199, False)
    inside = [T - 7 * DAY + k * COUNT_QUIET_S for k in range(200)]
    full = RestartCount(entity=ENTITY, since=T - 9 * DAY, moments=tuple(inside), last=inside[-1])
    found = totals(full, T)
    assert (found.last_7d, found.more) == (200, True)


def test_tidy_keeps_eight_days_and_drops_what_is_older() -> None:
    count = RestartCount(
        entity=ENTITY,
        since=T - 12 * DAY,
        moments=(T - 8 * DAY - 1, T - 8 * DAY + 1, T - DAY),
        last=T - DAY,
    )
    tidy = tidy_count(count, T)
    assert tidy.moments == (T - 8 * DAY + 1, T - DAY)
    assert (tidy.entity, tidy.since, tidy.last) == (ENTITY, T - 12 * DAY, T - DAY)


def test_tidy_puts_the_moments_in_order_once_each_and_leaves_out_what_is_no_moment() -> None:
    count = RestartCount(
        entity=ENTITY,
        since=T - DAY,
        moments=(T - 10, T - 30, T - 30, math.nan, math.inf, T - 20),
        last=T - 10,
    )
    assert tidy_count(count, T).moments == (T - 30, T - 20, T - 10)


def test_the_clock_set_back_drops_what_is_later_than_now_and_the_next_change_counts_afresh() -> (
    None
):
    """The plan's case: the clock set back an hour, a restart counted later than the new now.
    That moment and a last restart later than now are dropped; "since" later than now becomes
    now; the next change is counted by the same rule — against the moments that are left."""
    before = RestartCount(
        entity=ENTITY,
        since=T - DAY,
        moments=(T - 7200, T - 60),
        last=T - 60,
    )
    now = T - 3600
    tidy = tidy_count(before, now)
    assert tidy.moments == (T - 7200,)
    assert tidy.last is None
    assert tidy.since == T - DAY
    after = count_restart(tidy, now + 5)
    assert after.moments == (T - 7200, now + 5)  # an hour after the last one left: counted
    assert after.last == now + 5
    soon = count_restart(after, now + 5 + 9 * MIN)
    assert soon.moments == after.moments  # inside the quiet: not counted again


def test_the_clock_set_back_before_the_start_makes_the_start_now() -> None:
    early = RestartCount(entity=ENTITY, since=T + 500, moments=(T + 600,), last=T + 600)
    tidy = tidy_count(early, T)
    assert tidy.since == T
    assert tidy.moments == ()
    assert tidy.last is None


def test_a_last_restart_later_than_now_is_none_after_tidy() -> None:
    for last in (math.inf, T + 1):
        count = RestartCount(entity=ENTITY, since=T - DAY, moments=(), last=last)
        assert tidy_count(count, T).last is None, last


@pytest.mark.parametrize("at", [math.nan, math.inf])
def test_a_change_that_is_no_moment_is_never_counted(at: float) -> None:
    """NaN and infinity cannot be a moment: the moments stay finite and the totals whole."""
    count = folded([T], fresh())
    after = tidy_count(count_restart(count, at), T + 1)
    assert all(math.isfinite(moment) for moment in after.moments)
    found = totals(after, T + 1)
    assert (found.last_24h, found.last_7d) == (1, 1)


# the same indicator or another


def test_the_same_indicator_keeps_its_count() -> None:
    count = folded([T - 3600, T - 60])
    assert count_for(count, ENTITY, T) == count


def test_another_indicator_begins_a_count_anew_from_now() -> None:
    count = folded([T - 3600, T - 60])
    assert count_for(count, OTHER, T) == RestartCount(entity=OTHER, since=T)


def test_the_first_indicator_begins_a_count_from_now() -> None:
    assert count_for(None, ENTITY, T) == RestartCount(entity=ENTITY, since=T)


@pytest.mark.parametrize("entity", [None, ""])
def test_no_indicator_is_no_count(entity: str | None) -> None:
    """The indicator taken away: the count is emptied, none is kept."""
    assert count_for(folded([T - 60]), entity, T) is None
    assert count_for(None, entity, T) is None


# stored


def test_the_count_is_stored_as_four_plain_values() -> None:
    count = folded([T - 3600, T - 60], fresh(since=T - DAY))
    stored = count_to_stored(count)
    assert stored == {
        "entity": ENTITY,
        "since": T - DAY,
        "moments": [T - 3600, T - 60],
        "last": T - 60,
    }
    assert stored is not None
    assert isinstance(stored["moments"], list)  # a store keeps a list
    assert count_to_stored(None) is None
    empty = count_to_stored(fresh())  # a count with no restart
    assert empty == {"entity": ENTITY, "since": T - 2 * DAY, "moments": [], "last": None}


def test_a_stored_count_reads_back_as_it_was_written() -> None:
    count = folded([T - 3600, T - 60], fresh(since=T - DAY))
    assert count_from_stored(count_to_stored(count), T) == count
    assert count_from_stored(count_to_stored(fresh()), T) == fresh()


@pytest.mark.parametrize(
    "raw",
    [
        None,  # missing
        [],
        [ENTITY],
        "sensor",  # a text
        ENTITY,
        True,  # a flag
        False,
        12.0,
        {},
        {"entity": ENTITY, "moments": [], "last": None},  # no "since"
        {"entity": ENTITY, "since": "now", "moments": [], "last": None},
        {"entity": ENTITY, "since": math.nan, "moments": [], "last": None},
        {"entity": ENTITY, "since": math.inf, "moments": [], "last": None},
        {"entity": ENTITY, "since": True, "moments": [], "last": None},  # a flag for a number
        {"entity": ENTITY, "since": None, "moments": [], "last": None},
        {"since": T - DAY, "moments": [], "last": None},  # no entity
        {"entity": "", "since": T - DAY, "moments": [], "last": None},
        {"entity": 5, "since": T - DAY, "moments": [], "last": None},
        {"entity": True, "since": T - DAY, "moments": [], "last": None},
        {"entity": None, "since": T - DAY, "moments": [], "last": None},
        {"entity": ENTITY, "since": T - DAY, "moments": "x", "last": None},  # moments no list
        {"entity": ENTITY, "since": T - DAY, "moments": {"at": T}, "last": None},
    ],
)
def test_a_stored_count_that_cannot_be_read_is_none_so_the_other_copy_is_read(
    raw: object,
) -> None:
    assert count_from_stored(raw, T) is None


def test_the_stored_moments_are_cleaned_as_the_kept_ones_are() -> None:
    raw = {
        "entity": ENTITY,
        "since": T - 5 * DAY,
        "moments": [
            T - 10,
            T - 30,
            T - 30,  # doubled
            math.nan,
            math.inf,
            "x",
            None,
            True,  # a flag where a number belongs
            [T - 5],
            {"at": T - 5},
            T + 99,  # in the future
            T - 9 * DAY,  # older than the 8 days kept
        ],
        "last": T - 10,
    }
    found = count_from_stored(raw, T)
    assert found is not None
    assert found.moments == (T - 30, T - 10)
    assert found.last == T - 10
    assert found.since == T - 5 * DAY


def test_stored_moments_out_of_order_are_put_in_order() -> None:
    raw = {"entity": ENTITY, "since": T - DAY, "moments": [T - 5, T - 50, T - 20], "last": T - 5}
    found = count_from_stored(raw, T)
    assert found is not None
    assert found.moments == (T - 50, T - 20, T - 5)


def test_more_moments_stored_than_may_be_kept_leave_the_newest() -> None:
    moments = [T - (300 - k) * MIN for k in range(300)]
    raw = {"entity": ENTITY, "since": T - 5 * DAY, "moments": moments, "last": moments[-1]}
    found = count_from_stored(raw, T)
    assert found is not None
    assert len(found.moments) == KEPT_MAX
    assert found.moments[-1] == moments[-1]


@pytest.mark.parametrize("last", [math.nan, math.inf, "x", True, None, T + 5, [T], {"at": T}])
def test_a_stored_last_restart_that_is_no_moment_is_none_and_the_count_stays(last: object) -> None:
    raw = {"entity": ENTITY, "since": T - DAY, "moments": [T - 60], "last": last}
    found = count_from_stored(raw, T)
    assert found is not None
    assert found.last is None
    assert found.moments == (T - 60,)


def test_a_stored_start_later_than_now_becomes_now() -> None:
    """The clock set back across a stop: the start is never later than now."""
    raw = {"entity": ENTITY, "since": T + 3600, "moments": [], "last": None}
    found = count_from_stored(raw, T)
    assert found is not None
    assert found.since == T


def test_a_stored_count_with_the_clock_set_back_drops_the_moments_later_than_now() -> None:
    raw = {"entity": ENTITY, "since": T - DAY, "moments": [T - 7200, T - 60], "last": T - 60}
    found = count_from_stored(raw, T - 3600)
    assert found is not None
    assert found.moments == (T - 7200,)
    assert found.last is None


def test_the_stored_moments_of_the_analyses_are_read_as_ever_beside_the_count() -> None:
    """The count is a record of its own: the plain list of moments the analyses read is read as
    before, and is no count."""
    assert moments_from_stored([T - 10, "x"], T - 8 * DAY, T) == [T - 10]
    assert count_from_stored([T - 10], T) is None
