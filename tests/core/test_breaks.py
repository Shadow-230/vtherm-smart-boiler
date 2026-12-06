"""Each burner break by its cause, counted by outdoor band (I20.2, the owner's decision 2 of
2026-12-06): a rest (I20.1's stop), the boiler cycling under a standing call, a short gap in the
call, hot water, a restart, or unknown — and "mild days" said only where the boiler's own breaks
above the crossover lead."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.breaks import (
    BandBreaks,
    BreakBands,
    BreakCause,
    Lead,
    break_bands,
    classify_breaks,
    look_at_breaks,
)
from custom_components.vtherm_smart_boiler.core.cycles import (
    BurnKind,
    ClassifiedBurn,
    find_burns,
)
from custom_components.vtherm_smart_boiler.core.diagnosis import (
    Diagnosis,
    ReasonCode,
    ReasonKind,
    assess,
)
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.metrics import CycleStats, Share
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stops import REST_MIN_S, HistoryCall

H = 3600.0
MIN = 60.0
DAY = 24 * H
START, END = 0.0, 8 * DAY
CROSSOVER = 4.2  # above it the house needs less than the boiler's lowest output


def series(*samples: tuple[float, object]) -> Series:
    return Series(list(samples))


def burns_of(flame: Series[bool], hot: tuple[float, ...] = ()) -> list[ClassifiedBurn]:
    """The flame's burns, heating ones but those starting at ``hot``: hot water."""
    return [
        ClassifiedBurn(b, BurnKind.DHW if b.start in hot else BurnKind.CH, 1.0)
        for b in find_burns(flame, START, END)
    ]


def asked(vt_called: Series[bool]) -> HistoryCall:
    """The call as VT's helper gives it."""
    return HistoryCall(vt_called, Series(), ())


def causes(flame: Series[bool], call: HistoryCall | None, **kwargs: object) -> list[BreakCause]:
    outdoor = kwargs.pop("outdoor", series((START, 0.0)))
    found = classify_breaks(
        flame, burns_of(flame, kwargs.pop("hot", ())), call, outdoor, START, END, **kwargs
    )
    return [b.cause for b in found]


def frosty_week() -> tuple[Series[bool], Series[bool], Series[float]]:
    """Seven days at −8 °C: four rounds a day, the call and the flame on 5 h, then both off 1 h
    — the rooms warm, the boiler resting."""
    flame, call = [], []
    for k in range(7 * 4):
        t = k * 6 * H
        flame += [(t, True), (t + 5 * H, False)]
        call += [(t, True), (t + 5 * H, False)]
    return Series(flame), Series(call), series((START, -8.0))


def autumn_week() -> tuple[Series[bool], Series[bool], Series[float]]:
    """Seven days at 10 °C, above the crossover: the call stands all along, the boiler at its
    lowest output burns 20 min and goes out 10 min on its own."""
    flame = []
    for k in range(7 * 48):
        t = k * 30 * MIN
        flame += [(t, True), (t + 20 * MIN, False)]
    return Series(flame), series((START, True)), series((START, 10.0))


def bands_of(week: tuple[Series[bool], Series[bool], Series[float]]) -> BreakBands:
    flame, call, outdoor = week
    found = classify_breaks(flame, burns_of(flame), asked(call), outdoor, START, END)
    return break_bands(found, flame, outdoor, START, END, CROSSOVER)


def row(bands: BreakBands, band: int | None) -> BandBreaks:
    return next(b for b in bands.bands if b.band == band)


CALM = CycleStats(10 * DAY, 240, 240, 240 * 1200.0, None, None, None, 0)  # 1 start an hour
FAST = CycleStats(10 * DAY, 840, 840, 840 * 300.0, None, None, None, 0)  # 3.5 an hour
OFTEN = Share(0.6, 30 * DAY)  # the load below the lowest output 60 % of the season


def load_reason(result):
    return next(r for r in result.reasons if r.code.value.startswith("load_"))


def test_a_frosty_week_rests_in_the_cold_bands_and_gives_no_mild_days() -> None:
    """The plan's proof: a frosty week's breaks are the boiler resting, in the −10 °C band; the
    rooms' control leads, so the load reason — over the season kept, 60 % below the minimum —
    does not say "mild days" but names the rooms' control."""
    bands = bands_of(frosty_week())
    cold = row(bands, -10)
    assert (cold.rest, cold.cycling, cold.short_gap, cold.hot_water) == (27, 0, 0, 0)
    assert cold.burn_s == pytest.approx(28 * 5 * H)
    assert bands.lead is Lead.ROOMS
    assert (row(bands, 0).crossover, cold.crossover) == (True, False)  # the crossover's, empty
    result = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    load = load_reason(result)
    assert load.code is ReasonCode.LOAD_BELOW_MIN_ROOM_CONTROL
    assert load.kind is ReasonKind.INFO
    assert ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER not in {r.code for r in result.reasons}
    # Fast cycles do not make the rooms' control the load's problem: the starts say it.
    fast = assess(10 * DAY, FAST, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert load_reason(fast).code is ReasonCode.LOAD_BELOW_MIN_ROOM_CONTROL
    assert load_reason(fast).kind is ReasonKind.INFO


def test_an_autumn_week_above_the_crossover_gives_mild_days() -> None:
    """The boiler going out under a standing call at 10 °C, above the crossover: the mild days
    lead — the load reason says so, information with long rounds, a problem with fast ones."""
    bands = bands_of(autumn_week())
    mild = row(bands, 10)
    assert (mild.rest, mild.cycling, mild.short_gap) == (0, 7 * 48 - 1, 0)
    assert (bands.cycling_above, bands.cycling_below, bands.lead) == (7 * 48 - 1, 0, Lead.MILD_DAYS)
    calm = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert load_reason(calm).code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER
    fast = assess(10 * DAY, FAST, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert load_reason(fast).code is ReasonCode.LOAD_BELOW_MIN_FAST_CYCLES
    assert load_reason(fast).kind is ReasonKind.PROBLEM


def test_cycling_under_a_call_below_the_crossover_is_the_water() -> None:
    """The boiler going out under a call at 0 °C, below the crossover — it could come down to
    the house's need: the water is warmer than the rooms take. Counted apart from the rests;
    information with long rounds, a problem with fast ones."""
    flame, call, _ = autumn_week()
    bands = bands_of((flame, call, series((START, 0.0))))
    assert (bands.cycling_above, bands.cycling_below, bands.lead) == (0, 7 * 48 - 1, Lead.WATER)
    assert row(bands, 0).rest == 0
    calm = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert (load_reason(calm).code, load_reason(calm).kind) == (
        ReasonCode.LOAD_BELOW_MIN_WARM_WATER,
        ReasonKind.INFO,
    )
    fast = assess(10 * DAY, FAST, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert load_reason(fast).kind is ReasonKind.PROBLEM
    assert fast.diagnosis is Diagnosis.WORTH_A_LOOK


def test_a_large_boiler_and_the_seasons_figures_do_not_wait_for_the_breaks() -> None:
    """A boiler too large for mild days is its size, whatever the week; rarely below is fine.
    Without the breaks looked at (``None``) the load reason is as before."""
    bands = bands_of(frosty_week())
    large = assess(
        10 * DAY, CALM, Share(0.9, DAY), OFTEN, min_to_design=0.6, crossover=CROSSOVER, breaks=bands
    )
    assert load_reason(large).code is ReasonCode.LOAD_BELOW_MIN_LARGE_BOILER
    rarely = assess(10 * DAY, CALM, Share(0.9, DAY), Share(0.05, DAY), breaks=bands)
    assert load_reason(rarely).code is ReasonCode.LOAD_RARELY_BELOW_MIN_POWER
    before = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER)
    assert load_reason(before).code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER


def test_no_cause_leading_names_none() -> None:
    """Breaks with no cause leading — none told, or a tie — name no cause: no "mild days"."""
    empty = break_bands((), Series(), Series(), START, END, CROSSOVER)
    assert ([b.band for b in empty.bands], empty.lead) == ([0], None)  # the crossover's band
    result = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=empty)
    assert load_reason(result).code is ReasonCode.LOAD_BELOW_MIN_CAUSE_UNKNOWN
    assert load_reason(result).kind is ReasonKind.INFO
    # One rest at −8 °C, one cycling break at 10 °C: a tie.
    flame = series((0, True), (H, False), (2 * H, True), (3 * H, False), (3.2 * H, True))
    call = series((0, True), (H, False), (2 * H, True))
    outdoor = series((0, -8.0), (2 * H, 10.0))
    found = classify_breaks(flame, burns_of(flame), asked(call), outdoor, START, END)
    assert [b.cause for b in found] == [BreakCause.REST, BreakCause.CYCLING]
    assert break_bands(found, flame, outdoor, START, END, CROSSOVER).lead is None


def test_a_short_gap_in_the_call_is_not_a_rest() -> None:
    """The call off 4 min, the flame off 5 min: room-control cycling within one period (BRE 2017
    p.15) — a short gap; off 15 min: a rest. A longer rest period (VT's 15-min cycle) makes the
    15 min a short gap too."""
    flame = series((0, True), (H, False), (H + 5 * MIN, True), (2 * H, False), (2.25 * H, True))
    call = series((0, True), (H, False), (H + 4 * MIN, True), (2 * H, False), (2.25 * H, True))
    assert causes(flame, asked(call)) == [BreakCause.SHORT_GAP, BreakCause.REST]
    longer = causes(flame, asked(call), rest_s=16 * MIN)
    assert longer == [BreakCause.SHORT_GAP, BreakCause.SHORT_GAP]
    assert REST_MIN_S == 10 * MIN


def test_hot_water_and_restarts_are_counted_apart() -> None:
    """A burn that heated hot water ending under a standing call: hot water, never the boiler
    cycling — also a heating burn with the hot-water signal on as it ended; a hot-water burn
    followed by a rest is a rest (the boiler rested, as I20.1 counts it). A break across the
    plugin's downtime: a restart, whatever the call."""
    flame = series(
        (0, True), (H, False), (H + 5 * MIN, True), (2 * H, False), (2.2 * H, True), (3 * H, False)
    )
    flame.append(3.1 * H, True)
    flame.append(4 * H, False)
    flame.append(5 * H, True)
    flame.append(6 * H, False)
    flame.append(6.1 * H, True)
    call = series((0, True), (4 * H, False), (5 * H, True))
    dhw = series((0, False), (1.9 * H, True), (2 * H, False))
    found = causes(flame, asked(call), hot=(0.0, 3.1 * H), dhw=dhw, down=((6 * H, 6.05 * H),))
    assert found == [
        BreakCause.HOT_WATER,  # the burn before heated hot water
        BreakCause.HOT_WATER,  # the hot-water signal on as the flame went out
        BreakCause.CYCLING,  # a heating burn ending under the call
        BreakCause.REST,  # hot water, then nothing asked for an hour
        BreakCause.RESTART,
    ]


def test_an_unknown_call_or_flame_gives_unknown() -> None:
    """The call not kept, unknown at the flame-off, or unknown long enough to hide a rest; the
    flame unknown within the break (whether it came on meanwhile is not known): unknown. Hot
    water is still told without the call."""
    flame = series((0, True), (H, False), (H + 5 * MIN, True))
    assert causes(flame, None) == [BreakCause.UNKNOWN]
    assert causes(flame, None, hot=(0.0,)) == [BreakCause.HOT_WATER]
    unknown_then = series((0, True), (H, None), (H + 2 * MIN, True))
    assert causes(flame, asked(unknown_then)) == [BreakCause.UNKNOWN]
    long_flame = series((0, True), (H, False), (H + 30 * MIN, True))
    hidden = series((0, True), (H + 5 * MIN, None), (H + 25 * MIN, True))
    assert causes(long_flame, asked(hidden)) == [BreakCause.UNKNOWN]
    blind = series((0, True), (H, False), (H + 2 * MIN, None), (H + 4 * MIN, False))
    blind.append(H + 5 * MIN, True)
    assert causes(blind, asked(series((0, True)))) == [BreakCause.UNKNOWN]


def test_the_outdoor_reading_at_the_break_or_none() -> None:
    """Each break counted in the band of the outdoor at its flame-off; no reading, not a number
    or out of the sensor's range (−60 to 60 °C): the row of no outdoor, last."""
    flame = series((0, True), (H, False), (H + 5 * MIN, True), (2 * H, False), (2.1 * H, True))
    flame.append(3 * H, False)
    flame.append(3.1 * H, True)
    flame.append(4 * H, False)
    flame.append(4.1 * H, True)
    outdoor = series((0.5 * H, -3.0), (1.5 * H, math.nan), (2.5 * H, 100.0), (3.5 * H, 12.0))
    found = classify_breaks(flame, burns_of(flame), asked(series((0, True))), outdoor, START, END)
    assert [b.outdoor for b in found] == [-3.0, None, None, 12.0]
    bands = break_bands(found, flame, outdoor, START, END, CROSSOVER)
    assert [b.band for b in bands.bands] == [-5, 0, 10, None]
    assert row(bands, None).cycling == 2
    assert row(bands, None).burn_s == pytest.approx(0.5 * H + 0.9 * H + 0.9 * H)  # none, NaN, 100
    nothing = series()
    none = classify_breaks(flame, burns_of(flame), asked(series((0, True))), nothing, START, END)
    assert all(b.outdoor is None for b in none)


def test_the_burning_hours_follow_the_outdoor_through_a_burn() -> None:
    """The flame's time on is counted at each moment's outdoor band (Landry et al. 2016, Table
    4: on-time by outdoor bin): a 2-hour burn across −3 to 2 °C, an hour in each band."""
    flame = series((0, True), (2 * H, False), (3 * H, True), (3.5 * H, False))
    outdoor = series((0, -3.0), (H, 2.0))
    found = classify_breaks(flame, burns_of(flame), None, outdoor, START, END)
    bands = break_bands(found, flame, outdoor, START, END, None)
    assert row(bands, -5).burn_s == pytest.approx(H)
    assert row(bands, 0).burn_s == pytest.approx(1.5 * H)
    assert row(bands, 0).unknown == 1  # the call not kept; 2 °C as the flame went out
    assert not any(b.crossover for b in bands.bands)


def test_without_a_flame_or_history_nothing_is_counted() -> None:
    """No flame mapped: nothing looked at; an empty history: no break; a flame that never
    went out: no break."""
    assert look_at_breaks(History(), [], START, END, REST_MIN_S, CROSSOVER) is None
    empty = History(signals={Signal.FLAME: Series()})
    found = look_at_breaks(empty, [], START, END, REST_MIN_S, CROSSOVER)
    assert found is not None
    assert (found.bands[0].band, found.lead) == (0, None)  # the crossover's band only
    assert all(b.burn_s == 0 and b.total == 0 for b in found.bands)
    burning = series((0, True))
    assert classify_breaks(burning, burns_of(burning), None, Series(), START, END) == ()


def test_the_history_gives_the_call_the_outdoor_and_hot_water() -> None:
    """From the history kept: VT's call, the outdoor (the boiler's sensor, else the weather),
    the hot-water signal; the breaks' span from the flame's first reading."""
    flame, call, outdoor = frosty_week()
    history = History(signals={Signal.FLAME: flame, Signal.OUTDOOR: outdoor}, vt_called=call)
    found = look_at_breaks(history, burns_of(flame), START, END, REST_MIN_S, CROSSOVER)
    assert found is not None
    assert row(found, -10).rest == 27
    assert found.span_s == pytest.approx(END - START)
    later = look_at_breaks(
        replace(history, signals={Signal.FLAME: series((DAY, False))}), [], START, END, 600, None
    )
    assert later is not None
    assert later.span_s == pytest.approx(END - DAY)


def test_the_table_as_kept() -> None:
    """The breaks as the sensor and the diagnostics keep them: each band's ends in °C, its
    burning hours and its counts, the crossover's band marked; the lead and the span."""
    shown = bands_of(frosty_week()).to_dict()
    assert shown["lead"] == "rooms"
    assert shown["span_h"] == pytest.approx(8 * 24.0)
    assert shown["crossover"] == CROSSOVER
    assert shown["bands"][0] == {
        "low": -10,
        "high": -5,
        "burn_h": 140.0,
        "rest": 27,
        "cycling": 0,
        "short_gap": 0,
        "hot_water": 0,
        "restart": 0,
        "unknown": 0,
        "crossover": False,
    }
    assert shown["bands"][1]["crossover"] is True
    unknown = BandBreaks(None, burn_s=1800.0, unknown=2).to_dict()
    assert (unknown["low"], unknown["high"], unknown["burn_h"]) == (None, None, 0.5)
