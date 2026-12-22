"""Heating curve and effective outdoor temperature."""

from __future__ import annotations

import math
from itertools import pairwise

import pytest

from custom_components.vtherm_smart_boiler.core.curve import (
    CURVE_BEND,
    CURVE_ROOM_C,
    DAY_MEAN_MIN_S,
    DAY_MEAN_WINDOW_S,
    DEFAULT_HOLD_S,
    DEFAULT_SLOPE,
    DEFAULT_SLOPE_UNDERFLOOR,
    DEFAULT_TIME_CONSTANT_S,
    FIT_COLD_MARGIN_K,
    FIT_COLDEST_C,
    HOUR,
    SHIFT_BOUNDS,
    SLOPE_BOUNDS,
    UNDERFLOOR_TIME_CONSTANT_S,
    HeatingCurve,
    OutdoorSource,
    OutdoorState,
    curve_of,
    day_mean,
    day_mean_readings,
    default_slope,
    fit_error,
    fit_slope_shift,
    last_known_at,
    outdoor_time_constant,
    slope_of,
    update_outdoor,
)
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.installation import EmitterType
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal


def test_curve_passes_through_room_and_design_point() -> None:
    curve = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.3)
    assert curve.flow(20.0) == pytest.approx(20.0)
    assert curve.flow(25.0) == pytest.approx(20.0)  # no heat needed above the room
    assert curve.flow(-15.0) == pytest.approx(55.0)


def test_curve_is_bent_by_the_exponent() -> None:
    bent = HeatingCurve(exponent=1.3)
    straight = HeatingCurve(exponent=1.0)
    middle = 2.5  # halfway between room and design outdoor
    assert straight.flow(middle) == pytest.approx(37.5)
    assert bent.flow(middle) > straight.flow(middle)  # emitters need relatively warmer water
    assert bent.flow(middle) == pytest.approx(20.0 + 35.0 * 0.5 ** (1 / 1.3))


def test_curve_rises_monotonically_as_it_gets_colder() -> None:
    curve = HeatingCurve()
    flows = [curve.flow(t) for t in range(20, -21, -1)]
    assert all(b >= a for a, b in pairwise(flows))


def test_offset_shifts_the_whole_curve() -> None:
    assert HeatingCurve(offset=3.0).flow(0.0) == pytest.approx(HeatingCurve().flow(0.0) + 3.0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"design_outdoor": 25.0},
        {"design_flow": 18.0},
        {"exponent": 0.0},
    ],
)
def test_invalid_curves_are_rejected(kwargs: dict) -> None:
    with pytest.raises(ValueError, match="must be"):
        HeatingCurve(**kwargs)


def test_sensor_wins_and_average_starts_at_the_first_value() -> None:
    state = update_outdoor(OutdoorState(), sensor=5.0, weather=8.0, now=0.0)
    assert state == OutdoorState(5.0, 5.0, OutdoorSource.SENSOR, 0.0, current=5.0)


def test_a_long_gap_ages_the_mean_by_its_length() -> None:
    """I12.22: a mean kept across a restart is aged by the time since its last reading, as an
    exponential mean is: after one time constant it has gone 63 % of the way to the reading."""
    kept = OutdoorState(-5.0, -5.0, OutdoorSource.SENSOR, 0.0)
    back = update_outdoor(kept, 5.0, None, 12 * HOUR, time_constant_s=12 * HOUR)
    assert back.average == pytest.approx(-5.0 + 10.0 * (1 - math.exp(-1)), rel=1e-6)
    assert back.effective == back.average  # the mean, lower than now


def test_weather_is_the_fallback_source() -> None:
    state = update_outdoor(OutdoorState(), sensor=None, weather=8.0, now=0.0)
    assert state.source is OutdoorSource.WEATHER
    assert state.effective == 8.0


def test_cold_snap_is_followed_at_once_warming_slowly() -> None:
    state = update_outdoor(OutdoorState(), 5.0, None, 0.0)
    colder = update_outdoor(state, -5.0, None, 600.0)
    assert colder.effective == -5.0  # the current value is lower than the average
    assert colder.average is not None
    assert -5.0 < colder.average < 5.0
    warmer = update_outdoor(colder, 10.0, None, 1200.0)
    assert warmer.effective == warmer.average  # the average lags behind the warm-up
    assert warmer.effective < 10.0


def test_average_follows_the_time_constant() -> None:
    state = update_outdoor(OutdoorState(), 0.0, None, 0.0)
    later = update_outdoor(state, 10.0, None, 3 * HOUR, time_constant_s=3 * HOUR)
    assert later.average == pytest.approx(10.0 * (1 - math.exp(-1)), rel=1e-6)


def test_missing_readings_hold_the_last_value_then_the_last_days_mean() -> None:
    """Decision 9, then the owner's answer (I14.11): the sensor and the weather entity both
    lost, the last effective value holds for an hour (the owner's decision of 2026-11-30); then
    the mean of the last day's recorded readings, held while the readings stay lost — a later,
    other mean does not move it; a reading back ends it."""
    state = update_outdoor(OutdoorState(), 2.0, None, 0.0)
    held = update_outdoor(state, None, None, HOUR, day_mean=6.5)
    assert (held.source, held.effective) == (OutdoorSource.HELD, 2.0)
    lost = update_outdoor(held, None, None, HOUR + 1.0, day_mean=6.5)
    assert (lost.source, lost.effective) == (OutdoorSource.AVERAGE, 6.5)
    assert lost.updated_at == 0.0  # still when the last reading came
    kept = update_outdoor(lost, None, None, 30 * HOUR, day_mean=1.0)
    assert (kept.source, kept.effective) == (OutdoorSource.AVERAGE, 6.5)
    back = update_outdoor(kept, 4.0, None, 31 * HOUR)
    assert back.source is OutdoorSource.SENSOR


def test_after_the_hold_without_a_days_mean_the_cold_day_value_applies() -> None:
    """Too little recorded (no mean) once the hold is over: the curve's value at −15 °C — the
    state says so, with no effective value; a mean that comes later (the recorder's backfill)
    takes over. With no reading ever, the cold day at once."""
    state = update_outdoor(OutdoorState(), 2.0, None, 0.0)
    cold = update_outdoor(state, None, None, HOUR + 1.0)
    assert (cold.source, cold.effective) == (OutdoorSource.COLD_DAY, None)
    assert cold.average == 2.0  # the moving mean is kept for the reading's return
    later = update_outdoor(cold, None, None, 4 * HOUR, day_mean=3.0)
    assert (later.source, later.effective) == (OutdoorSource.AVERAGE, 3.0)
    assert update_outdoor(OutdoorState(), None, None, 0.0).source is OutdoorSource.COLD_DAY


def test_a_clock_set_back_holds_the_outdoor_value_its_own_time_only() -> None:
    """PB-28: the wall clock set back a day — a reading "later than now" counts from now, so the
    hold lasts its own time, not a day more."""
    state = update_outdoor(OutdoorState(), 2.0, None, 86_400.0)
    held = update_outdoor(state, None, None, 0.0, hold_s=3 * HOUR)
    assert held.source is OutdoorSource.HELD
    assert held.updated_at == 0.0
    later = update_outdoor(held, None, None, 3 * HOUR - 1.0, hold_s=3 * HOUR)
    assert later.source is OutdoorSource.HELD
    gone = update_outdoor(later, None, None, 3 * HOUR + 1.0, hold_s=3 * HOUR)
    assert gone.source is OutdoorSource.COLD_DAY


def test_the_days_mean_is_time_weighted_over_the_24_hours_before_its_end() -> None:
    """Each reading counts for as long as it held, within the 24 hours that end at the last good
    reading; unknown stretches count for nothing, and what came after the end neither."""
    assert (DAY_MEAN_WINDOW_S, DAY_MEAN_MIN_S) == (24 * HOUR, 6 * HOUR)
    end = 30 * HOUR
    readings = Series(
        [
            (0.0, 50.0),  # before the window: only its part after 6 h would count — none here
            (6 * HOUR, 0.0),  # 18 h at 0 °C
            (24 * HOUR, None),  # 2 h unknown
            (26 * HOUR, 12.0),  # 4 h at 12 °C
            (end, 99.0),  # after the end: not counted
        ]
    )
    assert day_mean(readings, end) == pytest.approx(12.0 * 4 / 22)


def test_less_than_six_hours_recorded_gives_no_days_mean() -> None:
    """Negative: under 6 h of known readings in the window (a fresh install, history lost) — no
    mean; 6 h exactly is enough."""
    end = 24 * HOUR
    short = Series([(end - 6 * HOUR + 1.0, 5.0)])
    assert day_mean(short, end) is None
    enough = Series([(end - 6 * HOUR, 5.0)])
    assert day_mean(enough, end) == pytest.approx(5.0)
    assert day_mean(Series(), end) is None


def test_the_last_good_reading_is_where_the_readings_stopped_being_known() -> None:
    """Without a reading this run (a restart), the window ends where the recorded readings went
    unknown; known up to now, now; never known, none."""
    readings = Series([(0.0, 3.0), (5 * HOUR, None)])
    assert last_known_at(readings, 8 * HOUR) == 5 * HOUR
    assert last_known_at(Series([(0.0, 3.0)]), 8 * HOUR) == 8 * HOUR
    assert last_known_at(Series([(0.0, None)]), 8 * HOUR) is None
    assert last_known_at(Series(), 8 * HOUR) is None


def test_a_slope_and_a_shift_set_the_curve_from_the_20_degree_reference() -> None:
    """I14.11: as boiler makers set it — the water at 20 °C + the shift at 20 °C outdoors and
    above, rising by the slope per degree on average down to −15 °C — bent by the fixed mild
    ``CURVE_BEND`` (1.2, the owner's answer 1b): a little steeper in mild weather."""
    assert (CURVE_ROOM_C, CURVE_BEND) == (20.0, 1.2)
    assert (SLOPE_BOUNDS, SHIFT_BOUNDS) == ((0.2, 4.0), (-15.0, 15.0))
    curve = curve_of(1.2, 3.0)
    assert curve.flow(20.0) == pytest.approx(23.0)
    assert curve.flow(25.0) == pytest.approx(23.0)
    bent = 20.0 + 3.0 + 1.2 * 35.0 * (20.0 / 35.0) ** (1 / 1.2)
    assert curve.flow(0.0) == pytest.approx(bent)
    assert curve.flow(0.0) > 20.0 + 3.0 + 1.2 * 20.0  # above the straight line in mild weather
    assert curve.flow(-15.0) == pytest.approx(20.0 + 3.0 + 1.2 * 35.0)
    assert slope_of(curve) == pytest.approx(1.2)
    assert curve.offset == 3.0


# I14.11 and F26 (J4, 2026-11-30): earlier curves, each with the largest difference, in K, its fit
# may leave over its heating range (its design outdoor temperature to 15 °C).
EARLIER_CURVES = [
    # Straight ones (1.0), any room and offset; the second the bench's, 60 °C at −15 °C.
    (HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0), 1.2),
    (
        HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0, offset=5.0),
        1.2,
    ),
    (
        HeatingCurve(design_outdoor=-20.0, design_flow=50.0, room=21.0, exponent=1.0, offset=2.0),
        1.0,
    ),
    # Underfloor (1.1); radiators (1.3), the first the bench's, and a steeper one; convectors (1.4).
    (HeatingCurve(design_outdoor=-15.0, design_flow=35.0, room=20.0, exponent=1.1), 0.3),
    (HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.3), 0.3),
    (HeatingCurve(design_outdoor=-20.0, design_flow=70.0, room=20.0, exponent=1.3), 0.35),
    (HeatingCurve(design_outdoor=-20.0, design_flow=70.0, room=21.0, exponent=1.4), 0.5),
]


def _outdoors(low: float, high: float, step: float) -> list[float]:
    """Outdoor temperatures from ``high`` down to ``low``, every ``step``, both ends in."""
    count = math.floor((high - low) / step + 1e-9)
    return [high - i * step for i in range(count + 1)] + [low]


def _cold_days(old: HeatingCurve) -> list[float]:
    """F26: where the fit must not leave the water colder than ``old`` — its design outdoor
    temperature down to −25 °C, or 10 K below it where that is colder — every 0.1 K."""
    coldest = min(FIT_COLDEST_C, old.design_outdoor - FIT_COLD_MARGIN_K)
    return _outdoors(coldest, old.design_outdoor, 0.1)


def _never_colder(old: HeatingCurve, slope: float, shift: float, days: list[float]) -> bool:
    new = curve_of(slope, shift)
    return all(new.flow(t) >= old.flow(t) - 1e-9 for t in days)


@pytest.mark.parametrize(("old", "worst_k"), EARLIER_CURVES)
def test_an_earlier_curve_is_fitted_by_a_slope_and_a_shift(
    old: HeatingCurve, worst_k: float
) -> None:
    """I14.11: the migration's fit, onto the curve ``CURVE_BEND`` bends, meets every old curve
    over its heating range within ``worst_k`` — a straight one within 1.2 K, a bent one within
    0.5 K — on the slope's 0.01 and the shift's 0.1 K steps, within the makers' bounds."""
    slope, shift = fit_slope_shift(old)
    assert SLOPE_BOUNDS[0] <= slope <= SLOPE_BOUNDS[1]
    assert SHIFT_BOUNDS[0] <= shift <= SHIFT_BOUNDS[1]
    assert (slope, shift) == (round(slope, 2), round(shift, 1))
    assert fit_error(old, slope, shift) <= worst_k
    assert abs(curve_of(slope, shift).flow(0.0) - old.flow(0.0)) <= worst_k


@pytest.mark.parametrize(("old", "worst_k"), EARLIER_CURVES)
def test_the_fitted_curve_is_never_colder_on_the_coldest_days(
    old: HeatingCurve, worst_k: float
) -> None:
    """F26 (J4, 2026-11-30): from the old curve's design outdoor temperature down to −25 °C, or
    10 K below its design point where that is colder, the new curve's water is never below the
    old curve's — too little water on the coldest days is the harm; a little more is not."""
    assert (FIT_COLDEST_C, FIT_COLD_MARGIN_K) == (-25.0, 10.0)
    assert _never_colder(old, *fit_slope_shift(old), _cold_days(old))


@pytest.mark.parametrize(("old", "worst_k"), EARLIER_CURVES)
def test_no_neighbouring_slope_and_shift_keeps_the_rule_and_fits_closer(
    old: HeatingCurve, worst_k: float
) -> None:
    """F26: within that rule, the fit leaves the smallest largest difference the steps allow —
    no slope 0.01 or shift 0.1 K away that keeps the rule fits the heating range closer."""
    slope, shift = fit_slope_shift(old)
    closest = fit_error(old, slope, shift)
    for d_slope in (-0.01, 0.0, 0.01):
        for d_shift in (-0.1, 0.0, 0.1):
            other = (round(slope + d_slope, 2), round(shift + d_shift, 1))
            if _never_colder(old, *other, _cold_days(old)):
                assert fit_error(old, *other) >= closest - 1e-9, other


def test_the_benchs_curves_are_fitted_warm_on_the_coldest_days() -> None:
    """F26: the bench's straight curve, 60 °C at −15 °C, had been fitted to 1.08 and 1.7 —
    1.05 K colder at −20 °C, 1.69 K at −25 °C. It is now 1.14 and 1.0: never colder there,
    1.15 K at most from it over −15 … 15 °C. The bench's radiator curve, 55 °C at −15 °C bent
    by 1.3, is 0.97 and 1.3: within 0.25 K."""
    straight = HeatingCurve(
        design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0, offset=5.0
    )
    assert fit_slope_shift(straight) == (1.14, 1.0)
    fitted = curve_of(1.14, 1.0)
    for outdoor in (-15.0, -20.0, -25.0):
        assert fitted.flow(outdoor) >= straight.flow(outdoor)
    assert fit_error(straight, 1.14, 1.0) == pytest.approx(1.15, abs=0.005)
    radiators = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.3)
    assert fit_slope_shift(radiators) == (0.97, 1.3)
    assert fit_error(radiators, 0.97, 1.3) == pytest.approx(0.25, abs=0.005)


def test_a_fit_beyond_the_makers_bounds_is_held_at_them() -> None:
    """A curve steeper than 4 K/K cannot be kept up with in frost: it gets the warmest curve the
    bounds allow (the highest water temperature caps it, as always). One shifted far down is
    held at the lowest shift."""
    steep = HeatingCurve(design_outdoor=10.0, design_flow=80.0, room=20.0, exponent=1.0)
    assert fit_slope_shift(steep) == (SLOPE_BOUNDS[1], SHIFT_BOUNDS[1])
    low = HeatingCurve(design_outdoor=-15.0, design_flow=40.0, room=20.0, exponent=1.0, offset=-20)
    assert fit_slope_shift(low)[1] == SHIFT_BOUNDS[0]


# --- Mutation testing (2026-10-12): the curve's own bounds and the outdoor state's memory ---

EPOCH = 1_760_000_000.0  # a wall-clock time, in seconds since the Unix epoch


@pytest.mark.parametrize(
    "kwargs",
    [
        {"design_outdoor": 20.0, "room": 20.0},  # no span: the curve would divide by zero
        {"design_flow": 20.0, "room": 20.0},  # no excess: no water above the room
    ],
)
def test_a_curve_at_its_own_bounds_is_rejected(kwargs: dict[str, float]) -> None:
    """Negative: below and above mean strictly — the design outdoor temperature or the design
    flow equal to the room temperature is refused."""
    with pytest.raises(ValueError, match="must be"):
        HeatingCurve(**kwargs)


def test_missing_readings_keep_the_average_and_when_the_last_reading_came() -> None:
    """At wall-clock times: without readings the last effective value holds for the hold time,
    then the day's mean or the cold-day value — all keep the moving average and when the last
    reading came, so a reading back continues the average instead of starting it again."""
    state = update_outdoor(OutdoorState(), 2.0, None, EPOCH)
    held = update_outdoor(state, None, None, EPOCH + 1800.0, hold_s=HOUR)
    assert held == OutdoorState(2.0, 2.0, OutdoorSource.HELD, EPOCH, current=2.0)
    mean = update_outdoor(held, None, None, EPOCH + HOUR + 1.0, hold_s=HOUR, day_mean=4.0)
    assert mean == OutdoorState(2.0, 4.0, OutdoorSource.AVERAGE, EPOCH, current=2.0)
    cold = update_outdoor(held, None, None, EPOCH + HOUR + 1.0, hold_s=HOUR)
    assert cold == OutdoorState(2.0, None, OutdoorSource.COLD_DAY, EPOCH, current=2.0)
    back = update_outdoor(mean, 8.0, None, EPOCH + 2 * HOUR, time_constant_s=3 * HOUR)
    assert back.average == pytest.approx(2.0 + 6.0 * (1 - math.exp(-2 / 3)))
    assert back.effective == back.average


def test_no_time_passed_moves_no_average() -> None:
    """Negative: a second reading at the same moment, or after the wall clock was set back,
    leaves the moving average where it was — a warmer reading cannot raise the effective."""
    state = update_outdoor(OutdoorState(), 5.0, None, EPOCH)
    for now in (EPOCH, EPOCH - HOUR):
        again = update_outdoor(state, 10.0, None, now)
        assert again.average == 5.0
        assert again.effective == 5.0


@pytest.mark.parametrize(("time_constant_s", "weight"), [(0.0, 1.0), (1.0, 1 - math.exp(-1))])
def test_a_short_time_constant_weighs_by_its_own_law(time_constant_s: float, weight: float) -> None:
    """No time constant: the average is the reading itself — no division by zero, no jump past
    the reading; a one-second constant still weighs one elapsed second by its exponential."""
    state = update_outdoor(OutdoorState(), 0.0, None, EPOCH)
    later = update_outdoor(state, 10.0, None, EPOCH + 1.0, time_constant_s=time_constant_s)
    assert later.average == pytest.approx(10.0 * weight)


# --- I13.8: a slower outdoor mean for an underfloor circuit ---

R, C, U = EmitterType.RADIATOR, EmitterType.CONVECTOR, EmitterType.UNDERFLOOR


@pytest.mark.parametrize(
    ("emitters", "expected"),
    [
        ({U}, 12 * HOUR),
        ({R, U}, 12 * HOUR),  # one floor on the circuit: the water serves it too
        ({C, U}, 12 * HOUR),
        ({R}, 3 * HOUR),
        ({C}, 3 * HOUR),
        ({R, C}, 3 * HOUR),
        (set(), 3 * HOUR),  # no room known: as for radiators
    ],
    ids=["floor", "with_radiators", "with_convectors", "radiators", "convectors", "both", "none"],
)
def test_an_underfloor_circuit_takes_the_slower_outdoor_mean(
    emitters: set[EmitterType], expected: float
) -> None:
    """I13.8: a house with a screed floor answers slowly (Kull et al. 2020: about 12 h for
    setbacks), so the curve's circuit with an underfloor room follows a 12-hour outdoor mean;
    radiators and convectors keep 3 hours (provisional, K4)."""
    assert UNDERFLOOR_TIME_CONSTANT_S == 12 * HOUR
    assert DEFAULT_TIME_CONSTANT_S == 3 * HOUR
    assert outdoor_time_constant(frozenset(emitters)) == expected


@pytest.mark.parametrize(
    ("time_constant_s", "after_an_hour"),
    [(DEFAULT_TIME_CONSTANT_S, 6.42), (UNDERFLOOR_TIME_CONSTANT_S, 5.40)],
    ids=["three_hours", "twelve_hours"],
)
def test_the_slower_mean_follows_a_mild_hour_slowly_and_a_cold_morning_at_once(
    time_constant_s: float, after_an_hour: float
) -> None:
    """I13.8: from 5 °C, an hour at 10 °C moves the effective outdoor temperature to 6.4 °C with
    3 h and to 5.4 °C with 12 h — the water stays nearer the night's; a colder reading is the
    effective at once with either: the lower of now and the mean is kept, so the water never
    follows a mild mean on a cold morning."""
    state = update_outdoor(OutdoorState(), 5.0, None, EPOCH, time_constant_s=time_constant_s)
    mild = update_outdoor(state, 10.0, None, EPOCH + HOUR, time_constant_s=time_constant_s)
    assert mild.effective == pytest.approx(after_an_hour, abs=0.005)
    cold = update_outdoor(mild, 0.0, None, EPOCH + HOUR + 60.0, time_constant_s=time_constant_s)
    assert cold.effective == 0.0
    assert cold.average is not None
    assert cold.average > 5.0  # the mean itself stays mild; the lower of the two counts


def test_after_a_short_cold_dip_the_slower_mean_reads_the_current_temperature() -> None:
    """I13.8, the other side: mild days at 10 °C, three hours at 0 °C, then 6 °C. The 3-hour mean
    fell with the dip (3.7 °C), so its curve reads less than now; the 12-hour mean kept the mild
    days (7.8 °C), so its curve reads the current 6 °C — less water than with 3 h, never less than
    the current temperature asks for."""
    effective = {}
    for time_constant_s in (DEFAULT_TIME_CONSTANT_S, UNDERFLOOR_TIME_CONSTANT_S):
        state = update_outdoor(OutdoorState(), 10.0, None, EPOCH, time_constant_s=time_constant_s)
        dip = update_outdoor(state, 0.0, None, EPOCH + 3 * HOUR, time_constant_s=time_constant_s)
        back = update_outdoor(dip, 6.0, None, EPOCH + 3 * HOUR, time_constant_s=time_constant_s)
        assert back.effective is not None
        effective[time_constant_s] = back.effective
    assert effective[DEFAULT_TIME_CONSTANT_S] == pytest.approx(3.68, abs=0.005)
    assert effective[UNDERFLOOR_TIME_CONSTANT_S] == 6.0


def test_the_slower_mean_leaves_the_one_hour_hold_as_it_is() -> None:
    """I13.8, negative: the hold of the last value when every reading is lost stays 1 hour with
    the 12-hour mean — the two values are apart. The owner's decision of 2026-11-30 ("we update
    according to the publications"): at most 1 hour, not 3 — no maker holds a reading for hours;
    a bus device declares a value lost after 5–60 min (Theben EU 1 KNX)."""
    assert DEFAULT_HOLD_S == HOUR
    slow = UNDERFLOOR_TIME_CONSTANT_S
    state = update_outdoor(OutdoorState(), 2.0, None, EPOCH, time_constant_s=slow)
    held = update_outdoor(state, None, None, EPOCH + HOUR - 1.0, time_constant_s=slow)
    assert held.source is OutdoorSource.HELD
    gone = update_outdoor(held, None, None, EPOCH + HOUR + 1.0, time_constant_s=slow)
    assert gone.source is OutdoorSource.COLD_DAY


def test_a_changed_time_constant_carries_the_mean_on() -> None:
    """I13.8: the rooms VT hands over may change the circuit's emitters while control runs; the
    mean goes on from where it stood, weighed by the new constant — no restart, no jump."""
    state = update_outdoor(OutdoorState(), 0.0, None, EPOCH)
    fast = update_outdoor(state, 10.0, None, EPOCH + HOUR)
    assert fast.average is not None
    slow = update_outdoor(
        fast, 10.0, None, EPOCH + 2 * HOUR, time_constant_s=UNDERFLOOR_TIME_CONSTANT_S
    )
    expected = fast.average + (10.0 - fast.average) * (1 - math.exp(-1 / 12))
    assert slow.average == pytest.approx(expected)


# I14.12 (the owner's decision of 2026-11-30): the curve starts from the boiler makers' usual
# slope — 0.5 where every room it serves is underfloor heating, else 1.2.
@pytest.mark.parametrize(
    ("emitters", "expected"),
    [
        ({EmitterType.UNDERFLOOR}, 0.5),
        ({EmitterType.RADIATOR}, 1.2),
        ({EmitterType.CONVECTOR}, 1.2),
        ({EmitterType.UNDERFLOOR, EmitterType.RADIATOR}, 1.2),  # a mix: the warmer
        (set(), 1.2),  # rooms not known: the warmer
    ],
)
def test_the_default_slope_follows_the_curves_rooms(
    emitters: set[EmitterType], expected: float
) -> None:
    assert default_slope(frozenset(emitters)) == expected
    assert (DEFAULT_SLOPE, DEFAULT_SLOPE_UNDERFLOOR) == (1.2, 0.5)
    assert SLOPE_BOUNDS[0] <= default_slope(frozenset(emitters)) <= SLOPE_BOUNDS[1]
    # At −15 °C outdoors: 62 °C at 1.2, 37.5 °C at 0.5 (the maxima cap the water as always).
    assert curve_of(DEFAULT_SLOPE_UNDERFLOOR, 0.0).flow(-15.0) == pytest.approx(37.5)


# --- W40: what the day's mean rests on while the sensor is left out -------------------------------
# (``docs/en/development/plans/plan-w40-outdoor-day-mean.md``, W40-D1 (a)): the weather entity's
# recorded readings alone, the same 24 hours and the same 6-hour minimum.


def _history(sensor: Series[float] | None, weather: Series[float]) -> History:
    signals = {} if sensor is None else {Signal.OUTDOOR: sensor}
    return History(signals=signals, weather=weather)


def test_a_sensor_left_out_gives_the_weathers_readings_alone() -> None:
    """The sensor stuck at 25 °C, the weather at −5 °C for the day: left out, the mean is the
    weather's; not left out, the merge as today (the sensor wins where it is known)."""
    end = 30 * HOUR
    history = _history(Series([(0.0, 25.0)]), Series([(0.0, -5.0)]))
    assert day_mean(day_mean_readings(history, left_out=True), end) == pytest.approx(-5.0)
    assert day_mean(day_mean_readings(history, left_out=False), end) == pytest.approx(25.0)


def test_not_left_out_is_the_merge_as_it_is_today() -> None:
    """The sensor's value where it is known, the weather's where it is not (P46) — the same
    series ``History.outdoor()`` gives, which this change leaves as it is."""
    end = 30 * HOUR
    sensor = Series([(6 * HOUR, 10.0), (18 * HOUR, None)])  # known for 12 h of the day
    history = _history(sensor, Series([(0.0, 0.0)]))
    merged = day_mean(day_mean_readings(history, left_out=False), end)
    assert merged == pytest.approx(day_mean(history.outdoor(), end))
    assert merged == pytest.approx((12.0 * 10.0) / 24.0)
    assert day_mean(day_mean_readings(history, left_out=True), end) == pytest.approx(0.0)
    # The merge itself is not changed by the new function (the analyses read it).
    assert history.outdoor().value_at(10 * HOUR) == 10.0
    assert history.outdoor().value_at(20 * HOUR) == 0.0


def test_left_out_without_a_sensor_series_is_the_weather_too() -> None:
    weather = Series([(0.0, 3.0)])
    for history in (_history(None, weather), _history(Series(), weather)):
        assert day_mean(day_mean_readings(history, left_out=True), 24 * HOUR) == 3.0
        assert day_mean(day_mean_readings(history, left_out=False), 24 * HOUR) == 3.0


def test_left_out_needs_the_weather_to_cover_six_hours_exactly() -> None:
    """The same minimum as before: 6 h of known weather is a mean, 5 h 59 min is not — and the
    sensor's recorded day, however long, makes up for none of it (the cold-day value then)."""
    end = 24 * HOUR
    sensor = Series([(0.0, 25.0)])  # the whole day, left out
    enough = _history(sensor, Series([(end - 6 * HOUR, -4.0)]))
    assert day_mean(day_mean_readings(enough, left_out=True), end) == pytest.approx(-4.0)
    short = _history(sensor, Series([(end - 6 * HOUR + 60.0, -4.0)]))
    assert day_mean(day_mean_readings(short, left_out=True), end) is None
    # Not left out, the sensor's day counts as it always did.
    assert day_mean(day_mean_readings(short, left_out=False), end) == pytest.approx(25.0)


def test_left_out_with_an_empty_or_unknown_weather_is_no_mean() -> None:
    end = 24 * HOUR
    sensor = Series([(0.0, 25.0)])
    assert day_mean(day_mean_readings(_history(sensor, Series()), left_out=True), end) is None
    unknown = Series([(0.0, None)])
    assert day_mean(day_mean_readings(_history(sensor, unknown), left_out=True), end) is None
    gaps = Series([(0.0, -2.0), (3 * HOUR, None), (12 * HOUR, -2.0)])  # 3 h + 12 h known
    assert day_mean(day_mean_readings(_history(sensor, gaps), left_out=True), end) == (
        pytest.approx(-2.0)
    )
    thin = Series([(0.0, -2.0), (3 * HOUR, None), (8 * HOUR, -2.0), (10 * HOUR, None)])  # 5 h known
    assert day_mean(day_mean_readings(_history(sensor, thin), left_out=True), end) is None


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf], ids=str)
def test_a_value_that_is_no_number_is_never_averaged(bad: float) -> None:
    """NaN and infinity in a series (a broken source) are not readings: the mean is that of the
    finite ones, and a mean never turns NaN or infinite."""
    end = 24 * HOUR
    weather = Series([(0.0, -4.0), (10 * HOUR, bad), (14 * HOUR, -4.0)])  # 20 h of finite ones
    result = day_mean(
        day_mean_readings(_history(Series([(0.0, 25.0)]), weather), left_out=True), end
    )
    assert result is not None
    assert math.isfinite(result)
    assert result == pytest.approx(-4.0)


def test_the_weather_mean_carries_the_curve_after_the_hour_while_the_sensor_is_left_out() -> None:
    """The mean the curve then follows is the weather's, not the stuck sensor's: with the weather
    lost, the hour held, then the weather's day (W-1's error was the sensor's own readings)."""
    history = _history(Series([(0.0, 25.0)]), Series([(0.0, -6.0), (20 * HOUR, 0.0)]))
    state = update_outdoor(OutdoorState(), None, -6.0, 0.0)
    held = update_outdoor(state, None, None, HOUR)
    assert held.source is OutdoorSource.HELD
    mean = day_mean(day_mean_readings(history, left_out=True), 24 * HOUR)
    assert mean == pytest.approx(-5.0)  # 20 h at −6 °C, 4 h at 0 °C
    lost = update_outdoor(held, None, None, HOUR + 1.0, day_mean=mean)
    assert (lost.source, lost.effective) == (OutdoorSource.AVERAGE, pytest.approx(-5.0))
