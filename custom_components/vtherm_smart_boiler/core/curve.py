"""Heating curve and effective outdoor temperature (flow-setpoint mode).

The curve gives the flow temperature an emitter needs at an outdoor temperature. It passes
through the room temperature (no heat needed) and the design point (design outdoor temperature,
design flow), bent by an exponent: the heat an emitter gives grows with the water's excess over
the room to the power ``n``, and the house's need grows linearly with ``room − outdoor``, so the
excess needed grows with that difference to the power ``1/n``.

The user sets it as boiler makers do (I14.11, the owner's decisions of 2026-11-29): a slope and a
shift from a fixed room reference of 20 °C — the water at 20 °C outdoors is 20 °C plus the shift,
and it rises by the slope for each degree the outdoor temperature falls below 20 °C (``curve_of``).
No maker lets the user bend the curve, and the emitters do not decide it: the bend is one constant
here (``CURVE_BEND``), a fixed mild bend between underfloor heating's 1.1 and radiators' 1.3 (the
owner's answer 1b, decision 2, 2026-11-29). The slope stays the mean slope down to −15 °C.

The effective outdoor temperature is the lower of the current value and a moving average: a
sudden cold snap is followed at once, a quick warm-up only slowly — the cautious side. The
average is slower where the curve serves underfloor heating (I13.8, ``outdoor_time_constant``).
Without any reading — the sensor and the weather entity both lost — the last effective value
holds for an hour (``DEFAULT_HOLD_S``); then the mean of the last day's recorded readings stands
in, held until a reading returns, as Stiebel Eltron's EAC 5 does with a stored daily value; with
too little recorded, the curve's value at −15 °C, the design point Buderus and Remeha take (the
owner's answer, I14.11; ``day_mean``). A sensor left out as stuck or reading too warm counts as
lost, and that mean is then the weather entity's alone (W40, ``day_mean_readings``); one that
reads too warm still counts while it reads colder than the value standing in, as outside it is at
least as cold as it shows (``update_outdoor``).
"""

from __future__ import annotations

import math
from collections.abc import Collection
from dataclasses import dataclass, replace
from enum import StrEnum

from .history import History
from .installation import EmitterType
from .series import Series

HOUR = 3600.0
# I14.11: the curve's fixed room reference, and the outdoor temperature the slope is held at
# inside (the curve's design point; never asked). The makers' ranges bound the slope; the shift
# moves the whole curve up or down (research/2026-11-29-i14-curves-and-thresholds.md).
CURVE_ROOM_C = 20.0
CURVE_REFERENCE_OUTDOOR_C = -15.0
SLOPE_BOUNDS = (0.2, 4.0)
SHIFT_BOUNDS = (-15.0, 15.0)
# The curve's bend, as an emitter exponent: 1.0 would be a straight line. A fixed mild bend with
# no field (the owner's answer 1b, decision 2, 2026-11-29): between underfloor 1.1 and radiators
# 1.3, so the emitters do not decide it.
CURVE_BEND = 1.2
# I14.12 (the owner's decision of 2026-11-30, "the curve must have a default value"): the slope a
# curve starts from where none is set — the boiler makers' usual starting values, about 0.3–0.5
# for underfloor heating and 1.0–1.5 for radiators (Vaillant's help centre: 0.3 underfloor,
# 1.0–1.3 radiators; Viessmann's guide: 0.2–0.4 and 1.4–1.6; Loxone 1.3 —
# research/2026-11-29-i14-curves-and-thresholds.md, §1 point 4). 0.5 only where every room the
# curve serves is underfloor heating; 1.2 otherwise — radiators, convectors, a mix, or rooms not
# known. The shift starts at 0. The circuit's and the boiler's maxima cap the water as always.
DEFAULT_SLOPE = 1.2
DEFAULT_SLOPE_UNDERFLOOR = 0.5


def default_slope(emitters: Collection[EmitterType]) -> float:
    """The slope a curve starts from (I14.12): the underfloor one where the curve's rooms are
    known and all underfloor, else the radiators' — the warmer, where in doubt."""
    if emitters and all(emitter is EmitterType.UNDERFLOOR for emitter in emitters):
        return DEFAULT_SLOPE_UNDERFLOOR
    return DEFAULT_SLOPE


@dataclass(frozen=True, slots=True)
class HeatingCurve:
    """Flow temperature as a function of the effective outdoor temperature (°C)."""

    design_outdoor: float = -15.0
    design_flow: float = 55.0
    room: float = 20.0
    exponent: float = 1.3
    offset: float = 0.0  # parallel shift, K

    def __post_init__(self) -> None:
        if self.design_outdoor >= self.room:
            raise ValueError("the design outdoor temperature must be below the room temperature")
        if self.design_flow <= self.room:
            raise ValueError("the design flow temperature must be above the room temperature")
        if self.exponent <= 0:
            raise ValueError("the emitter exponent must be positive")

    def flow(self, outdoor: float) -> float:
        """Flow temperature needed at ``outdoor``; the room temperature (plus offset) above it."""
        span = self.room - self.design_outdoor
        load = max(0.0, (self.room - outdoor) / span)
        excess = (self.design_flow - self.room) * math.pow(load, 1.0 / self.exponent)
        return self.room + excess + self.offset


def curve_of(slope: float, shift: float) -> HeatingCurve:
    """I14.11: the curve a slope and a shift set — the water at ``CURVE_ROOM_C`` + ``shift`` at
    20 °C outdoors and above, rising below it by ``slope`` per degree on average down to
    ``CURVE_REFERENCE_OUTDOOR_C`` — bent by ``CURVE_BEND``, a little steeper in mild weather
    and flatter in frost."""
    span = CURVE_ROOM_C - CURVE_REFERENCE_OUTDOOR_C
    return HeatingCurve(
        design_outdoor=CURVE_REFERENCE_OUTDOOR_C,
        design_flow=CURVE_ROOM_C + slope * span,
        room=CURVE_ROOM_C,
        exponent=CURVE_BEND,
        offset=shift,
    )


def slope_of(curve: HeatingCurve) -> float:
    """The slope of a curve ``curve_of`` built (its mean slope where it is bent)."""
    return (curve.design_flow - curve.room) / (curve.room - curve.design_outdoor)


# I14.11: an earlier version's curve is fitted over its heating range — its design outdoor
# temperature up to this — at this spacing.
FIT_WARMEST_C = 15.0
FIT_STEP_K = 0.5
# F26 (J4, 2026-11-30): the fitted curve is never colder than the earlier one from its design
# outdoor temperature down to this, or this far below its design point where that is colder —
# too little water on the coldest days is the harm; a little more is not.
FIT_COLDEST_C = -25.0
FIT_COLD_MARGIN_K = 10.0
# The steps the slope and the shift are stored with (the Boiler page's own).
SLOPE_STEP = 0.01
SHIFT_STEP = 0.1


def _load_term(outdoor: float) -> float:
    """What the slope multiplies at ``outdoor`` in ``curve_of``'s curve: the degrees below the
    room reference, bent by ``CURVE_BEND`` (exactly those degrees were the curve straight)."""
    span = CURVE_ROOM_C - CURVE_REFERENCE_OUTDOOR_C
    load = max(0.0, (CURVE_ROOM_C - outdoor) / span)
    return span * math.pow(load, 1.0 / CURVE_BEND)


def _fit_outdoors(old: HeatingCurve) -> list[float]:
    """The outdoor temperatures an earlier curve is fitted over: its heating range, from its
    design outdoor temperature up to ``FIT_WARMEST_C``, every ``FIT_STEP_K``."""
    low = min(old.design_outdoor, FIT_WARMEST_C - FIT_STEP_K)
    count = round((FIT_WARMEST_C - low) / FIT_STEP_K) + 1
    return [low + i * FIT_STEP_K for i in range(count)]


def _cold_outdoors(old: HeatingCurve) -> list[float]:
    """F26: the outdoor temperatures the fitted curve must not be colder than ``old`` at — from
    the bottom of its heating range down to ``FIT_COLDEST_C``, or ``FIT_COLD_MARGIN_K`` below
    its design point where that is colder — every ``FIT_STEP_K``, both ends in."""
    high = _fit_outdoors(old)[0]
    low = min(FIT_COLDEST_C, old.design_outdoor - FIT_COLD_MARGIN_K)
    count = math.floor((high - low) / FIT_STEP_K + 1e-9)
    return [high - i * FIT_STEP_K for i in range(count + 1)] + [low]


def _shift_choices(middle: float, lowest: float) -> set[float]:
    """The shifts worth trying with one slope, on the shift's step and within its bounds: the two
    either side of ``middle`` (the one that halves the largest difference) where they are at
    least ``lowest`` (the least that keeps the coldest days warm enough), else that least — the
    bounds' top where even that is above it."""
    least = math.ceil(lowest / SHIFT_STEP - 1e-6) * SHIFT_STEP
    near = (
        math.floor(middle / SHIFT_STEP) * SHIFT_STEP,
        math.ceil(middle / SHIFT_STEP) * SHIFT_STEP,
    )
    return {round(min(max(s, least, SHIFT_BOUNDS[0]), SHIFT_BOUNDS[1]), 1) for s in near}


def fit_slope_shift(old: HeatingCurve) -> tuple[float, float]:
    """I14.11: the slope and shift whose curve (``curve_of``, bent by ``CURVE_BEND``) gives the
    water ``old`` gave, within the makers' bounds, the slope to 0.01 and the shift to 0.1 K.

    F26 (J4, 2026-11-30): the new curve is never colder than ``old`` on the coldest days
    (``_cold_outdoors``) and, within that, leaves the smallest largest difference over ``old``'s
    heating range (``_fit_outdoors``) — every slope on its step is tried with the best shift it
    allows. Where no slope and shift within the bounds keeps the coldest days warm enough, the
    one that falls least short — the warmest; the highest water temperature caps it as always."""
    fit = [(_load_term(t), old.flow(t) - CURVE_ROOM_C) for t in _fit_outdoors(old)]
    cold = [(_load_term(t), old.flow(t) - CURVE_ROOM_C) for t in _cold_outdoors(old)]
    first, last = (round(bound / SLOPE_STEP) for bound in SLOPE_BOUNDS)
    # shortfall on the coldest days, largest difference over the heating range, slope, shift
    best = (math.inf, math.inf, SLOPE_BOUNDS[1], SHIFT_BOUNDS[1])
    for step in range(first, last + 1):
        slope = round(step * SLOPE_STEP, 2)
        residuals = [y - slope * x for x, y in fit]
        high, low = max(residuals), min(residuals)
        lowest = max(y - slope * x for x, y in cold)
        for shift in _shift_choices((high + low) / 2, lowest):
            shortfall = round(max(0.0, lowest - shift), 3)
            candidate = (shortfall, max(high - shift, shift - low), slope, shift)
            if candidate[:2] < best[:2]:
                best = candidate
    return best[2], best[3]


def fit_error(old: HeatingCurve, slope: float, shift: float) -> float:
    """The largest difference, in K, between ``old`` and the curve ``slope`` and ``shift`` set,
    over ``old``'s heating range as ``fit_slope_shift`` reads it."""
    new = curve_of(slope, shift)
    return max(abs(new.flow(t) - old.flow(t)) for t in _fit_outdoors(old))


class OutdoorSource(StrEnum):
    SENSOR = "sensor"  # the boiler's outdoor sensor
    WEATHER = "weather"  # the weather entity
    HELD = "held"  # both lost: the last effective value, for ``DEFAULT_HOLD_S``
    AVERAGE = "average_24h"  # both lost: the last day's mean of the recorded readings, held
    COLD_DAY = "cold_day"  # both lost, too little recorded: the curve's value at −15 °C


@dataclass(frozen=True, slots=True)
class OutdoorState:
    """Moving average of the outdoor temperature and the last effective value — the one the
    curve uses."""

    average: float | None = None
    effective: float | None = None
    source: OutdoorSource = OutdoorSource.COLD_DAY
    updated_at: float | None = None  # when a real reading last came in
    current: float | None = None  # the last real reading, shown beside the mean
    # W40: the held value or the day's mean, kept apart while a sensor that reads too warm reads
    # colder than it and is the effective value in its place; ``None`` in every other case.
    stand_in: float | None = None

    @property
    def standing(self) -> float | None:
        """The effective value without the sensor that reads too warm: what a stand-in goes on
        from, and what is stored."""
        return self.effective if self.stand_in is None else self.stand_in


DEFAULT_TIME_CONSTANT_S = 3 * HOUR
# I13.8 (provisional, K4): building time constants run from 1.9 to 94 hours (Kull et al. 2017),
# about 12 hours for a house with screed floors (Kull et al. 2020), and a weather compensator's
# manual filters the outdoor temperature with a building time constant of 10–20 hours for most
# buildings (Siemens LMS14): the curve of an underfloor circuit follows a slower mean.
UNDERFLOOR_TIME_CONSTANT_S = 12 * HOUR
# The hold is its own value, whatever the mean's time constant: the last effective value stands
# in this long, then the day's mean. One hour (the owner's decision of 2026-11-30, "we update
# according to the publications"; 3 h before, decision 9): no maker holds a reading for hours — a
# wired sensor's fault switches to the stand-in at once (Viessmann, Danfoss ECL, tekmar, Siemens
# RVL470), and a value sent over a bus is declared lost after a monitoring time of 5–60 min
# (Theben EU 1 KNX, pp. 14, 32). The effective value is already a 3-h mean, so a longer hold
# adds little (research/2026-11-30-deep-control-values.md, 1a).
DEFAULT_HOLD_S = 1 * HOUR
# After the hold (the owner's answer, I14.11): the mean of the recorded readings over the day
# that ends at the last good one — where they cover at least 6 hours of it. Stiebel Eltron's EAC 5
# does the same: with its sensor and forecast lost it uses the effective outdoor value it stores
# every 24 hours (pp. 10, 60). Most makers take a fixed 0 °C instead; with too little recorded
# this plugin takes the curve at −15 °C, the design point (Buderus Logamatic 4321 §23, Remeha
# Tzerra CP010): at 0 °C the water covers a house only down to about 0 °C outside, and the rooms'
# valves stop any overheating (research/2026-11-30-deep-control-values.md, 1b and 6).
DAY_MEAN_WINDOW_S = 24 * HOUR
DAY_MEAN_MIN_S = 6 * HOUR


def day_mean_readings(history: History, *, left_out: bool) -> Series[float]:
    """The recorded readings the day's mean rests on (W40-D1 a): the weather entity's alone while
    the outdoor sensor is left out as stuck or reading too warm (``left_out``) — the history keeps
    the sensor's values whatever the check found, and a mean of them would bring the faulty sensor
    back —, else the sensor's, the weather entity's where it had none (``History.outdoor``)."""
    return history.weather if left_out else history.outdoor()


def day_mean(readings: Series[float], end: float) -> float | None:
    """The time-weighted mean of the known ``readings`` over the ``DAY_MEAN_WINDOW_S`` that end
    at ``end`` (the last good reading): each value counts for as long as it held, an unknown
    stretch — or one whose value is NaN or infinite — for nothing. ``None`` where the known ones
    cover less than ``DAY_MEAN_MIN_S`` — a fresh install, or history lost."""
    known = [
        part
        for part in readings.segments(end - DAY_MEAN_WINDOW_S, end)
        if part.value is not None and math.isfinite(part.value)
    ]
    covered = sum(part.duration for part in known)
    if covered < DAY_MEAN_MIN_S:
        return None
    return sum(float(part.value) * part.duration for part in known if part.value is not None) / (
        covered
    )


def last_known_at(readings: Series[float], now: float) -> float | None:
    """Where the recorded ``readings`` stopped being known, up to ``now`` — the end of the last
    known stretch; ``now`` where they are known still; ``None`` where never known."""
    first = readings.first_time
    if first is None or first >= now:
        return None
    found = None
    for part in readings.segments(first, now):
        if part.value is not None:
            found = part.end
    return found


def outdoor_time_constant(emitters: Collection[EmitterType]) -> float:
    """The outdoor mean's time constant of the house (I13.8; I28.2, the owner's decision of
    2026-12-09 with the literature), from the ``emitters`` of every room of the house, on every
    circuit: 12 hours where one of them is underfloor, else 3 hours, with no room known too. One
    value for the whole building, which every curve reads — the straight circuit's and each mixed
    circuit's: the makers damp the outdoor temperature once, as a property of the building, never
    per circuit or emitter (Siemens RVS46 line 6110, Viessmann Vitotronic 200-H coding 90, Buderus
    RC310 "Dämpfung": one building time constant); a circuit differs only by its own curve, its
    maximum and its valve. The one place the time constant is chosen: every curve sharing one
    value is this rule. The effective value stays the lower of now and the mean, so a cold morning
    is followed at once
    and the water never falls below the curve at the current temperature. The slower mean keeps
    the water up longer through a mild spell; after a short cold dip within mild days it remembers
    the mild days, so the water comes back to the current temperature's sooner."""
    if EmitterType.UNDERFLOOR in emitters:
        return UNDERFLOOR_TIME_CONSTANT_S
    return DEFAULT_TIME_CONSTANT_S


def _with_warm_sensor(standing: OutdoorState, warm_sensor: float | None) -> OutdoorState:
    """The ``standing`` state with the ``warm_sensor``'s reading as its effective value where that
    is the colder one (W40); unchanged without a finite reading, and on the cold-day value, which
    has no effective value to compare."""
    value = standing.effective
    if value is None or warm_sensor is None or not math.isfinite(warm_sensor):
        return standing
    if warm_sensor >= value:
        return standing
    return replace(standing, effective=warm_sensor, stand_in=value)


def update_outdoor(
    previous: OutdoorState,
    sensor: float | None,
    weather: float | None,
    now: float,
    time_constant_s: float = DEFAULT_TIME_CONSTANT_S,
    hold_s: float = DEFAULT_HOLD_S,
    day_mean: float | None = None,
    *,
    warm_sensor: float | None = None,
) -> OutdoorState:
    """The effective outdoor temperature from fresh readings (``None`` = missing or stale).

    The sensor wins over the weather entity. Without either, the last effective value holds for
    ``hold_s``; then ``day_mean`` — the last day's mean of the recorded readings
    (``day_mean``), given by the caller — stands in, held while the readings stay lost; without
    one, the state says the cold-day value applies, until a mean comes. A mean kept across a
    restart (I12.22) is aged by the time since its last reading, as every step is. No step of
    resolution: one of 0.2 or 0.5 K on the value the curve uses, either way or on warming only,
    left a room 1 K short and raised the boiler's starts in the simulator (I12.22, 2026-11-28).

    ``warm_sensor``: the fresh reading of a sensor kept as reading too warm (W40), given apart
    from ``sensor``. It counts only while a value stands in — held, or the day's mean — and only
    where it is the colder of the two. The source and the times stay the stand-in's, and the
    stand-in is kept apart, so the effective value is back on it once the sensor reads warmer.
    """
    if sensor is not None:
        current, source = sensor, OutdoorSource.SENSOR
    elif weather is not None:
        current, source = weather, OutdoorSource.WEATHER
    else:
        # A reading "later than now" (the wall clock set back) counts from now (PB-28).
        since = None if previous.updated_at is None else min(previous.updated_at, now)
        last = previous.standing
        holding = previous.source not in (OutdoorSource.AVERAGE, OutdoorSource.COLD_DAY)
        value: float | None
        if previous.source is OutdoorSource.AVERAGE and last is not None:
            value, source = last, OutdoorSource.AVERAGE  # held while the readings stay lost
        elif holding and last is not None and since is not None and now - since <= hold_s:
            value, source = last, OutdoorSource.HELD
        else:
            value = day_mean
            source = OutdoorSource.COLD_DAY if day_mean is None else OutdoorSource.AVERAGE
        standing = OutdoorState(previous.average, value, source, since, previous.current)
        return _with_warm_sensor(standing, warm_sensor)
    if previous.average is None or previous.updated_at is None:
        average = current
    else:
        elapsed = max(0.0, now - previous.updated_at)
        weight = 1.0 - math.exp(-elapsed / time_constant_s) if time_constant_s > 0 else 1.0
        average = previous.average + weight * (current - previous.average)
    return OutdoorState(average, min(current, average), source, now, current)
