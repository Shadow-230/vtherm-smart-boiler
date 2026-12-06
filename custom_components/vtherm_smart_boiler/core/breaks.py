"""Each burner break by its cause, counted by outdoor band (I20.2, the owner's decision 2 of
2026-12-06: "group the breaks by the outdoor temperature, since we have the sensor").

A break is the flame off between two burns of the history kept (8 days); one still going on is
counted once the flame comes back, as its cause is not settled before. Each is classed by what
ended the burn before it, as the publications say:

- **a rest** (``REST``): nothing asked for heat for longer than one room-control period
  (``core.stops.rest_period_s``) — I20.1's stop: the rooms warm, the boiler resting;
- **the boiler cycling under a standing call** (``CYCLING``): heat was asked as the flame went
  out, so the boiler's own control ended the burn. Cycling is the boiler switching on and off
  when the load falls below its minimum output (DESNZ, HEM-VAL-05, 2023, p.4); its own functions
  end a burn "before the heating demand has been satisfied", the flow at its maximum (Bennett,
  Elwell, Oreszczyn, 2019, p.15);
- **a short gap in the call** (``SHORT_GAP``): the call ended with the flame, and came back
  within one period — room-control cycling, which "varies the on/off times within a constant
  cycle period" (BRE, 2017, p.15);
- **hot water** (``HOT_WATER``): the burn before heated hot water, or the hot-water signal was on
  as the flame went out — not a heating break. A rest after it is a rest: the boiler rested,
  as I20.1 counts it;
- **a restart** (``RESTART``): the break overlaps a time the plugin was not running — Home
  Assistant stopped or crashed (P-95). A reload, which the recorder runs through, is classed by
  the call like any other break;
- **unknown** (``UNKNOWN``): the flame unknown within the break (whether it came on meanwhile is
  not known), the call not kept or unknown as the flame went out, or unknown long enough to
  hide a rest — the plugin does not judge (I20.1).

Each break is counted in the outdoor band (``core.season.band_of``, the bands the diagnosis
already weighs by) of the outdoor reading as the flame went out; no reading, not a number or
outside the outdoor sensor's plausible range: the row of no outdoor. Beside, the flame's time on
in each band, at each moment's outdoor — the form of the CEE field study (Landry et al., 2016,
Table 4: burner on-time and cycles per hour by outdoor bin). The band holding the crossover is
marked: ASHRAE 103's balance point, "the outdoor temperature above which the modulating
equipment is capable of providing the building heating load requirement at the minimum or low
input rate" (NISTIR 6913, p.19).

**What leads** (the diagnosis's load reason): the boiler cycling above the crossover — mild days;
cycling at or below it — the boiler could come down to the house's need there, so the water is
warmer than the rooms take (the boiler "cycling upon its boiler thermostat", EST/Gastec, 2009,
p.79); the rests and short gaps — the rooms' control ended the call (BRE, 2017, p.15). The group
with the most breaks leads; a tie, or no break of any, names none — the plugin's choice: no
publication sets how many breaks a cause needs. Each cycling break is placed by its own reading
against the crossover. Hot water, restarts and unknown take no part.

Information only: nothing here decides heating, which stays VT's (principle 12). No Home
Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from typing import Any

from .cycles import ClassifiedBurn
from .history import History
from .metrics import DHW_KINDS
from .season import BAND_K, band_of
from .series import Series
from .signals import SIGNAL_SPECS, Signal
from .stops import REST_MIN_S, Call, history_call, pause_in

HOUR = 3600.0


class BreakCause(StrEnum):
    REST = "rest"  # nothing asked for heat longer than one room-control period
    CYCLING = "cycling"  # the boiler went out under a standing call
    SHORT_GAP = "short_gap"  # the call ended and came back within one period
    HOT_WATER = "hot_water"
    RESTART = "restart"  # the plugin was not running
    UNKNOWN = "unknown"


class Lead(StrEnum):
    MILD_DAYS = "mild_days"  # the boiler cycling above the crossover
    WATER = "water"  # ... at or below it: the water warmer than the rooms take
    ROOMS = "rooms"  # the rests and short gaps: the rooms' control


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
) -> tuple[Break, ...]:
    """Each break between two of ``burns`` (every kind, as found from ``flame``) within
    ``[start, end)``, by its cause (the module): ``call`` whether anything asked for heat
    (``None``: none of it kept), ``rest_s`` the rest that makes a stop, ``dhw`` the hot-water
    signal where mapped, ``down`` the ``[from, to)`` intervals the plugin was not running."""
    ordered = sorted(
        (b for b in burns if b.burn.end > start and b.burn.start < end),
        key=lambda b: b.burn.start,
    )
    found: list[Break] = []
    for before, after in pairwise(ordered):
        off, on = before.burn.end, after.burn.start
        if on <= off or off < start or on > end:
            continue
        cause = _cause(flame, before, call, off, on, rest_s, dhw, down)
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
) -> BreakCause:
    if any(since < on and until > off for since, until in down):
        return BreakCause.RESTART
    if any(segment.value is not False for segment in flame.segments(off, on)):
        return BreakCause.UNKNOWN  # whether the flame came on meanwhile is not known
    hot = before.kind in DHW_KINDS or (dhw is not None and dhw.value_before(off) is True)
    if call is None:
        return BreakCause.HOT_WATER if hot else BreakCause.UNKNOWN
    pause = pause_in(flame, call, off, on, rest_s, None)
    if pause.rest:
        return BreakCause.REST
    if hot:
        return BreakCause.HOT_WATER
    if pause.unsure:
        return BreakCause.UNKNOWN
    at_off = next(iter(call.segments(off, on))).value
    if at_off is True:
        return BreakCause.CYCLING
    if at_off is False:
        return BreakCause.SHORT_GAP
    return BreakCause.UNKNOWN


@dataclass(frozen=True, slots=True)
class BandBreaks:
    """One outdoor band (its lower end, °C; ``None``: no outdoor): the flame's time on in it
    and its breaks by cause; ``crossover``: the band holds the crossover."""

    band: int | None
    burn_s: float = 0.0
    rest: int = 0
    cycling: int = 0
    short_gap: int = 0
    hot_water: int = 0
    restart: int = 0
    unknown: int = 0
    crossover: bool = False

    @property
    def total(self) -> int:
        return (
            self.rest + self.cycling + self.short_gap + self.hot_water + self.restart + self.unknown
        )

    def to_dict(self) -> dict[str, Any]:
        """As the diagnosis's sensor and the diagnostics keep it: the band's ends in °C, its
        burning hours to 0.1 h, its counts, and whether it holds the crossover."""
        return {
            "low": self.band,
            "high": None if self.band is None else self.band + BAND_K,
            "burn_h": round(self.burn_s / HOUR, 1),
            "rest": self.rest,
            "cycling": self.cycling,
            "short_gap": self.short_gap,
            "hot_water": self.hot_water,
            "restart": self.restart,
            "unknown": self.unknown,
            "crossover": self.crossover,
        }


@dataclass(frozen=True, slots=True)
class BreakBands:
    """The breaks of the history kept by outdoor band — coldest first, no outdoor last — over
    ``span_s`` (from the flame's first reading); the crossover (°C, where known), the boiler
    cycling breaks above it and at or below it, the rests and short gaps, and what leads."""

    bands: tuple[BandBreaks, ...] = ()
    span_s: float = 0.0
    crossover: float | None = None
    cycling_above: int = 0
    cycling_below: int = 0
    rooms: int = 0
    lead: Lead | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "span_h": round(self.span_s / HOUR, 1),
            "crossover": None if self.crossover is None else round(self.crossover, 1),
            "lead": None if self.lead is None else self.lead.value,
            "cycling_above": self.cycling_above,
            "cycling_below": self.cycling_below,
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
            found.cause is BreakCause.CYCLING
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
    first = flame.first_time
    span = end - (start if first is None else max(start, first))
    return BreakBands(
        bands, max(0.0, span), crossover, above, below, rooms, _lead(above, below, rooms)
    )


def _row(
    band: int | None, burn_s: float, counts: dict[BreakCause, int], marked: bool
) -> BandBreaks:
    return BandBreaks(
        band,
        burn_s,
        rest=counts.get(BreakCause.REST, 0),
        cycling=counts.get(BreakCause.CYCLING, 0),
        short_gap=counts.get(BreakCause.SHORT_GAP, 0),
        hot_water=counts.get(BreakCause.HOT_WATER, 0),
        restart=counts.get(BreakCause.RESTART, 0),
        unknown=counts.get(BreakCause.UNKNOWN, 0),
        crossover=band is not None and marked,
    )


def _lead(above: int, below: int, rooms: int) -> Lead | None:
    """The group with the most breaks; a tie, or none, names none."""
    groups = {Lead.MILD_DAYS: above, Lead.WATER: below, Lead.ROOMS: rooms}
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
) -> BreakBands | None:
    """The breaks of the history kept within ``[start, end)``, by band: the call as I20.1 reads
    it (``core.stops.history_call``), the outdoor (the history's, or ``outdoor``: the analysis's,
    a stuck sensor left out), the hot-water signal, the plugin's downtimes. ``None`` without a
    flame signal mapped (S-43)."""
    if not history.is_mapped(Signal.FLAME):
        return None
    flame = history.signal(Signal.FLAME)
    weather = history.outdoor() if outdoor is None else outdoor
    found = classify_breaks(
        flame,
        burns,
        history_call(history),
        weather,
        start,
        end,
        rest_s,
        dhw=history.signals.get(Signal.DHW_ACTIVE),
        down=down,
    )
    return break_bands(found, flame, weather, start, end, crossover)
