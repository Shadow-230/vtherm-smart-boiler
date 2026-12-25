"""W53 (plan-w34-measured-values.md, "The evidence by water bands"): a day's heating burns counted
by the water they were asked for, in 2 K bands of the setpoint at their start.

Which burns count stays as it was for the minimum flow temperature's evidence — complete, heating,
heat called throughout, no hot water, ended on temperature, a calling room's valve at least half
open, and whose water it was (W32). New is where a burn goes: its band, with the burns counted and
those short, in two lists (the main curve's, and the hours another device held the boiler).

Written from the plan and the contract (``count_water_bands``, ``WaterBand``, ``WaterBands``,
``DaySummary.water_bands``), not from the code.
"""

from __future__ import annotations

import copy
import json
import math
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.daily import (
    DaySummary,
    impossible,
    summarize_day,
    with_water_bands,
)
from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions
from custom_components.vtherm_smart_boiler.core.parameters import ParameterSet
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.water_bands import (
    BAND_HIGH,
    BAND_LOW,
    BAND_WIDTH,
    WaterBand,
    WaterBands,
    count_water_bands,
)
from custom_components.vtherm_smart_boiler.core.water_source import ONE_WATER, HouseWaters

DAY = 86400.0
HOUR = 3600.0
NOW = 100 * DAY
START = NOW - 6 * DAY
OPTIONS = MonitorOptions(has_dhw=False)  # declared without hot water: every burn heats
ZONE = "climate.a"
OTHER = "climate.b"
WINDOW_START = START - HOUR  # one local day around the plant's burns
WINDOW_END = WINDOW_START + DAY


@dataclass
class Plant:
    """A boiler's burns as the history records them: the flame, the flow, the setpoint in force,
    one VT zone calling with its valve, hot water — from ``begin`` on."""

    begin: float = START
    t: float = 0.0
    flame: Series[bool] = field(default_factory=Series)
    flow: Series[float] = field(default_factory=Series)
    setpoint: Series[float] = field(default_factory=Series)
    calling: Series[bool] = field(default_factory=Series)
    valve: Series[float] = field(default_factory=Series)
    dhw: Series[bool] = field(default_factory=Series)

    def __post_init__(self) -> None:
        self.flame.append(self.begin, False)
        self.flow.append(self.begin, 15.0)
        self.calling.append(self.begin, True)
        self.dhw.append(self.begin, False)
        self.t = self.begin + 600.0

    def burn(
        self,
        minutes: float,
        *,
        setpoint: float = 20.0,
        end_flow: float | None = None,
        demand_ends: bool = False,
        calling: bool | None = True,
        dhw: bool = False,
        valve: float | None = 1.0,
        pause_min: float = 10.0,
        midway: bool | str | None = "calling",
    ) -> None:
        """One heating burn; by default it ends because the water reached its setpoint while
        the zone still calls, its valve fully open. ``midway``: what the zone shows for a minute
        in the middle of the burn (by default, still calling)."""
        start = self.t
        end = start + minutes * 60.0
        self.setpoint.append(start - 1.0, setpoint)
        self.calling.append(start - 1.0, calling)
        self.valve.append(start - 1.0, valve)
        self.flame.append(start, True)
        self.flow.append(start + 1.0, setpoint - 8.0)
        if midway != "calling":
            self.calling.append(start + 30.0, midway if isinstance(midway, bool) else None)
            self.calling.append(start + 90.0, calling)
        if dhw:
            self.dhw.append(start + 5.0, True)
        self.flow.append(end - 5.0, setpoint + 0.5 if end_flow is None else end_flow)
        if demand_ends:
            self.calling.append(end, False)
        self.flame.append(end, False)
        if dhw:
            self.dhw.append(end + 5.0, False)
        self.flow.append(end + 60.0, setpoint - 8.0)
        self.t = end + pause_min * 60.0

    def burns(self, count: int, minutes: float, **kw: Any) -> None:
        for _ in range(count):
            self.burn(minutes, **kw)

    def history(
        self,
        *,
        flame: bool = True,
        flow: bool = True,
        setpoint: bool = True,
        read_back: bool = False,
        valve: bool = True,
    ) -> History:
        signals: dict[Signal, Series] = {Signal.DHW_ACTIVE: self.dhw}
        if flame:
            signals[Signal.FLAME] = self.flame
        if flow:
            signals[Signal.FLOW] = self.flow
        if setpoint and not read_back:
            signals[Signal.CH_SETPOINT] = self.setpoint
        zone = ZoneSeries(ZONE, calling=self.calling)
        if valve:
            zone.valve_open = self.valve
        history = History(signals=signals, zones={ZONE: zone})
        if read_back:
            history.setpoint_read_back = self.setpoint
        return history


def count(
    plant: Plant,
    *,
    waters: HouseWaters = ONE_WATER,
    options: MonitorOptions = OPTIONS,
    start: float = WINDOW_START,
    end: float = WINDOW_END,
    known_until: float | None = None,
    **history: bool,
) -> WaterBands | None:
    return count_water_bands(
        plant.history(**history), ParameterSet(), start, end, options, waters, known_until
    )


def main_of(plant: Plant, **kw: Any) -> tuple[WaterBand, ...]:
    found = count(plant, **kw)
    assert found is not None
    return found.main


def _burn_at(plant: Plant, minutes: float = 3, **kw: Any) -> tuple[float, float]:
    """One burn as ``Plant.burn`` makes it; returns its start and end."""
    start = plant.t
    plant.burn(minutes, **kw)
    return start, start + minutes * 60.0


# --- the bands -----------------------------------------------------------------------------------


def test_the_band_constants_are_the_plans() -> None:
    assert (BAND_WIDTH, BAND_LOW, BAND_HIGH) == (2, 10, 90)
    assert WaterBand(30, 5, 1).high == 32


def test_burns_are_counted_in_two_kelvin_bands_of_their_setpoint() -> None:
    """21 short and 9 long burns at 30 °C are one band, 30–32 °C: 30 counted, 21 short. A setpoint
    of 31 °C goes into the same band; warmer burns into their own, in order of their low edge."""
    plant = Plant()
    plant.burns(21, 3, setpoint=30.0)
    plant.burns(9, 25, setpoint=30.0)
    assert main_of(plant) == (WaterBand(30, 30, 21),)
    mixed = Plant()
    mixed.burns(12, 3, setpoint=40.0)
    mixed.burns(10, 3, setpoint=31.0)
    mixed.burns(15, 20, setpoint=36.0)
    mixed.burns(5, 3, setpoint=30.0)
    assert main_of(mixed) == (WaterBand(30, 15, 15), WaterBand(36, 15, 0), WaterBand(40, 12, 12))


@pytest.mark.parametrize(
    ("setpoint", "low"),
    [
        (30.0, 30),
        (31.9, 30),
        (32.0, 32),
        (29.9, 28),
        (31.99999, 32),
        (33.5, 32),
        (10.0, 10),
        (88.0, 88),
    ],
)
def test_a_setpoint_on_an_edge_goes_up(setpoint: float, low: int) -> None:
    """32.0 °C is the band 32–34, not 30–32: a band holds its low edge and not its high one."""
    plant = Plant()
    plant.burn(3, setpoint=setpoint)
    assert main_of(plant) == (WaterBand(low, 1, 1),)


def test_a_burn_exactly_as_long_as_the_short_burn_is_not_short() -> None:
    """Short means shorter than the monitor's short burn (10 min): ten minutes exactly is not."""
    plant = Plant()
    plant.burn(10, setpoint=30.0)
    plant.burn(9.9, setpoint=30.0)
    assert main_of(plant) == (WaterBand(30, 2, 1),)
    custom = Plant()
    custom.burns(3, 5, setpoint=30.0)
    options = MonitorOptions(has_dhw=False, short_burn_s=300.0)
    assert main_of(custom, options=options) == (WaterBand(30, 3, 0),)


def test_a_house_with_one_water_holds_the_same_burns_in_both_lists() -> None:
    plant = Plant()
    plant.burns(12, 3, setpoint=30.0)
    plant.burns(8, 25, setpoint=34.0)
    found = count(plant)
    assert found is not None
    assert found.main == found.device
    assert len(found.main) == 2


def test_a_day_without_burns_is_empty_bands_not_none() -> None:
    """The signals are there, nothing burned: the day's bands are empty — not 'not known'."""
    plant = Plant()
    assert count(plant) == WaterBands((), ())


# --- which burns count: as before ----------------------------------------------------------------


@pytest.mark.parametrize(
    "case",
    [
        "demand_ends",
        "demand_unknown",
        "demand_unknown_midway",
        "demand_paused_midway",
        "hot_water",
        "hot_water_kind",
        "flame_lost",
        "valve_half_closed",
        "no_zone_data",
    ],
)
def test_burns_ended_by_demand_or_hot_water_are_in_no_band(case: str) -> None:
    """Burns that end because the rooms stopped asking (a TPI pulse), with hot water during them,
    of the hot-water kind, with the flame lost below the setpoint, with the calling zones' valves
    less than half open, or while the demand is not known, are no evidence: none of 30 counts.
    Negative: a zone that reports no opening does not exclude a burn."""
    plant = Plant()
    options = OPTIONS
    kw: dict = {
        "demand_ends": {"demand_ends": True},
        "demand_unknown": {"calling": None, "valve": None},
        "demand_unknown_midway": {"midway": None, "valve": None},
        "demand_paused_midway": {"midway": False},
        "hot_water": {"dhw": True},
        "flame_lost": {"end_flow": 18.5},  # more than 1 K under the setpoint
        "valve_half_closed": {"valve": 0.3},
    }.get(case, {})
    if case == "hot_water_kind":
        options = MonitorOptions(has_dhw=True)
        kw = {"dhw": True}
    plant.burns(30, 3, **kw)
    if case == "no_zone_data":
        history = plant.history()
        history.zones = {}
        found = count_water_bands(
            history, ParameterSet(), WINDOW_START, WINDOW_END, options, ONE_WATER
        )
    else:
        found = count(plant, options=options)
    assert found is not None
    assert found.main == (), case
    assert found.device == (), case
    unreported = Plant()
    unreported.burns(30, 3, setpoint=30.0)
    assert main_of(unreported, valve=False) == (WaterBand(30, 30, 30),)


def _left_out(plant: Plant, case: str) -> None:
    """One burn the evidence leaves out, for the reason ``case`` names."""
    kw = {
        "hot_water": {"dhw": True},
        "demand_ends": {"demand_ends": True},
        "flame_lost": {"end_flow": 18.5},
        "valve_throttled": {"valve": 0.3},
    }.get(case, {})
    start, end = _burn_at(plant, **kw)
    if case == "hot_water_before_the_end":
        plant.dhw.append(start + 5.0, True)
        plant.dhw.append(start + 60.0, False)
    elif case == "hot_water_at_the_end":
        plant.dhw.append(end, True)
        plant.dhw.append(end + 60.0, False)
    elif case == "hot_water_one_second":
        plant.dhw.append(start + 60.0, True)
        plant.dhw.append(start + 61.0, False)
    elif case == "demand_paused_one_second":
        plant.calling.append(start + 60.0, False)
        plant.calling.append(start + 61.0, True)
    elif case == "setpoint_unknown_at_the_start":
        plant.setpoint = Series([(start - 1.0, None), (start + 90.0, 20.0)])
    elif case == "setpoint_nan_at_the_start":
        plant.setpoint = Series([(start - 1.0, math.nan), (start + 90.0, 20.0)])
    elif case == "setpoint_infinite_at_the_start":
        plant.setpoint = Series([(start - 1.0, math.inf), (start + 90.0, 20.0)])
    elif case == "setpoint_unknown_at_the_end":
        plant.setpoint = Series([(start - 1.0, 20.0), (start + 90.0, None)])
    elif case == "flow_unknown_at_the_end":
        plant.flow = Series((s.t, None if s.t == end - 5.0 else s.value) for s in plant.flow)


@pytest.mark.parametrize(
    "case",
    [
        "hot_water",
        "hot_water_before_the_end",
        "hot_water_at_the_end",
        "hot_water_one_second",
        "demand_ends",
        "demand_paused_one_second",
        "setpoint_unknown_at_the_start",
        "setpoint_nan_at_the_start",
        "setpoint_infinite_at_the_start",
        "setpoint_unknown_at_the_end",
        "flow_unknown_at_the_end",
        "flame_lost",
        "valve_throttled",
    ],
)
def test_a_burn_left_out_is_left_out_alone(case: str) -> None:
    """Negative: a burn with hot water during it, at its end or for a single second, its demand
    ending or paused for a second, its setpoint unknown, not a number or endless at its start,
    unknown at its end, its flow unknown at its end, not ended on temperature, or its valve
    throttled is left out — and only it: the 30 qualifying burns after it still count. No crash
    on a setpoint that is NaN."""
    plant = Plant()
    _left_out(plant, case)
    plant.burns(30, 3, setpoint=20.0)
    assert main_of(plant) == (WaterBand(20, 30, 30),), case


def test_a_burn_that_starts_before_the_window_is_the_days_before() -> None:
    """A burn that starts before the window began belongs to the day it started in, not to this
    one: the 30 burns after it are the window's."""
    plant = Plant(begin=WINDOW_START - 1500.0)
    plant.burn(20)  # starts 15 minutes before the window, ends inside it
    plant.burns(30, 3, setpoint=20.0)
    assert main_of(plant) == (WaterBand(20, 30, 30),)


def test_a_burn_belongs_to_the_day_it_started_in_and_to_no_other() -> None:
    """A burn that starts 5 minutes before midnight and ends after it is one burn of the first
    day: counted there whole, never again in the second. Over two days every burn is counted
    once."""
    midnight = WINDOW_END
    plant = Plant(begin=midnight - 4 * HOUR)
    plant.burns(5, 3, setpoint=30.0)
    plant.t = midnight - 300.0
    plant.burn(30, setpoint=30.0)  # across midnight
    plant.burns(4, 3, setpoint=30.0)
    first = count(plant, start=midnight - DAY, end=midnight, known_until=midnight + DAY)
    second = count(plant, start=midnight, end=midnight + DAY, known_until=midnight + DAY)
    assert first is not None
    assert second is not None
    assert first.main == (WaterBand(30, 6, 5),)
    assert second.main == (WaterBand(30, 4, 4),)


def test_a_burn_still_running_at_what_the_history_reaches_is_not_counted() -> None:
    """A burn whose end is not seen (it runs on at ``known_until``) is not complete: not counted,
    whole days of burns before it are."""
    plant = Plant()
    plant.burns(3, 3, setpoint=30.0)
    plant.flame.append(plant.t, True)
    plant.setpoint.append(plant.t - 1.0, 30.0)
    found = count(plant, known_until=plant.t + 60.0)
    assert found is not None
    assert found.main == (WaterBand(30, 3, 3),)


@pytest.mark.parametrize("dropped_at", [0.0, 1.0])
def test_the_flow_as_the_burn_ends_is_the_one_just_before_the_flame_went_out(
    dropped_at: float,
) -> None:
    """A flow reading that shares its moment with the flame going out, or comes after it, does
    not hide the flow the burn ended at. Negative: one that fell a minute before the end (a flame
    lost below the setpoint) does."""
    for early, counted in ((dropped_at, 30), (-60.0, 0)):
        plant = Plant()
        for _ in range(30):
            end = plant.t + 180.0
            plant.burn(3, setpoint=30.0)
            plant.flow = Series((s.t, s.value) for s in plant.flow if s.t < end + early)
            plant.flow.append(end + early, 12.0)
            plant.flow.append(end + 60.0, 12.0)
        found = count(plant)
        assert found is not None
        assert sum(band.counted for band in found.main) == counted


@pytest.mark.parametrize("case", ["changed_at_the_end", "reported_at_the_end"])
def test_the_setpoint_a_burn_ended_at_is_the_one_just_before_its_end(case: str) -> None:
    """The setpoint a burn ended at is the one holding just before the flame went out — a new one
    reported as it goes out does not judge the burn — else, unknown just before, the one reported
    at that moment."""
    plant = Plant()
    for _ in range(3):
        start, end = _burn_at(plant, setpoint=20.0)
        if case == "changed_at_the_end":
            plant.setpoint.append(end, 30.0)
        else:
            plant.setpoint.append(start + 90.0, None)
            plant.setpoint.append(end, 20.0)
    found = count(plant)
    assert found is not None
    assert sum(band.counted for band in found.main) == 3


@pytest.mark.parametrize(
    "case",
    [
        "other_not_calling_open",
        "other_calling_unreported",
        "called_one_second",
        "reported_one_second",
    ],
)
def test_a_calling_zone_reporting_a_throttled_valve_leaves_the_burn_out(case: str) -> None:
    """Negative: a zone that calls during a burn and reports its valve under half open leaves the
    burn out, however briefly it called or reported; a second zone that does not call, or reports
    no opening, does not let the burn count."""
    plant = Plant()
    own_throttled = case.startswith("other_")  # else the plant's own zone reports no opening
    calling = Series([(START, case in ("other_calling_unreported", "reported_one_second"))])
    valve: Series[float] = Series()
    if case == "other_not_calling_open":
        valve.append(START, 1.0)
    elif case == "called_one_second":
        valve.append(START, 0.3)
    for _ in range(3):
        start, end = _burn_at(plant, valve=0.3)
        if case == "called_one_second":
            calling.append(start + 60.0, True)
            calling.append(start + 61.0, False)
        elif case == "reported_one_second":
            valve.append(end - 1.0, 0.3)
            valve.append(end, None)
    history = plant.history(valve=own_throttled)
    history.zones[OTHER] = ZoneSeries(OTHER, calling=calling, valve_open=valve)
    found = count_water_bands(history, ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, ONE_WATER)
    assert found is not None
    assert found.main == (), case


@pytest.mark.parametrize("kw", [{"end_flow": 29.5}, {"valve": 0.5}], ids=["end_flow", "valve"])
def test_the_evidences_bounds_count(kw: dict) -> None:
    """A burn whose flow ended exactly 1 K under its setpoint ended on temperature; a valve
    exactly half open is open enough: both count."""
    plant = Plant()
    plant.burns(30, 3, setpoint=30.0, **kw)
    assert main_of(plant) == (WaterBand(30, 30, 30),)


# --- the setpoint's source -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "absent",
    [{"flame": False}, {"flow": False}, {"setpoint": False}, {"flame": False, "flow": False}],
    ids=["flame", "flow", "no_setpoint_at_all", "flame_and_flow"],
)
def test_without_the_flame_the_flow_or_any_setpoint_there_are_no_bands(absent: dict) -> None:
    """The missing-data rule: no flame, no flow, or neither the setpoint signal nor the control's
    read-back — the day's bands are 'not known' (``None``), never an empty count."""
    plant = Plant()
    plant.burns(30, 3, setpoint=30.0)
    assert count(plant, **absent) is None


def test_the_read_back_is_the_main_curves_source_when_there_is_no_setpoint_signal() -> None:
    """Under control without the setpoint signal the control's read-back is the source of the main
    list; the device's own hours need the boiler's own setpoint signal, so that list is empty."""
    plant = Plant()
    plant.burns(30, 3, setpoint=30.0)
    found = count(plant, read_back=True)
    assert found is not None
    assert found.main == (WaterBand(30, 30, 30),)
    assert found.device == ()


def test_the_setpoint_signal_goes_before_the_read_back() -> None:
    """Both there: the main list follows the boiler's setpoint signal, not the read-back."""
    plant = Plant()
    plant.burns(30, 3, setpoint=30.0)
    history = plant.history()
    history.setpoint_read_back = Series([(START, 50.0)])
    found = count_water_bands(history, ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, ONE_WATER)
    assert found is not None
    assert found.main == (WaterBand(30, 30, 30),)


@pytest.mark.parametrize("setpoint", [-40.0, 0.0, 9.0, 95.0, 300.0])
def test_a_setpoint_outside_the_bands_never_makes_a_band_that_cannot_be_stored(
    setpoint: float,
) -> None:
    """Whatever the boiler reports, every band counted lies on the grid and in the range a stored
    band may have, so the day reads back whole: no band that would be thrown away at the next
    load, and no crash."""
    plant = Plant()
    plant.burns(5, 3, setpoint=setpoint)
    plant.burns(5, 3, setpoint=34.0)
    found = count(plant)
    assert found is not None
    for band in (*found.main, *found.device):
        assert band.low % BAND_WIDTH == 0
        assert BAND_LOW <= band.low <= BAND_HIGH
    assert WaterBand(34, 5, 5) in found.main
    assert WaterBands.from_stored(found.to_stored()) == found


# --- whose water: a house with several -----------------------------------------------------------


def test_nothing_changes_for_the_one_water_whatever_the_water_history_says() -> None:
    """A house with one water: the same bands whether the water's history is absent, the main
    curve's, nobody's or unknown — except a circuit the settings no longer have."""
    from .test_lowest_water_waters import MAIN, Past

    past = Past()
    past.burns(10, 3, MAIN, setpoint=30.0)
    past.burns(5, 3, None, setpoint=30.0)
    past.burns(5, 3, (), setpoint=30.0)
    past.burns(4, 3, ("removed",), setpoint=30.0)
    with_water = count_water_bands(
        past.history(), ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, ONE_WATER
    )
    no_water = past.history()
    no_water.water = Series()
    without = count_water_bands(
        no_water, ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, ONE_WATER
    )
    assert with_water is not None
    assert without is not None
    assert with_water.main == (WaterBand(30, 20, 20),)
    assert without.main == (WaterBand(30, 24, 24),)  # nothing known of the water: all count


# --- the bands as stored -------------------------------------------------------------------------

SAMPLE = WaterBands(
    main=(WaterBand(30, 25, 10), WaterBand(34, 22, 3)),
    device=(WaterBand(32, 21, 1),),
)


def test_bands_round_trip_through_their_stored_form_and_json() -> None:
    stored = SAMPLE.to_stored()
    assert WaterBands.from_stored(stored) == SAMPLE
    assert WaterBands.from_stored(json.loads(json.dumps(stored))) == SAMPLE
    assert WaterBands.from_stored(WaterBands((), ()).to_stored()) == WaterBands((), ())
    only_device = WaterBands((), (WaterBand(40, 3, 3),))
    assert WaterBands.from_stored(only_device.to_stored()) == only_device


@pytest.mark.parametrize(
    "band",
    [
        WaterBand(BAND_LOW, 0, 0),
        WaterBand(88, 1440, 1440),
        WaterBand(30, 1440, 0),
        WaterBand(30, 5, 5),
    ],
)
def test_bands_at_the_limits_of_what_can_be_true_are_kept(band: WaterBand) -> None:
    """Even edges 10 to 90, whole numbers, 0 ≤ short ≤ counted ≤ 1,440: the limits themselves are
    allowed."""
    found = WaterBands((band,), (band,))
    assert WaterBands.from_stored(found.to_stored()) == found


@pytest.mark.parametrize(
    "band",
    [
        WaterBand(31, 5, 1),  # an odd edge
        WaterBand(8, 5, 1),  # below 10
        WaterBand(0, 5, 1),
        WaterBand(-2, 5, 1),
        WaterBand(92, 5, 1),  # above the last band
        WaterBand(200, 5, 1),
        WaterBand(30, 5, 6),  # short above counted
        WaterBand(30, -1, 0),  # a negative count
        WaterBand(30, 5, -1),
        WaterBand(30, 1441, 0),  # more than a day's minutes
    ],
    ids=lambda band: f"{band.low}-{band.counted}-{band.short}",
)
@pytest.mark.parametrize("where", ["main", "device"])
def test_bands_that_cannot_be_true_are_read_as_none(band: WaterBand, where: str) -> None:
    good = WaterBand(36, 22, 3)
    found = WaterBands((good, band), ()) if where == "main" else WaterBands((), (band, good))
    assert WaterBands.from_stored(found.to_stored()) is None


@pytest.mark.parametrize("where", ["main", "device"])
def test_a_band_twice_in_a_list_is_read_as_none(where: str) -> None:
    twice = (WaterBand(30, 5, 1), WaterBand(30, 7, 2))
    found = WaterBands(twice, ()) if where == "main" else WaterBands((), twice)
    assert WaterBands.from_stored(found.to_stored()) is None
    both = WaterBands((WaterBand(30, 5, 1),), (WaterBand(30, 7, 2),))  # one in each is fine
    assert WaterBands.from_stored(both.to_stored()) == both


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "bands",
        "",
        7,
        1.5,
        math.nan,
        True,
        [],
        {},
        [1, 2, 3],
        ["a", "b"],
        {"main": 1},
        pytest.param(object(), id="object"),
    ],
    ids=repr,
)
def test_stored_bands_of_no_shape_at_all_are_read_as_none(raw: Any) -> None:
    assert WaterBands.from_stored(raw) is None


_WRONG_LEAVES = [math.nan, math.inf, -1, "x", None, 1.5, 10**9, []]


def _leaf_paths(node: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaf_paths(value, (*path, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _leaf_paths(value, (*path, index))
    elif isinstance(node, int | float) and not isinstance(node, bool):
        yield path


def _container_paths(node: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """Paths of every list or mapping that holds only numbers: a band as the store writes it,
    whatever its form."""
    if isinstance(node, dict):
        items = list(node.values())
    elif isinstance(node, list):
        items = node
    else:
        return
    if items and all(isinstance(v, int | float) and not isinstance(v, bool) for v in items):
        yield path
    keys = node.keys() if isinstance(node, dict) else range(len(node))
    for key in keys:
        yield from _container_paths(node[key], (*path, key))


def _at(node: Any, path: tuple[Any, ...]) -> Any:
    for step in path:
        node = node[step]
    return node


def stored_mutations(stored: Any) -> Iterator[Any]:
    """Every way to break a stored bands value in one place, whatever its form: each number
    replaced by a wrong one, and each number-only list or mapping (a band) short of one item."""
    plain = json.loads(json.dumps(stored))
    for path in _leaf_paths(plain):
        for wrong in _WRONG_LEAVES:
            broken = copy.deepcopy(plain)
            parent = _at(broken, path[:-1])
            parent[path[-1]] = wrong
            yield broken
    for path in _container_paths(plain):
        broken = copy.deepcopy(plain)
        holder = _at(broken, path)
        if isinstance(holder, dict):
            del holder[next(iter(holder))]
        else:
            holder.pop()
        yield broken


def test_every_wrong_value_inside_stored_bands_reads_as_none() -> None:
    """A number that is NaN, endless, negative, a text, missing, fractional or huge anywhere in the
    stored bands, or a band short of a figure: none, never a crash and never a half-read set."""
    stored = SAMPLE.to_stored()
    seen = 0
    for broken in stored_mutations(stored):
        seen += 1
        assert WaterBands.from_stored(broken) is None, broken
    assert seen >= 20


def test_reading_stored_bands_leaves_the_input_alone() -> None:
    stored = json.loads(json.dumps(SAMPLE.to_stored()))
    before = copy.deepcopy(stored)
    assert WaterBands.from_stored(stored) == SAMPLE
    assert stored == before


# --- a day keeps its bands -----------------------------------------------------------------------


def _day(**changes: Any) -> DaySummary:
    return replace(DaySummary.empty(NOW - DAY, NOW), observed_s=DAY, **changes)


def test_a_day_has_no_bands_until_they_are_counted() -> None:
    assert DaySummary.empty(0.0, DAY).water_bands is None


def test_a_day_keeps_its_bands_through_the_store_and_json() -> None:
    day = _day(water_bands=SAMPLE)
    stored = day.to_dict()
    assert DaySummary.from_dict(stored) == day
    assert DaySummary.from_dict(json.loads(json.dumps(stored))) == day
    nothing = _day(water_bands=WaterBands((), ()))
    assert DaySummary.from_dict(json.loads(json.dumps(nothing.to_dict()))) == nothing


def test_a_day_stored_before_the_bands_reads_without_them() -> None:
    """Written by an earlier version: no key, no bands, nothing else lost."""
    day = _day(water_bands=SAMPLE, outdoor_mean=3.0, heat_kwh=40.0)
    stored = day.to_dict()
    del stored["water_bands"]
    assert DaySummary.from_dict(stored) == replace(day, water_bands=None)


def test_a_day_with_bands_can_be_true() -> None:
    """Bands are not a figure the day's validity looks at: a day with them is not impossible."""
    assert impossible(_day(water_bands=SAMPLE), NOW) is None
    assert impossible(_day(water_bands=WaterBands((WaterBand(30, 1440, 1440),), ())), NOW) is None


@pytest.mark.parametrize(
    "raw",
    [None, "bands", 7, 1.5, math.nan, True, [], {}, [1, 2], {"main": 1}, [[1]]],
    ids=repr,
)
def test_a_day_whose_stored_bands_are_wrong_keeps_everything_else(raw: Any) -> None:
    """Bands of no shape at all are none, and the day is kept — the heat loss rests on it."""
    day = _day(water_bands=SAMPLE, outdoor_mean=3.0, heat_kwh=40.0, settings="abc")
    stored = day.to_dict() | {"water_bands": raw}
    read = DaySummary.from_dict(stored)
    assert read == replace(day, water_bands=None)
    assert read.fit_point == day.fit_point


def test_a_day_whose_stored_bands_hold_a_wrong_value_keeps_everything_else() -> None:
    """Edges odd, twice or out of range, short above counted, a negative or endless count: none,
    the day and its figures kept whole."""
    day = _day(water_bands=SAMPLE, outdoor_mean=3.0, heat_kwh=40.0, settings="abc")
    expected = replace(day, water_bands=None)
    seen = 0
    for broken in stored_mutations(day.to_dict()["water_bands"]):
        seen += 1
        read = DaySummary.from_dict(day.to_dict() | {"water_bands": broken})
        assert read == expected, broken
    assert seen > 0
    for band in (WaterBand(31, 5, 1), WaterBand(30, 5, 6), WaterBand(30, -1, 0)):
        bad = WaterBands((band,), ())
        read = DaySummary.from_dict(day.to_dict() | {"water_bands": bad.to_stored()})
        assert read == expected
    twice = WaterBands((WaterBand(30, 5, 1), WaterBand(30, 7, 2)), ())
    assert DaySummary.from_dict(day.to_dict() | {"water_bands": twice.to_stored()}) == expected


def test_a_stored_day_with_other_figures_broken_is_still_broken() -> None:
    """The bands' leniency is theirs alone: a stored day without its starts is not read."""
    stored = _day(water_bands=SAMPLE).to_dict()
    del stored["starts"]
    with pytest.raises((KeyError, TypeError, ValueError)):
        DaySummary.from_dict(stored)


# --- summarising a day gives its bands -----------------------------------------------------------


def test_a_day_summarised_has_its_bands() -> None:
    plant = Plant()
    plant.burns(21, 3, setpoint=30.0)
    plant.burns(9, 25, setpoint=30.0)
    plant.burns(22, 20, setpoint=36.0)
    day = summarize_day(
        plant.history(), ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, "key", known_until=NOW
    )
    assert day.water_bands is not None
    assert day.water_bands.main == (WaterBand(30, 30, 21), WaterBand(36, 22, 0))
    assert day.water_bands.device == day.water_bands.main
    assert day.water_bands == count_water_bands(
        plant.history(), ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, ONE_WATER, NOW
    )
    assert DaySummary.from_dict(day.to_dict()) == day


def test_a_day_summarised_without_a_setpoint_has_no_bands_but_everything_else() -> None:
    """Not known is none — and the day carries what it always did."""
    plant = Plant()
    plant.burns(30, 3, setpoint=30.0)
    day = summarize_day(
        plant.history(setpoint=False),
        ParameterSet(),
        WINDOW_START,
        WINDOW_END,
        OPTIONS,
        known_until=NOW,
    )
    assert day.water_bands is None
    assert day.has_data
    assert day.starts == 30


def test_a_day_summarised_in_a_house_with_several_waters_counts_by_whose_water_it_was() -> None:
    from custom_components.vtherm_smart_boiler.core.water_source import DEVICE_WATER

    from .test_lowest_water_waters import FLOOR, MAIN, TWO, Past

    past = Past()
    past.burns(12, 3, MAIN, setpoint=30.0)
    past.burns(7, 3, (DEVICE_WATER,), setpoint=40.0)
    past.burns(9, 3, (FLOOR,), setpoint=44.0)
    day = summarize_day(
        past.history(),
        ParameterSet(),
        WINDOW_START,
        WINDOW_END,
        OPTIONS,
        known_until=NOW,
        waters=TWO,
    )
    assert day.water_bands == WaterBands((WaterBand(30, 12, 12),), (WaterBand(40, 7, 7),))
    assert day.starts == 28  # the day's other figures count every burn


def test_bands_are_added_to_a_kept_day_and_nothing_else_of_it_changes() -> None:
    kept = _day(outdoor_mean=3.0, heat_kwh=40.0, settings="abc", starts=7)
    added = with_water_bands(kept, SAMPLE)
    assert added == replace(kept, water_bands=SAMPLE)
    assert with_water_bands(kept, None) == kept


def test_bands_added_to_a_day_change_neither_its_fit_point_nor_the_diagnosis() -> None:
    from custom_components.vtherm_smart_boiler.core.daily import diagnosis_over_days

    plain = [_day(outdoor_mean=3.0, heat_kwh=40.0, starts=7)]
    banded = [with_water_bands(plain[0], SAMPLE)]
    assert plain[0].fit_point == banded[0].fit_point
    assert diagnosis_over_days(plain) == diagnosis_over_days(banded)
