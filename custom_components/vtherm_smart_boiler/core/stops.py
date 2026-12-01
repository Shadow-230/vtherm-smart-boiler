"""The boiler stops once the rooms are warm (I14.15, the owner's notes 27 and 30).

The principle (scope §3, 14): the rooms reach their setpoints and the boiler stops. Both
extremes are wrong — burning at the minimum around the clock because the rooms never get warm,
and some 30 starts an hour; a few starts an hour are fine. A boiler that runs long while rooms
take turns is fine; the same rooms calling without a break is not. This module only looks: three
figures for the user, from the history the monitor keeps — never a decision about heating, which
stays VT's (principle 12).

- **Since the boiler last stopped**: a stop is the flame not on for ``STOP_S`` or more — a
  shorter pause is the burner cycling (``core.long_run``'s ``GAP_S``). Unknown flame counts as a
  pause too: a stretch nothing is known of never lengthens a run.
- **Rooms that keep calling**: the boiler has not stopped for ``KEEP_CALLING_S``, and a room was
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
water, for the journal's entry; never at any other look.

Every value provisional (K4); where each comes from, beside it. No Home Assistant imports.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .history import History, ZoneSeries, combine
from .long_run import GAP_S
from .readings import READING_TOLERANCE_K, ZoneState
from .series import Series, duration_where, known_duration
from .signals import Signal
from .why import Fact, Row, Unit, Why, bounded

HOUR = 3600.0
STOP_S = GAP_S  # the flame not on this long is a stop; shorter, the burner cycling (K4)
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
    unknown now), whether it is stopped now, and ``at_least`` where the history kept holds no
    stop — the run is at least that long."""

    since_s: float | None = None
    stopped_now: bool | None = None
    at_least: bool = False


@dataclass(frozen=True, slots=True)
class StopsLook:
    """The three figures (I14.15): since the last stop; the rooms calling throughout the last
    ``KEEP_CALLING_S`` while the boiler never stopped; the shares of the last day with a room
    active and with VT calling (fractions; ``None`` without enough known time)."""

    stop: StopLook = StopLook()
    rooms_keep_calling: tuple[str, ...] = ()
    room_active_share: float | None = None
    vt_call_share: float | None = None


def since_last_stop(flame: Series[bool], now: float, start: float) -> StopLook:
    """How long since the flame was last not on for ``STOP_S`` or more, within ``[start, now)``.
    Before the first reading nothing is known: a run that reaches back there, or to ``start``,
    is "at least"."""
    first = flame.first_time
    segments = list(flame.segments(start, now))
    if not segments or segments[-1].value is None:
        return StopLook()
    pause = 0.0  # the pause walked back through: the flame not on
    pause_end: float | None = None
    for segment in reversed(segments):
        if segment.value is True:
            if pause_end is not None and pause >= STOP_S:
                return _stop_found(pause_end, now)
            pause, pause_end = 0.0, None
            continue
        if first is None or segment.end <= first:  # before the first reading: nothing known
            break
        pause += segment.duration
        pause_end = segment.end if pause_end is None else pause_end
    if pause_end is not None and pause >= STOP_S:
        return _stop_found(pause_end, now)
    edge = pause_end if pause_end is not None else max(start, first or start)
    return StopLook(now - edge, False, at_least=True)


def _stop_found(end: float, now: float) -> StopLook:
    if end >= now:
        return StopLook(0.0, True)
    return StopLook(now - end, False)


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


def look_at_stops(history: History, now: float, start: float) -> StopsLook:
    """The three figures from the history kept since ``start``."""
    stop = since_last_stop(history.signal(Signal.FLAME), now, start)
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
    return StopsLook(stop, rooms, _share(active, day, now), _share(called, day, now))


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
    stopped, the outdoor, the water now (``flow``, ``setpoint``) and the rule's own numbers; each
    room named with its name, emitter, deficit and demand now (``zones``, else as the history
    kept it) and since when it has called without a break, within the history kept since
    ``start``. ``None`` while no room is named."""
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
    )
    rows: list[Row] = []
    for zone_id in look.rooms_keep_calling:
        series = history.zones.get(zone_id)
        state = zones.get(zone_id) or (series.state_at(now) if series is not None else None)
        demand = None if state is None else state.demand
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
                ),
            )
        )
    return bounded(Why(facts, tuple(rows)))
