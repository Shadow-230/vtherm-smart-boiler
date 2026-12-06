"""The boiler stops once the rooms are warm (I14.15, the owner's notes 27 and 30).

The principle (scope §3, 14): the rooms reach their setpoints and the boiler stops. Both
extremes are wrong — burning at the minimum around the clock because the rooms never get warm,
and some 30 starts an hour; a few starts an hour are fine. A boiler that runs long while rooms
take turns is fine; the same rooms calling without a break is not. This module only looks: three
figures for the user, from the history the monitor keeps — never a decision about heating, which
stays VT's (principle 12).

- **Since the boiler last stopped** (I20.1, the owner's decisions of 2026-12-06): a stop is the
  boiler resting — the flame not on while nothing has asked for heat (``core.long_run``'s
  ``asks_for_heat`` false: VT's call off, or the CH setpoint asking for none) for longer than one
  room-control period (``rest_period_s``). A flame-off while the call stands is the boiler
  cycling, never a stop: the boiler switches on and off when the load falls below its minimum
  output (DESNZ, HEM-VAL-05, 2023, p.4), and its own functions end a burn "before the heating
  demand has been satisfied" (Bennett, Elwell, Oreszczyn, 2019, p.15). Where the call is unknown
  through a pause that could be a stop, the plugin does not judge: unknown now, "at least"
  before — never a stop guessed, never a long run guessed. Unknown flame counts as not on: a
  stretch nothing is known of never lengthens a run. The 30 min used before had no source and
  is gone; the long burn keeps its own ``GAP_S``.
- **Heat not drawn**: where the user gives the boiler's anti-cycling time, a flame-off under a
  standing call longer than that time is named apart, never a stop: the boiler went out on its
  own limit, the flow at its maximum, before the rooms were satisfied (Bennett et al., 2019,
  p.15), "cycling upon its boiler thermostat" (EST/Gastec, 2009, p.79) — the water warmer than
  the rooms take. Counted over the run since the last stop.
- **Rooms that keep calling**: the boiler has not rested for ``KEEP_CALLING_S``, and a room was
  "calling" throughout — below its setpoint by ``BELOW_K`` or more, or at VT's full demand — never
  "its valve open": a room a PI controller holds at its setpoint opens part of the time, and VT
  counts it active all the time (`research/2026-11-29-i14-vt-facts.md`). Rooms taking turns name
  nothing.
- **How much of the day some room was active**, as VT shows it (its heater or valve active —
  VT's action, the nearest to how its central boiler counts devices that the plugin is handed),
  and how much of it VT called the boiler, where its helper is kept. VT's own thresholds and
  count are not in ``vtherm_api`` (0.9.0).

**The why** (I16.2): when "rooms keep calling" comes on, ``keep_calling_why`` takes the rooms
with their deficit and demand and since when each has called, the run, the outdoor and the
water, for the journal's entry; never at any other look. I20.1: it names a room whose
thermometer is quiet — VT's last measurement older than its thermostat's safety delay
(``core.quiet_thermometer``) — with its age.

Every value provisional (K4); where each comes from, beside it. No Home Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any, Protocol

from .history import History, ZoneSeries, combine
from .long_run import asks_for_heat
from .quiet_thermometer import thermometer_quiet
from .readings import READING_TOLERANCE_K, ZoneState
from .series import Segment, Series, duration_where, known_duration
from .signals import Signal
from .why import Fact, Row, Unit, Why, bounded

HOUR = 3600.0
# I20.1: one room-control period, the shortest rest that makes a stop. Room thermostats run TPI,
# which "varies the on/off times within a constant cycle period" (BRE, 2017, p.15), 6 cycles an
# hour for gas boilers: 10 min (BRE, 2017, p.34; Honeywell DT90 datasheet, p.6). While any room
# asks for some heat, a gap in the call is shorter than one period; a gap longer than one period
# means no room asked for a whole period — a rest. No source defines a stop or a time for it:
# derived from the TPI period, the owner's choice of 2026-12-06 (K4).
REST_MIN_S = 10 * 60.0
# A room calling this long while the boiler never stops is named: the plugin's choice — no source
# gives a duration (EN 12831's reheat tables are in the paid standard; Siemens and Honeywell give
# no optimum-start limit, Heatmiser suggests 3 h; research/2026-11-30-deep-monitor-values.md §4).
KEEP_CALLING_S = 6 * HOUR
# A room this far below its setpoint is short (the owner's decision of 2026-11-30): rooms swing
# more than 0.2 K under normal control — a thermostat's dead band is 0.5–1 °C (EST 2010), EN 215
# lets a radiator valve's hysteresis reach 1 K, EN 15316-2 counts 0.9–1.8 K (Seifert et al. 2015).
BELOW_K = 0.5
SHARE_S = 24 * HOUR  # the shares are over the last day
MIN_KNOWN_S = HOUR  # a share rests on at least this much known time


@dataclass(frozen=True, slots=True)
class StopLook:
    """Since the boiler last stopped: ``since_s`` (0 while stopped; ``None`` with the flame
    unknown now, or the call not known enough to judge), whether it is stopped now, and
    ``at_least`` where the history kept holds no stop, or the call is unknown through a pause
    before — the run is at least that long. ``heat_not_drawn``: the flame-offs under a standing
    call longer than the boiler's anti-cycling time in that run, and ``heat_not_drawn_s`` the
    longest of them; ``None`` without the time."""

    since_s: float | None = None
    stopped_now: bool | None = None
    at_least: bool = False
    heat_not_drawn: int | None = None
    heat_not_drawn_s: float | None = None


@dataclass(frozen=True, slots=True)
class StopsLook:
    """The three figures (I14.15): since the last stop; the rooms calling throughout the last
    ``KEEP_CALLING_S`` while the boiler never stopped; the shares of the last day with a room
    active and with VT calling (fractions; ``None`` without enough known time). ``rest_s``: the
    rest that made a stop (I20.1)."""

    stop: StopLook = StopLook()
    rooms_keep_calling: tuple[str, ...] = ()
    room_active_share: float | None = None
    vt_call_share: float | None = None
    rest_s: float = REST_MIN_S


def rest_period_s(cycles_s: Iterable[float | None], anti_cycling_s: float | None) -> float:
    """How long nothing must ask for heat, the flame not on, for a stop (I20.1): the longest of
    VT's longest cycle (``cycles_s``: the thermostats' ``cycle_min``, in seconds — their TPI
    period), ``REST_MIN_S``, and the boiler's anti-cycling time where the user gives it. Boilers
    lock the burner after each heating switch-off (Bennett, Elwell, Oreszczyn, 2019, p.4),
    Vaillant's for 20 min by default, 2–60 (ecoTEC plus manual, §10.1): a pause within that
    time may be the boiler's own lock, not a rest."""
    found = [REST_MIN_S]
    found += [cycle for cycle in cycles_s if cycle is not None and math.isfinite(cycle)]
    if anti_cycling_s is not None and math.isfinite(anti_cycling_s):
        found.append(anti_cycling_s)
    return max(found)


class Call(Protocol):
    """Whether anything asked the boiler for heat over time: ``True``, ``False`` or unknown
    (``None``), in stretches covering ``[start, end)``."""

    def segments(self, start: float, end: float) -> Iterable[Segment[bool]]: ...


@dataclass(frozen=True, slots=True)
class HistoryCall:
    """Whether anything asked for heat, from the series kept (I20.1): ``asks_for_heat`` at each
    change of VT's call, the CH setpoint and the rooms' targets and modes — the targets of the
    rooms heating only. Worked out only over the stretches asked for: the pauses."""

    vt_called: Series[bool]
    setpoint: Series[float]
    zones: tuple[ZoneSeries, ...]

    def segments(self, start: float, end: float) -> Iterator[Segment[bool]]:
        if end <= start:
            return
        inputs: list[Series[Any]] = [self.vt_called, self.setpoint]
        inputs += [series for zone in self.zones for series in (zone.target, zone.heating_enabled)]
        times = sorted({start, *(t for series in inputs for t in series.times_between(start, end))})
        for t0, t1 in pairwise([*times, end]):
            yield Segment(t0, t1, self.at(t0))

    def at(self, t: float) -> bool | None:
        targets = [
            zone.target.value_at(t)
            for zone in self.zones
            if zone.heating_enabled.value_at(t) is True
        ]
        return asks_for_heat(self.vt_called.value_at(t), self.setpoint.value_at(t), targets)


def history_call(history: History) -> HistoryCall | None:
    """The call from the history kept (I20.1): VT's call where its helper is kept; else the CH
    setpoint — the control's read-back under control without the boiler's own — against the
    heating rooms' targets. ``None`` where neither is kept: the plugin does not judge."""
    setpoint = history.signals.get(Signal.CH_SETPOINT)
    if setpoint is None:
        setpoint = history.setpoint_read_back  # under control without the boiler's own
    zones = tuple(zone for zone in history.zones.values() if len(zone.target))
    if not len(history.vt_called) and not (len(setpoint) and zones):
        return None
    return HistoryCall(history.vt_called, setpoint, zones)


@dataclass(frozen=True, slots=True)
class Pause:
    """One flame-off as the call stood through it: ``rest`` — nothing asked for longer than the
    rest period, a stop; ``unsure`` — the call not known where it could have been one;
    ``not_drawn_s`` — its longest stretch with the flame off under a standing call, where longer
    than the anti-cycling time (``None`` otherwise, or without the time)."""

    rest: bool
    unsure: bool
    not_drawn_s: float | None


def pause_in(
    flame: Series[bool],
    call: Call,
    start: float,
    end: float,
    rest_s: float,
    anti_cycling_s: float | None,
) -> Pause:
    """How the call stood through the flame-off ``[start, end)`` (``end`` after ``start``): a
    rest, unsure, heat not drawn — also for the breaks by cause (``core.breaks``, I20.2)."""
    lit = list(flame.segments(start, end))
    asked = list(call.segments(start, end))
    cuts = sorted({start, *(s.start for s in lit), *(s.start for s in asked)})
    resting = unsure = drawn = 0.0
    longest_rest = longest_unsure = longest_drawn = 0.0
    i = j = 0
    for t0, t1 in pairwise([*cuts, end]):
        while lit[i].end <= t0:
            i += 1
        while asked[j].end <= t0:
            j += 1
        span, on, wanted = t1 - t0, lit[i].value, asked[j].value
        resting = resting + span if wanted is False else 0.0
        unsure = unsure + span if wanted is not True else 0.0
        drawn = drawn + span if wanted is True and on is False else 0.0
        longest_rest = max(longest_rest, resting)
        longest_unsure = max(longest_unsure, unsure)
        longest_drawn = max(longest_drawn, drawn)
    not_drawn = anti_cycling_s is not None and longest_drawn > anti_cycling_s
    return Pause(
        longest_rest > rest_s, longest_unsure > rest_s, longest_drawn if not_drawn else None
    )


def since_last_stop(
    flame: Series[bool],
    call: Call | None,
    now: float,
    start: float,
    rest_s: float = REST_MIN_S,
    anti_cycling_s: float | None = None,
) -> StopLook:
    """How long since the boiler last rested (I20.1), within ``[start, now)``: the flame not on
    while nothing asked for heat (``call`` false) for longer than ``rest_s``; the rest ends as the
    flame comes back on. A flame-off under a standing call is the boiler cycling, and one with
    the call unknown where it could be a rest is not judged: unknown now, "at least" before.
    Before the first reading nothing is known: a run that reaches back there, or to ``start``,
    is "at least". ``call`` ``None``: nothing of it kept — unknown. ``anti_cycling_s``: the
    boiler's anti-cycling time where given — heat not drawn is told with it."""
    first = flame.first_time
    segments = list(flame.segments(start, now))
    if call is None or first is None or not segments or segments[-1].value is None:
        return StopLook()
    not_drawn: list[float] | None = None if anti_cycling_s is None else []
    pause_start = now
    pause_end: float | None = None  # the pause walked back through: the flame not on
    for segment in reversed(segments):
        if segment.value is True:
            if pause_end is not None:
                pause = pause_in(flame, call, pause_start, pause_end, rest_s, anti_cycling_s)
                if pause.rest:
                    return _run(now, pause_end, not_drawn)
                if pause.unsure:
                    return _unsure(now, pause_end, not_drawn)
                if not_drawn is not None and pause.not_drawn_s is not None:
                    not_drawn.append(pause.not_drawn_s)
            pause_end = None
            continue
        if segment.end <= first:  # before the first reading: nothing known
            break
        pause_start = segment.start
        pause_end = segment.end if pause_end is None else pause_end
    if pause_end is None:
        return _run(now, max(start, first), not_drawn, at_least=True)
    # A pause reaching back to the first reading or the history's start: a stop where its known
    # part holds a rest; otherwise how it began is not known.
    if pause_in(flame, call, pause_start, pause_end, rest_s, anti_cycling_s).rest:
        return _run(now, pause_end, not_drawn)
    return _unsure(now, pause_end, not_drawn)


def _run(now: float, end: float, not_drawn: list[float] | None, at_least: bool = False) -> StopLook:
    """The run since ``end``: stopped now where it is now."""
    if end >= now:
        return StopLook(0.0, True, heat_not_drawn=None if not_drawn is None else 0)
    return StopLook(
        now - end,
        False,
        at_least,
        None if not_drawn is None else len(not_drawn),
        max(not_drawn) if not_drawn else None,
    )


def _unsure(now: float, end: float, not_drawn: list[float] | None) -> StopLook:
    """A pause that may have been a rest: unknown where it lasts now; otherwise the run since it
    is "at least"."""
    if end >= now:
        return StopLook()
    return _run(now, end, not_drawn, at_least=True)


def _calling(state: ZoneState) -> bool:
    """A room short now: heating, and below its setpoint by ``BELOW_K`` or at full demand."""
    if state.heating_enabled is not True:
        return False
    deficit = state.deficit
    return (deficit is not None and deficit >= BELOW_K - READING_TOLERANCE_K) or state.fully_open


def calling_throughout(zone: ZoneSeries, start: float, end: float) -> bool:
    """The room calling at every change of its values within ``[start, end)``."""
    times = sorted({start, *(t for s in zone.series() for t in s.times_between(start, end))})
    return all(_calling(zone.state_at(t)) for t in times)


def _any(values: Sequence[bool | None]) -> bool | None:
    if any(v is True for v in values):
        return True
    if any(v is None for v in values):
        return None
    return False


def _share(series: Series[bool] | None, start: float, end: float) -> float | None:
    if series is None:
        return None
    known = known_duration(series, start, end)
    if known < MIN_KNOWN_S:
        return None
    return duration_where(series, start, end, lambda value: value is True) / known


def look_at_stops(
    history: History,
    now: float,
    start: float,
    rest_s: float = REST_MIN_S,
    anti_cycling_s: float | None = None,
) -> StopsLook:
    """The three figures from the history kept since ``start``; a stop is a rest longer than
    ``rest_s`` (``rest_period_s``), heat not drawn told with the boiler's ``anti_cycling_s``."""
    stop = since_last_stop(
        history.signal(Signal.FLAME), history_call(history), now, start, rest_s, anti_cycling_s
    )
    window = now - KEEP_CALLING_S
    rooms: tuple[str, ...] = ()
    if stop.stopped_now is False and stop.since_s is not None and stop.since_s >= KEEP_CALLING_S:
        rooms = tuple(
            sorted(
                zone_id
                for zone_id, zone in history.zones.items()
                if calling_throughout(zone, window, now)
            )
        )
    day = now - SHARE_S
    per_room: Mapping[str, Series[bool]] = {
        zone_id: zone.calling_between(day, now)
        for zone_id, zone in history.zones.items()
        if len(zone.calling) or len(zone.valve_open) or len(zone.on_percent)
    }
    active = combine(list(per_room.values()), day, now, _any) if per_room else None
    called = history.vt_called if len(history.vt_called) else None
    return StopsLook(stop, rooms, _share(active, day, now), _share(called, day, now), rest_s)


def calling_since(zone: ZoneSeries, start: float, end: float) -> float | None:
    """Since when the room has called without a break up to ``end``, within ``[start, end)``;
    ``None`` while it does not call."""
    times = sorted({start, *(t for s in zone.series() for t in s.times_between(start, end))})
    since: float | None = None
    for t in reversed(times):
        if not _calling(zone.state_at(t)):
            break
        since = t
    return since


def keep_calling_why(
    history: History,
    look: StopsLook,
    now: float,
    start: float,
    zones: Mapping[str, ZoneState],
    names: Mapping[str, str],
    emitters: Mapping[str, str],
    outdoor: float | None,
    flow: float | None,
    setpoint: float | None,
) -> Why | None:
    """The evidence when "rooms keep calling" comes on (I16.2): since when the boiler has not
    rested (I20.1), the outdoor, the water now (``flow``, ``setpoint``) and the rule's own
    numbers; each room named with its name, emitter, deficit and demand now (``zones``, else as
    the history kept it) and since when it has called without a break, within the history kept
    since ``start``; a quiet thermometer with its age (``quiet_for``). ``None`` while no room is
    named."""
    if not look.rooms_keep_calling:
        return None
    since = look.stop.since_s
    facts = (
        Fact("run_start", None if since is None else now - since, Unit.MOMENT),
        Fact("run_length", since, Unit.DURATION),
        Fact("outdoor", outdoor, Unit.TEMPERATURE),
        Fact("flow", flow, Unit.TEMPERATURE),
        Fact("setpoint", setpoint, Unit.TEMPERATURE),
        Fact("rule_calling", KEEP_CALLING_S, Unit.DURATION),
        Fact("rule_below", BELOW_K, Unit.DIFFERENCE),
        Fact("rule_rest", look.rest_s, Unit.DURATION),
    )
    rows: list[Row] = []
    for zone_id in look.rooms_keep_calling:
        series = history.zones.get(zone_id)
        state = zones.get(zone_id) or (series.state_at(now) if series is not None else None)
        demand = None if state is None else state.demand
        quiet = None if state is None else quiet_for(state, now)
        rows.append(
            Row(
                zone_id,
                names.get(zone_id, zone_id),
                (
                    Fact("emitter", emitters.get(zone_id), Unit.CODE),
                    Fact("deficit", None if state is None else state.deficit, Unit.DIFFERENCE),
                    Fact("demand", None if demand is None else 100.0 * demand, Unit.PERCENT),
                    Fact(
                        "since",
                        None if series is None else calling_since(series, start, now),
                        Unit.MOMENT,
                    ),
                    *(() if quiet is None else (Fact("quiet", quiet, Unit.DURATION),)),
                ),
            )
        )
    return bounded(Why(facts, tuple(rows)))


def quiet_for(state: ZoneState, now: float) -> float | None:
    """How long a room's thermometer has been quiet (I20.1, the owner's decision 7 of
    2026-12-06): the age of VT's last measurement where it is older than the thermostat's safety
    delay — VT's own rule with the user's own setting (``core.quiet_thermometer``); ``None`` for
    a fresh one, or where either is not known. No source gives a time of its own."""
    measured, delay = state.temperature_at, state.safety_delay_s
    if measured is None or delay is None:
        return None
    if not thermometer_quiet(measured_at=measured, now=now, delay_s=delay):
        return None
    age = abs(now - measured)
    return age if math.isfinite(age) else None
