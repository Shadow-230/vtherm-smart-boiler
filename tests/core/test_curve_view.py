"""The curve as the Boiler page draws it (``docs/en/development/plans/plan-i10-boiler-page.md``,
I10.2): the water control asks for at each outdoor temperature — the curve at the room temperature
in use, then the limits — before the comfort correction, a circuit's need and the ramp. The same
water at one outdoor temperature is the sensor "Curve water now" (I20.9)."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve, curve_of
from custom_components.vtherm_smart_boiler.core.curve_view import curve_points, curve_water
from custom_components.vtherm_smart_boiler.core.limits import FlowLimits, limit_flow

CURVE = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=21.0)
LIMITS = FlowLimits(hard_min=25.0, hard_max=70.0)


def test_each_point_is_the_water_control_asks_for() -> None:
    points = curve_points(CURVE, LIMITS, None, None, -20.0, 20.0)
    assert points[0][0] == -20.0
    assert points[-1][0] == 20.0
    assert len(points) == 81  # every half degree, both ends included
    for outdoor, water in points:
        assert water == limit_flow(CURVE.flow(outdoor), LIMITS).value


def test_the_limits_cut_the_curve() -> None:
    """The lowest water in mild weather, the lowest cap — a circuit's, the boiler's — in frost."""
    points = dict(curve_points(CURVE, LIMITS, 50.0, 60.0, -25.0, 20.0, step=5.0))
    assert points[20.0] == 25.0  # the curve there is at the room temperature: the lowest water
    assert points[-25.0] == 50.0  # the circuit's maximum, below the boiler's and the hard one
    assert points[0.0] == pytest.approx(CURVE.flow(0.0))  # within the limits: the curve itself


def test_a_room_temperature_moves_the_curve() -> None:
    warmer = curve_points(HeatingCurve(-15.0, 55.0, room=23.0), LIMITS, None, None, 0.0, 0.0)
    cooler = curve_points(HeatingCurve(-15.0, 55.0, room=19.0), LIMITS, None, None, 0.0, 0.0)
    assert warmer[0][1] > cooler[0][1]


def test_steps_land_on_round_values() -> None:
    points = curve_points(CURVE, LIMITS, None, None, -1.0, 1.0, step=0.1)
    assert [o for o, _ in points][:3] == [-1.0, -0.9, -0.8]
    assert points[-1][0] == 1.0


@pytest.mark.parametrize(
    ("start", "end", "step"),
    [(0.0, -1.0, 0.5), (0.0, 10.0, 0.0), (0.0, 10.0, -1.0), (-100.0, 100.0, 0.01)],
)
def test_a_range_that_makes_no_sense_is_refused(start: float, end: float, step: float) -> None:
    with pytest.raises(ValueError, match="range"):
        curve_points(CURVE, LIMITS, None, None, start, end, step=step)


def test_the_water_now_is_the_pages_point() -> None:
    """I20.9: one function for the page's points and the sensor's value."""
    for outdoor, water in curve_points(CURVE, LIMITS, 50.0, 60.0, -25.0, 20.0, step=2.5):
        assert curve_water(CURVE, LIMITS, 50.0, 60.0, outdoor) == water
    assert curve_water(CURVE, LIMITS, None, None, 0.0) == pytest.approx(CURVE.flow(0.0))


@pytest.mark.parametrize(
    ("circuit_max", "boiler_max", "top"),
    [(None, None, 70.0), (45.0, 60.0, 45.0), (None, 50.0, 50.0)],
)
def test_the_water_now_is_held_at_both_limits(
    circuit_max: float | None, boiler_max: float | None, top: float
) -> None:
    """Mild weather: the lowest water; hard frost: the lowest of the caps."""
    steep = curve_of(3.0, 0.0)
    assert curve_water(steep, LIMITS, circuit_max, boiler_max, 19.5) == 25.0
    assert curve_water(steep, LIMITS, circuit_max, boiler_max, -20.0) == top


def test_without_a_lowest_water_nothing_holds_the_water_up() -> None:
    """The owner's decision of 2026-11-30: where no lowest water is entered, the limits' lowest
    only stands in while control waits — the curve itself, never that stand-in; the caps still
    hold it down, a cap below the stand-in too."""
    mild = curve_of(1.0, -5.0)
    assert mild.flow(19.0) < 20.0
    stand_in = FlowLimits(hard_min=20.0, hard_max=70.0)
    assert curve_water(mild, stand_in, None, None, 19.0, lowest=False) == mild.flow(19.0)
    assert curve_water(mild, stand_in, None, None, 19.0) == 20.0  # entered: it holds
    frost = curve_of(3.0, 0.0)
    assert curve_water(frost, stand_in, 45.0, None, -20.0, lowest=False) == 45.0
    high = FlowLimits(hard_min=60.0, hard_max=70.0)  # a stand-in above a circuit's cap
    assert curve_water(mild, high, 45.0, None, 19.0, lowest=False) == mild.flow(19.0)
    assert curve_water(frost, high, 45.0, None, -20.0, lowest=False) == 45.0
