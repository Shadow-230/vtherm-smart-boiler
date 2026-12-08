"""I19.11: plausibility warnings — two sensors that cannot be what they were picked for.

Warnings only: nothing here changes control, and nothing reads them but the warnings.

**Flow and return swapped.** While a boiler heats, its flow is never below its return: the burner
adds heat between the two. A return read above the flow by more than ``SWAP_MARGIN_K``, for more
than ``SWAP_STRETCH_S`` of burning for heating without a break, is two entities swapped, or a
return entity that reads something else.

- The margin: the boiler's own temperature sensors are stated at ±2 °C by the maker (Bennett,
  Elwell, Oreszczyn 2019, on 221 combination boilers' own data; Buderus states its sensors at
  ±3 % of resistance at 25 °C), so two of them may differ by up to 4 K with no real difference.
  5 K is beyond that; a flow above the return by more than the same 5 K is a break: the
  sensors read the right way round.
- Judged only while the burner burns for heating: within a burn the analysis classes as heating
  (``cycles.classify_burn``), past its first ``SWAP_START_S`` — the boiler's own water, cooled
  in the pause, passes the flow sensor first; the plugin takes a heating burn as steady after
  3 min (``alarms.STEADY_AFTER_S``), here widened to 10 for a boiler with much water — and,
  where a hot-water or heating signal is mapped, only while it shows heating, not within
  ``guards.DRAW_QUIET_S`` after a draw (the plugin's own quiet time after a draw). Unknown
  readings are not judged and are no break.
- The stretch, one hour of such burning summed over the burns of the last day: six times the
  start's quiet time, never met by a start or a draw. The plugin's choice, on the cautious side.

**An indoor sensor picked as outdoor.** Over the last day, with both known for at least
``COVERAGE`` of it (the plugin's own share for a usable period, ``analysis._period``): the outdoor
reading stayed within ``ROOMS_BAND_K`` of the rooms' mean temperature, and at or above the heating
base of ``HEATING_BASE_C``, for at least ``INSIDE_SHARE`` of the time. Then:

- with a weather entity known for the same share of the day, its mean differs from the sensor's by
  more than ``signal_check.DEFAULT_MAX_DEVIATION_K``, the plugin's own threshold for a sensor that
  deviates from the weather;
- without one, the house called for heat for at least ``HEATING_CALL_S`` of the day.

- The band: heated rooms' winter design temperatures run from 18 °C (bedrooms) to 22 °C
  (bathrooms), 21 °C living rooms (IES VE's Table 12, flats and residences) — 2 K either side
  of the span's middle — and each thermometer adds its own tolerance: 3 K. A thermometer in a
  cold hall or a warm bathroom may fall outside: missed, on the cautious side.
- The base: UK degree days use 15.5 °C for most buildings, above which no heating is needed
  (Carbon Trust, *Degree days for energy management*, CTG004); the plugin's own heating
  threshold defaults to 15 °C. A real outdoor reading at or above it all day needs no heat, so a
  house that called for heat a quarter of the day is not under it.
- The share: an airing — 5 to 10 minutes, two or three times a day (Umweltbundesamt) — may take a
  room's thermometer out of the band for up to half an hour, 2 % of a day; 95 % leaves room for
  it.
- A day without heat called (summer) cannot tell: an open warning stays, as with an unknown
  reading; a reading that leaves the band, or a weather entity that agrees, ends it.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from .cycles import BurnKind, ClassifiedBurn
from .guards import DRAW_QUIET_S
from .series import Series, duration_where
from .signal_check import DEFAULT_MAX_DEVIATION_K

MINUTE = 60.0
HOUR = 3600.0
DAY = 86400.0

# The boiler's own temperature sensors, as their maker states them (Bennett et al. 2019): ±2 °C.
SENSOR_TOLERANCE_K = 2.0
SWAP_MARGIN_K = 5.0  # beyond the 4 K two such sensors may differ by
SWAP_START_S = 10 * MINUTE  # a burn's first minutes are not judged
SWAP_STRETCH_S = HOUR  # of burning for heating with the return above, without a break
SWAP_WINDOW_S = DAY

INDOOR_WINDOW_S = DAY
COVERAGE = 0.9  # the share of the day the readings must be known for
INSIDE_SHARE = 0.95  # the share of it the outdoor reading must look like a room's
ROOMS_BAND_K = 3.0  # around the rooms' mean
HEATING_BASE_C = 15.5  # the UK degree-day base: above it a house needs no heat
HEATING_CALL_S = 6 * HOUR  # a quarter of the day called for heat
WEATHER_DEVIATION_K = DEFAULT_MAX_DEVIATION_K


def _temperature(value: object) -> float | None:
    """A reading as a temperature: a finite number; anything else is unknown."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _slices(
    series: Sequence[Series[Any]], start: float, end: float
) -> Iterator[tuple[float, float, list[Any]]]:
    """``[start, end)`` cut at every change of any of ``series``, with each one's value then."""
    times = sorted({start, *(t for s in series for t in s.times_between(start, end))})
    for t0, t1 in zip(times, [*times[1:], end], strict=True):
        yield t0, t1, [s.value_at(t0) for s in series]


# --- flow and return swapped ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SwapCheck:
    """``swapped_s``: burning for heating with the return above the flow by more than the
    margin, since the last break within the window; ``broken``: a break in the window — the flow
    above the return by more than the margin; ``judged_s``: how long anything was judged."""

    swapped_s: float = 0.0
    broken: bool = False
    judged_s: float = 0.0

    @property
    def swapped(self) -> bool:
        return self.swapped_s > SWAP_STRETCH_S


def _heating_pieces(
    start: float, end: float, dhw: Series[Any] | None, heating: Series[Any] | None
) -> list[tuple[float, float]]:
    """The pieces of ``[start, end)`` where hot water is known not to run, and not within
    ``DRAW_QUIET_S`` after it did: by "hot water active" where mapped, else by "heating active";
    without either, the burn's class decides alone."""
    if dhw is not None:
        signal, draw = dhw, True
    elif heating is not None:
        signal, draw = heating, False
    else:
        return [(start, end)]
    pieces: list[tuple[float, float]] = []
    quiet_until = -math.inf
    for segment in signal.segments(start - DRAW_QUIET_S, end):
        value = segment.value
        if not isinstance(value, bool):
            continue  # unknown: cannot tell
        if value is draw:
            quiet_until = max(quiet_until, segment.end + DRAW_QUIET_S)
            continue
        low, high = max(segment.start, quiet_until, start), min(segment.end, end)
        if low < high:
            pieces.append((low, high))
    return pieces


def check_swap(
    flow: Series[Any],
    return_temp: Series[Any],
    burns: Iterable[ClassifiedBurn],
    now: float,
    *,
    dhw: Series[Any] | None = None,
    heating: Series[Any] | None = None,
) -> SwapCheck:
    """The return against the flow over the last ``SWAP_WINDOW_S`` while the burner burns for
    heating (the module's rule). ``dhw`` and ``heating``: "hot water active" and "heating
    active", where mapped."""
    start = now - SWAP_WINDOW_S
    swapped = judged = 0.0
    broken = False
    heating_burns = sorted(
        (b.burn for b in burns if b.kind is BurnKind.CH), key=lambda burn: burn.start
    )
    for burn in heating_burns:
        low, high = max(burn.start + SWAP_START_S, start), min(burn.end, now)
        for a, b in _heating_pieces(low, high, dhw, heating) if low < high else ():
            for t0, t1, (f, r) in _slices((flow, return_temp), a, b):
                water_out, water_back = _temperature(f), _temperature(r)
                if water_out is None or water_back is None:
                    continue
                judged += t1 - t0
                if water_back - water_out > SWAP_MARGIN_K:
                    swapped += t1 - t0
                elif water_out - water_back > SWAP_MARGIN_K:
                    swapped, broken = 0.0, True
    return SwapCheck(swapped, broken, judged)


def swap_warned(shown: bool, check: SwapCheck | None) -> bool:
    """The warning: raised once swapped, kept until a break; gone with the check (a signal no
    longer mapped)."""
    if check is None:
        return False
    return check.swapped or (shown and not check.broken)


def swap_gone(check: SwapCheck | None) -> bool:
    """I24.1: the check judges the warning's cause gone — a break, or a signal no longer mapped.
    A day that cannot tell judges nothing: a warning left as it is (one an earlier version raised
    included)."""
    return check is None or (check.broken and not check.swapped)


# --- an indoor sensor picked as outdoor -----------------------------------------------------


@dataclass(frozen=True, slots=True)
class IndoorCheck:
    """``indoor``: the outdoor reading looks like a room's (``None``: cannot tell); the means
    over the day where known, °C; ``by_weather``: the weather entity decided."""

    indoor: bool | None
    sensor_mean: float | None = None
    rooms_mean: float | None = None
    weather_mean: float | None = None
    by_weather: bool = False


def check_indoor(
    sensor: Series[Any],
    rooms: Iterable[Series[Any]],
    now: float,
    *,
    weather: Series[Any] | None = None,
    demand: Series[Any] | None = None,
) -> IndoorCheck:
    """The outdoor sensor against the rooms over the last ``INDOOR_WINDOW_S`` (the module's
    rule). ``rooms``: the rooms' temperatures; ``weather``: the weather entity's temperature;
    ``demand``: true while the house called for heat."""
    start = now - INDOOR_WINDOW_S
    rooms = list(rooms)
    compared = [sensor, *rooms] if weather is None else [sensor, weather, *rooms]
    first_room = len(compared) - len(rooms)
    joint = inside = sensor_sum = rooms_sum = 0.0
    with_weather = difference = weather_sum = 0.0
    for t0, t1, values in _slices(compared, start, now):
        outdoor = _temperature(values[0])
        if outdoor is None:
            continue
        span = t1 - t0
        if weather is not None:
            weather_now = _temperature(values[1])
            if weather_now is not None:
                with_weather += span
                difference += (outdoor - weather_now) * span
                weather_sum += weather_now * span
        known = [v for v in map(_temperature, values[first_room:]) if v is not None]
        if not known:
            continue
        mean = math.fsum(known) / len(known)
        joint += span
        sensor_sum += outdoor * span
        rooms_sum += mean * span
        if abs(outdoor - mean) <= ROOMS_BAND_K and outdoor >= HEATING_BASE_C:
            inside += span
    if joint < COVERAGE * INDOOR_WINDOW_S:
        return IndoorCheck(None)
    sensor_mean, rooms_mean = sensor_sum / joint, rooms_sum / joint
    if inside < INSIDE_SHARE * joint:
        return IndoorCheck(False, sensor_mean, rooms_mean)
    if with_weather >= COVERAGE * INDOOR_WINDOW_S:
        far = abs(difference / with_weather) > WEATHER_DEVIATION_K
        return IndoorCheck(far, sensor_mean, rooms_mean, weather_sum / with_weather, True)
    called = None if demand is None else duration_where(demand, start, now, lambda v: v is True)
    if called is None or called < HEATING_CALL_S:
        return IndoorCheck(None, sensor_mean, rooms_mean)
    return IndoorCheck(True, sensor_mean, rooms_mean)


def indoor_warned(shown: bool, check: IndoorCheck | None) -> bool:
    """The warning: raised while the check finds the sensor indoors, kept while it cannot tell,
    gone once it does not (or the sensor is no longer mapped)."""
    if check is None:
        return False
    return check.indoor is True or (shown and check.indoor is None)


def indoor_gone(check: IndoorCheck | None) -> bool:
    """I24.1: the check judges the warning's cause gone — the sensor reads outdoors, or it is no
    longer mapped. A day that cannot tell judges nothing."""
    return check is None or check.indoor is False
