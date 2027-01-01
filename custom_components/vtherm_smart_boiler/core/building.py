"""Whole-house heat load in kW — the boiler's load, not a model of any room.

The load at an outdoor temperature is ``H · max(0, threshold − outdoor)``: ``H`` is the loss
coefficient (kW/K) and ``threshold`` the outdoor temperature above which the house needs no
heating (internal and solar gains are folded into it). Recorded days of heating give the
values; a year of energy use may give a first one. Nothing is entered since I14.11 (the owner's
note 8): the design load, the design outdoor temperature and the threshold left the options with
the Building section. Floor area, insulation and thermal mass gave only rules of thumb no
function needed, and went in I8 (decision B5).

The building model feeds the monitor only — the boiler diagnosis's load check, degree-days, the
lowest water temperature's "about" estimate; control never reads it (review question 11). The
measured values are shown with their source and confidence — the loss with its likely range from
the fit (I13.4) — and each can be reset: it is then fitted again from later days only (P-90).

W34: from the third heating day on, ``early_building`` gives a first, rough value of each with
the range the days leave — shown only: it never becomes an ``Estimate`` of the parameter set,
and nothing that decides (the diagnosis, the degree-days, the estimate from power, the outdoor
cut-off's hint) takes it. The value that counts is still the fit's, once its conditions are met.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

from .parameters import (
    MIN_CONFIDENCE,
    PARAMETER_DEFS,
    Estimate,
    ParameterKey,
    ParameterSet,
    Source,
)
from .regression import effective_n, fit_line, lag_one, t95, widening

HOURS_PER_DAY = 24.0
DAY_S = 86400.0


ANNUAL_ENERGY_CONFIDENCE = 0.4


def loss_from_annual_energy(heating_energy_kwh: float, degree_days: float) -> Estimate:
    """A first value from a year of heating energy (e.g. gas bills times efficiency).

    ``degree_days`` (K·day) must use the same base as the heating threshold.
    """
    if heating_energy_kwh <= 0 or degree_days <= 0:
        raise ValueError("energy and degree-days must be positive")
    return Estimate(
        heating_energy_kwh / (degree_days * HOURS_PER_DAY), Source.DEFAULT, ANNUAL_ENERGY_CONFIDENCE
    )


@dataclass(frozen=True, slots=True)
class LoadModel:
    loss_coefficient: float  # kW/K
    heating_threshold: float  # °C

    @classmethod
    def from_parameters(cls, parameters: ParameterSet) -> LoadModel | None:
        """The model from the effective values, whatever their source — rule-of-thumb defaults
        included: for showing only. What decides uses ``trusted_load_model``."""
        loss = parameters.value(ParameterKey.LOSS_COEFFICIENT)
        threshold = parameters.value(ParameterKey.HEATING_THRESHOLD)
        if loss is None or threshold is None:
            return None
        return cls(loss, threshold)

    def load_kw(self, outdoor: float) -> float:
        return self.loss_coefficient * max(0.0, self.heating_threshold - outdoor)

    def outdoor_at_load(self, power_kw: float) -> float:
        """Outdoor temperature at which the load equals ``power_kw``.

        Above it the load is smaller — for the boiler's minimum power, that is where cycling
        becomes unavoidable.
        """
        return self.heating_threshold - power_kw / self.loss_coefficient


_MEASURED_SOURCES = frozenset({Source.MEASURED, Source.LEARNED})


def trusted(estimate: Estimate | None) -> bool:
    """An estimate that may decide something: the user's entry, or one measured or learned with
    the confidence the plugin counts (``MIN_CONFIDENCE``) — never a rule of thumb."""
    if estimate is None:
        return False
    if estimate.source is Source.ENTERED:
        return True
    return estimate.source in _MEASURED_SOURCES and estimate.confidence >= MIN_CONFIDENCE


def trusted_load_model(parameters: ParameterSet) -> LoadModel | None:
    """S-17: the load model when both its values are trusted — the loss and the threshold each
    entered, or measured or learned with ``MIN_CONFIDENCE``; ``None`` otherwise, a model from
    rule-of-thumb defaults included: it is shown, and decides nothing."""
    loss = parameters.get(ParameterKey.LOSS_COEFFICIENT).effective()
    threshold = parameters.get(ParameterKey.HEATING_THRESHOLD).effective()
    if loss is None or threshold is None or not (trusted(loss) and trusted(threshold)):
        return None
    return LoadModel(loss.value, threshold.value)


@dataclass(frozen=True, slots=True)
class DayPoint:
    """One day of heating: mean outdoor temperature and the heat delivered for space heating;
    ``start``: when the day began (seconds since the Unix epoch), so the fit knows which days
    follow each other — ``None``: the points are in time order, each the day after the one
    before. ``cutoff_held``: the outdoor cut-off held heating off at some moment of the day while
    VT called (W33-D14, ``History.cutoff_held_while_called``) — the fit leaves such a day out
    whole: with only those hours taken out, its energy would fall against an unchanged mean and
    pull the fit down. ``held_long``: the plugin's other holds kept wanted heat back for over
    ``HELD_LONG_S`` that day (W61) — left out likewise; a day of shorter holds stays, as leaving
    each of those out would leave no fit."""

    outdoor_mean: float
    energy_kwh: float
    start: float | None = None
    cutoff_held: bool = False
    held_long: bool = False

    @property
    def kept_cold(self) -> bool:
        """Whether the plugin's own holds make the day no measure of the house."""
        return self.cutoff_held or self.held_long


@dataclass(frozen=True, slots=True)
class LoadFit:
    # ``None`` only where the analysis fitted the two apart (a reset of one, P-90) and the days
    # since the loss's reset gave none.
    loss: Estimate | None
    threshold: Estimate | None  # None when the days did not spread enough to fit it
    days: int
    quality: float  # 0 to 1


MIN_FIT_DAYS = 7
HELD_LONG_S = 6 * 3600.0  # W61: wanted heat held back for longer in a day bends the fit (ours)
# P-31: the heating threshold is fitted only over at least this spread of daily outdoor
# temperatures, and weighs fully from ``FULL_SPREAD_K`` on; a standard error above
# ``MAX_THRESHOLD_ERROR_K`` caps its confidence (provisional, K4).
MIN_OUTDOOR_SPREAD_K = 8.0
FULL_SPREAD_K = 12.0
MAX_THRESHOLD_ERROR_K = 2.0
MIN_QUALITY = 0.5  # R² for the two-parameter fit, 1 − relative RMS error otherwise
MAX_FIT_CONFIDENCE = 0.95
SINGLE_PARAMETER_PENALTY = 0.7
FULL_COVERAGE_DAYS = 30  # this many heating days give the fit its full weight
CLAMPED_CONFIDENCE = 0.3  # a fit held at a bound, or too uncertain: shown, never used
# K4 (the user's decision of 2026-11-17): a fit from fewer heating days is shown, never used —
# published methods need about 3 weeks of heating-season data (IEA EBC Annex 71; the UK SMETER
# trials).
MIN_KNOWN_DAYS = 21
# I13.4: a measured loss is shown with its likely range — 95 % from the fit itself, widened for
# correlated days (``core.regression``) — and never narrower than ±``MIN_RANGE_SHARE``: the best
# published methods reach about ±15 % (IEA EBC Annex 71), and the fit leaves out the sun and the
# rooms' setpoints (Leiria et al. 2024). A range wider than ±``MAX_USED_RANGE_SHARE`` cannot
# place the boiler's power against the house's load: such a loss is shown, never used
# (provisional, K4).
MIN_RANGE_SHARE = 0.15
MAX_USED_RANGE_SHARE = 0.5
# A range is held at ±100 % (nothing to twice the value): a wider one says nothing more.
MAX_RANGE_SHARE = 1.0
# I13.4: the heating threshold is found from the days themselves — the change point of
# ``energy = 24 · H · max(0, threshold − outdoor)`` over every day — once at least
# ``MIN_FIT_DAYS`` days lie on each side of the threshold in use; until then the days below the
# threshold in use are taken as the heating days. Searched in steps of ``CHANGE_POINT_STEP_K``
# within the threshold's plausible range (Meng, Mourshed, Wei 2018; Manfren et al. 2026).
CHANGE_POINT_STEP_K = 0.1
# Days at most this far apart follow each other: 23, 24 or 25 hours at a clock change.
NEXT_DAY_S = 1.5 * DAY_S


def measured_range(estimate: Estimate) -> tuple[float, float] | None:
    """The likely range of a measured loss, from its fit (I13.4); ``None`` for a value kept
    before ranges were (it gets one at the next analysis). Never below zero."""
    share = estimate.range_share
    if share is None:
        return None
    return max(0.0, estimate.value * (1.0 - share)), estimate.value * (1.0 + share)


def change_point(days: Sequence[DayPoint], threshold: float) -> float | None:
    """I13.4: the heating threshold the days themselves show — the change point of a load
    ``24 · H · max(0, threshold − outdoor)`` fitted to every day, the one with the least
    squared error — once ``MIN_FIT_DAYS`` days lie on each side of ``threshold`` (the one in
    use) and of the point found; ``None`` otherwise, or where no point gives more energy, on
    average, to the days colder than it. Days the outdoor cut-off held heating off while VT
    called (``DayPoint.cutoff_held``, W33-D14), or its other holds did for long (``held_long``,
    W61), are not counted, on either side."""
    known = [d for d in days if d.energy_kwh >= 0 and not d.kept_cold]
    below = sum(1 for d in known if d.outdoor_mean < threshold)
    if below < MIN_FIT_DAYS or len(known) - below < MIN_FIT_DAYS:
        return None
    definition = PARAMETER_DEFS[ParameterKey.HEATING_THRESHOLD]
    steps = round((definition.high - definition.low) / CHANGE_POINT_STEP_K)
    best: tuple[float, float] | None = None  # (squared error, point)
    for step in range(steps + 1):
        point = round(definition.low + step * CHANGE_POINT_STEP_K, 6)
        spans = [max(0.0, point - d.outdoor_mean) for d in known]
        cold = [d.energy_kwh for d, s in zip(known, spans, strict=True) if s > 0]
        warm = [d.energy_kwh for d, s in zip(known, spans, strict=True) if s <= 0]
        if len(cold) < MIN_FIT_DAYS or len(warm) < MIN_FIT_DAYS:
            continue
        if sum(cold) / len(cold) <= sum(warm) / len(warm):
            continue  # no more energy on the colder side: no heating threshold here
        per_kelvin = sum(d.energy_kwh * s for d, s in zip(known, spans, strict=True)) / sum(
            s * s for s in spans
        )
        error = sum((d.energy_kwh - per_kelvin * s) ** 2 for d, s in zip(known, spans, strict=True))
        if best is None or error < best[0]:
            best = (error, point)
    return None if best is None else best[1]


def _in_time_order(days: Sequence[DayPoint]) -> tuple[list[DayPoint], list[bool] | None]:
    """The days in time order, and which follow each other; ``None``: no start known for one,
    so each is taken as the day after the one before (the cautious side: correlated)."""
    if any(d.start is None for d in days):
        return list(days), None
    ordered = sorted(days, key=lambda d: d.start or 0.0)
    return ordered, [
        (after.start or 0.0) - (before.start or 0.0) <= NEXT_DAY_S
        for before, after in pairwise(ordered)
    ]


def fit_daily_load(
    days: Sequence[DayPoint], threshold: Estimate, at: float | None = None
) -> LoadFit | None:
    """Fit ``energy = 24 · H · (threshold − outdoor)`` to recorded heating days.

    The heating days are those colder than the change point the days show (``change_point``,
    I13.4), or, until days lie on both sides of it, than ``threshold`` — the one in use, with
    its source — with positive energy. Over an outdoor spread of ``MIN_OUTDOOR_SPREAD_K`` or
    more, ``H`` and the threshold are fitted together; the threshold gets its own confidence,
    weighed by the spread and capped at ``CLAMPED_CONFIDENCE`` when its standard error exceeds
    ``MAX_THRESHOLD_ERROR_K`` (P-31). Over a narrower spread only ``H`` is fitted, through
    ``threshold`` — and only when that is the user's entry or trusted (P-32): through a rule of
    thumb, ``H`` would take its error. The loss carries its likely range (``range_share``):
    95 % from the fit, widened for correlated days, at least ``MIN_RANGE_SHARE``; a loss whose
    range is wider than ``MAX_USED_RANGE_SHARE`` is capped at ``CLAMPED_CONFIDENCE``.
    ``None`` when the data cannot support a fit. W33-D14: a day the outdoor cut-off held heating
    off while VT called (``DayPoint.cutoff_held``) is left out whole, before anything else; a day
    on which it held while VT did not call stays. W61: so is a day on which the plugin's other
    holds kept wanted heat back for long (``DayPoint.held_long``).
    """
    days = [d for d in days if not d.kept_cold]
    split = change_point(days, threshold.value)
    cut = threshold.value if split is None else split
    usable, adjacent = _in_time_order(
        [d for d in days if d.outdoor_mean < cut and d.energy_kwh > 0]
    )
    if len(usable) < MIN_FIT_DAYS:
        return None
    xs = [d.outdoor_mean for d in usable]
    ys = [d.energy_kwh for d in usable]
    n = len(usable)
    coverage = min(1.0, n / FULL_COVERAGE_DAYS)
    spread = max(xs) - min(xs)
    if spread >= MIN_OUTDOOR_SPREAD_K:
        line = fit_line(xs, ys, adjacent)
        if line is None or line.slope >= 0:  # more energy on warmer days: not a heating load
            return None
        slope = line.slope
        predicted = [line.at(x) for x in xs]
        r_squared = _r_squared(ys, predicted)
        if r_squared < MIN_QUALITY:
            return None
        crossing = line.intercept / -slope
        loss, loss_clamped = _clamped(ParameterKey.LOSS_COEFFICIENT, -slope / HOURS_PER_DAY)
        fitted, threshold_clamped = _clamped(ParameterKey.HEATING_THRESHOLD, crossing)
        share = _share(line.t * line.slope_error / -slope)
        confidence = min(MAX_FIT_CONFIDENCE, coverage * r_squared)
        own = min(MAX_FIT_CONFIDENCE, coverage * r_squared * min(1.0, spread / FULL_SPREAD_K))
        if loss_clamped or threshold_clamped or n < MIN_KNOWN_DAYS:
            confidence = min(confidence, CLAMPED_CONFIDENCE)
            own = min(own, CLAMPED_CONFIDENCE)
        if share > MAX_USED_RANGE_SHARE:
            confidence = min(confidence, CLAMPED_CONFIDENCE)
        if threshold_error(xs, ys, predicted, slope, crossing) > MAX_THRESHOLD_ERROR_K:
            own = min(own, CLAMPED_CONFIDENCE)
        return LoadFit(
            Estimate(loss, Source.MEASURED, confidence, at, share),
            Estimate(fitted, Source.MEASURED, own, at),
            n,
            r_squared,
        )
    if not trusted(threshold):
        return None  # P-32: the loss alone only through a threshold that can be trusted
    # Too little spread to fit the threshold: the loss alone, through the threshold given.
    return _alone(days, threshold, at)


def _share(fitted: float) -> float:
    """A range's share within ``MIN_RANGE_SHARE`` and ``MAX_RANGE_SHARE``; an error with no
    degrees of freedom left (infinite, or zero times infinite) is the widest."""
    if math.isnan(fitted):
        return MAX_RANGE_SHARE
    return min(MAX_RANGE_SHARE, max(MIN_RANGE_SHARE, fitted))


def _alone(days: Sequence[DayPoint], threshold: Estimate, at: float | None) -> LoadFit | None:
    """The loss alone through ``threshold`` over the days colder than it, the heating days
    spreading too little to fit the threshold. R² means little on such a narrow band, so
    quality is 1 − relative RMS error instead; the range from the slope through the origin,
    as the line's."""
    usable, adjacent = _in_time_order(
        [d for d in days if d.outdoor_mean < threshold.value and d.energy_kwh > 0]
    )
    n = len(usable)
    if n < MIN_FIT_DAYS:
        return None
    ys = [d.energy_kwh for d in usable]
    spans = [threshold.value - d.outdoor_mean for d in usable]
    squares = sum(s * s for s in spans)
    loss_per_day = sum(y * s for y, s in zip(ys, spans, strict=True)) / squares
    residuals = [y - loss_per_day * s for y, s in zip(ys, spans, strict=True)]
    quality = _relative_quality(ys, [loss_per_day * s for s in spans])
    if loss_per_day <= 0 or quality < MIN_QUALITY:
        return None
    rho = lag_one(residuals, adjacent, max(ys))
    deviation = math.sqrt(sum(r * r for r in residuals) / (n - 1))
    error = deviation / math.sqrt(squares) * widening(rho)
    share = _share(t95(effective_n(n, rho) - 1) * error / loss_per_day)
    coverage = min(1.0, n / FULL_COVERAGE_DAYS)
    confidence = min(MAX_FIT_CONFIDENCE, coverage * quality * SINGLE_PARAMETER_PENALTY)
    loss, clamped = _clamped(ParameterKey.LOSS_COEFFICIENT, loss_per_day / HOURS_PER_DAY)
    if clamped or n < MIN_KNOWN_DAYS or share > MAX_USED_RANGE_SHARE:
        confidence = min(confidence, CLAMPED_CONFIDENCE)
    return LoadFit(Estimate(loss, Source.MEASURED, confidence, at, share), None, n, quality)


def threshold_error(
    xs: Sequence[float],
    ys: Sequence[float],
    predicted: Sequence[float],
    slope: float,
    crossing: float,
) -> float:
    """The standard error of the fitted threshold — where the line crosses zero energy — by the
    delta method: ``s / |slope| · √(1/n + (threshold − mean outdoor)² / Sxx)``, ``s`` the
    residuals' standard deviation. The further the threshold lies beyond the days, the larger
    it is. Infinite with too few days to judge (P-31)."""
    n = len(xs)
    if n <= 2 or slope == 0:
        return math.inf
    mean_x = sum(xs) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx <= 0:
        return math.inf
    residual = sum((y - p) ** 2 for y, p in zip(ys, predicted, strict=True))
    deviation = math.sqrt(residual / (n - 2))
    return deviation / abs(slope) * math.sqrt(1.0 / n + (crossing - mean_x) ** 2 / sxx)


def _clamped(key: ParameterKey, value: float) -> tuple[float, bool]:
    """A fitted value within the parameter's plausible range, and whether it had to be held."""
    definition = PARAMETER_DEFS[key]
    held = min(definition.high, max(definition.low, value))
    return held, held != value


def _r_squared(observed: Sequence[float], predicted: Sequence[float]) -> float:
    mean = sum(observed) / len(observed)
    total = sum((y - mean) ** 2 for y in observed)
    residual = sum((y - p) ** 2 for y, p in zip(observed, predicted, strict=True))
    if total == 0:
        return 1.0 if residual == 0 else 0.0
    return max(0.0, 1.0 - residual / total)


def _relative_quality(observed: Sequence[float], predicted: Sequence[float]) -> float:
    mean = sum(observed) / len(observed)
    residual = sum((y - p) ** 2 for y, p in zip(observed, predicted, strict=True))
    rms = math.sqrt(residual / len(observed))
    return max(0.0, 1.0 - rms / mean)


# -- W34: the early values ------------------------------------------------------------------------
# From the third heating day on, a first value of the loss and of the threshold, each with the range
# the days leave. Every threshold in its plausible range is tried, each with the loss that fits the
# days best through it, and weighed by how likely it is beforehand (a normal curve around the
# threshold in use) and by how well the days fit it; the value is the middle of what is left and
# its range the 2.5 to 97.5 % part. The scatter of a day starts from ``EARLY_SCATTER_DAYS``
# imagined days of ``EARLY_SCATTER`` of the mean heat and gives way to the real ones; days that
# follow each other count for less (``core.regression``). Published trials put the bar for a value
# that counts at three weeks (Loughborough for BEIS, 2022): this one is shown, never used.
EARLY_MIN_DAYS = 3
EARLY_THRESHOLD_SD_K = 2.5  # the prior's width around the threshold in use: houses' heating limits
EARLY_TRUSTED_SD_K = 2.0  # ... around one that counts (entered, or measured with confidence)
EARLY_SCATTER = 0.15  # a day's heat scatters about this share of the mean (assumed)
EARLY_SCATTER_DAYS = 4.0  # the days' worth that share is held with
EARLY_CORRELATION = 0.5  # days follow each other: half carries over, until ...
EARLY_CORRELATION_DAYS = 10  # ... this many days can tell it, then measured
EARLY_CORRELATION_LOW = 0.3
EARLY_CORRELATION_HIGH = 0.8
EARLY_MIN_INDEPENDENT = 2.0  # never fewer independent days than this
EARLY_GRID_STEP_K = 0.25  # the thresholds tried, over the parameter's plausible range
# Days that cannot be a day's weather or a house's heat are left out whole (never a crash, never
# a NaN): an outdoor mean beyond ±``EARLY_MAX_OUTDOOR`` °C, a day's heat beyond
# ``EARLY_MAX_ENERGY_KWH``.
EARLY_MAX_OUTDOOR = 100.0
EARLY_MAX_ENERGY_KWH = 1e7
_EARLY_LOW, _EARLY_MEDIAN, _EARLY_HIGH = 0.025, 0.5, 0.975
_BISECTIONS = 40
_BISECTION_CEILING = 50.0  # times the days' mean heat


class WaitsFor(StrEnum):
    """What an early value waits for before it counts: more heating days (``MIN_KNOWN_DAYS``), a
    wider spread of their outdoor means (``MIN_OUTDOOR_SPREAD_K``), or a narrower range."""

    DAYS = "days"
    SPREAD = "spread"
    ACCURACY = "accuracy"


@dataclass(frozen=True, slots=True)
class EarlyValue:
    """An early value of the loss (kW/K, ``relative``) or of the threshold (°C) with the range the
    days leave. ``value`` is ``None`` under ``EARLY_MIN_DAYS`` heating days, where the days leave
    no range under ±100 % (nothing to twice the value), or where the loss lies outside what a
    house can have; ``low`` and ``high`` then too. ``days``: the heating days counted; ``spread``:
    the span of their outdoor means in K (0.0 with none)."""

    value: float | None
    low: float | None
    high: float | None
    days: int
    spread: float
    waits_for: WaitsFor
    relative: bool = True

    @property
    def accuracy(self) -> float | None:
        """The range's wider side: a share of the value where ``relative`` (the loss), else in K (a
        temperature's difference); ``None`` without a value."""
        if self.value is None or self.low is None or self.high is None:
            return None
        side = max(self.value - self.low, self.high - self.value)
        if not self.relative:
            return side
        return side / self.value if self.value > 0 else None


def _waits_for(days: int, spread: float) -> WaitsFor:
    """What the value that counts waits for first: days, then the outdoor spread, then accuracy."""
    if days < MIN_KNOWN_DAYS:
        return WaitsFor.DAYS
    return WaitsFor.SPREAD if spread < MIN_OUTDOOR_SPREAD_K else WaitsFor.ACCURACY


def _early_withheld(days: int, spread: float, relative: bool) -> EarlyValue:
    return EarlyValue(None, None, None, days, spread, _waits_for(days, spread), relative)


def heating_days(days: Sequence[DayPoint], threshold: float) -> list[DayPoint]:
    """The heating days an early value rests on: finite and possible, colder than ``threshold``,
    with heat, and not held off by the plugin itself (``DayPoint.kept_cold``: the fit's own days).
    One filter for the early values and for the counts shown beside a reset, so they agree."""
    return [
        d
        for d in days
        if not d.kept_cold
        and math.isfinite(d.outdoor_mean)
        and math.isfinite(d.energy_kwh)
        and abs(d.outdoor_mean) <= EARLY_MAX_OUTDOOR
        and 0 < d.energy_kwh <= EARLY_MAX_ENERGY_KWH
        and d.outdoor_mean < threshold
    ]


def _early_days(
    days: Sequence[DayPoint], threshold: float
) -> tuple[list[DayPoint], list[bool] | None]:
    """The heating days an early value rests on (``heating_days``), in time order; which follow
    each other, as ``_in_time_order`` says."""
    usable = heating_days(days, threshold)
    if any(d.start is None or not math.isfinite(d.start) for d in usable):
        return usable, None  # no start known for one: each the day after the one before
    return _in_time_order(usable)


def _through(days: Sequence[DayPoint], threshold: float) -> tuple[float, float, list[float]] | None:
    """The loss per day (kWh/K) fitted through ``threshold``, the sum of the squared spans, and
    the residuals; ``None`` where no day lies below it."""
    spans = [max(0.0, threshold - d.outdoor_mean) for d in days]
    squares = sum(s * s for s in spans)
    if not (squares > 0 and math.isfinite(squares)):
        return None
    per_kelvin = sum(s * d.energy_kwh for s, d in zip(spans, days, strict=True)) / squares
    residuals = [d.energy_kwh - per_kelvin * s for s, d in zip(spans, days, strict=True)]
    return per_kelvin, squares, residuals


def _early_fit(
    days: Sequence[DayPoint], adjacent: Sequence[bool] | None, centre: float, sd: float
) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
    """The loss's (low, middle, high) in kW/K and the threshold's in °C, from the days; ``None``
    where the days give none."""
    n = len(days)
    mean = sum(d.energy_kwh for d in days) / n
    middle = _through(days, centre)
    if middle is None or not math.isfinite(mean):
        return None
    rho = EARLY_CORRELATION
    if n >= EARLY_CORRELATION_DAYS:
        rho = lag_one(middle[2], adjacent, max(d.energy_kwh for d in days))
        rho = max(EARLY_CORRELATION_LOW, min(EARLY_CORRELATION_HIGH, rho))
    independent = max(EARLY_MIN_INDEPENDENT, effective_n(n, rho) + 1)
    dof = independent - 1 + EARLY_SCATTER_DAYS
    prior_sse = EARLY_SCATTER_DAYS * (EARLY_SCATTER * mean) ** 2
    definition = PARAMETER_DEFS[ParameterKey.HEATING_THRESHOLD]
    steps = round((definition.high - definition.low) / EARLY_GRID_STEP_K)
    rows: list[tuple[float, float, float, float]] = []  # (log weight, threshold, loss, error)
    for step in range(steps + 1):
        point = definition.low + step * EARLY_GRID_STEP_K
        fitted = _through(days, point)
        if fitted is None:
            continue
        per_kelvin, squares, residuals = fitted
        sse = sum(r * r for r in residuals) * independent / n + prior_sse
        if not (sse > 0 and math.isfinite(sse)):
            continue
        error = math.sqrt(sse / dof / squares * n / independent)
        weight = (
            -0.5 * ((point - centre) / sd) ** 2 - 0.5 * math.log(squares) - dof / 2 * math.log(sse)
        )
        if not all(math.isfinite(x) for x in (weight, per_kelvin, error)) or error <= 0:
            continue
        rows.append((weight, point, per_kelvin, error))
    if not rows:
        return None
    top = max(r[0] for r in rows)
    weights = [(math.exp(w - top), point, h, e) for w, point, h, e in rows]
    total = sum(r[0] for r in weights)

    def cdf(x: float) -> float:
        return (
            sum(w * 0.5 * (1 + math.erf((x - h) / (e * math.sqrt(2)))) for w, _, h, e in weights)
            / total
        )

    def quantile(p: float) -> float:
        low, high = 0.0, _BISECTION_CEILING * mean
        for _ in range(_BISECTIONS):
            mid = (low + high) / 2
            low, high = (mid, high) if cdf(mid) < p else (low, mid)
        return (low + high) / 2

    reached = 0.0
    points: dict[float, float] = {}
    for w, point, _, _ in weights:
        reached += w / total
        for p in (_EARLY_LOW, _EARLY_MEDIAN, _EARLY_HIGH):
            if p not in points and reached >= p:
                points[p] = point
    last = weights[-1][1]  # rounding may leave the top quantile unreached
    loss = tuple(quantile(p) / HOURS_PER_DAY for p in (_EARLY_LOW, _EARLY_MEDIAN, _EARLY_HIGH))
    where = tuple(points.get(p, last) for p in (_EARLY_LOW, _EARLY_MEDIAN, _EARLY_HIGH))
    return (loss[0], loss[1], loss[2]), (where[0], where[1], where[2])


def early_building(days: Sequence[DayPoint], threshold: Estimate) -> tuple[EarlyValue, EarlyValue]:
    """W34: the early loss and the early threshold from the heating days, ``threshold`` the one in
    use. From ``EARLY_MIN_DAYS`` days on; the days are the fit's own — complete, colder than the
    threshold in use, with heat, not held by the cut-off — and ones that are not finite numbers,
    or cannot be a day's weather or heat, are left out. The threshold's prior is a normal curve
    around ``threshold`` with ``EARLY_THRESHOLD_SD_K``, narrower (``EARLY_TRUSTED_SD_K``) where
    that value counts (``trusted``). A loss whose range is ±100 % or wider, or outside what a house
    can have, gives no value, and no threshold either: the days then say next to nothing. The
    range of the loss is never narrower than ``MIN_RANGE_SHARE``.

    Returns ``(loss, threshold)``. Shown only: nothing here is an ``Estimate`` of the parameter
    set, and control never reads it."""
    centre = threshold.value
    usable, adjacent = ([], None) if not math.isfinite(centre) else _early_days(days, centre)
    n = len(usable)
    spread = max(d.outdoor_mean for d in usable) - min(d.outdoor_mean for d in usable) if n else 0.0
    nothing = (_early_withheld(n, spread, True), _early_withheld(n, spread, False))
    if n < EARLY_MIN_DAYS:
        return nothing
    sd = EARLY_TRUSTED_SD_K if trusted(threshold) else EARLY_THRESHOLD_SD_K
    fit = _early_fit(usable, adjacent, centre, sd)
    if fit is None:
        return nothing
    (loss_low, loss_mid, loss_high), (cold, point, warm) = fit
    low = min(loss_low, loss_mid * (1 - MIN_RANGE_SHARE))
    high = max(loss_high, loss_mid * (1 + MIN_RANGE_SHARE))
    definition = PARAMETER_DEFS[ParameterKey.LOSS_COEFFICIENT]
    if (
        not definition.low <= loss_mid <= definition.high
        or max(loss_mid - low, high - loss_mid) >= MAX_RANGE_SHARE * loss_mid
    ):
        return nothing
    waits = _waits_for(n, spread)
    return (
        EarlyValue(loss_mid, max(0.0, low), high, n, spread, waits, True),
        EarlyValue(point, cold, warm, n, spread, waits, False),
    )
