"""The burns of a day by the water temperature they were set to (W53): the evidence the minimum flow
temperature for mild weather is judged on (``core.lowest_water``).

A heating burn counts as it always did: it is complete, heat was called throughout it and at its
end — VT's call where its helper's state is known, else the rooms (I12.7b); a moment not known
leaves the burn out —, no hot water ran during it, it ended on temperature (the flow at its end at
least its setpoint − ``ENDED_ON_TEMPERATURE_K``), and — valves as an input — where a zone calling
during it reports its opening, one such zone was at least ``OPEN_ENOUGH`` open throughout it
(zones that report no opening exclude nothing). In a house with more than one water (W32) a burn
counts only where the water was the list's holder's throughout it (``HouseWaters.given``), and only
the main curve's rooms tell their opening.

New is where a counted burn goes: a band of ``BAND_WIDTH`` K of its setpoint at its start
(30–32 °C and so on, ``BAND_LOW`` to ``BAND_HIGH``), and a burn belongs to the day it started in. A
day keeps, per band, the burns counted and those shorter than the monitor's short burn, in two
lists: the main curve's burns (the CH setpoint signal, else the control's read-back) and those of
the hours another device held the boiler (the CH setpoint signal only). In a house with one water
the two hold the same, as far as their setpoints go.

Pure logic: no Home Assistant, no settings of the house beyond what the arguments say.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from .cycles import classify_burn, find_burns
from .history import History
from .metrics import CH_KINDS
from .monitor import MonitorOptions, dhw_inputs
from .parameters import ParameterSet
from .series import Series, duration_where, known_duration
from .signals import Signal
from .water_source import DEVICE_WATER, MAIN_GROUP, HouseWaters

HOUR = 3600.0
# A band's width and ends, °C: ``BAND_LOW`` to ``BAND_HIGH``, even edges (provisional, K4).
BAND_WIDTH = 2
BAND_LOW = 10
BAND_HIGH = 90
# A burn counts only if it ended on temperature: the flow at its end at least its setpoint minus
# this, and where a calling zone reports its opening, one was at least this open throughout it.
ENDED_ON_TEMPERATURE_K = 1.0
OPEN_ENOUGH = 0.5
# Burns are found this far on each side of a day, so one across midnight is whole. It is
# ``daily.DAY_MARGIN_S``'s own value, kept here as ``daily`` imports this module.
SEARCH_MARGIN_S = 12 * HOUR
# The most burns a band can hold in a day: one a minute. Bands above it cannot be true.
MAX_PER_BAND = 1440


@dataclass(frozen=True, slots=True)
class WaterBand:
    """The burns of one day (or of several, summed) whose setpoint at the start lay in
    ``[low, low + BAND_WIDTH)``: those counted, and of them those short."""

    low: int
    counted: int
    short: int

    @property
    def high(self) -> int:
        return self.low + BAND_WIDTH


@dataclass(frozen=True, slots=True)
class WaterBands:
    """A day's bands, each list ordered by ``low``: ``main`` the main curve's burns, ``device``
    those of the hours another device held the boiler."""

    main: tuple[WaterBand, ...] = ()
    device: tuple[WaterBand, ...] = ()

    def to_stored(self) -> dict[str, list[list[int]]]:
        """The form a day is stored in: per list, ``[low, counted, short]`` for each band."""
        return {
            "main": [[b.low, b.counted, b.short] for b in self.main],
            "device": [[b.low, b.counted, b.short] for b in self.device],
        }

    @classmethod
    def from_stored(cls, raw: Any) -> WaterBands | None:
        """What ``to_stored`` gave; ``None`` for anything that cannot be true — not a mapping with
        both lists, a band that is not three whole numbers, an odd or out-of-range edge, a count
        below zero, short above counted, above ``MAX_PER_BAND``, or a band twice."""
        if not isinstance(raw, Mapping):
            return None
        main, device = _read_list(raw.get("main")), _read_list(raw.get("device"))
        if main is None or device is None:
            return None
        return cls(main, device)


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _read_list(raw: Any) -> tuple[WaterBand, ...] | None:
    if not isinstance(raw, Sequence) or isinstance(raw, str | bytes):
        return None
    found: list[WaterBand] = []
    for item in raw:
        if not isinstance(item, Sequence) or isinstance(item, str | bytes) or len(item) != 3:
            return None
        low, counted, short = item
        if not all(_whole(n) for n in (low, counted, short)):
            return None
        if low % BAND_WIDTH or not BAND_LOW <= low <= BAND_HIGH - BAND_WIDTH:
            return None
        if not 0 <= short <= counted <= MAX_PER_BAND:
            return None
        found.append(WaterBand(low, counted, short))
    found.sort(key=lambda band: band.low)
    if any(a.low == b.low for a, b in pairwise(found)):
        return None
    return tuple(found)


def band_low(setpoint: float) -> int | None:
    """The lower edge of the band a setpoint is in; ``None`` for one that is not a number or lies
    outside ``BAND_LOW`` to ``BAND_HIGH``. The setpoint is taken to 0.1 °C first, so 31.99999 (a
    conversion from °F) is in 32–34."""
    if not math.isfinite(setpoint):
        return None
    setpoint = round(setpoint, 1)
    if not BAND_LOW <= setpoint < BAND_HIGH:
        return None
    return BAND_LOW + BAND_WIDTH * math.floor((setpoint - BAND_LOW) / BAND_WIDTH)


def _asked_throughout(demand: Series[bool] | None, start: float, end: float) -> bool:
    """Heat was called at every moment of the burn and at its end — VT's call where its
    helper's state is known, else the rooms (I12.7b) —, each moment known: an unknown one
    leaves the burn out (the evidence's side of the missing-data rule)."""
    if demand is None or demand.value_at(end) is not True:
        return False
    return all(part.value is True for part in demand.segments(start, end) if part.duration > 0)


def _open_enough(
    history: History, start: float, end: float, waters: HouseWaters, group: str | None
) -> bool:
    """Valves as an input: where a zone calling during the burn reports its opening, one such
    zone was at least ``OPEN_ENOUGH`` open at every known moment of it; zones that report no
    opening exclude nothing. ``group``: its rooms alone (W32), ``None``: every room."""
    reporting = [
        zone
        for zone in history.zones.values()
        if (group is None or waters.has(group, zone.zone_id))
        and duration_where(zone.calling_between(start, end), start, end, bool) > 0
        and known_duration(zone.valve_open, start, end) > 0
    ]
    if not reporting:
        return True
    return any(
        duration_where(zone.valve_open, start, end, lambda opening: opening < OPEN_ENOUGH) == 0
        for zone in reporting
    )


def _at_end(series: Series[float], end: float) -> float | None:
    """The value in force as a burn ended: the one holding just before its end, else one
    reported at it."""
    before = series.value_before(end)
    return before if before is not None else series.value_at(end)


def _flow_at_end(flow: Series[float], end: float) -> float | None:
    """The flow as a burn ended: the higher of the value holding just before its end and one
    reported with the flame going out — a reading and the flame's report may share a moment."""
    known = [value for value in (flow.value_before(end), flow.value_at(end)) if value is not None]
    return max(known) if known else None


def count_water_bands(
    history: History,
    parameters: ParameterSet,
    start: float,
    end: float,
    options: MonitorOptions,
    waters: HouseWaters,
    known_until: float | None = None,
) -> WaterBands | None:
    """The counted heating burns that started in ``[start, end)``, by band of their setpoint at
    the start (see the module's text). Burns are found ``SEARCH_MARGIN_S`` on each side of the day,
    up to ``known_until`` — the moment the history reaches — and never short of ``end``: a burn
    still running then is not followed into the future and does not count. ``None`` where the
    flame or the flow is not mapped, or no setpoint is (the CH setpoint signal, or for the main
    curve the control's read-back)."""
    if not (history.is_mapped(Signal.FLAME) and history.is_mapped(Signal.FLOW)):
        return None
    device_setpoints = history.signals.get(Signal.CH_SETPOINT)
    main_setpoints = device_setpoints
    if main_setpoints is None and len(history.setpoint_read_back):
        main_setpoints = history.setpoint_read_back
    if main_setpoints is None:
        return None
    first = start - SEARCH_MARGIN_S
    last = end + SEARCH_MARGIN_S
    if known_until is not None:
        last = max(end, min(last, known_until))
    flame, flow = history.signal(Signal.FLAME), history.signal(Signal.FLOW)
    demand = history.zone_calling(first, last)
    hot_water = history.signals.get(Signal.DHW_ACTIVE)
    inputs = dhw_inputs(history, parameters, first, last, options)
    main_group = MAIN_GROUP if waters.several else None
    tallies: dict[str, dict[int, list[int]]] = {"main": {}, "device": {}}
    for burn in find_burns(flame, first, last):
        if not start <= burn.start < end:
            continue  # a burn belongs to the day it started in
        if not burn.complete or classify_burn(burn, inputs).kind not in CH_KINDS:
            continue
        if hot_water is not None and (
            duration_where(hot_water, burn.start, burn.end, bool) > 0
            or hot_water.value_at(burn.end) is True
        ):
            continue  # hot water ran: the burn may have ended for it
        if not _asked_throughout(demand, burn.start, burn.end):
            continue  # ended by the zones' demand, or the demand not known
        end_flow = _flow_at_end(flow, burn.end)
        if end_flow is None:
            continue
        short = burn.duration < options.short_burn_s
        for name, setpoints, holder, group in (
            ("main", main_setpoints, MAIN_GROUP, main_group),
            ("device", device_setpoints, DEVICE_WATER, None),
        ):
            if setpoints is None:
                continue
            at_start, at_end = setpoints.value_at(burn.start), _at_end(setpoints, burn.end)
            if at_start is None or at_end is None:
                continue
            if end_flow < at_end - ENDED_ON_TEMPERATURE_K:
                continue  # not ended on temperature: a flame lost, or stopped by something else
            low = band_low(at_start)
            if low is None:
                continue
            if not waters.given(history.water, holder, burn.start, burn.end):
                continue  # another circuit's water, or not known whose
            if not _open_enough(history, burn.start, burn.end, waters, group):
                continue  # throttled emitters, not the water's floor
            figures = tallies[name].setdefault(low, [0, 0])
            figures[0] += 1
            figures[1] += 1 if short else 0
    return WaterBands(
        tuple(WaterBand(low, *figures) for low, figures in sorted(tallies["main"].items())),
        tuple(WaterBand(low, *figures) for low, figures in sorted(tallies["device"].items())),
    )
