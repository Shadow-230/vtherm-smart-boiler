"""I14.21: the built-in "heat now" — when a run is offered, the raise, the budget, and how the
setpoint is put back."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.heat_now import (
    CONFIRM_WAIT_S,
    DEFAULT_DIFFERENCE_K,
    ISSUE_AFTER_S,
    MIN_RAISE_K,
    PAUSE_S,
    RETRY_S,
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
    grid_up,
    raise_target,
    recent_runs,
    refusal,
    return_step,
    runs_left,
    shows,
    switch_on_difference,
)

T = 1_000_000.0
H = 3600.0


def test_the_owners_values() -> None:
    """The owner's script (2026-11-30): + the switch-on difference + 1 K, at most 3 minutes for
    the charge, 15 s more; 5 runs in 24 hours, I14.18's 10 writes; the tile's 0.5 K and 2
    minutes; a return retried every minute, an issue after 5."""
    assert (STEP_K, DEFAULT_DIFFERENCE_K, WAIT_FOR_CHARGE_S, PAUSE_S) == (1.0, 5.0, 180.0, 15.0)
    assert (RUNS_PER_DAY, WINDOW_S) == (5, 24 * H)
    assert (TOLERANCE_K, CONFIRM_WAIT_S, MIN_RAISE_K) == (0.5, 120.0, 1.0)
    assert (RETRY_S, ISSUE_AFTER_S) == (60.0, 300.0)


def test_the_switch_on_difference_the_entitys_else_the_observed_else_5_k() -> None:
    assert switch_on_difference(-6.0, 4.0) == Difference(6.0, DifferenceSource.ENTITY)
    assert switch_on_difference(None, 4.0) == Difference(4.0, DifferenceSource.OBSERVED)
    assert switch_on_difference(None, None) == Difference(5.0, DifferenceSource.DEFAULT)
    assert switch_on_difference(0.0, None) == Difference(0.0, DifferenceSource.ENTITY)


def test_the_raise_is_the_setpoint_and_the_difference_and_1_k() -> None:
    assert raise_target(55.0, 5.0) == 61.0
    assert raise_target(48.0, 0.0) == 49.0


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
        "runs": (),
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
        ({}, {"runs": (T - 60.0,) * 5}, Refusal.LIMIT),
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


def test_a_clamped_raise_that_still_starts_a_charge_is_offered() -> None:
    assert ask(ready(raised=58.0, temperature=52.0)) is None


def test_runs_count_over_24_hours_through_a_clock_set_back() -> None:
    runs = (T - 25 * H, T - 23 * H, T - 1 * H, T + 2 * H)
    assert recent_runs(runs, T) == (T - 23 * H, T - 1 * H, T + 2 * H)
    assert runs_left(runs, T) == RUNS_PER_DAY - 3
    assert runs_left((T,) * 7, T) == 0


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
