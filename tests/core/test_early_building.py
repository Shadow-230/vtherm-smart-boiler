"""W34 (``plan-w34-measured-values.md``, "Settled: the early values (A)"): the building's heat loss
and heating threshold shown early — from the third heating day — with their accuracy, and decided
by nothing.

``early_building`` (core.building) weighs every threshold between 5 and 22 °C by how likely it is
beforehand and by how well the days fit it; the value shown is the middle of what is left, its
range never narrower than ±15 %. ``early_values`` (core.daily) takes it from the kept days, each
value by its own reset. The simulations run ``sim.house_days`` with fixed seeds, fewer runs than the
plan's 200, so they keep to the plan's figures with a little room for the smaller sample.

Written from the plan and the contract, not from the code.
"""

from __future__ import annotations

import functools
import itertools
import math
import statistics
from collections.abc import Sequence
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core import building
from custom_components.vtherm_smart_boiler.core.building import (
    EARLY_CORRELATION,
    EARLY_MIN_DAYS,
    EARLY_SCATTER,
    EARLY_SCATTER_DAYS,
    EARLY_THRESHOLD_SD_K,
    MAX_USED_RANGE_SHARE,
    MIN_KNOWN_DAYS,
    MIN_OUTDOOR_SPREAD_K,
    DayPoint,
    EarlyValue,
    WaitsFor,
    early_building,
    fit_daily_load,
)
from custom_components.vtherm_smart_boiler.core.daily import DaySummary, early_values, fit_points
from custom_components.vtherm_smart_boiler.core.parameters import (
    DEFAULT_CONFIDENCE,
    MIN_CONFIDENCE,
    Estimate,
    ParameterKey,
    Source,
)
from sim.house_days import HouseDays

DAY = 86400.0
HOUR = 3600.0
LOSS = ParameterKey.LOSS_COEFFICIENT
THRESHOLD = ParameterKey.HEATING_THRESHOLD
DEFAULT_15 = Estimate(15.0, Source.DEFAULT, DEFAULT_CONFIDENCE)


def points(
    outdoors: Sequence[float],
    *,
    loss: float = 0.25,
    threshold: float = 15.0,
    gap: float = DAY,
    first: float = 0.0,
) -> list[DayPoint]:
    """Days on the line of a house: ``24 · loss · (threshold − outdoor)`` kWh, none above it."""
    return [
        DayPoint(o, 24.0 * loss * max(0.0, threshold - o), first + i * gap)
        for i, o in enumerate(outdoors)
    ]


# A spread of 11 K with warm and cold days alternating, all below 15 °C.
ZIGZAG = [2.0, 6.0, 10.0, 0.0, 8.0, 4.0, -1.0, 9.0, 5.0, 1.0, 7.0, 3.0, -1.0, 6.0, 2.0, 8.0, 0.0]


def shown(early: EarlyValue) -> bool:
    return early.value is not None


def sane(early: EarlyValue) -> None:
    """Whatever the days were: no NaN, a range around the value, a reason to wait."""
    assert isinstance(early.waits_for, WaitsFor)
    assert early.days >= 0
    assert math.isfinite(early.spread)
    assert early.spread >= 0.0
    if early.value is None:
        assert early.low is None
        assert early.high is None
        assert early.accuracy is None
        return
    assert early.low is not None
    assert early.high is not None
    assert all(math.isfinite(x) for x in (early.value, early.low, early.high))
    assert early.low <= early.value <= early.high
    assert early.accuracy is not None
    assert math.isfinite(early.accuracy)
    assert early.accuracy >= 0.0


def both(result: tuple[EarlyValue, EarlyValue]) -> tuple[EarlyValue, EarlyValue]:
    sane(result[0])
    sane(result[1])
    return result


def close(a: EarlyValue, b: EarlyValue) -> None:
    assert a.days == b.days
    assert a.waits_for == b.waits_for
    assert a.relative == b.relative
    for name in ("value", "low", "high", "spread"):
        x, y = getattr(a, name), getattr(b, name)
        if x is None or y is None:
            assert x is y, name
        else:
            assert x == pytest.approx(y, rel=1e-6, abs=1e-9), name


def test_the_fixed_values_are_the_plans() -> None:
    """3 days, 15 °C ± 2.5 K, 4 imagined days of 15 %, a correlation of 0.5."""
    assert EARLY_MIN_DAYS == 3
    assert EARLY_THRESHOLD_SD_K == 2.5
    assert EARLY_SCATTER == 0.15
    assert EARLY_SCATTER_DAYS == 4
    assert EARLY_CORRELATION == 0.5
    assert building.MIN_KNOWN_DAYS == 21  # the fit that counts is unchanged


# --- the value, its range and its days ------------------------------------------------------------


def test_nothing_from_no_days_or_one_or_two() -> None:
    """One or two days tell nothing of the house: no value for either, with the days counted so
    far and the reason to wait."""
    for count in (0, 1, 2):
        loss, threshold = both(early_building(points([2.0, 6.0, 10.0][:count]), DEFAULT_15))
        for early in (loss, threshold):
            assert early.value is None, count
            assert early.days == count
            assert early.waits_for is WaitsFor.DAYS
        assert loss.spread == (0.0 if count < 2 else 4.0)


def test_three_heating_days_give_a_value_with_its_range() -> None:
    loss, threshold = both(early_building(points([2.0, 6.0, 10.0]), DEFAULT_15))
    assert shown(loss)
    assert shown(threshold)
    assert (loss.days, threshold.days) == (3, 3)
    assert loss.spread == threshold.spread == 8.0
    assert loss.waits_for is WaitsFor.DAYS  # 3 of the 21 a fit that counts needs
    assert loss.relative is True
    assert threshold.relative is False
    assert loss.low is not None
    assert loss.high is not None
    assert loss.low <= 0.25 <= loss.high
    assert loss.value is not None
    assert 0.15 <= loss.value <= 0.4
    assert threshold.low is not None
    assert threshold.high is not None
    assert threshold.low <= 15.0 <= threshold.high
    assert 5.0 <= threshold.low
    assert threshold.high <= 22.0


def test_the_accuracy_is_the_wider_side_a_share_for_the_loss_degrees_for_the_threshold() -> None:
    loss, threshold = both(early_building(points([2.0, 6.0, 10.0, 0.0, 8.0]), DEFAULT_15))
    assert loss.value
    assert loss.low is not None
    assert loss.high is not None
    assert loss.accuracy == pytest.approx(
        max(loss.high - loss.value, loss.value - loss.low) / loss.value
    )
    assert threshold.value is not None
    assert threshold.low is not None
    assert threshold.high is not None
    assert threshold.accuracy == pytest.approx(
        max(threshold.high - threshold.value, threshold.value - threshold.low)
    )


def test_the_range_is_never_narrower_than_fifteen_percent() -> None:
    """Even with 17 days exactly on a line: the fit leaves out the sun and the rooms' setpoints,
    so ±15 % is the least it says."""
    loss, _ = both(early_building(points(ZIGZAG), DEFAULT_15))
    assert loss.accuracy is not None
    assert loss.accuracy >= 0.15 - 1e-9
    assert loss.low is not None
    assert loss.high is not None
    assert loss.low <= 0.25 <= loss.high
    assert loss.low >= 0.0


def test_more_days_narrow_the_range() -> None:
    few, _ = both(early_building(points(ZIGZAG[:4]), DEFAULT_15))
    many, _ = both(early_building(points(ZIGZAG[:16]), DEFAULT_15))
    assert few.accuracy is not None
    assert many.accuracy is not None
    assert many.accuracy < few.accuracy


def test_the_days_counted_are_the_fits_heating_days() -> None:
    """Complete days colder than the threshold in use, with heat, not held by the cut-off: two
    warm days, one cold day with no heat, one held day and four heating days — four counted."""
    days = [
        *points([2.0, 6.0, 10.0, 0.0]),
        DayPoint(18.0, 0.0, 4 * DAY),  # warmer than the threshold in use
        DayPoint(19.0, 12.0, 5 * DAY),  # warmer, with some heat: still not a heating day
        DayPoint(5.0, 0.0, 6 * DAY),  # cold, no heat
        DayPoint(3.0, 80.0, 7 * DAY, cutoff_held=True),  # the cut-off held heating off
    ]
    loss, threshold = both(early_building(days, DEFAULT_15))
    assert (loss.days, threshold.days) == (4, 4)
    assert loss.spread == 10.0


def test_only_days_warmer_than_the_threshold_give_nothing() -> None:
    days = [DayPoint(18.0, 10.0, i * DAY) for i in range(6)] + [DayPoint(20.0, 0.0, 7 * DAY)]
    loss, threshold = both(early_building(days, DEFAULT_15))
    assert (loss.days, threshold.days) == (0, 0)
    assert loss.value is None
    assert threshold.value is None
    assert loss.waits_for is WaitsFor.DAYS


def test_the_threshold_in_use_decides_which_days_are_cold() -> None:
    """Days at 13 °C are heating days under a threshold of 15 °C and not under one of 12 °C."""
    days = [DayPoint(13.0, 24.0 * 0.25 * 2.0, i * DAY) for i in range(4)]
    assert early_building(days, DEFAULT_15)[0].days == 4
    cold = Estimate(12.0, Source.MEASURED, 0.7)
    assert early_building(days, cold)[0].days == 0


def test_a_threshold_that_counts_draws_the_value_towards_it() -> None:
    """With a threshold that counts (measured, confidence 0.5 or more) the beforehand is a 2 K
    curve around it: the same days of an 18 °C house give a warmer threshold than with the
    assumed 15 °C."""
    days = points([2.0, 6.0, 10.0], threshold=18.0)
    _, assumed = both(early_building(days, DEFAULT_15))
    _, counted = both(early_building(days, Estimate(18.0, Source.MEASURED, 0.7)))
    assert assumed.value is not None
    assert counted.value is not None
    assert counted.value > assumed.value
    assert counted.value == pytest.approx(18.0, abs=2.5)


def test_the_order_of_the_days_does_not_matter_where_their_starts_are_known() -> None:
    days = points(ZIGZAG[:10])
    forward = early_building(days, DEFAULT_15)
    backward = early_building(list(reversed(days)), DEFAULT_15)
    close(forward[0], backward[0])
    close(forward[1], backward[1])


def test_days_without_their_start_are_taken_as_following_each_other() -> None:
    """No start known: each day is the day after the one before (the cautious side, correlated) —
    a value, never a crash, and not narrower than with the starts known."""
    with_start = points(ZIGZAG[:8])
    without = [DayPoint(d.outdoor_mean, d.energy_kwh) for d in with_start]
    known = both(early_building(with_start, DEFAULT_15))
    unknown = both(early_building(without, DEFAULT_15))
    assert shown(unknown[0])
    assert unknown[0].days == known[0].days == 8
    # the days here do follow each other: the same result either way
    close(known[0], unknown[0])
    close(known[1], unknown[1])


def test_days_of_23_and_25_hours_follow_each_other_like_days_of_24() -> None:
    """The clocks change: the day's start moves by 23 or 25 hours, and it is still the next day."""
    plain = points(ZIGZAG[:12])
    shifted = [
        DayPoint(
            d.outdoor_mean,
            d.energy_kwh,
            d.start + (HOUR if i % 4 == 1 else -HOUR if i % 4 == 3 else 0.0),
        )
        for i, d in enumerate(plain)
    ]
    starts = sorted(d.start for d in shifted if d.start is not None)
    assert {round((b - a) / HOUR) for a, b in itertools.pairwise(starts)} <= {23, 24, 25}
    for a, b in zip(
        early_building(plain, DEFAULT_15), early_building(shifted, DEFAULT_15), strict=True
    ):
        close(a, b)


def test_days_that_follow_each_other_count_for_less() -> None:
    """The same six days make a narrower range where a gap of weeks separates them into two
    blocks, as days that follow each other are alike."""
    days = points(ZIGZAG[:6])
    gapped = [
        replace(d, start=(d.start or 0.0) + (30 * DAY if i >= 3 else 0.0))
        for i, d in enumerate(days)
    ]
    together, apart = early_building(days, DEFAULT_15)[0], early_building(gapped, DEFAULT_15)[0]
    assert together.low is not None
    assert together.high is not None
    assert apart.low is not None
    assert apart.high is not None
    assert apart.high - apart.low <= (together.high - together.low) * (1 + 1e-9)
    assert apart.days == together.days == 6


def test_a_gap_of_weeks_is_no_crash_and_no_nan() -> None:
    days = [*points(ZIGZAG[:5]), *points(ZIGZAG[5:10], first=45 * DAY)]
    loss, threshold = both(early_building(days, DEFAULT_15))
    assert loss.days == 10
    assert shown(loss)
    assert shown(threshold)


def test_a_year_of_days_is_still_a_value() -> None:
    days = points([ZIGZAG[i % len(ZIGZAG)] for i in range(365)])
    loss, _ = both(early_building(days, DEFAULT_15))
    assert loss.days == 365
    assert loss.low is not None
    assert loss.high is not None
    assert loss.low <= 0.25 <= loss.high


def test_the_days_are_left_as_they_were() -> None:
    days = points(ZIGZAG[:9])
    before = list(days)
    early_building(days, DEFAULT_15)
    assert days == before


# --- waits_for -----------------------------------------------------------------------------------


def test_what_the_value_waits_for() -> None:
    """Under 21 heating days: days. From 21, with the outdoor means less than 8 K apart: spread.
    Else: accuracy. The boundaries are the fit's own."""
    assert MIN_KNOWN_DAYS == 21
    assert MIN_OUTDOOR_SPREAD_K == 8.0
    twenty = early_building(points([ZIGZAG[i % len(ZIGZAG)] for i in range(20)]), DEFAULT_15)[0]
    assert twenty.waits_for is WaitsFor.DAYS
    wide = early_building(points([ZIGZAG[i % len(ZIGZAG)] for i in range(21)]), DEFAULT_15)[0]
    assert wide.waits_for is WaitsFor.ACCURACY
    narrow = [4.0 + (i % 4) for i in range(25)]  # 4 K apart
    assert early_building(points(narrow), DEFAULT_15)[0].waits_for is WaitsFor.SPREAD
    just_under = [2.0 + 7.99 * (i % 2) for i in range(21)]
    assert early_building(points(just_under), DEFAULT_15)[0].waits_for is WaitsFor.SPREAD
    eight = [2.0 + 8.0 * (i % 2) for i in range(21)]
    assert early_building(points(eight), DEFAULT_15)[0].spread == 8.0
    assert early_building(points(eight), DEFAULT_15)[0].waits_for is WaitsFor.ACCURACY


def test_a_scattering_house_waits_for_accuracy_not_more_days() -> None:
    """Enough days and enough spread, but the heat has no pattern: nothing to count, and the reason
    is the accuracy."""
    noisy = [
        DayPoint(o, e, i * DAY)
        for i, (o, e) in enumerate(
            zip(
                [ZIGZAG[i % len(ZIGZAG)] for i in range(25)],
                [5.0 if i % 2 else 120.0 for i in range(25)],
                strict=True,
            )
        )
    ]
    loss, _ = both(early_building(noisy, DEFAULT_15))
    assert loss.waits_for is WaitsFor.ACCURACY
    assert loss.value is None or (loss.accuracy or 0.0) >= 0.3


# --- negative: days that cannot be true -----------------------------------------------------------

_GOOD = points(ZIGZAG[:9])
BAD_DAYS = [
    pytest.param(DayPoint(math.nan, 40.0, 20 * DAY), id="outdoor_nan"),
    pytest.param(DayPoint(math.inf, 40.0, 20 * DAY), id="outdoor_inf"),
    pytest.param(DayPoint(-math.inf, 40.0, 20 * DAY), id="outdoor_minus_inf"),
    pytest.param(DayPoint(3.0, math.nan, 20 * DAY), id="heat_nan"),
    pytest.param(DayPoint(3.0, math.inf, 20 * DAY), id="heat_inf"),
    pytest.param(DayPoint(3.0, -math.inf, 20 * DAY), id="heat_minus_inf"),
    pytest.param(DayPoint(3.0, -50.0, 20 * DAY), id="heat_negative"),
    pytest.param(DayPoint(3.0, 40.0, math.nan), id="start_nan"),
    pytest.param(DayPoint(3.0, 40.0, math.inf), id="start_inf"),
]


@pytest.mark.parametrize("bad", BAD_DAYS)
def test_a_day_that_cannot_be_true_is_no_crash_and_no_nan(bad: DayPoint) -> None:
    """Outdoor mean or heat NaN, endless or negative: no crash, no NaN anywhere in the result —
    a value from the good days or none."""
    loss, threshold = both(early_building([*_GOOD, bad], DEFAULT_15))
    assert loss.days <= 10
    assert threshold.days <= 10
    good = both(early_building(_GOOD, DEFAULT_15))
    if math.isnan(bad.outdoor_mean) or math.isnan(bad.energy_kwh) or bad.energy_kwh < 0:
        # a day that is not a number, or with negative heat, is left out: what is left is the
        # good days' result
        close(loss, good[0])
        close(threshold, good[1])


@pytest.mark.parametrize("bad", BAD_DAYS)
def test_only_bad_days_give_no_value(bad: DayPoint) -> None:
    loss, threshold = both(early_building([bad, bad, bad, bad], DEFAULT_15))
    if not (math.isfinite(bad.outdoor_mean) and math.isfinite(bad.energy_kwh)):
        assert loss.value is None
        assert threshold.value is None
        assert loss.days == 0


def test_all_days_at_one_temperature_tell_no_slope() -> None:
    """Ten days at 5 °C with the same heat: nothing to tell the loss from the threshold — no
    value, or a wide one."""
    days = [DayPoint(5.0, 72.0, i * DAY) for i in range(10)]
    loss, threshold = both(early_building(days, DEFAULT_15))
    assert loss.spread == 0.0
    assert loss.value is None or (loss.accuracy or 0.0) >= 0.3
    assert threshold.value is None or (threshold.accuracy or 0.0) >= 1.0
    assert loss.waits_for is WaitsFor.DAYS


def test_heat_that_falls_with_the_cold_is_no_heating_load() -> None:
    """The colder the day, the less heat: no value, or a wide one — never a confident figure."""
    days = [DayPoint(float(o), 20.0 + 8.0 * o, i * DAY) for i, o in enumerate(range(0, 10))]
    loss, _ = both(early_building(days, DEFAULT_15))
    assert loss.value is None or (loss.accuracy or 0.0) >= 0.3


def test_one_huge_day_is_no_crash() -> None:
    days = [*points(ZIGZAG[:9]), DayPoint(4.0, 1e9, 10 * DAY)]
    loss, threshold = both(early_building(days, DEFAULT_15))
    assert loss.days >= 9
    if threshold.value is not None:
        assert 5.0 <= threshold.value <= 22.0


def test_the_threshold_stays_inside_its_plausible_range() -> None:
    """A house whose days point at a threshold above 22 °C or below 5 °C: the early range stays
    inside the parameter's plausible bounds."""
    for true in (3.0, 4.0, 24.0, 28.0):
        outdoors = (
            [-8.0, -6.0, -4.0, -2.0, 0.0, 2.0]
            if true < 15.0
            else [8.0, 9.0, 10.0, 11.0, 12.0, 13.0]
        )
        _, threshold = both(early_building(points(outdoors, threshold=true), DEFAULT_15))
        if threshold.value is not None:
            assert threshold.low is not None
            assert threshold.high is not None
            assert 5.0 - 1e-9 <= threshold.low <= threshold.value <= threshold.high <= 22.0 + 1e-9


# --- the days a reset leaves out (core.daily) ----------------------------------------------------


def kept(
    outdoors: Sequence[float],
    *,
    first: int = 0,
    loss: float = 0.25,
    threshold: float = 15.0,
    hours: float | Sequence[float] = 24.0,
    cutoff: Sequence[int] = (),
) -> list[DaySummary]:
    """Kept days from day ``first``: the heat of a house, a day of ``hours`` hours (a sequence:
    each day's own, the start following the last end)."""
    lengths = [hours] * len(outdoors) if isinstance(hours, int | float) else list(hours)
    start = first * DAY
    days = []
    for i, (o, h) in enumerate(zip(outdoors, lengths, strict=True)):
        length = h * HOUR
        heat = 24.0 * loss * max(0.0, threshold - o) * h / 24.0
        days.append(
            replace(
                DaySummary.empty(start, start + length),
                observed_s=length,
                outdoor_mean=o,
                heat_kwh=heat,
                cutoff_held=i in cutoff,
            )
        )
        start += length
    return days


def test_early_values_come_for_both_values_even_with_no_days() -> None:
    for days in ([], kept([5.0])):
        found = early_values(days, DEFAULT_15)
        assert set(found) == {LOSS, THRESHOLD}
        assert found[LOSS].value is None
        assert found[THRESHOLD].value is None
        assert found[LOSS].days == len(days)
        assert found[THRESHOLD].days == len(days)
        assert found[LOSS].waits_for is WaitsFor.DAYS


def test_early_values_are_the_early_building_of_the_kept_days_fit_points() -> None:
    days = kept(ZIGZAG[:10])
    found = early_values(days, DEFAULT_15)
    loss, threshold = early_building(fit_points(days), DEFAULT_15)
    close(found[LOSS], loss)
    close(found[THRESHOLD], threshold)
    assert found[LOSS].relative is True
    assert found[THRESHOLD].relative is False


def test_days_of_23_and_25_hours_count_as_whole_days() -> None:
    """The clocks change: a day of 23 or 25 hours holds 23/24 or 25/24 of a day's heat, and counts
    as a whole day of heating."""
    plain = early_values(kept(ZIGZAG[:8]), DEFAULT_15)
    odd = early_values(kept(ZIGZAG[:8], hours=[24, 23, 24, 25, 24, 24, 23, 25]), DEFAULT_15)
    for key in (LOSS, THRESHOLD):
        close(plain[key], odd[key])


def test_a_day_the_cutoff_held_is_left_out_whole() -> None:
    clean = early_values(kept(ZIGZAG[:8]), DEFAULT_15)
    with_held = kept(ZIGZAG[:8])
    with_held.insert(
        3, replace(with_held[3], start=40 * DAY, end=41 * DAY, cutoff_held=True, heat_kwh=500.0)
    )
    found = early_values(with_held, DEFAULT_15)
    for key in (LOSS, THRESHOLD):
        close(clean[key], found[key])
    held_only = early_values(kept([2.0, 6.0, 10.0], cutoff=[1]), DEFAULT_15)
    assert held_only[LOSS].days == 2
    assert held_only[LOSS].value is None


def test_days_missing_their_outdoor_heat_or_most_of_their_time_are_left_out() -> None:
    days = kept(ZIGZAG[:8])
    broken = [
        replace(days[0], outdoor_mean=None),
        replace(days[1], heat_kwh=None),
        replace(days[2], observed_s=0.5 * DAY),  # seen for half of it only
        *days[3:],
    ]
    found = early_values(broken, DEFAULT_15)
    assert found[LOSS].days == 5
    assert found[THRESHOLD].days == 5
    assert shown(found[LOSS])


def test_each_value_is_taken_from_the_days_after_its_own_reset() -> None:
    """The loss reset at day 3: it counts the days from then on only (a day that starts at that
    moment too); the threshold, not reset, counts them all."""
    days = kept(ZIGZAG[:8])
    found = early_values(days, DEFAULT_15, {LOSS: 3 * DAY})
    assert found[LOSS].days == 5
    assert found[THRESHOLD].days == 8
    other = early_values(days, DEFAULT_15, {THRESHOLD: 5 * DAY})
    assert other[LOSS].days == 8
    assert other[THRESHOLD].days == 3
    after = early_values(days, DEFAULT_15, {LOSS: 5 * DAY, THRESHOLD: 6 * DAY})
    assert (after[LOSS].days, after[THRESHOLD].days) == (3, 2)
    assert not shown(after[THRESHOLD])  # two days tell nothing
    unchanged = early_values(days, DEFAULT_15, {})
    assert unchanged[LOSS].days == 8


def test_a_reset_ahead_of_every_day_leaves_nothing_to_show() -> None:
    """A reset in the future (the clock set back, days ahead of now): no day starts after it, so
    no value — and no crash. The other value is untouched."""
    days = kept(ZIGZAG[:8])
    found = early_values(days, DEFAULT_15, {LOSS: 400 * DAY})
    assert found[LOSS].days == 0
    assert found[LOSS].value is None
    assert found[LOSS].waits_for is WaitsFor.DAYS
    assert found[THRESHOLD].days == 8
    assert shown(found[THRESHOLD])


@pytest.mark.parametrize("moment", [math.nan, math.inf, -math.inf])
def test_a_reset_moment_that_is_not_a_time_is_no_crash(moment: float) -> None:
    found = early_values(kept(ZIGZAG[:8]), DEFAULT_15, {LOSS: moment})
    sane(found[LOSS])
    sane(found[THRESHOLD])
    assert found[THRESHOLD].days == 8


def test_early_values_leave_the_reset_moments_alone() -> None:
    since = {LOSS: 3 * DAY}
    early_values(kept(ZIGZAG[:8]), DEFAULT_15, since)
    assert since == {LOSS: 3 * DAY}


def test_early_values_change_nothing_a_fit_says() -> None:
    """The early value is a figure beside the fit, never in its place: the fit of the same days is
    the fit it was."""
    days = kept(ZIGZAG[:17])
    points_ = fit_points(days)
    before = fit_daily_load(points_, DEFAULT_15)
    early_values(days, DEFAULT_15)
    assert fit_daily_load(points_, DEFAULT_15) == before


# --- the plan's simulations: sim.house_days, fixed seeds ----------------------------------------

HOUSES = {
    "sixteen": HouseDays(),
    "noisy": HouseDays(error_share=0.2),
    "eighteen": HouseDays(gains_kw=0.3),
    "twelve": HouseDays(gains_kw=1.8),
    "ten": HouseDays(gains_kw=2.3, mean_outdoor=2.0),
}
BETWEEN_12_AND_18 = ("sixteen", "noisy", "eighteen", "twelve")
STEPS = (3, 5, 9, 14, 21)
RUNS = 60


@functools.cache
def study(name: str) -> dict[int, list[tuple[EarlyValue, EarlyValue]]]:
    house = HOUSES[name]
    out: dict[int, list[tuple[EarlyValue, EarlyValue]]] = {n: [] for n in STEPS}
    for seed in range(RUNS):
        days = house.days(21, seed)
        for n in STEPS:
            out[n].append(early_building(days[:n], DEFAULT_15))
    return out


def pooled(names: Sequence[str], n: int) -> list[tuple[EarlyValue, EarlyValue]]:
    return [pair for name in names for pair in study(name)[n]]


def coverage(names: Sequence[str], n: int) -> float:
    loss = [pair[0] for pair in pooled(names, n) if pair[0].value is not None]
    assert len(loss) >= 0.5 * RUNS * len(names)
    inside = sum(
        1 for e in loss if e.low is not None and e.high is not None and e.low <= 0.25 <= e.high
    )
    return inside / len(loss)


@pytest.mark.parametrize("n", STEPS)
def test_the_true_loss_is_inside_the_range_for_thresholds_12_to_18(n: int) -> None:
    """The plan's table: 96 to 100 % of runs hold the truth at every step, from 3 days to 21 —
    here the four houses together, at least 95 %."""
    assert coverage(BETWEEN_12_AND_18, n) >= 0.95


@pytest.mark.parametrize("n", STEPS)
def test_the_true_loss_is_inside_the_range_for_a_passive_house_too(n: int) -> None:
    """A threshold of 10 °C, at the edge of the prior: the plan says 86 to 94 % of 200 runs (at
    least 85 %); with 60 runs the bar leaves room for the smaller sample."""
    assert coverage(("ten",), n) >= 0.75


@pytest.mark.parametrize(("n", "least"), [(3, 0.6), (5, 0.8), (9, 0.9), (14, 0.97), (21, 0.99)])
def test_a_value_is_shown_in_most_runs_and_in_all_from_two_weeks(n: int, least: float) -> None:
    """76–86 % of runs at 3 days, 92–97 % at 5, 98–100 % at 9, all at 14 and 21 (the plan); the
    rest are weeks too mild or too even — range of ±100 % or wider, no value."""
    pairs = pooled(tuple(HOUSES), n)
    assert sum(1 for pair in pairs if shown(pair[0])) / len(pairs) >= least


@pytest.mark.parametrize("name", list(HOUSES))
def test_the_middle_range_is_narrower_at_each_step(name: str) -> None:
    middles = []
    for n in STEPS:
        widths = [pair[0].accuracy for pair in study(name)[n] if pair[0].accuracy is not None]
        assert len(widths) >= 20
        middles.append(statistics.median(widths))
    assert all(a > b for a, b in itertools.pairwise(middles)), middles
    assert middles[0] < 1.0
    assert middles[-1] <= 0.5  # at 21 days a range that counts


def test_the_threshold_range_is_in_kelvin_and_narrows() -> None:
    """About 10 K wide at 3 days and 6 K at 21 (the plan): it says little at first."""
    widths = {}
    for n in (3, 21):
        found = [
            high - low
            for pair in pooled(tuple(HOUSES), n)
            if (low := pair[1].low) is not None and (high := pair[1].high) is not None
        ]
        assert found
        widths[n] = statistics.median(found)
    assert 5.0 <= widths[3] <= 17.0
    assert widths[21] < widths[3]
    assert widths[21] <= 10.0
    assert all(pair[1].relative is False for pair in pooled(tuple(HOUSES), 21))


def _counting_fit_inside(name: str) -> tuple[int, int]:
    counted = inside = 0
    for seed in range(40):
        days = HOUSES[name].days(28, seed)
        fit = fit_daily_load(days, DEFAULT_15)
        if fit is None or fit.loss is None:
            continue
        if (
            fit.loss.confidence < MIN_CONFIDENCE
            or (fit.loss.range_share or 1.0) > MAX_USED_RANGE_SHARE
        ):
            continue
        loss, _ = early_building(days, DEFAULT_15)
        assert loss.low is not None
        assert loss.high is not None
        counted += 1
        inside += loss.low <= fit.loss.value <= loss.high
    return counted, inside


def test_where_the_fit_counts_it_lies_inside_the_early_range() -> None:
    """The hand-over needs no rule of its own: the early value draws towards the fit as days come,
    and where the fit begins to count it lies in the early range in at least 95 % of runs."""
    counted = inside = 0
    for name in HOUSES:
        c, i = _counting_fit_inside(name)
        counted += c
        inside += i
    assert counted >= 10
    assert inside >= 0.95 * counted


def test_the_simulations_are_the_same_every_run() -> None:
    house = HOUSES["sixteen"]
    first = early_building(house.days(9, 3), DEFAULT_15)
    again = early_building(house.days(9, 3), DEFAULT_15)
    assert first == again


# --- what an early value is not ------------------------------------------------------------------


def test_an_early_value_is_not_an_estimate_a_parameter_can_hold() -> None:
    """The early values travel apart: they are not ``Estimate`` and carry no source, so nothing
    that asks the parameters for a value can get one."""
    loss, threshold = early_building(points(ZIGZAG[:6]), DEFAULT_15)
    for early in (loss, threshold):
        assert not isinstance(early, Estimate)
        assert not hasattr(early, "confidence")
