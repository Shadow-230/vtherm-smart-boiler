"""Each burner break by its cause, counted by outdoor band (I20.2, the owner's decision 2 of
2026-12-06: "group the breaks by the outdoor temperature, since we have the sensor").

A break is the flame off between two burns of the history kept (8 days); one still going on is
counted once the flame comes back, as its cause is not settled before. Each is classed by what
ended the burn before it, as the publications say:

- **a rest** (``REST``): nothing asked for heat for longer than one room-control period
  (``core.stops.rest_period_s``) — I20.1's stop: the rooms warm, the boiler resting;
- **the boiler cycling under a standing call**: heat was asked as the flame went out, so the
  boiler's own control ended the burn. Cycling is the boiler switching on and off when the load
  falls below its minimum output (DESNZ, HEM-VAL-05, 2023, p.4); its own functions end a burn
  "before the heating demand has been satisfied", the flow at its maximum (Bennett, Elwell,
  Oreszczyn, 2019, p.15). Split by the rooms at the flame-off (the owner, 2026-12-06), by
  ``core.stops``'s calling test:

  - **rooms short** (``CYCLING_ROOMS_SHORT``): a heating room below its target by ``BELOW_K``
    or more, or at VT's full demand — the water too cold for the boiler to run without breaks:
    at this water temperature the radiators cannot take the boiler's minimum output (the
    demand below the minimum output, DESNZ; EN 442's power law: a radiator's output falls with
    the water's excess temperature over the room);
  - **rooms at their setpoint** (``CYCLING_AT_SETPOINT``): every room known and none short — the
    water warmer than the rooms need;
  - a room not known at the flame-off (its mode, or its temperature or target where it heats and
    is not at full demand) and none short, or no room kept: the rooms unknown — the break is
    counted as ``UNKNOWN``, never one of the two;
- **a short gap in the call** (``SHORT_GAP``): the call ended with the flame, and came back
  within one period — room-control cycling, which "varies the on/off times within a constant
  cycle period" (BRE, 2017, p.15);
- **hot water** (``HOT_WATER``): the burn before heated hot water, or the hot-water signal was on
  as the flame went out — not a heating break. A rest after it is a rest: the boiler rested,
  as I20.1 counts it;
- **a restart** (``RESTART``): the break overlaps a time the plugin was not running — Home
  Assistant stopped or crashed (P-95). A reload, which the recorder runs through, is classed by
  the call like any other break;
- **a restart of the boiler's interface** (``INTERFACE_RESTART``, I22.19): the flame went out
  as control's restart indicator showed the interface restarting — from 5 min before to 1 min
  after (``core.interface_restart.made_the_stop``) — whatever the call and the flame did
  meanwhile: the stop it made, not the boiler cycling. Home Assistant's own restart comes first;
- **unknown** (``UNKNOWN``): the flame unknown within the break (whether it came on meanwhile is
  not known), the call not kept or unknown as the flame went out, or unknown long enough to
  hide a rest — the plugin does not judge (I20.1).

Where the outdoor cut-off held heating off while VT called (W33-D14), no heat was asked: the call
is read through ``History.heat_asked``, so a pause there is a rest, not the boiler cycling and not
a gap in the call. A break the plugin's other holds (W61) began, ending the burn before it, is left
out whole, with no cause and no count: it is neither the boiler's nor the rooms'. One of the
boiler's or of VT's own in which a hold kept wanted heat back later is a rest where its time outside
the holds already makes it one — the rooms warm again in the morning, the hold at its end —, and
left out otherwise. An idle hold, nobody wanting heat, changes nothing. So while the limit holds
wanted heat back and the boiler heats for a circuit with a way of its own for the water, that
circuit's breaks are left out too, its starts counted all the same: the history does not tell whose
burn a break ended, and judged by the rooms held back it would read as water too cold.

The least pause after heating (W4) never ends a burn and leaves no break out: a break with one in it
is classed as without it. Heat wanted in the pause is a call, and a flame going out once the pause
has begun went out by the plugin's own command: the call had ended, so it is no boiler cycling.

Each break is counted in the outdoor band (``core.season.band_of``, the bands the diagnosis
already weighs by) of the outdoor reading as the flame went out; no reading, not a number or
outside the outdoor sensor's plausible range: the row of no outdoor. Beside, the flame's time on
in each band, at each moment's outdoor — the form of the CEE field study (Landry et al., 2016,
Table 4: burner on-time and cycles per hour by outdoor bin). The band holding the crossover is
marked: ASHRAE 103's balance point, "the outdoor temperature above which the modulating
equipment is capable of providing the building heating load requirement at the minimum or low
input rate" (NISTIR 6913, p.19).

**What leads** (the diagnosis's load reason): the boiler cycling with a room short, whatever the
outdoor — the water too cold; cycling with the rooms at their setpoint above the crossover — mild
days; at or below it — the boiler could come down to the house's need there, so the water is
warmer than the rooms need (the boiler "cycling upon its boiler thermostat", EST/Gastec, 2009,
p.79); the rests and short gaps — the rooms' control ended the call (BRE, 2017, p.15). The group
with the most breaks leads; a tie, or no break of any, names none — the plugin's choice: no
publication sets how many breaks a cause needs. Each cycling break with the rooms at their
setpoint is placed by its own reading against the crossover. Hot water, restarts — Home
Assistant's and the interface's — and unknown take no part. In a house with more than one water
(W32) "too warm" and "too cold" are said only of one: of the main curve's, by its rooms, or of the
device's while control did not hold the boiler — where most of the breaks that lead so ended a
burn on that water, and lead among its own; elsewhere nothing leads. The counts shown are the
boiler's, whoever's the water.

Information only: nothing here decides heating, which stays VT's (principle 12). No Home
Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import pairwise
from typing import Any

from .cycles import ClassifiedBurn
from .history import HELD_BY_LIMIT, History, HoldKind, ZoneSeries
from .interface_restart import made_the_stop
from .metrics import DHW_KINDS
from .season import BAND_K, band_of
from .series import Series, duration_where
from .signals import SIGNAL_SPECS, Signal
from .stops import REST_MIN_S, Call, history_call, pause_in, room_short
from .water_source import DEVICE_WATER, MAIN_GROUP, ONE_WATER, HouseWaters

HOUR = 3600.0


class BreakCause(StrEnum):
    REST = "rest"  # nothing asked for heat longer than one room-control period
    # The boiler went out under a standing call: a heating room short, or every room at its
    # setpoint.
    CYCLING_ROOMS_SHORT = "cycling_rooms_short"
    CYCLING_AT_SETPOINT = "cycling_at_setpoint"
    SHORT_GAP = "short_gap"  # the call ended and came back within one period
    HOT_WATER = "hot_water"
    RESTART = "restart"  # the plugin was not running
    INTERFACE_RESTART = "interface_restart"  # I22.19: the boiler's interface restarting
    UNKNOWN = "unknown"


class Lead(StrEnum):
    MILD_DAYS = "mild_days"  # the boiler cycling, the rooms at their setpoint, above the crossover
    WARM_WATER = "warm_water"  # ... at or below it: the water warmer than the rooms need
    COLD_WATER = "cold_water"  # the boiler cycling with a room short: the water too cold
    ROOMS = "rooms"  # the rests and short gaps: the rooms' control
    # W32: the water's two in a house with more than one water, by the main curve's water alone.
    WARM_WATER_MAIN_CURVE = "warm_water_main_curve"
    COLD_WATER_MAIN_CURVE = "cold_water_main_curve"


@dataclass(frozen=True, slots=True)
class Break:
    """One flame-off between two burns: when the flame went out and came back, its cause, and
    the outdoor reading as it went out (``None``: none plausible)."""

    start: float
    end: float
    cause: BreakCause
    outdoor: float | None


def outdoor_reading(outdoor: Series[float], t: float) -> float | None:
    """The outdoor at ``t`` where it is a plausible reading of the outdoor sensor (−60 to
    60 °C, ``core.signals``); else ``None``."""
    value = outdoor.value_at(t)
    if not isinstance(value, int | float) or isinstance(value, bool):
        return None
    value = float(value)
    return value if SIGNAL_SPECS[Signal.OUTDOOR].plausible(value) else None


def _band(value: object) -> int | None:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return None
    if not SIGNAL_SPECS[Signal.OUTDOOR].plausible(float(value)):
        return None
    return band_of(float(value))


def classify_breaks(
    flame: Series[bool],
    burns: Sequence[ClassifiedBurn],
    call: Call | None,
    outdoor: Series[float],
    start: float,
    end: float,
    rest_s: float = REST_MIN_S,
    *,
    dhw: Series[bool] | None = None,
    down: Sequence[tuple[float, float]] = (),
    rooms: Sequence[ZoneSeries] = (),
    restarts: Sequence[float] = (),
    holds: Series[str] | None = None,
) -> tuple[Break, ...]:
    """Each break between two of ``burns`` (every kind, as found from ``flame``) within
    ``[start, end)``, by its cause (the module): ``call`` whether anything asked for heat
    (``None``: none of it kept), ``rest_s`` the rest that makes a stop, ``dhw`` the hot-water
    signal where mapped, ``down`` the ``[from, to)`` intervals the plugin was not running,
    ``rooms`` the rooms kept (none: the rooms unknown), ``restarts`` when the boiler's
    interface restarted (I22.19), ``holds`` the plugin's own holds, for the least pause (W4)."""
    ordered = sorted(
        (b for b in burns if b.burn.end > start and b.burn.start < end),
        key=lambda b: b.burn.start,
    )
    found: list[Break] = []
    for before, after in pairwise(ordered):
        off, on = before.burn.end, after.burn.start
        if on <= off or off < start or on > end:
            continue
        paused = holds is not None and holds.value_at(off) == HoldKind.PAUSE
        cause = _cause(flame, before, call, off, on, rest_s, dhw, down, rooms, restarts, paused)
        found.append(Break(off, on, cause, outdoor_reading(outdoor, off)))
    return tuple(found)


def _cause(
    flame: Series[bool],
    before: ClassifiedBurn,
    call: Call | None,
    off: float,
    on: float,
    rest_s: float,
    dhw: Series[bool] | None,
    down: Sequence[tuple[float, float]],
    rooms: Sequence[ZoneSeries],
    restarts: Sequence[float] = (),
    paused: bool = False,
) -> BreakCause:
    if any(since < on and until > off for since, until in down):
        return BreakCause.RESTART
    if made_the_stop(restarts, off):
        return BreakCause.INTERFACE_RESTART  # I22.19: whatever the flame did meanwhile
    if any(segment.value is not False for segment in flame.segments(off, on)):
        return BreakCause.UNKNOWN  # whether the flame came on meanwhile is not known
    hot = before.kind in DHW_KINDS or (dhw is not None and dhw.value_before(off) is True)
    if call is None:
        return BreakCause.HOT_WATER if hot else BreakCause.UNKNOWN
    pause = pause_in(call, off, on, rest_s)
    if pause.rest:
        return BreakCause.REST
    if hot:
        return BreakCause.HOT_WATER
    if pause.unsure:
        return BreakCause.UNKNOWN
    # W4: in the least pause the plugin had turned heating off already: the call had ended.
    at_off = False if paused else next(iter(call.segments(off, on))).value
    if at_off is True:
        short = rooms_short(rooms, off)
        if short is True:
            return BreakCause.CYCLING_ROOMS_SHORT
        if short is False:
            return BreakCause.CYCLING_AT_SETPOINT
        return BreakCause.UNKNOWN  # the rooms unknown: not judged
    if at_off is False:
        return BreakCause.SHORT_GAP
    return BreakCause.UNKNOWN


def rooms_short(rooms: Sequence[ZoneSeries], t: float) -> bool | None:
    """Whether a heating room was short at ``t`` (``core.stops.room_short``): one is enough;
    none short and every room known: ``False``; else — a room unknown, or no room — ``None``."""
    found = [room_short(room.state_at(t)) for room in rooms]
    if any(short is True for short in found):
        return True
    if not found or any(short is None for short in found):
        return None
    return False


@dataclass(frozen=True, slots=True)
class BandBreaks:
    """One outdoor band (its lower end, °C; ``None``: no outdoor): the flame's time on in it
    and its breaks by cause; ``crossover``: the band holds the crossover."""

    band: int | None
    burn_s: float = 0.0
    rest: int = 0
    cycling_rooms_short: int = 0
    cycling_at_setpoint: int = 0
    short_gap: int = 0
    hot_water: int = 0
    restart: int = 0
    interface_restart: int = 0  # I22.19
    unknown: int = 0
    crossover: bool = False

    @property
    def total(self) -> int:
        return (
            self.rest
            + self.cycling_rooms_short
            + self.cycling_at_setpoint
            + self.short_gap
            + self.hot_water
            + self.restart
            + self.interface_restart
            + self.unknown
        )

    def to_dict(self) -> dict[str, Any]:
        """As the diagnosis's sensor and the diagnostics keep it: the band's ends in °C, its
        burning hours to 0.1 h, its counts, and whether it holds the crossover."""
        return {
            "low": self.band,
            "high": None if self.band is None else self.band + BAND_K,
            "burn_h": round(self.burn_s / HOUR, 1),
            "rest": self.rest,
            "cycling_rooms_short": self.cycling_rooms_short,
            "cycling_at_setpoint": self.cycling_at_setpoint,
            "short_gap": self.short_gap,
            "hot_water": self.hot_water,
            "restart": self.restart,
            "interface_restart": self.interface_restart,
            "unknown": self.unknown,
            "crossover": self.crossover,
        }


@dataclass(frozen=True, slots=True)
class BreakBands:
    """The breaks of the history kept by outdoor band — coldest first, no outdoor last — over
    ``span_s`` (from the flame's first reading); the crossover (°C, where known), the boiler
    cycling breaks with the rooms at their setpoint above it and at or below it, those with a
    room short (any outdoor), the rests and short gaps, and what leads."""

    bands: tuple[BandBreaks, ...] = ()
    span_s: float = 0.0
    crossover: float | None = None
    cycling_above: int = 0
    cycling_below: int = 0
    rooms: int = 0
    lead: Lead | None = None
    cycling_rooms_short: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "span_h": round(self.span_s / HOUR, 1),
            "crossover": None if self.crossover is None else round(self.crossover, 1),
            "lead": None if self.lead is None else self.lead.value,
            "cycling_above": self.cycling_above,
            "cycling_below": self.cycling_below,
            "cycling_rooms_short": self.cycling_rooms_short,
            "rooms": self.rooms,
            "bands": [band.to_dict() for band in self.bands],
        }


def break_bands(
    breaks: Iterable[Break],
    flame: Series[bool],
    outdoor: Series[float],
    start: float,
    end: float,
    crossover: float | None,
) -> BreakBands:
    """The breaks counted by outdoor band, the flame's time on in each over ``[start, end)``,
    the band holding ``crossover`` marked — kept even where empty — and what leads."""
    crossover = crossover if crossover is not None and math.isfinite(crossover) else None
    burn: dict[int | None, float] = {}
    for lit in flame.segments(start, end):
        if lit.value is True:
            for part in outdoor.segments(lit.start, lit.end):
                key = _band(part.value)
                burn[key] = burn.get(key, 0.0) + part.duration
    counts: dict[int | None, dict[BreakCause, int]] = {}
    above = below = 0
    for found in breaks:
        key = None if found.outdoor is None else band_of(found.outdoor)
        per = counts.setdefault(key, {})
        per[found.cause] = per.get(found.cause, 0) + 1
        if (
            found.cause is BreakCause.CYCLING_AT_SETPOINT
            and found.outdoor is not None
            and crossover is not None
        ):
            if found.outdoor > crossover:
                above += 1
            else:
                below += 1
    marked = None if crossover is None else band_of(crossover)
    keys = {*burn, *counts} | ({marked} if marked is not None else set())
    ordered = sorted(k for k in keys if k is not None) + ([None] if None in keys else [])
    bands = tuple(
        _row(key, burn.get(key, 0.0), counts.get(key, {}), key == marked) for key in ordered
    )
    rooms = sum(b.rest + b.short_gap for b in bands)
    short = sum(b.cycling_rooms_short for b in bands)
    first = flame.first_time
    span = end - (start if first is None else max(start, first))
    return BreakBands(
        bands,
        max(0.0, span),
        crossover,
        above,
        below,
        rooms,
        _lead(above, below, rooms, short),
        short,
    )


def _row(
    band: int | None, burn_s: float, counts: dict[BreakCause, int], marked: bool
) -> BandBreaks:
    return BandBreaks(
        band,
        burn_s,
        rest=counts.get(BreakCause.REST, 0),
        cycling_rooms_short=counts.get(BreakCause.CYCLING_ROOMS_SHORT, 0),
        cycling_at_setpoint=counts.get(BreakCause.CYCLING_AT_SETPOINT, 0),
        short_gap=counts.get(BreakCause.SHORT_GAP, 0),
        hot_water=counts.get(BreakCause.HOT_WATER, 0),
        restart=counts.get(BreakCause.RESTART, 0),
        interface_restart=counts.get(BreakCause.INTERFACE_RESTART, 0),
        unknown=counts.get(BreakCause.UNKNOWN, 0),
        crossover=band is not None and marked,
    )


def _lead(above: int, below: int, rooms: int, short: int) -> Lead | None:
    """The group with the most breaks; a tie, or none, names none."""
    groups = {
        Lead.MILD_DAYS: above,
        Lead.WARM_WATER: below,
        Lead.ROOMS: rooms,
        Lead.COLD_WATER: short,
    }
    most = max(groups.values())
    leading = [lead for lead, count in groups.items() if count == most]
    return leading[0] if most > 0 and len(leading) == 1 else None


def look_at_breaks(
    history: History,
    burns: Sequence[ClassifiedBurn],
    start: float,
    end: float,
    rest_s: float,
    crossover: float | None,
    *,
    outdoor: Series[float] | None = None,
    down: Sequence[tuple[float, float]] = (),
    waters: HouseWaters = ONE_WATER,
) -> BreakBands | None:
    """The breaks of the history kept within ``[start, end)``, by band: the call as I20.1 reads
    it (``core.stops.history_call``), the outdoor (the history's, or ``outdoor``: the analysis's,
    a stuck sensor left out), the hot-water signal, the plugin's downtimes, the rooms kept,
    the interface's restarts (I22.19), the house's ``waters`` (W32), less the breaks the plugin's
    own holds made (W61). ``None`` without a flame signal mapped (S-43)."""
    if not history.is_mapped(Signal.FLAME):
        return None
    flame = history.signal(Signal.FLAME)
    weather = history.outdoor() if outdoor is None else outdoor
    call = history_call(history)
    holds = history.own_holds(start, end)
    lit_at = {b.burn.end: b.burn.start for b in burns}  # the burn before a break, by its end

    def ours(found: Break) -> bool:
        if history.ended_by_hold(lit_at[found.start], found.start):
            return True
        if found.cause is BreakCause.REST:
            return False  # a rest by its time outside the holds: the call is not known in them
        held = duration_where(holds, found.start, found.end, lambda kind: kind in HELD_BY_LIMIT)
        return held > 0.0

    def bands(rooms: Iterable[ZoneSeries], holder: str | None) -> BreakBands:
        found = classify_breaks(
            flame,
            burns,
            call,
            weather,
            start,
            end,
            rest_s,
            dhw=history.signals.get(Signal.DHW_ACTIVE),
            down=down,
            rooms=tuple(rooms),
            restarts=history.interface_restarts,
            holds=holds,
        )
        found = tuple(b for b in found if not ours(b))
        if holder is not None:
            found = tuple(
                b for b in found if waters.given(history.water, holder, b.start - 1.0, b.start)
            )
        return break_bands(found, flame, weather, start, end, crossover)

    every = tuple(history.zones.values())
    shown = bands(every, None)
    if shown.lead not in _BY_MAIN_CURVE or not (waters.several or len(history.water)):
        return shown
    main = [z for z in every if not waters.several or waters.has(MAIN_GROUP, z.zone_id)]
    if _leads_too(shown, bands(main, MAIN_GROUP)):
        return replace(shown, lead=_BY_MAIN_CURVE[shown.lead]) if waters.several else shown
    if waters.several and _leads_too(shown, bands(every, DEVICE_WATER)):
        return shown
    return replace(shown, lead=None)


_BY_MAIN_CURVE = {
    Lead.WARM_WATER: Lead.WARM_WATER_MAIN_CURVE,
    Lead.COLD_WATER: Lead.COLD_WATER_MAIN_CURVE,
}


def _leads_too(shown: BreakBands, own: BreakBands) -> bool:
    """Whether what leads in all the breaks leads among one water's ``own`` too, most of the
    breaks that say so being its."""
    if shown.lead is Lead.WARM_WATER:
        count, total = own.cycling_below, shown.cycling_below
    else:
        count, total = own.cycling_rooms_short, shown.cycling_rooms_short
    return own.lead is shown.lead and 2 * count > total
