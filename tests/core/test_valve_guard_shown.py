"""W61.13: the sum of the openings as it is shown — whole percent points, always rounded down, so
a sum short of a limit never reads as if it had reached it; a hair below a whole number by its
floating point is that number; nothing where it is not a finite number.

Written from the plan's fixes list, not from the code."""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.valve_guard import shown_sum


@pytest.mark.parametrize(
    ("sum_pct", "shown"),
    [
        (49.6, 49),  # short of 50: never shown as 50
        (49.9, 49),
        (49.99999, 49),  # a real gap, however small
        (49.9999999, 50),  # a hair: the floating point of a sum of readings
        (49.9999995, 50),
        (50.0, 50),
        (50.4, 50),
        (0, 0),
        (0.0, 0),
        (0.0000001, 0),
        (0.9, 0),
        (1.0, 1),
        (99.9999999, 100),
        (100, 100),
        (250.5, 250),  # a sum over many rooms passes 100
    ],
)
def test_the_sum_is_shown_rounded_down_a_hair_below_a_whole_number_is_that_number(
    sum_pct: float, shown: int
) -> None:
    assert shown_sum(sum_pct) == shown


def test_a_sum_that_is_a_sum_of_readings_is_shown_as_the_whole_it_is() -> None:
    # 0.1 + 0.2 + ... style sums: thirty readings of 10/3 are 100 but not exactly.
    total = sum([100.0 / 3.0] * 3)
    assert shown_sum(total) == 100
    assert shown_sum(sum([0.1] * 10) * 10) == 10


def test_the_shown_sum_is_a_whole_number_not_a_float() -> None:
    shown = shown_sum(49.6)
    assert isinstance(shown, int)
    assert not isinstance(shown, bool)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        math.nan,
        math.inf,
        -math.inf,
        "50",
        "",
        "abc",
        True,
        False,
        [],
        [50],
        {},
        (50,),
        10**400,  # an integer too large for a float
        -(10**400),
    ],
    ids=repr,
)
def test_nothing_is_shown_for_anything_but_a_finite_number(bad: object) -> None:
    assert shown_sum(bad) is None


def test_a_whole_number_of_the_int_type_is_shown_as_it_is() -> None:
    assert shown_sum(7) == 7
    assert shown_sum(0) == 0
