"""The periodic analysis: summaries, diagnosis, trend warnings, report, outdoor check, building fit
and its early values (W34, shown only).

It runs every few minutes on a copy of the rolling history, off the event loop. Local day
boundaries come from the caller: the core knows no time zones.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum

from .alarms import (
    BURNS_FOLLOW_CALL,
    DEFAULT_HYSTERESIS_DRIFT_K,
    LAST_DAY,
    MIN_HYSTERESIS_PAUSES,
    NO_ZONE_DATA,
    Alarm,
    AlarmKind,
    burns_follow_call,
    compare_windows,
    either_drift,
    flue_gas_rising,
    hysteresis_samples,
    pressure_trend,
    settle,
    shortfall_of,
    slow_hysteresis_drift,
    trend_warning,
)
from .breaks import look_at_breaks
from .building import EarlyValue, LoadFit
from .cycles import ClassifiedBurn
from .daily import (
    DaySummary,
    day_settled,
    diagnosis_over_days,
    early_values,
    fit_building,
    keep_known_control,
    summarize_day,
)
from .diagnosis import DiagnosisResult, LoadBasis, Sizing
from .history import History
from .monitor import MonitorOptions, MonitorSummary, summarize
from .parameters import ParameterKey, ParameterSet
from .plausibility import IndoorCheck, SwapCheck, check_indoor, check_swap
from .report import ChangeReport, PeriodSummary, explain_change
from .series import Series, duration_where, known_duration, time_weighted_mean
from .signal_check import OutdoorCheck, OutdoorStatus, check_outdoor
from .signals import Signal
from .starts import Cause, Start, classify_starts, without_thresholds
from .water_bands import WaterBands, count_water_bands
from .water_source import ONE_WATER, HouseWaters

HOUR = 3600.0
DAY = 86400.0
HISTORY_DAYS = 8.0
FLAME_KNOWN_SHARE = (
    0.9  # a kept day gets bands only where its flame is known this much of what it was
)


class ReportUnit(StrEnum):
    KWH = "kWh"
    BURNER_HOURS = "h"


@dataclass(frozen=True, slots=True)
class Analysis:
    at: float
    day: MonitorSummary
    week: MonitorSummary
    diagnosis: DiagnosisResult
    trends: dict[AlarmKind, Alarm]
    report: ChangeReport | None
    report_unit: ReportUnit | None
    outdoor: OutdoorCheck | None
    fit: LoadFit | None
    new_days: tuple[DaySummary, ...] = ()  # complete days summarised now, to keep
    # I16.4: the heating starts of the last day by their trigger, for the frequent-starts alarm
    # and its why — whose windows, up to 3 h, it judges up to a few analyses later.
    starts: tuple[Start, ...] = ()
    # I19.11: the plausibility checks over the last day, for their warnings only — ``None``
    # where their signals are not mapped (``core.plausibility``).
    swap: SwapCheck | None = None
    indoor: IndoorCheck | None = None
    # W34: the early loss and heating threshold over the kept days, each from its own reset on
    # (``fit_since``) — shown only, never a parameter: nothing that decides reads them.
    early: Mapping[ParameterKey, EarlyValue] = field(default_factory=dict)
    # W53: the water bands of the history's kept days that have none (summarised before they were
    # kept), by the day's start, counted from the raw history, which is whole for those days
    # only; the caller adds them to its kept days (``daily.with_water_bands``).
    water_bands: Mapping[float, WaterBands] = field(default_factory=dict)


def analyse(
    history: History,
    parameters: ParameterSet,
    options: MonitorOptions,
    now: float,
    days: Sequence[tuple[float, float]] = (),
    kept: Sequence[DaySummary] = (),
    settings: str = "",
    previous: Mapping[AlarmKind, Alarm] | None = None,
    fit_since: Mapping[ParameterKey, float] | None = None,
    down: Sequence[tuple[float, float]] = (),
    waters: HouseWaters = ONE_WATER,
) -> Analysis:
    """``days``: the complete local days of the history; ``kept``: the day summaries kept from
    earlier. The diagnosis covers the kept days, the history's days not kept yet and today. Only
    days summarised with ``settings`` count (the key of the current settings); the history's
    days summarised with others are summarised again, keeping the time under control they
    found. A day with a burn that started in it still running is not kept yet (P-83): it counts
    in this diagnosis as it stands, and is summarised whole once the burn ends. ``previous``: the
    trends of the last analysis — a trend that cannot be judged now keeps its state for an hour
    (S-16). The building fit gets the heating threshold in use with its source (P-32);
    ``fit_since``: a measured value the user reset is fitted from the days after the reset
    only (P-90). A sensor the outdoor check finds stuck is left out of every summary and
    per-degree-day figure of the analysis, the weather alone in its place (PB-20). I20.2: the
    burner's breaks of the history kept by cause and outdoor band go with the diagnosis — their
    rests as ``options.rest_s`` makes them, ``down`` the plugin's downtimes (the restarts).
    ``waters`` (W32): whose water the house has. The starts kept by day do not say whose water it
    was, so with more than one the diagnosis never blames the curve for them."""
    check = _outdoor(history, now)
    outdoor = _analysis_outdoor(history, check)
    full = summarize(history, parameters, now - HISTORY_DAYS * DAY, now, options, outdoor=outdoor)
    earlier = {day.start: day for day in kept}
    kept = [day for day in kept if day.settings == settings]
    known = {day.start for day in kept}
    without_bands = {day.start: day for day in kept if day.water_bands is None}
    settled: list[DaySummary] = []
    waiting: list[DaySummary] = []
    late_bands: dict[float, WaterBands] = {}
    for start, end in days:
        if start in known:
            if start in without_bands and _knows_the_day(history, without_bands[start]):
                fresh = count_water_bands(
                    history, parameters, start, end, options, waters, known_until=now
                )
                if fresh is not None:
                    late_bands[start] = fresh
            continue
        summary = keep_known_control(
            summarize_day(
                history, parameters, start, end, options, settings, known_until=now, waters=waters
            ),
            earlier.get(start),
        )
        (settled if day_settled(history, start, end, now) else waiting).append(summary)
    new_days = tuple(settled)
    today_start = max((end for _start, end in days), default=now - DAY)
    today = summarize_day(
        history, parameters, today_start, now, options, settings, known_until=now, waters=waters
    )
    week = summarize(history, parameters, now - 7 * DAY, now, options, outdoor=outdoor)
    day = summarize(history, parameters, now - DAY, now, options, outdoor=outdoor)
    threshold = parameters.get(ParameterKey.HEATING_THRESHOLD).effective()
    fit = (  # every day kept, not only the rolling few
        None if threshold is None else fit_building([*kept, *new_days], threshold, now, fit_since)
    )
    early = (  # W34: shown only, over the same days as the fit
        {} if threshold is None else early_values([*kept, *new_days], threshold, fit_since)
    )
    report, unit = _report(
        history, parameters, options, now, None if threshold is None else threshold.value, outdoor
    )
    load = LoadBasis.from_parameters(parameters, modulation=history.is_mapped(Signal.MODULATION))
    breaks = look_at_breaks(
        history,
        full.burns,
        now - HISTORY_DAYS * DAY,
        now,
        options.rest_s,
        load.crossover,
        outdoor=outdoor,
        down=down,
        waters=waters,
    )
    diagnosis = diagnosis_over_days(
        [*kept, *new_days, *waiting],
        options.diagnosis,
        options.diagnosis_window_days,
        today,
        load=load,
        burner_signal=history.is_mapped(Signal.FLAME),
        condensing_return=options.condensing_return,
        breaks=breaks,
    )
    reasons = diagnosis.reasons
    if waters.several:
        reasons = tuple(
            replace(r, cause=Cause.WATER_OTHER) if r.cause is Cause.WATER else r for r in reasons
        )
    if not options.vt_thresholds_decide:
        reasons = tuple(replace(r, cause=without_thresholds(r.cause)) for r in reasons)
    return Analysis(
        at=now,
        day=day,
        week=week,
        diagnosis=replace(
            diagnosis,
            reasons=reasons,
            sizing=Sizing.from_parameters(parameters, options.diagnosis.large_min_power),
            burn_split_guessed=burn_split_guessed(history, options),
        ),
        trends=_trends(
            history,
            full,
            now,
            options.diagnosis.condensing_boiler,
            previous or {},
            [*kept, *new_days],
        ),
        report=report,
        report_unit=unit,
        outdoor=check,
        fit=fit,
        early=early,
        new_days=tuple(day for day in new_days if day.has_data),
        starts=classify_starts(
            history,
            day.burns,
            now - DAY,
            now,
            options.start_link_s,
            delay_s=options.vt_delay_s,
        ),
        swap=_swap(history, day.burns, now),
        indoor=_indoor(history, now),
        water_bands=late_bands,
    )


def _knows_the_day(history: History, day: DaySummary) -> bool:
    """W53: whether the raw flame history knows a kept day about as well as its summary did — its
    known flame time above zero and at least ``FLAME_KNOWN_SHARE`` of the summary's. With a
    recorder that failed the series are mapped but empty, and bands counted from them would be
    empty and stored for good."""
    known = known_duration(history.signal(Signal.FLAME), day.start, day.end)
    return known > 0 and known >= FLAME_KNOWN_SHARE * day.observed_s


def _swap(history: History, burns: Sequence[ClassifiedBurn], now: float) -> SwapCheck | None:
    """I19.11: the return against the flow in the last day's heating burns, with "hot water
    active" or "heating active" where mapped; ``None`` without the flow, return and flame."""
    if not all(history.is_mapped(s) for s in (Signal.FLOW, Signal.RETURN, Signal.FLAME)):
        return None
    return check_swap(
        history.signal(Signal.FLOW),
        history.signal(Signal.RETURN),
        burns,
        now,
        dhw=history.signals.get(Signal.DHW_ACTIVE),
        heating=history.signals.get(Signal.CH_ACTIVE),
    )


def _indoor(history: History, now: float) -> IndoorCheck | None:
    """I19.11: the boiler's outdoor sensor against the rooms over the last day — against the
    weather entity where it has data, else with the house's call for heat; ``None`` without the
    sensor."""
    if not history.is_mapped(Signal.OUTDOOR):
        return None
    return check_indoor(
        history.signal(Signal.OUTDOOR),
        [zone.temperature for zone in history.zones.values()],
        now,
        weather=history.weather if len(history.weather) else None,
        demand=history.zone_demand(now - DAY, now),
    )


def burn_split_guessed(history: History, options: MonitorOptions) -> bool:
    """Decision 13 of I15: only heating burns count; for a boiler that heats hot water, which
    burns were hot water is a guess without a hot-water or heating signal — the burns are then
    told apart from the flow, the setpoint and the rooms' demand (``cycles.classify_burn``)."""
    if not options.has_dhw:
        return False
    return not (history.is_mapped(Signal.DHW_ACTIVE) or history.is_mapped(Signal.CH_ACTIVE))


def _trends(
    history: History,
    full: MonitorSummary,
    now: float,
    condensing: bool = True,
    previous: Mapping[AlarmKind, Alarm] | None = None,
    days: Sequence[DaySummary] = (),
) -> dict[AlarmKind, Alarm]:
    """Slow drifts: falling pressure — judged with the water temperature taken into account, so
    a slow leak shows in winter too — a flue gas rising over the return, at like power where
    the modulation is mapped (``flue_gas_rising``), the burner's
    hysteresis — from pauses the zones' demand filled, so the weather does not move it (P-29):
    the last day against days 4 to 8 before (a fault), and the kept ``days``' medians over weeks
    (a slow drift, I13.5), whichever warns.
    A non-condensing boiler's flue temperature follows the return, and so the weather: its
    trend, like its absolute flue gas alarm, is left out. A trend that cannot be judged keeps
    its last state for an hour, then is unknown (S-16).
    I31.10: the pressure's moments with the pump still and running — its own signal, else the
    boiler's heating mode, where mapped — are never compared with each other, and its recent
    window grows to 72 h for enough of them; the drift does not apply where the burns end with
    the call; a trend short of samples says which window lacks how many."""
    baseline = (now - HISTORY_DAYS * DAY, now - 4 * DAY)
    recent = (now - DAY, now)
    trends: dict[AlarmKind, Alarm] = {}
    if all(history.is_mapped(s) for s in (Signal.PRESSURE, Signal.FLAME, Signal.FLOW)):
        pumps = (Signal.PUMP_RUNNING, Signal.CH_ACTIVE)
        pump = next((history.signal(s) for s in pumps if history.is_mapped(s)), None)
        trends[AlarmKind.PRESSURE_FALLING] = pressure_trend(
            history.signal(Signal.PRESSURE),
            history.signal(Signal.FLAME),
            history.signal(Signal.FLOW),
            baseline,
            now,
            pump=pump,
        )

    def burns_in(window: tuple[float, float]) -> list[ClassifiedBurn]:
        return [b for b in full.burns if window[0] <= b.burn.start < window[1]]

    if condensing and history.is_mapped(Signal.FLUE_GAS) and history.is_mapped(Signal.RETURN):
        trends[AlarmKind.FLUE_GAS_RISING] = flue_gas_rising(
            history.signal(Signal.FLUE_GAS),
            history.signal(Signal.RETURN),
            burns_in(baseline),
            burns_in(recent),
            # The modulation, where mapped: the fouling is judged at like power (DOE).
            history.signals.get(Signal.MODULATION),
        )
    if history.is_mapped(Signal.FLOW) and history.is_mapped(Signal.FLAME):
        kind = AlarmKind.HYSTERESIS_DRIFT
        demand = history.zone_calling(baseline[0], recent[1])
        if demand is None:  # no zone data: no pause can be told from one without demand
            fast = Alarm(kind, None, limit=DEFAULT_HYSTERESIS_DRIFT_K, reason=NO_ZONE_DATA)
        else:
            flow = history.signal(Signal.FLOW)
            setpoint = history.signals.get(Signal.CH_SETPOINT)
            ours = history.tells_ended()  # W61: a burn the plugin's hold ended is no sample
            base_pauses, last_pauses = (
                hysteresis_samples(
                    flow, burns_in(window), setpoint, demand=demand, ended_by_hold=ours
                )
                for window in (baseline, recent)
            )
            trend = compare_windows(base_pauses, last_pauses, min_samples=MIN_HYSTERESIS_PAUSES)
            if trend is None and burns_follow_call(burns_in((baseline[0], recent[1])), demand):
                fast = Alarm(
                    kind, False, limit=DEFAULT_HYSTERESIS_DRIFT_K, reason=BURNS_FOLLOW_CALL
                )
            else:
                short = shortfall_of(
                    len(base_pauses),
                    len(last_pauses),
                    baseline_needed=MIN_HYSTERESIS_PAUSES,
                    recent_needed=MIN_HYSTERESIS_PAUSES,
                    recent_hours=(recent[1] - recent[0]) / HOUR,
                )
                fast = trend_warning(
                    kind, trend, DEFAULT_HYSTERESIS_DRIFT_K, direction=0, shortfall=short
                )
        medians = [(d.start, d.hysteresis_median) for d in days if d.hysteresis_median is not None]
        trends[kind] = either_drift(
            replace(fast, basis=LAST_DAY), slow_hysteresis_drift(medians, now)
        )
    before = previous or {}
    return {kind: settle(alarm, before.get(kind), now) for kind, alarm in trends.items()}


def _period(
    history: History,
    parameters: ParameterSet,
    options: MonitorOptions,
    start: float,
    end: float,
    threshold: float,
    outdoor: Series[float],
) -> tuple[PeriodSummary, ReportUnit] | None:
    summary = summarize(history, parameters, start, end, options, outdoor=outdoor)
    if summary.observed_s < 0.9 * (end - start) or summary.degree_days is None:
        return None
    degree_days = summary.degree_days.estimated_total()
    if degree_days is None:
        return None
    heat, dhw_heat = summary.heat_output_kwh, summary.dhw_output_kwh
    if heat is not None and dhw_heat is not None and heat.complete and dhw_heat.complete:
        heating, dhw, unit = heat.amount, dhw_heat.amount, ReportUnit.KWH
    else:  # the burns the kWh mode counts as heating: heating and unknown kind (PB-66)
        heating = (summary.heating.burn_s + summary.unknown.burn_s) / 3600.0
        dhw = summary.dhw.burn_s / 3600.0
        unit = ReportUnit.BURNER_HOURS
    heating_days = duration_where(outdoor, start, end, lambda v: v < threshold) / DAY
    targets = [time_weighted_mean(z.target, start, end).value for z in history.zones.values()]
    known = [t for t in targets if t is not None]
    mean_target = sum(known) / len(known) if known else None
    return PeriodSummary(heating, dhw, degree_days, heating_days, mean_target), unit


def _report(
    history: History,
    parameters: ParameterSet,
    options: MonitorOptions,
    now: float,
    threshold: float | None,
    outdoor: Series[float],
) -> tuple[ChangeReport | None, ReportUnit | None]:
    if threshold is None:
        return None, None
    previous = _period(history, parameters, options, now - 2 * DAY, now - DAY, threshold, outdoor)
    current = _period(history, parameters, options, now - DAY, now, threshold, outdoor)
    if previous is None or current is None or previous[1] is not current[1]:
        return None, None
    return explain_change(previous[0], current[0]), current[1]


def _analysis_outdoor(history: History, check: OutdoorCheck | None) -> Series[float]:
    """The outdoor series of one analysis (PB-20): the weather alone when the check finds the
    sensor stuck — where the weather is not known either, unknown — else the sensor with the
    weather where the sensor is unknown."""
    if check is not None and check.status is OutdoorStatus.STUCK:
        return history.weather
    return history.outdoor()


def _outdoor(history: History, now: float) -> OutdoorCheck | None:
    if not history.is_mapped(Signal.OUTDOOR) or not len(history.weather):
        return None
    return check_outdoor(history.signal(Signal.OUTDOOR), history.weather, now - DAY, now)
