"""Metrics: cycle statistics, condensing share, degree-days, gas and outdoor bins."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.cycles import (
    Burn,
    BurnKind,
    ClassifiedBurn,
    DhwInputs,
    classify_burns,
    find_burns,
)
from custom_components.vtherm_smart_boiler.core.metrics import (
    DHW_KINDS,
    MIN_DEGREE_DAYS,
    UNKNOWN_KINDS,
    Consumption,
    DegreeDays,
    ModulationScale,
    Share,
    binned_cycle_stats,
    condensing_share,
    cycle_stats,
    degree_days,
    integrate_rate,
    meter_consumption,
    meter_rise,
    outdoor_bins,
    per_degree_day,
    rate_at,
)
from custom_components.vtherm_smart_boiler.core.series import Series, known_duration

MIN = 60.0
HOUR = 3600.0
DAY = 86400.0


def ch(start_min: float, end_min: float, seen: bool = True) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start_min * MIN, end_min * MIN, seen, seen), BurnKind.CH, 1.0)


def dhw(start_min: float, end_min: float) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start_min * MIN, end_min * MIN, True, True), BurnKind.DHW, 1.0)


def test_cycle_stats_for_heating() -> None:
    burns = [ch(0, 5), ch(20, 40), ch(60, 68), dhw(80, 100), ch(110, 120, seen=False)]
    stats = cycle_stats(burns, observed_s=2 * HOUR)
    assert stats.starts == 3
    assert stats.starts_per_hour == pytest.approx(1.5)
    assert stats.complete_burns == 3
    assert stats.median_burn_s == 8 * MIN
    assert stats.p10_burn_s == 5 * MIN
    assert stats.p90_burn_s == 20 * MIN
    assert stats.short_burns == 2
    assert stats.short_burn_share == pytest.approx(2 / 3)
    assert stats.burn_s == 43 * MIN


def test_cycle_stats_for_dhw_and_empty() -> None:
    burns = [ch(0, 5), dhw(80, 100)]
    assert cycle_stats(burns, HOUR, kinds=DHW_KINDS).starts == 1
    empty = cycle_stats([], 0.0)
    assert empty.starts_per_hour is None
    assert empty.median_burn_s is None
    assert empty.short_burn_share is None


def test_the_median_burn_of_an_even_count_is_the_mean_of_the_two_middle_ones() -> None:
    """I22.13: the page calls it the median — of 4, 6, 10 and 20 minutes that is 8, not the
    lower middle 6; of an odd count the middle burn itself; one burn, that burn. The 10th and
    90th percentiles stay the nearest rank."""
    even = cycle_stats([ch(0, 4), ch(10, 16), ch(20, 30), ch(40, 60)], observed_s=2 * HOUR)
    assert even.median_burn_s == 8 * MIN
    assert (even.p10_burn_s, even.p90_burn_s) == (4 * MIN, 20 * MIN)
    odd = cycle_stats([ch(0, 4), ch(10, 16), ch(20, 30)], observed_s=HOUR)
    assert odd.median_burn_s == 6 * MIN
    assert cycle_stats([ch(0, 7)], observed_s=HOUR).median_burn_s == 7 * MIN


def test_burns_of_unknown_kind_are_counted_apart() -> None:
    """W2: a burn that may have heated hot water does not count as a heating start."""
    unknown = ClassifiedBurn(Burn(0, 20 * MIN, True, True), BurnKind.UNKNOWN, 0.0)
    assert cycle_stats([unknown], HOUR).starts == 0
    assert cycle_stats([unknown], HOUR, UNKNOWN_KINDS).starts == 1


def test_condensing_share_uses_known_return_during_heating_burns() -> None:
    return_temp = Series([(0, 40.0), (5 * MIN, 58.0), (10 * MIN, None)])
    burns = [ch(0, 20), dhw(0, 20)]
    share = condensing_share(return_temp, burns)
    assert share.basis_s == 10 * MIN
    assert share.value == pytest.approx(0.5)
    assert condensing_share(Series[float](), burns).value is None


def test_degree_days_integrate_over_known_time() -> None:
    outdoor = Series([(0, 5.0), (DAY / 2, 25.0), (DAY, None)])
    days = degree_days(outdoor, base=15.0, start=0.0, end=2 * DAY)
    assert days.value == pytest.approx(5.0)  # 10 K for half a day, nothing above the base
    assert days.coverage == pytest.approx(0.5)
    assert days.estimated_total() is None  # too little coverage
    assert days.estimated_total(min_coverage=0.5) == pytest.approx(10.0)


def test_meter_consumption_with_reset_and_gap() -> None:
    meter = Series([(0, 100.0), (10, 102.5), (20, None), (30, 104.0), (40, 1.0), (50, 1.5)])
    assert meter_consumption(meter, 0, 60) == Consumption(pytest.approx(5.5), True)


def test_meter_consumption_completeness() -> None:
    meter = Series([(10, 100.0), (20, 101.0)])
    assert meter_consumption(meter, 0, 30) == Consumption(1.0, False)  # unknown at start
    tail_gap = Series([(0, 100.0), (20, None)])
    assert meter_consumption(tail_gap, 0, 30) == Consumption(0.0, False)
    assert meter_consumption(Series([(0, None)]), 0, 30) is None


@pytest.mark.parametrize(
    ("modulation", "scale", "expected"),
    [
        (0.0, ModulationScale.RANGE, 1.0),
        (50.0, ModulationScale.RANGE, 2.0),
        (100.0, ModulationScale.RANGE, 3.0),
        (150.0, ModulationScale.RANGE, 3.0),
        (10.0, ModulationScale.CAPACITY, 1.0),
        (50.0, ModulationScale.CAPACITY, 1.5),
    ],
)
def test_rate_at(modulation: float, scale: ModulationScale, expected: float) -> None:
    assert rate_at(modulation, at_min=1.0, at_max=3.0, scale=scale) == pytest.approx(expected)


def test_integrate_rate_while_burning() -> None:
    flame = Series([(0, True), (HOUR, False), (2 * HOUR, True), (3 * HOUR, False)])
    modulation = Series([(0, 0.0), (2 * HOUR, 100.0)])
    result = integrate_rate(flame, modulation, 1.0, 3.0, ModulationScale.RANGE, 0, 4 * HOUR)
    assert result == Consumption(pytest.approx(4.0), True)


def test_integrate_rate_marks_unknown_modulation() -> None:
    flame = Series([(0, True), (HOUR, False)])
    modulation = Series([(0, 50.0), (HOUR / 2, None)])
    result = integrate_rate(flame, modulation, 1.0, 3.0, ModulationScale.RANGE, 0, HOUR)
    assert result == Consumption(pytest.approx(1.0), False)


def test_per_degree_day() -> None:
    full = DegreeDays(10.0, DAY, DAY)
    assert per_degree_day(25.0, full) == pytest.approx(2.5)
    assert per_degree_day(25.0, DegreeDays(0.1, DAY, DAY)) is None
    assert per_degree_day(25.0, DegreeDays(10.0, DAY / 4, DAY)) is None


def test_outdoor_bins() -> None:
    outdoor = Series([(0, -3.0), (10, 2.0), (20, None), (30, -1.0)])
    bins = outdoor_bins(outdoor, 0, 40, width=5.0)
    assert [(b.low, b.intervals) for b in bins] == [(-5.0, ((0, 10), (30, 40))), (0.0, ((10, 20),))]


def test_binned_cycle_stats_attribute_burns_by_start() -> None:
    flame = Series(
        [(0, False), (10 * MIN, True), (15 * MIN, False), (70 * MIN, True), (100 * MIN, False)]
    )
    outdoor = Series([(0, 8.0), (HOUR, -2.0)])
    burns = classify_burns(
        find_burns(flame, 0, 2 * HOUR), DhwInputs(dhw_active=Series([(0, False)]))
    )
    stats = binned_cycle_stats(burns, flame, outdoor, 0, 2 * HOUR)
    assert set(stats) == {5.0, -5.0}
    assert stats[5.0].starts == 1
    assert stats[5.0].median_burn_s == 5 * MIN
    assert stats[5.0].observed_s == known_duration(flame, 0, HOUR)
    assert stats[-5.0].starts == 1
    assert stats[-5.0].median_burn_s == 30 * MIN


def test_starts_per_hour_count_the_hours_with_heating() -> None:
    """P49: four starts within one hour of an otherwise quiet day are four an hour, not a
    sixth of one."""
    burns = [ch(600 + 15 * k, 600 + 15 * k + 5) for k in range(4)]
    stats = cycle_stats(burns, observed_s=DAY)
    assert stats.active_s == HOUR
    assert stats.starts_per_hour == pytest.approx(4.0)
    assert cycle_stats([], observed_s=DAY).starts_per_hour is None


def test_a_small_meter_drop_is_no_reset() -> None:
    """P45: a meter that steps back a little (a correction, rounding) did not restart from zero:
    adding its whole reading would count years of gas at once. P-97: nor does its way back up
    count again — only a rise above the highest reading does."""
    meter = Series([(0, 1000.0), (10, 999.9), (20, 1001.0)])
    assert meter_consumption(meter, 0, 30) == Consumption(pytest.approx(1.0), True)
    reset = Series([(0, 1000.0), (10, 5.0), (20, 7.0)])
    assert meter_consumption(reset, 0, 30) == Consumption(pytest.approx(7.0), True)


def test_one_rule_for_a_meter_rise() -> None:
    """P-97: one function says what a new reading adds — above the highest reading so far, the
    difference; a small step back, nothing (the mark stays); below 90 % of the mark, a reset:
    counted from zero (PB-19). The first reading adds nothing."""
    assert meter_rise(None, 100.0) == (0.0, 100.0)
    assert meter_rise(100.0, 99.9) == (0.0, 100.0)
    assert meter_rise(100.0, 100.0) == (0.0, 100.0)
    rise, high = meter_rise(100.0, 100.2)
    assert (rise, high) == (pytest.approx(0.2), 100.2)
    assert meter_rise(100.0, 5.0) == (5.0, 5.0)  # restarted from zero
    assert meter_rise(100.0, 90.0) == (0.0, 100.0)  # 90 % exactly: a step back
    assert meter_rise(100.0, 89.9) == (89.9, 89.9)  # below: a reset


def test_a_reset_first_seen_above_a_tenth_is_a_reset() -> None:
    """PB-19: a daily meter read hourly (or Home Assistant down over midnight) is first seen
    after its reset well above a tenth of the old reading; the rest of the day still counts."""
    daily = Series([(0, 20.0), (10, 24.0), (20, 3.0), (30, 5.0)])
    assert meter_consumption(daily, 0, 40) == Consumption(pytest.approx(9.0), True)


# --- Mutation testing (2026-10-12): window edges, gaps, burn order and boundary values ---


def test_a_burn_starting_at_the_window_start_is_counted_in_it() -> None:
    """P-83: a burn starting exactly at the window's start is that window's — its start and its
    length count there."""
    stats = cycle_stats([ch(60, 70)], HOUR, window=(HOUR, 2 * HOUR))
    assert (stats.starts, stats.complete_burns, stats.burn_s) == (1, 1, 10 * MIN)


def test_burn_time_across_the_window_end_counts_only_inside() -> None:
    """Negative: a burn running past the window's end adds only its time inside — half a second
    is half a second, not more."""
    burn = ClassifiedBurn(Burn(HOUR - 0.5, HOUR + 5 * MIN, True, True), BurnKind.CH, 1.0)
    assert cycle_stats([burn], HOUR, window=(0.0, HOUR)).burn_s == 0.5


def test_a_burn_of_exactly_the_short_limit_is_not_short() -> None:
    """Negative: a short burn is one under the limit; a burn of exactly the limit is not."""
    stats = cycle_stats([ch(0, 10), ch(20, 29)], HOUR, short_burn_s=10 * MIN)
    assert stats.short_burns == 1


def test_condensing_share_goes_on_past_a_dhw_burn_and_a_return_gap() -> None:
    """Negative: a hot-water burn before a heating burn, or the return unknown at a heating
    burn's start, leaves out only that part — the rest of the heating burn time still counts."""
    return_temp = Series([(0, 40.0), (20 * MIN, None), (25 * MIN, 40.0)])
    assert condensing_share(return_temp, [dhw(0, 10), ch(20, 30)]) == Share(1.0, 5 * MIN)


def test_a_return_at_the_threshold_is_not_condensing() -> None:
    """Negative: condensing is a return below the threshold; exactly at it, it is not."""
    share = condensing_share(Series([(0, 55.0)]), [ch(0, 20)], threshold=55.0)
    assert share == Share(0.0, 20 * MIN)


def test_one_second_of_known_return_is_a_basis() -> None:
    """Any burn time with the return known gives a share; only none at all gives none."""
    share = condensing_share(Series([(0, 40.0)]), [ch(0, 20)], window=(0.0, 1.0))
    assert share == Share(1.0, 1.0)


@pytest.mark.parametrize(
    ("high", "value", "expected"),
    [
        (100.0, 0.0, (0.0, 0.0)),  # restarted from zero: nothing counted yet
        (100.0, 0.5, (0.5, 0.5)),  # restarted: what it counted since
        (1.0, 0.5, (0.5, 0.5)),  # a small meter's reset is a reset too
        (0.0, -0.5, (0.0, 0.0)),  # below a zero mark: no reset, nothing counts, the mark stays
    ],
)
def test_a_meter_reset_counts_from_zero_at_any_mark(
    high: float, value: float, expected: tuple[float, float]
) -> None:
    """PB-19: a reading below 90 % of a positive mark is a meter restarted from zero and adds
    what it reads, nothing more; under a mark of zero there is no reset."""
    assert meter_rise(high, value) == expected


def test_a_meter_unknown_at_the_window_end_is_incomplete() -> None:
    """Negative: the consumption is complete only with the meter known at both ends — known at
    the start and in between but not at the end, it is not; known throughout, it is."""
    meter = Series([(0, 100.0), (10, 101.0), (20, None)])
    assert meter_consumption(meter, 0, 30) == Consumption(1.0, False)
    assert meter_consumption(Series([(0, 100.0)]), 0, 30) == Consumption(0.0, True)


def test_integrate_rate_goes_on_after_unknown_modulation() -> None:
    """Negative: modulation unknown for the first part of a burn leaves out only that part; the
    rest of the burn still counts, and the result is incomplete."""
    flame = Series([(0, True), (HOUR, False)])
    modulation = Series([(0, None), (HOUR / 2, 50.0)])
    result = integrate_rate(flame, modulation, 1.0, 3.0, ModulationScale.RANGE, 0, HOUR)
    assert result == Consumption(pytest.approx(1.0), False)


def test_gas_per_degree_day_at_exactly_the_minimum_degree_days() -> None:
    """Gas per degree-day means nothing below MIN_DEGREE_DAYS; exactly that much is enough."""
    days = DegreeDays(MIN_DEGREE_DAYS, DAY, DAY)
    assert per_degree_day(1.0, days) == pytest.approx(1.0 / MIN_DEGREE_DAYS)


def test_outdoor_bins_carry_their_width() -> None:
    """Each bin says its range, ``[low, low + width)``."""
    bins = outdoor_bins(Series([(0, 7.0)]), 0, 10, width=2.0)
    assert [(b.low, b.width) for b in bins] == [(6.0, 2.0)]


def test_binned_cycle_stats_use_the_short_burn_limit_given() -> None:
    """The short-burn limit given holds in every outdoor bin too."""
    flame = Series([(0, False), (10 * MIN, True), (18 * MIN, False)])
    stats = binned_cycle_stats(
        [ch(10, 18)], flame, Series([(0, 8.0)]), 0, HOUR, short_burn_s=5 * MIN
    )
    assert stats[5.0].short_burns == 0


def test_a_burn_starting_as_the_outdoor_bin_changes_belongs_to_the_new_bin() -> None:
    """Negative: a burn starting at the very moment the outdoor temperature moves to another
    bin belongs to that bin only — never also to the one before, never lost."""
    flame = Series([(0, False), (HOUR, True), (HOUR + 10 * MIN, False)])
    outdoor = Series([(0, 8.0), (HOUR, -2.0)])
    stats = binned_cycle_stats([ch(60, 70)], flame, outdoor, 0, 2 * HOUR)
    assert (stats[5.0].starts, stats[-5.0].starts) == (0, 1)


def test_burns_under_three_minutes_are_counted_beside_the_short_ones() -> None:
    """I13.5: a burn under 3 minutes counts apart; one of exactly 3 minutes does not. The share
    is over the complete burns, or over the burns a basis names (days kept before did not count
    them)."""
    burns = [ch(0, 2), ch(10, 13), ch(20, 22.5), ch(30, 45)]
    stats = cycle_stats(burns, observed_s=HOUR)
    assert (stats.very_short_burns, stats.complete_burns) == (2, 4)
    assert stats.very_short_burn_share == pytest.approx(0.5)
    assert replace(stats, very_short_basis=8).very_short_burn_share == pytest.approx(0.25)
    assert replace(stats, very_short_basis=0).very_short_burn_share is None
    assert cycle_stats([], 0.0).very_short_burn_share is None


def test_the_condensing_return_follows_the_fuel() -> None:
    """I14.14: no field — fuel oil condenses below 47 °C (its dew point 47.0 °C), LPG below
    51 °C (51.4 °C); natural gas, and a boiler whose fuel is not said, below 55 °C (55.6 °C):
    the cautious line, which reads an LPG boiler's share high, never low."""
    from custom_components.vtherm_smart_boiler.core.metrics import condensing_return_for

    assert condensing_return_for("oil") == 47.0
    assert condensing_return_for("lpg") == 51.0
    for source in ("gas", "other", None, "electric"):
        assert condensing_return_for(source) == 55.0


def test_the_return_stats_give_the_share_and_the_mean_over_known_heating_burn_time() -> None:
    """The mean return during heating burns, over the same known time as the condensing share
    (SAP 10.2 rates a boiler by its return): 10 minutes at 40 °C and 10 at 60 °C, a hot-water
    burn and an unknown stretch left out. Nothing known: no share, no mean."""
    from custom_components.vtherm_smart_boiler.core.metrics import ReturnStats, return_stats

    return_temp = Series([(0, 40.0), (10 * MIN, 60.0), (20 * MIN, None), (30 * MIN, 30.0)])
    found = return_stats(return_temp, [ch(0, 25), dhw(30, 40)])
    assert found == ReturnStats(10 * MIN, 20 * MIN, 40.0 * 10 * MIN + 60.0 * 10 * MIN)
    assert found.mean == pytest.approx(50.0)
    assert found.share == Share(0.5, 20 * MIN)
    nothing = return_stats(Series[float](), [ch(0, 25)])
    assert (nothing.mean, nothing.share) == (None, Share(None, 0.0))


def test_the_shortest_vt_cycle_follows_the_fuel() -> None:
    """The owner's decision of 2026-11-30 ("we update according to the publications"): the
    rooms VT switches on and off are warned under a 10-min cycle for gas, 20 min for fuel oil —
    Honeywell's DT90: gas boilers 6 cycles an hour with 1 min minimum on and off, oil 3 an hour
    with 4 min. The user guide suggests VT's minimal activation of 60 s and 240 s. Any other
    source, and one not said, keeps gas's, as before."""
    from custom_components.vtherm_smart_boiler.core.metrics import CycleAdvice, cycle_advice_for

    assert cycle_advice_for("oil") == CycleAdvice(shortest_cycle_min=20.0, min_on_s=240.0)
    for source in ("gas", "lpg", "other", None, "electric", 3):
        assert cycle_advice_for(source) == CycleAdvice(shortest_cycle_min=10.0, min_on_s=60.0)
