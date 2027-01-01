"""Daily summaries: what the diagnosis needs from each day, adding up across days."""

from __future__ import annotations

import copy
import json
import math
from dataclasses import fields, replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.building import LoadFit
from custom_components.vtherm_smart_boiler.core.daily import (
    KEEP_DAYS,
    DaySummary,
    diagnosis_over_days,
    fit_building,
    fit_points,
    impossible,
    outdoor_distribution,
    settings_key,
    summarize_day,
)
from custom_components.vtherm_smart_boiler.core.diagnosis import (
    ESTIMATE_ONLY,
    Diagnosis,
    DiagnosisOptions,
    LoadBasis,
    ProvisionalCause,
    ReasonCode,
    StartsMethod,
)
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.parameters import (
    DEFAULT_CONFIDENCE,
    Estimate,
    ParameterKey,
    ParameterSet,
    Source,
)
from custom_components.vtherm_smart_boiler.core.season import (
    BandFigures,
    SeasonReference,
    band_of,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.starts import Cause, StartSplit

MIN = 60.0
HOUR = 3600.0
DAY = 86400.0


def cycling(days: int, every_min: float = 30.0, gaps: bool = False) -> History:
    """A burn of 10 minutes every ``every_min``; ``gaps``: half a minute unknown at each noon."""
    flame = Series[bool]([(0, False)])
    step = every_min * MIN
    for k in range(int(days * DAY // step)):
        t = k * step
        if gaps and t % DAY == 12 * HOUR:
            flame.append(t + 1, None)
            flame.append(t + 31, False)
        flame.append(t + 5 * MIN, True)
        flame.append(t + 15 * MIN, False)
    return History(
        signals={
            Signal.FLAME: flame,
            Signal.RETURN: Series([(0, 45.0)]),
            Signal.DHW_ACTIVE: Series([(0, False)]),  # every burn heats
        },
        weather=Series([(0, 8.0)]),
    )


PARAMETERS = ParameterSet().with_estimate(
    ParameterKey.LOSS_COEFFICIENT, Estimate(0.2, Source.ENTERED)
)


def days_of(history: History, count: int) -> list[DaySummary]:
    return [summarize_day(history, PARAMETERS, d * DAY, (d + 1) * DAY) for d in range(count)]


def test_a_day_keeps_what_adds_up_and_round_trips() -> None:
    [day] = days_of(cycling(1), 1)
    assert day.observed_s == DAY
    assert day.starts == 48
    assert day.heating_s == DAY  # a burn in every hour
    assert day.condensing_basis_s == pytest.approx(8 * HOUR)
    assert day.degree_days == pytest.approx(7.0)
    assert DaySummary.from_dict(day.to_dict()) == day


def test_a_day_keeps_its_heating_starts_by_hour() -> None:
    """I10.7: a day keeps its heating starts hour by hour from its start — as many hours as the
    day has, 23 or 25 at a clock change — adding up to its starts; a burn across midnight counts
    in the last hour of the day it started in."""
    [day] = days_of(cycling(1), 1)
    assert day.hourly_starts == (2,) * 24
    first = summarize_day(midnight_burn(), POWER, 0, DAY, known_until=2 * DAY)
    assert first.hourly_starts is not None
    assert (first.hourly_starts[23], sum(first.hourly_starts)) == (1, 1)
    second = summarize_day(midnight_burn(), POWER, DAY, 2 * DAY, known_until=2 * DAY)
    assert second.hourly_starts == (0,) * 24
    short = summarize_day(cycling(2), PARAMETERS, 0, 23 * HOUR)
    assert short.hourly_starts == (2,) * 23
    assert sum(short.hourly_starts) == short.starts


def test_a_day_stored_before_its_hours_were_kept_reads_without_them() -> None:
    [day] = days_of(cycling(1), 1)
    stored = day.to_dict()
    assert stored["hourly_starts"] == [2] * 24
    del stored["hourly_starts"]
    assert DaySummary.from_dict(stored).hourly_starts is None


def test_a_day_keeps_its_starts_by_trigger() -> None:
    """I16.4: a day keeps its heating starts split by trigger — here VT's helper on 2 min before
    each burn and off as it ends: every start VT's call, each call 12 min long (not short) —
    and a day stored before reads without it."""
    history = cycling(1)
    called = Series[bool]([(0, False)])
    for k in range(48):
        t = k * 30 * MIN
        called.append(t + 3 * MIN, True)
        called.append(t + 15 * MIN, False)
    history.vt_called = called
    [day] = days_of(history, 1)
    assert day.start_split == StartSplit(call=48)
    stored = day.to_dict()
    assert stored["start_split"] == {
        "call": 48,
        "restart": 0,
        "hot_water": 0,
        "unknown": 0,
        "short_calls": 0,
        "interface_restart": 0,  # I22.19
        "hold": 0,  # W61
        "pause": 0,  # W4
    }
    del stored["start_split"]
    assert DaySummary.from_dict(stored).start_split is None
    [plain] = days_of(cycling(1), 1)  # no call known: not told
    assert plain.start_split == StartSplit(unknown=48)


def test_the_diagnosis_adds_up_the_days_splits() -> None:
    """The window's starts by trigger, over the days that kept them; with none, none."""
    days = days_of(cycling(10), 10)
    kept = [
        replace(day, start_split=StartSplit(call=40, restart=8, short_calls=30)) for day in days
    ]
    kept[0] = replace(kept[0], start_split=None)  # stored before the split was kept
    result = diagnosis_over_days(kept, WEEK)
    starts = next(r for r in result.reasons if r.code.value.endswith("starts"))
    assert starts.triggers == StartSplit(call=360, restart=72, short_calls=270)
    assert starts.cause is Cause.VT_SETUP
    none = diagnosis_over_days([replace(day, start_split=None) for day in days], WEEK)
    starts = next(r for r in none.reasons if r.code.value.endswith("starts"))
    assert starts.triggers is None


def test_the_diagnosis_is_reached_despite_short_gaps() -> None:
    """P17: seconds of unknown flame after a restart no longer keep the diagnosis away."""
    days = days_of(cycling(7, gaps=True), 7)
    assert all(d.observed_s < DAY for d in days)
    result = diagnosis_over_days(days, DiagnosisOptions(min_days=7.0))
    assert result.diagnosis is not Diagnosis.NOT_ENOUGH_DATA


def test_a_monitoring_period_longer_than_a_week_is_reachable() -> None:
    days = days_of(cycling(14), 14)
    assert diagnosis_over_days(days[:7], DiagnosisOptions(min_days=14.0)).diagnosis is (
        Diagnosis.NOT_ENOUGH_DATA
    )
    assert diagnosis_over_days(days, DiagnosisOptions(min_days=14.0)).diagnosis is not (
        Diagnosis.NOT_ENOUGH_DATA
    )


def test_the_window_takes_the_latest_days_with_data() -> None:
    """Three days of cycling five times an hour, then seven calm days at one start an hour: a
    seven-day window sees only the calm ones; a day without data is not one of them."""
    busy = days_of(cycling(3, every_min=12.0), 3)
    calm = [
        summarize_day(cycling(10, every_min=60.0), PARAMETERS, d * DAY, (d + 1) * DAY)
        for d in range(3, 10)
    ]
    empty = DaySummary.empty(10 * DAY, 11 * DAY)
    options = DiagnosisOptions(min_days=7.0)
    window = diagnosis_over_days([*busy, *calm, empty], options, window_days=7)
    codes = {r.code.value: r.value for r in window.reasons}
    assert codes["few_starts"] == pytest.approx(1.0)
    everything = diagnosis_over_days([*busy, *calm, empty], options)
    assert "few_starts" not in {r.code.value for r in everything.reasons}


def test_a_day_keeps_its_outdoor_mean_and_heat_for_the_building_fit() -> None:
    """P44: the fit uses every day kept, not only the few the rolling history holds."""
    history = cycling(1)
    history.signals[Signal.MODULATION] = Series([(0, 50.0)])
    parameters = PARAMETERS.with_estimate(
        ParameterKey.BOILER_MIN_POWER, Estimate(4.0, Source.ENTERED)
    ).with_estimate(ParameterKey.BOILER_MAX_POWER, Estimate(24.0, Source.ENTERED))
    day = summarize_day(history, parameters, 0, DAY)
    assert day.outdoor_mean == pytest.approx(8.0)
    assert day.heat_kwh == pytest.approx(8 * 14.0)
    [point] = fit_points([day])
    assert (point.outdoor_mean, point.energy_kwh) == (day.outdoor_mean, day.heat_kwh)
    assert fit_points([DaySummary.empty(0, DAY)]) == []


def test_a_day_of_twenty_three_hours_is_fitted_as_a_whole_day() -> None:
    """P63: the day the clocks go forward has 23 hours; its heat counts as a day's."""
    day = DaySummary(
        0.0, 23 * HOUR, 23 * HOUR, 10, 10, 0, HOUR, 10 * HOUR,
        0.0, 0.0, 7.0, None, outdoor_mean=5.0, heat_kwh=46.0,
    )  # fmt: skip
    [point] = fit_points([day])
    assert point.energy_kwh == pytest.approx(48.0)


def test_a_day_remembers_the_settings_it_was_summarised_with() -> None:
    """A4: a day carries the key of the settings behind it, through the store too."""
    [day] = [summarize_day(cycling(1), PARAMETERS, 0.0, DAY, settings="abc")]
    assert day.settings == "abc"
    assert DaySummary.from_dict(day.to_dict()) == day
    legacy = {k: v for k, v in day.to_dict().items() if k != "settings"}
    assert DaySummary.from_dict(legacy).settings == ""  # stored before it had one


def test_the_settings_key_changes_with_every_setting_that_shapes_a_day() -> None:
    base = {"has_dhw": True, "condensing_return": 55.0, "signals": {"flame": "binary_sensor.f"}}
    assert settings_key(base) == settings_key(dict(reversed(list(base.items()))))
    for changed in (
        base | {"has_dhw": False},
        base | {"condensing_return": 50.0},
        base | {"signals": {"flame": "binary_sensor.g"}},
    ):
        assert settings_key(changed) != settings_key(base)


def test_days_summarised_with_other_settings_are_left_out_and_redone() -> None:
    """A4: the user corrects a setting (the hot-water type, say). Days summarised with the old
    one no longer count; those the history still holds are summarised again."""
    from custom_components.vtherm_smart_boiler.core.analysis import analyse
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions

    history = cycling(9)
    days = [(d * DAY, (d + 1) * DAY) for d in range(1, 9)]
    old = [summarize_day(history, PARAMETERS, a, b, settings="old") for a, b in days]
    result = analyse(history, PARAMETERS, MonitorOptions(), 9 * DAY, days, old, settings="new")
    assert {day.start for day in result.new_days} == {a for a, _b in days}  # all done again
    assert {day.settings for day in result.new_days} == {"new"}
    kept = [summarize_day(history, PARAMETERS, a, b, settings="new") for a, b in days]
    again = analyse(history, PARAMETERS, MonitorOptions(), 9 * DAY, days, kept, settings="new")
    assert again.new_days == ()  # nothing to redo


def test_today_does_not_take_a_place_in_the_diagnosis_window() -> None:
    """A5: with a window as long as the monitoring period, today's first hours took one of its
    days: "not enough data" every night until morning, weeks of data kept."""
    history = cycling(31)
    days = days_of(history, 30)
    today = summarize_day(history, PARAMETERS, 30 * DAY, 30 * DAY + HOUR)  # one hour in
    options = DiagnosisOptions(min_days=7.0)
    result = diagnosis_over_days(days, options, window_days=7, current=today)
    assert result.diagnosis is not Diagnosis.NOT_ENOUGH_DATA


def midnight_burn(end_min: float | None = 20.0) -> History:
    """A heating burn from 23:50 to ``end_min`` minutes past midnight (``None``: still burning),
    at 50 % modulation with the return at 45 °C."""
    flame = Series[bool]([(0, False), (DAY - 10 * MIN, True)])
    if end_min is not None:
        flame.append(DAY + end_min * MIN, False)
    return History(
        signals={
            Signal.FLAME: flame,
            Signal.RETURN: Series([(0, 45.0)]),
            Signal.MODULATION: Series([(0, 50.0)]),
            Signal.DHW_ACTIVE: Series([(0, False)]),
        },
        weather=Series([(0, 8.0)]),
    )


POWER = PARAMETERS.with_estimate(
    ParameterKey.BOILER_MIN_POWER, Estimate(4.0, Source.ENTERED)
).with_estimate(ParameterKey.BOILER_MAX_POWER, Estimate(24.0, Source.ENTERED))


def test_a_burn_across_midnight_is_complete_in_its_start_day() -> None:
    """P-83: a burn from 23:50 to 00:20 is one whole burn of 30 minutes, counted in the day it
    started; its time is split at midnight — 10 minutes in the first day, 20 in the next,
    which has no start."""
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions

    history = midnight_burn()
    first = summarize_day(history, POWER, 0, DAY, known_until=2 * DAY)
    assert (first.starts, first.complete_burns) == (1, 1)
    assert first.burn_s == pytest.approx(10 * MIN)
    assert first.condensing_basis_s == pytest.approx(10 * MIN)
    assert first.heat_kwh == pytest.approx(14.0 * 10 / 60)  # 14 kW at 50 %, 10 minutes
    # Its length is the whole burn's: short below 31 minutes, not below 29.
    longer = MonitorOptions(short_burn_s=31 * MIN)
    assert summarize_day(history, POWER, 0, DAY, longer, known_until=2 * DAY).short_burns == 1
    shorter = MonitorOptions(short_burn_s=29 * MIN)
    assert summarize_day(history, POWER, 0, DAY, shorter, known_until=2 * DAY).short_burns == 0
    second = summarize_day(history, POWER, DAY, 2 * DAY, known_until=2 * DAY)
    assert (second.starts, second.complete_burns, second.short_burns) == (0, 0, 0)
    assert second.burn_s == pytest.approx(20 * MIN)
    assert second.condensing_basis_s == pytest.approx(20 * MIN)
    assert second.heat_kwh == pytest.approx(14.0 * 20 / 60)


def test_a_burn_is_not_followed_past_what_the_history_knows() -> None:
    """P-83's margin stops where the history does: a burn still running when the analysis runs
    is not taken to last twelve more hours."""
    history = midnight_burn(end_min=None)
    day = summarize_day(history, POWER, 0, DAY, known_until=DAY + 3 * MIN)
    assert (day.starts, day.complete_burns) == (1, 0)  # its end is not seen yet
    assert day.burn_s == pytest.approx(10 * MIN)
    today = summarize_day(history, POWER, DAY, DAY + 3 * MIN, known_until=DAY + 3 * MIN)
    assert today.burn_s == pytest.approx(3 * MIN)


def test_a_day_waits_for_a_burn_still_running() -> None:
    """P-83: a burn running at 00:03 that started the day before: that day is not summarised
    until the flame goes off, or six hours after its end — whichever comes first."""
    from custom_components.vtherm_smart_boiler.core.analysis import analyse
    from custom_components.vtherm_smart_boiler.core.daily import day_settled
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions

    running = midnight_burn(end_min=None)
    assert not day_settled(running, 0, DAY, DAY + 3 * MIN)
    assert not day_settled(running, 0, DAY, DAY + 6 * HOUR - 1)
    assert day_settled(running, 0, DAY, DAY + 6 * HOUR)  # six hours: summarised all the same
    result = analyse(running, POWER, MonitorOptions(), DAY + 3 * MIN, [(0, DAY)])
    assert result.new_days == ()  # not kept yet …
    [monitored] = [r for r in result.diagnosis.reasons if r.code.value == "monitored_days"]
    assert monitored.value == pytest.approx(1.0 + 3 / 1440)  # … but counted as it stands
    ended = midnight_burn(end_min=20.0)
    assert day_settled(ended, 0, DAY, DAY + 25 * MIN)
    result = analyse(ended, POWER, MonitorOptions(), DAY + 25 * MIN, [(0, DAY)])
    [day] = result.new_days
    assert (day.starts, day.complete_burns) == (1, 1)


def test_a_day_does_not_wait_for_a_flame_it_cannot_see() -> None:
    """The negative: a flame gone unknown before the analysis leaves nothing running to wait
    for (the burn ended unseen), and a day without a flame signal has no burns at all."""
    from custom_components.vtherm_smart_boiler.core.daily import day_settled

    history = midnight_burn(end_min=None)
    history.signals[Signal.FLAME].append(DAY - 5 * MIN, None)
    assert day_settled(history, 0, DAY, DAY + 3 * MIN)
    assert day_settled(History(), 0, DAY, DAY + 3 * MIN)


def test_days_under_control_carry_controlled_s() -> None:
    """P-96 (A12): each day keeps its time under control — the control state heating, idle,
    frost, fallback or the boiler's own fault — from the plugin's own control-state history.
    The diagnosis counts the days with an hour of it or more (I15.3)."""
    history = cycling(1)
    history.control_state = Series(
        [
            (0, "heating"),
            (3 * HOUR, "idle"),
            (5 * HOUR, "handed_back"),
            (6 * HOUR, "frost"),
            (6.5 * HOUR, "fallback"),
            (7 * HOUR, "boiler_fault"),
            (7.5 * HOUR, None),
            (8 * HOUR, "disabled"),
            (9 * HOUR, "waiting_data"),
            (10 * HOUR, "not_allowed"),
        ]
    )
    day = summarize_day(history, PARAMETERS, 0, DAY)
    assert day.controlled_s == pytest.approx(6.5 * HOUR)
    assert day.under_control
    assert DaySummary.from_dict(day.to_dict()) == day
    # A day with less than an hour of it counts as uncontrolled.
    short = cycling(1)
    short.control_state = Series([(0, "heating"), (59 * MIN, "handed_back")])
    brief = summarize_day(short, PARAMETERS, 0, DAY)
    assert brief.controlled_s == pytest.approx(59 * MIN)
    assert not brief.under_control


def test_days_without_a_control_history_are_uncontrolled() -> None:
    """The negative: control never configured leaves no control-state history — 0 s; a day
    stored before the field existed reads ``None`` and counts as uncontrolled, as no release
    ever controlled."""
    day = summarize_day(cycling(1), PARAMETERS, 0, DAY)
    assert day.controlled_s == 0.0
    assert not day.under_control
    legacy = {k: v for k, v in day.to_dict().items() if k != "controlled_s"}
    stored = DaySummary.from_dict(legacy)
    assert stored.controlled_s is None
    assert not stored.under_control


def test_the_diagnosis_covers_days_under_control_and_counts_them() -> None:
    """P-96, I15.3: the diagnosis shows the boiler's state now, with or without control: days
    with an hour of control or more count like any other — today's too — and how many of the
    window's days were under control is given."""
    from dataclasses import replace

    options = DiagnosisOptions(min_days=7.0)
    baseline = days_of(cycling(7, every_min=12.0), 7)  # five starts an hour
    controlled = [
        replace(day, start=day.start + 7 * DAY, end=day.end + 7 * DAY, controlled_s=2 * HOUR)
        for day in days_of(cycling(3, every_min=60.0), 3)
    ]
    result = diagnosis_over_days([*baseline, *controlled], options, window_days=7)
    assert result.diagnosis is Diagnosis.WORTH_A_LOOK  # frequent starts found
    assert result.days_under_control == 3
    codes = {r.code.value: r.value for r in result.reasons}
    assert codes["frequent_starts"] == pytest.approx((4 * 120 + 3 * 24) / (7 * 24))
    today = replace(controlled[0], start=10 * DAY, end=10 * DAY + HOUR)
    with_today = diagnosis_over_days(
        [*baseline, *controlled], options, window_days=7, current=today
    )
    assert with_today.days_under_control == 4
    # The same days without the tag: the same figures, none counted under control.
    untagged = [replace(day, controlled_s=None) for day in controlled]
    plain = diagnosis_over_days([*baseline, *untagged], options, window_days=7)
    assert plain.days_under_control == 0
    assert plain.reasons == result.reasons


def test_a_stuck_outdoor_sensor_gives_way_to_the_weather_in_a_day() -> None:
    """P-86: a day checks the boiler's outdoor sensor against the weather over that day; a
    sensor found stuck is left out, and the weather gives the day's outdoor temperature and
    degree-days."""
    history = cycling(1)
    history.signals[Signal.OUTDOOR] = Series([(0, 8.0)])  # stuck at 8 °C all day
    history.weather = Series([(k * HOUR, 2.0 + (k % 12)) for k in range(24)])  # 2 to 13 °C
    day = summarize_day(history, PARAMETERS, 0, DAY)
    assert day.outdoor_mean == pytest.approx(7.5)
    assert day.degree_days == pytest.approx(7.5)  # base 15 °C
    # A sensor that moves with the weather is kept.
    history.signals[Signal.OUTDOOR] = Series([(k * HOUR, 1.0 + (k % 12)) for k in range(24)])
    assert summarize_day(history, PARAMETERS, 0, DAY).outdoor_mean == pytest.approx(6.5)


def test_a_stuck_sensor_without_the_weather_leaves_the_day_unknown() -> None:
    """P-86's negative: the sensor found stuck while the weather was there, then the weather
    lost for most of the day — the day's outdoor temperature and degree-days are unknown,
    not the stuck value; with no weather entity at all the sensor cannot be judged and is
    used as before."""
    history = cycling(1)
    history.signals[Signal.OUTDOOR] = Series([(0, 8.0)])
    history.weather = Series([*((k * HOUR, 2.0 + k / 2) for k in range(13)), (13 * HOUR, None)])
    day = summarize_day(history, PARAMETERS, 0, DAY)
    assert day.outdoor_mean is None
    assert day.degree_days is None
    history.weather = Series()
    alone = summarize_day(history, PARAMETERS, 0, DAY)
    assert alone.outdoor_mean == pytest.approx(8.0)


def test_a_reset_value_is_fitted_from_later_days_only() -> None:
    """P-90: the user reset a measured value at ``t0``; it is fitted again from the days that
    start from then on only, the other value from every kept day — each reset forgets only its
    own value. Here the house changed at ``t0`` (insulated: threshold 18 → 16 °C, loss 0.25 →
    0.2 kW/K)."""
    from custom_components.vtherm_smart_boiler.core.daily import fit_building
    from custom_components.vtherm_smart_boiler.core.parameters import DEFAULT_CONFIDENCE

    def kept(first: int, loss: float, threshold: float) -> list[DaySummary]:
        days = []
        for index in range(20):
            outdoor = -5.0 + 15.0 * index / 19
            start = (first + index) * DAY
            day = DaySummary(
                start, start + DAY, DAY, 10, 10, 0, HOUR, 10 * HOUR, 0.0, 0.0, None, None,
                outdoor_mean=outdoor, heat_kwh=24 * loss * (threshold - outdoor),
            )  # fmt: skip
            days.append(day)
        return days

    t0 = 20 * DAY
    days = [*kept(0, 0.25, 18.0), *kept(20, 0.2, 16.0)]
    threshold = Estimate(20.0, Source.DEFAULT, DEFAULT_CONFIDENCE)
    both = fit_building(days, threshold, 50 * DAY)  # no reset: every day, a blend
    assert both is not None
    assert both.loss is not None
    assert both.threshold is not None
    assert both.loss.value == pytest.approx(0.225)
    assert both.threshold.value == pytest.approx(17.1, abs=0.1)
    reset_threshold = fit_building(days, threshold, 50 * DAY, {ParameterKey.HEATING_THRESHOLD: t0})
    assert reset_threshold is not None
    assert reset_threshold.threshold is not None
    assert reset_threshold.threshold.value == pytest.approx(16.0)  # the later days only
    assert reset_threshold.loss == both.loss  # every day, as without a reset
    reset_loss = fit_building(days, threshold, 50 * DAY, {ParameterKey.LOSS_COEFFICIENT: t0})
    assert reset_loss is not None
    assert reset_loss.loss is not None
    assert reset_loss.loss.value == pytest.approx(0.2)
    assert reset_loss.threshold == both.threshold
    after = {ParameterKey.LOSS_COEFFICIENT: t0, ParameterKey.HEATING_THRESHOLD: t0}
    reset_both = fit_building(days, threshold, 50 * DAY, after)
    assert reset_both is not None
    assert reset_both.loss is not None
    assert reset_both.threshold is not None
    assert (reset_both.loss.value, reset_both.threshold.value) == (
        pytest.approx(0.2),
        pytest.approx(16.0),
    )
    # Reset just now: no later day yet — nothing measured for it, the other still fitted.
    now = {ParameterKey.HEATING_THRESHOLD: 40 * DAY}
    fresh = fit_building(days, threshold, 50 * DAY, now)
    assert fresh is not None
    assert fresh.threshold is None
    assert fresh.loss == both.loss
    both_now = {ParameterKey.HEATING_THRESHOLD: 40 * DAY, ParameterKey.LOSS_COEFFICIENT: 40 * DAY}
    assert fit_building(days, threshold, 50 * DAY, both_now) is None


def test_the_analysis_gives_no_diagnosis_without_a_flame_signal() -> None:
    """S-43: a history with no flame signal mapped — a relay without one, say — gets "not
    enough data" with the reason ``no_burner_signal``, whatever else it holds."""
    from custom_components.vtherm_smart_boiler.core.analysis import analyse
    from custom_components.vtherm_smart_boiler.core.diagnosis import Reason, ReasonCode, ReasonKind
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions

    history = History(signals={Signal.FLOW: Series([(0, 40.0)])}, weather=Series([(0, 5.0)]))
    days = [(d * DAY, (d + 1) * DAY) for d in range(8)]
    result = analyse(history, PARAMETERS, MonitorOptions(), 8 * DAY, days)
    assert result.diagnosis.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert result.diagnosis.reasons == (Reason(ReasonCode.NO_BURNER_SIGNAL, ReasonKind.DATA),)
    mapped = analyse(cycling(8), PARAMETERS, MonitorOptions(), 8 * DAY, days)
    assert ReasonCode.NO_BURNER_SIGNAL not in {r.code for r in mapped.diagnosis.reasons}


def test_a_stuck_outdoor_sensor_is_left_out_of_the_whole_analysis() -> None:
    """PB-20: the outdoor check finds the sensor stuck at 12 °C while the weather swings
    between 0 and 6 °C; the analysis' degree-days, gas per degree-day, bins and change report
    use the weather, not only its day summaries. Negative: without the weather the sensor
    cannot be judged and is used as it is."""
    from custom_components.vtherm_smart_boiler.core.analysis import analyse
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions
    from custom_components.vtherm_smart_boiler.core.signal_check import OutdoorStatus

    history = cycling(3)
    history.signals[Signal.OUTDOOR] = Series([(0, 12.0)])
    history.weather = Series([(k * HOUR, 6.0 * (k % 2)) for k in range(3 * 24)])  # mean 3 °C
    days = [(0, DAY), (DAY, 2 * DAY)]
    result = analyse(history, PARAMETERS, MonitorOptions(), 3 * DAY, days)
    assert result.outdoor is not None
    assert result.outdoor.status is OutdoorStatus.STUCK
    for summary in (result.day, result.week):
        assert summary.degree_days is not None
        per_day = summary.degree_days.value * DAY / summary.degree_days.known_s
        assert per_day == pytest.approx(12.0, rel=0.05)  # 15 − 3 °C, not 15 − 12 °C
        assert summary.gas_per_degree_day is None  # no gas meter here
        assert set(summary.by_outdoor) <= {0.0, 5.0}  # the weather's bins, not 12 °C's
    history.weather = Series()
    alone = analyse(history, PARAMETERS, MonitorOptions(), 3 * DAY, days)
    assert alone.day.degree_days is not None
    assert alone.day.degree_days.estimated_total() == pytest.approx(3.0)


def test_the_change_report_counts_unknown_burns_in_burner_hours_too() -> None:
    """PB-66: the kWh mode counts burns of unknown kind as heating; the burner-hours mode
    (no modulation here) counts the same burns — 8 h a day whether the hot water is known
    (heating) or not mapped (unknown kind)."""
    from custom_components.vtherm_smart_boiler.core.analysis import ReportUnit, analyse
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions

    for known in (True, False):
        history = cycling(2)
        if not known:
            del history.signals[Signal.DHW_ACTIVE]
        result = analyse(history, PARAMETERS, MonitorOptions(), 2 * DAY, [(0, DAY)])
        assert result.report_unit is ReportUnit.BURNER_HOURS
        assert result.report is not None
        assert result.report.current_total == pytest.approx(8.0)


def test_a_day_summarised_again_keeps_its_time_under_control() -> None:
    """TB-24 (P-96): days kept with 2 h under control and other settings; the history no longer
    holds any control state. Summarised again, each keeps its 2 h; one kept without a known
    time keeps what the history tells (none), and a larger time found now is not lowered."""
    from custom_components.vtherm_smart_boiler.core.analysis import analyse
    from custom_components.vtherm_smart_boiler.core.daily import keep_known_control
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions

    history = cycling(9)
    days = [(d * DAY, (d + 1) * DAY) for d in range(1, 9)]
    old = [summarize_day(history, PARAMETERS, a, b, settings="old") for a, b in days]
    kept = [replace(day, controlled_s=2 * HOUR) for day in old[1:]]
    kept.insert(0, replace(old[0], controlled_s=None))
    result = analyse(history, PARAMETERS, MonitorOptions(), 9 * DAY, days, kept, settings="new")
    found = {day.start: day.controlled_s for day in result.new_days}
    assert found == {a: (0.0 if a == DAY else 2 * HOUR) for a, _b in days}
    more = replace(old[0], controlled_s=3 * HOUR)
    assert keep_known_control(more, kept[1]) == more


def test_a_stored_day_without_its_starts_is_broken() -> None:
    """TB-28: a stored day missing "starts" is not read as one without starts — it raises, and
    the caller drops it as broken."""
    stored = DaySummary.empty(0.0, DAY).to_dict()
    del stored["starts"]
    with pytest.raises(KeyError):
        DaySummary.from_dict(stored)


# --- Mutation testing (2026-10-12): stored fields, boundaries, settling and the split fit ---


def test_an_empty_day_holds_nothing_and_round_trips() -> None:
    """Negative: an empty day has no data and nothing that adds up — every count and time is
    zero, nothing is known — and it survives the store."""
    day = DaySummary.empty(0.0, DAY)
    assert day == DaySummary(0.0, DAY, 0.0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, None, None)
    assert not day.has_data
    assert DaySummary.from_dict(day.to_dict()) == day


def test_every_stored_field_round_trips_through_json() -> None:
    """A day with every optional amount known — gas, heat, other consumers' gas, control, the
    outdoor temperatures — reads back the same from the JSON the store writes; the stored form
    has the summary's own keys only, as plain JSON."""
    day = DaySummary(
        0.0, DAY, DAY, 10, 9, 1, HOUR, 10 * HOUR, 0.5 * HOUR, HOUR, 7.0, 12.5,
        outdoor_mean=8.0, heat_kwh=40.0, settings="abc", other_gas=0.3, controlled_s=0.0,
        outdoor_s=((7, 0.5 * DAY), (9, 0.5 * DAY)), hourly_starts=(0,) * 23 + (10,),
        very_short_burns=2, dhw_gas=1.5, hysteresis_median=9.5, full_rate_s=0.6 * HOUR,
        return_degree_s=45.0 * HOUR,
        bands=((5, BandFigures(10, 10 * HOUR, HOUR, None, 0.5 * HOUR, HOUR, 45.0 * HOUR)),),
        start_split=StartSplit(6, 2, 1, 1, 4),
    )  # fmt: skip
    stored = day.to_dict()
    assert set(stored) == {field.name for field in fields(DaySummary)}
    assert stored["outdoor_s"] == [[7, 0.5 * DAY], [9, 0.5 * DAY]]
    assert stored == json.loads(json.dumps(stored))
    assert DaySummary.from_dict(json.loads(json.dumps(stored))) == day


def test_the_settings_key_is_stable_across_releases() -> None:
    """A stored day's key must match the one computed after an update, or every kept day would
    count as summarised with other settings: the same settings give the same 16 characters."""
    assert settings_key({"has_dhw": True, "condensing_return": 55.0}) == "2b653a4449d28dc3"


def test_a_burn_across_midnight_keeps_its_kind_in_the_next_day() -> None:
    """P-83: a burn from 23:30 to 00:10 with hot water for its first 30 minutes is hot water as
    a whole: its 10 minutes after midnight are not heating, though the hot-water signal is off
    then."""
    flame = Series[bool]([(0, False), (DAY - 30 * MIN, True), (DAY + 10 * MIN, False)])
    dhw = Series[bool]([(0, False), (DAY - 30 * MIN, True), (DAY, False)])
    history = History(
        signals={Signal.FLAME: flame, Signal.RETURN: Series([(0, 45.0)]), Signal.DHW_ACTIVE: dhw},
        weather=Series([(0, 8.0)]),
    )
    second = summarize_day(history, PARAMETERS, DAY, 2 * DAY, known_until=2 * DAY)
    assert (second.starts, second.burn_s) == (0, 0.0)


def test_a_day_keeps_its_metered_gas_and_other_consumers_gas() -> None:
    """S-31: with a gas meter, a day keeps the heating gas and, apart, the gas counted with the
    burner known off (another consumer); and its outdoor temperatures per whole °C (P-91)."""
    history = cycling(1)
    meter = Series([(0, 100.0)])
    total = 100.0
    for k in range(48):  # each burn's 0.1 read as it ends
        total += 0.1
        meter.append(k * 30 * MIN + 15 * MIN, total)
        if k == 4:  # 0.5 used by a cooker five minutes after a burn
            total += 0.5
            meter.append(k * 30 * MIN + 20 * MIN, total)
    history.signals[Signal.GAS_METER] = meter
    day = summarize_day(history, PARAMETERS, 0, DAY)
    assert day.gas == pytest.approx(4.8)
    assert day.other_gas == pytest.approx(0.5)
    assert day.outdoor_s == ((8, DAY),)


def test_a_day_keeps_the_condensing_time_as_its_part() -> None:
    """A day keeps the heating burn time with a condensing return, not only the time with the
    return known: half the day at 45 °C, half at 60 °C — 4 of 8 burner hours condense."""
    history = cycling(1)
    history.signals[Signal.RETURN] = Series([(0, 45.0), (12 * HOUR, 60.0)])
    day = summarize_day(history, PARAMETERS, 0, DAY)
    assert (day.condensing_s, day.condensing_basis_s) == (
        pytest.approx(4 * HOUR),
        pytest.approx(8 * HOUR),
    )


def test_a_day_without_burns_or_a_return_has_no_heating_or_condensing_time() -> None:
    """Negative: a day with the flame off throughout has no heating time; a day without a
    return sensor has no condensing time and no basis for it."""
    history = cycling(1)
    history.signals[Signal.FLAME] = Series([(0, False)])
    off = summarize_day(history, PARAMETERS, 0, DAY)
    assert (off.starts, off.heating_s, off.condensing_s, off.condensing_basis_s) == (0, 0, 0, 0)
    no_return = cycling(1)
    del no_return.signals[Signal.RETURN]
    day = summarize_day(no_return, PARAMETERS, 0, DAY)
    assert day.heating_s == DAY
    assert (day.condensing_s, day.condensing_basis_s) == (0.0, 0.0)


@pytest.mark.parametrize(
    ("known_from", "mean"),
    [
        (DAY * 0.1, 8.0),  # known for exactly 90 % of the day: kept
        (DAY * 0.1 + 1, None),  # a second less: unknown
    ],
)
def test_the_outdoor_mean_needs_ninety_percent_of_the_day(
    known_from: float, mean: float | None
) -> None:
    """Negative: a day's outdoor mean is kept only when the outdoor temperature is known for
    at least 90 % of the day."""
    history = cycling(1)
    history.weather = Series([(0, None), (known_from, 8.0)])
    assert summarize_day(history, PARAMETERS, 0, DAY).outdoor_mean == mean


def test_the_outdoor_distribution_skips_unknown_and_adds_up_each_degree() -> None:
    """P-91: the seconds per whole °C add up over every stretch at that degree, past an
    unknown stretch in between."""
    outdoor = Series(
        [(0, None), (2 * HOUR, 5.0), (6 * HOUR, 6.4), (9 * HOUR, None), (12 * HOUR, 5.2)]
    )
    assert outdoor_distribution(outdoor, 0, DAY) == ((5, 4 * HOUR + 12 * HOUR), (6, 3 * HOUR))


def test_a_burn_starting_at_midnight_belongs_to_the_day_it_starts_in() -> None:
    """P-83: a burn that starts exactly at midnight and still runs holds back the day it
    started in, not the day before."""
    from custom_components.vtherm_smart_boiler.core.daily import day_settled

    history = History(signals={Signal.FLAME: Series([(0, False), (DAY, True)])})
    assert day_settled(history, 0, DAY, DAY + 3 * MIN)
    assert not day_settled(history, DAY, 2 * DAY, 2 * DAY + 3 * MIN)


def test_a_burn_from_the_day_before_does_not_hold_a_day_back() -> None:
    """Negative (P-83): a burn that started the evening before and still runs — over a day long
    — is the day before's; the day it runs through is settled."""
    from custom_components.vtherm_smart_boiler.core.daily import day_settled

    history = History(signals={Signal.FLAME: Series([(0, False), (DAY - HOUR, True)])})
    assert day_settled(history, DAY, 2 * DAY, 2 * DAY + 3 * MIN)


def test_burns_are_looked_for_beyond_a_window_up_to_what_the_history_knows() -> None:
    """P-83's margin on each side of a window, cut where the history stops — never before the
    window's own end."""
    from custom_components.vtherm_smart_boiler.core.daily import DAY_MARGIN_S, burn_search

    assert burn_search(0, DAY, None) == (-DAY_MARGIN_S, DAY + DAY_MARGIN_S)
    assert burn_search(0, DAY, 2 * DAY) == (-DAY_MARGIN_S, DAY + DAY_MARGIN_S)
    assert burn_search(0, DAY, DAY + HOUR) == (-DAY_MARGIN_S, DAY + HOUR)
    assert burn_search(0, DAY, DAY - HOUR) == (-DAY_MARGIN_S, DAY)


def test_a_window_of_a_whole_day_counts_as_that_days_summary() -> None:
    """I18.1: a window of the page's that is a complete day finds its burns as the day's summary
    does — the burn across midnight whole, counted in the day it started, its time split at
    midnight — so the day's counts are its summary's."""
    from custom_components.vtherm_smart_boiler.core.daily import summarize_window
    from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions

    history = midnight_burn()
    options = MonitorOptions(short_burn_s=31 * MIN)
    for start, end in ((0, DAY), (DAY, 2 * DAY)):
        window = summarize_window(history, POWER, start, end, options, known_until=2 * DAY)
        day = summarize_day(history, POWER, start, end, options, known_until=2 * DAY)
        heating = window.heating
        assert (
            heating.starts,
            heating.complete_burns,
            heating.short_burns,
            heating.very_short_burns,
        ) == (day.starts, day.complete_burns, day.short_burns, day.very_short_burns)
        assert heating.burn_s == pytest.approx(day.burn_s)
    # The next day holds the same burn, whole: it started the day before, seen.
    [burn] = summarize_window(history, POWER, DAY, 2 * DAY, known_until=2 * DAY).burns
    assert (burn.burn.start, burn.burn.end) == (DAY - 10 * MIN, DAY + 20 * MIN)
    assert (burn.burn.start_seen, burn.burn.end_seen) == (True, True)


def test_a_window_of_hours_counts_the_burns_that_start_in_it() -> None:
    """I18.1: three hours of a burn every half hour — six starts, each burn of 10 minutes
    whole; a burn across either edge of the window is found whole, counted where it starts."""
    from custom_components.vtherm_smart_boiler.core.daily import summarize_window

    history = cycling(1)
    # From 6:10 to 9:10: the burn of 6:05 runs across the start, that of 9:05 across the end.
    start, end = 6 * HOUR + 10 * MIN, 9 * HOUR + 10 * MIN
    window = summarize_window(history, PARAMETERS, start, end, known_until=DAY)
    assert window.heating.starts == 6  # 6:35 … 9:05
    assert window.heating.complete_burns == 6
    assert window.heating.burn_s == pytest.approx(5 * MIN + 5 * 10 * MIN + 5 * MIN)
    first, *_middle, last = window.burns
    assert (first.burn.start, first.burn.end) == (6 * HOUR + 5 * MIN, 6 * HOUR + 15 * MIN)
    assert (last.burn.start, last.burn.end) == (9 * HOUR + 5 * MIN, 9 * HOUR + 15 * MIN)
    assert len(window.burns) == 7


def test_a_window_is_not_followed_past_what_the_history_knows() -> None:
    """I18.1, P-83: a window up to now ends its search at now — a burn still running is not
    taken to last any longer, and its end is not seen."""
    from custom_components.vtherm_smart_boiler.core.daily import summarize_window

    history = midnight_burn(end_min=None)
    now = DAY + 3 * MIN
    window = summarize_window(history, POWER, now - HOUR, now, known_until=now)
    [burn] = window.burns
    assert (burn.burn.start, burn.burn.end) == (DAY - 10 * MIN, now)
    assert (burn.burn.start_seen, burn.burn.end_seen) == (True, False)
    assert (window.heating.starts, window.heating.complete_burns) == (1, 0)
    assert window.heating.burn_s == pytest.approx(13 * MIN)


WEEK = DiagnosisOptions(min_days=7.0)


def test_the_diagnosis_counts_starts_per_hour_with_heating_and_the_condensing_share() -> None:
    """Starts per hour count the hours with heating, not every hour seen: a burn every two
    hours is one start per hour with heating. The condensing share is the condensing time over
    its basis — here over days kept before bands, so not weighed by the season."""
    days = days_of(cycling(7, every_min=120.0), 7)
    assert days[0].heating_s == 12 * HOUR
    codes = {r.code.value: r.value for r in diagnosis_over_days(days, WEEK).reasons}
    assert codes["few_starts"] == pytest.approx(1.0)
    assert codes["good_condensing"] == pytest.approx(1.0)
    quarter = [replace(day, condensing_s=day.condensing_basis_s / 4, bands=None) for day in days]
    low = {r.code.value: r.value for r in diagnosis_over_days(quarter, WEEK).reasons}
    assert low["low_condensing"] == pytest.approx(0.25)


@pytest.mark.parametrize(
    ("estimate_only", "with_temperatures", "detail"),
    [
        (True, True, ESTIMATE_ONLY),
        (False, True, None),  # nothing known of the model: not "estimate only"
        (True, False, None),  # no outdoor temperatures kept: the model was not all lacking
    ],
)
def test_the_load_is_estimate_only_where_only_the_model_was_lacking(
    estimate_only: bool, with_temperatures: bool, detail: str | None
) -> None:
    """S-17: the load criterion says "estimate only" where the model was only an estimate and
    the days' outdoor temperatures were known — not otherwise."""
    days = days_of(cycling(7), 7)
    if not with_temperatures:
        days = [replace(day, outdoor_s=None) for day in days]
    result = diagnosis_over_days(days, WEEK, load=LoadBasis(estimate_only=estimate_only))
    [load] = [r for r in result.reasons if r.code is ReasonCode.LOAD_UNKNOWN]
    assert load.detail == detail


def fit_days(first: int, count: int, low: float, high: float) -> list[DaySummary]:
    """``count`` days from day ``first``, outdoor from ``low`` to ``high`` °C, heated by a
    house of 0.2 kW/K with a threshold of 16 °C."""
    days = []
    for index in range(count):
        outdoor = low + (high - low) * index / (count - 1)
        start = (first + index) * DAY
        day = DaySummary(
            start, start + DAY, DAY, 10, 10, 0, HOUR, 10 * HOUR, 0.0, 0.0, None, None,
            outdoor_mean=outdoor, heat_kwh=24 * 0.2 * (16.0 - outdoor),
        )  # fmt: skip
        days.append(day)
    return days


DEFAULT_THRESHOLD = Estimate(20.0, Source.DEFAULT, DEFAULT_CONFIDENCE)


def test_a_loss_reset_just_now_keeps_the_threshold_fitted() -> None:
    """P-90: the loss reset after the last kept day — no day to fit it from — the threshold is
    still fitted from every day, with that fit's days and quality."""
    days = fit_days(0, 20, -5.0, 10.0)
    full = fit_building(days, DEFAULT_THRESHOLD, 30 * DAY)
    assert full is not None
    reset = fit_building(
        days, DEFAULT_THRESHOLD, 30 * DAY, {ParameterKey.LOSS_COEFFICIENT: 25 * DAY}
    )
    assert reset == LoadFit(None, full.threshold, full.days, full.quality)


def test_a_loss_reset_just_now_without_a_threshold_fit_is_no_fit() -> None:
    """Negative (P-90): the loss reset after the last kept day and the days too narrow to fit
    the threshold — nothing is fitted, not an empty fit."""
    entered = Estimate(16.0, Source.ENTERED)
    days = fit_days(0, 20, 0.0, 5.0)
    whole = fit_building(days, entered, 30 * DAY)
    assert whole is not None
    assert whole.threshold is None  # the loss alone, through the entered threshold
    assert fit_building(days, entered, 30 * DAY, {ParameterKey.LOSS_COEFFICIENT: 25 * DAY}) is None


def test_a_day_starting_at_the_reset_counts_for_the_new_fit() -> None:
    """P-90: the days that start from the reset on count — the one starting at that very
    moment too: seven such days are enough to fit."""
    reset_at = 10 * DAY
    after = {ParameterKey.LOSS_COEFFICIENT: reset_at, ParameterKey.HEATING_THRESHOLD: reset_at}
    fit = fit_building(fit_days(10, 7, -5.0, 10.0), DEFAULT_THRESHOLD, 30 * DAY, after)
    assert fit is not None
    assert fit.days == 7


# --- I13.5: what a day keeps for the monitor's other figures ---------------------------------


def test_a_day_keeps_its_burns_under_three_minutes() -> None:
    """Burns of 2 minutes every half hour: every one under 3 minutes, beside the short ones."""
    flame = Series[bool]([(0, False)])
    for k in range(48):
        flame.append(k * 30 * MIN + 5 * MIN, True)
        flame.append(k * 30 * MIN + 7 * MIN, False)
    history = cycling(1)
    history.signals[Signal.FLAME] = flame
    day = summarize_day(history, PARAMETERS, 0, DAY)
    assert (day.very_short_burns, day.short_burns, day.complete_burns) == (48, 48, 48)
    assert summarize_day(cycling(1), PARAMETERS, 0, DAY).very_short_burns == 0  # 10 minutes


def test_the_diagnosis_counts_burns_under_three_minutes_over_the_days_that_kept_them() -> None:
    """A day kept before I13.5 has no count: the share rests on the days that have one."""
    [new] = days_of(cycling(1), 1)
    new = replace(new, very_short_burns=12)
    old = replace(new, start=DAY, end=2 * DAY, very_short_burns=None)
    result = diagnosis_over_days([new, old], DiagnosisOptions(min_days=2.0))
    burns = next(
        r
        for r in result.reasons
        if r.code in (ReasonCode.START_LOSS_HIGH, ReasonCode.START_LOSS_LOW)
    )
    assert burns.very_short_share == pytest.approx(12 / new.complete_burns)


def test_a_day_keeps_the_metered_gas_of_its_hot_water() -> None:
    """I13.5: a burn the hot-water signal calls hot water — its 0.1 of the meter's gas is the
    day's hot-water gas, left out of heating."""
    history = cycling(1)
    meter = Series([(0, 100.0)])
    for k in range(48):
        meter.append(k * 30 * MIN + 15 * MIN, 100.0 + 0.1 * (k + 1))
    history.signals[Signal.GAS_METER] = meter
    history.signals[Signal.DHW_ACTIVE] = Series(
        [(0, False), (10 * 30 * MIN + 5 * MIN, True), (10 * 30 * MIN + 15 * MIN, False)]
    )
    day = summarize_day(history, PARAMETERS, 0, DAY)
    assert day.dhw_gas == pytest.approx(0.1)
    assert day.gas == pytest.approx(4.7)
    assert DaySummary.from_dict(day.to_dict()) == day


def test_only_days_without_a_summary_or_recent_ones_are_read_again() -> None:
    """I14.19: a day with no summary is read; one summarised under other settings only within the
    diagnosis's reach (``again_from``); one under these settings never — a settings change does
    not read a year back."""
    from types import SimpleNamespace

    from custom_components.vtherm_smart_boiler.core.daily import days_to_summarise

    day = 86400.0
    windows = [(i * day, (i + 1) * day) for i in range(4)]
    kept = {
        0.0: SimpleNamespace(settings="old"),  # old settings, before the reach: kept
        day: SimpleNamespace(settings="now"),  # these settings: kept
        2 * day: SimpleNamespace(settings="old"),  # old settings, within the reach: read
    }  # day 3: no summary: read
    assert days_to_summarise(windows, kept, "now", 2 * day) == [windows[2], windows[3]]


# --- 2026-11-30: the diagnosis on the published evidence ------------------------------------------


def test_a_day_keeps_its_burn_time_at_full_rate_and_its_return_integral() -> None:
    """A day keeps the heating burn time at the boiler's full rate — 10-minute burns at 50 %
    modulation between 4 and 24 kW: 350 s each — and the return's integral over the condensing
    share's basis (45 °C over 8 hours). Without the modulation or the outputs, no full-rate time;
    without a return, no integral. A day stored before reads neither."""
    history = cycling(1)
    history.signals[Signal.MODULATION] = Series([(0, 50.0)])
    powers = PARAMETERS.with_estimate(
        ParameterKey.BOILER_MIN_POWER, Estimate(4.0, Source.ENTERED)
    ).with_estimate(ParameterKey.BOILER_MAX_POWER, Estimate(24.0, Source.ENTERED))
    day = summarize_day(history, powers, 0, DAY)
    assert day.full_rate_s == pytest.approx(48 * 350.0)
    assert day.return_degree_s == pytest.approx(45.0 * 8 * HOUR)
    assert DaySummary.from_dict(day.to_dict()) == day
    [plain] = days_of(cycling(1), 1)
    assert plain.full_rate_s is None
    del history.signals[Signal.RETURN]
    assert summarize_day(history, powers, 0, DAY).return_degree_s is None
    legacy = {k: v for k, v in day.to_dict().items() if k not in ("full_rate_s", "return_degree_s")}
    assert (
        DaySummary.from_dict(legacy).full_rate_s,
        DaySummary.from_dict(legacy).return_degree_s,
    ) == (
        None,
        None,
    )


def test_the_start_loss_and_the_mean_return_add_up_over_the_days_that_kept_them() -> None:
    """The start loss rests on each day's burn time at full rate where it was kept, else on its
    burn time, as at full rate; the mean return on the days that kept its integral — over days
    kept before bands, so not weighed by the season."""
    # 48 burns of 10 minutes a day, the return at 45 °C
    days = [replace(day, bands=None) for day in days_of(cycling(7), 7)]
    scaled = [replace(day, full_rate_s=day.burn_s / 3) for day in days[:3]] + days[3:]
    warmer = [replace(day, return_degree_s=55.0 * day.condensing_basis_s) for day in days[:2]]
    mixed = [*warmer, *(replace(day, return_degree_s=None) for day in days[2:])]

    def found(kept: list[DaySummary], code: ReasonCode):
        return next(r for r in diagnosis_over_days(kept, WEEK).reasons if r.code is code)

    plain = found(days, ReasonCode.START_LOSS_LOW)
    assert plain.value == pytest.approx(3.2 / (600.0 + 17.0))
    burnt = 3 * 48 * 200.0 + 4 * 48 * 600.0  # three days at a third of full rate
    loss = found(scaled, ReasonCode.START_LOSS_LOW).value
    assert loss == pytest.approx(3.2 * 7 * 48 / (burnt + 17.0 * 7 * 48))
    assert found(days, ReasonCode.GOOD_CONDENSING).mean_return == pytest.approx(45.0)
    assert found(mixed, ReasonCode.GOOD_CONDENSING).mean_return == pytest.approx(55.0)
    none = [replace(day, return_degree_s=None) for day in days]
    assert found(none, ReasonCode.GOOD_CONDENSING).mean_return is None


def test_the_load_share_is_judged_over_the_stored_season() -> None:
    """One month's share of time below the minimum can differ from the season's by a factor of
    2 (the Ecodesign reference seasons): the load is judged over every kept day's outdoor
    temperatures — days under control and days before the window too, as control does not
    change the weather — while the other criteria keep to the window; and weighed by band, so
    however many mild or cold days were kept, the 10 °C band weighs its 955 hours of the
    average season against the 0 °C band's 1,553. The window alone, the cold band alone: never
    below."""
    from custom_components.vtherm_smart_boiler.core.building import LoadModel

    basis = LoadBasis(LoadModel(0.2, 15.0), 2.5)  # the load at the 2.5 kW minimum at 2.5 °C
    mild = [replace(day, outdoor_s=((10, DAY),)) for day in days_of(cycling(21), 21)]
    cold = [
        replace(day, start=day.start + 21 * DAY, end=day.end + 21 * DAY, outdoor_s=((0, DAY),))
        for day in days_of(cycling(7), 7)
    ]
    controlled = replace(cold[-1], start=28 * DAY, end=29 * DAY, controlled_s=2 * HOUR)
    result = diagnosis_over_days([*mild, *cold, controlled], WEEK, window_days=7, load=basis)
    load = next(r for r in result.reasons if r.code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER)
    assert load.value == pytest.approx(955 / (1553 + 955))
    alone = diagnosis_over_days(cold, WEEK, window_days=7, load=basis)
    rarely = next(r for r in alone.reasons if r.code is ReasonCode.LOAD_RARELY_BELOW_MIN_POWER)
    assert rarely.value == 0.0
    today = replace(cold[0], start=29 * DAY, end=29 * DAY + HOUR, outdoor_s=((10, HOUR),))
    with_today = diagnosis_over_days(cold, WEEK, window_days=7, current=today, load=basis)
    share = next(r for r in with_today.reasons if r.code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER)
    assert share.value == pytest.approx(955 / (1553 + 955))  # today's hour at 10 °C in it


def test_the_load_reason_says_its_span_and_the_breaks_name_the_lead() -> None:
    """I20.2: the load share covers the season kept — 29 days with outdoor temperatures — while
    the mean burn beside it covers the window, 7 days: each says its own. The breaks of the
    history kept go with the result, and where the rooms' control leads them the load reason
    does not say "mild days"."""
    from custom_components.vtherm_smart_boiler.core.breaks import BreakBands, Lead
    from custom_components.vtherm_smart_boiler.core.building import LoadModel

    basis = LoadBasis(LoadModel(0.2, 15.0), 2.5)
    mild = [replace(day, outdoor_s=((10, DAY),)) for day in days_of(cycling(21), 21)]
    cold = [
        replace(day, start=day.start + 21 * DAY, end=day.end + 21 * DAY, outdoor_s=((0, DAY),))
        for day in days_of(cycling(8), 8)
    ]
    result = diagnosis_over_days([*mild, *cold], WEEK, window_days=7, load=basis)
    load = next(r for r in result.reasons if r.code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER)
    assert (load.season_days, load.window_days) == (29, 7)
    assert result.breaks is None
    rests = BreakBands(rooms=40, lead=Lead.ROOMS)
    told = diagnosis_over_days([*mild, *cold], WEEK, window_days=7, load=basis, breaks=rests)
    assert told.breaks == rests
    codes = {r.code for r in told.reasons}
    assert ReasonCode.LOAD_BELOW_MIN_ROOM_CONTROL in codes
    assert ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER not in codes
    short = diagnosis_over_days(cold[:2], WEEK, load=basis, breaks=rests)
    assert short.breaks == rests  # not enough data: the breaks still go with it


def test_the_diagnosis_is_provisional_until_21_days_with_heating_in_its_window() -> None:
    """The TEST trial (2022): 21 days of data, not 7, for a firm figure. A day without heating
    burns does not count. And 60 % of the season seen: days at 8 °C alone are the 5…9 °C band,
    a third of the average season — provisional however many; spread over 0 to 14 °C, 84 %."""
    plain = days_of(cycling(28), 28)
    one_band = diagnosis_over_days(plain, WEEK, window_days=28)
    assert (one_band.provisional, one_band.season_unseen) == (True, pytest.approx(1 - 1642 / 4910))
    assert one_band.season_reference is SeasonReference.AVERAGE_CLIMATE
    days = [spread(day) for day in plain]
    firm = diagnosis_over_days(days, WEEK, window_days=28)
    assert firm.season_unseen == pytest.approx(1 - (1553 + 1642 + 955) / 4910)
    assert (firm.diagnosis, firm.provisional, firm.heating_days) == (
        Diagnosis.FINE,
        False,
        28,
    )
    week = diagnosis_over_days(days, WEEK, window_days=7)
    assert (week.provisional, week.heating_days) == (True, 7)
    idle = [replace(day, burn_s=0.0) for day in days[:8]] + days[8:]
    assert diagnosis_over_days(idle, WEEK, window_days=28).heating_days == 20
    assert diagnosis_over_days(idle, WEEK, window_days=28).provisional is True


# --- 2026-11-30: the diagnosis by outdoor band, weighed to a reference season ---------------------


def spread(day: DaySummary) -> DaySummary:
    """A day's heating split evenly over 0, 5 and 10 °C, its time likewise."""
    third = BandFigures(
        day.starts // 3,
        day.heating_s / 3,
        day.burn_s / 3,
        None,
        day.condensing_s / 3,
        day.condensing_basis_s / 3,
        None,
    )
    return replace(
        day,
        outdoor_s=((0, DAY / 3), (5, DAY / 3), (10, DAY / 3)),
        bands=tuple((band, third) for band in (0, 5, 10)),
    )


def band_day(index: int, temperature: int, per_hour: int) -> DaySummary:
    """A day at one outdoor temperature, heating all day with ``per_hour`` 10-minute burns an
    hour, the return at 40 °C."""
    starts = 24 * per_hour
    burnt = starts * 600.0
    figures = BandFigures(starts, DAY, burnt, None, burnt, burnt, 40.0 * burnt)
    return replace(
        DaySummary.empty(index * DAY, (index + 1) * DAY),
        observed_s=DAY, starts=starts, complete_burns=starts, burn_s=burnt, heating_s=DAY,
        condensing_s=burnt, condensing_basis_s=burnt, return_degree_s=40.0 * burnt,
        outdoor_s=((temperature, DAY),), bands=((band_of(temperature), figures),),
    )  # fmt: skip


def test_a_day_keeps_its_heating_by_outdoor_band() -> None:
    """Each heating burn in the band of the outdoor temperature at its start — here 8 °C all day:
    48 starts, 8 hours of burns in every hour of the day, the return at 45 °C throughout. A burn
    starting while the outdoor temperature is unknown leaves the day without bands: the diagnosis
    then judges it as days kept before. A day stored before bands reads none."""
    [day] = days_of(cycling(1), 1)
    eight = 8 * HOUR
    assert day.bands == ((5, BandFigures(48, DAY, eight, None, eight, eight, 45.0 * eight)),)
    assert DaySummary.from_dict(day.to_dict()) == day
    legacy = {k: v for k, v in day.to_dict().items() if k != "bands"}
    assert DaySummary.from_dict(legacy).bands is None
    history = cycling(1)
    history.weather = Series([(0, 8.0), (12 * HOUR, None)])
    assert summarize_day(history, PARAMETERS, 0, DAY).bands is None


def test_a_burn_from_the_day_before_counts_in_the_bands_of_the_day_it_runs_into() -> None:
    """I22.13: a burn from 23:50 to 00:20 starts in the first day, its 10 minutes there; its 20
    minutes after midnight and the hour they hold are the next day's, as that day's own heating
    time and burn time count them — so in that day's bands too, in the band of the outdoor
    temperature at the burn's start, with no start. Each day's bands then add up to the day."""
    history = midnight_burn()
    first = summarize_day(history, POWER, 0, DAY, known_until=2 * DAY)
    second = summarize_day(history, POWER, DAY, 2 * DAY, known_until=2 * DAY)
    for day in (first, second):
        assert day.bands is not None
        [(band, figures)] = day.bands
        assert band == band_of(8.0)
        assert (figures.starts, figures.heating_s, figures.burn_s) == (
            day.starts,
            day.heating_s,
            pytest.approx(day.burn_s),
        )
        assert figures.full_rate_s == pytest.approx(day.full_rate_s)
        assert figures.condensing_basis_s == pytest.approx(day.condensing_basis_s)
        assert figures.return_degree_s == pytest.approx(day.return_degree_s)
    [(_, carried)] = second.bands
    assert (carried.starts, carried.heating_s, carried.burn_s) == (0, HOUR, pytest.approx(20 * MIN))


def test_a_carried_burn_without_its_temperature_takes_the_one_at_midnight() -> None:
    """I22.13, missing input: where the outdoor temperature at the burn's start is not known, its
    part in the next day goes to the band at that day's start; where neither is known, the
    next day keeps no bands, as for a burn of its own."""
    history = midnight_burn()
    history.weather = Series([(0, None), (DAY, 3.0)])
    second = summarize_day(history, POWER, DAY, 2 * DAY, known_until=2 * DAY)
    assert second.bands is not None
    assert [band for band, _ in second.bands] == [band_of(3.0)]
    history.weather = Series([(0, None), (DAY + HOUR, 3.0)])
    assert summarize_day(history, POWER, DAY, 2 * DAY, known_until=2 * DAY).bands is None


def test_the_diagnosis_weighs_each_band_to_the_season() -> None:
    """Two days at 0 °C with a start an hour and five at 10 °C with four: as measured, 3.1
    starts an hour — "frequent"; over the average season, where 0…4 °C holds 1,553 hours and
    10…14 °C 955, 2.1 — neither frequent nor few. The days kept before bands are judged as
    measured, and the diagnosis cannot say how much of the season it has seen."""
    days = [band_day(i, 0, 1) for i in range(2)] + [band_day(i, 10, 4) for i in range(2, 7)]
    weighed = diagnosis_over_days(days, WEEK)
    assert ReasonCode.FREQUENT_STARTS not in {r.code for r in weighed.reasons}
    assert weighed.season_unseen == pytest.approx(1 - (1553 + 955) / 4910)
    good = next(r for r in weighed.reasons if r.code is ReasonCode.GOOD_CONDENSING)
    assert good.mean_return == pytest.approx(40.0)
    measured = diagnosis_over_days([replace(day, bands=None) for day in days], WEEK)
    frequent = next(r for r in measured.reasons if r.code is ReasonCode.FREQUENT_STARTS)
    assert frequent.value == pytest.approx((2 * 24 + 5 * 96) / (7 * 24))
    assert (measured.season_unseen, measured.provisional) == (None, True)


def test_the_houses_own_year_once_a_year_is_kept() -> None:
    """Once the kept days reach back 52 weeks, the season is the house's own year."""
    year = [
        replace(DaySummary.empty(i * DAY, (i + 1) * DAY), observed_s=DAY, outdoor_s=((5, DAY),))
        for i in range(-358, 0)
    ]
    days = [band_day(i, 5, 1) for i in range(7)]
    assert diagnosis_over_days(days, WEEK).season_reference is SeasonReference.AVERAGE_CLIMATE
    own = diagnosis_over_days([*year, *days], WEEK, window_days=7)
    assert (own.season_reference, own.season_unseen) == (SeasonReference.OWN_YEAR, 0.0)


# --- I22.10, I22.12, I22.14: the method, the cause, each figure's span ---------------------------


def test_days_read_back_without_bands_keep_the_plain_method_until_they_leave_the_window() -> None:
    """I22.10: 7 days read back before bands were kept, then 21 with them. A window of 28 holds
    the 7: the starts are judged as measured, "plain", provisional for the days without bands. A
    window of the last 21 holds none of them: weighed to the season — the method says so, so the
    change is never silent. Today, with its bands, changes nothing."""
    old = [replace(band_day(i, 0, 1), bands=None) for i in range(7)]
    new = [band_day(i, 5, 1) for i in range(7, 28)]
    holding = diagnosis_over_days([*old, *new], WEEK, window_days=28)
    assert (holding.starts_method, holding.provisional) == (StartsMethod.PLAIN, True)
    assert holding.provisional_cause is ProvisionalCause.DAYS_WITHOUT_BANDS
    left = diagnosis_over_days([*old, *new], WEEK, window_days=21)
    assert left.starts_method is StartsMethod.SEASON
    assert left.provisional_cause is ProvisionalCause.SEASON_NOT_SEEN  # one band of the season
    today = band_day(28, 5, 1)
    assert diagnosis_over_days([*old, *new], WEEK, 21, today).starts_method is StartsMethod.SEASON
    unbanded = replace(today, bands=None)  # today without bands: plain too
    assert diagnosis_over_days([*old, *new], WEEK, 21, unbanded).starts_method is StartsMethod.PLAIN


def test_too_few_days_is_named_before_the_bands() -> None:
    """I22.10: 7 days with bands, a week: too few days with heating, whatever the season."""
    days = [band_day(i, 5, 1) for i in range(7)]
    result = diagnosis_over_days(days, WEEK)
    assert result.provisional_cause is ProvisionalCause.TOO_FEW_DAYS


def test_the_mean_return_and_the_triggers_say_the_days_they_cover() -> None:
    """I22.12: of a 10-day window — kept before bands, so judged as measured — 6 days kept the
    return's integral and 4 the split of starts by trigger: the rows say so beside the window's
    own span; with none kept, no span."""
    days = [replace(day, bands=None) for day in days_of(cycling(10), 10)]
    kept = [
        replace(
            day,
            return_degree_s=day.return_degree_s if i >= 4 else None,
            start_split=StartSplit(call=40) if i >= 6 else None,
        )
        for i, day in enumerate(days)
    ]
    result = diagnosis_over_days(kept, WEEK)
    starts = next(r for r in result.reasons if r.code.value.endswith("starts"))
    assert (starts.triggers, starts.triggers_days) == (StartSplit(call=160), 4)
    condensing = next(r for r in result.reasons if r.code is ReasonCode.GOOD_CONDENSING)
    assert (condensing.mean_return, condensing.mean_return_days) == (pytest.approx(45.0), 6)
    bare = [replace(day, return_degree_s=None, start_split=None) for day in days]
    none = diagnosis_over_days(bare, WEEK)
    starts = next(r for r in none.reasons if r.code.value.endswith("starts"))
    assert (starts.triggers, starts.triggers_days) == (None, None)
    condensing = next(r for r in none.reasons if r.code is ReasonCode.GOOD_CONDENSING)
    assert (condensing.mean_return, condensing.mean_return_days) == (None, None)


def test_the_diagnosis_keeps_the_end_of_each_kept_day_to_tell_the_days_read_back() -> None:
    """I22.14: every kept day with data — before the window too, as the load's season counts
    them — not today, not a day without data; monitoring begun on day 4 at noon: days 0 to 3
    were read back."""
    days = days_of(cycling(10), 10)
    empty = DaySummary.empty(-DAY, 0.0)
    today = replace(days[0], start=10 * DAY, end=10 * DAY + HOUR)
    result = diagnosis_over_days([empty, *days], WEEK, window_days=7, current=today)
    assert result.kept_day_ends == tuple((i + 1) * DAY for i in range(10))
    assert result.days_read_back(4.5 * DAY) == 4
    blind = diagnosis_over_days(days, WEEK, burner_signal=False)
    assert blind.days_read_back(4.5 * DAY) == 4


# --- I19.9: a stored day that cannot be true is dropped at load, and the rest kept ---

LOADED_AT = 400 * DAY  # the load's now, well past the days below


def full_day(start: float = LOADED_AT - 3 * DAY, length: float = DAY) -> DaySummary:
    """A stored day with every field known; the signed ones below zero, where they may be."""
    return DaySummary(
        start, start + length, length, 10, 9, 1, HOUR, 10 * HOUR, 0.5 * HOUR, HOUR, 7.0, 12.5,
        outdoor_mean=-12.0, heat_kwh=40.0, settings="abc", other_gas=0.3, controlled_s=0.0,
        outdoor_s=((-13, 0.5 * length), (-11, 0.5 * length)), hourly_starts=(0,) * 23 + (10,),
        very_short_burns=2, dhw_gas=1.5, hysteresis_median=-0.5, full_rate_s=0.6 * HOUR,
        return_degree_s=-45.0,
        bands=((-15, BandFigures(10, 10 * HOUR, HOUR, 0.0, 0.0, HOUR, -5.0)),),
        start_split=StartSplit(6, 2, 1, 1, 4),
    )  # fmt: skip


def test_a_stored_day_that_can_be_true_is_kept() -> None:
    """Negative's other side: every field known, a temperature, a hysteresis or a return
    integral below zero, an empty day, a day of 23 or 25 hours at a clock change — or 22 and 26,
    where the clock moves 2 hours (Antarctica/Troll) —, and a day ending up to a day after now
    (a clock set back by a day keeps the days it summarised): each can be true."""
    assert impossible(full_day(), LOADED_AT) is None
    assert impossible(DaySummary.empty(LOADED_AT - DAY, LOADED_AT), LOADED_AT) is None
    for hours in (22, 23, 25, 26):
        assert impossible(full_day(length=hours * HOUR), LOADED_AT) is None, hours
    assert impossible(full_day(start=LOADED_AT), LOADED_AT) is None  # ends exactly a day ahead
    assert impossible(full_day(start=LOADED_AT - KEEP_DAYS * DAY), LOADED_AT) is None


def test_a_stored_day_dated_in_the_future_is_impossible() -> None:
    """A day is kept once it has ended: one ending more than a day after now comes from a clock
    that ran ahead and came back."""
    assert impossible(full_day(start=LOADED_AT + 1), LOADED_AT) == "dated in the future"
    assert impossible(full_day(start=LOADED_AT + 365 * DAY), LOADED_AT) == "dated in the future"


@pytest.mark.parametrize(
    ("start", "end", "reason"),
    [
        (LOADED_AT - DAY, LOADED_AT - 2 * DAY, "ends before it starts"),
        (LOADED_AT - DAY, LOADED_AT - DAY - 1, "ends before it starts"),
        (LOADED_AT - DAY, LOADED_AT - DAY, "not a day long"),
        (LOADED_AT - DAY, LOADED_AT - DAY + HOUR, "not a day long"),
        (LOADED_AT - DAY, LOADED_AT - DAY + 22 * HOUR - 1, "not a day long"),
        (LOADED_AT - DAY, LOADED_AT - DAY + 26 * HOUR + 1, "not a day long"),
        (LOADED_AT - DAY, LOADED_AT + 6 * DAY, "not a day long"),
        (math.nan, LOADED_AT, "its start or end is not a number"),
        (LOADED_AT - DAY, math.nan, "its start or end is not a number"),
        (-math.inf, LOADED_AT, "its start or end is not a number"),
        (LOADED_AT - DAY, math.inf, "its start or end is not a number"),
    ],
)
def test_a_stored_day_with_impossible_times_is_impossible(
    start: float, end: float, reason: str
) -> None:
    day = replace(DaySummary.empty(0.0, DAY), start=start, end=end)
    assert impossible(day, LOADED_AT) == reason


# Every count, time and amount a day keeps: none below zero, none infinite or NaN.
NOT_NEGATIVE = (
    "observed_s", "burn_s", "heating_s", "condensing_s", "condensing_basis_s", "degree_days",
    "gas", "heat_kwh", "other_gas", "controlled_s", "dhw_gas", "full_rate_s",
)  # fmt: skip
COUNTS = ("starts", "complete_burns", "short_burns", "very_short_burns")
SIGNED = ("outdoor_mean", "hysteresis_median", "return_degree_s")


@pytest.mark.parametrize("name", NOT_NEGATIVE)
@pytest.mark.parametrize("value", [-1.0, -1e-9, math.nan, math.inf, -math.inf])
def test_a_negative_or_endless_time_or_amount_is_impossible(name: str, value: float) -> None:
    day = replace(full_day(), **{name: value})
    assert impossible(day, LOADED_AT) == f"negative or not a number: {name}"


@pytest.mark.parametrize("name", COUNTS)
def test_a_negative_count_is_impossible(name: str) -> None:
    day = replace(full_day(), **{name: -1})
    assert impossible(day, LOADED_AT) == f"negative or not a number: {name}"


@pytest.mark.parametrize("name", SIGNED)
@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_an_endless_temperature_figure_is_impossible(name: str, value: float) -> None:
    day = replace(full_day(), **{name: value})
    assert impossible(day, LOADED_AT) == f"negative or not a number: {name}"


@pytest.mark.parametrize(
    ("change", "names"),
    [
        ({"outdoor_s": ((5, -1.0),)}, "outdoor_s"),
        ({"outdoor_s": ((5, math.nan),)}, "outdoor_s"),
        ({"hourly_starts": (1,) * 23 + (-1,)}, "hourly_starts"),
        ({"bands": ((5, BandFigures(-1, 0.0, 0.0, None, 0.0, 0.0, None)),)}, "bands"),
        ({"bands": ((5, BandFigures(1, math.inf, 0.0, None, 0.0, 0.0, None)),)}, "bands"),
        ({"bands": ((5, BandFigures(1, 0.0, 0.0, -1.0, 0.0, 0.0, None)),)}, "bands"),
        ({"bands": ((5, BandFigures(1, 0.0, 0.0, None, 0.0, 0.0, math.nan)),)}, "bands"),
        ({"start_split": StartSplit(1, 0, 0, -1, 0)}, "start_split"),
        # Two at once are named together.
        ({"burn_s": -1.0, "start_split": StartSplit(short_calls=-2)}, "burn_s, start_split"),
    ],
)
def test_a_negative_or_endless_figure_inside_a_day_is_impossible(
    change: dict[str, Any], names: str
) -> None:
    day = replace(full_day(), **change)
    assert impossible(day, LOADED_AT) == f"negative or not a number: {names}"


BAND = BandFigures(1, 0.0, 0.0, None, 0.0, 0.0, None).to_dict()


# --- W33: the heating threshold's fit leaves out the days the cut-off held (W33-D14) ----------
# A day's energy against its daily mean outdoor temperature: leaving out only the cut-off's hours
# would lower a day's energy at an unchanged mean and pull the fit down, so the fit leaves out
# whole days on which the cut-off held while VT called. ``History.outdoor_cutoff`` is the plan's
# series; where it is read the plan names ``core/building.py``, here reached through the days'
# summaries (``summarize_day``, ``fit_building``).

BURN_KWH = 14.0 * 10 / 60  # 14 kW (50 % between 4 and 24 kW), 10 minutes
_FIT_PARAMETERS = POWER


def _season(
    outdoors: list[float],
    *,
    held: tuple[int, ...] = (),
    vt: list[tuple[float, bool]] | None = None,
) -> History:
    """A heating season from day 0: each day's burns (in the afternoon, 12:05 on, 10 minutes
    each) as many as a house of 0.11 kW/K with a 16 °C threshold needs; VT's call as ``vt`` (on
    all along by default); the cut-off held 04:00–12:00 on the ``held`` days."""
    flame = Series[bool]([(0.0, False)])
    cutoff = Series[bool]([(0.0, False)])
    for day, outdoor in enumerate(outdoors):
        start = day * DAY
        wanted = 2.2 * max(0.0, 16.0 - outdoor)
        for k in range(min(23, round(wanted / BURN_KWH))):
            flame.append(start + 12 * HOUR + 5 * MIN + 30 * MIN * k, True)
            flame.append(start + 12 * HOUR + 15 * MIN + 30 * MIN * k, False)
        if day in held:
            cutoff.append(start + 4 * HOUR, True)
            cutoff.append(start + 12 * HOUR, False)
    history = History(
        signals={
            Signal.FLAME: flame,
            Signal.RETURN: Series([(0.0, 45.0)]),
            Signal.MODULATION: Series([(0.0, 50.0)]),
            Signal.DHW_ACTIVE: Series([(0.0, False)]),
        },
        weather=Series([(day * DAY, outdoor) for day, outdoor in enumerate(outdoors)]),
        vt_called=Series(vt if vt is not None else [(0.0, True)]),
    )
    history.outdoor_cutoff = cutoff
    return history


def _summaries(history: History, days: int) -> list[DaySummary]:
    return [
        summarize_day(history, _FIT_PARAMETERS, d * DAY, (d + 1) * DAY, known_until=days * DAY)
        for d in range(days)
    ]


def _plain(history: History) -> History:
    """The same season with the cut-off's series taken away."""
    plain = copy.copy(history)
    plain.outdoor_cutoff = Series()
    return plain


def test_a_day_the_cutoff_held_while_vt_called_is_left_out_of_the_fit() -> None:
    history = _season([4.0, 4.0], held=(1,))
    held = _summaries(history, 2)
    plain = _summaries(_plain(history), 2)
    assert plain[1].fit_point is not None  # today the day counts
    assert held[0].fit_point == plain[0].fit_point
    assert held[0].fit_point is not None
    # The held day keeps its point, marked: the fit leaves marked days out (W33-D14).
    assert held[1].fit_point is None or held[1].fit_point.cutoff_held
    assert held[1].cutoff_held
    assert not held[0].cutoff_held
    assert not plain[1].cutoff_held


@pytest.mark.parametrize(
    "vt",
    [
        [(0.0, False), (12 * HOUR, True)],  # VT did not call while the cut-off held
        [(0.0, True), (2 * HOUR, False), (12 * HOUR, True)],  # it called before the hold only
    ],
    ids=["vt_not_calling", "called_before_the_hold_only"],
)
def test_a_day_the_cutoff_held_while_vt_did_not_call_is_kept(vt: list[tuple[float, bool]]) -> None:
    history = _season([4.0], held=(0,), vt=vt)
    [day] = _summaries(history, 1)
    [plain] = _summaries(_plain(history), 1)
    assert plain.fit_point is not None
    assert day.fit_point == plain.fit_point


@pytest.mark.parametrize(
    "cutoff",
    [Series[bool](), Series[bool]([(0.0, False)]), Series[bool]([(0.0, None)])],
    ids=["no_series", "never_held", "unknown"],
)
def test_a_cutoff_series_that_tells_nothing_leaves_the_fit_as_before(cutoff: Series[bool]) -> None:
    """Negative: missing, never holding or unknown — the day is kept, as today."""
    history = _season([4.0])
    history.outdoor_cutoff = cutoff
    [day] = _summaries(history, 1)
    assert day.fit_point is not None


def test_the_fit_over_the_days_the_cutoff_left_out_is_the_fit_of_the_others_alone() -> None:
    """The fit with the held days left out equals the fit of the other days alone, and differs
    from the one with their hours removed — each such day kept at a lower energy and the same
    mean."""
    outdoors = [-2.0 + 17.0 * d / 29 for d in range(30)]
    held = tuple(range(8, 15))
    history = _season(outdoors, held=held)
    with_series = _summaries(history, 30)
    plain = _summaries(_plain(history), 30)
    threshold = Estimate(20.0, Source.DEFAULT, DEFAULT_CONFIDENCE)
    others = [day for d, day in enumerate(plain) if d not in held]
    fit_of_others = fit_building(others, threshold, 40 * DAY)
    assert fit_of_others is not None  # the season does give a fit
    hours_removed = [
        replace(day, heat_kwh=None if day.heat_kwh is None else day.heat_kwh * 2 / 3)
        if d in held
        else day
        for d, day in enumerate(plain)
    ]
    assert fit_building(hours_removed, threshold, 40 * DAY) != fit_of_others
    assert fit_building(plain, threshold, 40 * DAY) != fit_of_others
    assert all(plain[d].fit_point is not None for d in held)
    # The code under test: a held day gives no point, or one marked as held, and the fit is the
    # others' alone.
    assert all(
        with_series[d].fit_point is None or with_series[d].fit_point.cutoff_held for d in held
    )
    kept = [with_series[d].fit_point for d in range(30) if d not in held]
    assert not any(point.cutoff_held for point in kept if point is not None)
    assert fit_building(with_series, threshold, 40 * DAY) == fit_of_others


def test_too_few_days_left_after_the_cutoff_days_are_no_fit() -> None:
    """Nine days over a wide spread, three of them held: six are left, short of
    ``MIN_FIT_DAYS`` — no fit, as with too few days today."""
    outdoors = [-4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0]
    history = _season(outdoors, held=(2, 5, 7))
    threshold = Estimate(20.0, Source.DEFAULT, DEFAULT_CONFIDENCE)
    assert fit_building(_summaries(_plain(history), 9), threshold, 40 * DAY) is not None
    assert fit_building(_summaries(history, 9), threshold, 40 * DAY) is None


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("starts", math.inf),
        ("observed_s", 10**400),
        ("hourly_starts", [math.inf]),
        ("bands", [[5, {**BAND, "starts": math.inf}]]),
        ("start_split", {**StartSplit().to_dict(), "call": -math.inf}),
    ],
)
def test_a_stored_count_of_infinity_is_broken_not_a_crash(key: str, value: object) -> None:
    """A count of infinity, or a number beyond a float, raises ``ValueError`` as other broken
    fields do — never ``OverflowError``, which the load does not expect."""
    stored = full_day().to_dict() | {key: value}
    with pytest.raises(ValueError, match=r"infinity|too large") as raised:
        DaySummary.from_dict(stored)
    assert isinstance(raised.value.__cause__, OverflowError)


# --- W63: the hours a day's flame was not known (D5) and the gas source it was measured with (D9)
# Written from the plan: ``unseen_hours`` lists the hours from the day's start (as many as
# ``hourly_starts`` has) in which the flame was known for less than 90 % of the hour; ``gas_key``
# is the key of the gas source the day was measured with, "" where not known. Both are stored,
# both read back leniently, and neither ever drops a day. -------------------------------------


def flame_known_but(*gaps: tuple[float, float]) -> Series[bool]:
    """A flame known (off) from time 0 but for the ``gaps`` (begin, finish), unknown in them."""
    series = Series[bool]([(0, False)])
    for begin, finish in gaps:
        series.append(begin, None)
        series.append(finish, False)
    return series


def test_a_flame_known_all_day_leaves_no_hour_unseen() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    assert unseen_hours(flame_known_but(), 0, DAY) == ()
    # A flame that burns now and then is known all the same.
    burning = Series[bool]([(0, False), (2 * HOUR, True), (3 * HOUR, False), (9 * HOUR, True)])
    assert unseen_hours(burning, 0, DAY) == ()


def test_a_flame_known_nowhere_leaves_every_hour_unseen() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    every_hour = tuple(range(24))
    assert unseen_hours(Series[bool](), 0, DAY) == every_hour  # no flame signal mapped
    assert unseen_hours(Series[bool]([(0, None)]), 0, DAY) == every_hour
    assert unseen_hours(Series[bool]([(DAY + HOUR, False)]), 0, DAY) == every_hour  # only later
    assert unseen_hours(Series[bool](), 0, 23 * HOUR) == tuple(range(23))
    assert unseen_hours(Series[bool](), 0, 25 * HOUR) == tuple(range(25))


def test_the_hours_before_the_flame_was_first_known_are_unseen() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    # Known from the very start of hour 10: that hour is known whole, the ten before are not.
    assert unseen_hours(Series[bool]([(10 * HOUR, False)]), 0, DAY) == tuple(range(10))


def test_a_gap_names_the_hours_it_takes_most_of() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    assert unseen_hours(flame_known_but((5 * HOUR, 7 * HOUR)), 0, DAY) == (5, 6)
    # Half in one hour, half in the next: each known only half.
    assert unseen_hours(flame_known_but((5.5 * HOUR, 6.5 * HOUR)), 0, DAY) == (5, 6)
    # Two gaps, in order, in the first and the last hour.
    gaps = ((0, HOUR), (23 * HOUR, DAY))
    assert unseen_hours(flame_known_but(*gaps), 0, DAY) == (0, 23)


@pytest.mark.parametrize(
    ("unknown_s", "listed"),
    [(0, False), (1, False), (359, False), (360, False), (361, True), (1800, True), (3600, True)],
    ids=["none", "1s", "359s", "exactly_90_percent", "just_below_90_percent", "half", "whole"],
)
def test_an_hour_known_exactly_90_percent_is_seen_and_just_below_is_not(
    unknown_s: float, listed: bool
) -> None:
    """The boundary: known for 90 % of the hour (3240 s of 3600) is known; less is unseen."""
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    gap = (3 * HOUR + 60, 3 * HOUR + 60 + unknown_s)
    flame = flame_known_but(gap) if unknown_s else flame_known_but()
    found = unseen_hours(flame, 0, DAY)
    assert (3 in found) is listed
    assert set(found) <= {3}  # no other hour is touched


def test_the_hours_of_a_day_of_23_and_of_25_hours_are_those_it_has() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    assert unseen_hours(flame_known_but((22 * HOUR, 23 * HOUR)), 0, 23 * HOUR) == (22,)
    assert unseen_hours(flame_known_but((24 * HOUR, 25 * HOUR)), 0, 25 * HOUR) == (24,)
    assert unseen_hours(flame_known_but(), 0, 23 * HOUR) == ()
    assert unseen_hours(flame_known_but(), 0, 25 * HOUR) == ()
    # A gap beyond the day's end is no hour of it.
    assert unseen_hours(flame_known_but((23 * HOUR, 30 * HOUR)), 0, 23 * HOUR) == ()


def test_the_hours_are_counted_from_the_days_start_not_from_the_clock() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    start = 7 * DAY + 1800  # a day that starts at half past midnight
    flame = Series[bool]([(start - HOUR, False)])
    flame.append(start + 3 * HOUR, None)
    flame.append(start + 4 * HOUR, False)
    assert unseen_hours(flame, start, start + DAY) == (3,)


def test_the_hours_come_as_different_whole_numbers_in_order() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import unseen_hours

    found = unseen_hours(flame_known_but((2 * HOUR, 4 * HOUR), (9 * HOUR, 10 * HOUR)), 0, DAY)
    assert isinstance(found, tuple)
    assert found == (2, 3, 9)
    assert all(type(hour) is int for hour in found)


def test_a_summarised_day_keeps_the_hours_its_flame_was_unknown() -> None:
    [day] = days_of(cycling(1), 1)
    assert day.unseen_hours == ()
    # Half a minute unknown at noon is far from a tenth of the hour.
    [with_gaps] = days_of(cycling(1, gaps=True), 1)
    assert with_gaps.unseen_hours == ()
    history = History(
        signals={Signal.FLAME: flame_known_but((3 * HOUR, 5 * HOUR))},
        weather=Series([(0, 8.0)]),
    )
    unseen = summarize_day(history, PARAMETERS, 0, DAY)
    assert unseen.unseen_hours == (3, 4)
    assert unseen.observed_s == pytest.approx(DAY - 2 * HOUR)
    assert unseen.hourly_starts is not None
    assert max(unseen.unseen_hours) < len(unseen.hourly_starts)


def test_a_summarised_day_without_a_flame_signal_has_every_hour_unseen() -> None:
    day = summarize_day(History(weather=Series([(0, 8.0)])), PARAMETERS, 0, DAY)
    assert day.unseen_hours == tuple(range(24))
    short = summarize_day(History(weather=Series([(0, 8.0)])), PARAMETERS, 0, 23 * HOUR)
    assert short.unseen_hours == tuple(range(23))


def test_a_summarised_day_does_not_stamp_its_gas_source() -> None:
    """The key is the coordinator's to stamp as it keeps the day; a summary alone has none."""
    [day] = days_of(cycling(1), 1)
    assert day.gas_key == ""
    assert DaySummary.empty(0.0, DAY).gas_key == ""
    assert DaySummary.empty(0.0, DAY).unseen_hours is None


def test_the_two_new_fields_are_stored_in_their_json_form_and_read_back() -> None:
    day = replace(DaySummary.empty(0.0, DAY), unseen_hours=(3, 4, 25), gas_key="source-key")
    stored = day.to_dict()
    assert stored["unseen_hours"] == [3, 4, 25]  # a list, as JSON holds it
    assert stored["gas_key"] == "source-key"
    assert stored == json.loads(json.dumps(stored))
    assert DaySummary.from_dict(json.loads(json.dumps(stored))) == day
    assert DaySummary.from_dict(day.to_dict()).unseen_hours == (3, 4, 25)


def test_a_day_with_no_hour_unseen_is_not_a_day_with_the_hours_not_known() -> None:
    """An empty list is a day whose flame was known all through; ``None`` is one stored before
    the field, or whose stored list could not be true."""
    whole = replace(DaySummary.empty(0.0, DAY), unseen_hours=())
    stored = whole.to_dict()
    assert stored["unseen_hours"] == []
    assert DaySummary.from_dict(stored).unseen_hours == ()
    assert DaySummary.empty(0.0, DAY).to_dict()["unseen_hours"] is None
    assert DaySummary.from_dict(DaySummary.empty(0.0, DAY).to_dict()).unseen_hours is None


def test_a_day_stored_before_the_two_fields_reads_without_them() -> None:
    [day] = days_of(cycling(1), 1)
    stored = day.to_dict()
    del stored["unseen_hours"]
    del stored["gas_key"]
    read = DaySummary.from_dict(stored)
    assert (read.unseen_hours, read.gas_key) == (None, "")
    assert replace(read, unseen_hours=day.unseen_hours) == day  # nothing else lost


@pytest.mark.parametrize(
    "valid",
    [[], [0], [25], [3, 4], list(range(26))],
    ids=["none_unseen", "first", "last_of_26", "two", "all_26"],
)
def test_stored_hours_that_can_be_true_are_read_as_they_are(valid: list[int]) -> None:
    stored = DaySummary.empty(0.0, DAY).to_dict() | {"unseen_hours": valid}
    assert DaySummary.from_dict(stored).unseen_hours == tuple(valid)


@pytest.mark.parametrize(
    "wrong",
    [
        "3", "abc", "", 5, 5.5, True, False, {"3": 1}, {}, [-1], [26], [100], [10**400], [3, 3],
        [3, 4, 3], [True], [False], [1, True], [1.5], [math.nan], [math.inf], ["3"], [None],
        [[3]], [{"hour": 3}], [0, 26],
    ],
)  # fmt: skip
def test_stored_hours_that_cannot_be_true_read_as_not_known_and_never_drop_the_day(
    wrong: Any,
) -> None:
    """A text, a number alone, a mapping, a minus, past 25, the same hour twice, a boolean, a
    fraction, NaN, infinity: the field reads as ``None`` and the day, with every other figure,
    is kept — it is not broken, only its hours are not known."""
    [day] = days_of(cycling(1), 1)
    read = DaySummary.from_dict(day.to_dict() | {"unseen_hours": wrong})
    assert read.unseen_hours is None
    assert read == replace(day, unseen_hours=None)


@pytest.mark.parametrize(
    "wrong",
    [5, 1.5, True, False, None, ["a"], [], {"a": 1}, {}, (1, 2), b"x", math.nan],
)
def test_a_stored_gas_key_that_is_no_text_reads_as_none_known_and_never_drops_the_day(
    wrong: Any,
) -> None:
    [day] = days_of(cycling(1), 1)
    read = DaySummary.from_dict(day.to_dict() | {"gas_key": wrong})
    assert read.gas_key == ""
    assert read == day


def test_a_stored_gas_key_that_is_text_is_kept_as_it_is() -> None:
    [day] = days_of(cycling(1), 1)
    for key in ("a1b2c3d4e5f60718", "x", ""):
        assert DaySummary.from_dict(day.to_dict() | {"gas_key": key}).gas_key == key


def test_both_new_fields_broken_at_once_keep_the_day_and_every_other_figure() -> None:
    day = replace(full_day(start=LOADED_AT - 3 * DAY), unseen_hours=(1, 2), gas_key="k")
    stored = day.to_dict() | {"unseen_hours": ["x", "x"], "gas_key": [1, 2]}
    read = DaySummary.from_dict(stored)
    assert read == replace(day, unseen_hours=None, gas_key="")
    assert impossible(read, LOADED_AT) is None


def test_the_load_judges_neither_new_field_as_a_figure_that_cannot_be_true() -> None:
    """They are a text and a list of hours, apart from the counts and times ``impossible``
    weighs: a day with both set is as possible as it was."""
    day = replace(full_day(), unseen_hours=(0, 3, 25), gas_key="a-key")
    assert impossible(day, LOADED_AT) is None
    assert impossible(replace(day, unseen_hours=()), LOADED_AT) is None
    assert impossible(replace(day, gas_key=""), LOADED_AT) is None
    # A real fault beside them is still named, and only it.
    assert impossible(replace(day, burn_s=-1.0), LOADED_AT) == "negative or not a number: burn_s"


def test_a_day_given_its_water_bands_or_its_control_keeps_the_new_fields_it_has() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import (
        keep_known_control,
        with_water_bands,
    )
    from custom_components.vtherm_smart_boiler.core.water_bands import WaterBands

    day = replace(DaySummary.empty(0.0, DAY), unseen_hours=(7,), gas_key="k", controlled_s=HOUR)
    again = with_water_bands(day, WaterBands())
    assert (again.unseen_hours, again.gas_key) == ((7,), "k")
    # A day summarised again takes the time under control of the earlier one, nothing else.
    fresh = replace(day, controlled_s=0.0, unseen_hours=(), gas_key="")
    kept = keep_known_control(fresh, day)
    assert kept.controlled_s == HOUR
    assert (kept.unseen_hours, kept.gas_key) == ((), "")
