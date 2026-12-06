"""I14.21: the built-in "heat now" — when a run is offered, the raise, the budget, and how the
setpoint is put back; the owner's limits of 2026-11-30: at most 3 tries to put it back, 3 minutes
apart, and 30 minutes between runs."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.heat_now import (
    AHEAD_S,
    CONFIRM_WAIT_S,
    COOLDOWN_S,
    DEFAULT_DIFFERENCE_K,
    ISSUE_AFTER_S,
    MIN_RAISE_K,
    PAUSE_S,
    RETURN_DELAY_S,
    RETURN_TRIES,
    RUNS_PER_DAY,
    STEP_K,
    TOLERANCE_K,
    WAIT_FOR_CHARGE_S,
    WINDOW_S,
    Difference,
    DifferenceSource,
    Readings,
    Refusal,
    ReturnStep,
    Shown,
    back,
    cooldown_until,
    far_ahead,
    grid_up,
    limit_until,
    next_look_in,
    possible_at,
    raise_base,
    raise_target,
    recent_runs,
    refusal,
    return_step,
    runs_left,
    shows,
    switch_on_difference,
    tries_left,
)

T = 1_000_000.0
H = 3600.0


def test_the_owners_values() -> None:
    """The owner's script (2026-11-30): + the switch-on difference + 1 K, at most 3 minutes for
    the charge, 15 s more; 5 runs in 24 hours, I14.18's 10 writes; the tile's 0.5 K and 2
    minutes; a return tried at most 3 times, 3 minutes apart, an issue after 5 minutes at the
    latest; 30 minutes between runs."""
    assert (STEP_K, DEFAULT_DIFFERENCE_K, WAIT_FOR_CHARGE_S, PAUSE_S) == (1.0, 5.0, 180.0, 15.0)
    assert (RUNS_PER_DAY, WINDOW_S, COOLDOWN_S) == (5, 24 * H, 1800.0)
    assert (TOLERANCE_K, CONFIRM_WAIT_S, MIN_RAISE_K) == (0.5, 120.0, 1.0)
    assert (RETURN_TRIES, RETURN_DELAY_S, ISSUE_AFTER_S) == (3, 180.0, 300.0)
    # The wait between two tries outlasts a try's confirmation window: a slow confirmation is
    # seen before the next try, not taken for a failure.
    assert RETURN_DELAY_S > CONFIRM_WAIT_S


def test_the_switch_on_difference_the_entitys_else_the_observed_else_5_k() -> None:
    assert switch_on_difference(-6.0, 4.0) == Difference(6.0, DifferenceSource.ENTITY)
    assert switch_on_difference(None, 4.0) == Difference(4.0, DifferenceSource.OBSERVED)
    assert switch_on_difference(None, None) == Difference(5.0, DifferenceSource.DEFAULT)
    assert switch_on_difference(0.0, None) == Difference(0.0, DifferenceSource.ENTITY)


def test_the_raise_is_the_setpoint_and_the_difference_and_1_k() -> None:
    assert raise_target(55.0, 5.0) == 61.0
    assert raise_target(48.0, 0.0) == 49.0


@pytest.mark.parametrize(
    ("control", "confirmed", "base"),
    [
        (50.0, 50.05, 50.0),  # a confirmed value's jitter: the entity's own
        (50.0, 50.5, 50.0),  # at the tolerance: still agreeing
        (49.6, 50.0, 49.6),  # a little below the boiler's: the entity's all the same
        (50.0, 50.6, 50.6),  # beyond it: the boiler's confirmed setpoint
        (None, 50.05, 50.05),  # the entity's value not known
    ],
)
def test_the_raise_counts_from_the_entity_where_it_agrees_with_the_boiler(
    control: float | None, confirmed: float, base: float
) -> None:
    """J4 (2026-11-30): a confirmed setpoint can carry a fraction the entity does not — 50.05
    for 50 gave 57 instead of 56 on a 1 K grid. Where the two agree within ``TOLERANCE_K`` the
    raise counts from the entity's own value; otherwise from the confirmed setpoint."""
    assert raise_base(control, confirmed) == base


def test_a_confirmed_setpoints_fraction_moves_the_raise_no_step() -> None:
    """The bench's case: the entity at 50, the boiler confirming 50.05, a 5 K difference, the
    entity's grid 1 K: 56, the owner's raise, not 57."""
    assert grid_up(raise_target(raise_base(50.0, 50.05), 5.0), 1.0, 30.0, 70.0) == 56.0
    assert grid_up(raise_target(50.05, 5.0), 1.0, 30.0, 70.0) == 57.0  # as it was


def test_the_raise_on_the_entitys_grid_upwards_within_its_maximum() -> None:
    assert grid_up(61.0, 1.0, 40.0, 65.0) == 61.0
    assert grid_up(60.2, 1.0, 40.0, 65.0) == 61.0
    assert grid_up(60.2, 0.5, 40.0, 65.0) == 60.5
    assert grid_up(66.0, 1.0, 40.0, 65.0) == 65.0  # never past the maximum
    assert grid_up(61.0000000001, 1.0, 40.0, 65.0) == 61.0  # a float's noise is no step
    assert grid_up(62.3, 0.0, 40.0, 65.0) == 62.3  # no step: the value itself


def ready(**changed: object) -> Readings:
    """Everything a run needs: the tank at 50 °C below its confirmed 55 °C, the raise to 61 °C."""
    values: dict[str, object] = {
        "control": 55.0,
        "raised": 61.0,
        "setpoint": 55.0,
        "temperature": 50.0,
        "charging": False,
        "enabled": True,
        "enabled_mapped": True,
    }
    values.update(changed)
    return Readings(**values)  # type: ignore[arg-type]


def ask(readings: Readings, **changed: object) -> Refusal | None:
    arguments: dict[str, object] = {
        "tank": True,
        "has_control": True,
        "busy": False,
        "unreturned": False,
        "runs": (),
        "ended_at": None,
        "now": T,
        "difference": 5.0,
    }
    arguments.update(changed)
    return refusal(readings, **arguments)  # type: ignore[arg-type]


def test_a_run_is_offered_when_everything_holds() -> None:
    assert ask(ready()) is None
    # Hot water's enabled bit not mapped: nothing to say about it.
    assert ask(ready(enabled=None, enabled_mapped=False)) is None


@pytest.mark.parametrize(
    ("changed", "arguments", "expected"),
    [
        ({}, {"tank": False}, Refusal.NO_TANK),
        ({}, {"has_control": False}, Refusal.NO_CONTROL),
        ({}, {"busy": True}, Refusal.BUSY),
        ({}, {"unreturned": True}, Refusal.NOT_BACK),
        ({}, {"runs": (T - 60.0,) * 5}, Refusal.LIMIT),
        # The last run ended 29 minutes ago: 30 minutes between runs.
        ({}, {"ended_at": T - 29 * 60.0}, Refusal.COOLDOWN),
        ({"control": None}, {}, Refusal.CONTROL_UNAVAILABLE),
        ({"raised": None}, {}, Refusal.CONTROL_UNAVAILABLE),
        ({"setpoint": None}, {}, Refusal.SETPOINT_UNKNOWN),
        ({"temperature": None}, {}, Refusal.TEMPERATURE_UNKNOWN),
        ({"charging": None}, {}, Refusal.CHARGE_UNKNOWN),
        ({"enabled": None}, {}, Refusal.ENABLED_UNKNOWN),
        ({"enabled": False}, {}, Refusal.HOT_WATER_OFF),
        # A change still waits for the boiler: the control and the confirmed setpoint differ.
        ({"control": 50.0}, {}, Refusal.NOT_CONFIRMED),
        ({"charging": True}, {}, Refusal.CHARGING),
        ({"temperature": 55.0}, {}, Refusal.TANK_WARM),
        ({"temperature": 56.0}, {}, Refusal.TANK_WARM),
        # The entity's maximum leaves no raise worth the name.
        ({"raised": 55.5}, {}, Refusal.NO_ROOM),
        # Clamped at 58 °C: 58 - 5 K is no colder than the tank — the boiler would not start.
        ({"raised": 58.0, "temperature": 53.0}, {}, Refusal.NO_ROOM),
    ],
)
def test_a_run_is_refused_and_says_why(
    changed: dict[str, object], arguments: dict[str, object], expected: Refusal
) -> None:
    assert ask(ready(**changed), **arguments) is expected


def test_the_first_reason_is_told() -> None:
    """A run under way comes before what the readings say, and the limit before them too."""
    assert ask(ready(control=None), busy=True) is Refusal.BUSY
    assert ask(ready(temperature=None), runs=(T,) * 5) is Refusal.LIMIT
    assert ask(ready(), tank=False, has_control=False) is Refusal.NO_TANK
    assert ask(ready(temperature=None), ended_at=T) is Refusal.COOLDOWN
    assert ask(ready(), unreturned=True, runs=(T,) * 5, ended_at=T) is Refusal.NOT_BACK


def test_the_limit_or_the_cooldown_whichever_ends_later() -> None:
    """Both hold: the reason told is the one that holds a run back longer — the time the tile
    gives is then the right one."""
    five = (T - 23.99 * H, *(T - k * 60.0 for k in (40, 50, 60, 70)))
    # The oldest of the five drops out in 36 seconds, the cooldown ends in 20 minutes.
    assert ask(ready(), runs=five, ended_at=T - 10 * 60.0) is Refusal.COOLDOWN
    # The cooldown is over in 20 minutes, the limit in 2 hours.
    assert ask(ready(), runs=(T - 22 * H,) * 5, ended_at=T - 10 * 60.0) is Refusal.LIMIT


def test_30_minutes_between_runs_from_the_end_of_the_last() -> None:
    assert cooldown_until(None) is None
    assert cooldown_until(T) == T + COOLDOWN_S
    assert ask(ready(), ended_at=T - COOLDOWN_S) is None  # 30 minutes on: offered again
    assert ask(ready(), ended_at=T - COOLDOWN_S + 1) is Refusal.COOLDOWN
    # A clock set back gives no wait back, as for the runs.
    assert ask(ready(), ended_at=T + 2 * H) is Refusal.COOLDOWN


def test_when_a_run_is_possible_again() -> None:
    assert possible_at((), None, T) is None
    assert limit_until((), T) is None
    assert limit_until((T - H,) * 4, T) is None  # one left
    five = (T - 20 * H, T - 3 * H, T - 2 * H, T - H, T - 60.0)
    assert limit_until(five, T) == T - 20 * H + WINDOW_S  # the oldest drops out
    # Seven within 24 hours (a clock set back): one is left once three have dropped out.
    seven = tuple(T - k * H for k in range(7, 0, -1))
    assert limit_until(seven, T) == T - 5 * H + WINDOW_S
    assert possible_at(five, None, T) == T + 4 * H
    assert possible_at((), T - 600.0, T) == T + 1200.0
    assert possible_at((), T - COOLDOWN_S, T) is None
    # Both: the later of the two.
    assert possible_at(five, T - 600.0, T) == T + 4 * H
    assert possible_at((T - 23.99 * H, *five[1:]), T - 600.0, T) == T + 1200.0


def test_a_clamped_raise_that_still_starts_a_charge_is_offered() -> None:
    assert ask(ready(raised=58.0, temperature=52.0)) is None


def test_runs_count_over_24_hours_through_a_clock_set_back() -> None:
    runs = (T - 25 * H, T - 23 * H, T - 1 * H, T + 2 * H)
    assert recent_runs(runs, T) == (T - 23 * H, T - 1 * H, T + 2 * H)
    assert runs_left(runs, T) == RUNS_PER_DAY - 3
    assert runs_left((T,) * 7, T) == 0


def test_a_stored_time_more_than_a_day_ahead_is_impossible() -> None:
    """I19.9: a run's start or end stored more than a day after now comes from a clock that ran
    ahead and came back — it would refuse "heat now" until then; up to a day ahead is a clock
    set back, kept and counted (above)."""
    assert AHEAD_S == WINDOW_S
    assert not far_ahead(T + 2 * H, T)
    assert not far_ahead(T + AHEAD_S, T)  # exactly a day ahead: kept
    assert far_ahead(T + AHEAD_S + 1, T)
    assert far_ahead(T + 365 * 24 * H, T)
    assert not far_ahead(T, T)
    assert not far_ahead(T - 400 * 24 * H, T)  # long past: the window leaves it out itself


def test_what_the_control_shows() -> None:
    assert shows(61.2, 55.0, 61.0) is Shown.RAISED
    assert shows(55.5, 55.0, 61.0) is Shown.ORIGINAL
    assert shows(50.0, 55.0, 61.0) is Shown.OTHER
    assert shows(None, 55.0, 61.0) is Shown.UNKNOWN


@pytest.mark.parametrize(
    ("control", "confirmed", "sure", "expected"),
    [
        # Raised: put back, after the run or at the next start alike.
        (61.0, 61.0, True, ReturnStep.WRITE),
        (61.0, None, False, ReturnStep.WRITE),
        # Changed by the user since: left as it is.
        (50.0, 61.0, True, ReturnStep.LEFT),
        (50.0, None, False, ReturnStep.LEFT),
        # The control shows the original — the boiler's own value, read by a control that did
        # not take the raise: written all the same after this run's raise (a gateway keeps the
        # value it was sent); at the next start only where the boiler still shows the raise.
        (55.0, 55.0, True, ReturnStep.WRITE),
        (55.0, 61.0, False, ReturnStep.WRITE),
        (55.0, 55.0, False, ReturnStep.DONE),
        (55.0, None, False, ReturnStep.DONE),
        # The control not known: the boiler's confirmed setpoint tells.
        (None, 61.0, True, ReturnStep.WRITE),
        (None, 61.0, False, ReturnStep.WRITE),
        (None, 55.0, False, ReturnStep.DONE),
        (None, 50.0, False, ReturnStep.LEFT),
        (None, None, False, ReturnStep.WAIT),
        (None, 55.0, True, ReturnStep.WAIT),
        (None, None, True, ReturnStep.WAIT),
    ],
)
def test_the_return_writes_only_what_is_still_raised(
    control: float | None, confirmed: float | None, sure: bool, expected: ReturnStep
) -> None:
    assert return_step(control, confirmed, 55.0, 61.0, sure=sure) is expected


def test_a_return_is_back_once_the_boiler_confirms_it() -> None:
    assert back(55.0, 55.4, 55.0, confirmed_mapped=True) is True
    assert back(55.0, 61.0, 55.0, confirmed_mapped=True) is False
    assert back(55.0, None, 55.0, confirmed_mapped=True) is False  # not known: not confirmed
    # No confirmed setpoint picked any more (the settings changed meanwhile): the control tells.
    assert back(55.0, None, 55.0, confirmed_mapped=False) is True
    assert back(61.0, None, 55.0, confirmed_mapped=False) is False
    assert back(None, None, 55.0, confirmed_mapped=False) is False


@pytest.mark.parametrize(
    ("control", "confirmed", "sure", "expected"),
    [
        # Still raised, or nothing known: the cap reached, nothing more is written.
        (61.0, 61.0, True, ReturnStep.STOP),
        (55.0, 55.0, True, ReturnStep.STOP),
        (None, None, False, ReturnStep.STOP),
        (55.0, 61.0, False, ReturnStep.STOP),
        # Seen back, or changed by the user: settled all the same.
        (55.0, 55.0, False, ReturnStep.DONE),
        (48.0, 61.0, False, ReturnStep.LEFT),
    ],
)
def test_after_the_last_try_nothing_more_is_written(
    control: float | None, confirmed: float | None, sure: bool, expected: ReturnStep
) -> None:
    assert return_step(control, confirmed, 55.0, 61.0, sure=sure, tries=3) is expected


def test_tries_left_before_the_cap() -> None:
    assert [tries_left(n) for n in range(5)] == [3, 2, 1, 0, 0]
    assert return_step(61.0, 61.0, 55.0, 61.0, sure=True, tries=2) is ReturnStep.WRITE
    assert return_step(None, None, 55.0, 61.0, sure=True, tries=2) is ReturnStep.WAIT


def test_a_return_written_and_confirmed_late_is_not_written_again() -> None:
    """The boiler confirmed the original after the 2-minute window, before the next try: done,
    no write. Without a return written in this run, a control showing the original is written
    all the same after this run's raise."""
    assert return_step(55.0, 55.0, 55.0, 61.0, sure=True, written=True) is ReturnStep.DONE
    assert return_step(55.0, 55.0, 55.0, 61.0, sure=True) is ReturnStep.WRITE
    # Not confirmed yet: written again, within the cap.
    assert return_step(55.0, 61.0, 55.0, 61.0, sure=True, written=True) is ReturnStep.WRITE
    # No confirmed setpoint picked: the control tells.
    assert (
        return_step(55.0, None, 55.0, 61.0, sure=True, written=True, confirmed_mapped=False)
        is ReturnStep.DONE
    )
    # Changed by the user since: left, whatever was written.
    assert return_step(48.0, 55.0, 55.0, 61.0, sure=True, written=True) is ReturnStep.LEFT


def test_the_next_try_3_minutes_after_the_last_look() -> None:
    """A try writes and waits up to 2 minutes for the boiler; the next goes 3 minutes after the
    last one began — a minute after a confirmation not seen, 3 minutes after a write that failed
    at once or a look that could write nothing."""
    assert next_look_in(None, T) == RETURN_DELAY_S
    assert next_look_in(T, T) == RETURN_DELAY_S
    assert next_look_in(T - CONFIRM_WAIT_S, T) == RETURN_DELAY_S - CONFIRM_WAIT_S
    assert next_look_in(T - 10 * 60.0, T) == 0.0
    # A clock set back waits no longer than the delay.
    assert next_look_in(T + H, T) == RETURN_DELAY_S
