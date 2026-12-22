"""W42, G1 (2026-12-22): the temperature a notice about a mixing valve left held may name.

A hold stores the target found before control, capped at the circuit's maximum, and (from now on)
that maximum beside it. A record of an earlier version holds the target uncapped and no maximum.
The notice may name ``found`` only capped at the record's own maximum, and only where both can be
read; else the temperature is not known, and the notice says so. Never a number that may be above
what the floor or the radiators there may get.

The maximum must lie within the form's bounds for a circuit's maximum: 20 to 90 °C
(``CIRCUIT_BOUNDS["max_flow"]``). Example values only.
"""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.mixing import told_temperature

# --- what is told --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("found", "maximum", "told"),
    [
        (60.0, 40.0, 40.0),  # an earlier version's uncapped record: told capped
        (35.0, 40.0, 35.0),  # below the maximum: as found
        (40.0, 40.0, 40.0),  # equal: that value
        (60, 40, 40.0),  # whole numbers, as a store may hold them
        (35, 40, 35.0),
        (40.01, 40.0, 40.0),
        (39.99, 40.0, 39.99),
        (10.0, 40.0, 10.0),  # a low found stays what it was
        (0.0, 40.0, 0.0),
    ],
)
def test_the_temperature_told_is_found_capped_at_the_maximum(
    found: float, maximum: float, told: float
) -> None:
    assert told_temperature(found, maximum) == pytest.approx(told)


def test_a_swapped_pair_is_told_at_the_lower_of_the_two() -> None:
    """Found 40 with a maximum of 60 is no mistake the function can see: found is the lower and
    is told as it is. Swapped the other way, it is capped."""
    assert told_temperature(40.0, 60.0) == pytest.approx(40.0)
    assert told_temperature(60.0, 40.0) == pytest.approx(40.0)


@pytest.mark.parametrize("maximum", [20.0, 20, 55.5, 90.0, 90])
def test_a_maximum_at_or_within_the_form_s_bounds_is_read(maximum: float) -> None:
    assert told_temperature(100.0, maximum) == pytest.approx(maximum)
    assert told_temperature(20.0, maximum) == pytest.approx(20.0)


def test_the_result_is_never_above_the_maximum() -> None:
    for found in (-10.0, 0.0, 19.5, 20.0, 39.9, 40.0, 40.1, 75.0, 500.0):
        told = told_temperature(found, 40.0)
        assert told is not None
        assert told <= 40.0


# --- the maximum is missing or wrong: not known ------------------------------------------------


@pytest.mark.parametrize(
    "maximum",
    [
        None,
        "warm",
        "",
        "40.0 °C",
        True,
        False,
        math.nan,
        math.inf,
        -math.inf,
        19.99,
        0.0,
        -40.0,
        90.01,
        1000.0,
        [40.0],
        {"v": 40.0},
        (40.0,),
    ],
    ids=[
        "none",
        "text",
        "empty",
        "text_with_unit",
        "true",
        "false",
        "nan",
        "inf",
        "minus_inf",
        "just_below_20",
        "zero",
        "negative",
        "just_above_90",
        "far_above_90",
        "list",
        "mapping",
        "tuple",
    ],
)
def test_a_maximum_that_cannot_be_read_or_is_out_of_bounds_is_not_known(maximum: object) -> None:
    """A record of an earlier version has no maximum; a wrong one is no better: the temperature
    is not known, never a number that may be above the limit."""
    assert told_temperature(60.0, maximum) is None
    assert told_temperature(35.0, maximum) is None  # also where found is below any maximum


# --- found is missing or wrong: not known ------------------------------------------------------


@pytest.mark.parametrize(
    "found",
    [
        None,
        "warm",
        "",
        True,
        False,
        math.nan,
        math.inf,
        -math.inf,
        [35.0],
        {"v": 35.0},
    ],
    ids=["none", "text", "empty", "true", "false", "nan", "inf", "minus_inf", "list", "mapping"],
)
def test_a_found_that_is_no_finite_number_is_not_known(found: object) -> None:
    assert told_temperature(found, 40.0) is None


def test_both_wrong_is_not_known() -> None:
    assert told_temperature(None, None) is None
    assert told_temperature(math.nan, math.nan) is None
    assert told_temperature(True, True) is None
