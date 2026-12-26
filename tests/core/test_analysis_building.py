"""W34 and W53 in the periodic analysis (``core.analysis``): ``Analysis.early`` — the early building
values from the kept days, each by its own reset and under the settings in force — and
``Analysis.water_bands`` — the bands of the kept days still in the 8-day history that have none.

The early values decide nothing: the analysis is the same with and without them. Written from the
plan and the contract, not from the code.
"""

from __future__ import annotations

import math
from dataclasses import fields, replace

import pytest

from custom_components.vtherm_smart_boiler.core.analysis import HISTORY_DAYS, Analysis, analyse
from custom_components.vtherm_smart_boiler.core.building import WaitsFor
from custom_components.vtherm_smart_boiler.core.daily import DaySummary, early_values
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions
from custom_components.vtherm_smart_boiler.core.parameters import (
    Estimate,
    ParameterKey,
    ParameterSet,
)
from custom_components.vtherm_smart_boiler.core.water_bands import (
    WaterBand,
    WaterBands,
    count_water_bands,
)
from custom_components.vtherm_smart_boiler.core.water_source import ONE_WATER

from .test_analysis import PARAMETERS, fit_days
from .test_lowest_water_waters import FLOOR, MAIN, TWO, Past
from .test_water_bands import OPTIONS, Plant

HOUR = 3600.0
DAY = 86400.0
NOW = 40 * DAY
LOSS = ParameterKey.LOSS_COEFFICIENT
THRESHOLD = ParameterKey.HEATING_THRESHOLD


def threshold_in_use(parameters: ParameterSet = PARAMETERS) -> Estimate:
    found = parameters.get(THRESHOLD).effective()
    assert found is not None
    return found


# --- the early values --------------------------------------------------------------------------


def test_an_analysis_with_no_days_has_no_early_value_to_show() -> None:
    result = analyse(History(), PARAMETERS, MonitorOptions(), NOW)
    assert all(early.value is None and early.days == 0 for early in result.early.values())
    assert isinstance(result, Analysis)


def test_the_analysis_works_out_the_early_values_from_the_kept_days() -> None:
    """Five heating days: no fit yet (it needs 7), but both early values — the loss first of all —
    from the very days the fit would use."""
    days = fit_days(5)
    result = analyse(History(), PARAMETERS, MonitorOptions(), NOW, kept=days)
    assert result.fit is None
    assert set(result.early) == {LOSS, THRESHOLD}
    assert result.early == early_values(days, threshold_in_use())
    loss = result.early[LOSS]
    assert loss.value is not None
    assert loss.low is not None
    assert loss.high is not None
    assert loss.days == 5
    assert loss.low <= 0.2 <= loss.high  # the house of the kept days: 0.2 kW/K
    assert loss.waits_for is WaitsFor.DAYS


def test_each_early_value_is_taken_from_the_days_after_its_own_reset() -> None:
    """A reset of the loss at day 2 leaves it three days; the threshold, not reset, keeps all."""
    days = fit_days(5)
    result = analyse(
        History(), PARAMETERS, MonitorOptions(), NOW, kept=days, fit_since={LOSS: 2 * DAY}
    )
    assert result.early[LOSS].days == 3
    assert result.early[THRESHOLD].days == 5
    assert result.early == early_values(days, threshold_in_use(), {LOSS: 2 * DAY})


def test_a_reset_after_every_kept_day_leaves_nothing_to_show() -> None:
    since = {LOSS: 20 * DAY, THRESHOLD: 20 * DAY}
    result = analyse(
        History(), PARAMETERS, MonitorOptions(), NOW, kept=fit_days(5), fit_since=since
    )
    assert result.fit is None
    assert all(early.value is None and early.days == 0 for early in result.early.values())


@pytest.mark.parametrize("moment", [math.nan, math.inf, -math.inf, NOW + 10 * DAY])
def test_a_reset_moment_that_cannot_be_true_is_no_crash(moment: float) -> None:
    """The clock set back (a reset in the future) or a stored moment that is not a time: no
    crash, no NaN in what is shown."""
    result = analyse(
        History(),
        PARAMETERS,
        MonitorOptions(),
        NOW,
        kept=fit_days(5),
        fit_since={LOSS: moment},
    )
    for early in result.early.values():
        for number in (early.value, early.low, early.high, early.spread):
            assert number is None or math.isfinite(number)
    assert result.early[THRESHOLD].days == 5


def test_days_summarised_under_other_settings_do_not_count_for_the_early_value() -> None:
    """Only days summarised under the settings in force count, for the fit and for the early
    values alike."""
    old = [replace(day, settings="old") for day in fit_days(5)]
    result = analyse(History(), PARAMETERS, MonitorOptions(), NOW, kept=old, settings="new")
    assert all(early.days == 0 and early.value is None for early in result.early.values())
    same = analyse(History(), PARAMETERS, MonitorOptions(), NOW, kept=old, settings="old")
    assert same.early[LOSS].days == 5


def test_days_without_their_figures_are_no_crash_for_the_early_value() -> None:
    days = fit_days(6)
    broken = [
        replace(days[0], outdoor_mean=None),
        replace(days[1], heat_kwh=None),
        replace(days[2], observed_s=0.0),
        replace(days[3], observed_s=0.3 * DAY),
        *days[4:],
    ]
    result = analyse(History(), PARAMETERS, MonitorOptions(), NOW, kept=broken)
    for early in result.early.values():
        for number in (early.value, early.low, early.high, early.spread):
            assert number is None or math.isfinite(number)
    assert result.early[LOSS].days <= 2


def test_the_early_values_change_neither_the_diagnosis_nor_the_parameters_nor_the_fit() -> None:
    """With the early values (no reset) and without them (every day set aside by a reset in the
    future): the parameters, the diagnosis and everything else of the analysis are the same — the
    early values are shown, and used by nothing."""
    days = fit_days(10)
    keys = list(ParameterKey)
    before = {key: PARAMETERS.get(key) for key in keys}
    with_early = analyse(History(), PARAMETERS, MonitorOptions(), NOW, kept=days)
    future = {LOSS: NOW + DAY, THRESHOLD: NOW + DAY}
    without = analyse(History(), PARAMETERS, MonitorOptions(), NOW, kept=days, fit_since=future)
    assert with_early.early[LOSS].value is not None
    assert without.early[LOSS].value is None
    assert {key: PARAMETERS.get(key) for key in keys} == before
    shown_apart = {"early", "fit"}
    for field in fields(Analysis):
        if field.name in shown_apart:
            continue
        assert getattr(with_early, field.name) == getattr(without, field.name), field.name
    assert with_early.diagnosis == without.diagnosis


def test_the_early_values_never_reach_the_parameters_the_diagnosis_reads() -> None:
    """A loss that counts is the fit's: the parameters the fit is fed back into are those of the
    parameter set, which the early values never touch — the analysis' own parameter set is not
    returned changed, and the diagnosis names no load model from an early value."""
    days = fit_days(5)
    result = analyse(History(), PARAMETERS, MonitorOptions(), NOW, kept=days)
    assert result.early[LOSS].value is not None
    assert PARAMETERS.value(LOSS) == 0.2  # the user's entry, as it was
    bare = ParameterSet()
    alone = analyse(History(), bare, MonitorOptions(), NOW, kept=days)
    assert alone.early[LOSS].value is not None  # shown
    assert bare.value(LOSS) is None  # and still no value for anything that asks for one
    assert bare.get(LOSS).effective() is None


# --- the bands of the kept days ----------------------------------------------------------------

W0 = 30 * DAY  # a local day's start, within the 8 days before NOW_B
NOW_B = W0 + DAY + 7 * HOUR  # six hours after it: the day is settled


def bands_plant() -> Plant:
    plant = Plant(begin=W0 + HOUR)
    plant.burns(21, 3, setpoint=30.0)
    plant.burns(9, 25, setpoint=30.0)
    return plant


EXPECTED = WaterBands((WaterBand(30, 30, 21),), (WaterBand(30, 30, 21),))


def kept_day(start: float = W0, **changes: object) -> DaySummary:
    return replace(DaySummary.empty(start, start + DAY), observed_s=DAY, **changes)


def run(history: History, kept: list[DaySummary], **kw: object) -> Analysis:
    days = [(day.start, day.end) for day in kept]
    return analyse(history, ParameterSet(), OPTIONS, NOW_B, days=days, kept=kept, **kw)


def test_a_day_summarised_now_has_its_bands() -> None:
    plant = bands_plant()
    result = analyse(plant.history(), ParameterSet(), OPTIONS, NOW_B, days=[(W0, W0 + DAY)])
    [day] = result.new_days
    assert day.water_bands == EXPECTED
    assert day.water_bands == count_water_bands(
        plant.history(), ParameterSet(), W0, W0 + DAY, OPTIONS, ONE_WATER, NOW_B
    )
    assert result.water_bands == {}


def test_a_kept_day_still_in_the_history_gets_its_bands_added() -> None:
    plant = bands_plant()
    kept = kept_day(settings="")
    result = run(plant.history(), [kept])
    assert result.water_bands == {W0: EXPECTED}
    assert result.new_days == ()  # nothing else of the day is made again


RC1_BANDS = {"main": [[30, 30, 21]], "device": [[30, 30, 21]]}  # as 0.3.0-rc.1 stored them


def stored_by_the_release_candidate(start: float = W0, **changes: object) -> DaySummary:
    """A kept day as it is read from what 0.3.0-rc.1 stored: bands of three numbers and no
    counting rule read as none (``water_bands`` is ``None``), the rest of the day kept."""
    stored = kept_day(start, water_bands=EXPECTED, settings="", **changes).to_dict()
    read = DaySummary.from_dict(stored | {"water_bands": RC1_BANDS})
    assert read.water_bands is None
    return read


def test_a_kept_day_of_the_release_candidate_still_in_the_history_is_counted_again() -> None:
    """W54: its bands were read as none; the raw history still holds the day, so the analysis
    counts it again by the rule now in force and offers the bands to the caller — nothing else of
    the day is made again."""
    plant = bands_plant()
    kept = stored_by_the_release_candidate(outdoor_mean=3.0, heat_kwh=40.0)
    result = run(plant.history(), [kept])
    assert result.water_bands == {W0: EXPECTED}
    assert result.new_days == ()


def test_the_day_counted_again_has_its_burns_the_new_way() -> None:
    """The same day, counted again, holds what the old rule left out: 21 short burns the valves
    throttled are 21 undecided ones now, counted with the 9 long ones."""
    plant = Plant(begin=W0 + HOUR)
    plant.burns(21, 3, setpoint=30.0, valve=0.3)
    plant.burns(9, 25, setpoint=30.0)
    result = run(plant.history(), [stored_by_the_release_candidate()])
    again = WaterBands((WaterBand(30, 30, 0, 21),), (WaterBand(30, 30, 0, 21),))
    assert result.water_bands == {W0: again}


def test_a_day_of_the_release_candidate_beyond_the_history_is_left_without_bands() -> None:
    """Older days cannot be counted again and say nothing: no bands to add, and the day is kept
    as it was."""
    plant = bands_plant()
    old_start = NOW_B - (HISTORY_DAYS + 4) * DAY
    kept = stored_by_the_release_candidate(old_start)
    result = run(plant.history(), [kept])
    assert result.water_bands == {}
    assert result.new_days == ()
    assert kept.water_bands is None


def test_a_day_of_the_release_candidate_without_a_setpoint_is_not_counted_again() -> None:
    """Negative: the signals to count it are not mapped now — nothing is added, no crash."""
    plant = bands_plant()
    result = run(plant.history(setpoint=False), [stored_by_the_release_candidate()])
    assert result.water_bands == {}


def test_a_kept_day_that_has_its_bands_is_not_counted_again() -> None:
    plant = bands_plant()
    kept = kept_day(water_bands=WaterBands((WaterBand(40, 25, 0),), ()))
    result = run(plant.history(), [kept])
    assert result.water_bands == {}


def test_a_kept_day_older_than_the_history_has_none_to_add() -> None:
    """The raw history is 8 days long: an older kept day says nothing here."""
    plant = bands_plant()
    old_start = NOW_B - (HISTORY_DAYS + 4) * DAY
    result = run(plant.history(), [kept_day(old_start, settings="")])
    assert result.water_bands == {}


def test_a_kept_day_under_other_settings_leaves_its_bands_out() -> None:
    """A day summarised with other settings is summarised again, whole, with its bands as any new
    day has them — it is not one 'kept' to have bands added."""
    plant = bands_plant()
    result = run(plant.history(), [kept_day(settings="old")], settings="new")
    assert result.water_bands == {}
    [again] = result.new_days
    assert again.water_bands == EXPECTED
    assert again.settings == "new"


def test_without_a_setpoint_there_are_no_bands_to_add() -> None:
    plant = bands_plant()
    result = run(plant.history(setpoint=False), [kept_day(settings="")])
    assert result.water_bands == {}


def test_a_flame_not_mapped_gives_no_bands_and_no_crash() -> None:
    plant = bands_plant()
    result = run(plant.history(flame=False), [kept_day(settings="")])
    assert result.water_bands == {}


def test_the_bands_added_follow_whose_water_it_was_in_a_house_with_several() -> None:
    from custom_components.vtherm_smart_boiler.core.water_source import DEVICE_WATER

    past = Past()
    past.plant = Plant(begin=W0 + HOUR)
    past.burns(12, 3, MAIN, setpoint=30.0)
    past.burns(7, 3, (DEVICE_WATER,), setpoint=40.0)
    past.burns(9, 3, (FLOOR,), setpoint=44.0)
    result = run(past.history(), [kept_day(settings="")], waters=TWO)
    assert result.water_bands == {W0: WaterBands((WaterBand(30, 12, 12),), (WaterBand(40, 7, 7),))}


def test_adding_bands_changes_nothing_of_the_diagnosis() -> None:
    """The bands are one stored field of a day: the analysis' diagnosis and fit are the same
    whether the kept day had them or not."""
    plant = bands_plant()
    plain = kept_day(settings="", outdoor_mean=3.0, heat_kwh=40.0)
    banded = replace(plain, water_bands=EXPECTED)
    a = run(plant.history(), [plain])
    b = run(plant.history(), [banded])
    assert a.diagnosis == b.diagnosis
    assert a.fit == b.fit
    assert a.early == b.early
