"""The minimum flow temperature's judgement by water bands, the estimate from the boiler's minimum
power, and the wall thermostat's fallback (X6; decision 2, S-02, S-56; Q3.4; W53; W54).

W53 (``plan-w34-measured-values.md``): the evidence is each day's burns counted per 2 K band of the
setpoint at their start (``core.water_bands``, tested in ``test_water_bands.py``); here they are
judged over days — the coldest band with at least 20 burns, at most half of them short: good enough;
more than half short and a warmer band that is not: one step, the judged band's upper edge; every
band with enough burns mostly short: no value (``short_everywhere``); none with 20 burns: no data.

W54 (``plan-w54-undecided-burns.md``): a band's burns are of three kinds — long, short, undecided —
and "all" is the three together. A band has two shares: the least, short / all, and the most,
(short + undecided) / all. It is good where the most is at most a half, mostly short where the least
is above a half, else not known; the new state ``undecided`` (no value) is where the coldest band
or, with the coldest mostly short, a warmer one is not known and none is good.
Written from the plan and the contract (``suggest_lowest_water(days, source, missing, now,
options, context)``), not from the code.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core import lowest_water
from custom_components.vtherm_smart_boiler.core.building import LoadModel, trusted_load_model
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve, curve_of
from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.lowest_water import (
    WALL_THERMOSTAT_ISSUE_S,
    EstimateGap,
    IssueOutcome,
    LowestWaterSuggestion,
    PowerEstimate,
    SetpointSource,
    SuggestionContext,
    SuggestionState,
    WallWarning,
    WaterSetBy,
    entered_min_power,
    estimate_from_power,
    issue_outcome,
    suggest_lowest_water,
    wall_issue_due,
    wall_thermostat_fallback,
    wall_warning_since,
)
from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions
from custom_components.vtherm_smart_boiler.core.parameters import (
    Estimate,
    ParameterKey,
    ParameterSet,
    Source,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.water_bands import WaterBand, WaterBands

DAY = 86400.0
NOW = 100 * DAY
OPTIONS = MonitorOptions(has_dhw=False)
PLUGIN = SuggestionContext(set_by=WaterSetBy.PLUGIN, lowest=20.0, caps=(70.0,))
DEVICE = SuggestionContext(set_by=WaterSetBy.DEVICE, caps=(70.0,))


def band(low: int, counted: int, short: int, undecided: int = 0) -> WaterBand:
    return WaterBand(low, counted, short, undecided)


def day(
    days_ago: int,
    main: tuple[WaterBand, ...] = (),
    device: tuple[WaterBand, ...] | None = None,
) -> DaySummary:
    """The complete day that ended ``days_ago`` days before the last complete one: day 0 is the
    one before now. ``device`` defaults to the main list (a house with one water)."""
    start = NOW - (days_ago + 1) * DAY
    bands = WaterBands(main, main if device is None else device)
    return replace(DaySummary.empty(start, start + DAY), observed_s=DAY, water_bands=bands)


def suggest(
    days: list[DaySummary],
    context: SuggestionContext = PLUGIN,
    *,
    source: SetpointSource | None = SetpointSource.CH_SETPOINT,
    missing: tuple[str, ...] = (),
    options: MonitorOptions = OPTIONS,
) -> LowestWaterSuggestion:
    return suggest_lowest_water(days, source, missing, NOW, options, context)


def one(*rows: tuple[int, ...], context: SuggestionContext = PLUGIN) -> LowestWaterSuggestion:
    """The judgement of one day holding the bands ``(low, counted, short[, undecided])``."""
    return suggest([day(0, tuple(band(*row) for row in rows))], context)


def with_caps(*caps: float) -> SuggestionContext:
    return replace(PLUGIN, caps=caps)


# --- the judgement -------------------------------------------------------------------------------


def test_the_states_include_short_everywhere() -> None:
    assert SuggestionState.SHORT_EVERYWHERE.value == "short_everywhere"
    assert SuggestionState.SHORT_EVERYWHERE not in (
        SuggestionState.SUGGESTION,
        SuggestionState.GOOD_ENOUGH,
        SuggestionState.NO_DATA,
    )


def test_short_burns_at_the_coldest_band_suggest_one_step_not_the_good_bands_water() -> None:
    """25 short of 30 at 30–32 °C and 5 short of 30 at 34–36 °C: the suggestion is 32 °C — the
    judged band's upper edge — not 34. The judged band is the reference, as its two edges."""
    found = one((30, 30, 25), (34, 30, 5))
    assert found.state is SuggestionState.SUGGESTION
    assert found.value == 32.0
    assert (found.reference, found.reference_to) == (30.0, 32.0)
    assert (found.counted, found.short) == (30, 25)
    assert found.short_share == pytest.approx(25 / 30)
    assert found.band_burns_needed == 20
    assert found.set_by is WaterSetBy.PLUGIN
    assert found.source is SetpointSource.CH_SETPOINT
    assert found.short_burn_s == 600.0
    assert found.window_days <= 28
    assert {(b.low, b.counted, b.short) for b in found.bands} >= {(30, 30, 25), (34, 30, 5)}


def test_a_good_band_far_above_still_gives_one_step() -> None:
    """Good only at 44–46 °C: the suggestion is 32 °C too — warm bands come from cold weather,
    when burns are long anyway, so their water is no floor for a mild day. The next step needs
    new evidence."""
    assert one((30, 30, 25), (44, 30, 2)).value == 32.0
    stacked = one((30, 30, 25), (34, 30, 20), (38, 30, 18), (44, 30, 2))
    assert stacked.state is SuggestionState.SUGGESTION
    assert stacked.value == 32.0  # not 36, not 40: the coldest judged band's one step


def test_a_warmer_band_with_too_few_burns_does_not_make_the_coldest_good() -> None:
    """A warmer band that is not short but has 19 burns is no evidence: every band with enough
    burns is mostly short. With 20 it is."""
    assert one((30, 30, 25), (34, 19, 0)).state is SuggestionState.SHORT_EVERYWHERE
    assert one((30, 30, 25), (34, 20, 0)).state is SuggestionState.SUGGESTION


@pytest.mark.parametrize(
    ("counted", "state"),
    [
        (19, SuggestionState.NO_DATA),
        (20, SuggestionState.SHORT_EVERYWHERE),
        (21, SuggestionState.SHORT_EVERYWHERE),
    ],
)
def test_nineteen_burns_are_not_enough_and_twenty_are(counted: int, state: SuggestionState) -> None:
    """The diagnosis's number: 20 burns in a band to judge it. Negative: 19 short ones are no
    data, with the band's count shown."""
    found = one((30, counted, counted))
    assert found.state is state
    assert found.value is None
    if state is SuggestionState.NO_DATA:
        assert found.counted == 19
        assert found.reference == 30.0


def test_the_coldest_band_with_enough_burns_is_the_one_judged() -> None:
    """19 short burns at 30–32 °C leave that band unjudged; 34–36 °C, with 20 good ones, is the
    coldest that can be: good enough there."""
    found = one((30, 19, 19), (34, 20, 2))
    assert found.state is SuggestionState.GOOD_ENOUGH
    assert (found.reference, found.counted, found.short) == (34.0, 20, 2)
    assert found.value is None
    twenty = one((30, 20, 20), (34, 20, 2))
    assert twenty.state is SuggestionState.SUGGESTION
    assert twenty.value == 32.0


@pytest.mark.parametrize(
    ("counted", "short", "good"),
    [(30, 15, True), (30, 16, False), (20, 10, True), (20, 11, False), (21, 10, True)],
)
def test_a_share_of_exactly_one_half_short_is_good_enough(
    counted: int, short: int, good: bool
) -> None:
    """At most half of the burns short is good enough; more than half is not."""
    found = one((30, counted, short))
    assert (found.state is SuggestionState.GOOD_ENOUGH) is good
    assert found.value is None
    assert (found.state is SuggestionState.SHORT_EVERYWHERE) is (not good)


def test_every_band_mostly_short_gives_no_value() -> None:
    """Nothing seen says warmer water would help: the cause may be the rooms' control or a boiler
    too large for the house. Also where there is only one band; no value, never the old +2 K."""
    for rows in (
        [(30, 30, 28)],
        [(30, 30, 28), (34, 30, 20), (38, 30, 16)],
        [(38, 30, 27)],
    ):
        found = one(*rows)
        assert found.state is SuggestionState.SHORT_EVERYWHERE, rows
        assert found.value is None
        assert issue_outcome(found, PLUGIN) is IssueOutcome.DROP


def test_a_cold_week_on_a_device_short_at_one_water_gives_no_value_not_two_kelvin_more() -> None:
    """A device sets the water; the week's burns are short at 38–40 °C alone: no value — the old
    suggestion would have been 40 °C and warmed every milder day."""
    found = one((38, 30, 27), context=DEVICE)
    assert found.state is SuggestionState.SHORT_EVERYWHERE
    assert found.value is None
    assert found.set_by is WaterSetBy.DEVICE


def test_no_band_with_enough_burns_is_no_data_with_the_fullest_bands_count() -> None:
    found = one((30, 12, 12), (34, 15, 1), (38, 3, 0))
    assert found.state is SuggestionState.NO_DATA
    assert found.value is None
    assert found.counted == 15
    assert found.reference == 34.0
    for empty in ([], [day(0)], [replace(day(0), water_bands=None)]):
        found = suggest(empty)
        assert found.state is SuggestionState.NO_DATA
        assert (found.counted, found.value, found.reference) == (0, None, None)


def test_a_day_stored_without_bands_says_nothing() -> None:
    """Negative: days from before the bands, or whose bands were unreadable, hold none: they add
    no burn, whatever else the list has."""
    old = replace(day(3), water_bands=None)
    assert suggest([old, day(0, (band(30, 30, 25), band(34, 30, 5)))]).value == 32.0
    assert suggest([old, old]).state is SuggestionState.NO_DATA


def test_the_judgement_does_not_depend_on_the_order_of_days_nor_how_the_burns_are_split() -> None:
    rows = (band(30, 12, 11), band(34, 14, 1))
    split = [day(1, (band(30, 5, 5), band(34, 6, 0))), day(5, (band(30, 7, 6), band(34, 8, 1)))]
    whole = [day(1, rows)]
    assert suggest(split) == suggest(list(reversed(split)))
    assert suggest(split).counted == suggest(whole).counted == 14
    big = [day(2, (band(30, 15, 14), band(34, 30, 3))), day(8, (band(30, 15, 14),))]
    assert suggest(big).state is SuggestionState.SUGGESTION
    assert suggest(big) == suggest(list(reversed(big)))


# --- W54: the burns that cannot be judged --------------------------------------------------------


def test_the_undecided_state_is_a_state_of_its_own() -> None:
    assert SuggestionState.UNDECIDED.value == "undecided"
    assert SuggestionState.UNDECIDED not in (
        SuggestionState.SUGGESTION,
        SuggestionState.GOOD_ENOUGH,
        SuggestionState.SHORT_EVERYWHERE,
        SuggestionState.NO_DATA,
    )
    assert LowestWaterSuggestion(SuggestionState.NO_DATA).undecided == 0


@pytest.mark.parametrize(
    ("counted", "short", "undecided", "state"),
    [
        (20, 10, 0, SuggestionState.GOOD_ENOUGH),  # least = most = exactly a half
        (20, 5, 5, SuggestionState.GOOD_ENOUGH),  # the most exactly a half
        (20, 0, 10, SuggestionState.GOOD_ENOUGH),
        (20, 0, 0, SuggestionState.GOOD_ENOUGH),
        (20, 5, 6, SuggestionState.UNDECIDED),  # the most just over, the least under
        (20, 10, 1, SuggestionState.UNDECIDED),  # the least exactly a half is not above it
        (20, 0, 11, SuggestionState.UNDECIDED),
        (20, 0, 20, SuggestionState.UNDECIDED),
        (20, 10, 10, SuggestionState.UNDECIDED),
        (20, 11, 0, SuggestionState.SHORT_EVERYWHERE),  # the least just over a half
        (20, 11, 9, SuggestionState.SHORT_EVERYWHERE),
        (21, 11, 10, SuggestionState.SHORT_EVERYWHERE),
        (21, 10, 0, SuggestionState.GOOD_ENOUGH),
        (21, 5, 5, SuggestionState.GOOD_ENOUGH),  # 10 of 21 is under a half
        (21, 5, 6, SuggestionState.UNDECIDED),  # 11 of 21 is over it: not known
    ],
)
def test_a_band_is_good_where_the_most_is_at_most_a_half_and_short_where_the_least_is_over(
    counted: int, short: int, undecided: int, state: SuggestionState
) -> None:
    """Burns of all three kinds count; the least share is short / all, the most is (short +
    undecided) / all. Good: the most at most a half. Mostly short: the least above a half. Else
    the band is not known: ``undecided``, with no value and the band's own figures."""
    found = one((30, counted, short, undecided))
    assert found.state is state
    assert found.value is None
    assert (found.reference, found.reference_to) == (30.0, 32.0)
    assert (found.counted, found.short, found.undecided) == (counted, short, undecided)
    assert issue_outcome(found, PLUGIN) is IssueOutcome.DROP


@pytest.mark.parametrize(
    ("counted", "short", "undecided", "state"),
    [
        (19, 0, 19, SuggestionState.NO_DATA),  # 19 burns of any kind are too few
        (10, 5, 4, SuggestionState.NO_DATA),
        (20, 0, 20, SuggestionState.UNDECIDED),
    ],
)
def test_the_twenty_burns_a_band_needs_are_of_all_three_kinds(
    counted: int, short: int, undecided: int, state: SuggestionState
) -> None:
    found = one((30, counted, short, undecided))
    assert found.state is state
    assert found.value is None
    assert found.counted == counted
    if state is SuggestionState.NO_DATA:
        assert found.reference == 30.0  # the fullest band's, as before


def test_the_bands_shown_carry_their_undecided_burns() -> None:
    found = one((30, 30, 12, 6), (34, 25, 3))
    assert {(b.low, b.counted, b.short, b.undecided) for b in found.bands} == {
        (30, 30, 12, 6),
        (34, 25, 3, 0),
    }
    assert found.short_share == pytest.approx(12 / 30)  # the least, known short


def test_the_coldest_band_not_known_is_undecided_whatever_is_warmer() -> None:
    """The coldest band with 20 burns is judged: not known there, nothing is suggested, not good
    enough either — a good or a mostly short band above does not change that."""
    for warmer in ((34, 30, 3), (34, 30, 25), (34, 30, 10, 5)):
        found = one((30, 30, 12, 6), warmer)
        assert found.state is SuggestionState.UNDECIDED, warmer
        assert found.value is None
        assert (found.reference, found.counted, found.undecided) == (30.0, 30, 6)


@pytest.mark.parametrize(
    ("warmer", "state", "value"),
    [
        ((34, 30, 3), SuggestionState.SUGGESTION, 32.0),
        ((34, 30, 10, 5), SuggestionState.SUGGESTION, 32.0),  # the most exactly a half: good
        ((34, 30, 0, 15), SuggestionState.SUGGESTION, 32.0),
        ((34, 30, 10, 6), SuggestionState.UNDECIDED, None),  # not known
        ((34, 20, 0, 20), SuggestionState.UNDECIDED, None),
        ((34, 19, 0, 19), SuggestionState.SHORT_EVERYWHERE, None),  # too few to speak
        ((34, 30, 16, 0), SuggestionState.SHORT_EVERYWHERE, None),
        ((34, 30, 16, 14), SuggestionState.SHORT_EVERYWHERE, None),
    ],
)
def test_a_mostly_short_coldest_band_is_judged_by_the_warmer_ones(
    warmer: tuple[int, ...], state: SuggestionState, value: float | None
) -> None:
    """Coldest mostly short (20 of 30 short, 5 undecided): a warmer band that is good gives the
    one step; every warmer band mostly short, or none with 20 burns: ``short_everywhere``;
    otherwise (one not known, none good): ``undecided``."""
    found = one((30, 30, 20, 5), warmer)
    assert found.state is state
    assert found.value == value
    if state is SuggestionState.UNDECIDED:  # it names the warmer band that is not known
        assert found.reference == float(warmer[0])
    else:
        assert (found.reference, found.counted, found.short, found.undecided) == (30.0, 30, 20, 5)


def test_the_band_undecided_names_is_the_one_not_known() -> None:
    """The coldest mostly short, the warmer one above it not known, none good: the verdict names
    that warmer band, its edges and its burns."""
    found = one((30, 30, 20, 5), (34, 30, 10, 6))
    assert found.state is SuggestionState.UNDECIDED
    assert (found.reference, found.reference_to) == (34.0, 36.0)
    assert (found.counted, found.short, found.undecided) == (30, 10, 6)
    assert found.value is None


def test_a_good_band_further_up_is_enough_while_one_between_is_not_known() -> None:
    found = one((30, 30, 20, 5), (34, 30, 10, 6), (38, 30, 3))
    assert found.state is SuggestionState.SUGGESTION
    assert found.value == 32.0
    assert (found.reference, found.counted, found.short, found.undecided) == (30.0, 30, 20, 5)
    not_good = one((30, 30, 20, 5), (34, 30, 10, 6), (38, 30, 25))
    # One band not known and none good: not "short everywhere".
    assert not_good.state is SuggestionState.UNDECIDED
    assert not_good.value is None


@pytest.mark.parametrize(
    ("caps", "state"),
    [
        ((70.0,), SuggestionState.SUGGESTION),
        ((31.0,), SuggestionState.NOT_APPLICABLE),  # no step fits under the caps: as before
        ((32.0,), SuggestionState.NOT_APPLICABLE),
    ],
)
def test_the_step_stays_under_the_caps_where_the_coldest_band_has_undecided_burns(
    caps: tuple[float, ...], state: SuggestionState
) -> None:
    found = one((30, 30, 20, 5), (34, 30, 3), context=with_caps(*caps))
    assert found.state is state
    assert (found.value is not None) is (state is SuggestionState.SUGGESTION)
    assert (found.counted, found.short, found.undecided) == (30, 20, 5)


def test_the_burns_of_a_band_are_summed_over_the_days_with_their_undecided_ones() -> None:
    """Two days of 10 burns, 2 short and 4 undecided each: 20 burns, 4 short, 8 undecided — 12 of
    20 could be short, over a half: not known. With 3 undecided each, exactly a half: good."""
    days = [day(1, (band(30, 10, 2, 4),)), day(5, (band(30, 10, 2, 4),))]
    found = suggest(days)
    assert found.state is SuggestionState.UNDECIDED
    assert (found.counted, found.short, found.undecided) == (20, 4, 8)
    assert suggest(list(reversed(days))) == found
    fewer = suggest([day(1, (band(30, 10, 2, 3),)), day(5, (band(30, 10, 2, 3),))])
    assert fewer.state is SuggestionState.GOOD_ENOUGH
    assert (fewer.counted, fewer.short, fewer.undecided) == (20, 4, 6)


def test_an_undecided_band_does_not_reach_further_back() -> None:
    """Older days help only a band short of 20 burns of all kinds: 20 burns, all undecided, in the
    last 28 days are judged on those, whatever 40 long ones said in the summer; 19 of them take
    the older days."""
    enough = [day(2, (band(30, 20, 0, 20),)), day(100, (band(30, 40, 0, 0),))]
    found = suggest(enough, PLUGIN)
    assert found.state is SuggestionState.UNDECIDED
    assert (found.counted, found.undecided) == (20, 20)
    short_of = [day(2, (band(30, 19, 0, 19),)), day(100, (band(30, 40, 0, 0),))]
    taken = suggest(short_of, PLUGIN)
    assert taken.state is SuggestionState.GOOD_ENOUGH
    assert (taken.counted, taken.undecided) == (59, 19)
    assert suggest(short_of, DEVICE).state is SuggestionState.NO_DATA  # a device's: 28 days


def test_a_missing_signal_or_nothing_heating_still_comes_before_the_undecided() -> None:
    days = [day(0, (band(30, 30, 12, 6),))]
    assert suggest(days, missing=("flame",)).state is SuggestionState.INACTIVE
    standalone = replace(DEVICE, nothing_heats=True)
    assert suggest(days, standalone).state is SuggestionState.NOT_APPLICABLE
    assert suggest(days, standalone).value is None


def test_bands_stored_by_the_release_candidate_say_nothing_here() -> None:
    """Negative: a day whose stored bands were read as none (the rule missing) adds no burn,
    whatever the other days hold: an undecided band's evidence is never borrowed from it."""
    old = replace(day(3), water_bands=None)
    found = suggest([old, day(0, (band(30, 30, 12, 6),))])
    assert found.state is SuggestionState.UNDECIDED
    assert found.counted == 30


# --- the caps and the ceiling --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("caps", "state", "value"),
    [
        ((70.0,), SuggestionState.SUGGESTION, 32.0),
        ((40.0, 70.0), SuggestionState.SUGGESTION, 32.0),
        ((34.0,), SuggestionState.SUGGESTION, 32.0),  # exactly 2 K under the cap: allowed
        ((31.0,), SuggestionState.NOT_APPLICABLE, None),  # 2 K under it is below the band
        ((32.0,), SuggestionState.NOT_APPLICABLE, None),
        ((70.0, 31.0), SuggestionState.NOT_APPLICABLE, None),
        ((), SuggestionState.SUGGESTION, 32.0),  # no cap known: the setting's own ceiling only
    ],
)
def test_the_suggestion_stays_under_the_caps(
    caps: tuple[float, ...], state: SuggestionState, value: float | None
) -> None:
    """Never above min(highest water temperature, circuit maximum, boiler maximum) − 2 K. Where
    that leaves nothing above the judged band, nothing is proposed — shown as not applicable
    with its evidence, never a value at or below the band."""
    found = one((30, 30, 25), (44, 30, 2), context=with_caps(*caps))
    assert found.state is state
    assert found.value == value
    assert found.counted == 30


@pytest.mark.parametrize(
    ("rows", "value"), [([(48, 30, 25), (54, 30, 2)], 50.0), ([(46, 30, 25), (54, 30, 2)], 48.0)]
)
def test_the_suggestion_is_never_above_fifty_degrees(
    rows: list[tuple[int, int, int]], value: float
) -> None:
    found = one(*rows)
    assert found.state is SuggestionState.SUGGESTION
    assert found.value == value
    assert found.value is not None
    assert found.value <= 50.0


# --- where the plugin sets the water: the lowest set, and since when ----------------------------


def test_the_default_lowest_water_with_a_usual_curve_now_counts_burns() -> None:
    """The fault of W53: with 20 °C set and a usual curve (23.5 °C at 15 °C outdoors) no burn lay
    within 1 K of the setting, 'not enough burns' for ever. Now the burns at 22–24 °C are judged
    in their own band."""
    found = one((22, 30, 24))
    assert found.state is SuggestionState.SHORT_EVERYWHERE
    assert found.counted == 30
    suggested = one((22, 30, 24), (26, 30, 3))
    assert suggested.state is SuggestionState.SUGGESTION
    assert suggested.value == 24.0
    assert suggested.reference == 22.0


def test_bands_whole_below_the_lowest_water_set_are_left_out() -> None:
    """That water cannot come again: 30 short burns at 18–20 °C with 20 °C set count for nothing;
    the band that holds the setting, 20–22 °C, does count."""
    found = one((18, 30, 30), (22, 25, 3))
    assert found.state is SuggestionState.GOOD_ENOUGH
    assert found.reference == 22.0
    holds = one((18, 30, 30), (20, 25, 3))
    assert holds.state is SuggestionState.GOOD_ENOUGH
    assert holds.reference == 20.0
    only_below = one((18, 30, 30))
    assert only_below.state is SuggestionState.NO_DATA


def test_where_a_device_sets_the_water_no_band_is_left_out() -> None:
    found = one((18, 30, 30), (22, 25, 3), context=DEVICE)
    assert found.state is SuggestionState.SUGGESTION
    assert found.value == 20.0
    assert found.reference == 18.0


def test_after_a_raise_the_burns_from_before_it_are_not_the_new_waters() -> None:
    """After the raise to 32 °C: 30 long burns at 32–34 °C from before it give no data, not good
    enough — the same water came before in colder weather, and nothing has tried the raise yet.
    30 short ones at 30–32 °C are below the setting: left out."""
    context = replace(PLUGIN, lowest=32.0, lowest_since=NOW - 3 * DAY)
    old = [day(5, (band(30, 30, 30), band(32, 30, 0)))]
    found = suggest(old, context)
    assert found.state is SuggestionState.NO_DATA
    assert found.value is None
    earlier_setting = replace(context, lowest_since=NOW - 10 * DAY)
    assert suggest(old, earlier_setting).state is SuggestionState.GOOD_ENOUGH
    fresh = [day(0, (band(32, 20, 0),)), *old]
    assert suggest(fresh, context).state is SuggestionState.GOOD_ENOUGH
    assert suggest(fresh, context).counted == 20


def test_after_a_change_every_band_counts_only_the_days_since() -> None:
    """31 °C set lies in 30–32 °C, which is judged; that band and every other count only the days
    begun since the setting was last changed: older burns came in other weather."""
    context = replace(PLUGIN, lowest=31.0, lowest_since=NOW - 3 * DAY)
    days = [
        day(0, (band(30, 20, 20), band(34, 20, 0))),
        day(10, (band(30, 20, 0), band(34, 60, 60))),
    ]
    found = suggest(days, context)
    assert found.state is SuggestionState.SUGGESTION
    assert (found.reference, found.counted, found.short) == (30.0, 20, 20)
    assert found.value == 32.0
    unknown_since = suggest(days, replace(context, lowest_since=None))
    assert unknown_since.counted == 40  # nothing says when it was set: every day counts
    other = suggest([day(10, (band(34, 30, 0),)), day(0, (band(34, 5, 0),))], context)
    assert (other.state, other.counted) == (SuggestionState.NO_DATA, 5)


@pytest.mark.parametrize("since", [NOW + 5 * DAY, math.nan, math.inf, -math.inf])
def test_a_moment_the_setting_was_changed_that_cannot_be_true_does_not_crash(since: float) -> None:
    """The clock set back, or a value not a number, past the coordinator's own reading of it: no
    crash and never a value to propose."""
    context = replace(PLUGIN, lowest=32.0, lowest_since=since)
    found = suggest([day(0, (band(34, 30, 0),))], context)
    assert found.value is None
    held = suggest([day(0, (band(32, 30, 0),))], context)
    assert held.state in set(SuggestionState)
    assert held.value is None


def test_the_lowest_water_is_still_needed_where_the_plugin_sets_it() -> None:
    with pytest.raises(ValueError, match="lowest temperature is needed"):
        SuggestionContext(set_by=WaterSetBy.PLUGIN)
    assert SuggestionContext().lowest_since is None


# --- how long: 28 days, up to 180 where the plugin sets the water -------------------------------


def test_the_evidence_is_the_last_twenty_eight_days() -> None:
    """Where a device sets the water only the diagnosis's 28 days count: the plugin cannot know
    the user raised it there. Burns on day 26 count; on day 29 they do not."""
    inside = suggest([day(26, (band(30, 25, 25),))], DEVICE)
    assert inside.state is SuggestionState.SHORT_EVERYWHERE
    outside = suggest([day(29, (band(30, 25, 25),))], DEVICE)
    assert outside.state is SuggestionState.NO_DATA
    assert outside.counted == 0
    assert suggest([day(120, (band(30, 25, 25),))], DEVICE).counted == 0


def test_twelve_burns_in_28_days_and_fifteen_before_them() -> None:
    """Where the plugin sets the water a band short of 20 burns takes days up to 180 back, so
    autumn's mild weather still speaks in January; a device's, never."""
    days = [day(1, (band(30, 12, 0),)), day(100, (band(30, 15, 0),))]
    plugin = suggest(days, PLUGIN)
    assert plugin.state is SuggestionState.GOOD_ENOUGH
    assert plugin.counted == 27
    assert 1 <= plugin.window_days <= 180
    device = suggest(days, DEVICE)
    assert device.state is SuggestionState.NO_DATA
    assert device.counted == 12


def test_days_older_than_180_never_count() -> None:
    days = [day(1, (band(30, 12, 0),)), day(185, (band(30, 15, 0),))]
    found = suggest(days, PLUGIN)
    assert found.state is SuggestionState.NO_DATA
    assert found.counted == 12
    edge = [day(1, (band(30, 12, 0),)), day(170, (band(30, 15, 0),))]
    assert suggest(edge, PLUGIN).counted == 27


def test_a_band_with_enough_burns_in_28_days_does_not_take_older_ones() -> None:
    """Only a band short of 20 burns reaches back: 20 long burns in the last 28 days are good
    enough whatever 40 short ones said in the summer."""
    days = [day(2, (band(30, 20, 0),)), day(100, (band(30, 40, 40),))]
    found = suggest(days, PLUGIN)
    assert found.state is SuggestionState.GOOD_ENOUGH
    assert (found.counted, found.short) == (20, 0)


def test_the_longer_look_is_for_the_band_short_of_burns_alone() -> None:
    """Another band's old burns are not borrowed for a band that has its 20: here the coldest band
    has them in 28 days and is judged on those; the warmer one, short, takes the older days."""
    days = [
        day(3, (band(30, 20, 18), band(34, 8, 0))),
        day(90, (band(30, 40, 0), band(34, 14, 0))),
    ]
    found = suggest(days, PLUGIN)
    assert found.state is SuggestionState.SUGGESTION
    assert (found.counted, found.short) == (20, 18)
    assert found.value == 32.0


# --- missing signals, a stand-alone gateway handed back -----------------------------------------


@pytest.mark.parametrize(
    "missing",
    [("flame",), ("flow",), ("ch_setpoint",), ("flame", "flow", "ch_setpoint")],
)
def test_missing_flame_flow_or_setpoint_names_what_is_missing(missing: tuple[str, ...]) -> None:
    """The missing-data rule: without the flame, the flow (an end on temperature cannot be told)
    or a setpoint source the suggestion is inactive, naming what is missing — never a guess, even
    with days that would suggest."""
    found = suggest([day(0, (band(30, 30, 25), band(34, 30, 5)))], missing=missing)
    assert found.state is SuggestionState.INACTIVE
    assert found.missing == missing
    assert found.value is None


@pytest.mark.parametrize("nothing_heats", [True, False])
def test_no_suggestion_while_standalone_is_handed_back(nothing_heats: bool) -> None:
    """A stand-alone gateway handed back: nothing heats, so there is nothing to suggest (not
    applicable), whatever the days hold — a missing source included. Negative: the same evidence
    otherwise suggests."""
    days = [day(0, (band(30, 30, 25), band(34, 30, 5)))]
    context = SuggestionContext(set_by=WaterSetBy.DEVICE, nothing_heats=nothing_heats)
    found = suggest(days, context)
    assert (found.state is SuggestionState.NOT_APPLICABLE) is nothing_heats
    assert (found.value is None) is nothing_heats
    if nothing_heats:
        without = suggest(days, context, source=None, missing=("ch_setpoint",))
        assert without.state is SuggestionState.NOT_APPLICABLE
        assert without.missing == ()


def test_the_read_back_is_a_source_of_its_own_and_with_control_off_no_device_hours_come_of_it() -> (
    None
):
    """Under control without the setpoint signal the read-back is the source, named so, judged
    from the main list. With control off and the read-back the only source, a device's hours have
    no setpoint: their list is empty — no data, never a verdict from the plugin's own water."""
    days = [day(0, (band(30, 30, 25), band(34, 30, 5)), ())]
    found = suggest(days, PLUGIN, source=SetpointSource.READ_BACK)
    assert found.state is SuggestionState.SUGGESTION
    assert found.source is SetpointSource.READ_BACK
    off = suggest(days, DEVICE, source=SetpointSource.READ_BACK)
    assert off.state is SuggestionState.NO_DATA
    assert off.counted == 0


def test_the_short_burn_is_the_monitors_own_and_shown() -> None:
    found = suggest(
        [day(0, (band(30, 30, 25),))], options=MonitorOptions(has_dhw=False, short_burn_s=300.0)
    )
    assert found.short_burn_s == 300.0


# --- the estimate from the boiler's minimum power (W53-4) ---------------------------------------

HOUSE = LoadModel(loss_coefficient=0.25, heating_threshold=15.0)


def _estimate(min_power: float | None, model: LoadModel | None, curve: HeatingCurve | None) -> Any:
    return estimate_from_power(min_power, model, curve, condensing=True)


def test_design_load_kw_is_gone() -> None:
    """One estimate, one house: the old one read the loss and the curve's design point apart from
    the diagnosis's model."""
    assert not hasattr(lowest_water, "design_load_kw")


@pytest.mark.parametrize("shift", [-5.0, 0.0, 10.0])
def test_the_estimate_is_the_curves_own_water_at_the_diagnosis_s_crossover(shift: float) -> None:
    """The curve's flow, its parallel shift included, at the outdoor temperature where the house
    needs the boiler's lowest power: threshold 15 °C less 3 kW over 0.25 kW/K is 3 °C outdoors."""
    curve = curve_of(1.0, shift)
    estimate = _estimate(3.0, HOUSE, curve)
    assert estimate.gap is None
    assert estimate.outdoor == pytest.approx(HOUSE.outdoor_at_load(3.0))
    assert estimate.outdoor == pytest.approx(3.0)
    assert estimate.value == pytest.approx(curve.flow(3.0), abs=0.26)


def test_the_estimates_example_water_with_a_shift() -> None:
    """The plan's example: slope 1.0, shift +5, 3 kW, 0.25 kW/K, a threshold of 15 °C — about
    44.2 °C at 3 °C outdoors (34.3 °C by the old formula)."""
    estimate = _estimate(3.0, HOUSE, curve_of(1.0, 5.0))
    assert estimate.value == pytest.approx(44.2, abs=0.5)
    assert estimate.outdoor == pytest.approx(3.0)


def test_the_shift_moves_the_estimate_by_the_shift() -> None:
    base = _estimate(3.0, HOUSE, curve_of(1.0, 0.0)).value
    for shift in (-5.0, 10.0):
        assert _estimate(3.0, HOUSE, curve_of(1.0, shift)).value - base == pytest.approx(
            shift, abs=0.5
        )


def test_a_colder_threshold_moves_the_crossover_and_the_estimate() -> None:
    """The crossover is the diagnosis's: the measured threshold, not an assumed one."""
    curve = curve_of(1.0, 0.0)
    warm = _estimate(3.0, LoadModel(0.25, 15.0), curve)
    cold = _estimate(3.0, LoadModel(0.25, 12.0), curve)
    assert cold.outdoor == pytest.approx(0.0)
    assert warm.outdoor == pytest.approx(3.0)
    assert cold.value > warm.value


@pytest.mark.parametrize(
    ("min_power", "model", "curve", "condensing", "gap"),
    [
        (None, HOUSE, curve_of(1.0, 0.0), True, EstimateGap.MIN_POWER),
        (3.0, None, curve_of(1.0, 0.0), True, EstimateGap.DESIGN_LOAD),
        (3.0, HOUSE, None, True, EstimateGap.CURVE),
        (3.0, HOUSE, curve_of(1.0, 0.0), False, EstimateGap.NOT_CONDENSING),
        (None, None, None, False, EstimateGap.NOT_CONDENSING),  # never, whatever else
        (7.5, HOUSE, curve_of(1.0, 0.0), True, EstimateGap.MIN_POWER_NOT_BELOW_LOAD),
        (9.0, HOUSE, curve_of(1.0, 0.0), True, EstimateGap.MIN_POWER_NOT_BELOW_LOAD),
        (40.0, HOUSE, curve_of(1.0, 0.0), True, EstimateGap.MIN_POWER_NOT_BELOW_LOAD),
    ],
)
def test_no_estimate_without_its_inputs(
    min_power: float | None,
    model: LoadModel | None,
    curve: HeatingCurve | None,
    condensing: bool,
    gap: EstimateGap,
) -> None:
    """Shown only with the minimum power entered, a load model whose two values count, a curve,
    and the minimum above the design outdoor temperature's crossover — never for a boiler that
    does not condense. 'Not below the design load' is a crossover at or below the curve's design
    outdoor temperature (here −15 °C: 7.5 kW is exactly there)."""
    estimate = estimate_from_power(min_power, model, curve, condensing=condensing)
    assert estimate.value is None
    assert estimate.outdoor is None
    assert estimate.gap is gap


def test_a_crossover_just_above_the_design_outdoor_temperature_has_an_estimate() -> None:
    estimate = _estimate(7.0, HOUSE, curve_of(1.0, 0.0))
    assert estimate.gap is None
    assert estimate.value is not None
    assert estimate.outdoor == pytest.approx(HOUSE.outdoor_at_load(7.0))
    other = HeatingCurve(design_outdoor=-10.0, design_flow=55.0, room=20.0, exponent=1.3)
    assert _estimate(6.0, HOUSE, other).value is not None  # crossover −9 °C
    assert _estimate(7.0, HOUSE, other).gap is EstimateGap.MIN_POWER_NOT_BELOW_LOAD  # −13 °C


@pytest.mark.parametrize("power", [math.nan, math.inf, -math.inf, 0.0, -3.0, 1e9])
def test_a_minimum_power_that_cannot_be_true_gives_a_gap_or_a_finite_water(power: float) -> None:
    """Negative: NaN, endless, zero, negative or huge: no crash, never a NaN water — a named gap
    or a number."""
    estimate = _estimate(power, HOUSE, curve_of(1.0, 0.0))
    if estimate.value is None:
        assert estimate.gap is not None
    else:
        assert math.isfinite(estimate.value)
        assert estimate.outdoor is not None
        assert math.isfinite(estimate.outdoor)


def test_a_crossover_above_the_rooms_temperature_is_a_gap_or_the_curves_water() -> None:
    """A threshold near the room's and a small power put the crossover above the room: no crash,
    never a NaN."""
    estimate = _estimate(0.3, LoadModel(0.25, 22.0), curve_of(1.0, 0.0))
    assert estimate.value is None or math.isfinite(estimate.value)
    assert (estimate.value is None) is (estimate.gap is not None)


def test_the_model_must_count_both_its_values() -> None:
    """The estimate takes the diagnosis's own model: with the loss measured and the threshold only
    the default — or the loss too uncertain — there is no model, so a named gap, never a guess."""
    sure = Estimate(0.25, Source.MEASURED, 0.6)
    threshold = Estimate(15.0, Source.MEASURED, 0.7)
    both = (
        ParameterSet()
        .with_estimate(ParameterKey.LOSS_COEFFICIENT, sure)
        .with_estimate(ParameterKey.HEATING_THRESHOLD, threshold)
    )
    model = trusted_load_model(both)
    assert model == HOUSE
    assert _estimate(3.0, model, curve_of(1.0, 0.0)).value is not None
    default_threshold = ParameterSet().with_estimate(ParameterKey.LOSS_COEFFICIENT, sure)
    unsure = (
        ParameterSet()
        .with_estimate(ParameterKey.LOSS_COEFFICIENT, Estimate(0.25, Source.MEASURED, 0.4))
        .with_estimate(ParameterKey.HEATING_THRESHOLD, threshold)
    )
    for parameters in (default_threshold, unsure, ParameterSet()):
        assert trusted_load_model(parameters) is None
        assert _estimate(3.0, trusted_load_model(parameters), curve_of(1.0, 0.0)).gap is (
            EstimateGap.DESIGN_LOAD
        )


def test_the_estimate_is_carried_beside_the_suggestion_and_never_applied() -> None:
    """The estimate travels with the suggestion only as information: the suggested value is the
    evidence's, whatever the estimate says — even where the estimate is warmer than the evidence."""
    estimate = _estimate(3.0, HOUSE, curve_of(1.0, 10.0))
    assert estimate.value is not None
    assert estimate.value > 40.0
    context = replace(PLUGIN, estimate=estimate)
    found = suggest([day(0, (band(30, 30, 25), band(34, 30, 5)))], context)
    assert found.value == 32.0
    assert found.estimate == estimate
    good = suggest([day(0, (band(30, 30, 3),))], context)
    assert good.state is SuggestionState.GOOD_ENOUGH
    assert good.estimate == estimate
    assert PowerEstimate().outdoor is None


@pytest.mark.parametrize(
    ("source", "expected"),
    [(Source.ENTERED, 3.0), (Source.SUGGESTED, None), (Source.MEASURED, None), (None, None)],
)
def test_only_the_entered_minimum_power_is_used(
    source: Source | None, expected: float | None
) -> None:
    """The estimate's minimum power is the one the user entered. Negative: one suggested by the
    integration or measured, or none at all, gives none."""
    parameters = ParameterSet()
    if source is not None:
        parameters = parameters.with_estimate(ParameterKey.BOILER_MIN_POWER, Estimate(3.0, source))
    assert entered_min_power(parameters) == expected


# --- the wall thermostat's fallback -------------------------------------------------------------


@pytest.mark.parametrize(
    ("mapped", "value", "warning"),
    [
        (False, None, WallWarning.NOT_MAPPED),
        (False, 20.0, WallWarning.NOT_MAPPED),
        (True, None, WallWarning.UNKNOWN),
        (True, 12.0, WallWarning.LOW),
        (True, 17.9, WallWarning.LOW),
        (True, 18.0, None),
        (True, 20.0, None),
    ],
)
def test_the_wall_thermostat_fallback_is_shown_and_warned(
    mapped: bool, value: float | None, warning: WallWarning | None
) -> None:
    """The temperature the wall thermostat keeps after a hand-back: from the optional signal,
    warned when it is not mapped, unknown or below 18 °C — the WHO's lowest indoor temperature
    in the cold season (2018; the owner's decision of 2026-11-30)."""
    fallback = wall_thermostat_fallback(mapped, value)
    assert fallback.warning is warning
    assert fallback.setpoint == (value if mapped else None)


def test_the_wall_thermostat_issue_waits_30_minutes() -> None:
    """The repair issue once the mapped value has been low or unknown for 30 minutes; low then
    unknown is one stretch; a good value ends it; not mapped never starts one; a clock set back
    does not push it into the future."""
    low = wall_thermostat_fallback(True, 12.0)
    unknown = wall_thermostat_fallback(True, None)
    fine = wall_thermostat_fallback(True, 20.0)
    assert WALL_THERMOSTAT_ISSUE_S == 30 * 60.0  # provisional, K4
    since = wall_warning_since(None, low, 0.0)
    assert since == 0.0
    assert not wall_issue_due(since, WALL_THERMOSTAT_ISSUE_S - 1.0)
    since = wall_warning_since(since, unknown, 600.0)
    assert since == 0.0
    assert wall_issue_due(since, WALL_THERMOSTAT_ISSUE_S)
    assert wall_warning_since(since, fine, 2000.0) is None
    assert wall_warning_since(None, wall_thermostat_fallback(False, None), 0.0) is None
    assert wall_warning_since(5000.0, low, 100.0) == 100.0
    assert not wall_issue_due(None, 1e9)


def test_the_wall_thermostat_issue_counts_from_when_the_warning_began() -> None:
    """Negative: the 30 minutes run from the warning's start — a warning since 1000 s is not
    due a second before 30 minutes later."""
    since = 1000.0
    assert not wall_issue_due(since, since + WALL_THERMOSTAT_ISSUE_S - 1.0)
    assert wall_issue_due(since, since + WALL_THERMOSTAT_ISSUE_S)


# --- I24.1: the suggestion's repair issue, after an analysis --------------------------------


def suggestion(state: SuggestionState, **changes: Any) -> LowestWaterSuggestion:
    found = LowestWaterSuggestion(state)
    if state is SuggestionState.SUGGESTION:
        found = LowestWaterSuggestion(state, value=40.0, reference=38.0)
    return replace(found, **changes)


def test_a_value_suggested_is_shown_whoever_sets_the_water() -> None:
    """Worded for the plugin's option or for the device that sets the water: shown either way,
    under one issue (review of I24, finding 2)."""
    for set_by in WaterSetBy:
        found = suggestion(SuggestionState.SUGGESTION, set_by=set_by)
        assert issue_outcome(found, SuggestionContext()) is IssueOutcome.SHOW


def test_nothing_heating_judges_nothing() -> None:
    """A stand-alone gateway with control off: nothing heats, so no evidence either way — the
    issue is left as it is, not dropped. No raise under the caps is a lasting reason."""
    standalone = SuggestionContext(nothing_heats=True)
    na = suggestion(SuggestionState.NOT_APPLICABLE)
    assert issue_outcome(na, standalone) is IssueOutcome.KEEP
    assert issue_outcome(na, SuggestionContext()) is IssueOutcome.DROP


def test_the_setpoint_source_away_while_control_is_off_judges_nothing() -> None:
    """The control's own read-back is the only setpoint source and counts only while control
    sets the water: with control switched off it is away, and the issue is left as it is. A
    flame or flow not mapped, or no source at all in the settings, is a lasting reason."""
    away = suggestion(SuggestionState.INACTIVE, missing=(Signal.CH_SETPOINT.value,))
    assert issue_outcome(away, SuggestionContext(), source_away=True) is IssueOutcome.KEEP
    assert issue_outcome(away, SuggestionContext()) is IssueOutcome.DROP
    flow = suggestion(
        SuggestionState.INACTIVE, missing=(Signal.FLOW.value, Signal.CH_SETPOINT.value)
    )
    assert issue_outcome(flow, SuggestionContext(), source_away=True) is IssueOutcome.DROP


def test_the_evidence_judging_it_gone_drops_it() -> None:
    """Enough burns, not mostly short; too few burns; every band mostly short (no value to
    propose); a suggestion without its value (mixed up): dropped."""
    for state in (
        SuggestionState.GOOD_ENOUGH,
        SuggestionState.NO_DATA,
        SuggestionState.SHORT_EVERYWHERE,
        SuggestionState.UNDECIDED,
    ):
        assert issue_outcome(suggestion(state), SuggestionContext()) is IssueOutcome.DROP
    broken = suggestion(SuggestionState.SUGGESTION, value=None)
    assert issue_outcome(broken, SuggestionContext()) is IssueOutcome.DROP
