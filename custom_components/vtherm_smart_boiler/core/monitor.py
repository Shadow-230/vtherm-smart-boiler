"""The monitor: from recorded history to burns, metrics and the boiler diagnosis."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from .cycles import Burn, BurnKind, ClassifiedBurn, DhwInputs, classify_burns, find_burns
from .diagnosis import (
    DiagnosisOptions,
    DiagnosisResult,
    LoadBasis,
    LoadMissing,
    assess,
    load_below_min_share,
)
from .history import History
from .metrics import (
    CH_KINDS,
    DEFAULT_CONDENSING_RETURN,
    DEFAULT_SHORT_BURN_S,
    DHW_KINDS,
    NOT_DHW_KINDS,
    UNKNOWN_KINDS,
    Consumption,
    CycleStats,
    DegreeDays,
    ModulationScale,
    Share,
    binned_cycle_stats,
    cycle_stats,
    degree_days,
    integrate_rate,
    meter_consumption,
    meter_rise,
    per_degree_day,
    return_stats,
)
from .parameters import ParameterKey, ParameterSet
from .series import Series, known_duration
from .signals import Signal
from .starts import LINK_S
from .stops import REST_MIN_S


@dataclass(frozen=True, slots=True)
class MonitorOptions:
    condensing_return: float = DEFAULT_CONDENSING_RETURN
    short_burn_s: float = DEFAULT_SHORT_BURN_S
    modulation_scale: ModulationScale = ModulationScale.RANGE
    bin_width: float = 5.0
    setpoint_margin: float = 5.0
    has_dhw: bool = True  # False: the boiler heats no hot water, so every burn heats
    diagnosis: DiagnosisOptions = field(default_factory=DiagnosisOptions)
    # I14.14: the latest days with data the diagnosis covers — no field; ``None``: every day kept.
    diagnosis_window_days: int | None = None
    # I16.4: "shortly before" and "right after" a heating start (``core.starts.link_window``),
    # from the boiler's anti-cycling time where given. Not in a day's settings key: it only tells
    # the starts' triggers, and a day kept keeps its split.
    start_link_s: float = LINK_S
    # VT's activation delay as last read (``core.starts``): where the rooms' call stands in for
    # VT's helper, a call is "shortly before" this much earlier too; ``None``: not known.
    vt_delay_s: float | None = None
    # Whether VT's two thresholds decide about the boiler; not where Zone Boiler Demand is set up.
    vt_thresholds_decide: bool = True
    # I20.2: the rest that makes a stop (``core.stops.rest_period_s``) as last read, from VT's
    # cycles and the boiler's anti-cycling time — the breaks' rests. Not in a day's settings key:
    # it only classes the breaks of the history kept.
    rest_s: float = REST_MIN_S


HOUR = 3600.0
GAS_COVERAGE = 0.99  # the flame known this much of the window: the gas from modulation counts


class GasSource(StrEnum):
    METER = "meter"
    MODULATION = "modulation"


@dataclass(frozen=True, slots=True)
class MonitorSummary:
    start: float
    end: float
    burns: tuple[ClassifiedBurn, ...]
    observed_s: float  # time with the flame state known
    heating: CycleStats  # burns known to heat
    dhw: CycleStats
    unknown: CycleStats  # burns of unknown kind, counted apart
    condensing: Share | None  # None when the return is not mapped
    degree_days: DegreeDays | None  # None without any outdoor temperature
    gas: Consumption | None
    gas_source: GasSource | None
    gas_per_degree_day: float | None
    # Burns not known to be hot water — heating and unknown-kind burns (PB-66) — estimated
    # from modulation.
    heat_output_kwh: Consumption | None
    dhw_output_kwh: Consumption | None  # DHW only, estimated from modulation
    by_outdoor: dict[float, CycleStats]
    load_below_min: Share | None
    # S-31: gas the meter counted while the burner was known off throughout — another consumer
    # (a cooker) — left out of ``gas`` and shown apart; ``None`` without a meter reading.
    other_gas: float | None = None
    # S-17: what the load check lacks, where ``load_below_min`` is missing.
    load_missing: LoadMissing | None = None
    # S-43: a flame signal is mapped at all.
    burner_signal: bool = True
    # I13.5: the gas of the burns known as hot water, in the heating gas's unit — the hot-water
    # self-check's; ``None`` where the heating gas is not known whole.
    dhw_gas: float | None = None
    # The mean return during heating burns, over the time ``condensing`` rests on.
    mean_return: float | None = None
    # The boiler's lowest output against the house's design load, where both are known.
    min_to_design: float | None = None


def dhw_inputs(
    history: History, parameters: ParameterSet, start: float, end: float, options: MonitorOptions
) -> DhwInputs:
    """What the history offers to tell DHW burns from heating burns."""

    def mapped(signal: Signal) -> Series[Any] | None:
        return history.signals.get(signal)

    return DhwInputs(
        dhw_active=mapped(Signal.DHW_ACTIVE),
        ch_active=mapped(Signal.CH_ACTIVE),
        flow=mapped(Signal.FLOW),
        ch_setpoint=mapped(Signal.CH_SETPOINT),
        max_ch_setpoint=parameters.value(ParameterKey.MAX_CH_SETPOINT),
        zone_demand=history.zone_demand(start, end),
        setpoint_margin=options.setpoint_margin,
        has_dhw=options.has_dhw,
    )


def _heat_output(
    history: History,
    parameters: ParameterSet,
    burns: Sequence[ClassifiedBurn],
    scale: ModulationScale,
    window: tuple[float, float],
    kinds: frozenset[BurnKind] = NOT_DHW_KINDS,
) -> Consumption | None:
    """Heat output of the burns of ``kinds`` within ``window`` (a burn across its edge counts
    only its part inside, P-83), estimated from modulation."""
    low = parameters.value(ParameterKey.BOILER_MIN_POWER)
    high = parameters.value(ParameterKey.BOILER_MAX_POWER)
    if low is None or high is None or not history.is_mapped(Signal.MODULATION):
        return None
    flame = history.signal(Signal.FLAME)
    modulation = history.signal(Signal.MODULATION)
    total = 0.0
    complete = True
    for classified in burns:
        if classified.kind not in kinds:
            continue
        part = integrate_rate(flame, modulation, low, high, scale, *_inside(classified, window))
        total += part.amount
        complete = complete and part.complete
    return Consumption(total, complete)


def full_rate_s(
    history: History,
    parameters: ParameterSet,
    burns: Sequence[ClassifiedBurn],
    scale: ModulationScale,
    window: tuple[float, float],
) -> float | None:
    """The heating burns' time within ``window`` weighed by the burner's share of the boiler's
    highest output — the time at full rate the same heat takes — from the modulation and the
    boiler's lowest and highest output; ``None`` where any of them is not known throughout."""
    low = parameters.value(ParameterKey.BOILER_MIN_POWER)
    high = parameters.value(ParameterKey.BOILER_MAX_POWER)
    if low is None or high is None or not history.is_mapped(Signal.MODULATION):
        return None
    flame = history.signal(Signal.FLAME)
    modulation = history.signal(Signal.MODULATION)
    total = 0.0
    for classified in burns:
        if classified.kind not in CH_KINDS:
            continue
        inside = _inside(classified, window)
        part = integrate_rate(flame, modulation, low / high, 1.0, scale, *inside)
        if not part.complete:
            return None
        total += part.amount * HOUR
    return total


def _inside(classified: ClassifiedBurn, window: tuple[float, float]) -> tuple[float, float]:
    """The part of a burn within ``window``."""
    burn = classified.burn
    return max(burn.start, window[0]), min(burn.end, window[1])


def _gas(
    history: History,
    parameters: ParameterSet,
    start: float,
    end: float,
    scale: ModulationScale,
    burns: Sequence[ClassifiedBurn],
) -> tuple[Consumption | None, GasSource | None, float | None, float]:
    """Heating gas, its source and, from a meter, the gas other consumers used while the burner
    was off (S-31, shown apart). The gas of the burns known as hot water is left out, and given
    last (I13.5: the hot-water self-check)."""
    if history.is_mapped(Signal.GAS_METER):
        meter = history.signal(Signal.GAS_METER)
        total = meter_consumption(meter, start, end)
        if total is None:
            return None, GasSource.METER, None, 0.0
        dhw, other = _metered_split(meter, history.signal(Signal.FLAME), burns, start, end)
        heating = max(0.0, total.amount - dhw - other)
        return Consumption(heating, total.complete), GasSource.METER, other, dhw
    low = parameters.value(ParameterKey.GAS_AT_MIN_POWER)
    high = parameters.value(ParameterKey.GAS_AT_MAX_POWER)
    if low is None or high is None or not history.is_mapped(Signal.MODULATION):
        return None, None, None, 0.0
    # Burn by burn, hot water apart; complete while the flame is known nearly all the time
    # (a restart's seconds without it must not void a week) and the modulation in every burn.
    flame, modulation = history.signal(Signal.FLAME), history.signal(Signal.MODULATION)
    amount = hot = 0.0
    complete = known_duration(flame, start, end) >= GAS_COVERAGE * (end - start)
    for classified in burns:
        part = integrate_rate(
            flame, modulation, low, high, scale, *_inside(classified, (start, end))
        )
        if classified.kind in DHW_KINDS:
            hot += part.amount
            continue
        amount += part.amount
        complete = complete and part.complete
    return Consumption(amount, complete), GasSource.MODULATION, None, hot


def _metered_split(
    meter: Series[float],
    flame: Series[bool],
    burns: Sequence[ClassifiedBurn],
    start: float,
    end: float,
) -> tuple[float, float]:
    """The hot water's part and other consumers' part of a meter's gas in ``[start, end)``.

    A meter shows a burn's gas when it next reports — during the burn, or minutes or an hour
    later — so each rise (``meter_rise``: above the highest reading only, P-97) is split by the
    burner time between its two readings: the hot water's share of that time is left out. Exact
    for a meter that reports within each burn, fair for one that reports every hour. A rise
    between two readings with the flame known off throughout is another consumer's — a cooker,
    another appliance — shown apart (S-31); one with neither burner time nor the flame known
    throughout counts as heating, as before. Readings and time-sorted burns are walked once,
    side by side (P-84)."""
    readings = [(s.start, s.value) for s in meter.segments(start, end) if s.value is not None]
    ordered = sorted(burns, key=lambda classified: classified.burn.start)
    dhw = other = 0.0
    high: float | None = None
    first = 0  # the first burn that may reach into the current interval
    since: float | None = None
    for at, value in readings:
        rise, high = meter_rise(high, value)
        if since is None:
            since = at
            continue
        # Burns are disjoint and in time order: one ended by ``since`` touches no later interval.
        while first < len(ordered) and ordered[first].burn.end <= since:
            first += 1
        burning = hot = 0.0
        index = first
        while index < len(ordered) and ordered[index].burn.start < at:
            seconds = _overlap(ordered[index].burn, since, at)
            burning += seconds
            if ordered[index].kind in DHW_KINDS:
                hot += seconds
            index += 1
        if rise > 0 and burning > 0:
            dhw += rise * hot / burning
        elif rise > 0 and all(part.value is False for part in flame.segments(since, at)):
            other += rise  # the flame known off throughout: not the boiler's gas
        since = at
    return dhw, other


def _overlap(burn: Burn, start: float, end: float) -> float:
    return max(0.0, min(burn.end, end) - max(burn.start, start))


def summarize(
    history: History,
    parameters: ParameterSet,
    start: float,
    end: float,
    options: MonitorOptions | None = None,
    *,
    search: tuple[float, float] | None = None,
    outdoor: Series[float] | None = None,
) -> MonitorSummary:
    """Everything the monitor reports for ``[start, end)``.

    ``search``: a wider window the burns are found in, so a burn across an edge of the window is
    whole — it counts (its start, its length) in the window that holds its start, and its time
    only within each (P-83); by default the window itself. ``outdoor``: the outdoor temperature
    to use, by default the history's (P-86: a day summary may leave a stuck sensor out)."""
    opts = options or MonitorOptions()
    flame = history.signal(Signal.FLAME)
    low, high = search if search is not None else (start, end)
    low, high = min(low, start), max(high, end)
    found = classify_burns(
        find_burns(flame, low, high), dhw_inputs(history, parameters, low, high, opts)
    )
    burns = tuple(b for b in found if b.burn.end > start and b.burn.start < end)
    window = (start, end)
    observed = known_duration(flame, start, end)
    outdoor = history.outdoor() if outdoor is None else outdoor
    threshold = parameters.value(ParameterKey.HEATING_THRESHOLD)
    days = (
        degree_days(outdoor, threshold, start, end)
        if threshold is not None and len(outdoor)
        else None
    )
    returns = (
        return_stats(history.signal(Signal.RETURN), burns, opts.condensing_return, window=window)
        if history.is_mapped(Signal.RETURN)
        else None
    )
    gas, source, other_gas, dhw_gas = _gas(
        history, parameters, start, end, opts.modulation_scale, burns
    )
    # Gas known for part of the window over degree-days for all of it would be too little.
    gas_per_dd = (
        per_degree_day(gas.amount, days)
        if gas is not None and gas.complete and days is not None
        else None
    )
    # S-17: the load is judged only with a trusted building model — entered, or measured with
    # confidence; a model from rule-of-thumb defaults decides nothing.
    load = LoadBasis.from_parameters(parameters, modulation=history.is_mapped(Signal.MODULATION))
    load_below = (
        load_below_min_share(outdoor, load.model, load.min_power_kw, start, end)
        if load.model is not None and load.min_power_kw is not None and len(outdoor)
        else None
    )
    return MonitorSummary(
        start=start,
        end=end,
        burns=burns,
        observed_s=observed,
        heating=replace(
            cycle_stats(burns, observed, CH_KINDS, opts.short_burn_s, window),
            full_rate_s=full_rate_s(history, parameters, burns, opts.modulation_scale, window),
        ),
        dhw=cycle_stats(burns, observed, DHW_KINDS, opts.short_burn_s, window),
        unknown=cycle_stats(burns, observed, UNKNOWN_KINDS, opts.short_burn_s, window),
        condensing=None if returns is None else returns.share,
        degree_days=days,
        gas=gas,
        gas_source=source,
        gas_per_degree_day=gas_per_dd,
        heat_output_kwh=_heat_output(history, parameters, burns, opts.modulation_scale, window),
        dhw_output_kwh=_heat_output(
            history, parameters, burns, opts.modulation_scale, window, DHW_KINDS
        ),
        by_outdoor=(
            binned_cycle_stats(
                burns, flame, outdoor, start, end, opts.bin_width, CH_KINDS, opts.short_burn_s
            )
            if len(outdoor)
            else {}
        ),
        load_below_min=load_below,
        other_gas=other_gas,
        load_missing=load.missing(len(outdoor) > 0),
        burner_signal=history.is_mapped(Signal.FLAME),
        dhw_gas=dhw_gas if gas is not None and gas.complete else None,
        mean_return=None if returns is None else returns.mean,
        min_to_design=load.min_to_design,
    )


def diagnosis(summary: MonitorSummary, options: MonitorOptions | None = None) -> DiagnosisResult:
    opts = options or MonitorOptions()
    return assess(
        summary.observed_s,
        summary.heating,
        summary.condensing,
        summary.load_below_min,
        opts.diagnosis,
        load_missing=summary.load_missing,
        burner_signal=summary.burner_signal,
        mean_return=summary.mean_return,
        min_to_design=summary.min_to_design,
        condensing_return=opts.condensing_return,
    )
