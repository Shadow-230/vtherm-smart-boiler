"""Each burner break by its cause, counted by outdoor band (I20.2, the owner's decision 2 of
2026-12-06): a rest (I20.1's stop), the boiler cycling under a standing call — split by the
rooms at the flame-off: a room short, or the rooms at their setpoint —, a short gap in the call,
hot water, a restart, or unknown — and "mild days" said only where the boiler's own breaks above
the crossover lead."""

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
from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.metrics import CycleStats, Share
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stops import (
    BELOW_K,
    REST_MIN_S,
    HistoryCall,
    history_call,
)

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


def room(
    zone_id: str,
    temperature: float | None,
    target: float = 21.0,
    heating: bool | None = True,
    valve: float | None = None,
) -> ZoneSeries:
    """A room as VT showed it all along: ``None`` — that value never read."""

    def kept(value: object) -> Series:
        return Series() if value is None else series((START, value))

    return ZoneSeries(
        zone_id,
        temperature=kept(temperature),
        target=kept(target),
        heating_enabled=kept(heating),
        valve_open=kept(valve),
    )


AT_SETPOINT = (room("a", 21.0), room("b", 20.8))  # b 0.2 K below: not short
SHORT = (room("a", 21.0), room("b", 19.5))  # b 1.5 K below: short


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


def bands_of(
    week: tuple[Series[bool], Series[bool], Series[float]],
    rooms: tuple[ZoneSeries, ...] = AT_SETPOINT,
) -> BreakBands:
    flame, call, outdoor = week
    found = classify_breaks(flame, burns_of(flame), asked(call), outdoor, START, END, rooms=rooms)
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
    assert (cold.rest, cold.cycling_at_setpoint, cold.short_gap, cold.hot_water) == (27, 0, 0, 0)
    assert cold.cycling_rooms_short == 0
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
    """The boiler going out under a standing call at 10 °C, above the crossover, the rooms at
    their setpoint: the mild days lead — the load reason says so, information with long rounds,
    a problem with fast ones."""
    bands = bands_of(autumn_week())
    mild = row(bands, 10)
    assert (mild.rest, mild.cycling_at_setpoint, mild.short_gap) == (0, 7 * 48 - 1, 0)
    assert (mild.cycling_rooms_short, bands.cycling_rooms_short) == (0, 0)
    assert (bands.cycling_above, bands.cycling_below, bands.lead) == (7 * 48 - 1, 0, Lead.MILD_DAYS)
    calm = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert load_reason(calm).code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER
    fast = assess(10 * DAY, FAST, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert load_reason(fast).code is ReasonCode.LOAD_BELOW_MIN_FAST_CYCLES
    assert load_reason(fast).kind is ReasonKind.PROBLEM


def test_cycling_under_a_call_below_the_crossover_is_the_water() -> None:
    """The boiler going out under a call at 0 °C, below the crossover — it could come down to
    the house's need — the rooms at their setpoint: the water is warmer than the rooms need.
    Counted apart from the rests; information with long rounds, a problem with fast ones."""
    flame, call, _ = autumn_week()
    bands = bands_of((flame, call, series((START, 0.0))))
    assert (bands.cycling_above, bands.cycling_below) == (0, 7 * 48 - 1)
    assert (bands.cycling_rooms_short, bands.lead) == (0, Lead.WARM_WATER)
    assert row(bands, 0).rest == 0
    calm = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert (load_reason(calm).code, load_reason(calm).kind) == (
        ReasonCode.LOAD_BELOW_MIN_WARM_WATER,
        ReasonKind.INFO,
    )
    fast = assess(10 * DAY, FAST, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
    assert load_reason(fast).kind is ReasonKind.PROBLEM
    assert fast.diagnosis is Diagnosis.WORTH_A_LOOK


def test_cycling_with_a_room_short_is_the_water_too_cold() -> None:
    """The boiler going out under a standing call while a heating room is short: the water too
    cold for the boiler to run without breaks — at this water temperature the radiators cannot
    take its minimum output (DESNZ HEM-VAL-05 2023 p.4: cycling when the demand is below the
    minimum output; EN 442's power law: the output falls with the water's excess temperature).
    Below the crossover and above it: counted apart, the cold water leads, and the load reason
    says so — never "water warmer than the rooms take", never "mild days". Information with long
    rounds, a problem with fast ones."""
    flame, call, _ = autumn_week()
    for outdoor, band in ((0.0, 0), (10.0, 10)):
        bands = bands_of((flame, call, series((START, outdoor))), SHORT)
        counted = row(bands, band)
        assert (counted.cycling_rooms_short, counted.cycling_at_setpoint) == (7 * 48 - 1, 0)
        assert (bands.cycling_above, bands.cycling_below) == (0, 0)
        assert (bands.cycling_rooms_short, bands.lead) == (7 * 48 - 1, Lead.COLD_WATER)
        calm = assess(10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
        assert (load_reason(calm).code, load_reason(calm).kind) == (
            ReasonCode.LOAD_BELOW_MIN_COLD_WATER,
            ReasonKind.INFO,
        )
        codes = {r.code for r in calm.reasons}
        assert ReasonCode.LOAD_BELOW_MIN_WARM_WATER not in codes
        assert ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER not in codes
        fast = assess(10 * DAY, FAST, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=bands)
        assert (load_reason(fast).code, load_reason(fast).kind) == (
            ReasonCode.LOAD_BELOW_MIN_COLD_WATER,
            ReasonKind.PROBLEM,
        )
    # As the history keeps the rooms.
    history = History(
        signals={Signal.FLAME: flame, Signal.OUTDOOR: series((START, 0.0))},
        zones={zone.zone_id: zone for zone in SHORT},
        vt_called=call,
    )
    kept = look_at_breaks(history, burns_of(flame), START, END, REST_MIN_S, CROSSOVER)
    assert kept is not None
    assert (kept.cycling_rooms_short, kept.lead) == (7 * 48 - 1, Lead.COLD_WATER)


def test_a_room_short_by_its_deficit_or_its_full_demand() -> None:
    """The rooms at the flame-off, by ``core.stops``'s calling test: one heating room
    ``BELOW_K`` or more below its target, or at VT's full demand, makes the break "rooms short",
    whatever the others; a room not heating, however cold, is not short; every room known and
    none short: "rooms at their setpoint"."""
    flame = series((0, True), (H, False), (H + 10 * MIN, True))
    call = asked(series((0, True)))

    def one(*rooms: ZoneSeries) -> list[BreakCause]:
        return causes(flame, call, rooms=rooms)

    short, met = [BreakCause.CYCLING_ROOMS_SHORT], [BreakCause.CYCLING_AT_SETPOINT]
    assert one(room("a", 21.0 - BELOW_K)) == short
    assert one(room("a", 20.8, valve=1.0)) == short  # at full demand
    assert one(room("a", 20.8, valve=0.5)) == met
    assert one(room("a", 15.0, heating=False), room("b", 21.0)) == met
    assert one(room("a", 19.0), room("b", None)) == short  # one short is enough


def test_rooms_not_known_at_the_flame_off_are_not_judged() -> None:
    """Negative: the boiler out under a call, no room short, but a room not known at the
    flame-off — its mode unknown, its temperature unknown and not at full demand, its first
    reading later — or no room kept at all: the rooms are unknown. The break is counted as not
    told (``unknown``, the table's "not told"), never as the water too warm or too cold, and
    takes no part in what leads."""
    flame = series((0, True), (H, False), (H + 10 * MIN, True))
    call = asked(series((0, True)))

    def one(*rooms: ZoneSeries) -> list[BreakCause]:
        return causes(flame, call, rooms=rooms)

    unknown = [BreakCause.UNKNOWN]
    assert one() == unknown  # no room kept
    assert one(room("a", 21.0), room("b", 21.0, heating=None)) == unknown
    assert one(room("a", 21.0), room("b", None)) == unknown
    later = ZoneSeries(
        "b",
        temperature=series((2 * H, 19.0)),
        target=series((2 * H, 21.0)),
        heating_enabled=series((2 * H, True)),
    )
    assert one(room("a", 21.0), later) == unknown
    week, call_week, _ = autumn_week()
    bands = bands_of((week, call_week, series((START, 0.0))), (room("a", 21.0, heating=None),))
    assert row(bands, 0).unknown == 7 * 48 - 1
    assert (bands.cycling_below, bands.cycling_rooms_short, bands.lead) == (0, 0, None)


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
    found = classify_breaks(
        flame, burns_of(flame), asked(call), outdoor, START, END, rooms=AT_SETPOINT
    )
    assert [b.cause for b in found] == [BreakCause.REST, BreakCause.CYCLING_AT_SETPOINT]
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
    down = ((6 * H, 6.05 * H),)
    found = causes(flame, asked(call), hot=(0.0, 3.1 * H), dhw=dhw, down=down, rooms=AT_SETPOINT)
    assert found == [
        BreakCause.HOT_WATER,  # the burn before heated hot water
        BreakCause.HOT_WATER,  # the hot-water signal on as the flame went out
        BreakCause.CYCLING_AT_SETPOINT,  # a heating burn ending under the call
        BreakCause.REST,  # hot water, then nothing asked for an hour
        BreakCause.RESTART,
    ]


def test_the_stop_an_interface_restart_made_is_that_restart() -> None:
    """I22.19: the gateway restarting under a standing call — the flame out as its indicator
    showed the restart, back once control's commands went out again — is the interface's
    restart, not the boiler cycling. The flame out up to 5 min before the restart shown (the
    device going down, starting and coming back) or 1 min after it (reported late) counts; out
    earlier or later, the break keeps its own cause. Home Assistant's own restart comes first;
    the stop counts whatever the flame did meanwhile (the device's flame unknown while it
    started)."""
    flame = series((0, True), (H, False), (H + 2 * MIN, True), (2 * H, False))
    flame.append(2 * H + 5 * MIN, True)
    always = asked(series((0, True)))
    rose = (H + 28.0,)
    found = causes(flame, always, restarts=rose, rooms=AT_SETPOINT)
    assert found == [BreakCause.INTERFACE_RESTART, BreakCause.CYCLING_AT_SETPOINT]
    assert causes(flame, always, rooms=AT_SETPOINT)[0] is BreakCause.CYCLING_AT_SETPOINT
    early = (H + 5 * MIN,)  # the flame out 5 min before it
    assert causes(flame, always, restarts=early, rooms=AT_SETPOINT)[0] is (
        BreakCause.INTERFACE_RESTART
    )
    too_early = (H + 5 * MIN + 1,)
    assert causes(flame, always, restarts=too_early, rooms=AT_SETPOINT)[0] is (
        BreakCause.CYCLING_AT_SETPOINT
    )
    late = (H - MIN,)  # the flame reported out a minute after it
    assert causes(flame, always, restarts=late, rooms=AT_SETPOINT)[0] is (
        BreakCause.INTERFACE_RESTART
    )
    too_late = (H - MIN - 1,)
    assert causes(flame, always, restarts=too_late, rooms=AT_SETPOINT)[0] is (
        BreakCause.CYCLING_AT_SETPOINT
    )
    down = ((H + MIN, H + 1.5 * MIN),)  # Home Assistant down meanwhile: its restart first
    both = causes(flame, always, restarts=rose, down=down, rooms=AT_SETPOINT)
    assert both[0] is BreakCause.RESTART
    blind = series((0, True), (H, None), (H + MIN, False), (H + 2 * MIN, True))
    assert causes(blind, always, restarts=rose)[0] is BreakCause.INTERFACE_RESTART


def test_a_restart_with_no_burn_to_stop_counts_nothing() -> None:
    """The interface restarting while the boiler rests: the rest stays a rest — the restart
    made no stop. Restarts not known (none, or not a number): each break keeps its cause."""
    flame = series((0, True), (H, False), (2 * H, True))
    call = series((0, True), (H, False), (2 * H, True))
    assert causes(flame, asked(call), restarts=(1.5 * H,)) == [BreakCause.REST]
    assert causes(flame, asked(call), restarts=(math.nan,)) == [BreakCause.REST]
    assert causes(flame, asked(call), restarts=()) == [BreakCause.REST]


def test_the_history_gives_the_interface_restarts() -> None:
    """From the history kept: the restarts control's indicator showed."""
    flame = series((0, True), (H, False), (H + 2 * MIN, True), (2 * H, False))
    history = History(
        signals={Signal.FLAME: flame, Signal.OUTDOOR: series((0, 2.0))},
        vt_called=series((0, True)),
        interface_restarts=(H + 30.0,),
    )
    found = look_at_breaks(history, burns_of(flame), START, END, REST_MIN_S, CROSSOVER)
    assert found is not None
    assert row(found, 0).interface_restart == 1
    assert row(found, 0).total == 1
    assert found.lead is None  # a restart takes no part in what leads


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
    always = asked(series((0, True)))
    found = classify_breaks(flame, burns_of(flame), always, outdoor, START, END, rooms=AT_SETPOINT)
    assert [b.outdoor for b in found] == [-3.0, None, None, 12.0]
    bands = break_bands(found, flame, outdoor, START, END, CROSSOVER)
    assert [b.band for b in bands.bands] == [-5, 0, 10, None]
    assert row(bands, None).cycling_at_setpoint == 2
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
    assert (shown["cycling_above"], shown["cycling_below"], shown["cycling_rooms_short"]) == (
        0,
        0,
        0,
    )
    assert shown["span_h"] == pytest.approx(8 * 24.0)
    assert shown["crossover"] == CROSSOVER
    assert shown["bands"][0] == {
        "low": -10,
        "high": -5,
        "burn_h": 140.0,
        "rest": 27,
        "cycling_rooms_short": 0,
        "cycling_at_setpoint": 0,
        "short_gap": 0,
        "hot_water": 0,
        "restart": 0,
        "interface_restart": 0,
        "unknown": 0,
        "crossover": False,
    }
    assert shown["bands"][1]["crossover"] is True
    unknown = BandBreaks(None, burn_s=1800.0, unknown=2).to_dict()
    assert (unknown["low"], unknown["high"], unknown["burn_h"]) == (None, None, 0.5)


# --- W33: the outdoor cut-off's spans leave "heat asked of the boiler" (W33-D14) ---------------
# ``History.outdoor_cutoff`` is the plan's series: True while the cut-off held heating off.


def _cutoff_house(cutoff: Series | None, *, calling: bool = True) -> History:
    """VT calling all along, the flame on 0–1 h and 9–10 h, off between; the rooms at their
    setpoint; the cut-off as given."""
    history = History()
    history.signals[Signal.FLAME] = series((0.0, True), (H, False), (9 * H, True), (10 * H, False))
    history.vt_called = series((START, calling))
    history.zones = {z.zone_id: z for z in AT_SETPOINT}
    if cutoff is not None:
        history.outdoor_cutoff = cutoff
    return history


def _the_break(history: History) -> BreakCause:
    flame = history.signals[Signal.FLAME]
    found = classify_breaks(
        flame,
        burns_of(flame),
        history_call(history),
        series((START, 0.0)),
        START,
        END,
        rooms=tuple(history.zones.values()),
    )
    assert len(found) == 1
    return found[0].cause


def test_a_flame_off_while_the_cutoff_held_is_not_the_boiler_cycling() -> None:
    """VT calling, the rooms at their setpoint, the flame off 8 h: with no cut-off the boiler was
    cycling under a standing call; while the cut-off held, nothing asked it — a rest."""
    assert _the_break(_cutoff_house(None)) is BreakCause.CYCLING_AT_SETPOINT
    held = _the_break(_cutoff_house(series((START, False), (H, True), (9 * H, False))))
    assert held is BreakCause.REST


def test_a_cutoff_holding_while_vt_does_not_call_is_a_rest_as_before() -> None:
    cutoff = series((START, False), (H, True), (9 * H, False))
    assert _the_break(_cutoff_house(None, calling=False)) is BreakCause.REST
    assert _the_break(_cutoff_house(cutoff, calling=False)) is BreakCause.REST


@pytest.mark.parametrize(
    "cutoff",
    [series((START, None)), series((END + H, True)), Series(), series((START, False))],
    ids=["unknown", "future", "empty", "never_held"],
)
def test_a_cutoff_series_that_tells_nothing_leaves_the_breaks_as_before(cutoff: Series) -> None:
    """Negative: unknown, future-dated, empty or never holding — the cause is today's."""
    assert _the_break(_cutoff_house(cutoff)) is BreakCause.CYCLING_AT_SETPOINT
