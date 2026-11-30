"""I14.20: hot water as the boiler runs it — its charges and the start difference they show."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.hot_water import (
    CHARGES_COUNTED,
    LAG_S,
    MAX_START_DIFFERENCE_K,
    MIN_CHARGES,
    Charge,
    charge_totals,
    charges,
    last_finished,
    ongoing,
    start_difference,
    switch_on_difference,
)
from custom_components.vtherm_smart_boiler.core.series import Series

T = 1_000_000.0
MIN = 60.0


def test_the_provisional_values() -> None:
    assert (LAG_S, MIN_CHARGES, CHARGES_COUNTED, MAX_START_DIFFERENCE_K) == (60.0, 3, 10, 30.0)


def test_a_charge_is_a_run_of_hot_water_active_with_the_tank_at_its_ends() -> None:
    active = Series([(T, False), (T + 10 * MIN, True), (T + 30 * MIN, False)])
    tank = Series([(T, 50.0), (T + 5 * MIN, 49.0), (T + 25 * MIN, 54.0), (T + 30.5 * MIN, 55.0)])
    found = charges(active, tank, T, T + 60 * MIN)
    # The tank at the end is read a minute later: a reading can be a minute old.
    assert found == [
        Charge(T + 10 * MIN, T + 30 * MIN, True, True, 49.0, 55.0),
    ]
    assert found[0].seconds(T + 60 * MIN) == 20 * MIN


def test_a_charge_still_running_has_no_end() -> None:
    active = Series([(T, False), (T + 50 * MIN, True)])
    found = charges(active, None, T, T + 60 * MIN)
    assert found == [Charge(T + 50 * MIN, None, True, False, None, None)]
    assert found[0].seconds(T + 60 * MIN) == 10 * MIN
    assert ongoing(found) == found[0]
    assert last_finished(found) is None


def test_unknown_ends_a_charge_and_is_no_start() -> None:
    """Hot water going unknown ends a charge where it was last known — its end not seen —, and
    one known again after unknown did not start then for all the plugin knows."""
    active = Series([(T, False), (T + 10 * MIN, True), (T + 20 * MIN, None), (T + 30 * MIN, True)])
    active.append(T + 40 * MIN, False)
    found = charges(active, None, T, T + 60 * MIN)
    assert [(c.start, c.end, c.start_seen, c.end_seen) for c in found] == [
        (T + 10 * MIN, T + 20 * MIN, True, False),
        (T + 30 * MIN, T + 40 * MIN, False, True),
    ]


def test_a_charge_already_running_when_the_window_opens_has_no_start_seen() -> None:
    active = Series([(T - 5 * MIN, True), (T + 5 * MIN, False)])
    assert charges(active, None, T, T + 60 * MIN) == [
        Charge(T, T + 5 * MIN, False, True, None, None)
    ]


def test_nothing_known_or_nothing_mapped_gives_no_charge() -> None:
    assert charges(Series(), None, T, T + 60 * MIN) == []
    assert charges(Series([(T, False)]), None, T, T + 60 * MIN) == []
    assert charges(Series([(T, True)]), None, T + 60 * MIN, T) == []


def test_the_tank_at_the_end_of_a_charge_never_reads_past_now() -> None:
    active = Series([(T, False), (T + 10 * MIN, True), (T + 30 * MIN, False)])
    tank = Series([(T, 49.0), (T + 30.2 * MIN, 55.0), (T + 31 * MIN, 56.0)])
    found = charges(active, tank, T, T + 30.5 * MIN)
    assert found[0].temperature_end == 55.0


def test_the_last_finished_charge_and_the_one_running() -> None:
    times = (0, 1, 2, 5, 9, 20)
    active = Series((T + m * MIN, k % 2 == 1) for k, m in enumerate(times))
    found = charges(active, None, T, T + 30 * MIN)
    finished = last_finished(found)
    assert finished is not None
    assert finished.start == T + 5 * MIN
    running = ongoing(found)
    assert running is not None
    assert running.start == T + 20 * MIN
    assert ongoing(found[:2]) is None


def test_the_totals_since_a_moment_count_each_charge_within_it() -> None:
    """Today's charges: each one that runs after ``since``, and the time within it — a charge
    begun before midnight counts its part after."""
    times = (0, 10, 30, 50, 55, 70)
    active = Series((T + m * MIN, k % 2 == 1) for k, m in enumerate(times))
    found = charges(active, None, T, T + 80 * MIN)
    totals = charge_totals(found, T + 20 * MIN, T + 80 * MIN)
    assert (totals.count, totals.seconds) == (3, (10 + 5 + 10) * MIN)
    between = charge_totals(found, T + 56 * MIN, T + 60 * MIN)
    assert (between.count, between.seconds) == (0, 0.0)
    assert charge_totals([], T, T + MIN).count == 0


def _tank_charges(differences: list[float], setpoint: float = 55.0) -> tuple[list[Charge], Series]:
    """A charge every hour, the tank ``setpoint − difference`` when each begins."""
    found = [
        Charge(T + k * 60 * MIN, T + k * 60 * MIN + 20 * MIN, True, True, setpoint - d, setpoint)
        for k, d in enumerate(differences)
    ]
    return found, Series([(T - MIN, setpoint)])


def test_the_start_difference_is_the_median_of_the_last_charges() -> None:
    found, setpoint = _tank_charges([5.0, 3.0, 6.0, 5.5])
    difference = start_difference(found, setpoint)
    assert difference is not None
    assert (difference.kelvin, difference.charges) == (pytest.approx(5.25), 4)


def test_the_start_difference_needs_three_charges() -> None:
    found, setpoint = _tank_charges([5.0, 3.0])
    assert start_difference(found, setpoint) is None
    assert start_difference(found, None) is None


def test_the_start_difference_reads_only_the_last_ten_charges() -> None:
    found, setpoint = _tank_charges([20.0] * 5 + [7.0] * CHARGES_COUNTED)
    difference = start_difference(found, setpoint)
    assert difference is not None
    assert (difference.kelvin, difference.charges) == (7.0, CHARGES_COUNTED)


def test_the_start_difference_leaves_out_what_cannot_show_it() -> None:
    """A start not seen, a tank or setpoint unknown then, a tank above the setpoint (a charge
    for another reason) or one too far below are left out — the setpoint as it was then."""
    found, setpoint = _tank_charges([5.0, 5.0, 5.0])
    unseen = Charge(T - 3 * 60 * MIN, T - 170 * MIN, False, True, 40.0, 55.0)
    no_tank = Charge(T - 2 * 60 * MIN, T - 110 * MIN, True, True, None, 55.0)
    above = Charge(T + 3 * 60 * MIN, T + 200 * MIN, True, True, 56.0, 55.0)
    too_far = Charge(T + 4 * 60 * MIN, T + 260 * MIN, True, True, 20.0, 55.0)
    before_setpoint = Charge(T - 2 * MIN, T - MIN, True, True, 50.0, 55.0)
    every = [unseen, no_tank, before_setpoint, *found, above, too_far]
    difference = start_difference(every, setpoint)
    assert difference is not None
    assert (difference.kelvin, difference.charges) == (5.0, 3)
    changed = Series([(T - MIN, 55.0), (T + 60 * MIN, 60.0)])
    moved = start_difference(found, changed)
    # The setpoint held at each start: 55 at the first, 60 at the next two — 5, 10 and 10 K.
    assert moved is not None
    assert moved.kelvin == 10.0


def test_the_boilers_switch_on_difference_reads_as_a_size() -> None:
    """EMS-ESP gives the switch-on difference below the setpoint as a negative number, other
    sources as a positive one: either way a size; unknown stays unknown."""
    assert switch_on_difference(-5.0) == 5.0
    assert switch_on_difference(6.0) == 6.0
    assert switch_on_difference(None) is None
