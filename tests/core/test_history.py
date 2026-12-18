"""The history's own rules: the plugin's downtime is unknown time (P-95, A11)."""

from __future__ import annotations

import math
from dataclasses import replace
from itertools import islice

import pytest

from custom_components.vtherm_smart_boiler.core.cycles import BurnKind
from custom_components.vtherm_smart_boiler.core.daily import summarize_day
from custom_components.vtherm_smart_boiler.core.history import (
    History,
    UnitsSeen,
    ZoneSeries,
    history_size,
    rooms_from_stored,
    rooms_to_stored,
    series_from_text,
    series_to_text,
    with_downtime,
)
from custom_components.vtherm_smart_boiler.core.monitor import summarize
from custom_components.vtherm_smart_boiler.core.parameters import (
    Estimate,
    ParameterKey,
    ParameterSet,
    Source,
)
from custom_components.vtherm_smart_boiler.core.readings import ZONE_OPEN, ZoneState
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal

MIN = 60.0
HOUR = 3600.0
DAY = 86400.0
POWER = (
    ParameterSet()
    .with_estimate(ParameterKey.BOILER_MIN_POWER, Estimate(4.0, Source.ENTERED))
    .with_estimate(ParameterKey.BOILER_MAX_POWER, Estimate(24.0, Source.ENTERED))
)
DOWN = [(10 * HOUR, 16 * HOUR)]  # stored as 10:00–16:00


def rebuilt(rows: dict[Signal, list[tuple[float, object]]], down: list) -> History:
    """A history read back as the recorder gives it — each entity's rows in time order, only
    changes kept — with the downtime marked."""
    history = History()
    for signal, entity_rows in rows.items():
        series: Series = Series()
        for t, value in with_downtime(entity_rows, down, 0, DAY):
            series.append(t, value)
        history.signals[signal] = series
    return history


# The flame last on before the stop; Home Assistant's first states after the start at 16:00:30,
# the burner still (or again) on — the recorder keeps that row, a change from the gap.
ROWS: dict[Signal, list[tuple[float, object]]] = {
    Signal.FLAME: [(0.0, False), (9 * HOUR + 50 * MIN, True), (16 * HOUR + 30, True),
                   (16 * HOUR + 10 * MIN, False)],
    Signal.MODULATION: [(0.0, 50.0), (16 * HOUR + 30, 50.0)],
    Signal.DHW_ACTIVE: [(0.0, False), (16 * HOUR + 30, False)],
}  # fmt: skip


def test_downtime_is_unknown() -> None:
    """P-95 (A11): the time Home Assistant (or the plugin) was down, stored as 10:00–16:00, is
    unknown: a burn that was on when it stopped does not burn through it — no burn time and no
    heat in it — and the day's observed time leaves it out."""
    day = summarize_day(rebuilt(ROWS, DOWN), POWER, 0, DAY, known_until=DAY)
    gap = 6 * HOUR + 30  # 10:00 to the first state after the start
    assert day.observed_s == pytest.approx(DAY - gap)
    assert day.burn_s == pytest.approx(10 * MIN + 10 * MIN - 30)  # 09:50–10:00, 16:00:30–16:10
    assert day.heat_kwh == pytest.approx(14.0 * day.burn_s / HOUR)  # 14 kW at 50 %
    assert day.starts == 1  # the one seen going on; the one after the gap is not a start
    assert day.complete_burns == 0  # neither was seen from start to end


def test_without_a_downtime_record_nothing_is_marked() -> None:
    """The negative: no stored record (a first run, a lost store) marks nothing — the flame
    that was on is taken to burn on, as before; a downtime outside the window marks nothing."""
    unmarked = summarize_day(rebuilt(ROWS, []), POWER, 0, DAY, known_until=DAY)
    assert unmarked.observed_s == pytest.approx(DAY)
    assert unmarked.burn_s == pytest.approx(6 * HOUR + 20 * MIN)
    assert (
        list(with_downtime(ROWS[Signal.FLAME], [(DAY, DAY + HOUR)], 0, DAY)) == ROWS[Signal.FLAME]
    )


def test_a_downtime_across_the_window_start_starts_it_unknown() -> None:
    """A downtime that began before the window and ends inside it: the value the recorder gives
    for the window's start is the one from before the stop — unknown, not held."""
    rows = [(0.0, True), (2 * HOUR, False)]  # the state at the window's start, then a change
    marked = list(with_downtime(rows, [(-HOUR, HOUR)], 0.0, DAY))
    assert marked == [(0.0, None), (2 * HOUR, False)]
    series: Series = Series()
    for t, value in marked:
        series.append(t, value)
    assert series.value_at(HOUR) is None
    assert series.value_at(2 * HOUR) is False


def test_states_inside_a_downtime_do_not_hold() -> None:
    """After a crash the downtime starts at the last sign of life, up to minutes before the
    crash: a state recorded between the two, and one Home Assistant wrote at its start before
    the plugin's, say nothing of how long they held before the plugin's start — the latest of
    them is the state at that start, known from then on (PB-65). A state at the very moment of
    the stop is hidden too."""
    rows = [(0.0, False), (HOUR, True), (1.5 * HOUR, False), (3 * HOUR, True), (4 * HOUR, False)]
    marked = list(with_downtime(rows, [(HOUR, 3.5 * HOUR)], 0.0, DAY))
    assert marked == [(0.0, False), (HOUR, None), (3.5 * HOUR, True), (4 * HOUR, False)]
    # Two downtimes, one without any row inside, one reaching past the window's end.
    marked = list(with_downtime(rows, [(0.5 * HOUR, 0.7 * HOUR), (3.5 * HOUR, 2 * DAY)], 0.0, DAY))
    assert marked == [(0.0, False), (0.5 * HOUR, None), (HOUR, True), (1.5 * HOUR, False),
                      (3 * HOUR, True), (3.5 * HOUR, None)]  # fmt: skip


def test_a_steady_signal_is_known_again_from_the_plugins_setup() -> None:
    """PB-65: the flame off for hours; Home Assistant down 10:00–16:00, its start writing the
    flame off at 15:59, the plugin set up at 16:00 — the flame is known off from 16:00, not
    unknown until its next change. Negatives: no row inside (a sub-second gap the recorder
    wrote nothing in) leaves it unknown until the next row; a row at ``to`` itself is used as
    it is; the window-start state of a downtime begun before the window is not the state at
    ``to``; a downtime past the window's end gives nothing at its end."""
    rows = [(0.0, False), (15 * HOUR + 59 * MIN, False)]
    marked = list(with_downtime(rows, [(10 * HOUR, 16 * HOUR)], 0.0, DAY))
    assert marked == [(0.0, False), (10 * HOUR, None), (16 * HOUR, False)]
    assert list(with_downtime([(0.0, False)], [(HOUR, 2 * HOUR)], 0.0, DAY)) == [
        (0.0, False),
        (HOUR, None),
    ]
    at_to = [(0.0, False), (1.5 * HOUR, True), (2 * HOUR, False)]
    assert list(with_downtime(at_to, [(HOUR, 2 * HOUR)], 0.0, DAY)) == [
        (0.0, False),
        (HOUR, None),
        (2 * HOUR, False),
    ]
    assert list(with_downtime([(0.0, True)], [(-HOUR, HOUR)], 0.0, DAY)) == [(0.0, None)]
    # Two overlapping downtimes are one: known again at the later end.
    merged = list(with_downtime(rows, [(10 * HOUR, 15 * HOUR), (12 * HOUR, 16 * HOUR)], 0.0, DAY))
    assert merged == [(0.0, False), (10 * HOUR, None), (16 * HOUR, False)]
    assert list(with_downtime(rows, [(10 * HOUR, 2 * DAY)], 0.0, DAY)) == [
        (0.0, False),
        (10 * HOUR, None),
    ]


# --- the backfill (P-117) ----------------------------------------------------------------------


def _samples(series: Series) -> list[tuple[float, object]]:
    return [(s.t, s.value) for s in series]


def test_a_backfill_puts_each_zones_older_states_before_its_live_ones() -> None:
    """P-117: the recorder's history goes before what was recorded live since setup, zone by zone
    and series by series, as for the boiler's signals: only what is older than a series' first
    live sample. A zone the older history lacks keeps what it has; a zone only the older history
    has — no longer configured — is not added."""
    live = History(
        signals={Signal.FLOW: Series([(100.0, 45.0)])},
        zones={"a": ZoneSeries("a"), "b": ZoneSeries("b")},
    )
    live.zones["a"].temperature.append(100.0, 20.0)
    live.zones["a"].calling.append(100.0, True)
    live.zones["b"].valve_open.append(100.0, 0.3)
    older = History(
        signals={Signal.FLOW: Series([(0.0, 30.0), (150.0, 99.0)])},
        zones={"a": ZoneSeries("a"), "c": ZoneSeries("c")},
    )
    for t, value in ((0.0, 18.0), (50.0, 19.0), (150.0, 99.0)):
        older.zones["a"].temperature.append(t, value)
    older.zones["a"].calling.append(0.0, False)
    older.zones["a"].valve_open.append(10.0, 0.6)  # a series with nothing live yet
    older.zones["c"].temperature.append(0.0, 17.0)

    live.prepend(older)

    zone = live.zones["a"]
    assert _samples(zone.temperature) == [(0.0, 18.0), (50.0, 19.0), (100.0, 20.0)]
    assert _samples(zone.calling) == [(0.0, False), (100.0, True)]
    assert _samples(zone.valve_open) == [(10.0, 0.6)]
    assert _samples(zone.target) == []
    assert _samples(live.zones["b"].valve_open) == [(100.0, 0.3)]
    assert set(live.zones) == {"a", "b"}
    assert _samples(live.signals[Signal.FLOW]) == [(0.0, 30.0), (100.0, 45.0)]


def test_an_empty_backfill_changes_no_zone() -> None:
    """Negative: nothing recorded (the recorder reaches no further back): every zone's series
    stays as it was."""
    live = History(zones={"a": ZoneSeries("a")})
    live.zones["a"].temperature.append(100.0, 20.0)
    live.prepend(History(zones={"a": ZoneSeries("a")}))
    live.prepend(History())
    assert _samples(live.zones["a"].temperature) == [(100.0, 20.0)]
    assert all(not len(series) for series in live.zones["a"].series()[1:])


def test_overlapping_downtimes_are_one() -> None:
    """TB-28: downtimes (1 h, 3 h) and (2 h, 4 h), a row every half hour: one ``None`` at 1 h,
    the rows inside dropped, known again from the row at 4 h on."""
    rows = [(k * 0.5 * HOUR, float(k)) for k in range(13)]
    marked = list(with_downtime(rows, [(HOUR, 3 * HOUR), (2 * HOUR, 4 * HOUR)], 0.0, DAY))
    assert marked == [
        (0.0, 0.0),
        (0.5 * HOUR, 1.0),
        (HOUR, None),
        *[(k * 0.5 * HOUR, float(k)) for k in range(8, 13)],
    ]


# --- Mutation testing (2026-10-12): zone states, copies, cuts and downtime edges ---------------


def _full_zone(zone_id: str) -> ZoneSeries:
    """A zone with every series known from 10 s on."""
    zone = ZoneSeries(zone_id)
    for series, value in zip(zone.series(), (20.5, 21.0, True, True, 0.4, 0.6), strict=True):
        series.append(10.0, value)
    return zone


def test_a_zones_state_holds_every_series_value_at_the_moment() -> None:
    """A zone's state at a moment carries its id and every series' value then; before its first
    samples everything but the id and the moment is unknown."""
    zone = _full_zone("a")
    assert zone.state_at(20.0) == ZoneState(
        "a",
        temperature=20.5,
        target=21.0,
        heating_enabled=True,
        calling=True,
        on_percent=0.4,
        valve_open=0.6,
        reported_at=20.0,
    )
    assert zone.state_at(5.0) == ZoneState("a", reported_at=5.0)


@pytest.mark.parametrize(
    ("opening", "wanted"), [(ZONE_OPEN, False), (ZONE_OPEN + 0.01, True)], ids=["at", "above"]
)
def test_a_zone_with_only_its_valve_opening_is_judged_by_it(opening: float, wanted: bool) -> None:
    """Negative: a zone with nothing but its valve opening still counts; an opening of exactly
    ``ZONE_OPEN`` is no demand, only above it — whether its flag is unknown or missing."""
    zone = ZoneSeries("a", valve_open=Series([(0.0, opening)]))
    history = History(zones={"a": zone})
    demand = history.zone_demand(0.0, HOUR)
    calling = history.zone_calling(0.0, HOUR)
    assert demand is not None
    assert calling is not None
    assert demand.value_at(0.0) is wanted
    assert calling.value_at(0.0) is wanted


def test_a_copied_window_keeps_every_series_and_the_zone_ids() -> None:
    """The copy handed to another thread holds the window of every series — the weather, the
    setpoint read-back, the control state and each zone under its own id — not empty ones."""
    history = History(
        signals={Signal.FLOW: Series([(0.0, 40.0), (20.0, 45.0)])},
        zones={"a": _full_zone("a")},
        weather=Series([(0.0, 5.0), (20.0, 4.0)]),
        setpoint_read_back=Series([(0.0, 50.0), (20.0, 55.0)]),
        control_state=Series([(0.0, "watching"), (20.0, "controlling")]),
    )
    copy = history.copy_window(15.0, 30.0)
    assert _samples(copy.signals[Signal.FLOW]) == [(15.0, 40.0), (20.0, 45.0)]
    assert _samples(copy.weather) == [(15.0, 5.0), (20.0, 4.0)]
    assert _samples(copy.setpoint_read_back) == [(15.0, 50.0), (20.0, 55.0)]
    assert _samples(copy.control_state) == [(15.0, "watching"), (20.0, "controlling")]
    assert copy.zones["a"].zone_id == "a"
    assert copy.zones["a"].state_at(15.0) == _full_zone("a").state_at(15.0)


def test_dropping_old_samples_keeps_the_value_holding_at_the_cut_everywhere() -> None:
    """The rolling history forgets what lies before the cut in every series — signals, zones,
    weather, setpoint read-back, control state — and keeps the value holding at the cut."""
    zone = ZoneSeries("a", temperature=Series([(0.0, 19.0), (20.0, 20.0), (40.0, 21.0)]))
    history = History(
        signals={Signal.FLOW: Series([(0.0, 40.0), (20.0, 45.0), (40.0, 50.0)])},
        zones={"a": zone},
        weather=Series([(0.0, 5.0), (20.0, 4.0), (40.0, 3.0)]),
        setpoint_read_back=Series([(0.0, 50.0), (20.0, 55.0), (40.0, 60.0)]),
        control_state=Series([(0.0, "off"), (20.0, "watching"), (40.0, "controlling")]),
    )
    history.drop_before(30.0)
    assert _samples(history.signals[Signal.FLOW]) == [(20.0, 45.0), (40.0, 50.0)]
    assert _samples(history.zones["a"].temperature) == [(20.0, 20.0), (40.0, 21.0)]
    assert _samples(history.weather) == [(20.0, 4.0), (40.0, 3.0)]
    assert _samples(history.setpoint_read_back) == [(20.0, 55.0), (40.0, 60.0)]
    assert _samples(history.control_state) == [(20.0, "watching"), (40.0, "controlling")]


@pytest.mark.parametrize(
    "down", [[(HOUR, HOUR)], [(-HOUR, 0.0)]], ids=["empty", "ends_at_the_window_start"]
)
def test_a_downtime_with_no_time_in_the_window_marks_nothing(down: list) -> None:
    """Negative: an empty downtime, or one that ends exactly at the window's start, covers none
    of ``[start, end)``: the rows come back as they are."""
    rows = [(0.0, False), (2 * HOUR, True)]
    assert list(with_downtime(rows, down, 0.0, DAY)) == rows


@pytest.mark.parametrize(
    "down",
    [[(HOUR, 2 * HOUR), (2 * HOUR, 3 * HOUR)], [(HOUR, 3 * HOUR), (1.5 * HOUR, 2 * HOUR)]],
    ids=["touching", "nested"],
)
def test_touching_or_nested_downtimes_are_one_until_the_latest_end(down: list) -> None:
    """Two downtimes that touch, or one inside another, are one downtime: one ``None`` at its
    start, known again only at the latest end."""
    rows = [(0.0, False), (1.2 * HOUR, True), (2.5 * HOUR, False), (4 * HOUR, True)]
    assert list(with_downtime(rows, down, 0.0, DAY)) == [
        (0.0, False),
        (HOUR, None),
        (3 * HOUR, False),
        (4 * HOUR, True),
    ]


def test_a_downtime_from_the_window_start_says_nothing_of_its_end_by_that_row() -> None:
    """A downtime that begins exactly at the window's start: the row at the start is the
    recorder's state from before it, as for one begun before the window — not the state at its
    end; known again from the first row after it."""
    assert list(with_downtime([(0.0, True)], [(0.0, HOUR)], 0.0, DAY)) == [(0.0, None)]
    rows = [(0.0, True), (2 * HOUR, False)]
    assert list(with_downtime(rows, [(0.0, HOUR)], 0.0, DAY)) == [(0.0, None), (2 * HOUR, False)]


def test_a_row_inside_a_downtime_begun_before_the_window_is_the_state_at_its_end() -> None:
    """Only the window-start row of a downtime begun before the window says nothing of its end; a
    row recorded inside it after the start is the state at its end (PB-65)."""
    rows = [(0.0, True), (0.5 * HOUR, False), (2 * HOUR, True)]
    assert list(with_downtime(rows, [(-HOUR, HOUR)], 0.0, DAY)) == [
        (0.0, None),
        (HOUR, False),
        (2 * HOUR, True),
    ]


def test_separate_downtimes_are_each_unknown() -> None:
    """Two separate downtimes, each with a row inside: each starts unknown and is known again at
    its own end — also when both lie after the last row (the generator ends)."""
    rows = [(0.0, False), (1.5 * HOUR, True), (2.5 * HOUR, False), (3.5 * HOUR, True)]
    down = [(HOUR, 2 * HOUR), (3 * HOUR, 4 * HOUR)]
    later = [*rows, (5 * HOUR, False)]
    assert list(islice(with_downtime(later, down, 0.0, DAY), 20)) == [
        (0.0, False),
        (HOUR, None),
        (2 * HOUR, True),
        (2.5 * HOUR, False),
        (3 * HOUR, None),
        (4 * HOUR, True),
        (5 * HOUR, False),
    ]
    assert list(islice(with_downtime(rows[:2], down, 0.0, DAY), 20)) == [
        (0.0, False),
        (HOUR, None),
        (2 * HOUR, True),
        (3 * HOUR, None),
    ]


# --- I12.7b: the rooms' own history, and VT's call ----------------------------------------------


def test_a_room_is_recorded_by_its_changes_only() -> None:
    """Each read of a room goes into its series only where a value changed; a read that changes
    nothing says so. A read stamped before a series' last sample (a refresh and a control step
    out of order) takes that sample's time rather than going back."""
    zone = ZoneSeries("a")
    first = ZoneState("a", temperature=20.0, target=21.0, heating_enabled=True, calling=True)
    assert zone.record(first, 10.0)
    assert not zone.record(first, 40.0)  # the same values: nothing new
    assert zone.record(replace(first, temperature=20.5), 40.0)
    assert zone.record(replace(first, temperature=20.6), 30.0)  # stamped before the last
    assert _samples(zone.temperature) == [(10.0, 20.0), (40.0, 20.6)]
    assert _samples(zone.target) == [(10.0, 21.0)]
    assert _samples(zone.on_percent) == [(10.0, None)]  # not known: recorded as unknown
    assert zone.record(ZoneState("a"), 70.0)  # VT handed nothing over: every value unknown
    assert zone.state_at(70.0) == ZoneState("a", reported_at=70.0)


def _room(zone_id: str) -> ZoneSeries:
    return ZoneSeries(
        zone_id,
        temperature=Series([(100.0, 20.0), (200.4, 20.123456), (300.0, None)]),
        target=Series([(100.0, 21.0)]),
        calling=Series([(100.0, True), (250.6, False)]),
        valve_open=Series([(100.0, 0.25)]),
    )


def test_the_rooms_store_gives_back_what_it_kept() -> None:
    """The rooms go into the store as text and come back as they were — flags as flags, numbers
    to a thousandth, unknown as unknown, moments to the second — with every series unknown from
    the store's last write on: what came after it was never kept. A series with nothing recorded
    is left out of the store."""
    stored = rooms_to_stored({"a": _room("a")}, since=0.0, max_points=100)
    assert set(stored["a"]) == {"temperature", "target", "calling", "valve_open"}
    assert all(isinstance(text, str) for text in stored["a"].values())
    rooms, damaged = rooms_from_stored(stored, ["a"], since=0.0, unknown_from=400.0)
    assert damaged == 0
    zone = rooms["a"]
    assert _samples(zone.temperature) == [(100.0, 20.0), (200.0, 20.123), (300.0, None)]
    assert _samples(zone.calling) == [(100.0, True), (251.0, False), (400.0, None)]
    assert _samples(zone.target) == [(100.0, 21.0), (400.0, None)]
    assert zone.calling.value_at(300.0) is False
    assert not len(zone.on_percent)
    assert not len(zone.heating_enabled)


def test_the_rooms_store_keeps_eight_days_and_a_bounded_number_of_samples() -> None:
    """Points older than the cut are dropped — the value holding at it kept — and each series
    keeps at most its newest samples, so a value flapping at every read cannot grow the file
    without end. On the way back, points older than the cut are dropped too."""
    many = ZoneSeries("a", temperature=Series((float(t), float(t % 2)) for t in range(50)))
    stored = rooms_to_stored({"a": many}, since=20.5, max_points=10)
    rooms, _damaged = rooms_from_stored(stored, ["a"], since=0.0, unknown_from=60.0)
    assert [s.t for s in rooms["a"].temperature] == [*range(40, 50), 60]
    stored = rooms_to_stored({"a": many}, since=45.5, max_points=100)
    rooms, _damaged = rooms_from_stored(stored, ["a"], since=0.0, unknown_from=60.0)
    assert [s.t for s in rooms["a"].temperature] == [45, 46, 47, 48, 49, 60]
    rooms, _damaged = rooms_from_stored(stored, ["a"], since=47.5, unknown_from=60.0)
    assert [s.t for s in rooms["a"].temperature] == [47, 48, 49, 60]


def test_only_the_rooms_configured_now_come_back() -> None:
    """Negative: a room no longer configured is not restored; one the store lacks starts empty
    (not returned); a store of another shape gives nothing."""
    stored = rooms_to_stored({"a": _room("a"), "gone": _room("gone")}, 0.0, 100)
    rooms, damaged = rooms_from_stored(stored, ["a", "new"], since=0.0, unknown_from=400.0)
    assert set(rooms) == {"a"}
    assert damaged == 0
    assert rooms_from_stored(["not", "a", "mapping"], ["a"], 0.0, 400.0) == ({}, 0)
    assert rooms_from_stored({"a": "text"}, ["a"], 0.0, 400.0) == ({}, 0)
    rooms, damaged = rooms_from_stored({"a": {"temperature": ""}}, ["a"], 0.0, 400.0)
    assert damaged == 0
    assert not len(rooms["a"].temperature)  # an empty line: nothing, not even its unknown


@pytest.mark.parametrize(
    "text",
    [
        "100:20.5,-5:21.0",  # back in time
        "100:20.5,30",  # no value
        "x:20.5",  # no moment
        "100:warm",  # not a number
        "100:nan",  # not a finite number
        7,  # not text
    ],
)
def test_a_damaged_series_is_left_empty_and_counted(text: object) -> None:
    """Negative: a series that cannot be read in full is left out, counted, the room's other
    series kept."""
    raw = {"a": {"temperature": text, "target": "100:21"}}
    rooms, damaged = rooms_from_stored(raw, ["a"], since=0.0, unknown_from=400.0)
    assert damaged == 1
    assert not len(rooms["a"].temperature)
    assert _samples(rooms["a"].target) == [(100.0, 21.0), (400.0, None)]


@pytest.mark.parametrize(
    ("text", "flag"),
    [("100:2", True), ("100:yes", True), ("100:1.5e", False)],
)
def test_a_value_of_the_wrong_kind_is_damage(text: str, flag: bool) -> None:
    """Negative: a flag series holds only 1, 0 or nothing; a number series only numbers."""
    assert series_from_text(text, flag=flag) is None


def test_series_text_is_short_and_reads_back() -> None:
    """One line per series: the first moment whole, then the steps between; an empty series is
    an empty line, and an empty line an empty series. A value of the wrong kind is unknown."""
    flags = Series([(1000.2, True), (1030.0, False), (1060.0, None), (1090.0, "on")])
    assert series_to_text(flags, flag=True) == "1000:1,30:0,30:,30:"
    numbers = Series([(5.0, 1.23456), (6.0, True), (7.0, math.inf)])
    assert series_to_text(numbers, flag=False) == "5:1.235,1:,1:"
    assert series_to_text(Series(), flag=False) == ""
    back = series_from_text("1000:1,30:0,30:", flag=True)
    assert back is not None
    assert _samples(back) == [(1000.0, True), (1030.0, False), (1060.0, None)]
    empty = series_from_text("", flag=False)
    assert empty is not None
    assert not len(empty)


def _burn_kind(history: History) -> BurnKind:
    """The kind of one burn from 1 h to 2 h, nothing but VT's call or the rooms to tell it."""
    history.signals[Signal.FLAME] = Series([(0.0, False), (HOUR, True), (2 * HOUR, False)])
    summary = summarize(history, ParameterSet(), 0.0, 3 * HOUR)
    return summary.burns[0].kind


def _calling_room(calling: bool) -> dict[str, ZoneSeries]:
    return {"a": ZoneSeries("a", calling=Series([(0.0, calling)]))}


@pytest.mark.parametrize(
    ("vt_called", "rooms", "kind"),
    [
        (Series([(0.0, True)]), {}, BurnKind.CH),
        (Series([(0.0, False)]), {}, BurnKind.DHW),
        (Series([(0.0, False)]), _calling_room(True), BurnKind.DHW),
        (Series([(0.0, True)]), _calling_room(False), BurnKind.CH),
        (Series([(0.0, None)]), _calling_room(True), BurnKind.CH),
        (Series(), _calling_room(True), BurnKind.CH),
        (Series(), _calling_room(False), BurnKind.DHW),
        (Series(), {}, BurnKind.UNKNOWN),
    ],
    ids=[
        "helper_on",
        "helper_off",
        "helper_off_over_a_calling_room",
        "helper_on_over_a_quiet_room",
        "helper_unknown_the_rooms_decide",
        "no_helper_a_calling_room",
        "no_helper_a_quiet_room",
        "nothing",
    ],
)
def test_vts_call_tells_a_heating_burn_where_it_is_known(
    vt_called: Series[bool], rooms: dict[str, ZoneSeries], kind: BurnKind
) -> None:
    """I12.7b: a burn while VT's helper was on counts as heating, one while it was off as hot
    water — VT's own decision wins over the rooms where both exist; where the helper's state is
    not known, or no helper is set (monitoring only), the rooms decide as before."""
    assert _burn_kind(History(zones=rooms, vt_called=vt_called)) is kind


@pytest.mark.parametrize(
    ("vt_called", "asking", "kind"),
    [
        (Series([(0.0, False)]), Series([(0.0, True)]), BurnKind.CH),
        (Series([(0.0, False)]), Series([(0.0, False)]), BurnKind.DHW),
        (Series([(0.0, True)]), Series([(0.0, False)]), BurnKind.CH),
        (Series([(0.0, False)]), Series([(0.0, None)]), BurnKind.DHW),
        (Series(), Series([(0.0, True)]), BurnKind.CH),
        (Series(), Series([(0.0, False)]), BurnKind.UNKNOWN),
    ],
    ids=[
        "helper_off_a_circuit_asks",
        "helper_off_no_circuit_asks",
        "helper_on_no_circuit_asks",
        "helper_off_the_circuit_unknown",
        "no_helper_a_circuit_asks",
        "no_helper_no_circuit_asks",
    ],
)
def test_a_circuit_run_by_other_automation_asking_is_heating(
    vt_called: Series[bool], asking: Series[bool], kind: BurnKind
) -> None:
    """I12.18: a burn while a circuit run by other automation asks for heat counts as heating,
    whatever VT's call — it used to count as hot water while the helper was off. Otherwise VT's
    call decides as before; a circuit not asking tells nothing of VT's call."""
    history = History(vt_called=vt_called, circuits_asking={"switch.workshop": asking})
    assert _burn_kind(history) is kind


def test_vts_call_fills_the_demand_moment_by_moment() -> None:
    """VT's call where known, the rooms where it is not, for the demand and for the calls at
    each moment alike; with neither, nothing is known."""
    history = History(
        zones=_calling_room(True),
        vt_called=Series([(0.0, False), (10.0, None), (20.0, True)]),
    )
    for found in (history.zone_demand(0.0, 30.0), history.zone_calling(0.0, 30.0)):
        assert found is not None
        assert [found.value_at(t) for t in (5.0, 15.0, 25.0)] == [False, True, True]
    alone = History(vt_called=Series([(0.0, True)]))
    demand = alone.zone_demand(0.0, 30.0)
    assert demand is not None
    assert demand.value_at(5.0) is True
    assert History().zone_calling(0.0, 30.0) is None


def test_vts_call_is_copied_cut_and_backfilled_with_the_rest() -> None:
    """VT's call goes into the analysis' copy, is cut with the rolling history and takes the
    recorder's older states before its live ones."""
    history = History(vt_called=Series([(0.0, False), (20.0, True), (40.0, False)]))
    assert _samples(history.copy_window(15.0, 30.0).vt_called) == [(15.0, False), (20.0, True)]
    history.drop_before(30.0)
    assert _samples(history.vt_called) == [(20.0, True), (40.0, False)]
    history.prepend(History(vt_called=Series([(5.0, None), (10.0, False)])))
    assert _samples(history.vt_called) == [(5.0, None), (10.0, False), (20.0, True), (40.0, False)]


def test_the_circuits_asking_are_copied_cut_and_backfilled_with_the_rest() -> None:
    """I12.18: each circuit's asking goes into the analysis' copy, is cut with the rolling
    history and takes the recorder's older states before its live ones; one only the older
    history has is taken too."""
    history = History(circuits_asking={"a": Series([(0.0, False), (20.0, True), (40.0, False)])})
    copied = history.copy_window(15.0, 30.0).circuits_asking
    assert _samples(copied["a"]) == [(15.0, False), (20.0, True)]
    history.drop_before(30.0)
    assert _samples(history.circuits_asking["a"]) == [(20.0, True), (40.0, False)]
    older = History(circuits_asking={"a": Series([(10.0, False)]), "b": Series([(12.0, True)])})
    history.prepend(older)
    assert _samples(history.circuits_asking["a"]) == [(10.0, False), (20.0, True), (40.0, False)]
    assert _samples(history.circuits_asking["b"]) == [(12.0, True)]


# --- W33: the outdoor cut-off's spans leave "heat asked of the boiler" (W33-D14) ---------------
# ``History.outdoor_cutoff`` (a flag series, True while the cut-off held heating off) is the name
# the plan gives the series; where VT's helper says "on" while it holds, the boiler was not
# asked: ``zone_calling`` and ``zone_demand`` say so for the analyses.


def _calls(history: History) -> list[Series[bool] | None]:
    return [history.zone_calling(0.0, 100.0), history.zone_demand(0.0, 100.0)]


def test_vts_call_is_left_out_while_the_cutoff_holds() -> None:
    """VT calls from 0 to 100; the cut-off holds from 30 to 60: the call counts before and
    after, not within."""
    history = History(
        vt_called=Series([(0.0, True)]),
        outdoor_cutoff=Series([(0.0, False), (30.0, True), (60.0, False)]),
    )
    for found in _calls(history):
        assert found is not None
        assert found.value_at(10.0) is True
        assert found.value_at(45.0) is not True
        assert found.value_at(75.0) is True


def test_the_cutoff_holding_while_vt_does_not_call_changes_nothing() -> None:
    history = History(
        vt_called=Series([(0.0, False)]), outdoor_cutoff=Series([(0.0, False), (30.0, True)])
    )
    for found in _calls(history):
        assert found is not None
        assert found.value_at(10.0) is False
        assert found.value_at(45.0) is False


def test_a_calling_room_does_not_ask_the_boiler_while_the_cutoff_holds() -> None:
    """Mixed-up input: VT's helper on and a room's valve open, the cut-off holding — the boiler
    was asked for nothing; the rooms' fallback does not bring the call back."""
    history = History(
        zones=_calling_room(True),
        vt_called=Series([(0.0, True)]),
        outdoor_cutoff=Series([(0.0, False), (30.0, True), (60.0, False)]),
    )
    for found in _calls(history):
        assert found is not None
        assert found.value_at(45.0) is not True
        assert found.value_at(75.0) is True


def test_a_circuit_run_by_other_automation_asking_still_asks_under_the_cutoff() -> None:
    """It still heats (W33-D7): its request is a call whatever the cut-off does."""
    history = History(
        vt_called=Series([(0.0, True)]),
        outdoor_cutoff=Series([(0.0, True)]),
        circuits_asking={"switch.workshop": Series([(0.0, False), (40.0, True), (70.0, False)])},
    )
    for found in _calls(history):
        assert found is not None
        assert found.value_at(20.0) is not True
        assert found.value_at(50.0) is True
        assert found.value_at(80.0) is not True


def test_a_burn_while_the_cutoff_held_is_not_a_heating_burn() -> None:
    """VT's helper on and the cut-off holding: a burn then is not heat asked for — hot water, as
    with the helper off; without the series it counts as heating (today)."""
    plain = History(vt_called=Series([(0.0, True)]))
    assert _burn_kind(plain) is BurnKind.CH
    held = History(vt_called=Series([(0.0, True)]), outdoor_cutoff=Series([(0.0, True)]))
    assert _burn_kind(held) is not BurnKind.CH


def test_a_history_without_the_series_is_as_before() -> None:
    history = History(vt_called=Series([(0.0, True)]))
    assert len(history.outdoor_cutoff) == 0
    for found in _calls(history):
        assert found is not None
        assert found.value_at(45.0) is True


@pytest.mark.parametrize(
    "series",
    [
        Series[bool]([(0.0, None)]),  # unknown throughout
        Series[bool]([(1e12, True)]),  # dated far in the future
        Series[bool]([(0.0, 1)]),  # the wrong type: a number
        Series[bool]([(0.0, "yes")]),  # the wrong type: text
        Series[bool]([(0.0, math.nan)]),
    ],
    ids=["unknown", "future", "number", "text", "nan"],
)
def test_a_cutoff_series_that_tells_nothing_changes_nothing(series: Series[bool]) -> None:
    """Negative: missing, unknown, future-dated or wrongly typed — VT's call counts as today,
    no crash."""
    history = History(vt_called=Series([(0.0, True)]), outdoor_cutoff=series)
    for found in _calls(history):
        assert found is not None
        assert found.value_at(45.0) is True


def test_the_cutoff_series_is_copied_cut_and_backfilled_with_the_rest() -> None:
    history = History(outdoor_cutoff=Series([(0.0, False), (20.0, True), (40.0, False)]))
    assert _samples(history.copy_window(15.0, 30.0).outdoor_cutoff) == [(15.0, False), (20.0, True)]
    history.drop_before(30.0)
    assert _samples(history.outdoor_cutoff) == [(20.0, True), (40.0, False)]
    history.prepend(History(outdoor_cutoff=Series([(5.0, None), (10.0, False)])))
    assert _samples(history.outdoor_cutoff) == [
        (5.0, None),
        (10.0, False),
        (20.0, True),
        (40.0, False),
    ]


def test_the_cutoff_series_counts_in_the_histories_size() -> None:
    base = history_size(History())
    assert history_size(History(outdoor_cutoff=Series([(0.0, False), (5.0, True)]))) == base + 2


# --- I17.2 (F29): each entity's unit over time, as the plugin saw it ----------------------------


def test_a_recorded_state_is_read_in_the_unit_its_entity_stated_then() -> None:
    """F29 (J4 on qas 9924a54, T1): Home Assistant switched to US customary units and back. Its
    sensors' states recorded meanwhile are in °F, and a state read back without its attributes
    (I14.19) no longer says so: each is read in the unit its entity stated at that moment, as the
    plugin saw it live — the first one seen before anything was seen."""
    seen = UnitsSeen().note(100.0, "°C").note(200.0, "°F").note(300.0, "°C")
    at = [seen.unit_at(t) for t in (50.0, 100.0, 199.0, 200.0, 299.0, 300.0, 400.0)]
    assert at == ["°C", "°C", "°C", "°F", "°F", "°C", "°C"]
    assert seen.note(400.0, "°C") is seen  # the same unit again changes nothing
    assert seen.note(250.0, "°F").changes[-1] == (300.0, "°F")  # never before the last change
    # A start and a change at one moment: the start's unit still says what held before it.
    same_moment = UnitsSeen().note(100.0, "°C").note(100.0, "°F")
    assert [same_moment.unit_at(t) for t in (50.0, 100.0, 150.0)] == ["°C", "°F", "°F"]


def test_a_change_while_the_plugin_did_not_run_leaves_that_time_unknown() -> None:
    """The unit changed while the plugin was stopped or unloaded: when is not known, so from the
    last moment the plugin saw the old one to its start every state is unknown (``None``);
    before, the old unit; from its start, the new one. The same unit again, or nothing seen
    before, starts no gap."""
    seen = UnitsSeen().note(100.0, "°C").resumed(500.0, 900.0, "°F")
    assert [seen.unit_at(t) for t in (400.0, 600.0, 899.0, 900.0)] == ["°C", None, None, "°F"]
    same = UnitsSeen().note(100.0, "°C")
    assert same.resumed(500.0, 900.0, "°C") is same
    assert UnitsSeen().resumed(None, 900.0, "°C") == UnitsSeen().note(900.0, "°C")
    since_change = UnitsSeen().note(100.0, "°C").resumed(None, 900.0, "°F")
    assert since_change.unit_at(150.0) is None  # no moment seen: unknown since its last change


def test_the_units_seen_are_stored_and_kept_from_the_reach() -> None:
    """Stored as the main store keeps them, read back alike; only the change in force at the
    oldest moment read and the later ones are kept; anything unreadable is nothing seen."""
    seen = UnitsSeen().note(100.0, "°C").note(200.0, "°F").resumed(250.0, 300.0, "°C")
    assert UnitsSeen.from_stored(seen.to_stored()) == seen
    kept = seen.kept_from(220.0)
    assert kept == UnitsSeen(((200.0, "°F"), (250.0, None), (300.0, "°C")))
    assert [kept.unit_at(t) for t in (230.0, 260.0, 310.0)] == ["°F", None, "°C"]
    for raw in (None, "x", [[1.0]], [["a", "°C"]], [[1.0, 2]], [[math.nan, "°C"]]):
        assert UnitsSeen.from_stored(raw) == UnitsSeen()
    assert UnitsSeen.from_stored([[2.0, "°C"], [1.0, "°F"]]) == UnitsSeen()  # out of order
