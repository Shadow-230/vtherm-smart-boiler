"""Alarms with hysteresis and early warnings from window trends."""

from __future__ import annotations

import math
from dataclasses import replace
from itertools import pairwise
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import (
    ALARM_HOLD_S,
    BASELINE_WINDOW,
    CALL,
    CIRCUIT_NOT_MEASURED,
    COUNTER_RISES_PER_DAY,
    DEFAULT_FLUE_RISE_K,
    DEFAULT_FREQUENT_STARTS_PER_HOUR,
    FLUE_GAS_CONDENSING_BAND,
    FLUE_RISE_UNKNOWN_POWER_K,
    HELD,
    HOT_WATER_UNKNOWN,
    LAST_DAY,
    LOW_FLOW_HOLD_S,
    MIN_RECENT_PRESSURE,
    MIN_TREND_SAMPLES,
    NO_FLOW_READING,
    NO_ZONE_DATA,
    PRESSURE_HIGH_HYSTERESIS_BAR,
    RECENT_WINDOW,
    SUSTAINED_S,
    SUSTAINED_STARTS_PER_HOUR,
    UNKNOWN_HOLD_S,
    UNKNOWN_INPUT,
    UNSTABLE_BURNS_PER_CALL,
    WEEK,
    WEEKS,
    Alarm,
    AlarmKind,
    Band,
    Level,
    PressureSample,
    Shortfall,
    Trend,
    add_water_band,
    banded_alarm,
    burns_follow_call,
    circuit_flow,
    circuit_too_hot,
    compare_windows,
    counter_limit,
    counter_rises,
    day_median,
    days_with_rises,
    either_drift,
    flue_excess_samples,
    flue_gas_rising,
    frequent_starts,
    hysteresis_samples,
    low_flow,
    modulation_band,
    pressure_alarms,
    pressure_high_band,
    pressure_samples,
    pressure_slope,
    pressure_trend,
    settle,
    slow_hysteresis_drift,
    starts_limit,
    trend_warning,
    unstable_ignition,
)
from custom_components.vtherm_smart_boiler.core.cycles import Burn, BurnKind, ClassifiedBurn
from custom_components.vtherm_smart_boiler.core.installation import Circuit, CircuitControl
from custom_components.vtherm_smart_boiler.core.readings import ZONE_OPEN, ZoneState
from custom_components.vtherm_smart_boiler.core.series import Series

MIN = 60.0
HOUR = 3600.0
DAY = 86400.0
LOW = AlarmKind.PRESSURE_LOW
HIGH = AlarmKind.PRESSURE_HIGH
# A sample band — no default exists since decision 13 of 0.2.3 (SB-18).
HIGH_BAND = Band(warning=2.5, alarm=2.8, rising=True, hysteresis=PRESSURE_HIGH_HYSTERESIS_BAR)
ADD_WATER = add_water_band(0.8)  # a threshold the user entered from the boiler's manual


def settled(kind: AlarmKind, values: list[float | None], band: Band, step: float = MIN) -> Alarm:
    """The alarm after ``values``, one reading every ``step`` seconds from 0."""
    alarm: Alarm | None = None
    for index, value in enumerate(values):
        alarm = banded_alarm(kind, value, band, alarm, index * step)
    assert alarm is not None
    return alarm


def test_the_add_water_band_has_one_level_and_no_default() -> None:
    """Y1: the 1.0 / 0.7 bar band is gone; one optional threshold from the boiler's manual gives
    one level, the alarm level, with 0.1 bar of hysteresis."""
    assert ADD_WATER == Band(warning=None, alarm=0.8, rising=False, hysteresis=0.1)
    from custom_components.vtherm_smart_boiler.core import alarms

    assert not hasattr(alarms, "PRESSURE_LOW_BAND")


def test_levels_at_once_and_after_five_minutes() -> None:
    """The warning level shows at once; the alarm level only once the value has stayed beyond
    the alarm limit for five minutes of known readings (decision 7)."""
    assert ALARM_HOLD_S == 300.0
    ok = banded_alarm(HIGH, 2.0, HIGH_BAND, None, 0.0)
    assert (ok.active, ok.level, ok.value, ok.known_at) == (False, None, 2.0, 0.0)
    warning = banded_alarm(HIGH, 2.6, HIGH_BAND, None, 0.0)
    assert (warning.active, warning.level, warning.limit) == (True, Level.WARNING, 2.5)
    early = banded_alarm(HIGH, 2.9, HIGH_BAND, None, 0.0)
    assert (early.active, early.level) == (True, Level.WARNING)  # not five minutes yet
    flue = settled(AlarmKind.FLUE_GAS_HIGH, [105.0] * 6, FLUE_GAS_CONDENSING_BAND)
    assert (flue.level, flue.limit) == (Level.ALARM, 100.0)


def test_the_alarm_level_needs_five_minutes_of_known_readings() -> None:
    """2.9 bar known: a warning for 4 min 59 s, the alarm at 5 min. A ``None`` in between
    restarts the count."""
    alarm = banded_alarm(HIGH, 2.9, HIGH_BAND, None, 0.0)
    assert alarm.level is Level.WARNING
    before = banded_alarm(HIGH, 2.9, HIGH_BAND, alarm, 299.0)
    assert before.level is Level.WARNING
    assert banded_alarm(HIGH, 2.9, HIGH_BAND, before, 300.0).level is Level.ALARM
    gap = banded_alarm(HIGH, None, HIGH_BAND, alarm, 120.0)
    assert (gap.active, gap.reason) == (True, HELD)
    again = banded_alarm(HIGH, 2.9, HIGH_BAND, gap, 180.0)
    assert banded_alarm(HIGH, 2.9, HIGH_BAND, again, 479.0).level is Level.WARNING
    assert banded_alarm(HIGH, 2.9, HIGH_BAND, again, 480.0).level is Level.ALARM


def test_an_unknown_input_holds_the_alarm_one_hour_then_is_unknown() -> None:
    """S-16, question 9: pressure_high active at 2.9 bar; the value unknown for 59 min — still
    active, reason ``held``; for 61 min — unknown (``active is None``), and it stays unknown
    until a known reading comes. An inactive alarm is held alike: off for the hour, then
    unknown, never "OK" for good."""
    assert UNKNOWN_HOLD_S == 3600.0
    active = settled(HIGH, [2.9] * 6, HIGH_BAND)
    known = active.known_at
    assert known == 5 * MIN
    held = banded_alarm(HIGH, None, HIGH_BAND, active, known + 59 * MIN)
    assert (held.active, held.reason, held.level) == (True, HELD, Level.ALARM)
    gone = banded_alarm(HIGH, None, HIGH_BAND, held, known + 61 * MIN)
    assert gone.active is None
    assert gone.reason == UNKNOWN_INPUT
    later = banded_alarm(HIGH, None, HIGH_BAND, gone, known + 5 * HOUR)
    assert later.active is None
    back = banded_alarm(HIGH, 2.0, HIGH_BAND, later, known + 6 * HOUR)
    assert (back.active, back.reason) == (False, None)
    ok = banded_alarm(HIGH, 2.0, HIGH_BAND, None, 0.0)
    held_ok = banded_alarm(HIGH, None, HIGH_BAND, ok, 59 * MIN)
    assert (held_ok.active, held_ok.reason) == (False, HELD)
    assert banded_alarm(HIGH, None, HIGH_BAND, held_ok, 61 * MIN).active is None


def test_an_input_unknown_from_the_start_is_unknown_at_once() -> None:
    """Negative: no reading ever — unknown at once, never "OK"; for a count or a trend too."""
    for kind, band in ((HIGH, HIGH_BAND), (LOW, ADD_WATER)):
        alarm = banded_alarm(kind, None, band, None, 0.0)
        assert alarm.active is None
        assert alarm.reason == UNKNOWN_INPUT
    assert frequent_starts([], HOUR, known_s=0.0).active is None
    assert unstable_ignition([], DAY, known_s=0.0).active is None
    assert (
        settle(trend_warning(AlarmKind.PRESSURE_FALLING, None, 0.2, -1), None, 0.0).active is None
    )


def test_a_level_clears_only_past_the_hysteresis() -> None:
    """P64: an active level clears only once the value is back past its limit by the
    hysteresis — from the alarm to the warning as from the warning to none."""
    alarm = settled(HIGH, [2.9] * 6, HIGH_BAND)
    assert alarm.level is Level.ALARM
    assert banded_alarm(HIGH, 2.75, HIGH_BAND, alarm, 6 * MIN).level is Level.ALARM
    warning = banded_alarm(HIGH, 2.65, HIGH_BAND, alarm, 6 * MIN)
    assert warning.level is Level.WARNING
    assert banded_alarm(HIGH, 2.45, HIGH_BAND, warning, 7 * MIN).active
    assert not banded_alarm(HIGH, 2.35, HIGH_BAND, warning, 7 * MIN).active
    assert not banded_alarm(HIGH, 2.45, HIGH_BAND, None, 0.0).active
    off = Band(warning=None, alarm=None, rising=True, hysteresis=1.0)
    assert not banded_alarm(AlarmKind.FLUE_GAS_HIGH, 500.0, off, None, 0.0).active


def test_low_pressure_has_no_default_threshold() -> None:
    """Y1: without an "add water" threshold no low-pressure alarm is computed at all, however
    low the pressure; the high-pressure alarm still is."""
    alarms = pressure_alarms(0.3, None, HIGH_BAND, {}, 0.0)
    assert LOW not in alarms
    assert alarms[HIGH].active is False


def test_add_water_after_five_minutes_below_the_threshold() -> None:
    """A threshold of 0.8 bar: 0.75 bar for 4 min — still off; for 5 min — on, at the alarm
    level. It clears only above the threshold + 0.1 bar."""
    alarms: dict[AlarmKind, Alarm] = {}
    for minute in range(5):
        alarms = pressure_alarms(0.75, 0.8, HIGH_BAND, alarms, minute * MIN)
        assert alarms[LOW].active is False, minute
    alarms = pressure_alarms(0.75, 0.8, HIGH_BAND, alarms, 5 * MIN)
    low = alarms[LOW]
    assert (low.active, low.level, low.value, low.limit) == (True, Level.ALARM, 0.75, 0.8)
    alarms = pressure_alarms(0.85, 0.8, HIGH_BAND, alarms, 6 * MIN)
    assert alarms[LOW].active
    alarms = pressure_alarms(0.95, 0.8, HIGH_BAND, alarms, 7 * MIN)
    assert alarms[LOW].active is False


def test_zero_bar_is_a_reading_below_any_threshold() -> None:
    """P-17: 0.0 bar reaches the core as a reading where the source is not the gateway's — a
    failed or empty system shows, after the five minutes."""
    alarm = settled(LOW, [1.5, *[0.0] * 6], ADD_WATER)
    assert (alarm.active, alarm.level, alarm.value) == (True, Level.ALARM, 0.0)


def burn(start_min: float, minutes: float, kind: BurnKind = BurnKind.CH) -> ClassifiedBurn:
    start = start_min * MIN
    return ClassifiedBurn(Burn(start, start + minutes * MIN, True, True), kind, 1.0)


def starts(count: int) -> list[ClassifiedBurn]:
    """``count`` complete heating burns started within the hour before ``HOUR``."""
    return [burn(60 - (i + 1) * 4, 1) for i in range(count)]


def short_burns(count: int) -> list[ClassifiedBurn]:
    """``count`` burns of 30 s a minute apart within the day before ``DAY`` — one cluster, so
    their count is the largest in one call."""
    return [burn(i, 0.5) for i in range(count)]


def test_frequent_starts_in_the_last_hour() -> None:
    burns = [burn(i * 4, 2) for i in range(15)]  # a start every 4 minutes
    alarm = frequent_starts(burns, now=HOUR)
    assert alarm.active
    assert alarm.value == 15
    assert alarm.known_at == HOUR
    assert not frequent_starts(burns[:5], now=HOUR).active


def spread_starts(count: int, hours: float = 3.0) -> list[ClassifiedBurn]:
    """``count`` complete heating burns spread evenly over the ``hours`` before ``SUSTAINED_END``,
    each a minute long."""
    step = hours * 60.0 / count
    return [
        ClassifiedBurn(Burn(start, start + MIN, True, True), BurnKind.CH, 1.0)
        for i in range(count)
        for start in (SUSTAINED_END - hours * HOUR + i * step * MIN + 1.0,)
    ]


SUSTAINED_END = 4 * HOUR


def test_starts_above_six_an_hour_for_three_hours_are_a_warning() -> None:
    """K4 (the user's decision of 2026-11-17): more than 6 starts an hour over the last 3 h —
    gas boilers' TPI design value (UK room-thermostat manuals; Bennett 2019) — is a warning,
    showing the hourly mean against 6, while no single hour passes the user's limit; 18 in
    3 h is not."""
    alarm = frequent_starts(spread_starts(20), SUSTAINED_END, 12)
    assert alarm.active is True
    assert alarm.level is Level.WARNING
    assert alarm.value == pytest.approx(20 / 3)
    assert alarm.limit == SUSTAINED_STARTS_PER_HOUR == 6
    assert SUSTAINED_S == 3 * HOUR
    calm = frequent_starts(spread_starts(18), SUSTAINED_END, 12)
    assert (calm.active, calm.level, calm.value, calm.limit) == (False, None, 6.0, 12.0)


def test_the_hour_above_the_limit_is_the_alarm_over_a_sustained_warning() -> None:
    """The user's limit within one hour stays the alarm (K4: the level ``alarm``), whatever the
    3 hours show: 13 more starts in the last hour on top of a sustained 20."""
    burst = [
        ClassifiedBurn(Burn(start, start + 30.0, True, True), BurnKind.CH, 1.0)
        for i in range(13)
        for start in (SUSTAINED_END - (i + 1) * 4 * MIN,)
    ]
    alarm = frequent_starts([*spread_starts(20), *burst], SUSTAINED_END, 12)
    assert (alarm.active, alarm.level, alarm.limit) == (True, Level.ALARM, 12.0)
    assert alarm.value is not None
    assert alarm.value > 12


def test_the_sustained_warning_clears_two_starts_below_its_bar() -> None:
    """P-82, as the count alarms: on above 18 in 3 h, held at 17, gone at 16."""
    shown = []
    alarm: Alarm | None = None
    for count in (19, 17, 16):
        alarm = frequent_starts(spread_starts(count), SUSTAINED_END, 12, alarm)
        shown.append(alarm.active)
    assert shown == [True, True, False]


def test_the_sustained_warning_needs_the_flame_known_for_half_of_its_three_hours() -> None:
    """Y1: with the flame known for under half of the 3 h, the warning is not judged — the hour
    still is."""
    blind = frequent_starts(spread_starts(20), SUSTAINED_END, 12, sustained_known_s=1.4 * HOUR)
    assert (blind.active, blind.level) == (False, None)
    seen = frequent_starts(spread_starts(20), SUSTAINED_END, 12, sustained_known_s=1.5 * HOUR)
    assert seen.level is Level.WARNING


def test_frequent_starts_clears_two_below_its_limit() -> None:
    """P-82: limit 12 — 13, then 12, 11, then 10 starts an hour: on, on, on, off; 12 without it
    on before does not raise it."""
    alarm: Alarm | None = None
    shown = []
    for count in (13, 12, 11, 10):
        alarm = frequent_starts(starts(count), HOUR, 12, alarm)
        shown.append(alarm.active)
    assert shown == [True, True, True, False]
    assert frequent_starts(starts(12), HOUR, 12, None).active is False


def test_unstable_ignition_counts_very_short_complete_burns() -> None:
    """The owner's decision of 2026-11-30: 3 or more burns under a minute in one call for heat;
    2 are not."""
    burns = [*short_burns(12), burn(200, 20)]
    alarm = unstable_ignition(burns, now=DAY)
    assert alarm.active
    assert (alarm.value, alarm.limit, alarm.basis) == (12, UNSTABLE_BURNS_PER_CALL, CALL)
    assert unstable_ignition(burns[:3], now=DAY).active
    assert not unstable_ignition(burns[:2], now=DAY).active


def test_a_counter_rises_by_its_steps_up_and_a_reset_counts_nothing() -> None:
    """I14.14: a cumulative counter's rise over a window — its value at the window's start
    included — summed step by step; a fall (a reset, a wrap at 65535) counts nothing and the
    count goes on from the new value; unknown readings are skipped; no known value: unknown."""
    series = Series([(0.0, 100.0), (HOUR, 101.0), (2 * HOUR, None), (3 * HOUR, 103.0)])
    assert counter_rises(series, HOUR / 2, DAY) == 3
    reset = Series([(0.0, 65534.0), (HOUR, 65535.0), (2 * HOUR, 0.0), (3 * HOUR, 2.0)])
    assert counter_rises(reset, 0.0, DAY) == 3
    # A count shown as 0 for a moment, then back: only what lies above its earlier value.
    blip = Series([(0.0, 120.0), (HOUR, 0.0), (2 * HOUR, 120.0), (3 * HOUR, 121.0)])
    assert counter_rises(blip, 0.0, DAY) == 1
    assert counter_rises(Series([(0.0, 7.0)]), HOUR, DAY) == 0
    assert counter_rises(Series(), 0.0, DAY) is None
    assert counter_rises(Series([(0.0, None)]), 0.0, DAY) is None


def hourly(values: list[float | None], first: float = HOUR) -> Series[float]:
    """A counter read once an hour from ``first`` on; ``None`` an unknown reading."""
    return Series([(first + i * HOUR, value) for i, value in enumerate(values)])


# The rule of the 2026-12-24 spec (W32): the count's mark — the highest count that still stands —
# and what each step up adds; each case: the readings, and the rises as (index of the reading
# that rose, by how much).
COUNT_CASES = [
    pytest.param([2, 3, 0, 2, 0, 2], [(1, 1), (3, 2)], id="a_restart_then_a_gateway_0"),
    pytest.param([3, 0, 1, 2, 3], [(2, 1), (3, 1), (4, 1)], id="a_new_count_reaching_the_old_mark"),
    pytest.param([3, 0, 2, 0, 3], [(2, 2), (4, 1)], id="above_the_new_mark_only"),
    pytest.param([3, 0, 2, 0, 0, 2, 4], [(2, 2), (6, 2)], id="two_gateway_0_in_a_row"),
    pytest.param([120, 0, 120, 121], [(3, 1)], id="a_0_for_a_moment_then_the_count_again"),
    pytest.param([3, 0, 5], [(2, 2)], id="above_the_old_mark_after_0"),
    pytest.param([3, None, 0, None, 3], [], id="unknown_between_is_skipped"),
    pytest.param([65534, 65535, 0, 2], [(1, 1), (3, 2)], id="a_wrap_at_65535"),
    pytest.param([2, 3, 0, 1, 0, 1], [(1, 1), (3, 1)], id="two_rises_over_a_restart"),
    pytest.param([2, 3, 0, 1, 2], [(1, 1), (3, 1), (4, 1)], id="three_rises_over_a_restart"),
    pytest.param([3, 0, 3], [], id="not_told_apart_the_same_count_shown_again"),
    pytest.param([5, 5, 5], [], id="steady"),
    pytest.param([0, 0, 0], [], id="steady_at_0"),
    pytest.param([4, 3, 2, 1], [], id="only_falling"),
    pytest.param([0, 2, 3], [(1, 2), (2, 1)], id="from_0_whole_steps"),
    pytest.param([None, 3, 0, 1], [(3, 1)], id="the_first_known_value_starts_the_mark"),
    pytest.param([500, 3, 0, 3], [], id="a_lower_count_then_a_gateway_0"),
    pytest.param([500, 3, 0, 5], [(3, 2)], id="above_the_lower_count_after_a_gateway_0"),
    pytest.param([500, 3, 0, 2], [(3, 2)], id="a_lower_count_started_again"),
    pytest.param([500, 3, 4], [(2, 1)], id="a_rise_from_a_lower_count"),
    pytest.param([12, 9000, 12, 0, 12], [(1, 8988)], id="a_false_high_reading_then_a_gateway_0"),
]


@pytest.mark.parametrize(("values", "found"), COUNT_CASES)
def test_a_count_that_starts_again_at_the_boiler_forgets_the_count_before(
    values: list[float | None], found: list[tuple[int, int]]
) -> None:
    """W32: the highest count that still stands is the mark. A step up from below it to it or
    above counts only what lies above; one that stays below it is a count started again — the
    whole step counts and the old count is forgotten; a step down counts nothing."""
    from custom_components.vtherm_smart_boiler.core.alarms import _rises

    series = hourly(values)
    expected = [(HOUR + index * HOUR, float(by)) for index, by in found]
    assert _rises(series, 0.0, DAY) == expected
    assert counter_rises(series, 0.0, DAY) == sum(by for _index, by in found)


def test_the_count_before_the_window_does_not_count_in_it() -> None:
    """W32: 2, 3, 0, 2, 0, 2 over its whole is 3; from the 0 on, only the first 2 rises. The
    count that stood before the window is known in it: a window that begins at a 0 does not take
    the count read back for a rise."""
    series = hourly([2, 3, 0, 2, 0, 2], first=0.0)
    assert counter_rises(series, 0.0, DAY) == 3
    assert counter_rises(series, 2.5 * HOUR, DAY) == 2  # 0 standing, then 2, 0, 2
    assert counter_rises(series, 1.5 * HOUR, DAY) == 2  # 3 standing, 0, 2 started again, 0, 2
    assert counter_rises(series, 3.5 * HOUR, DAY) == 0  # 2 standing, then 0, 2: the mark again
    assert counter_rises(series, 4.5 * HOUR, DAY) == 0  # 0 standing, then 2: the count read back


def test_a_gateways_0_is_no_rise_a_day_after_it_either() -> None:
    """A gateway restarted: the count of 12 reads 0 for a minute, then 12 again. A day later, as
    the day's window begins within that minute, it is no rise and no alarm, as at any other
    moment; a failed start after the count is back counts, there too."""
    back = Series([(0.0, 12.0), (HOUR, 0.0), (HOUR + 60, 12.0)])
    risen = Series([(0.0, 12.0), (HOUR, 0.0), (HOUR + 60, 12.0), (5 * HOUR, 15.0)])
    for start in (HOUR - 1, HOUR, HOUR + 30, HOUR + 59, HOUR + 60, HOUR + 61):
        now = start + DAY
        assert counter_rises(back, start, now) == 0, start
        assert unstable_ignition([], now, counters=[back]).active is False, start
        assert counter_rises(risen, start, now) == 3, start
        alarm = unstable_ignition([], now, counters=[risen])
        assert (alarm.active, alarm.value, alarm.basis) == (True, 3.0, LAST_DAY), start
    # A count that did start again at the boiler: what it counted since is a rise, as before.
    again = Series([(0.0, 12.0), (HOUR, 0.0), (HOUR + 60, 3.0)])
    assert counter_rises(again, HOUR + 30, HOUR + 30 + DAY) == 3


def test_a_gateways_0_is_no_rise_a_week_after_it_either() -> None:
    """The same over the 7 days of the page's count and of the warning, and once the history is
    cut within that 0, as the monitor cuts it: nothing rose on any day."""
    for start in (HOUR - 1, HOUR, HOUR + 30, HOUR + 59, HOUR + 60, HOUR + 61):
        for cut in (None, 0.0, HOUR + 30):
            back = Series([(0.0, 12.0), (HOUR, 0.0), (HOUR + 60, 12.0)])
            if cut is not None:
                back.drop_before(cut)
            now = start + 7 * DAY
            assert counter_rises(back, start, now) == 0, (start, cut)
            assert days_with_rises([back], now) == 0, (start, cut)


def test_the_first_count_after_an_opening_0_is_no_rise() -> None:
    """A gateway just added shows 0 until the boiler first answers: the boiler's count of years
    is then its first count, not 500 failed starts and an alarm. What it rises by after that
    counts, and so does a rise from a 0 known for an hour: a boiler that never failed before."""
    added = Series([(HOUR, 0.0), (HOUR + 60, 500.0)])
    assert counter_rises(added, 0.0, DAY) == 0
    assert days_with_rises([added], DAY) == 0
    assert unstable_ignition([], DAY, counters=[added]).active is False
    risen = Series([(HOUR, 0.0), (HOUR + 60, 500.0), (5 * HOUR, 503.0)])
    assert counter_rises(risen, 0.0, DAY) == 3
    # A 0 known for a minute, then not known for hours: still the gateway's.
    lost = Series([(HOUR, 0.0), (HOUR + 60, None), (9 * HOUR, 500.0)])
    assert counter_rises(lost, 0.0, DAY) == 0
    for known_s, rose in ((HOUR - 1, 0), (HOUR, 3), (5 * HOUR, 3)):
        never = Series([(HOUR, 0.0), (HOUR + known_s, 3.0)])
        assert counter_rises(never, 0.0, DAY) == rose, known_s
    # Only the 0 it opens with: a count seen before it is the one that stands.
    assert counter_rises(Series([(0.0, 2.0), (HOUR, 0.0), (HOUR + 60, 5.0)]), 0.0, DAY) == 3


def test_a_count_not_known_as_the_window_begins_starts_at_its_first_known_value() -> None:
    """What the count did while it was not known, before the window's first known value, is no
    rise of the window; from that value on every step is."""
    gap = Series([(0.0, 3.0), (HOUR, None), (30 * HOUR, 5.0), (31 * HOUR, 6.0)])
    assert counter_rises(gap, 10 * HOUR, 34 * HOUR) == 1
    assert counter_rises(gap, HOUR / 2, 34 * HOUR) == 3  # known at its start: 3, then 5, then 6
    assert counter_rises(gap, 10 * HOUR, 20 * HOUR) is None


def test_a_count_with_nothing_known_between_its_readings_counts_none() -> None:
    """W32: unknown readings are skipped, not read as 0: 3, unknown, 0, unknown, 3 rose 0 times;
    no known value at all is still unknown."""
    assert counter_rises(hourly([3, None, 0, None, 3]), 0.0, DAY) == 0
    assert counter_rises(hourly([None, None]), 0.0, DAY) is None


def test_the_days_with_rises_follow_the_true_rises_only() -> None:
    """W32: the day of each true rise counts, and a step up the rule takes for the count shown
    again is no rise: 3, 0, 1, 2, 3 on three days is 3 days (the step onto 3 was lost before); 2,
    3, 0, 2, 0, 2 is 2 days (the last 2 was counted again before)."""
    now = 10 * DAY
    stepped = Series(
        [
            (now - back * DAY, float(value))
            for back, value in zip((4.5, 4.4, 4.3, 3.5, 2.5), (3, 0, 1, 2, 3), strict=True)
        ]
    )
    assert days_with_rises([stepped], now) == 3
    again = Series(
        [
            (now - back * DAY, float(value))
            for back, value in zip((6.5, 5.5, 4.5, 3.5, 2.5, 1.5), (2, 3, 0, 2, 0, 2), strict=True)
        ]
    )
    assert days_with_rises([again], now) == 2
    assert days_with_rises([Series([(now - 3 * DAY, 3.0), (now - 2 * DAY, None)])], now) == 0
    assert days_with_rises([], now) == 0


def test_a_restart_of_the_counts_raises_no_false_alarm_and_true_rises_raise_it() -> None:
    """W32: 2, 3, 0, 1, 0, 1 in a day is 2 rises — no alarm (3 were found before); 3, 0, 1, 2, 3
    and 2, 3, 0, 2, 0, 2 are 3 true rises — the alarm, with the day's true number."""
    quiet = unstable_ignition([], now=DAY, counters=[hourly([2, 3, 0, 1, 0, 1])])
    assert quiet.active is False
    assert quiet.value == 2.0
    assert quiet.level is None
    for values in ([3, 0, 1, 2, 3], [2, 3, 0, 2, 0, 2]):
        alarm = unstable_ignition([], now=DAY, counters=[hourly(list(values))])
        assert alarm.active is True, values
        assert (alarm.value, alarm.limit, alarm.basis) == (3.0, 2.0, LAST_DAY), values
        assert alarm.level is Level.ALARM
    # The larger of the two counts is judged; the short burns do not outvote the boiler's own.
    both = unstable_ignition(
        short_burns(12),
        now=DAY,
        counters=[hourly([2, 3, 0, 1, 0, 1]), hourly([0, 1, 1, 1, 1, 1])],
    )
    assert both.active is False
    assert both.value == 2.0


def test_with_the_boilers_counters_unstable_ignition_judges_their_rises() -> None:
    """I14.14: with the boiler's own counts of unsuccessful starts or flame losses mapped, the
    larger rise of the day is judged — more than ``COUNTER_RISES_PER_DAY``, 3 or more, is the
    alarm (the owner's decision of 2026-11-30) — whatever the short burns; a counter with no
    known value in the day leaves the short burns to judge."""
    assert COUNTER_RISES_PER_DAY == 2
    steady = Series([(0.0, 10.0)])
    rising = Series([(0.0, 10.0), (HOUR, 13.0)])
    burns = short_burns(12)
    quiet = unstable_ignition(burns, now=DAY, counters=[steady])
    assert quiet.active is False  # 12 short burns, yet the boiler counted no failed start
    assert quiet.value == 0
    alarm = unstable_ignition([], now=DAY, counters=[steady, rising])
    assert alarm.active is True
    assert (alarm.value, alarm.limit, alarm.basis) == (3.0, 2.0, LAST_DAY)
    assert alarm.level is Level.ALARM
    blank = unstable_ignition(burns, now=DAY, counters=[Series()])
    assert blank.active is True  # judged by the short burns, as without counters
    assert blank.value == 12


def test_a_short_hot_water_burn_is_no_unstable_ignition() -> None:
    """I14.14: a combi's short burn for a tap opened a moment — classified as hot water — lost
    no flame: it does not count, though heat was called and the heating flow stood short of its
    setpoint; an unknown kind still counts, as before."""
    tap = [
        ClassifiedBurn(Burn(i * 600.0, i * 600.0 + 40.0, True, True), BurnKind.DHW, 1.0)
        for i in range(12)
    ]
    assert unstable_ignition(tap, now=DAY).value == 0
    unknown = [
        ClassifiedBurn(Burn(i * 60.0, i * 60.0 + 40.0, True, True), BurnKind.UNKNOWN, 0.5)
        for i in range(12)
    ]
    assert unstable_ignition(unknown, now=DAY).value == 12


def test_unstable_ignition_clears_two_below_its_limit() -> None:
    """P-82: limit 10 — 11, then 10, 9, then 8 short burns a day: on, on, on, off."""
    alarm: Alarm | None = None
    shown = []
    for count in (11, 10, 9, 8):
        alarm = unstable_ignition(short_burns(count), DAY, limit=10, previous=alarm)
        shown.append(alarm.active)
    assert shown == [True, True, True, False]
    assert unstable_ignition(short_burns(10), DAY, limit=10).active is False


def test_a_count_alarm_clears_at_zero_at_the_smallest_limits() -> None:
    """PB-63: at limit 1 the alarm cleared never (its clear level −1), at limit 2 only at 0;
    the clear level is never below 0 — limit 1 and 2: on, on at 1, off at 0."""
    for limit in (1, 2):
        alarm: Alarm | None = None
        shown = []
        for count in (3, 1, 0):
            alarm = unstable_ignition(short_burns(count), DAY, limit=limit, previous=alarm)
            shown.append(alarm.active)
        assert shown == [True, True, False]
    assert frequent_starts(starts(0), HOUR, 1, None).active is False


def test_a_short_burn_ending_at_its_setpoint_is_not_unstable() -> None:
    """P-81: a 40 s burn that ends with the flow within 2 K of the CH setpoint then in force
    ended on the boiler's own hysteresis — not counted; one ending 10 K below lost its flame.
    Flow or setpoint mapped but unknown at the burn's end: not counted."""
    burns = [ClassifiedBurn(Burn(0.0, 40.0, True, True), BurnKind.CH, 1.0)]
    setpoint = Series([(-HOUR, 50.0)])
    reached = Series([(-HOUR, 30.0), (30.0, 48.0)])  # 48 >= 50 - 2 at its end
    assert unstable_ignition(burns, DAY, flow=reached, setpoint=setpoint).value == 0
    short = Series([(-HOUR, 30.0), (30.0, 40.0)])  # 10 K below
    assert unstable_ignition(burns, DAY, flow=short, setpoint=setpoint).value == 1
    unknown = Series([(-HOUR, 30.0), (30.0, None)])
    assert unstable_ignition(burns, DAY, flow=unknown, setpoint=setpoint).value == 0
    no_setpoint = Series([(-HOUR, None)])
    assert unstable_ignition(burns, DAY, flow=short, setpoint=no_setpoint).value == 0


def test_a_burn_ending_2_k_under_its_setpoint_as_read_reached_it() -> None:
    """I16.1: readings in tenths — 32.2 − 2 is 30.200000000000003 in binary: a flow of 30.2 is
    exactly 2 K under, as read, so the burn reached its setpoint (``READING_TOLERANCE_K``).
    Negative: 30.1 did not."""
    assert 30.2 < 32.2 - 2.0
    burns = [ClassifiedBurn(Burn(0.0, 40.0, True, True), BurnKind.CH, 1.0)]
    setpoint = Series([(-HOUR, 32.2)])
    as_read = Series([(-HOUR, 20.0), (30.0, 30.2)])
    assert unstable_ignition(burns, DAY, flow=as_read, setpoint=setpoint).value == 0
    under = Series([(-HOUR, 20.0), (30.0, 30.1)])
    assert unstable_ignition(burns, DAY, flow=under, setpoint=setpoint).value == 1


def test_unstable_ignition_without_flow_or_setpoint_counts_as_before() -> None:
    """Negative: flow and CH setpoint not mapped — every short burn counts, as before Y1, and
    the feature is degraded, naming what is missing."""
    from custom_components.vtherm_smart_boiler.core.signal_check import (
        Feature,
        FeatureStatus,
        features,
    )
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    burns = short_burns(12)
    assert unstable_ignition(burns, DAY).value == 12
    short = Series([(-HOUR, 30.0)])
    assert unstable_ignition(burns, DAY, flow=short).value == 12  # the setpoint not mapped
    state = features(frozenset({Signal.FLAME}), False, False)[Feature.UNSTABLE_IGNITION]
    assert state.status is FeatureStatus.DEGRADED
    assert state.missing == (Signal.FLOW, Signal.CH_SETPOINT)
    full = features(frozenset({Signal.FLAME, Signal.FLOW, Signal.CH_SETPOINT}), False, False)
    assert full[Feature.UNSTABLE_IGNITION].status is FeatureStatus.AVAILABLE
    none = features(frozenset(), False, False)[Feature.UNSTABLE_IGNITION]
    assert (none.status, none.missing) == (FeatureStatus.INACTIVE, (Signal.FLAME,))


def test_counting_alarms_need_the_flame_known_for_half_their_window() -> None:
    """Y1: the flame known for less than half the hour (the day) — the count cannot be judged:
    its last state is held for an hour, then unknown."""
    active = frequent_starts(starts(13), HOUR, 12, None, known_s=HOUR)
    assert active.active
    half = frequent_starts(starts(13), HOUR + MIN, 12, active, known_s=0.5 * HOUR)
    assert half.active  # half known: judged
    assert half.reason is None
    held = frequent_starts([], HOUR + 2 * MIN, 12, half, known_s=0.49 * HOUR)
    assert (held.active, held.reason) == (True, HELD)
    gone = frequent_starts([], HOUR + 2 * MIN + HOUR, 12, held, known_s=0.0)
    assert (gone.active, gone.reason) == (None, UNKNOWN_INPUT)
    day = unstable_ignition(short_burns(12), DAY, known_s=0.4 * DAY)
    assert (day.active, day.reason) == (None, UNKNOWN_INPUT)


def test_trend_comparison_needs_enough_samples() -> None:
    assert compare_windows([1.0] * 5, [2.0] * 30) is None
    trend = compare_windows([1.5] * 30, [1.2] * 30)
    assert trend == Trend(1.5, 1.2)
    assert trend.change == pytest.approx(-0.3)


def test_trend_warning_direction() -> None:
    falling = trend_warning(AlarmKind.PRESSURE_FALLING, Trend(1.5, 1.2), 0.2, direction=-1)
    assert falling.active
    assert not trend_warning(AlarmKind.PRESSURE_FALLING, Trend(1.2, 1.5), 0.2, -1).active
    drift = trend_warning(AlarmKind.HYSTERESIS_DRIFT, Trend(10.0, 6.0), 3.0, direction=0)
    assert drift.active
    unknown = trend_warning(AlarmKind.FLUE_GAS_RISING, None, 5.0, 1)
    assert (unknown.active, unknown.reason) == (None, UNKNOWN_INPUT)  # never "OK" (S-16)


def test_a_trend_that_cannot_be_judged_is_held_then_unknown() -> None:
    """S-16 for the trends: a trend known active, then without enough samples — held an hour,
    then unknown."""
    kind = AlarmKind.PRESSURE_FALLING
    known = settle(trend_warning(kind, Trend(1.5, 1.2), 0.2, -1), None, 0.0)
    assert (known.active, known.known_at) == (True, 0.0)
    held = settle(trend_warning(kind, None, 0.2, -1), known, 30 * MIN)
    assert (held.active, held.reason) == (True, HELD)
    gone = settle(trend_warning(kind, None, 0.2, -1), held, HOUR)
    assert (gone.active, gone.reason) == (None, UNKNOWN_INPUT)


def quiet_series(start: float, end: float, flow_at, pressure_at, step: float = 10 * MIN):
    """Flame known off throughout; flow and pressure given every ``step`` from ``start``."""
    times = [start + i * step for i in range(math.ceil((end - start) / step))]
    flame = Series([(start - HOUR, False)])
    flow = Series([(t, flow_at(t)) for t in times])
    pressure = Series([(t, pressure_at(t, flow_at(t))) for t in times])
    return pressure, flame, flow


NOW = 8 * DAY
BASELINE = (0.0, NOW - 4 * DAY)


def warm_flow(t: float) -> float:
    """Heating water that never drops below 35 °C: 35 to 60 °C over a 6-hour cycle."""
    return 47.5 + 12.5 * math.sin(2 * math.pi * t / (6 * HOUR))


def test_pressure_samples_need_the_flame_off_for_ten_minutes() -> None:
    """Samples every 10 min where the flame has been known off for the 10 min before, and
    pressure and flow are known."""
    flame = Series([(-HOUR, False), (HOUR, True), (HOUR + 30 * MIN, False)])
    flow = Series([(-HOUR, 40.0)])
    pressure = Series([(-HOUR, 1.5), (3 * HOUR, None)])
    samples = pressure_samples(pressure, flame, flow, 0.0, 4 * HOUR)
    times = [s.t for s in samples]
    assert 0.0 in times
    assert HOUR not in times  # the flame came on at that moment
    assert HOUR + 30 * MIN not in times  # off only just now
    assert HOUR + 40 * MIN in times  # off for the ten minutes before
    assert all(t < 3 * HOUR for t in times)  # the pressure unknown from 3 h
    unknown_flame = Series([(-HOUR, None)])
    assert pressure_samples(pressure, unknown_flame, flow, 0.0, 4 * HOUR) == []


def test_the_pressure_trend_sees_a_leak_with_warm_water() -> None:
    """Open after R6 #5: 8 days where the flow never drops below 35 °C, the pressure following
    0.01 bar/K; a real loss of 0.3 bar between the windows raises "pressure falling". Without
    the loss it stays off — the water temperature is taken into account."""

    def leaking(t: float, flow: float) -> float:
        loss = 0.3 if t >= NOW - 3 * DAY else 0.0
        return 1.5 + 0.01 * (flow - 40.0) - loss

    alarm = pressure_trend(*quiet_series(0.0, NOW, warm_flow, leaking), BASELINE, NOW)
    assert alarm.active is True
    assert alarm.value == pytest.approx(-0.3, abs=0.02)
    steady = pressure_trend(
        *quiet_series(0.0, NOW, warm_flow, lambda _t, flow: 1.5 + 0.01 * (flow - 40.0)),
        BASELINE,
        NOW,
    )
    assert steady.active is False
    assert steady.value == pytest.approx(0.0, abs=0.02)


def test_the_pressure_trend_without_a_slope_falls_back_to_cold_samples() -> None:
    """The flow spans less than 10 K: no slope — only cold samples (flow below 35 °C) count,
    as before; with fewer than 20 per window the trend is unknown."""

    def leaking(t: float, _flow: float) -> float:
        return 1.2 if t >= NOW - 3 * DAY else 1.5

    cold = pressure_trend(*quiet_series(0.0, NOW, lambda _t: 30.0, leaking), BASELINE, NOW)
    assert cold.active is True
    warm = pressure_trend(*quiet_series(0.0, NOW, lambda _t: 45.0, leaking), BASELINE, NOW)
    assert (warm.active, warm.reason) == (None, UNKNOWN_INPUT)  # no cold sample at all

    def sparse(t: float, _flow: float) -> float | None:
        if t >= NOW - DAY:  # the last day: known for its first two hours only
            return 1.2 if t < NOW - DAY + 2 * HOUR else None
        return 1.5

    # I31.10: 12 samples in the last day are too few, but the 48 h hold enough: judged from them.
    few = pressure_trend(*quiet_series(0.0, NOW, lambda _t: 30.0, sparse), BASELINE, NOW)
    assert (few.active, few.shortfall) == (False, None)
    assert few.value == pytest.approx(0.0)  # 1.5 bar in the 48 h's median, as in the baseline

    def steep(t: float, flow: float) -> float:  # 0.08 bar/K: no system swells that much
        return 1.5 + 0.08 * (flow - 40.0) - (0.3 if t >= NOW - 3 * DAY else 0.0)

    out_of_range = pressure_trend(*quiet_series(0.0, NOW, warm_flow, steep), BASELINE, NOW)
    assert out_of_range.active is None  # the slope is not used, and no sample is cold


def test_the_pressure_trend_is_unknown_without_flow_or_flame() -> None:
    """Negative: without flow readings, or with the flame never known, no sample — unknown."""
    pressure, flame, flow = quiet_series(0.0, NOW, warm_flow, lambda _t, _f: 1.5)
    no_flow = pressure_trend(pressure, flame, Series(), BASELINE, NOW)
    assert (no_flow.active, no_flow.reason) == (None, UNKNOWN_INPUT)
    no_flame = pressure_trend(pressure, Series(), flow, BASELINE, NOW)
    assert no_flame.active is None
    # I31.10: neither window has a sample — the baseline, which must fill first, is named.
    assert no_flow.shortfall == Shortfall(BASELINE_WINDOW, 0, MIN_TREND_SAMPLES)


def test_pressure_samples_need_the_pump_as_asked_for_ten_minutes() -> None:
    """I31.10: where the pump's signal is given, a sample needs it known still — or running, when
    asked for those — for the 10 min before as well: its push adds to the reading. Negative: the
    pump the other way, or not known, or so only just now, gives no sample."""
    flame = Series([(-HOUR, False)])
    flow = Series([(-HOUR, 40.0)])
    pressure = Series([(-HOUR, 1.5)])
    pump = Series([(-HOUR, False), (HOUR, True), (HOUR + 30 * MIN, False), (3 * HOUR, None)])
    times = [s.t for s in pressure_samples(pressure, flame, flow, 0.0, 4 * HOUR, pump=pump)]
    assert 0.0 in times
    assert HOUR not in times  # the pump came on at that moment
    assert HOUR + 30 * MIN not in times  # off only just now
    assert HOUR + 40 * MIN in times  # off for the ten minutes before
    assert all(t < 3 * HOUR for t in times)  # the pump unknown from 3 h
    assert len(pressure_samples(pressure, flame, flow, 0.0, 4 * HOUR)) == 24  # without it, all
    running = pressure_samples(pressure, flame, flow, 0.0, 4 * HOUR, pump=pump, pump_on=True)
    assert [s.t for s in running] == [HOUR + 10 * MIN, HOUR + 20 * MIN]


def pump_on_baseline(t: float) -> bool:
    """The pump on for 40 min of each hour within the baseline, off since."""
    return t < BASELINE[1] and t % HOUR < 40 * MIN


def test_the_pressure_trend_leaves_out_the_pumps_moments() -> None:
    """I31.10 (a real boiler's history): with its pump running, the flame off, the sensor reads
    the pump's push too, 0.45 bar more. Such moments in the baseline only made the pressure seem
    to fall by that much; with the pump's signal they are never compared with still ones, and
    the steady pressure stays off. Without the signal, as before, they count."""
    pressure, flame, flow = quiet_series(
        0.0, NOW, warm_flow, lambda t, f: 1.5 + 0.01 * (f - 40.0) + 0.45 * pump_on_baseline(t)
    )
    times = [k * 10 * MIN for k in range(int(NOW // (10 * MIN)))]
    pump = Series([(t, pump_on_baseline(t)) for t in times])
    misled = pressure_trend(pressure, flame, flow, BASELINE, NOW)
    assert misled.active is True  # the pump's head taken for water lost
    steady = pressure_trend(pressure, flame, flow, BASELINE, NOW, pump=pump)
    assert steady.active is False
    assert steady.value == pytest.approx(0.0, abs=0.02)


def test_a_pump_running_all_season_is_judged_on_its_running_moments() -> None:
    """I31.10: a pump that runs throughout adds the same push to every reading: its running
    moments are compared with each other, as before, and a real loss shows. Negative: still in
    the baseline and running since, the two are never compared — unknown, saying what the set
    that came closest lacks."""

    def leaking(t: float, flow: float) -> float:
        return 1.5 + 0.01 * (flow - 40.0) - (0.3 if t >= NOW - 3 * DAY else 0.0)

    series = quiet_series(0.0, NOW, warm_flow, leaking)
    running = pressure_trend(*series, BASELINE, NOW, pump=Series([(-HOUR, True)]))
    assert running.active is True
    switched = Series([(-HOUR, False), (BASELINE[1], True)])
    apart = pressure_trend(*series, BASELINE, NOW, pump=switched)
    assert (apart.active, apart.reason) == (None, UNKNOWN_INPUT)
    assert apart.shortfall is not None


def test_the_recent_window_grows_to_72_hours_for_enough_samples() -> None:
    """I31.10: a boiler that burns nearly all day leaves few still moments — 7 in each of the
    last three days here. The recent window grows from 24 h to 48 h, then 72 h, until it holds
    ``MIN_RECENT_PRESSURE``; 1.2 bar there against 1.5 in the baseline is a warning. Negative:
    with 4 a day even 72 h hold too few — unknown, saying the recent window had 12 of 15 in 72 h;
    never past the baseline, which ends 4 days back."""

    def still_moments(per_day: int):
        def at(t: float, _flow: float) -> float | None:
            if t < NOW - 3 * DAY:
                return 1.5
            return 1.2 if (t % DAY) < per_day * 10 * MIN else None

        return at

    assert MIN_RECENT_PRESSURE == 15
    found = pressure_trend(
        *quiet_series(0.0, NOW, lambda _t: 30.0, still_moments(7)), BASELINE, NOW
    )
    assert found.active is True
    assert found.value == pytest.approx(-0.3)
    few = pressure_trend(*quiet_series(0.0, NOW, lambda _t: 30.0, still_moments(4)), BASELINE, NOW)
    assert (few.active, few.reason) == (None, UNKNOWN_INPUT)
    assert few.shortfall == Shortfall(RECENT_WINDOW, 12, MIN_RECENT_PRESSURE, 72.0)


def test_a_change_of_exactly_the_limit_is_no_warning_whatever_the_rounding() -> None:
    """I31.10: in 0.1 bar steps, 1.6 → 1.4 is −0.2000…02 and 1.7 → 1.5 is −0.1999…96 as
    floating point: each is exactly the 0.2 bar limit, and neither is a warning. A change past
    it is."""
    for before, after in ((1.6, 1.4), (1.7, 1.5), (1.4, 1.2)):
        exact = trend_warning(AlarmKind.PRESSURE_FALLING, Trend(before, after), 0.2, -1)
        assert (exact.active, exact.value) == (False, -0.2)
    past = trend_warning(AlarmKind.PRESSURE_FALLING, Trend(1.65, 1.4), 0.2, -1)
    assert past.active is True


def test_a_held_trend_says_what_it_lacks_now() -> None:
    """I31.10: a trend known, then short of samples, is held an hour with what it lacks now."""
    kind = AlarmKind.PRESSURE_FALLING
    known = settle(trend_warning(kind, Trend(1.5, 1.2), 0.2, -1), None, 0.0)
    short = Shortfall(RECENT_WINDOW, 7, 15, 72.0)
    held = settle(trend_warning(kind, None, 0.2, -1, shortfall=short), known, 30 * MIN)
    assert (held.active, held.reason, held.shortfall) == (True, HELD, short)
    gone = settle(trend_warning(kind, None, 0.2, -1, shortfall=short), held, HOUR)
    assert (gone.active, gone.shortfall) == (None, short)


def burn_at(start: float, minutes: float, kind: BurnKind = BurnKind.CH) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start, start + minutes * MIN, True, True), kind, 1.0)


def calls_and_burns(count: int, own_stops: int) -> tuple[list[ClassifiedBurn], Series[bool]]:
    """``count`` heating burns of 20 min, one an hour, each inside a call: the first
    ``own_stops`` end with the call still on for 10 min more; the others a minute after the
    call ended (control's hold)."""
    burns, call = [], Series[bool]([(0.0, False)])
    for k in range(count):
        start = k * HOUR + 5 * MIN
        burns.append(burn_at(start, 20))
        call.append(start - MIN, True)
        call.append(start + (30 if k < own_stops else 19) * MIN, False)
    return burns, call


def test_burns_follow_the_call_where_they_end_with_it() -> None:
    """I31.10: 10 heating burns ending a minute after the call — none stopped by the burner while
    asked — follow the call; with 3 own stops in 15 burns (20 %, the limit) they still do; 3 in
    13 (23 %) do not."""
    assert burns_follow_call(*calls_and_burns(10, 0))
    assert burns_follow_call(*calls_and_burns(15, 3))
    assert not burns_follow_call(*calls_and_burns(13, 3))


def test_burns_follow_the_call_negatives() -> None:
    """Negative: too few burns ended with the call (9); no call known (``None``); a call that
    never came during the burns (another controller lit them); the call unknown at their ends;
    hot-water burns and burns whose end was not seen tell nothing; a call ending 30 s after the
    flame — its report late — is no own stop."""
    assert not burns_follow_call(*calls_and_burns(9, 0))
    burns, _call = calls_and_burns(12, 0)
    assert not burns_follow_call(burns, None)
    assert not burns_follow_call(burns, Series([(0.0, False)]))
    unknown_at_ends = Series[bool]([(0.0, True), (5 * MIN + 20 * MIN, None)])
    assert not burns_follow_call(burns[:1] * 12, unknown_at_ends)
    dhw = [burn_at(b.burn.start, 20, BurnKind.DHW) for b in burns]
    assert not burns_follow_call(dhw, calls_and_burns(12, 0)[1])
    unseen = [
        ClassifiedBurn(Burn(b.burn.start, b.burn.end, True, False), b.kind, 1.0) for b in burns
    ]
    assert not burns_follow_call(unseen, calls_and_burns(12, 0)[1])
    late = Series[bool]([(0.0, False)])
    for b in burns:
        late.append(b.burn.start - MIN, True)
        late.append(b.burn.end + 30.0, False)
    assert burns_follow_call(burns, late)


def test_flue_excess_during_steady_heating_burns() -> None:
    flue = Series([(0, 60.0)])
    return_temp = Series([(0, 40.0)])
    burns = [burn(0, 10), burn(20, 10, BurnKind.DHW)]
    samples = flue_excess_samples(flue, return_temp, burns)
    assert samples == [20.0] * 7  # minutes 3 to 9 of the heating burn


def test_hysteresis_samples() -> None:
    flow = Series([(0, 40.0), (10 * MIN, 55.0), (25 * MIN, 45.0), (35 * MIN, 56.0)])
    burns = [burn(0, 10), burn(25, 10), burn(50, 5, BurnKind.DHW)]
    asking = Series([(0.0, True)])
    assert hysteresis_samples(flow, burns, None, demand=asking) == [10.0]
    moving = Series([(0, 45.0), (20 * MIN, 50.0)])
    assert hysteresis_samples(flow, burns, moving, demand=asking) == []


def test_hysteresis_samples_judge_the_setpoint_over_the_whole_pause() -> None:
    """PB-67: a setpoint that moves 10 K and comes back inside the pause (10 to 25 min) reads
    the same at both ends, yet the pause is no plain hysteresis — no sample; one unknown for a
    moment inside the pause, none either. A steady setpoint gives the sample."""
    flow = Series([(0, 40.0), (10 * MIN, 55.0), (25 * MIN, 45.0), (35 * MIN, 56.0)])
    burns = [burn(0, 10), burn(25, 10)]
    asking = Series([(0.0, True)])
    steady = Series([(0, 50.0), (15 * MIN, 50.5)])
    assert hysteresis_samples(flow, burns, steady, demand=asking) == [10.0]
    back = Series([(0, 50.0), (15 * MIN, 60.0), (20 * MIN, 50.0)])
    assert hysteresis_samples(flow, burns, back, demand=asking) == []
    gap = Series([(0, 50.0), (15 * MIN, None), (20 * MIN, 50.0)])
    assert hysteresis_samples(flow, burns, gap, demand=asking) == []


def test_hysteresis_samples_only_from_pauses_with_demand_throughout() -> None:
    """P-29: a pause during which the zones' demand turned off comes from no demand, not the
    burner's hysteresis — no sample. Negative: demand unknown during the pause, or no zone data
    at all — no sample."""
    flow = Series([(0, 40.0), (10 * MIN, 55.0), (25 * MIN, 45.0), (35 * MIN, 56.0)])
    burns = [burn(0, 10), burn(25, 10)]
    dropped = Series([(0.0, True), (15 * MIN, False), (20 * MIN, True)])
    assert hysteresis_samples(flow, burns, None, demand=dropped) == []
    unknown = Series([(0.0, True), (15 * MIN, None), (20 * MIN, True)])
    assert hysteresis_samples(flow, burns, None, demand=unknown) == []
    assert hysteresis_samples(flow, burns, None, demand=None) == []
    assert NO_ZONE_DATA == "no_zone_data"


def test_low_flow_warning() -> None:
    from custom_components.vtherm_smart_boiler.core.alarms import LOW_FLOW_HOLD_S, low_flow
    from custom_components.vtherm_smart_boiler.core.readings import ZoneState

    def z(opening: float | None, t: float = 100.0) -> ZoneState:
        return ZoneState("z", water_path=opening, reported_at=t)

    closed = [z(0.0), z(0.02)]
    later = 100.0 + LOW_FLOW_HOLD_S
    first = low_flow(closed, True, 100.0, 600.0, dhw=False)
    assert first.active is False  # the pump may be running on after the burner (S28)
    assert low_flow([z(0.0, later)], True, later, 600.0, first, dhw=False).active
    assert low_flow(closed, False, 100.0, 600.0, dhw=False).active is False
    assert low_flow([z(0.0), z(0.3)], True, 100.0, 600.0, dhw=False).active is False
    bypass = low_flow(closed, True, 100.0, 600.0, dhw=False, bypass=True)
    assert (bypass.active, bypass.reason) == (False, "bypass")  # does not apply: known
    for zones, pump, extra, reason in (
        (closed, None, {}, "no_pump_signal"),
        ([z(0.0), z(None)], True, {}, "zone_without_valve"),  # a relay zone may flow
        ([z(0.0, t=-5000.0)], True, {}, "no_fresh_zone"),
        (closed, True, {"dhw": True}, "hot_water"),
    ):
        extra = {"dhw": False, **extra}
        result = low_flow(zones, pump, 100.0, 600.0, **extra)
        # Not judged, and nothing known before: unknown at once (S-16), with its reason.
        assert (result.active, result.reason) == (None, reason)
        held = low_flow(zones, pump, 160.0, 600.0, first, **extra)
        assert (held.active, held.reason) == (False, HELD)


def test_low_flow_is_not_judged_with_hot_water_unknown() -> None:
    """P-27: a boiler with hot water whose hot water is unknown — not judged (storage charging
    with the valves closed is no low flow): held, then unknown. A boiler declared without hot
    water is judged."""
    from custom_components.vtherm_smart_boiler.core.alarms import low_flow
    from custom_components.vtherm_smart_boiler.core.readings import ZoneState

    def closed(t: float) -> list[ZoneState]:
        return [ZoneState("z", water_path=0.0, reported_at=t)]

    judged = low_flow(closed(0.0), True, 0.0, None, None, dhw=False)
    assert judged.active is False
    held = low_flow(closed(60.0), True, 60.0, None, judged, dhw=None, has_dhw=True)
    assert (held.active, held.reason) == (False, HELD)
    gone = low_flow(closed(3700.0), True, 3700.0, None, held, dhw=None, has_dhw=True)
    assert (gone.active, gone.reason) == (None, HOT_WATER_UNKNOWN)
    at_once = low_flow(closed(0.0), True, 0.0, None, None, dhw=None)
    assert (at_once.active, at_once.reason) == (None, HOT_WATER_UNKNOWN)
    none = low_flow(closed(0.0), True, 0.0, None, None, dhw=None, has_dhw=False)
    assert (none.active, none.reason) == (False, None)


def test_the_low_flow_wait_starts_again_after_a_gap() -> None:
    """A gap it cannot judge — hot water, say — restarts the wait, as a ``None`` restarts the
    alarm level's count."""
    from custom_components.vtherm_smart_boiler.core.alarms import LOW_FLOW_HOLD_S, low_flow
    from custom_components.vtherm_smart_boiler.core.readings import ZoneState

    def closed(t: float) -> list[ZoneState]:
        return [ZoneState("z", water_path=0.0, reported_at=t)]

    alarm = low_flow(closed(0.0), True, 0.0, None, None, dhw=False)
    alarm = low_flow(closed(120.0), True, 120.0, None, alarm, dhw=True)  # a draw
    alarm = low_flow(closed(180.0), True, 180.0, None, alarm, dhw=False)
    assert (
        low_flow(closed(LOW_FLOW_HOLD_S), True, LOW_FLOW_HOLD_S, None, alarm, dhw=False).active
        is False
    )
    due = 180.0 + LOW_FLOW_HOLD_S
    assert low_flow(closed(due), True, due, None, alarm, dhw=False).active


def test_an_active_low_flow_warning_stays_on_through_a_held_refresh() -> None:
    """PB-64: an active warning, then one refresh it cannot judge (a draw, then hot water
    unknown), then the same closed circuit again: still on, with its first "since" — no new
    wait. Negative: a warning not active yet still starts its wait again."""
    from custom_components.vtherm_smart_boiler.core.alarms import LOW_FLOW_HOLD_S, low_flow
    from custom_components.vtherm_smart_boiler.core.readings import ZoneState

    def closed(t: float) -> list[ZoneState]:
        return [ZoneState("z", water_path=0.0, reported_at=t)]

    first = low_flow(closed(0.0), True, 0.0, None, None, dhw=False)
    on = low_flow(closed(LOW_FLOW_HOLD_S), True, LOW_FLOW_HOLD_S, None, first, dhw=False)
    assert on.active is True
    for dhw in (True, None):
        t = LOW_FLOW_HOLD_S + 60.0
        held = low_flow(closed(t), True, t, None, on, dhw=dhw)
        assert (held.active, held.reason, held.since) == (True, HELD, 0.0)
        again = low_flow(closed(t + 60.0), True, t + 60.0, None, held, dhw=False)
        assert (again.active, again.since) == (True, 0.0)
    waiting = low_flow(closed(60.0), True, 60.0, None, first, dhw=None)
    assert (waiting.active, waiting.since) == (False, None)


# --- the low-flow warning sooner: 3 minutes burning, 5 from the flame going out (2027-01-01) ------
#
# The owner's decision: the warning comes after 3 minutes while the burner burns, after 5 counted
# from the flame going out (the pump's run-on), after 5 where the flame is never known, and after 8
# of the whole stretch at the latest (a flame that flickers must not put it off for ever). The
# stretch is counted as ever; inside it two clocks run, the flame's phase (``burning``,
# ``phase_since``). Written from the contract, never from the code: the times are the owner's.

BURNING_S, RUN_ON_S, LONGEST_S = 180.0, 300.0, 480.0


def stretch_zone(opening: float | None, t: float) -> ZoneState:
    return ZoneState("z", water_path=opening, reported_at=t)


def follow_low_flow(
    flame_at: Any,
    *,
    until: float = 900.0,
    start: float = 0.0,
    step: float = 1.0,
    zones_at: Any = None,
    dhw_at: Any = None,
    pump_at: Any = None,
    previous: Alarm | None = None,
    circuit_way_at: Any = None,
) -> list[tuple[float, Alarm]]:
    """The warning followed second by second: what it says at each moment, given the flame
    (``flame_at(t)``: True, False or None), the rooms' ways (``zones_at(t)``: a list of openings,
    closed by default), hot water (``dhw_at(t)``) and the pump (``pump_at(t)``)."""
    out: list[tuple[float, Alarm]] = []
    t = start
    while t <= until + 1e-9:
        openings = [0.0] if zones_at is None else zones_at(t)
        zones = [stretch_zone(opening, t) for opening in openings]
        dhw = False if dhw_at is None else dhw_at(t)
        pump = True if pump_at is None else pump_at(t)
        way = False if circuit_way_at is None else circuit_way_at(t)
        previous = low_flow(
            zones, pump, t, None, previous, dhw=dhw, flame=flame_at(t), circuit_way=way
        )
        out.append((t, previous))
        t += step
    return out


def first_on(run: list[tuple[float, Alarm]], after: float = 0.0) -> float | None:
    """The first moment the warning is on, as seconds after ``after``; ``None`` where never. It
    must then stay on to the end of the run (once given it stays to the end of its stretch)."""
    for index, (t, alarm) in enumerate(run):
        if alarm.active is True:
            assert all(later.active is True for _, later in run[index:]), t
            return t - after
    return None


def test_the_low_flow_constants_are_the_owners() -> None:
    from custom_components.vtherm_smart_boiler.core import alarms as module

    assert module.LOW_FLOW_BURNING_S == BURNING_S
    assert module.LOW_FLOW_HOLD_S == RUN_ON_S
    assert module.LOW_FLOW_LONGEST_S == LONGEST_S
    assert module.LOW_FLOW_LONGEST_S == module.LOW_FLOW_BURNING_S + module.LOW_FLOW_HOLD_S
    assert not hasattr(module, "LOW_FLOW_OVERRUN_S")  # the 10 minutes are gone


@pytest.mark.parametrize(
    ("flame", "expected"),
    [(True, 180.0), (False, 300.0), (None, 300.0)],
    ids=["burning", "flame_out", "never_known"],
)
def test_the_warning_waits_three_minutes_burning_and_five_otherwise(
    flame: bool | None, expected: float
) -> None:
    """The burner burns over shut valves: the warning at 3:00, not at 2:59. The flame out, or
    never known: 5:00, not 4:59."""
    run = follow_low_flow(lambda _t: flame)
    assert first_on(run) == expected
    assert all(alarm.active is False for t, alarm in run if t < expected)


def test_a_flame_that_goes_out_after_burning_gets_five_minutes_from_the_flame_out() -> None:
    """It burned 2:59 with the valves shut, then the flame went out (the pump runs on): the
    warning comes 5 minutes after the flame went out, not at 3 and not 5 from the start."""
    run = follow_low_flow(lambda t: t < 179.0)
    assert first_on(run) == 179.0 + 300.0
    shorter = follow_low_flow(lambda t: t < 100.0)
    assert first_on(shorter) == 100.0 + 300.0


def test_a_burn_of_three_minutes_that_goes_out_warns_at_that_step() -> None:
    """The flame goes out after a burning phase of 3 minutes — at the very step the phase would
    have warned: the warning comes at that step, though the phase is a new one, so a hold at 3:00
    and a monitor that looks every 30 s never lose it. Second by second and every 30 s alike."""
    run = follow_low_flow(lambda t: t < 180.0)
    assert first_on(run) == 180.0
    coarse = follow_low_flow(lambda t: t < 180.0, step=30.0)
    assert first_on(coarse) == 180.0


def test_a_flame_found_out_at_a_look_after_more_than_three_minutes_warns_at_that_look() -> None:
    """A monitor that looked at 0 (burning) and next at 200 (out): the burning phase had lasted
    200 s when the flame was found out — the warning at that look."""
    first = low_flow([stretch_zone(0.0, 0.0)], True, 0.0, None, None, dhw=False, flame=True)
    at = low_flow([stretch_zone(0.0, 200.0)], True, 200.0, None, first, dhw=False, flame=False)
    assert at.active is True
    short = low_flow([stretch_zone(0.0, 170.0)], True, 170.0, None, first, dhw=False, flame=False)
    assert short.active is False  # 170 s: under the 3 minutes


def test_a_burn_of_two_minutes_fifty_nine_that_goes_out_does_not_warn_then() -> None:
    """2:59 is not 3 minutes: no warning at the step the flame goes out; the run-on's 5 minutes
    count from it (at 479, inside the 8)."""
    run = follow_low_flow(lambda t: t < 179.0)
    assert all(alarm.active is False for t, alarm in run if t < 479.0)
    assert first_on(run) == 479.0
    coarse = follow_low_flow(lambda t: t < 150.0, step=30.0)
    assert first_on(coarse) == 150.0 + 300.0


def test_a_flame_that_goes_out_after_a_run_on_and_a_new_short_burn_does_not_warn_then() -> None:
    """Only a burning phase of 3 minutes or more counts: out 100 s, lit 100 s, out again — a
    phase of 100 s each time, no warning at the flame going out."""
    run = follow_low_flow(lambda t: 100.0 <= t < 200.0)
    assert all(alarm.active is False for t, alarm in run if t < 480.0)
    assert first_on(run) == 480.0  # its own 5 minutes (at 500) come after the whole stretch's 8


def test_a_flame_that_lights_after_a_run_on_gets_three_minutes_from_the_light() -> None:
    """The flame out for 2 minutes, then the burner lights over shut valves: 3 minutes from the
    light, a new phase."""
    run = follow_low_flow(lambda t: t >= 120.0)
    assert first_on(run) == 120.0 + 180.0


@pytest.mark.parametrize(
    ("known_until", "known", "expected"),
    [(60.0, True, 180.0), (60.0, False, 300.0)],
    ids=["burning_then_lost", "out_then_lost"],
)
def test_a_flame_lost_in_the_middle_of_a_phase_leaves_the_phase_as_it_was(
    known_until: float, known: bool, expected: float
) -> None:
    """The flame not known: the phase goes on as it was, from its own start — an unavailable
    entity in the middle of a burn or of a run-on moves neither clock."""
    run = follow_low_flow(lambda t: known if t < known_until else None)
    assert first_on(run) == expected


@pytest.mark.parametrize(
    ("seen", "expected"),
    [(True, 180.0), (False, 300.0)],
    ids=["seen_burning", "seen_out"],
)
def test_a_flame_first_known_later_takes_the_phase_from_the_stretchs_start(
    seen: bool, expected: float
) -> None:
    """Not known at the start, known at 100 s: it takes the value and keeps the start of the
    stretch as the phase's own, so the wait counts from 0, not from 100."""
    run = follow_low_flow(lambda t: seen if t >= 100.0 else None)
    assert first_on(run) == expected


@pytest.mark.parametrize("half_period", [30.0, 60.0, 120.0, 170.0], ids=lambda s: f"{s:g}s")
@pytest.mark.parametrize("starts_burning", [True, False], ids=["burning_first", "out_first"])
def test_a_flame_that_goes_on_and_off_gives_the_warning_at_eight_minutes_at_the_latest(
    half_period: float, starts_burning: bool
) -> None:
    """No phase lasts its own time, yet the warning comes at the whole stretch's 8:00 — not
    before (none of its own clocks is reached), not later."""
    run = follow_low_flow(lambda t: (int(t // half_period) % 2 == 0) is starts_burning)
    assert first_on(run) == 480.0
    assert all(alarm.active is False for t, alarm in run if t < 480.0)


def test_a_burn_long_enough_in_a_flicker_warns_at_its_own_clock_before_eight_minutes() -> None:
    """A burn of 3 minutes inside the flicker warns at once, whatever came before it."""
    run = follow_low_flow(lambda t: t >= 200.0 or t < 100.0)
    assert first_on(run) == 200.0 + 180.0  # back lit at 200: 3 minutes on, at 380 s


def test_no_single_burn_with_its_run_on_reaches_eight_minutes_without_having_warned() -> None:
    """Each phase alone is at most 3 (burning) or 5 (out): together they come to 8, and at 8 the
    warning is on, whatever the flame did."""
    for burned in (0.0, 60.0, 179.0, 180.0, 200.0):
        run = follow_low_flow(lambda t, b=burned: t < b)
        assert first_on(run) is not None
        assert first_on(run) <= 480.0, burned


def test_a_warning_once_given_stays_whatever_the_flame_does() -> None:
    """Given at 3:00 burning, the flame then goes out, is lost, comes back: still on, with the
    same start — to the end of the stretch."""

    def flame(t: float) -> bool | None:
        if t < 200.0:
            return True
        return False if t < 300.0 else (None if t < 500.0 else True)

    run = follow_low_flow(flame)
    assert first_on(run) == 180.0
    assert {alarm.since for t, alarm in run if t >= 180.0} == {0.0}


def test_the_valves_open_and_shut_again_start_the_stretch_over() -> None:
    """A way open for a moment: no warning, no wait kept; shut again, the 3 minutes count from
    there."""

    def ways(t: float) -> list[float | None]:
        return [0.3] if 100.0 <= t < 110.0 else [0.0]

    run = follow_low_flow(lambda _t: True, zones_at=ways)
    assert first_on(run) == 110.0 + 180.0
    assert all(alarm.active is False and alarm.since is None for t, alarm in run if 100 <= t < 110)


def test_a_relay_switched_on_for_a_moment_starts_the_stretch_over() -> None:
    """A relay and a valve together: the relay on (1.0) is a way for the water."""

    def ways(t: float) -> list[float | None]:
        return [0.0, 1.0] if 100.0 <= t < 110.0 else [0.0, 0.0]

    run = follow_low_flow(lambda _t: True, zones_at=ways)
    assert first_on(run) == 110.0 + 180.0


def test_a_valve_and_a_relay_both_shut_warn_at_three_minutes_burning() -> None:
    run = follow_low_flow(lambda _t: True, zones_at=lambda _t: [0.0, 0.02, 0.0])
    assert first_on(run) == 180.0


@pytest.mark.parametrize("flame", [True, False, None], ids=["burning", "out", "unknown"])
def test_hot_water_in_between_starts_the_wait_from_the_start(flame: bool | None) -> None:
    """A draw for a moment: held, and the wait starts again when it ends — also the phase: a
    flame that was burning before the draw gets its 3 minutes from the end of it."""
    expected = 180.0 if flame is True else 300.0
    run = follow_low_flow(lambda _t: flame, dhw_at=lambda t: 100.0 <= t < 101.0)
    assert first_on(run) == 101.0 + expected


def test_a_room_that_cannot_be_read_in_between_starts_the_wait_from_the_start() -> None:
    """A valve unread for a moment (it may be the open way): not judged, held; the count starts
    again after it, 3 minutes burning."""

    def ways(t: float) -> list[float | None]:
        return [0.0, None] if 100.0 <= t < 101.0 else [0.0, 0.0]

    run = follow_low_flow(lambda _t: True, zones_at=ways)
    assert first_on(run) == 101.0 + 180.0


# --- a circuit that takes the water its own way (``circuit_way``) -------------------------------


@pytest.mark.parametrize("flame", [True, False, None], ids=["burning", "out", "unknown"])
def test_a_circuit_with_its_own_way_leaves_shut_rooms_unjudged_and_never_warns(
    flame: bool | None,
) -> None:
    """The house: every room shut, the pump running, and a circuit of other automation (a tank)
    asks with its own way open. The water has a way there: no warning, however long, and the
    reason says why."""
    run = follow_low_flow(lambda _t: flame, until=2000.0, step=10.0, circuit_way_at=lambda _t: True)
    assert all(alarm.active is None for _t, alarm in run)
    assert {alarm.reason for _t, alarm in run} == {"circuit_own_way"}
    assert all(alarm.level is None for _t, alarm in run)


def test_the_reason_is_a_name_the_module_offers() -> None:
    from custom_components.vtherm_smart_boiler.core import alarms as module

    assert module.CIRCUIT_OWN_WAY == "circuit_own_way"


def test_a_room_with_an_open_way_settles_it_as_not_low_flow_beside_a_circuit() -> None:
    """A room's way open: off (False), with no reason — as without the circuit."""
    run = follow_low_flow(
        lambda _t: True,
        until=400.0,
        zones_at=lambda _t: [0.0, 0.5],
        circuit_way_at=lambda _t: True,
    )
    assert all((alarm.active, alarm.reason) == (False, None) for _t, alarm in run)


@pytest.mark.parametrize("circuit", [False, True], ids=["no_circuit", "circuit"])
def test_a_pump_that_stands_still_is_off_with_or_without_the_circuit(circuit: bool) -> None:
    """The pump known to stand still settles it (off, not the circuit's reason) — also while the
    circuit's way is open."""
    run = follow_low_flow(
        lambda _t: True,
        until=400.0,
        pump_at=lambda _t: False,
        circuit_way_at=lambda _t: circuit,
    )
    assert all(alarm.active is False for _t, alarm in run)
    assert all(alarm.reason != "circuit_own_way" for _t, alarm in run)


def test_a_bypass_is_off_whatever_the_circuit() -> None:
    alarm = low_flow([valve_zone(0.0)], True, 100.0, None, dhw=False, bypass=True, circuit_way=True)
    assert (alarm.active, alarm.reason) == (False, "bypass")


def test_hot_water_is_judged_as_before_beside_a_circuit() -> None:
    """Hot water (the pump may serve it) has its own reason, ahead of the circuit's."""
    alarm = low_flow([valve_zone(0.0)], True, 100.0, None, dhw=True, circuit_way=True)
    assert (alarm.active, alarm.reason) == (None, "hot_water")


def test_a_warning_already_on_is_held_while_the_circuit_asks_as_with_hot_water() -> None:
    """The warning given at 180, the circuit's way open from 200 to 230: held — on, reason
    ``held`` — exactly as a hot-water draw in the same moments holds it; after it the wait
    starts anew (no stretch kept)."""
    flame = lambda _t: True  # noqa: E731

    def window(t: float) -> bool:
        return 200.0 <= t < 230.0

    by_circuit = follow_low_flow(flame, until=900.0, circuit_way_at=window)
    by_hot_water = follow_low_flow(flame, until=900.0, dhw_at=window)
    for (t, one), (_t, other) in zip(by_circuit, by_hot_water, strict=True):
        assert (one.active, one.reason, one.since) == (other.active, other.reason, other.since), t
    inside = dict(by_circuit)[210.0]
    assert (inside.active, inside.reason) == (True, "held")
    assert dict(by_circuit)[179.0].active is False
    assert dict(by_circuit)[180.0].active is True


def test_a_circuit_asking_in_between_starts_the_wait_from_the_start() -> None:
    """A circuit's way open for a moment before any warning: the count starts again after it."""
    run = follow_low_flow(lambda _t: True, circuit_way_at=lambda t: 100.0 <= t < 101.0)
    assert first_on(run) == 101.0 + 180.0


def test_a_circuit_that_stops_asking_lets_the_wait_begin_and_the_warning_come() -> None:
    run = follow_low_flow(lambda _t: False, until=1200.0, circuit_way_at=lambda t: t < 500.0)
    assert first_on(run) == 500.0 + 300.0


@pytest.mark.parametrize("junk", [None, 0, 1, "yes", math.nan, [], {}], ids=repr)
def test_a_circuit_way_that_is_no_bool_never_raises(junk: Any) -> None:
    alarm = low_flow([valve_zone(0.0)], True, 100.0, None, dhw=False, circuit_way=junk)
    assert alarm.active in (None, False, True)


def test_the_pump_standing_still_starts_the_stretch_over() -> None:
    run = follow_low_flow(lambda _t: True, pump_at=lambda t: not 100.0 <= t < 101.0)
    assert first_on(run) == 101.0 + 180.0


def test_the_clock_set_back_starts_the_stretch_and_its_phase_from_now() -> None:
    """A stretch that began later than now (the wall clock set back) counts from now; the phase
    is never before the stretch nor after now."""
    for flame, wait in ((True, BURNING_S), (False, RUN_ON_S)):

        def at(t: float, previous: Alarm | None, flame: bool = flame) -> Alarm:
            return low_flow([stretch_zone(0.0, t)], True, t, None, previous, dhw=False, flame=flame)

        back = at(6_400.0, at(10_000.0, None))
        assert (back.since, back.phase_since) == (6_400.0, 6_400.0)
        assert at(6_400.0 + wait - 1.0, back).active is False
        assert at(6_400.0 + wait, back).active is True


def test_the_phase_is_told_in_the_alarm_field_by_field() -> None:
    """The two fields: the flame as it read at the phase's start and when the phase began."""
    kind = AlarmKind.LOW_FLOW

    def step(t: float, previous: Alarm | None, flame: bool | None) -> Alarm:
        return low_flow([stretch_zone(0.0, t)], True, t, None, previous, dhw=False, flame=flame)

    one = step(100.0, None, True)
    assert (one.kind, one.since, one.burning, one.phase_since) == (kind, 100.0, True, 100.0)
    out = step(160.0, one, False)  # the flame out: a new phase from now
    assert (out.since, out.burning, out.phase_since) == (100.0, False, 160.0)
    lost = step(200.0, out, None)  # not known: the phase goes on as it was
    assert (lost.since, lost.burning, lost.phase_since) == (100.0, False, 160.0)
    again = step(230.0, lost, False)  # the same value again: no new phase
    assert (again.burning, again.phase_since) == (False, 160.0)
    lit = step(250.0, again, True)
    assert (lit.burning, lit.phase_since) == (True, 250.0)
    unknown_first = step(100.0, None, None)
    assert (unknown_first.burning, unknown_first.phase_since) == (None, 100.0)
    known_later = step(130.0, unknown_first, True)  # takes the value, keeps the start
    assert (known_later.burning, known_later.phase_since) == (True, 100.0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"pump_running": False},
        {"bypass": True},
        {"pump_running": None},
        {"dhw": True},
    ],
    ids=["pump_standing", "bypass", "no_pump_signal", "hot_water"],
)
def test_no_stretch_no_phase(kwargs: dict[str, Any]) -> None:
    """Where no stretch runs — the pump standing, a bypass, nothing judged — the phase fields are
    empty, whatever the flame says."""
    arguments: dict[str, Any] = {"pump_running": True, "dhw": False, "bypass": False}
    arguments.update(kwargs)
    alarm = low_flow(
        [stretch_zone(0.0, 100.0)],
        arguments["pump_running"],
        100.0,
        None,
        None,
        dhw=arguments["dhw"],
        bypass=arguments["bypass"],
        flame=True,
    )
    assert (alarm.burning, alarm.phase_since) == (None, None)
    open_way = low_flow([stretch_zone(0.5, 100.0)], True, 100.0, None, None, dhw=False, flame=True)
    assert (open_way.burning, open_way.phase_since) == (None, None)


def test_a_previous_state_that_knows_no_phase_never_warns_early() -> None:
    """A stretch handed over without phase fields (nothing of the phase known): the flame now
    known takes the phase — never earlier than the stretch's start; the warning is never before
    3 minutes of the stretch and never after its 8."""
    old = Alarm(AlarmKind.LOW_FLOW, False, None, 0.0, ZONE_OPEN, since=100.0, known_at=100.0)
    early = 100.0 + BURNING_S - 1.0
    result = low_flow([stretch_zone(0.0, early)], True, early, None, old, dhw=False, flame=True)
    assert result.active is False
    assert result.phase_since is not None
    assert result.since is not None
    assert result.since <= result.phase_since <= early
    late = 100.0 + LONGEST_S
    found = low_flow([stretch_zone(0.0, late)], True, late, None, old, dhw=False, flame=None)
    assert found.active is True


def random_flames(seed: int, length: int = 1200) -> tuple[list[bool | None], set[int]]:
    """A flame per second, in runs of True, False or not known, and a few seconds of a draw of hot
    water (never the first second)."""
    import random

    rng = random.Random(seed)
    flames: list[bool | None] = []
    while len(flames) < length:
        flames += [rng.choice([True, False, None])] * rng.randrange(1, 240)
    draws = {rng.randrange(1, length) for _ in range(rng.randrange(0, 3))}
    return flames[:length], draws


@pytest.mark.parametrize("seed", range(40))
def test_the_phase_never_leaves_the_stretch_and_the_warning_follows_the_rule(seed: int) -> None:
    """Over random flames (True, False, unknown, in runs) second by second, with a draw of hot
    water now and then: the phase is always between the stretch's start and now, and the warning
    matches a model of the rule written from the contract — a draw holds a warning not given
    yet and starts its stretch again, one given stays."""
    flames, draws = random_flames(seed)
    run = follow_low_flow(
        lambda t: flames[int(t)], until=len(flames) - 1.0, dhw_at=lambda t: int(t) in draws
    )
    since: float | None = None
    burning: bool | None = None
    phase_since = 0.0
    given = False
    for t, alarm in run:
        if int(t) in draws:
            assert alarm.active is given, (seed, t)  # held as it was
            if not given:
                since = None  # the stretch starts again after it
            continue
        flame = flames[int(t)]
        went_out_late = False
        if since is None:
            since, burning, phase_since = t, flame, t
        elif flame is not None:
            if burning is None:
                burning = flame
            elif flame != burning:
                # The flame goes out after a burning phase of 3 minutes or more: the warning
                # comes at this step, though the phase is a new one.
                went_out_late = burning is True and t - phase_since >= BURNING_S
                burning, phase_since = flame, t
        lasted = t - phase_since
        due = (
            went_out_late
            or (burning is True and lasted >= BURNING_S)
            or (burning is not True and lasted >= RUN_ON_S)
            or t - since >= LONGEST_S
        )
        given = given or due
        assert alarm.active is given, (seed, t)
        if not given:
            assert alarm.burning is burning, (seed, t)
            assert alarm.since == since, (seed, t)
            assert alarm.phase_since == phase_since, (seed, t)
            assert alarm.since <= alarm.phase_since <= t, (seed, t)


def test_a_short_burn_ended_by_the_demand_is_no_ignition_problem() -> None:
    """A2: a short heating pulse — a TPI zone's on-time, followed at once — ends because the
    zones stop asking, not because the flame was lost; only a burn that goes out while heat is
    still asked for, or with nothing known of the demand, counts."""
    burns = [burn(i * 10, 0.5) for i in range(12)]
    pulses = Series(
        [
            (t, on)
            for i in range(12)
            for t, on in (((i * 10) * MIN, True), ((i * 10 + 0.5) * MIN, False))
        ]
    )
    assert not unstable_ignition(burns, now=24 * HOUR, demand=pulses).active
    asking = Series([(0.0, True)])  # the zones kept asking: the flame was lost
    alarm = unstable_ignition(burns, now=24 * HOUR, demand=asking)
    assert alarm.active
    assert alarm.value == 12  # one call throughout
    # Nothing known of the demand: within 15 min of the first, burns 10 min apart are 2.
    assert unstable_ignition(burns, now=24 * HOUR, demand=None).value == 2


def test_a_burn_counts_only_when_heat_was_asked_for_all_through_it() -> None:
    """R6, A2: one zone's pulse ends and another's begins just before the flame goes out — the
    boiler was told to stop in between, so no flame was lost; a moment known without demand
    anywhere in the burn takes it out of the count, not only one at its end."""
    burns = [burn(i * 10, 0.5) for i in range(12)]
    handover = Series(
        [
            (t, on)
            for i in range(12)
            for t, on in (
                ((i * 10) * MIN - 5.0, True),
                ((i * 10) * MIN + 20.0, False),  # the first zone's pulse ends
                ((i * 10) * MIN + 25.0, True),  # the next one's begins
            )
        ]
    )
    assert unstable_ignition(burns, now=24 * HOUR, demand=handover).value == 0
    unknown = Series([(-5.0, None)])  # nothing known of the demand: counted, as without it
    assert unstable_ignition(burns, now=24 * HOUR, demand=unknown).value == 2


# --- X4, decision 10: the circuit too hot ------------------------------------------------------


def test_the_circuit_too_hot_alarm() -> None:
    """Maximum 40 °C, the alarm at 45 °C for 10 min: the flow at 46 for 9 min — off; 10 min —
    on, information; it clears only below 44 °C (1 K under the alarm temperature, provisional,
    K4)."""
    from custom_components.vtherm_smart_boiler.core.alarms import CIRCUIT_ALARM_HYSTERESIS_K

    assert CIRCUIT_ALARM_HYSTERESIS_K == 1.0
    alarm: Alarm | None = None
    for minute in range(10):
        alarm = circuit_too_hot(46.0, 45.0, 10 * MIN, minute * MIN, alarm)
        assert not alarm.active, minute
    assert alarm.since == 0.0
    alarm = circuit_too_hot(46.0, 45.0, 10 * MIN, 10 * MIN, alarm)
    assert alarm.active
    assert alarm.level is Level.WARNING
    assert (alarm.value, alarm.limit) == (46.0, 45.0)
    for flow in (45.0, 44.0):  # back under the alarm temperature, not 1 K under it
        alarm = circuit_too_hot(flow, 45.0, 10 * MIN, 11 * MIN, alarm)
        assert alarm.active, flow
    alarm = circuit_too_hot(43.9, 45.0, 10 * MIN, 12 * MIN, alarm)
    assert not alarm.active
    assert alarm.since is None


def test_the_circuit_too_hot_wait_starts_again_after_a_dip() -> None:
    alarm = circuit_too_hot(46.0, 45.0, 10 * MIN, 0.0, None)
    alarm = circuit_too_hot(44.0, 45.0, 10 * MIN, 5 * MIN, alarm)  # back under: the wait resets
    alarm = circuit_too_hot(46.0, 45.0, 10 * MIN, 6 * MIN, alarm)
    alarm = circuit_too_hot(46.0, 45.0, 10 * MIN, 15 * MIN, alarm)
    assert not alarm.active
    assert circuit_too_hot(46.0, 45.0, 10 * MIN, 16 * MIN, alarm).active


def test_the_circuit_too_hot_alarm_without_a_flow_is_held_then_unknown() -> None:
    """Negative: no flow reading — missing or stale — the alarm cannot judge: unknown at once
    without a state known before; one known is held for an hour (S-16, Y1), then unknown, with
    its reason. A circuit the boiler flow does not show and no sensor measures is inactive with a
    reason of its own: the alarm does not apply to it."""
    alarm = circuit_too_hot(None, 45.0, 10 * MIN, 0.0, None)
    assert (alarm.active, alarm.reason) == (None, "no_flow_reading")
    active = Alarm(
        AlarmKind.CIRCUIT_TOO_HOT, True, Level.WARNING, 46.0, 45.0, since=0.0, known_at=20 * MIN
    )
    held = circuit_too_hot(None, 45.0, 10 * MIN, 30 * MIN, active)
    assert (held.active, held.reason) == (True, HELD)
    gone = circuit_too_hot(None, 45.0, 10 * MIN, 20 * MIN + HOUR, held)
    assert (gone.active, gone.reason) == (None, "no_flow_reading")
    unmeasured = circuit_too_hot(None, 45.0, 10 * MIN, 0.0, None, "circuit_not_measured")
    assert unmeasured.reason == "circuit_not_measured"
    assert unmeasured.active is False


def test_a_clock_set_back_does_not_hold_up_the_circuit_alarm() -> None:
    alarm = circuit_too_hot(46.0, 45.0, 10 * MIN, 10_000.0, None)
    alarm = circuit_too_hot(46.0, 45.0, 10 * MIN, 5_000.0, alarm)  # an hour and more back
    assert alarm.since == 5_000.0
    assert circuit_too_hot(46.0, 45.0, 10 * MIN, 5_600.0, alarm).active


def test_the_circuit_flow_comes_from_its_own_sensor_else_the_boiler_for_an_unmixed_loop() -> None:
    """The circuit's own flow entity where mapped; else the boiler flow for an unmixed circuit;
    a passive fixed or mixed circuit without its own sensor is not measured; a flow not fresh
    is no reading."""
    from custom_components.vtherm_smart_boiler.core.installation import Circuit, CircuitControl

    unmixed = Circuit("main", CircuitControl.UNMIXED_SHARED, max_flow=40.0)
    fixed = Circuit("floor", CircuitControl.PASSIVE_FIXED, 35.0, max_flow=40.0)
    mixed = Circuit("mix", CircuitControl.SEPARATE, max_flow=40.0)
    assert circuit_flow(unmixed, 46.0, None) == (46.0, None)
    assert circuit_flow(unmixed, 46.0, 38.0) == (38.0, None)
    assert circuit_flow(fixed, 46.0, None) == (None, "circuit_not_measured")
    assert circuit_flow(fixed, 46.0, 41.0) == (41.0, None)
    assert circuit_flow(mixed, 46.0, None) == (None, "circuit_not_measured")
    assert circuit_flow(unmixed, None, None) == (None, "no_flow_reading")
    # W32: other automation without a mixer gets the boiler's flow as it is, with one it does not
    from custom_components.vtherm_smart_boiler.core.water import WaterChoice

    bare = Circuit(
        "fan", CircuitControl.SEPARATE, max_flow=40.0, has_mixer=False,
        water_choice=WaterChoice.MAIN,
    )  # fmt: skip
    assert circuit_flow(bare, 46.0, None) == (46.0, None)
    # The mixer's "no" without the water is as before the questions: not measured.
    assert circuit_flow(replace(bare, water_choice=None), 46.0, None) == (
        None,
        "circuit_not_measured",
    )
    assert circuit_flow(replace(bare, has_mixer=True), 46.0, None) == (None, "circuit_not_measured")
    assert circuit_flow(replace(bare, has_mixer=None), 46.0, None) == (None, "circuit_not_measured")


def test_a_straight_circuit_skips_the_time_hot_water_takes_the_boiler_s_heat() -> None:
    """The user's decision of 2026-10-12: while hot water takes the boiler's heat (it has
    priority), a circuit fed straight from the boiler gets none of it, so the boiler's flow does
    not show that circuit — not judged, its wait begun again after it; a wait of 9 minutes, then
    20 minutes of hot water at 75 °C, then the flow above the alarm again: on only 10 minutes
    after the hot water. Hot water not known is judged as before (a real overheat is not
    missed); a circuit with its own sensor reads its own water and is judged as before; an
    active alarm stays on through the hot water."""
    from custom_components.vtherm_smart_boiler.core.installation import Circuit, CircuitControl

    unmixed = Circuit("main", CircuitControl.UNMIXED_SHARED, max_flow=40.0)
    assert circuit_flow(unmixed, 75.0, None, hot_water=True) == (None, "hot_water")
    assert circuit_flow(unmixed, 75.0, 38.0, hot_water=True) == (38.0, None)
    assert circuit_flow(unmixed, 75.0, None, hot_water=None) == (75.0, None)
    assert circuit_flow(unmixed, 75.0, None, hot_water=False) == (75.0, None)
    fixed = Circuit("floor", CircuitControl.PASSIVE_FIXED, 35.0, max_flow=40.0)
    assert circuit_flow(fixed, 75.0, None, hot_water=True) == (None, "circuit_not_measured")

    def tick(minute: int, hot_water: bool, previous: Alarm | None) -> Alarm:
        flow, why = circuit_flow(unmixed, 75.0 if hot_water else 46.0, None, hot_water=hot_water)
        return circuit_too_hot(flow, 45.0, 10 * MIN, minute * MIN, previous, why)

    alarm: Alarm | None = None
    for minute in range(9):
        alarm = tick(minute, False, alarm)
    for minute in range(9, 29):
        alarm = tick(minute, True, alarm)
        assert alarm.active is False, minute
    for minute in range(29, 39):
        alarm = tick(minute, False, alarm)
        assert not alarm.active, minute
    assert tick(39, False, alarm).active
    unknown = circuit_too_hot(None, 45.0, 10 * MIN, 0.0, None, "hot_water")
    assert (unknown.active, unknown.reason) == (None, "hot_water")
    active = Alarm(
        AlarmKind.CIRCUIT_TOO_HOT, True, Level.WARNING, 46.0, 45.0, since=0.0, known_at=20 * MIN
    )
    assert tick(25, True, active).active is True


# --- Y1: the notifications -----------------------------------------------------------------------


def test_a_notification_opens_at_its_level_and_closes_after_an_hour_in_range() -> None:
    """Decision 7: open while its alarm level holds; closed after an hour of known readings in
    the normal range — still open at 59 min, gone at 60. A reading outside the range, or an
    unknown one, keeps it open and starts the hour again."""
    from custom_components.vtherm_smart_boiler.core.alarms import (
        NOTICE_CLOSE_S,
        Notice,
        follow_notice,
    )

    assert NOTICE_CLOSE_S == HOUR
    assert follow_notice(Notice(), False, True, 0.0) == Notice()  # never raised: closed
    assert follow_notice(Notice(), False, None, 0.0) == Notice()
    notice = follow_notice(Notice(), True, False, 0.0)
    assert notice.open
    notice = follow_notice(notice, False, True, 10 * MIN)
    assert follow_notice(notice, False, True, 10 * MIN + 59 * MIN).open
    assert not follow_notice(notice, False, True, 10 * MIN + 60 * MIN).open
    unknown = follow_notice(notice, False, None, 40 * MIN)  # an unknown reading
    assert unknown == Notice(True)
    again = follow_notice(unknown, False, True, 50 * MIN)
    assert follow_notice(again, False, True, 50 * MIN + 59 * MIN).open
    outside = follow_notice(again, False, False, 60 * MIN)
    assert outside == Notice(True)
    raised_again = follow_notice(again, True, False, 70 * MIN)
    assert raised_again == Notice(True)


def test_without_high_pressure_limits_there_is_no_high_pressure_alarm() -> None:
    """Decision 13 (SB-18): no high-pressure limit by default, as "add water" — no alarm is
    computed at all, however high the pressure."""
    assert pressure_high_band(None, None) is None
    assert pressure_alarms(3.5, None, None, {}, 0.0) == {}
    assert pressure_alarms(None, None, None, {}, 0.0) == {}


def test_a_high_pressure_warning_alone_never_reaches_the_alarm_level() -> None:
    band = pressure_high_band(2.0, None)
    assert band == Band(2.0, None, True, PRESSURE_HIGH_HYSTERESIS_BAR)
    alarm = settled(HIGH, [2.1] * 10, band)
    assert (alarm.active, alarm.level, alarm.limit) == (True, Level.WARNING, 2.0)
    assert banded_alarm(HIGH, 1.95, band, alarm, 11 * MIN).active is True  # its hysteresis
    assert banded_alarm(HIGH, 1.85, band, alarm, 11 * MIN).active is False


def test_a_high_pressure_alarm_alone_holds_five_minutes_first() -> None:
    band = pressure_high_band(None, 2.0)
    early = banded_alarm(HIGH, 2.1, band, None, 0.0)
    assert (early.active, early.level) == (False, None)  # no warning level meanwhile
    alarm = banded_alarm(HIGH, 2.1, band, early, ALARM_HOLD_S)
    assert (alarm.active, alarm.level, alarm.limit) == (True, Level.ALARM, 2.0)
    assert banded_alarm(HIGH, 1.95, band, alarm, ALARM_HOLD_S + MIN).level is Level.ALARM
    assert banded_alarm(HIGH, 1.85, band, alarm, ALARM_HOLD_S + MIN).active is False


def test_a_high_pressure_alarm_with_the_pressure_unknown_is_unknown() -> None:
    """Negative: limits set, the pressure unknown from the start — unknown, never "OK"."""
    alarms = pressure_alarms(None, None, pressure_high_band(2.0, 2.3), {}, 0.0)
    assert (alarms[HIGH].active, alarms[HIGH].reason) == (None, UNKNOWN_INPUT)


# --- TB-26 (C9): a "since" later than now — the wall clock set back — starts the wait now ------


def test_a_clock_set_back_starts_the_fault_hold_again_now() -> None:
    """A fault counted since 10 000, the clock set back an hour to 6 400: the hold counts from
    6 400 — not yet at 6 699, held at 6 700 — rather than for an hour more."""
    from custom_components.vtherm_smart_boiler.core.alarms import (
        BOILER_FAULT_HOLD_S,
        fault_holds,
        follow_fault,
    )

    since = follow_fault(10_000.0, True, 6_400.0)
    assert since == 6_400.0
    assert not fault_holds(since, 6_400.0 + BOILER_FAULT_HOLD_S - 1.0)
    assert fault_holds(since, 6_400.0 + BOILER_FAULT_HOLD_S)


def test_a_clock_set_back_starts_the_alarm_level_count_again_now() -> None:
    """A low pressure beyond its alarm limit since 10 000, the clock set back to 6 400: the
    alarm level comes five minutes after 6 400, not after 10 000 + 5 min."""
    start = banded_alarm(LOW, 0.5, ADD_WATER, None, 10_000.0)
    back = banded_alarm(LOW, 0.5, ADD_WATER, start, 6_400.0)
    assert back.since == 6_400.0
    waiting = banded_alarm(LOW, 0.5, ADD_WATER, back, 6_400.0 + ALARM_HOLD_S - 1.0)
    assert waiting.level is not Level.ALARM
    held = banded_alarm(LOW, 0.5, ADD_WATER, waiting, 6_400.0 + ALARM_HOLD_S)
    assert (held.active, held.level) == (True, Level.ALARM)


def test_a_clock_set_back_starts_the_low_flow_wait_again_now() -> None:
    from custom_components.vtherm_smart_boiler.core.alarms import LOW_FLOW_HOLD_S, low_flow
    from custom_components.vtherm_smart_boiler.core.readings import ZoneState

    def closed(t: float) -> list[ZoneState]:
        return [ZoneState("z", water_path=0.0, reported_at=t)]

    first = low_flow(closed(10_000.0), True, 10_000.0, None, None, dhw=False)
    back = low_flow(closed(6_400.0), True, 6_400.0, None, first, dhw=False)
    assert back.since == 6_400.0
    due = 6_400.0 + LOW_FLOW_HOLD_S
    assert low_flow(closed(due - 1.0), True, due - 1.0, None, back, dhw=False).active is False
    assert low_flow(closed(due), True, due, None, back, dhw=False).active is True


def test_a_clock_set_back_starts_the_notice_hour_again_now() -> None:
    from custom_components.vtherm_smart_boiler.core.alarms import (
        NOTICE_CLOSE_S,
        Notice,
        follow_notice,
    )

    later = Notice(True, 10_000.0)  # normal since 10 000; the clock set back to 6 400
    back = follow_notice(later, False, True, 6_400.0)
    assert (back.open, back.normal_since) == (True, 6_400.0)
    assert follow_notice(back, False, True, 6_400.0 + NOTICE_CLOSE_S - 1.0).open
    assert not follow_notice(back, False, True, 6_400.0 + NOTICE_CLOSE_S).open


# --- TB-27: which starts and short burns count -------------------------------------------------


def test_frequent_starts_counts_only_seen_starts_within_the_hour() -> None:
    """At 120 min: 13 starts 72-120 min ago, 5 within the hour and 13 within the hour whose
    start was not seen (the flame already on when the record began): 5, below the limit of 12."""
    now = 120 * MIN
    old = [burn(i * 4, 1) for i in range(13)]
    recent = [burn(65 + i * 10, 1) for i in range(5)]
    unseen = [
        ClassifiedBurn(Burn((62 + i * 4) * MIN, (63 + i * 4) * MIN, False, True), BurnKind.CH, 1.0)
        for i in range(13)
    ]
    alarm = frequent_starts([*old, *recent, *unseen], now, 12)
    assert (alarm.value, alarm.active) == (5, False)


def test_unstable_ignition_counts_only_complete_short_burns_within_the_day() -> None:
    """At two days: 12 short burns older than a day, 12 short ones whose start or end was not
    seen, and 3 complete ones within the day: 3, below the limit of 10."""
    now = 2 * DAY
    old = [burn(i * 10, 0.5) for i in range(12)]
    incomplete = [
        ClassifiedBurn(
            Burn(DAY + i * 600.0, DAY + i * 600.0 + 30.0, seen, not seen), BurnKind.CH, 1.0
        )
        for i, seen in enumerate([True, False] * 6)
    ]
    inside = [burn(24 * 60 + 200 + i, 0.5) for i in range(3)]
    alarm = unstable_ignition([*old, *incomplete, *inside], now, limit=10)
    assert (alarm.value, alarm.active) == (3, False)


# --- Mutation testing (2026-10-12): each alarm field by field, and the exact boundaries --------


def test_an_alarm_unknown_past_its_hold_still_says_when_it_was_last_known() -> None:
    """Negative: S-16 — an hour after it was last known the alarm is unknown, and it keeps the
    moment it was last known rather than forgetting it."""
    active = Alarm(HIGH, True, Level.ALARM, 2.9, 2.8, since=0.0, known_at=0.0)
    gone = settle(Alarm(HIGH, None, reason=UNKNOWN_INPUT), active, UNKNOWN_HOLD_S)
    assert gone == Alarm(HIGH, None, reason=UNKNOWN_INPUT, known_at=0.0)


def test_the_add_water_band_is_built_falling() -> None:
    """The "add water" band's danger lies below its threshold: ``rising`` is ``False``."""
    band = add_water_band(0.8)
    assert band.rising is False
    assert band == Band(warning=None, alarm=0.8, rising=False, hysteresis=0.1)


def test_every_banded_alarm_state_carries_its_kind_value_limit_and_moments() -> None:
    """Each state of a banded alarm, field by field: unknown, the warning while the alarm level
    waits, the alarm level, the alarm level held by its hysteresis, the warning, the warning held
    by its hysteresis, and none."""
    unknown = banded_alarm(HIGH, None, HIGH_BAND, None, 0.0)
    assert unknown == Alarm(HIGH, None, reason=UNKNOWN_INPUT)
    waiting = banded_alarm(HIGH, 2.9, HIGH_BAND, None, 0.0)
    assert waiting == Alarm(HIGH, True, Level.WARNING, 2.9, 2.5, since=0.0, known_at=0.0)
    alarm = banded_alarm(HIGH, 2.9, HIGH_BAND, waiting, ALARM_HOLD_S)
    assert alarm == Alarm(HIGH, True, Level.ALARM, 2.9, 2.8, since=0.0, known_at=ALARM_HOLD_S)
    kept = banded_alarm(HIGH, 2.75, HIGH_BAND, alarm, 6 * MIN)
    assert kept == Alarm(HIGH, True, Level.ALARM, 2.75, 2.8, known_at=6 * MIN)
    warning = banded_alarm(HIGH, 2.6, HIGH_BAND, kept, 7 * MIN)
    assert warning == Alarm(HIGH, True, Level.WARNING, 2.6, 2.5, known_at=7 * MIN)
    held = banded_alarm(HIGH, 2.45, HIGH_BAND, warning, 8 * MIN)
    assert held == Alarm(HIGH, True, Level.WARNING, 2.45, 2.5, known_at=8 * MIN)
    ok = banded_alarm(HIGH, 2.35, HIGH_BAND, held, 9 * MIN)
    assert ok == Alarm(HIGH, False, None, 2.35, known_at=9 * MIN)


def test_an_alarm_limit_alone_waits_inactive_showing_its_value_and_limit() -> None:
    """Negative: only an alarm limit, the value beyond it — inactive while the alarm level
    waits, yet showing the value, the alarm limit and since when it waits."""
    band = Band(None, 2.0, True, PRESSURE_HIGH_HYSTERESIS_BAR)
    early = banded_alarm(HIGH, 2.1, band, None, 0.0)
    assert early == Alarm(HIGH, False, None, 2.1, 2.0, since=0.0, known_at=0.0)


def test_a_value_at_a_limit_is_not_beyond_it() -> None:
    """Negative: a value equal to a limit is not beyond it — 2.5 bar at a 2.5 bar warning is no
    warning; 2.8 bar at a 2.8 bar alarm limit is only a warning, never the alarm level; 0.8 bar
    at an "add water" threshold of 0.8 bar never raises it."""
    assert banded_alarm(HIGH, 2.5, HIGH_BAND, None, 0.0) == Alarm(
        HIGH, False, None, 2.5, known_at=0.0
    )
    at_alarm = settled(HIGH, [2.8] * 7, HIGH_BAND)
    assert at_alarm == Alarm(HIGH, True, Level.WARNING, 2.8, 2.5, known_at=6 * MIN)
    at_threshold = settled(LOW, [0.8] * 7, ADD_WATER)
    assert at_threshold == Alarm(LOW, False, None, 0.8, known_at=6 * MIN)


def test_the_pressure_alarms_keep_their_kind_and_history_between_calls() -> None:
    """Each pressure alarm keeps its own kind and history between calls: 2.9 bar for five
    minutes reaches the high-pressure alarm level through ``pressure_alarms``, and "add water"
    stays off."""
    alarms: dict[AlarmKind, Alarm] = {}
    for minute in range(6):
        alarms = pressure_alarms(2.9, 0.8, HIGH_BAND, alarms, minute * MIN)
    assert alarms[HIGH] == Alarm(HIGH, True, Level.ALARM, 2.9, 2.8, since=0.0, known_at=5 * MIN)
    assert alarms[LOW] == Alarm(LOW, False, None, 2.9, known_at=5 * MIN)


def test_every_count_alarm_state_carries_its_kind_count_and_limit() -> None:
    """Field by field: a count above its limit is a warning showing the count and the limit, one
    at or below it none; one that cannot be judged shows its limit and why, and a known one is
    held through it with the moment it was last known."""
    starts_kind = AlarmKind.FREQUENT_STARTS
    on = frequent_starts(starts(13), HOUR, 12)
    assert on == Alarm(starts_kind, True, Level.ALARM, 13.0, 12.0, known_at=HOUR)  # K4
    off = frequent_starts(starts(5), HOUR, 12)
    assert off == Alarm(starts_kind, False, None, 5.0, 12.0, known_at=HOUR)
    unknown = frequent_starts([], HOUR, 12, known_s=0.0)
    assert unknown == Alarm(starts_kind, None, limit=12.0, reason=UNKNOWN_INPUT)
    ignition = AlarmKind.UNSTABLE_IGNITION
    alarm = unstable_ignition(short_burns(12), DAY, limit=10)
    assert alarm == Alarm(ignition, True, Level.WARNING, 12.0, 10.0, known_at=DAY, basis=CALL)
    unjudged = unstable_ignition([], DAY, limit=10, known_s=0.0)
    assert unjudged == Alarm(ignition, None, limit=10.0, reason=UNKNOWN_INPUT)
    held = unstable_ignition([], DAY + MIN, limit=10, previous=alarm, known_s=0.0)
    assert (held.active, held.reason, held.known_at) == (True, HELD, DAY)


def test_a_burn_starting_at_this_very_moment_is_not_counted_yet() -> None:
    """Negative: the windows are ``[now - 1 h, now)`` and ``[now - 1 day, now)`` — a burn that
    starts at ``now`` itself counts in neither."""
    at_now = ClassifiedBurn(Burn(HOUR, HOUR + 30.0, True, True), BurnKind.CH, 1.0)
    assert frequent_starts([*starts(3), at_now], HOUR).value == 3.0
    short_now = ClassifiedBurn(Burn(DAY, DAY + 30.0, True, True), BurnKind.CH, 1.0)
    assert unstable_ignition([*short_burns(3), short_now], DAY).value == 3.0


def test_a_burn_of_exactly_the_shortest_length_is_not_unstable() -> None:
    """Negative: only a burn shorter than ``shortest_s`` counts — 60 s at the default 60 s does
    not."""
    assert unstable_ignition([burn(i * 10, 1) for i in range(12)], DAY).value == 0.0


def test_twenty_samples_in_each_window_are_enough_for_a_trend() -> None:
    """``MIN_TREND_SAMPLES`` in each window give a trend; one fewer in either, none."""
    assert compare_windows([1.0] * 20, [2.0] * 20) == Trend(1.0, 2.0)
    assert compare_windows([1.0] * 19, [2.0] * 20) is None
    assert compare_windows([1.0] * 20, [2.0] * 19) is None


def test_every_trend_warning_state_carries_its_kind_change_and_limit() -> None:
    """Field by field: a change beyond the limit is a warning showing the change and the limit,
    one within it none, no trend unknown with its limit and why."""
    kind = AlarmKind.PRESSURE_FALLING
    falling = trend_warning(kind, Trend(1.5, 1.25), 0.2, -1)
    assert falling == Alarm(kind, True, Level.WARNING, -0.25, 0.2)
    rising = trend_warning(kind, Trend(1.25, 1.5), 0.2, -1)
    assert rising == Alarm(kind, False, None, 0.25, 0.2)
    unknown = trend_warning(kind, None, 0.2, -1)
    assert unknown == Alarm(kind, None, limit=0.2, reason=UNKNOWN_INPUT)


def test_a_change_equal_to_its_limit_is_no_trend_warning() -> None:
    """Negative: only a change beyond ``max_change`` warns — exactly 0.25 bar down at 0.25, or
    3 K either way at 3 K, does not."""
    assert trend_warning(AlarmKind.PRESSURE_FALLING, Trend(1.5, 1.25), 0.25, -1).active is False
    drift = AlarmKind.HYSTERESIS_DRIFT
    assert trend_warning(drift, Trend(10.0, 7.0), 3.0, 0).active is False
    assert trend_warning(drift, Trend(7.0, 10.0), 3.0, 0).active is False


def test_pressure_samples_stop_before_the_end() -> None:
    """Negative: the samples cover ``[start, end)`` — none at ``end`` itself."""
    flame = Series([(-HOUR, False)])
    flow = Series([(-HOUR, 30.0)])
    pressure = Series([(-HOUR, 1.5)])
    times = [s.t for s in pressure_samples(pressure, flame, flow, 0.0, HOUR)]
    assert times == [i * 10 * MIN for i in range(6)]


@pytest.mark.parametrize(
    ("flows", "pressures", "expected"),
    [
        ((30.0, 50.0), (1.0, 1.2), 0.01),  # two samples are enough
        ((35.0, 45.0), (1.0, 1.1), 0.01),  # a span of exactly 10 K is enough
        ((20.0, 25.0), (1.0, 1.05), None),  # 5 K: too narrow
        ((30.0, 50.0), (1.5, 1.5), 0.0),  # no swelling at all is a usable slope
        ((30.0, 50.0), (1.0, 2.0), 0.05),  # the largest usable slope
    ],
)
def test_the_pressure_slope_at_its_bounds(
    flows: tuple[float, float], pressures: tuple[float, float], expected: float | None
) -> None:
    """The slope needs two samples spanning at least 10 K, and lies within 0 to 0.05 bar/K, both
    bounds included."""
    pairs = zip(flows, pressures, strict=True)
    slope = pressure_slope([PressureSample(i * 600.0, p, w) for i, (w, p) in enumerate(pairs)])
    if expected is None:
        assert slope is None
    else:
        assert slope == pytest.approx(expected)


def test_a_pressure_sample_belongs_to_the_window_it_starts() -> None:
    """The windows are ``[start, end)``: 20 cold samples in each, the first at each window's
    start, give a trend; 19 in the baseline with the 20th at its end — the recent window's
    first — give none."""
    step = 10 * MIN
    series = quiet_series(0.0, 40 * step, lambda _t: 30.0, lambda _t, _f: 1.5)
    judged = pressure_trend(*series, (0.0, 20 * step), 40 * step)
    assert (judged.active, judged.value) == (False, 0.0)
    short = pressure_trend(*series, (0.0, 19 * step), 39 * step)
    assert (short.active, short.reason) == (None, UNKNOWN_INPUT)
    assert short.shortfall == Shortfall(BASELINE_WINDOW, 19, MIN_TREND_SAMPLES)


def test_the_pressure_trend_corrects_cooler_water_rather_than_seeing_a_leak() -> None:
    """Negative: the water at 60 °C before and at 35 °C in the last days, the pressure following
    0.01 bar/K — 0.25 bar lower with the cooler water, no leak: corrected to a 40 °C loop it does
    not fall at all."""

    def flow_at(t: float) -> float:
        return 60.0 if t < NOW - 2 * DAY else 35.0

    series = quiet_series(0.0, NOW, flow_at, lambda _t, flow: 1.5 + 0.01 * (flow - 40.0))
    alarm = pressure_trend(*series, BASELINE, NOW)
    assert (alarm.kind, alarm.active) == (AlarmKind.PRESSURE_FALLING, False)
    assert alarm.value == pytest.approx(0.0, abs=1e-9)


def test_water_at_exactly_35_degrees_is_not_cold() -> None:
    """Negative: without a usable slope only samples below 35 °C count — water at exactly 35 °C
    gives none, so even a clear drop cannot be judged."""

    def leaking(t: float, _flow: float) -> float:
        return 1.2 if t >= NOW - 3 * DAY else 1.5

    alarm = pressure_trend(*quiet_series(0.0, NOW, lambda _t: 35.0, leaking), BASELINE, NOW)
    assert (alarm.active, alarm.reason) == (None, UNKNOWN_INPUT)


def test_a_pressure_drop_under_its_limit_is_no_warning() -> None:
    """Negative: a drop of 0.15 bar, under the 0.2 bar limit, raises nothing."""

    def dropping(t: float, _flow: float) -> float:
        return 1.35 if t >= NOW - 3 * DAY else 1.5

    alarm = pressure_trend(*quiet_series(0.0, NOW, lambda _t: 30.0, dropping), BASELINE, NOW)
    assert alarm.active is False
    assert alarm.value == pytest.approx(-0.15)


def test_flue_excess_only_from_heating_burns_and_known_readings() -> None:
    """Negative: a hot-water burn gives no sample, and does not stop a heating burn after it from
    giving its own; a moment with the flue gas or the return unknown gives none."""
    flue = Series([(0, 60.0)])
    return_temp = Series([(0, 40.0)])
    assert flue_excess_samples(flue, return_temp, [burn(0, 10, BurnKind.DHW)]) == []
    burns = [burn(0, 10, BurnKind.DHW), burn(20, 6)]
    assert flue_excess_samples(flue, return_temp, burns) == [20.0] * 3
    flue_gap = Series([(0, 60.0), (25 * MIN, None)])
    assert flue_excess_samples(flue_gap, return_temp, [burn(20, 10)]) == [20.0, 20.0]
    return_gap = Series([(0, 40.0), (25 * MIN, None)])
    assert flue_excess_samples(flue, return_gap, [burn(20, 10)]) == [20.0, 20.0]


# Three heating burns with two pauses, each 10 K of hysteresis: 10 to 25 min, 35 to 50 min.
THREE_BURNS = [burn(0, 10), burn(25, 10), burn(50, 5)]
THREE_FLOWS = [(0.0, 40.0), (10 * MIN, 55.0), (25 * MIN, 45.0), (35 * MIN, 56.0), (50 * MIN, 46.0)]
ASKING = [(0.0, True)]


@pytest.mark.parametrize(
    ("burns", "flow", "setpoint", "demand", "expected"),
    [
        pytest.param(
            [burn(0, 10, BurnKind.DHW), *THREE_BURNS[1:]],
            THREE_FLOWS,
            None,
            ASKING,
            [10.0],
            id="hot_water_before",
        ),
        pytest.param(
            [ClassifiedBurn(Burn(0.0, 10 * MIN, True, False), BurnKind.CH, 1.0), *THREE_BURNS[1:]],
            THREE_FLOWS,
            None,
            ASKING,
            [10.0],
            id="stop_not_seen",
        ),
        pytest.param(
            THREE_BURNS,
            THREE_FLOWS,
            None,
            [(0.0, True), (15 * MIN, False), (20 * MIN, True)],
            [10.0],
            id="demand_dropped",
        ),
        pytest.param(
            THREE_BURNS,
            [(0.0, 40.0), (10 * MIN, None), *THREE_FLOWS[2:]],
            None,
            ASKING,
            [10.0],
            id="flow_unknown_at_the_stop",
        ),
        pytest.param(
            THREE_BURNS,
            THREE_FLOWS,
            [(0.0, 50.0), (15 * MIN, 60.0), (20 * MIN, 50.0)],
            ASKING,
            [10.0],
            id="setpoint_moved",
        ),
        pytest.param(
            THREE_BURNS,
            THREE_FLOWS,
            [(0.0, 50.0), (15 * MIN, 51.5)],
            ASKING,
            [10.0],
            id="setpoint_moved_1_5_K",
        ),
        pytest.param(
            THREE_BURNS,
            THREE_FLOWS,
            [(0.0, 50.0), (15 * MIN, 51.0)],
            ASKING,
            [10.0, 10.0],
            id="setpoint_moved_exactly_1_K",
        ),
    ],
)
def test_a_pause_left_out_does_not_end_the_hysteresis_samples(
    burns: list[ClassifiedBurn],
    flow: list[tuple[float, float | None]],
    setpoint: list[tuple[float, float | None]] | None,
    demand: list[tuple[float, bool | None]],
    expected: list[float],
) -> None:
    """Negative: a pause left out — after a hot-water burn, a stop not seen, the demand dropped,
    the flow unknown at the stop, the setpoint moved by more than the default 1 K — gives no
    sample, and the next pause still gives its own; a setpoint moving exactly 1 K is steady."""
    samples = hysteresis_samples(
        Series(flow),
        burns,
        None if setpoint is None else Series(setpoint),
        demand=Series(demand),
    )
    assert samples == expected


def valve_zone(opening: float | None, t: float = 100.0) -> ZoneState:
    """A zone whose way for the water is ``opening`` (W62: ``water_path``, what the valve or
    relay really is, not VT's share)."""
    return ZoneState("z", water_path=opening, reported_at=t)


def test_every_low_flow_state_carries_its_kind_valve_and_moments() -> None:
    """Field by field: a bypass, a pump signal unknown, an open path, a closed circuit waiting,
    and the warning after ``LOW_FLOW_HOLD_S``."""
    kind = AlarmKind.LOW_FLOW
    closed = [valve_zone(0.0), valve_zone(0.02)]
    bypass = low_flow(closed, True, 100.0, 600.0, dhw=False, bypass=True)
    assert bypass == Alarm(kind, False, reason="bypass", known_at=100.0)
    no_pump = low_flow(closed, None, 100.0, 600.0, dhw=False)
    assert no_pump == Alarm(kind, None, reason="no_pump_signal")
    open_path = low_flow([valve_zone(0.0), valve_zone(0.3)], True, 100.0, 600.0, dhw=False)
    assert open_path == Alarm(kind, False, None, 0.3, ZONE_OPEN, known_at=100.0)
    waiting = low_flow(closed, True, 100.0, 600.0, dhw=False)
    # The stretch's phase begins with it: the flame as it reads (here not known) and its start.
    assert waiting == Alarm(
        kind,
        False,
        None,
        0.02,
        ZONE_OPEN,
        since=100.0,
        known_at=100.0,
        burning=None,
        phase_since=100.0,
    )
    later = 100.0 + LOW_FLOW_HOLD_S
    on = low_flow([valve_zone(0.0, later)], True, later, 600.0, waiting, dhw=False)
    assert replace(on, burning=None, phase_since=None) == Alarm(
        kind, True, Level.WARNING, 0.0, ZONE_OPEN, since=100.0, known_at=later
    )


def test_closed_valves_with_the_pump_off_are_no_low_flow() -> None:
    """Negative: the valves closed past the wait, but the pump off — no low flow, and no wait."""
    later = 100.0 + LOW_FLOW_HOLD_S
    waiting = low_flow([valve_zone(0.0)], True, 100.0, 600.0, dhw=False)
    off = low_flow([valve_zone(0.0, later)], False, later, 600.0, waiting, dhw=False)
    assert (off.active, off.since) == (False, None)


def test_a_valve_open_exactly_at_the_zone_threshold_counts_as_closed() -> None:
    """A valve open at exactly ``ZONE_OPEN`` takes no heat: with the pump running for the wait,
    the low-flow warning comes on."""
    later = 100.0 + LOW_FLOW_HOLD_S
    edge = low_flow([valve_zone(ZONE_OPEN)], True, 100.0, 600.0, dhw=False)
    at_limit = low_flow([valve_zone(ZONE_OPEN, later)], True, later, 600.0, edge, dhw=False)
    assert at_limit.active is True


# --- W62: the warning judges by the way for the water (``water_path``), not VT's share ----------


def share_zone(
    share: float | None, path: float | None, t: float = 100.0, zone_id: str = "z"
) -> ZoneState:
    return ZoneState(zone_id, valve_open=share, water_path=path, reported_at=t)


def test_a_zones_share_beside_its_water_path_is_ignored() -> None:
    """The share VT's power hook tells (``valve_open``) is no longer read by the warning: a share
    of 90 % over a valve that stands closed is a closed way, and a share of 0 over a valve that
    stands wide open is an open one."""
    later = 100.0 + LOW_FLOW_HOLD_S
    closed = [share_zone(0.9, 0.0)]
    waiting = low_flow(closed, True, 100.0, 600.0, dhw=False)
    assert (waiting.active, waiting.since, waiting.value) == (False, 100.0, 0.0)
    on = low_flow([share_zone(0.9, 0.0, later)], True, later, 600.0, waiting, dhw=False)
    assert on.active is True
    open_way = low_flow([share_zone(0.0, 0.5)], True, 100.0, 600.0, dhw=False)
    assert (open_way.active, open_way.value, open_way.since) == (False, 0.5, None)
    kept_off = low_flow([share_zone(0.0, 0.5, later)], True, later, 600.0, waiting, dhw=False)
    assert kept_off.active is False  # an open valve ends the wait


def test_a_share_alone_is_no_valve_reading() -> None:
    """Negative: a zone VT gives a share but whose way is not known is not judged by the share —
    not closed because the share is 0, not open because it is 1."""
    for share in (0.0, 0.02, 1.0):
        result = low_flow([share_zone(share, None)], True, 100.0, 600.0, dhw=False)
        assert (result.active, result.reason) == (None, "zone_without_valve"), share


def test_a_zone_with_a_way_and_no_share_is_judged() -> None:
    """A relay or a valve VT tells no share of: its way alone judges it — closed, the wait begins
    and the warning comes; open, no warning."""
    later = 100.0 + LOW_FLOW_HOLD_S
    waiting = low_flow([share_zone(None, 0.0)], True, 100.0, 600.0, dhw=False)
    assert (waiting.active, waiting.reason) == (False, None)
    on = low_flow([share_zone(None, 0.0, later)], True, later, 600.0, waiting, dhw=False)
    assert on.active is True
    assert low_flow([share_zone(None, 1.0)], True, 100.0, 600.0, dhw=False).active is False


def test_relays_and_valves_together_all_closed_raise_the_warning_and_one_open_way_clears_it() -> (
    None
):
    """Rooms on relays (way 0 or 1) and on valves (0 to 1) are one set: all closed past the wait,
    with the pump running, is the warning; any one above ``ZONE_OPEN`` clears it."""
    later = 100.0 + LOW_FLOW_HOLD_S

    def house(relay: float, valve: float, t: float) -> list[ZoneState]:
        return [share_zone(None, relay, t, "relay"), share_zone(0.0, valve, t, "valve")]

    waiting = low_flow(house(0.0, 0.0, 100.0), True, 100.0, 600.0, dhw=False)
    on = low_flow(house(0.0, 0.0, later), True, later, 600.0, waiting, dhw=False)
    assert (on.active, on.level) == (True, Level.WARNING)
    for relay, valve in ((1.0, 0.0), (0.0, 0.06), (0.0, 1.0)):
        cleared = low_flow(house(relay, valve, later + 1), True, later + 1, 600.0, on, dhw=False)
        assert (cleared.active, cleared.since) == (False, None), (relay, valve)
    at_limit = low_flow(house(0.0, ZONE_OPEN, later + 1), True, later + 1, 600.0, on, dhw=False)
    assert at_limit.active is True  # exactly at the limit is closed


def test_a_zone_not_known_beside_closed_ones_is_not_judged_and_held() -> None:
    """The lost zone may be the open one: with the others closed the warning is not judged —
    held as it was, then unknown after the hour (``settle``) — and never raised from the closed
    ones alone."""
    later = 100.0 + LOW_FLOW_HOLD_S
    waiting = low_flow([share_zone(None, 0.0)], True, 100.0, 600.0, dhw=False)
    on = low_flow([share_zone(None, 0.0, later)], True, later, 600.0, waiting, dhw=False)
    assert on.active is True
    lost = [share_zone(None, 0.0, later + 60), share_zone(None, None, later + 60, "lost")]
    held_on = low_flow(lost, True, later + 60, 600.0, on, dhw=False)
    assert (held_on.active, held_on.reason, held_on.since) == (True, HELD, 100.0)
    early = [share_zone(None, 0.0, 160.0), share_zone(None, None, 160.0, "lost")]
    fresh = low_flow(early, True, 160.0, 600.0, waiting, dhw=False)
    assert (fresh.active, fresh.reason) == (False, HELD)
    nothing_before = low_flow(lost, True, later + 60, 600.0, dhw=False)
    assert (nothing_before.active, nothing_before.reason) == (None, "zone_without_valve")
    gone = [share_zone(None, 0.0, later + 3700), share_zone(None, None, later + 3700, "lost")]
    after_an_hour = low_flow(gone, True, later + 3700, 600.0, held_on, dhw=False)
    assert (after_an_hour.active, after_an_hour.reason) == (None, "zone_without_valve")


def test_a_lost_zone_starts_the_wait_again() -> None:
    """A gap in what is judged restarts the wait, as every other gap does: closed, a zone lost
    for a moment, closed again — the wait counts from the second closed reading. An active
    warning keeps its first ``since`` through the gap (PB-64)."""
    both = [share_zone(None, 0.0, 0.0), share_zone(None, 0.0, 0.0, "b")]

    def at(t: float, lost: bool) -> list[ZoneState]:
        second = share_zone(None, None if lost else 0.0, t, "b")
        return [share_zone(None, 0.0, t), second]

    first = low_flow(both, True, 0.0, None, None, dhw=False)
    gap = low_flow(at(120.0, True), True, 120.0, None, first, dhw=False)
    assert (gap.active, gap.reason) == (False, HELD)
    again = low_flow(at(180.0, False), True, 180.0, None, gap, dhw=False)
    assert (again.active, again.since) == (False, 180.0)
    early = low_flow(at(LOW_FLOW_HOLD_S, False), True, LOW_FLOW_HOLD_S, None, again, dhw=False)
    assert early.active is False  # the wait from the first reading, not from the gap
    due = 180.0 + LOW_FLOW_HOLD_S
    assert low_flow(at(due, False), True, due, None, again, dhw=False).active is True


def test_a_zone_not_known_beside_an_open_one_does_not_keep_the_warning_off() -> None:
    """One room known to stand above ``ZONE_OPEN`` settles it as no low flow, whatever the
    others give — a zone not known beside it does not make it unknown."""
    zones = [share_zone(None, 0.3), share_zone(None, None, zone_id="lost"), share_zone(0.0, 0.0)]
    result = low_flow(zones, True, 100.0, 600.0, dhw=False)
    assert (result.active, result.reason, result.value) == (False, None, 0.3)
    only_lost_and_open = low_flow(zones[:2], True, 100.0, 600.0, dhw=False)
    assert only_lost_and_open.active is False


def test_a_lost_zone_beside_an_open_one_clears_an_active_warning_at_once() -> None:
    """Until now a lost valve kept its last share, so a warning stayed on for an hour with a
    valve wide open; now the open way clears it, with no hold."""
    later = 100.0 + LOW_FLOW_HOLD_S
    waiting = low_flow([share_zone(None, 0.0)], True, 100.0, 600.0, dhw=False)
    on = low_flow([share_zone(None, 0.0, later)], True, later, 600.0, waiting, dhw=False)
    assert on.active is True
    opened = [share_zone(None, 0.3, later + 1), share_zone(None, None, later + 1, "lost")]
    cleared = low_flow(opened, True, later + 1, 600.0, on, dhw=False)
    assert (cleared.active, cleared.reason, cleared.level, cleared.since) == (
        False,
        None,
        None,
        None,
    )
    # And closed again, the wait begins anew: no warning from the old since.
    closed = [share_zone(None, 0.0, later + 2), share_zone(None, 0.0, later + 2, "b")]
    again = low_flow(closed, True, later + 2, 600.0, cleared, dhw=False)
    assert (again.active, again.since) == (False, later + 2)


def test_a_lost_zone_that_is_stale_and_an_open_one_that_is_stale_are_not_counted() -> None:
    """Only fresh zones count: an open way last read long ago settles nothing, a lost zone last
    read long ago does not make the warning unjudged."""
    stale_open = [share_zone(None, 0.5, -5000.0, "old"), share_zone(None, 0.0)]
    waiting = low_flow(stale_open, True, 100.0, 600.0, dhw=False)
    assert (waiting.active, waiting.since) == (False, 100.0)
    stale_lost = [share_zone(None, None, -5000.0, "old"), share_zone(None, 0.0)]
    judged = low_flow(stale_lost, True, 100.0, 600.0, dhw=False)
    assert (judged.active, judged.reason, judged.since) == (False, None, 100.0)
    all_stale = low_flow([share_zone(None, 0.0, -5000.0)], True, 100.0, 600.0, dhw=False)
    assert (all_stale.active, all_stale.reason) == (None, "no_fresh_zone")


def test_a_pump_known_to_stand_still_settles_the_warning_whatever_cannot_be_read() -> None:
    """A pump known to stand still is no low flow: with a zone's way not known beside it, and
    nothing known before, the warning is off — no reason, not unknown; with the warning raised
    before, it clears at once and is not held."""
    later = 100.0 + LOW_FLOW_HOLD_S
    lost = [share_zone(None, None), share_zone(None, 0.0, zone_id="b")]
    nothing_before = low_flow(lost, False, 100.0, 600.0, dhw=False)
    assert (nothing_before.active, nothing_before.reason) == (False, None)
    waiting = low_flow([share_zone(None, 0.0)], True, 100.0, 600.0, dhw=False)
    on = low_flow([share_zone(None, 0.0, later)], True, later, 600.0, waiting, dhw=False)
    assert on.active is True
    lost_later = [share_zone(None, None, later + 10), share_zone(None, 0.0, later + 10, "b")]
    cleared = low_flow(lost_later, False, later + 10, 600.0, on, dhw=False)
    assert (cleared.active, cleared.reason, cleared.level, cleared.since) == (
        False,
        None,
        None,
        None,
    )
    still_waiting = low_flow(lost, False, 160.0, 600.0, waiting, dhw=False)
    assert (still_waiting.active, still_waiting.reason) == (False, None)
    # Negative: a pump not known is no pump standing still — the lost zone leaves it unjudged.
    unknown = low_flow(lost, None, 100.0, 600.0, dhw=False)
    assert (unknown.active, unknown.reason) == (None, "no_pump_signal")
    # And a pump running with the same zone lost is held, as before.
    running = low_flow(lost_later, True, later + 10, 600.0, on, dhw=False)
    assert (running.active, running.reason) == (True, HELD)


def test_the_limit_and_the_wait_of_the_low_flow_warning() -> None:
    """5 % as before W62, and 5 minutes (the owner, 2026-12-28; 15 before)."""
    assert ZONE_OPEN == 0.05
    assert LOW_FLOW_HOLD_S == 5 * 60.0


def test_a_circuit_whose_own_sensor_does_not_read_is_unread_not_unmeasured() -> None:
    """Negative: a fixed or mixed circuit whose own flow sensor is mapped but does not read now
    has no reading — held, then unknown — rather than being a circuit nothing measures."""
    fixed = Circuit("floor", CircuitControl.PASSIVE_FIXED, 35.0, max_flow=40.0)
    mixed = Circuit("mix", CircuitControl.SEPARATE, max_flow=40.0)
    for circuit in (fixed, mixed):
        assert circuit_flow(circuit, 46.0, None, own_mapped=True) == (None, NO_FLOW_READING)


def test_every_circuit_too_hot_state_carries_its_kind_flow_and_limit() -> None:
    """Field by field: not measured, unknown, below the alarm temperature, waiting above it, on,
    and kept on by its hysteresis."""
    kind = AlarmKind.CIRCUIT_TOO_HOT
    unmeasured = circuit_too_hot(None, 45.0, 10 * MIN, 0.0, None, CIRCUIT_NOT_MEASURED)
    assert unmeasured == Alarm(kind, False, limit=45.0, reason=CIRCUIT_NOT_MEASURED, known_at=0.0)
    unknown = circuit_too_hot(None, 45.0, 10 * MIN, 0.0, None)
    assert unknown == Alarm(kind, None, limit=45.0, reason=NO_FLOW_READING)
    below = circuit_too_hot(44.0, 45.0, 10 * MIN, 0.0, None)
    assert below == Alarm(kind, False, None, 44.0, 45.0, known_at=0.0)
    waiting = circuit_too_hot(46.0, 45.0, 10 * MIN, 0.0, None)
    assert waiting == Alarm(kind, False, None, 46.0, 45.0, since=0.0, known_at=0.0)
    on = circuit_too_hot(46.0, 45.0, 10 * MIN, 10 * MIN, waiting)
    assert on == Alarm(kind, True, Level.WARNING, 46.0, 45.0, since=0.0, known_at=10 * MIN)
    kept = circuit_too_hot(44.5, 45.0, 10 * MIN, 11 * MIN, on)
    assert kept == Alarm(kind, True, Level.WARNING, 44.5, 45.0, since=0.0, known_at=11 * MIN)


def test_a_flow_at_the_alarm_temperature_is_not_above_it() -> None:
    """Negative: only a flow above the alarm temperature counts — at exactly 45 °C for longer
    than the wait it never comes on, and no wait begins."""
    alarm: Alarm | None = None
    for minute in range(12):
        alarm = circuit_too_hot(45.0, 45.0, 10 * MIN, minute * MIN, alarm)
        expected = Alarm(AlarmKind.CIRCUIT_TOO_HOT, False, None, 45.0, 45.0, known_at=minute * MIN)
        assert alarm == expected, minute


# --- I13.5: the hysteresis drift over weeks ---------------------------------------------------

DAY_S = 86400.0
WEEKS_NOW = 100 * DAY_S


def medians(base: list[float], recent: list[float]) -> list[tuple[float, float]]:
    """Daily medians: ``base`` on the days from 42 days before now on, ``recent`` on the last
    days up to now; nothing in between counts."""
    return [
        *((WEEKS_NOW - (42 - i) * DAY_S, m) for i, m in enumerate(base)),
        (WEEKS_NOW - 14 * DAY_S, 99.0),  # between the windows: in neither
        *((WEEKS_NOW - (len(recent) - i) * DAY_S, m) for i, m in enumerate(recent)),
    ]


def test_a_day_needs_five_pauses_for_its_median() -> None:
    assert day_median([8.0, 9.0, 10.0, 11.0]) is None
    assert day_median([8.0, 9.0, 10.0, 11.0, 30.0]) == 10.0


def test_a_slow_drift_of_a_kelvin_a_week_shows_over_the_weeks() -> None:
    """A hysteresis falling 1 K a week (1/7 K a day): the last week's medians against the base's,
    28 days apart in the middle — 4 K, past the 3 K floor: a warning, compared over weeks."""
    days = [(WEEKS_NOW - k * DAY_S, 10.0 + k / 7) for k in range(1, 43)]
    alarm = slow_hysteresis_drift(days, WEEKS_NOW)
    assert alarm.active is True
    assert alarm.level is Level.WARNING
    assert alarm.value == pytest.approx(-4.0)
    assert (alarm.limit, alarm.basis) == (3.0, WEEKS)


def test_a_steady_hysteresis_over_the_weeks_is_no_warning() -> None:
    alarm = slow_hysteresis_drift(medians([10.0] * 21, [10.5] * 7), WEEKS_NOW)
    assert alarm.active is False
    assert alarm.level is None
    assert alarm.value == pytest.approx(0.5)


def test_a_noisy_base_raises_the_limit_above_the_floor() -> None:
    """A base whose days scatter by ±3 K: twice its robust spread, 8.9 K, is the limit — a 4 K
    change is no warning there."""
    alarm = slow_hysteresis_drift(medians([7.0, 13.0] * 10 + [10.0], [14.0] * 7), WEEKS_NOW)
    assert alarm.limit == pytest.approx(8.9)
    assert alarm.active is False


@pytest.mark.parametrize(("base", "recent"), [(9, 7), (21, 3)])
def test_too_few_days_leave_the_weeks_unjudged(base: int, recent: int) -> None:
    """Under 10 base days or 4 recent ones: unknown, with its floor."""
    alarm = slow_hysteresis_drift(medians([10.0] * base, [20.0] * recent), WEEKS_NOW)
    assert alarm == Alarm(
        AlarmKind.HYSTERESIS_DRIFT, None, limit=3.0, reason=UNKNOWN_INPUT, basis=WEEKS
    )


def test_either_check_warns_the_fast_one_first() -> None:
    kind = AlarmKind.HYSTERESIS_DRIFT
    fast_on = Alarm(kind, True, Level.WARNING, 5.0, 3.0, basis=LAST_DAY)
    fast_off = Alarm(kind, False, None, 1.0, 3.0, basis=LAST_DAY)
    fast_unknown = Alarm(kind, None, limit=3.0, reason=NO_ZONE_DATA, basis=LAST_DAY)
    slow_on = Alarm(kind, True, Level.WARNING, 4.0, 3.0, basis=WEEKS)
    slow_off = Alarm(kind, False, None, 0.5, 3.0, basis=WEEKS)
    slow_unknown = Alarm(kind, None, limit=3.0, reason=UNKNOWN_INPUT, basis=WEEKS)
    assert either_drift(fast_on, slow_on) is fast_on
    assert either_drift(fast_off, slow_on) is slow_on
    assert either_drift(fast_unknown, slow_off) is slow_off
    assert either_drift(fast_off, slow_unknown) is fast_off
    assert either_drift(fast_unknown, slow_unknown) is fast_unknown


# --- The owner's decision of 2026-11-30: the monitor on the published evidence ------------------


def test_the_starts_limit_follows_the_boilers_anti_cycling_time() -> None:
    """60 ÷ (the boiler's anti-cycling time + 2 min) starts an hour, to a tenth — 12 with the
    common 3 min, 6.7 with Wolf's 7, 2.7 with Vaillant's 20 — never above the default 12; none
    given: 12."""
    assert starts_limit(None) == DEFAULT_FREQUENT_STARTS_PER_HOUR == 12
    assert starts_limit(3.0) == 12.0
    assert starts_limit(7.0) == 6.7
    assert starts_limit(20.0) == 2.7
    assert starts_limit(0.0) == 12.0  # 30 by the formula: a shorter time makes no more fine
    assert starts_limit(2.5) == 12.0


def test_frequent_starts_alarms_at_the_limit_the_anti_cycling_time_gives() -> None:
    """With a 7-min anti-cycling time the alarm comes above 6.7 starts in the hour: 7 is the
    alarm, 6 is not."""
    limit = starts_limit(7.0)
    alarm = frequent_starts(starts(7), HOUR, limit)
    assert (alarm.active, alarm.level, alarm.value, alarm.limit) == (True, Level.ALARM, 7.0, 6.7)
    assert frequent_starts(starts(6), HOUR, limit).active is False


def test_the_counters_limit_follows_the_boilers_tries() -> None:
    """More than 2 rises a day by default — 3 or more; with the boiler's tries before a lockout
    given, one lockout's worth: more than tries less one."""
    assert counter_limit(None) == COUNTER_RISES_PER_DAY == 2
    assert counter_limit(5) == 4
    assert counter_limit(1) == 0
    rising = Series([(0.0, 10.0), (HOUR, 14.0)])  # 4 rises in the day
    assert unstable_ignition([], DAY, counters=[rising]).level is Level.ALARM
    five = unstable_ignition([], DAY, counters=[rising], tries=5)
    assert (five.active, five.limit) == (False, 4.0)


def a_counter(*days_back: float) -> Series[float]:
    """A counter rising by one at each of ``days_back`` days before ``NOW``."""
    points = [(0.0, 10.0)]
    for i, back in enumerate(sorted(days_back, reverse=True)):
        points.append((NOW - back * DAY, 11.0 + i))
    return Series(points)


def test_rises_on_two_days_of_seven_are_a_warning() -> None:
    """The slow rule: a rise on 2 or more of the last 7 days is a warning, though no day passes
    the alarm's limit; a rise on one day, or the other more than 7 days back, is none."""
    assert days_with_rises([a_counter(0.5, 3.5)], NOW) == 2
    alarm = unstable_ignition([], NOW, counters=[a_counter(0.5, 3.5)])
    assert (alarm.active, alarm.level, alarm.value, alarm.basis) == (True, Level.WARNING, 2.0, WEEK)
    assert alarm.limit == 1.0  # more than 1 day
    quiet = unstable_ignition([], NOW, counters=[a_counter(3.5)])
    assert (quiet.active, quiet.basis) == (False, LAST_DAY)
    old = unstable_ignition([], NOW, counters=[a_counter(0.5, 7.5)])
    assert old.active is False
    # Either counter's rise makes the day: two counters, one day each.
    assert days_with_rises([a_counter(1.5), a_counter(5.5)], NOW) == 2


def test_the_day_alarm_comes_before_the_weeks_warning_and_clears_by_its_margin() -> None:
    """Three rises today are the alarm, whatever the week; as the day's count falls to 2, then 1,
    the alarm holds (P-82: it clears at 0), and the week's warning speaks once it has cleared —
    a rise three days back, one exactly at a day's edge, counts in its day."""
    today = Series(
        [
            (0.0, 10.0),
            (NOW - 3 * DAY, 11.0),
            (NOW - 5 * HOUR, 12.0),
            (NOW - 4 * HOUR, 13.0),
            (NOW - HOUR, 14.0),
        ]
    )
    alarm = unstable_ignition([], NOW, counters=[today])
    assert (alarm.level, alarm.value, alarm.basis) == (Level.ALARM, 3.0, LAST_DAY)
    shown = []
    for at in (NOW + DAY - 4.5 * HOUR, NOW + DAY - 1.5 * HOUR):
        alarm = unstable_ignition([], at, counters=[today], previous=alarm)
        shown.append((alarm.level, alarm.value))
    assert shown == [(Level.ALARM, 2.0), (Level.ALARM, 1.0)]
    cleared = unstable_ignition([], NOW + DAY, counters=[today], previous=alarm)
    assert (cleared.level, cleared.value, cleared.basis) == (Level.WARNING, 2.0, WEEK)


def test_sub_minute_burns_count_in_one_call_for_heat() -> None:
    """3 or more heating burns under a minute within one call — the demand known asking from the
    first to the last — warn; the same burns in three calls do not, nor 2 in one call."""
    burns = [burn(i * 10, 0.5) for i in range(3)]
    one_call = Series([(0.0, True), (40 * MIN, False)])
    alarm = unstable_ignition(burns, DAY, demand=one_call)
    assert (alarm.active, alarm.value, alarm.basis) == (True, 3.0, CALL)
    three_calls = Series(
        [
            (t, on)
            for i in range(3)
            for t, on in (((i * 10) * MIN, True), ((i * 10 + 5) * MIN, False))
        ]
    )
    spread = unstable_ignition(burns, DAY, demand=three_calls)
    assert (spread.active, spread.value) == (False, 1.0)
    assert unstable_ignition(burns[:2], DAY, demand=one_call).active is False


def test_without_the_call_known_the_burns_count_within_fifteen_minutes() -> None:
    """Without the demand known throughout, a cluster is the burns within 15 min of the first's
    start: 3 burns 5 min apart warn, 3 burns 10 min apart do not."""
    close = [burn(i * 5, 0.5) for i in range(3)]
    assert unstable_ignition(close, DAY).value == 3.0
    apart = [burn(i * 10, 0.5) for i in range(3)]
    assert unstable_ignition(apart, DAY).value == 2.0
    # Demand known for part of the stretch only: the 15 min apply.
    partly = Series([(0.0, True), (12 * MIN, None)])
    assert unstable_ignition(apart, DAY, demand=partly).value == 2.0


def test_hot_water_burns_make_no_cluster() -> None:
    """A combi's taps under a minute within one call are left out of the cluster."""
    burns = [burn(i, 0.5, BurnKind.DHW) for i in range(5)]
    assert unstable_ignition(burns, DAY).value == 0.0


def test_the_flue_warning_default_is_90_and_the_alarm_100() -> None:
    """The owner's decision of 2026-11-30: a healthy condensing boiler's flue gas reaches 77–86 °C
    at full power with 80/60 °C water — the warning at 90 °C; the alarm at 100 °C stays."""
    assert (FLUE_GAS_CONDENSING_BAND.warning, FLUE_GAS_CONDENSING_BAND.alarm) == (90.0, 100.0)


def test_a_modulation_falls_in_its_band_of_ten_points() -> None:
    assert [modulation_band(m) for m in (0.0, 9.9, 10.0, 55.0, 100.0, 120.0, -5.0)] == [
        0,
        0,
        1,
        5,
        9,
        9,
        0,
    ]


def burns_over(start_min: float, count: int) -> list[ClassifiedBurn]:
    """``count`` heating burns of 30 min, an hour apart, from ``start_min``."""
    return [burn(start_min + i * 60, 30) for i in range(count)]


def test_fouling_is_judged_at_like_power() -> None:
    """The recent burns ran at high power, the baseline's at low: flue minus return 8 K higher
    with no fouling at all. By modulation band — each window's samples in the band best covered
    in both — no warning; without the modulation the same change stays under the 10 K step."""
    flue = Series([(0.0, 50.0), (DAY, 58.0)])
    back = Series([(0.0, 40.0)])
    baseline, recent = burns_over(0, 4), burns_over(24 * 60, 4)
    # The baseline at 20 %, the recent burns at 85 %: no band shared — every sample, the 10 K.
    modulation = Series([(0.0, 20.0), (DAY, 85.0)])
    by_band = flue_gas_rising(flue, back, baseline, recent, modulation)
    assert (by_band.active, by_band.value) == (False, 8.0)
    assert by_band.limit == FLUE_RISE_UNKNOWN_POWER_K
    shared = Series([(0.0, 20.0), (DAY, 25.0)])  # the same band in both windows
    alarm = flue_gas_rising(flue, back, baseline, recent, shared)
    assert (alarm.active, alarm.value, alarm.limit) == (True, 8.0, DEFAULT_FLUE_RISE_K)
    pooled = flue_gas_rising(flue, back, baseline, recent)
    assert (pooled.active, pooled.limit) == (False, FLUE_RISE_UNKNOWN_POWER_K)


def test_fouling_takes_the_band_best_covered_in_both_windows() -> None:
    """Two bands shared: the one with more samples in its thinner window judges — 30 %, with two
    burns in each window, 1 K up; not 70 %, one burn in each, 10 K up. Too few samples in every
    band and pooled: not judged, against the 10 K."""
    flue = Series([(0.0, 50.0), (DAY, 51.0), (DAY + 120 * MIN, 60.0)])
    back = Series([(0.0, 40.0)])
    baseline, recent = burns_over(0, 3), burns_over(24 * 60, 3)
    modulation = Series([(0.0, 30.0), (120 * MIN, 70.0), (DAY, 30.0), (DAY + 120 * MIN, 70.0)])
    alarm = flue_gas_rising(flue, back, baseline, recent, modulation)
    assert (alarm.active, alarm.value, alarm.limit) == (False, 1.0, DEFAULT_FLUE_RISE_K)
    thin = flue_gas_rising(flue, back, [burn(0, 10)], [burn(24 * 60, 10)], modulation)
    assert thin.active is None
    assert thin.limit == FLUE_RISE_UNKNOWN_POWER_K
    # The modulation mapped but never known: no band, every sample against the 10 K.
    blind = flue_gas_rising(flue, back, baseline, recent, Series([(0.0, None)]))
    assert (blind.value, blind.limit) == (1.0, FLUE_RISE_UNKNOWN_POWER_K)


# --- W61, R14: the low-flow warning and the flame ----------------------------------------------
# The owner's rule of 2027-01-01: 3 minutes while the burner burns, 5 from the flame going out or
# with the flame never known, 8 of the whole stretch at the latest. Once given it stays to the end
# of its stretch. Callers that pass no flame see the flame as not known (5 minutes).


def _low_flow_run(
    times: list[float],
    flame: Any,
    *,
    zones: Any = None,
    pump: bool | None = True,
    **extra: Any,
) -> list[Alarm]:
    """``low_flow`` over closed ways at each of ``times``; ``flame``: a value, or a function of
    the time; ``zones``: a function of the time too."""
    previous: Alarm | None = None
    out: list[Alarm] = []
    for t in times:
        seen = flame(t) if callable(flame) else flame
        rooms = zones(t) if zones is not None else [valve_zone(0.0, t)]
        previous = low_flow(rooms, pump, t, None, previous, dhw=False, flame=seen, **extra)
        out.append(previous)
    return out


def test_the_three_times_are_the_owners() -> None:
    from custom_components.vtherm_smart_boiler.core.alarms import (
        LOW_FLOW_BURNING_S,
        LOW_FLOW_LONGEST_S,
    )

    assert (LOW_FLOW_BURNING_S, LOW_FLOW_HOLD_S, LOW_FLOW_LONGEST_S) == (180.0, 300.0, 480.0)


@pytest.mark.parametrize(
    ("flame", "wait"), [(True, 179.0), (None, 299.0)], ids=["burning", "not_known"]
)
def test_the_warning_comes_at_three_minutes_burning_and_five_with_the_flame_not_known(
    flame: bool | None, wait: float
) -> None:
    start = low_flow([valve_zone(0.0, 0.0)], True, 0.0, None, dhw=False, flame=flame)
    assert start.active is False
    before = low_flow([valve_zone(0.0, wait)], True, wait, None, start, dhw=False, flame=flame)
    assert before.active is False
    due = wait + 1.0
    at = low_flow([valve_zone(0.0, due)], True, due, None, before, dhw=False, flame=flame)
    assert at == Alarm(
        AlarmKind.LOW_FLOW,
        True,
        Level.WARNING,
        0.0,
        ZONE_OPEN,
        since=0.0,
        known_at=due,
        burning=flame,
        phase_since=0.0,
    )


def test_a_caller_that_passes_no_flame_sees_no_change() -> None:
    """The flame is optional: the same alarm as with the flame not known, field by field."""
    for t in (0.0, 299.0, 300.0, 900.0):
        without = low_flow([valve_zone(0.0, 0.0)], True, 0.0, None, dhw=False)
        with_none = low_flow([valve_zone(0.0, 0.0)], True, 0.0, None, dhw=False, flame=None)
        assert without == with_none
        a = low_flow([valve_zone(0.0, t)], True, t, None, without, dhw=False)
        b = low_flow([valve_zone(0.0, t)], True, t, None, with_none, dhw=False, flame=None)
        assert a == b
    at = low_flow([valve_zone(0.0, 300.0)], True, 300.0, None, without, dhw=False)
    assert at.active is True


def test_the_warning_comes_at_five_minutes_with_the_flame_known_out() -> None:
    first, four59, five = _low_flow_run([0.0, 299.0, 300.0], False)
    assert [a.active for a in (first, four59)] == [False, False]
    assert five == Alarm(
        AlarmKind.LOW_FLOW,
        True,
        Level.WARNING,
        0.0,
        ZONE_OPEN,
        since=0.0,
        known_at=300.0,
        burning=False,
        phase_since=0.0,
    )


def test_a_flame_that_lights_again_before_five_minutes_gets_three_minutes_from_the_light() -> None:
    """Out from the start, lit at 200 (before the 5 minutes): a new phase; the warning 3 minutes
    from the light, at 380."""
    run = _low_flow_run([0.0, 100.0, 199.0, 200.0, 379.0, 380.0], lambda t: t >= 200.0)
    assert [a.active for a in run] == [False, False, False, False, False, True]
    assert run[-1].since == 0.0


def test_a_flame_that_lights_at_once_is_a_burn_from_its_light_not_from_the_start() -> None:
    run = _low_flow_run([0.0, 100.0, 279.0, 280.0], lambda t: t >= 100.0)
    assert [a.active for a in run] == [False, False, False, True]


def test_a_flame_on_and_off_every_minute_warns_at_eight_minutes() -> None:
    """On at each even minute, off at each odd one: no phase lasts its own time; the whole
    stretch's 8 minutes bring the warning."""
    times = [float(t) for t in range(0, 1201, 60)]
    for odd in (0, 1):
        run = _low_flow_run(times, lambda t, odd=odd: int(t // 60) % 2 == odd)
        first = next(t for t, a in zip(times, run, strict=True) if a.active)
        assert first == 480.0


def test_once_given_the_warning_stays_to_the_end_of_its_stretch() -> None:
    """Given at three minutes with the flame burning; the flame out at 5:30: it stays, with the
    same ``since`` and no second warning."""
    times = [float(t) for t in range(0, 1801, 30)]
    run = _low_flow_run(times, lambda t: t < 330.0)
    actives = [a.active for a in run]
    first = actives.index(True)
    assert times[first] == 180.0
    assert all(actives[first:])
    assert {a.since for a in run[first:]} == {0.0}
    rises = sum(1 for before, after in pairwise(actives) if after and not before)
    assert rises == 1


@pytest.mark.parametrize("later", [None, False, True])
def test_a_given_warning_stays_whatever_the_flame_does_after(later: bool | None) -> None:
    on = _low_flow_run([0.0, 600.0], False)[-1]
    assert on.active is True
    again = low_flow([valve_zone(0.0, 900.0)], True, 900.0, None, on, dhw=False, flame=later)
    assert (again.active, again.since) == (True, 0.0)


def test_the_stretch_ending_ends_the_warning_and_the_next_waits_five_minutes_again() -> None:
    times = [0.0, 600.0]
    on = _low_flow_run(times, False)[-1]
    assert on.active is True
    opened = low_flow([valve_zone(0.5, 660.0)], True, 660.0, None, on, dhw=False, flame=False)
    assert (opened.active, opened.since) == (False, None)
    run = _low_flow_run([700.0, 850.0, 999.0, 1000.0], False)
    assert [a.active for a in run] == [False, False, False, True]


def test_a_pump_that_stops_ends_the_stretch_whatever_the_flame_says() -> None:
    on = _low_flow_run([0.0, 600.0], False)[-1]
    off = low_flow([valve_zone(0.0, 700.0)], False, 700.0, None, on, dhw=False, flame=False)
    assert (off.active, off.since) == (False, None)
    flame_on = low_flow([valve_zone(0.0, 700.0)], False, 700.0, None, on, dhw=False, flame=True)
    assert (flame_on.active, flame_on.since) == (False, None)


def test_a_gap_that_cannot_be_judged_starts_the_five_minutes_again() -> None:
    """A draw of hot water in the middle of a stretch: the wait starts again — with the flame
    known out, the five minutes from the new start."""
    run = []
    previous: Alarm | None = None
    steps = (
        (0.0, False),
        (200.0, True),
        (260.0, False),
        (559.0, False),
        (560.0, False),
    )
    for t, dhw in steps:
        previous = low_flow([valve_zone(0.0, t)], True, t, None, previous, dhw=dhw, flame=False)
        run.append(previous)
    assert [a.active for a in run[3:]] == [False, True]
    assert run[3].since == 260.0


def test_a_clock_set_back_starts_the_five_minutes_again_now() -> None:
    first = low_flow([valve_zone(0.0, 10_000.0)], True, 10_000.0, None, dhw=False, flame=False)
    back = low_flow([valve_zone(0.0, 6_400.0)], True, 6_400.0, None, first, dhw=False, flame=False)
    assert back.since == 6_400.0
    at_499 = low_flow([valve_zone(0.0, 6_699.0)], True, 6_699.0, None, back, dhw=False, flame=False)
    assert at_499.active is False
    five = low_flow([valve_zone(0.0, 6_700.0)], True, 6_700.0, None, at_499, dhw=False, flame=False)
    assert five.active is True


@pytest.mark.parametrize("flame", ["off", "false", "", math.nan, 1.5, [], {}])
def test_a_flame_that_is_no_yes_or_no_never_delays_the_warning_past_five_minutes(
    flame: Any,
) -> None:
    """Negative: the core takes a yes, a no or not known; the entity's reading is judged before it
    (the integration test gives junk states). Were junk handed in all the same, nothing raises, the
    warning is not there at the start and never later than the 5 minutes of the rule."""
    run = _low_flow_run([0.0, 300.0], flame)
    assert [a.active for a in run] == [False, True]


@pytest.mark.parametrize("flame", [False, True, None])
def test_what_cannot_be_judged_is_not_judged_whatever_the_flame(flame: bool | None) -> None:
    """Negative: the flame never makes a bypass, a missing pump signal, a hot-water draw or a
    lost zone judgeable: the same alarm as with no flame."""
    zones = [valve_zone(0.0, 100.0)]
    for pump, extra in (
        (True, {"bypass": True}),
        (None, {}),
        (True, {"dhw": True}),
    ):
        args = {"dhw": False, **extra}
        plain = low_flow(zones, pump, 100.0, 600.0, **args)
        with_flame = low_flow(zones, pump, 100.0, 600.0, flame=flame, **args)
        assert plain == with_flame
    lost = [ZoneState("z", water_path=None, reported_at=100.0)]
    assert low_flow(lost, True, 100.0, 600.0, dhw=False) == low_flow(
        lost, True, 100.0, 600.0, dhw=False, flame=flame
    )
    unjudged = low_flow(zones, None, 100.0, 600.0, dhw=False, flame=flame)
    assert unjudged.active is None


def test_an_open_way_is_no_low_flow_with_the_flame_out_either() -> None:
    run = _low_flow_run([0.0, 600.0, 1200.0], False, zones=lambda t: [valve_zone(0.5, t)])
    assert [a.active for a in run] == [False, False, False]
    assert {a.since for a in run} == {None}
