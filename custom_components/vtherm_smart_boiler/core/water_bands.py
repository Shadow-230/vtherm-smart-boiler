"""The burns of a day by the water temperature they were set to (W53, W54): the evidence the
minimum flow temperature for mild weather is judged on (``core.lowest_water``).

A burn is looked at where it is complete, a heating burn, with no hot water known during it or at
its end, its setpoint at the start known and in a band (``BAND_LOW`` to ``BAND_HIGH``), heat known
to be called at its start or within ``CALL_TOLERANCE_S`` after it, and — in a house with more than
one water (W32) — the water the list's holder's throughout it (``HouseWaters.given``). It belongs
to the day it started in and to the band of ``BAND_WIDTH`` K its setpoint at the start lies in.

What is asked over its judged time — from its start to its end or to the monitor's short burn,
whichever is sooner — is that the setpoint is known and never more than ``SETPOINT_MOVED_K`` from
the start's, and that no hot water ran (not asked where the house has none; where "hot water active"
is mapped it is known throughout; else, where "heating active" is, heating was active from
``CALL_TOLERANCE_S`` after the start on, or at the end for a burn no longer than that). A burn of
the short burn's time or more that holds both is long, whatever ended it. A shorter one is short
where it holds both, heat was called throughout it and at its end, the flow at its end reached its
setpoint − ``ENDED_ON_TEMPERATURE_K``, the flow at its start was below the setpoint, and a calling
room that reports its opening had it known and at least ``OPEN_ENOUGH`` at every moment (rooms that
never report an opening exclude nothing; in a house with more than one water the main curve's rooms
alone tell it). Every other burn looked at is undecided: it says nothing for or against its band.
A burn the plugin's own hold ended (W61) is read as one VT's "off" ended; one that would still count
as short is left out whole.

A day keeps, per band, the burns counted (all three kinds), those short and those undecided, in two
lists: the main curve's burns (the CH setpoint signal, else the control's read-back) and those of
the hours another device held the boiler (the CH setpoint signal only), under the number of the
counting rule (``COUNTING_RULE``): what was stored under another reads as none and is counted
again.

Pure logic: no Home Assistant, no settings of the house beyond what the arguments say.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from .cycles import classify_burn, find_burns
from .history import History
from .metrics import CH_KINDS
from .monitor import MonitorOptions, dhw_inputs
from .parameters import ParameterSet
from .series import Series, duration_where
from .signals import Signal
from .water_source import DEVICE_WATER, MAIN_GROUP, HouseWaters

HOUR = 3600.0
# A band's width and ends, °C: ``BAND_LOW`` to ``BAND_HIGH``, even edges (provisional, K4).
BAND_WIDTH = 2
BAND_LOW = 10
BAND_HIGH = 90
# A short burn must have ended on temperature: the flow at its end at least its setpoint minus
# this, and where a calling zone reports its opening, one was at least this open throughout it.
ENDED_ON_TEMPERATURE_K = 1.0
OPEN_ENOUGH = 0.5
# The number of the counting rule a day's bands were made by (W54): what is stored under another
# is counted again.
COUNTING_RULE = 2
# Heat called only later than this after a burn's start leaves the burn out: reports come in any
# order, but a call that joins a burn later says nothing of why it began. Seconds.
CALL_TOLERANCE_S = 60.0
# A setpoint more than this from the one at the burn's start, within its judged time, moved: the
# burn is no evidence for its band. K.
SETPOINT_MOVED_K = 2.0
# Burns are found this far on each side of a day, so one across midnight is whole. It is
# ``daily.DAY_MARGIN_S``'s own value, kept here as ``daily`` imports this module.
SEARCH_MARGIN_S = 12 * HOUR
# The most burns a band can hold in a day: one a minute. Bands above it cannot be true.
MAX_PER_BAND = 1440

# What a burn looked at is: long, short, or undecided. A short or an undecided one is tallied at
# its own place after ``counted`` (a band's figures: counted, short, undecided).
_LONG, _SHORT, _UNDECIDED = 0, 1, 2


@dataclass(frozen=True, slots=True)
class WaterBand:
    """The burns of one day (or of several, summed) whose setpoint at the start lay in
    ``[low, low + BAND_WIDTH)``: ``counted`` of all three kinds — long, short and undecided —,
    of them ``short`` and ``undecided``."""

    low: int
    counted: int
    short: int
    undecided: int = 0

    @property
    def high(self) -> int:
        return self.low + BAND_WIDTH

    @property
    def least_short_share(self) -> float | None:
        """The share of the burns known short; ``None`` without any burn."""
        return None if self.counted == 0 else self.short / self.counted

    @property
    def most_short_share(self) -> float | None:
        """The share short if every undecided burn were; ``None`` without any burn."""
        return None if self.counted == 0 else (self.short + self.undecided) / self.counted


@dataclass(frozen=True, slots=True)
class WaterBands:
    """A day's bands, each list ordered by ``low``: ``main`` the main curve's burns, ``device``
    those of the hours another device held the boiler."""

    main: tuple[WaterBand, ...] = ()
    device: tuple[WaterBand, ...] = ()

    def to_stored(self) -> dict[str, Any]:
        """The form a day is stored in: the counting rule's number and, per list,
        ``[low, counted, short, undecided]`` for each band."""
        return {
            "rule": COUNTING_RULE,
            "main": [[b.low, b.counted, b.short, b.undecided] for b in self.main],
            "device": [[b.low, b.counted, b.short, b.undecided] for b in self.device],
        }

    @classmethod
    def from_stored(cls, raw: Any) -> WaterBands | None:
        """What ``to_stored`` gave; ``None`` for anything that cannot be true — not a mapping with
        both lists, a counting rule other than ``COUNTING_RULE`` or none (stored before it was
        kept), a band that is not four whole numbers, an odd or out-of-range edge, a count below
        zero, short and undecided together above counted, counted above ``MAX_PER_BAND``, or a
        band twice."""
        if not isinstance(raw, Mapping):
            return None
        rule = raw.get("rule")
        if not _whole(rule) or rule != COUNTING_RULE:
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
        if not isinstance(item, Sequence) or isinstance(item, str | bytes) or len(item) != 4:
            return None
        low, counted, short, undecided = item
        if not all(_whole(n) for n in (low, counted, short, undecided)):
            return None
        if low % BAND_WIDTH or not BAND_LOW <= low <= BAND_HIGH - BAND_WIDTH:
            return None
        if short < 0 or undecided < 0 or short + undecided > counted or counted > MAX_PER_BAND:
            return None
        found.append(WaterBand(low, counted, short, undecided))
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
    is not called (the evidence's side of the missing-data rule)."""
    if demand is None or demand.value_at(end) is not True:
        return False
    return all(part.value is True for part in demand.segments(start, end) if part.duration > 0)


def _called_early(demand: Series[bool] | None, start: float, end: float) -> bool:
    """Heat was known to be called at the burn's start or within ``CALL_TOLERANCE_S`` after it
    (never past the burn's end)."""
    if demand is None:
        return False
    limit = min(end, start + CALL_TOLERANCE_S)
    moments = [start, *demand.times_between(start, limit), limit]
    return any(demand.value_at(t) is True for t in moments)


def _known_throughout[T](
    series: Series[T], start: float, end: float, holds: Callable[[T], bool]
) -> bool:
    """``holds`` at every moment of ``[start, end)``, each one known."""
    return all(
        part.value is not None and holds(part.value)
        for part in series.segments(start, end)
        if part.duration > 0
    )


def _no_hot_water(
    hot_water: Series[bool] | None,
    heating: Series[bool] | None,
    start: float,
    end: float,
    has_dhw: bool,
) -> bool:
    """No hot water over ``[start, end)``, known. A house set as having no hot water is not asked.
    Where "hot water active" is mapped it is known and off throughout; where it is not and
    "heating active" is, heating was active from ``CALL_TOLERANCE_S`` after the start on (its
    report may follow the flame's) — for a burn no longer than that, true at its end (just
    before it). With neither signal mapped nothing is known to the contrary (as before W54)."""
    if has_dhw is False:
        return True
    if hot_water is not None:
        return _known_throughout(hot_water, start, end, lambda on: not on)
    if heating is not None:
        if end - start <= CALL_TOLERANCE_S:
            return _at_end(heating, end) is True
        return _known_throughout(heating, start + CALL_TOLERANCE_S, end, bool)
    return True


def _steady_setpoint(setpoints: Series[float], start: float, end: float, at_start: float) -> bool:
    """The setpoint is known over ``[start, end)`` and never more than ``SETPOINT_MOVED_K`` from
    ``at_start``."""
    return _known_throughout(
        setpoints, start, end, lambda value: abs(value - at_start) <= SETPOINT_MOVED_K
    )


def _open_enough(
    history: History,
    start: float,
    end: float,
    waters: HouseWaters,
    group: str | None,
    ever_reporting: frozenset[str],
) -> bool:
    """Valves as an input: where a zone calling during the burn has ever reported its opening
    (``ever_reporting``: its history holds one), one such zone had its opening known and at least
    ``OPEN_ENOUGH`` at every moment of the burn — a part not known fails, and a zone that
    reported none during the burn does not pass as one without a valve signal. Zones that never
    report an opening exclude nothing. ``group``: its rooms alone (W32), ``None``: every room."""
    reporting = [
        zone
        for zone in history.zones.values()
        if (group is None or waters.has(group, zone.zone_id))
        and zone.zone_id in ever_reporting
        and duration_where(zone.calling_between(start, end), start, end, bool) > 0
    ]
    if not reporting:
        return True
    return any(
        _known_throughout(zone.valve_open, start, end, lambda opening: opening >= OPEN_ENOUGH)
        for zone in reporting
    )


def _at_end[T](series: Series[T], end: float) -> T | None:
    """The value in force as a burn ended: the one holding just before its end, else one
    reported at it."""
    before = series.value_before(end)
    return before if before is not None else series.value_at(end)


def _flow_at_end(flow: Series[float], end: float) -> float | None:
    """The flow as a burn ended: the higher of the value holding just before its end and one
    reported with the flame going out — a reading and the flame's report may share a moment."""
    known = [value for value in (flow.value_before(end), flow.value_at(end)) if value is not None]
    return max(known) if known else None


def _flow_at_start(flow: Series[float], start: float) -> float | None:
    """The flow as a burn started: the lower of the value holding just before its start and one
    reported with the flame coming on."""
    known = [
        value for value in (flow.value_before(start), flow.value_at(start)) if value is not None
    ]
    return min(known) if known else None


def _is_short(
    setpoints: Series[float],
    at_start: float,
    start: float,
    end: float,
    demand: Series[bool] | None,
    flow: Series[float],
) -> bool:
    """A burn shorter than the short burn that held the judged time's two conditions: heat was
    called throughout and at its end, the flow at its end reached the setpoint − the margin, and
    the flow at its start was known and below the setpoint (water already that hot tells nothing
    of it)."""
    at_end = _at_end(setpoints, end)
    end_flow, start_flow = _flow_at_end(flow, end), _flow_at_start(flow, start)
    if at_end is None or end_flow is None or start_flow is None:
        return False
    return (
        _asked_throughout(demand, start, end)
        and end_flow >= at_end - ENDED_ON_TEMPERATURE_K
        and start_flow < at_start
    )


def count_water_bands(
    history: History,
    parameters: ParameterSet,
    start: float,
    end: float,
    options: MonitorOptions,
    waters: HouseWaters,
    known_until: float | None = None,
) -> WaterBands | None:
    """The heating burns that started in ``[start, end)`` and are looked at, by band of their
    setpoint at the start (see the module's text). Burns are found ``SEARCH_MARGIN_S`` on each
    side of the day, up to ``known_until`` — the moment the history reaches — and never short of
    ``end``: a burn still running then is not followed into the future and does not count.
    ``None`` where the flame or the flow is not mapped, or no setpoint is (the CH setpoint signal,
    or for the main curve the control's read-back)."""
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
    heating = history.signals.get(Signal.CH_ACTIVE)
    inputs = dhw_inputs(history, parameters, first, last, options)
    main_group = MAIN_GROUP if waters.several else None
    ever_reporting = frozenset(
        zone.zone_id
        for zone in history.zones.values()
        if any(sample.value is not None for sample in zone.valve_open)
    )
    short_burn_s = options.short_burn_s
    ours = history.tells_ended()  # W61
    # Per list and band: [counted, short, undecided].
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
        if not _called_early(demand, burn.start, burn.end):
            continue  # no heat called at its start: a frost burn that a call joins later
        judged_end = min(burn.end, burn.start + short_burn_s)
        clear = _no_hot_water(hot_water, heating, burn.start, judged_end, options.has_dhw)
        for name, setpoints, holder, group in (
            ("main", main_setpoints, MAIN_GROUP, main_group),
            ("device", device_setpoints, DEVICE_WATER, None),
        ):
            if setpoints is None:
                continue
            at_start = setpoints.value_at(burn.start)
            if at_start is None:
                continue
            low = band_low(at_start)
            if low is None:
                continue
            if not waters.given(history.water, holder, burn.start, burn.end):
                continue  # another circuit's water, or not known whose
            if not clear or not _steady_setpoint(setpoints, burn.start, judged_end, at_start):
                kind = _UNDECIDED
            elif burn.duration >= short_burn_s:
                kind = _LONG
            elif _is_short(
                setpoints, at_start, burn.start, burn.end, demand, flow
            ) and _open_enough(history, burn.start, burn.end, waters, group, ever_reporting):
                if ours is not None and ours(burn.start, burn.end):
                    continue  # the plugin's own hold ended it, not the water's temperature
                kind = _SHORT
            else:
                kind = _UNDECIDED
            figures = tallies[name].setdefault(low, [0, 0, 0])
            figures[0] += 1
            if kind != _LONG:
                figures[kind] += 1
    return WaterBands(
        tuple(WaterBand(low, *figures) for low, figures in sorted(tallies["main"].items())),
        tuple(WaterBand(low, *figures) for low, figures in sorted(tallies["device"].items())),
    )
