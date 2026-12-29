"""Sensors: boiler metrics, the boiler diagnosis, critical zones, the
building model's heat loss and heating threshold, the lowest water temperature's suggestion, the
features and what each lacks (the missing-data rule), the state and setpoint of control, and the
water the curve gives now (I20.9).

Coded attributes stay codes, for automations; each list of codes — control's reasons, blockers
and latch, the diagnosis's reasons — has a sibling ``<name>_text`` in Home Assistant's language
(P-39), kept out of the recorder. Timestamps are ISO 8601 (P-78)."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    UnitOfRatio,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .control import ControlStatus, ControlUnit
from .control_config import (
    ControlOptions,
    WritePath,
    comfort_correction_offered,
    highest_water_temperature,
)
from .coordinator import MonitorData, SmartBoilerConfigEntry, SmartBoilerCoordinator
from .core.building import MIN_KNOWN_DAYS, MIN_OUTDOOR_SPREAD_K, EarlyValue, measured_range
from .core.controller import ControlMode
from .core.curve import slope_of
from .core.curve_view import curve_water
from .core.diagnosis import Diagnosis, Reason
from .core.installation import CircuitControl
from .core.lowest_water import SuggestionState
from .core.mixing import DriveState, SafetyCause
from .core.monitor import MonitorSummary
from .core.parameters import ParameterKey, Source
from .core.signal_check import (
    ENTITY_FOR_TWO_SIGNALS,
    Feature,
    FeatureState,
    FeatureStatus,
    SignalStatus,
)
from .core.signals import Signal
from .core.water_source import WaterSource
from .core.weekly import MIN_WEEK_DEGREE_DAYS
from .core.why import MAIN_CURVE, WATER_OF
from .core.zones import SelectionStatus
from .entity import (
    CUTOFF_ATTRIBUTES,
    CUTOFF_UNITS,
    DEMAND_ATTRIBUTES,
    ControlEntity,
    SmartBoilerEntity,
    code_text,
    coded_text,
    cutoff_attributes,
    demand_attributes,
    feature_configured,
    in_system_units,
)
from .units import shown_kind, shown_unit, to_shown

type Value = float | str | None


@dataclass(frozen=True, kw_only=True)
class BoilerSensorDescription(SensorEntityDescription):
    """A monitor sensor; whether it exists follows its feature (``entity.FEATURE_ENTITIES``)."""

    value_fn: Callable[[MonitorData], Value]
    attributes_fn: Callable[[MonitorData], dict[str, Any]] | None = None
    # I14.13: the attributes holding a temperature or a difference — by their own unit and
    # decimals — shown in Home Assistant's unit (``entity.in_system_units``).
    attribute_units: Mapping[str, tuple[str, int]] | None = None
    # I14.13: the state's decimals where its unit is measured in kelvin (shown in Home
    # Assistant's: °C·d or °F·d, kW/°C or kW/°F).
    digits: int = 1


def _day(data: MonitorData) -> MonitorSummary | None:
    return data.analysis.day if data.analysis is not None else None


def _week(data: MonitorData) -> MonitorSummary | None:
    return data.analysis.week if data.analysis is not None else None


# The Burner tab's tiles (I10.5), each from a summary of the last 24 h — the analysis's for the
# sensor, a window of the page's own for its ``burns`` command (I18.1) — by the same functions.


def starts_per_hour(day: MonitorSummary) -> Value:
    return _round(day.heating.starts_per_hour, 2)


def starts_attributes(day: MonitorSummary) -> dict[str, Any]:
    """Heating starts in the summary's window, and apart from them those of burns that may
    have been hot water."""
    return {"starts": day.heating.starts, "unknown_kind_starts": day.unknown.starts}


def median_burn(day: MonitorSummary) -> Value:
    median = day.heating.median_burn_s
    return None if median is None else round(median / 60.0, 1)


def burner_hours(day: MonitorSummary) -> Value:
    return round(day.heating.burn_s / 3600.0, 2)


def short_burn_share(day: MonitorSummary) -> Value:
    return _percent(day.heating.short_burn_share)


def short_attributes(day: MonitorSummary) -> dict[str, Any]:
    """I13.5: beside the short burns' share, the share under 3 minutes (%), where the
    efficiency cost of cycling sits."""
    return {"under_3_min": _percent(day.heating.very_short_burn_share)}


def condensing_share(day: MonitorSummary) -> Value:
    return None if day.condensing is None else _percent(day.condensing.value)


type DayValue = Callable[[MonitorSummary], Value]
type DayAttributes = Callable[[MonitorSummary], dict[str, Any]]

# The Burner tab's tiles by their sensors' keys: the state's function and the attributes'.
BURNER_METRICS: Mapping[str, tuple[DayValue, DayAttributes | None]] = {
    "starts_per_hour": (starts_per_hour, starts_attributes),
    "median_burn": (median_burn, None),
    "short_burn_share": (short_burn_share, short_attributes),
    "burner_hours": (burner_hours, None),
    "condensing_share": (condensing_share, None),
}


def _of_day(value: DayValue) -> Callable[[MonitorData], Value]:
    """A tile's state from the last analysis's day; unknown before the first analysis."""

    def of_data(data: MonitorData) -> Value:
        day = _day(data)
        return None if day is None else value(day)

    return of_data


def _attributes_of_day(attributes: DayAttributes) -> Callable[[MonitorData], dict[str, Any]]:
    """A tile's attributes from the last analysis's day; none before the first analysis."""

    def of_data(data: MonitorData) -> dict[str, Any]:
        day = _day(data)
        return {} if day is None else attributes(day)

    return of_data


def burner_metrics(summary: MonitorSummary) -> dict[str, dict[str, Any]]:
    """I18.1: the Burner tab's tiles for a summary of any window, each as its sensor computes
    it for the last 24 h — its value, its unit and its attributes."""
    units = {
        description.key: description.native_unit_of_measurement
        for description in BOILER_SENSORS
        if description.key in BURNER_METRICS
    }
    return {
        key: {
            "value": value(summary),
            "unit": units[key],
            "attributes": {} if attributes is None else attributes(summary),
        }
        for key, (value, attributes) in BURNER_METRICS.items()
    }


def _degree_days(data: MonitorData) -> Value:
    week = _week(data)
    if week is None or week.degree_days is None:
        return None
    return _round(week.degree_days.estimated_total(), 1)


def _gas_per_degree_day(data: MonitorData) -> Value:
    """Gas per degree-day in the meter's unit; the unit is added by the sensor, which shows no
    value until the meter's unit is known (P-75), nor over a week milder than
    ``MIN_WEEK_DEGREE_DAYS`` (I13.5)."""
    week = _week(data)
    if week is None or week.degree_days is None:
        return None
    degree_days = week.degree_days.estimated_total()
    if degree_days is None or degree_days < MIN_WEEK_DEGREE_DAYS:
        return None
    return _round(week.gas_per_degree_day, 3)


def _gas_attributes(data: MonitorData) -> dict[str, Any]:
    """S-31: the gas the meter counted over the week while the burner was known off — another
    consumer's, left out of heating gas and shown here; absent without a meter reading."""
    week = _week(data)
    if week is None or week.other_gas is None:
        return {}
    return {"other_gas": _round(week.other_gas, 3)}


def _diagnosis(data: MonitorData) -> Value:
    return None if data.analysis is None else data.analysis.diagnosis.diagnosis.value


def _reason(reason: Reason) -> dict[str, Any]:
    """A diagnosis reason: its code, kind, value and limit — for a value between two limits
    the upper one too; where one says more, why it was not checked (S-17: the building model
    an estimate only); and the figures its text needs, where known — the shares of burns under
    10 and 3 minutes beside the start loss; the mean return and the return below which the
    boiler condenses beside the condensing share; beside the load the boiler's lowest output
    against the design load, the outdoor temperature above which the house needs less than that
    output, the output, and the heating burn time a start on average, in minutes — I20.2: with
    the days the load share and the mean burn cover; beside the starts their split by trigger
    and, where frequent or in between, their likely cause (I16.4); I22.12: the days the mean
    return and the split cover."""
    shown: dict[str, Any] = {
        "code": reason.code.value,
        "kind": reason.kind.value,
        "value": reason.value,
        "limit": reason.limit,
    }
    figures: dict[str, tuple[float | None, int]] = {
        "upper": (reason.upper, 3),
        "very_short_share": (reason.very_short_share, 3),  # I13.5: beside the start loss
        "short_share": (reason.short_share, 3),
        "mean_return": (reason.mean_return, 1),
        "condensing_return": (reason.condensing_return, 1),
        "min_to_design": (reason.min_to_design, 2),
        "crossover": (reason.crossover, 1),
        "min_power_kw": (reason.min_power_kw, 1),
        "mean_burn_min": (None if reason.mean_burn_s is None else reason.mean_burn_s / 60.0, 1),
        "season_days": (reason.season_days, 0),  # I20.2: the load share's span
        "window_days": (reason.window_days, 0),  # ... and the mean burn's
        "mean_return_days": (reason.mean_return_days, 0),  # I22.12: the mean return's span
        "triggers_days": (reason.triggers_days, 0),  # ... and the split's
    }
    if reason.detail is not None:
        shown["detail"] = reason.detail
    shown.update(
        {key: round(value, digits) for key, (value, digits) in figures.items() if value is not None}
    )
    if reason.triggers is not None:  # I16.4: beside the starts, their split by trigger
        shown["triggers"] = reason.triggers.to_dict()
    if reason.cause is not None:  # ... and their likely cause
        shown["cause"] = reason.cause.value
    return shown


def _diagnosis_attributes(data: MonitorData) -> dict[str, Any]:
    """I15.3: the boiler diagnosis's reasons and what it rests on — the days under control
    counted, not left out — and the boiler against the house."""
    diagnosis = None if data.analysis is None else data.analysis.diagnosis
    reasons = [] if diagnosis is None else diagnosis.reasons
    sizing = None if diagnosis is None else diagnosis.sizing
    return {
        "reasons": [_reason(r) for r in reasons],
        "monitoring_since": _time(data.monitoring_since),
        # P-96: the days of the window the plugin controlled the boiler in.
        "days_under_control": None if diagnosis is None else diagnosis.days_under_control,
        # A diagnosis on fewer than 21 days with heating is provisional (the TEST trial), or on
        # less than 60 % of its reference season seen: the share not seen, and which season.
        "provisional": None if diagnosis is None else diagnosis.provisional,
        "heating_days": None if diagnosis is None else diagnosis.heating_days,
        "season_unseen": None if diagnosis is None else _round(diagnosis.season_unseen, 3),
        "season_reference": None
        if diagnosis is None or diagnosis.season_reference is None
        else diagnosis.season_reference.value,
        # Decision 13 of I15: only heating burns count; without a hot-water or heating signal
        # which burns were hot water is a guess.
        "burn_split_guessed": None if diagnosis is None else diagnosis.burn_split_guessed,
        # I22.10: how the starts were judged — weighed to the season, or as measured where a day
        # of the window kept no bands — and why the diagnosis is provisional.
        "starts_method": None
        if diagnosis is None or diagnosis.starts_method is None
        else diagnosis.starts_method.value,
        "provisional_cause": None
        if diagnosis is None or diagnosis.provisional_cause is None
        else diagnosis.provisional_cause.value,
        # I22.14: the kept days read back from the recorder before monitoring began.
        "days_read_back": None
        if diagnosis is None
        else diagnosis.days_read_back(data.monitoring_since),
        # I20.2: the burner's breaks of the history kept by cause and outdoor band.
        "breaks": None
        if diagnosis is None or diagnosis.breaks is None
        else diagnosis.breaks.to_dict(),
        # I13.4: the boiler's lowest and highest output against the house's design load.
        "sizing": None
        if sizing is None
        else {
            "min_power_kw": _round(sizing.min_power_kw, 1),
            "max_power_kw": _round(sizing.max_power_kw, 1),
            "design_load_kw": _round(sizing.design_load_kw, 1),
            "design_outdoor": _round(sizing.design_outdoor, 1),
            "min_to_design": _round(sizing.min_to_design, 2),
            "large_from": _round(sizing.large_from, 2),
            "too_large": sizing.too_large,
        },
    }


def _signal_problems(data: MonitorData) -> Value:
    return sum(
        1
        for health in data.health.values()
        if health.status not in (SignalStatus.OK, SignalStatus.NOT_MAPPED)
    )


def _signal_attributes(data: MonitorData) -> dict[str, Any]:
    """Each signal's health; the features have their own sensor (Y4)."""
    return {
        "signals": {signal.value: health.status.value for signal, health in data.health.items()},
    }


def _report_value(data: MonitorData) -> Value:
    report = None if data.analysis is None else data.analysis.report
    return None if report is None else _percent(report.relative_change)


def _report_attributes(data: MonitorData) -> dict[str, Any]:
    analysis = data.analysis
    if analysis is None or analysis.report is None:
        return {}
    report = analysis.report
    return {
        "unit": None if analysis.report_unit is None else analysis.report_unit.value,
        "previous": round(report.previous_total, 2),
        "current": round(report.current_total, 2),
        "contributions": {c.cause.value: round(c.amount, 2) for c in report.contributions},
        "not_judged": [cause.value for cause in report.unexplained],
        "other_within_normal": report.other_within_normal,
    }


EARLY = "early"  # W34: the source of a state that is an early value, nothing uses yet


def _counts(data: MonitorData, key: ParameterKey) -> bool:
    """The value in use is one the days gave and the plugin counts (measured with confidence) —
    not the class default. Nothing is entered since I14.11."""
    effective = data.parameters.get(key).effective()
    return effective is not None and effective.source is not Source.DEFAULT


def _early_state(data: MonitorData, key: ParameterKey) -> EarlyValue | None:
    """W34: the early value that is the sensor's state — the heat loss's only, and only while
    no value counts: the threshold's state stays the one in use (it is the degree-days' base)."""
    if key is not ParameterKey.LOSS_COEFFICIENT or _counts(data, key):
        return None
    early = data.early.get(key)
    return early if early is not None and early.value is not None else None


def _parameter_value(key: ParameterKey, digits: int) -> Callable[[MonitorData], Value]:
    """The building value in use: the measured one with the confidence the plugin counts, else
    the class default — its source shown beside it. W34: the heat loss, with none counting,
    shows its early value (source ``early``) in place of nothing — or of a default."""

    def value(data: MonitorData) -> Value:
        early = _early_state(data, key)
        if early is not None and early.value is not None:
            return round(early.value, digits)
        effective = data.parameters.get(key).effective()
        return None if effective is None else round(effective.value, digits)

    return value


def _progress(early: EarlyValue) -> dict[str, Any]:
    """W34: how far the measuring has got, while the value does not count: the heating days with
    those a value that counts needs, the spread of their outdoor means (K) with the spread it
    needs, and what it waits for first."""
    return {
        "heating_days": early.days,
        "heating_days_needed": MIN_KNOWN_DAYS,
        "outdoor_spread": round(early.spread, 1),
        "outdoor_spread_needed": MIN_OUTDOOR_SPREAD_K,
        "waits_for": early.waits_for.value,
    }


def _reset_attributes(data: MonitorData, key: ParameterKey) -> dict[str, Any]:
    """W34: while the reset in force can be undone: when it was made, and the heating days that
    would count again and those since."""
    look = data.resets.get(key)
    if look is None:
        return {}
    return {
        "reset_at": _time(look.at),
        "reset_days_before": look.days_before,
        "reset_days_since": look.days_since,
    }


def _parameter_attributes(
    key: ParameterKey, digits: int
) -> Callable[[MonitorData], dict[str, Any]]:
    """Where the value comes from, and the value measured (P-90). Nothing here is entered since
    I14.11: the building's values are measured only (the owner's note 8). W34: while the value
    does not count, how far the measuring has got and, once there is one, the early value with
    its accuracy and range — the heat loss's accuracy a whole per cent, its range in kW/K; the
    threshold's the days' own value, its accuracy a temperature difference, its range
    temperatures; and, while a reset can be undone, when it was made and the days it concerns."""

    def attributes(data: MonitorData) -> dict[str, Any]:
        parameter = data.parameters.get(key)
        effective = parameter.effective()
        measured = parameter.estimate(Source.MEASURED)
        shown = _early_state(data, key)
        result: dict[str, Any] = {}
        if shown is not None:
            result["source"] = EARLY
        elif effective is not None:
            result["source"] = effective.source.value
        if effective is not None:
            result["confidence"] = round(effective.confidence, 2)
        if effective is not None or shown is not None:
            result["measured"] = None if measured is None else round(measured.value, digits)
            result["measured_confidence"] = (
                None if measured is None else round(measured.confidence, 2)
            )
            if key is ParameterKey.LOSS_COEFFICIENT:  # I13.4: a measured loss with its likely range
                found = None if measured is None else measured_range(measured)
                result["measured_range"] = (
                    None if found is None else [round(found[0], digits), round(found[1], digits)]
                )
        early = data.early.get(key)
        if early is not None and not _counts(data, key):
            result.update(_progress(early))
            low, high, accuracy = early.low, early.high, early.accuracy
            if key is ParameterKey.LOSS_COEFFICIENT:
                result["accuracy"] = None if accuracy is None else round(accuracy * 100.0)
                result["likely_range"] = (
                    None if low is None or high is None else [round(low, 3), round(high, 3)]
                )
            else:
                result["early"] = None if early.value is None else round(early.value, digits)
                result["accuracy"] = None if accuracy is None else round(accuracy, 1)
                result["likely_range"] = (
                    None if low is None or high is None else [round(low, 1), round(high, 1)]
                )
        return result | _reset_attributes(data, key)

    return attributes


def _lowest_water(data: MonitorData) -> Value:
    """X6 (decision 2): the lowest water temperature suggested, °C — unknown without a
    suggestion; never applied. Named "Minimum flow temperature for mild weather" (I20.6); its
    key, and so its entity ID, stay."""
    suggestion = data.lowest_water
    if suggestion is None or suggestion.state is not SuggestionState.SUGGESTION:
        return None
    return suggestion.value


def _lowest_water_attributes(data: MonitorData) -> dict[str, Any]:
    """The evidence behind it: its state, the burns counted (every kind), the share of them known
    short (%) and the burns undecided (W54) in the judged band, that band's edges (``reference``
    its lower, ``reference_to`` its upper), every band that holds burns with its burns and the
    burns a band needs to be judged (W53),
    where the setpoint came from, the days used, what is missing, and the "about" estimate from
    the boiler's minimum power with the input it lacks and the outdoor temperature it was read
    at; whose water it speaks of (``water_of``), only where the house has more than one (W32).
    The bands' edges are °C here, as kept (``shown_attributes`` gives them in the system's)."""
    suggestion = data.lowest_water
    if suggestion is None:
        return {}
    estimate = suggestion.estimate
    return {
        **({} if suggestion.group is None else {WATER_OF: MAIN_CURVE}),
        "state": suggestion.state.value,
        "counted_burns": suggestion.counted,
        "short_share": _percent(suggestion.short_share),
        "undecided_burns": suggestion.undecided,
        "reference": _round(suggestion.reference, 1),
        "reference_to": _round(suggestion.reference_to, 1),
        "bands": [
            {
                "from": band.low,
                "to": band.high,
                "counted": band.counted,
                "short": band.short,
                "undecided": band.undecided,
            }
            for band in suggestion.bands
        ],
        "band_burns_needed": suggestion.band_burns_needed,
        "source": None if suggestion.source is None else suggestion.source.value,
        "window_days": suggestion.window_days,
        "missing": list(suggestion.missing),
        "estimate_from_power": None if estimate is None else estimate.value,
        "estimate_outdoor": None if estimate is None else _round(estimate.outdoor, 1),
        "estimate_gap": None if estimate is None or estimate.gap is None else estimate.gap.value,
    }


# W53: a band's edges inside ``bands``, °C as kept.
BAND_UNITS: dict[str, tuple[str, int]] = {"from": ("°C", 1), "to": ("°C", 1)}


def shown_attributes(
    description: BoilerSensorDescription, attributes: dict[str, Any], system: str
) -> dict[str, Any]:
    """A monitor sensor's attributes in Home Assistant's unit ``system`` (I14.13): those its
    description names, and W53's list of bands, each band's edges. In °C as they are."""
    units = description.attribute_units
    shown = attributes if units is None else in_system_units(attributes, units, system)
    bands = shown.get("bands")
    if isinstance(bands, list):
        shown = {**shown, "bands": [in_system_units(band, BAND_UNITS, system) for band in bands]}
    return shown


def _forecast_snapshots(data: MonitorData) -> Value:
    """How many forecast snapshots are kept; unknown while the weather entity is missing,
    unavailable or unknown (Y4)."""
    state = data.features_now.get(Feature.FORECASTS)
    if state is not None and state.status is FeatureStatus.INACTIVE:
        return None
    return data.forecast_snapshots


def _since_stopped(data: MonitorData) -> Value:
    """I14.15: hours since the boiler last stopped (0 while it is stopped); unknown with the
    flame unknown. I20.1: a stop is the boiler resting — nothing asking for heat for longer than
    one room-control period; unknown where the call is not known enough to judge."""
    since = data.stops.stop.since_s
    return None if since is None else round(since / 3600.0, 1)


def _since_stopped_attributes(data: MonitorData) -> dict[str, Any]:
    """I20.1: whether the boiler is stopped now, and whether the run is "at least" that long."""
    stop = data.stops.stop
    return {"stopped_now": stop.stopped_now, "at_least": stop.at_least}


def _room_active_share(data: MonitorData) -> Value:
    """I14.15: how much of the last day some room was active, as VT shows it."""
    return _percent(data.stops.room_active_share)


def _room_active_attributes(data: MonitorData) -> dict[str, Any]:
    return {"vt_call_share": _percent(data.stops.vt_call_share)}


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def _percent(value: float | None) -> float | None:
    return None if value is None else round(value * 100.0, 1)


BOILER_SENSORS: tuple[BoilerSensorDescription, ...] = (
    # I14.15: the boiler stops once the rooms are warm — how long since it last did, and how
    # much of the day some room kept it going.
    BoilerSensorDescription(
        key="since_boiler_stopped",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_since_stopped,
        attributes_fn=_since_stopped_attributes,
    ),
    BoilerSensorDescription(
        key="room_active_share",
        native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_room_active_share,
        attributes_fn=_room_active_attributes,
    ),
    BoilerSensorDescription(
        key="starts_per_hour",
        native_unit_of_measurement="/h",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_of_day(starts_per_hour),
        attributes_fn=_attributes_of_day(starts_attributes),
    ),
    BoilerSensorDescription(
        key="median_burn",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_of_day(median_burn),
    ),
    BoilerSensorDescription(
        key="burner_hours",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_visible_default=False,
        value_fn=_of_day(burner_hours),
    ),
    BoilerSensorDescription(
        key="short_burn_share",
        native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_visible_default=False,
        value_fn=_of_day(short_burn_share),
        attributes_fn=_attributes_of_day(short_attributes),
    ),
    BoilerSensorDescription(
        key="condensing_share",
        native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_of_day(condensing_share),
    ),
    BoilerSensorDescription(
        key="degree_days",
        native_unit_of_measurement="K·d",  # shown in Home Assistant's unit (I14.13)
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_visible_default=False,
        value_fn=_degree_days,
    ),
    BoilerSensorDescription(
        key="gas_per_degree_day",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_gas_per_degree_day,
        attributes_fn=_gas_attributes,
        digits=3,
    ),
    BoilerSensorDescription(
        key="verdict",
        device_class=SensorDeviceClass.ENUM,
        options=[d.value for d in Diagnosis],
        value_fn=_diagnosis,
        # I15.3: the boiler diagnosis keeps the verdict's key — its unique ID, entity ID and
        # history. Its attributes in Home Assistant's unit: ``verdict_attributes``.
        attributes_fn=_diagnosis_attributes,
    ),
    BoilerSensorDescription(
        key="signal_problems",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_signal_problems,
        attributes_fn=_signal_attributes,
    ),
    BoilerSensorDescription(
        key="change_report",
        native_unit_of_measurement=UnitOfRatio.PERCENTAGE,
        entity_registry_visible_default=False,
        value_fn=_report_value,
        attributes_fn=_report_attributes,
    ),
    BoilerSensorDescription(
        key="loss_coefficient",
        native_unit_of_measurement="kW/K",  # shown in Home Assistant's unit (I14.13)
        entity_registry_visible_default=False,
        value_fn=_parameter_value(ParameterKey.LOSS_COEFFICIENT, 3),
        attributes_fn=_parameter_attributes(ParameterKey.LOSS_COEFFICIENT, 3),
        attribute_units={
            "measured": ("kW/K", 3),
            "measured_range": ("kW/K", 3),
            "likely_range": ("kW/K", 3),
            "outdoor_spread": ("K", 1),
            "outdoor_spread_needed": ("K", 1),
        },
        digits=3,
    ),
    BoilerSensorDescription(
        # P-90: the heating threshold in use — also the degree-days' base — with its source,
        # and the measured one beside an entered one; its reset button forgets the measured.
        key="heating_threshold",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_registry_visible_default=False,
        value_fn=_parameter_value(ParameterKey.HEATING_THRESHOLD, 1),
        attributes_fn=_parameter_attributes(ParameterKey.HEATING_THRESHOLD, 1),
        attribute_units={
            "measured": ("°C", 1),
            "early": ("°C", 1),
            "accuracy": ("K", 1),  # a temperature difference, not a temperature
            "likely_range": ("°C", 1),
            "outdoor_spread": ("K", 1),
            "outdoor_spread_needed": ("K", 1),
        },
    ),
    BoilerSensorDescription(
        key="lowest_water_suggestion",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=_lowest_water,
        attributes_fn=_lowest_water_attributes,
        attribute_units={
            "reference": ("°C", 1),
            "reference_to": ("°C", 1),
            "estimate_from_power": ("°C", 1),
            "estimate_outdoor": ("°C", 1),
        },
    ),
    BoilerSensorDescription(
        key="forecast_snapshots",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_forecast_snapshots,
    ),
)


PARALLEL_UPDATES = 0  # read from the coordinator: no update requests to limit


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmartBoilerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        BoilerSensor(coordinator, description)
        for description in BOILER_SENSORS
        if feature_configured(coordinator, description.key)  # the missing-data rule (Y4)
    ]
    entities.append(FeaturesSensor(coordinator))
    entities += [
        CriticalZoneSensor(coordinator, circuit.circuit_id)
        for circuit in coordinator.config.installation.circuits
    ]
    if coordinator.control is not None:
        entities.append(ControlStateSensor(coordinator))
        entities.append(DemandCountSensor(coordinator))  # the rooms calling (2026-10-14)
        if coordinator.control.options.write_path is not WritePath.RELAY:
            # A relay sets no water temperature (R15).
            entities.append(ControlSetpointSensor(coordinator))
            entities.append(CurveOutdoorSensor(coordinator))  # I12.22
            entities.append(CurveWaterNowSensor(coordinator))  # I20.9
        # I29.1: each circuit behind a mixing valve the plugin runs, its setpoint recorded.
        entities += [
            MixingSetpointSensor(coordinator, circuit.circuit_id)
            for circuit in coordinator.config.installation.circuits
            if circuit.control is CircuitControl.MIXING_VALVE
        ]
    coordinator.expect_entities("sensor", entities)
    async_add_entities(entities)


class BoilerSensor(SmartBoilerEntity, SensorEntity):
    entity_description: BoilerSensorDescription
    # Values and explanations that change with every analysis or update: kept out of the
    # recorder, which keeps the state itself.
    _unrecorded_attributes = frozenset(
        {
            "reasons",
            "reasons_text",
            "sizing",
            "breaks",  # I20.2: the breaks by band, recounted with every analysis
            "signals",
            "temperature",
            "setpoint",
            "deficit",
            "previous",
            "current",
            "contributions",
            "not_judged",
            "confidence",
            # The lowest water temperature's evidence, recomputed with every analysis.
            "counted_burns",
            "short_share",
            "undecided_burns",
            "reference",
            "reference_to",
            "bands",
            "band_burns_needed",
            "missing",
            "missing_text",
            "estimate_from_power",
            "estimate_outdoor",
            "estimate_gap",
            # W34: how far the measuring of the building values has got, and the early value
            # with its accuracy and range: they move with every analysis.
            "heating_days",
            "outdoor_spread",
            "waits_for",
            "early",
            "accuracy",
            "likely_range",
            "reset_days_before",
            "reset_days_since",
            # The week's gas without the burner, recomputed with every analysis (S-31).
            "other_gas",
        }
    )

    def __init__(
        self, coordinator: SmartBoilerCoordinator, description: BoilerSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    def _own_unit(self) -> str | None:
        """The state's unit as the plugin keeps it: per degree-day (``/K·d``) for gas."""
        if self.entity_description.key == "gas_per_degree_day":
            return "/K·d"
        return self.entity_description.native_unit_of_measurement

    @property
    def native_unit_of_measurement(self) -> str | None:
        """I14.13: a unit measured in kelvin in Home Assistant's: °C·d or °F·d, kW/°C or kW/°F
        — Home Assistant converts none of them itself. A temperature stays in °C, whatever the
        system's unit: Home Assistant converts it itself, with its device class (declaring the
        system's unit over the unconverted value told 15 °C as 15 °F)."""
        unit = self._own_unit()
        if unit == "°C":
            return unit
        if self.entity_description.key == "gas_per_degree_day":
            # The gas meter's unit as it is now; none while it is not known (P-75).
            gas = _gas_unit(self.coordinator)
            return None if gas is None else f"{gas}{shown_unit('/K·d', self.system)}"
        return shown_unit(unit, self.system) if unit is not None else None

    @property
    def native_value(self) -> Value:
        key = self.entity_description.key
        if key == "gas_per_degree_day" and _gas_unit(self.coordinator) is None:
            return None  # P-75: no value without its unit — a number would mean anything
        value = self.entity_description.value_fn(self.coordinator.data)
        unit = self._own_unit()
        if unit == "°C" or not shown_kind(unit) or not isinstance(value, float):
            return value  # a temperature Home Assistant converts itself, with its device class
        return round(to_shown(value, unit, self.system), self.entity_description.digits)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attributes_fn = self.entity_description.attributes_fn
        if attributes_fn is None:
            return None
        if self.entity_description.key == "verdict":
            return verdict_attributes(self.coordinator, self.coordinator.data, self.system)
        attributes = shown_attributes(
            self.entity_description, attributes_fn(self.coordinator.data), self.system
        )
        if "missing" in attributes and self.entity_description.key == "lowest_water_suggestion":
            # PB-77: the missing inputs' texts, as the other coded lists have.
            attributes["missing_text"] = coded_text(
                self.coordinator,
                "sensor",
                "lowest_water_suggestion",
                "missing",
                attributes["missing"],
            )
        return attributes


# The boiler diagnosis's attributes holding a temperature, by unit and decimals — inside
# ``sizing``, and inside each reason (I14.13).
VERDICT_UNITS: dict[str, tuple[str, int]] = {
    "design_outdoor": ("°C", 1),
    "mean_return": ("°C", 1),
    "condensing_return": ("°C", 1),
    "crossover": ("°C", 1),
}


def verdict_attributes(
    coordinator: SmartBoilerCoordinator, data: MonitorData, system: str
) -> dict[str, Any]:
    """The boiler diagnosis's attributes as its sensor shows them: its reasons, each in Home
    Assistant's unit ``system``, with their text (P-39), and what the diagnosis rests on. The
    AI assistants' burner tool tells the verdict from it too (``plan-m-mcp.md``)."""
    attributes = _diagnosis_attributes(data)
    attributes["reasons_text"] = _reasons_text(coordinator, attributes["reasons"])
    attributes["reasons"] = [
        in_system_units(reason, VERDICT_UNITS, system) for reason in attributes["reasons"]
    ]
    if attributes["sizing"] is not None:
        attributes["sizing"] = in_system_units(attributes["sizing"], VERDICT_UNITS, system)
    if attributes["breaks"] is not None:
        attributes["breaks"] = _breaks_in_system_units(attributes["breaks"], system)
    return attributes


# I20.2: the breaks' temperatures — each band's ends and the crossover — in °C.
BREAK_UNITS: dict[str, tuple[str, int]] = {
    "low": ("°C", 1),
    "high": ("°C", 1),
    "crossover": ("°C", 1),
}


def _breaks_in_system_units(breaks: dict[str, Any], system: str) -> dict[str, Any]:
    """The breaks with their temperatures in Home Assistant's unit system (I14.13)."""
    return {
        **in_system_units(breaks, BREAK_UNITS, system),
        "bands": [in_system_units(band, BREAK_UNITS, system) for band in breaks["bands"]],
    }


def _gas_unit(coordinator: SmartBoilerCoordinator) -> str | None:
    """The gas meter's unit, as its entity reports it now; ``None`` without a meter, while it
    reports none, or while it is not there (P-75)."""
    entity = coordinator.config.signals.get(Signal.GAS_METER)
    state = coordinator.hass.states.get(entity) if entity else None
    unit = state.attributes.get("unit_of_measurement") if state is not None else None
    return str(unit) if unit else None


def _reasons_text(coordinator: SmartBoilerCoordinator, reasons: list[dict[str, Any]]) -> str:
    """P-39: the diagnosis's reasons as one text — each reason's own, with why it was not
    checked where a detail says so, and the starts' likely cause where one is named (I16.4).
    The Boiler page says each with its figures."""

    def text(attribute: str, code: str) -> str:
        return code_text(coordinator, "sensor", "verdict", attribute, code)

    shown: list[str] = []
    for reason in reasons:
        part = text("reasons", reason["code"])
        detail = reason.get("detail")
        if detail is not None:
            part += f" ({text('detail', detail)})"
        cause = reason.get("cause")
        if cause is not None:
            part += f" ({text('cause', cause)})"
        shown.append(part)
    return ", ".join(shown)


class CriticalZoneSensor(SmartBoilerEntity, SensorEntity):
    _unrecorded_attributes = frozenset({"demand", "deficit", "saturated"})

    def __init__(self, coordinator: SmartBoilerCoordinator, circuit: str) -> None:
        super().__init__(coordinator, "critical_zone", circuit=circuit)

    @property
    def native_value(self) -> str:
        critical = self.coordinator.data.critical[self.circuit or ""]
        if critical.status is not SelectionStatus.OK or critical.zone_id is None:
            return critical.status.value
        view = self.coordinator.data.zones.get(critical.zone_id)
        return view.name if view is not None else critical.zone_id

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        critical = self.coordinator.data.critical[self.circuit or ""]
        attributes = {
            "status": critical.status.value,
            "zone": critical.zone_id,
            "demand": _percent(critical.demand),
            "deficit": _round(critical.deficit, 2),
            "saturated": critical.saturated,
        }
        return in_system_units(attributes, {"deficit": ("K", 2)}, self.system)


def _time(t: float | None) -> str | None:
    return None if t is None else dt_util.utc_from_timestamp(t).isoformat()


_SIGNAL_CODES = frozenset(signal.value for signal in Signal)


def features_shown(features: Mapping[Feature, FeatureState]) -> Mapping[Feature, FeatureState]:
    """The features the "Features" sensor names. I22 (the owner's decision of 2026-12-08): the
    comfort correction is not offered, so the sensor does not name it; its state, inactive,
    still keeps its button and its alarm from being created."""
    if comfort_correction_offered():
        return features
    return {f: state for f, state in features.items() if f is not Feature.COMFORT_CORRECTION}


class FeaturesSensor(SmartBoilerEntity, SensorEntity):
    """The missing-data rule (Y4): how many features are inactive now, and for each its status —
    available, degraded or inactive — with the inputs it lacks as codes and as text. A signal
    dropped because its entity feeds an earlier one is named so, with the signal that kept it;
    a mapped signal that is not known now is named as unavailable."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset(f"{feature.value}_missing_text" for feature in Feature)

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "features")

    @property
    def native_value(self) -> int:
        states = features_shown(self.coordinator.data.features_now).values()
        return sum(1 for state in states if state.status is FeatureStatus.INACTIVE)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        attributes: dict[str, Any] = {}
        missing: set[str] = set()
        for feature, state in features_shown(data.features_now).items():
            attributes[feature.value] = state.status.value
            attributes[f"{feature.value}_missing"] = list(state.missing)
            attributes[f"{feature.value}_missing_text"] = self._missing_text(state)
            missing.update(state.missing)
        attributes["missing"] = sorted(missing)
        return attributes

    def _text(self, code: str) -> str:
        return code_text(self.coordinator, "sensor", "features", "missing", code)

    def _missing_text(self, state: FeatureState) -> str:
        health = self.coordinator.data.health
        shared = iter(state.shared)
        texts: list[str] = []
        for code in state.missing:
            pair = next(shared, None) if code == ENTITY_FOR_TWO_SIGNALS else None
            if pair is not None:
                # "Return temperature: its entity already feeds Flow temperature".
                dropped, kept = pair
                phrase = self._text(code)
                texts.append(f"{self._text(dropped.value)}: {phrase} {self._text(kept.value)}")
                continue
            text = self._text(code)
            signal = Signal(code) if code in _SIGNAL_CODES else None
            if signal is not None and health[signal].status is not SignalStatus.NOT_MAPPED:
                # Mapped, but not known now: named as unavailable.
                text = f"{text} ({self._text('unavailable_now')})"
            texts.append(text)
        return ", ".join(texts)


class ControlStateSensor(ControlEntity, SensorEntity):
    """What control does now and why: mode, reasons, blockers, latch and hand-back; each coded
    list with its text (P-39)."""

    _unrecorded_attributes = frozenset(
        {
            "reasons",
            "reasons_text",
            "blockers_text",
            "latched_by_text",
            "target",
            "heating_on",
            "heating_confirmation",
            "unknown_zones",
            "room_sensor_lost_zones",
            "hand_back_confirmation",
            "comfort_correction",
            "activation_at",
            "relay_state",
            "relay_check",
            "boiler_heats",
            "boiler_called",
            "call_reason",
            "curve_outdoor_now",
            "mixing_circuits",
            "second_circuit",
            "water_basis",
            "water_groups",
            "water_rooms",
            "water_unknown_rooms",
            "setpoint_probe",
            "setpoint_probe_value",
            "boiler_lowest_water",
            *DEMAND_ATTRIBUTES,
            *CUTOFF_ATTRIBUTES,  # W33: only the cut-off's status is recorded
        }
    )

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "control_state")
        self._attr_options = [mode.value for mode in ControlMode]

    @property
    def native_value(self) -> str:
        return self.control.status.mode.value

    def _text(self, attribute: str, codes: tuple[str, ...]) -> str:
        return coded_text(self.coordinator, "sensor", "control_state", attribute, codes)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        attributes = {
            "reasons": list(status.reasons),
            "reasons_text": self._text("reasons", status.reasons),
            "blockers": list(status.blockers),
            "blockers_text": self._text("blockers", status.blockers),
            "target": _round(status.target, 1),
            "heating_on": status.heating_on,
            "heating_confirmation": status.heating_check,
            "hand_back_at": _time(status.hand_back_at),
            "hand_back_confirmation": status.hand_back_check,
            "latched_by": list(status.latched_by),
            "latched_by_text": self._text("latched_by", status.latched_by),
            "unknown_zones": list(status.unknown_zones),
            "room_sensor_lost_zones": list(status.room_sensor_lost_zones),
            "writes_stopped": status.writes_stopped,
            "monitor_failed_since": _time(status.monitor_failed_since),
            **_correction(status),
            # And the outdoor temperature it was decided with, as the curve reads it — the lower
            # of the current and the averaged: the Boiler page puts "where we are" on the curve.
            "curve_outdoor": _round(status.curve_outdoor, 1),
            # I15.2: the outdoor temperature the curve would use now, control on or off — the
            # page's "where we are" while control does not set the water. Read only; it never
            # fills `target`, which automations read.
            "curve_outdoor_now": _round(status.outdoor_effective, 1),
            # I14.11: where that outdoor temperature comes from — the sensor, the weather entity,
            # the last day's mean or the cold-day value without any reading.
            "outdoor_source": status.outdoor_source,
            # Whether the boiler is called and why not, the rooms calling, and when VT's central
            # boiler's activation delay ends (I12).
            "boiler_called": status.boiler_called,
            "call_reason": status.call_reason,
            **demand_attributes(status),
            # W33: the outdoor cut-off, control on or off — while control does not control, a
            # status "holding" reads "would hold". Its value and source are the curve's own,
            # `curve_outdoor_now` and `outdoor_source`.
            **cutoff_attributes(status.cutoff),
            **self._relay(status),
            # I26.2: the hold of VT's "off" in force, in seconds, and where it comes from —
            # recorded: it moves at most once a day, and a look back at the burner needs it.
            "vt_off_hold_s": self.control.off_hold.hold_s,
            "vt_off_hold_source": self.control.off_hold.source.value,
            # I28.5: each circuit behind a mixing valve the plugin runs.
            **_mixing(status, self.system),
            # W32 (R6.3): the circuit the boiler mixes itself.
            **_second_circuit(status, self.system),
            # W32 (R8): whose water the boiler gives now.
            **water_source_attributes(status.water_source),
            # W32 (Q2): a probe of the setpoint running, and the boiler's own lowest water.
            **_boiler_setpoint(status),
        }
        return in_system_units(attributes, _CONTROL_STATE_UNITS, self.system)

    def _relay(self, status: Any) -> dict[str, Any]:
        """The relay path (R15): the relay as seen, where the command stands with it, and
        whether the boiler shows it heats; nothing elsewhere."""
        if self.control.options.write_path is not WritePath.RELAY:
            return {}
        return {
            "relay_state": status.relay_state,
            "relay_check": status.relay_check,
            "boiler_heats": status.boiler_heats,
        }


def _correction(status: Any) -> dict[str, Any]:
    """The comfort correction the session learned, K (P-38); the button resets it. Shown only
    where it is offered — I22 (the owner's decision of 2026-12-08): not in this version."""
    if not comfort_correction_offered():
        return {}
    return {"comfort_correction": _round(status.correction, 2)}


# I14.13: control's attributes holding a temperature or a difference, by unit and decimals.
_CONTROL_STATE_UNITS = {
    "target": ("°C", 1),
    "comfort_correction": ("K", 2),
    "curve_outdoor": ("°C", 1),
    "curve_outdoor_now": ("°C", 1),
    "setpoint_probe_value": ("°C", 1),
    "boiler_lowest_water": ("°C", 1),
    **CUTOFF_UNITS,  # W33: the threshold a temperature, the band a difference
}


# I28.5: a mixing circuit's temperatures; its drive's command and read-back are one where it
# writes a target (A), a position in % where it drives the valve (B).
_MIXING_UNITS = {"target": ("°C", 1), "mixed_water": ("°C", 1)}
_MIXING_TARGET_UNITS = {**_MIXING_UNITS, "command": ("°C", 1), "read_back": ("°C", 1)}


def _mixing(status: Any, system: str) -> dict[str, Any]:
    """I28.5: each circuit behind a mixing valve the plugin runs — its target, the mixed water,
    the drive's command and what its entity shows, the drive's state, a safety close's cause,
    whether its last write failed and which rule holds its valve (W58) —, in Home Assistant's
    unit; nothing without one."""
    if not status.mixing:
        return {}
    return {
        "mixing_circuits": [
            in_system_units(
                dict(item),
                _MIXING_TARGET_UNITS if item.get("drive") == "target" else _MIXING_UNITS,
                system,
            )
            for item in status.mixing
        ]
    }


_SECOND_UNITS = {"target": ("°C", 1), "read_back": ("°C", 1)}


def _second_circuit(status: Any, system: str) -> dict[str, Any]:
    """W32 (R6.3): the circuit the boiler mixes itself — what it does now
    (``core.second_circuit.SecondPhase``), its water, what its device reports back, and why it was
    given back alone (``SecondFault``) —, in Home Assistant's unit; nothing without one."""
    if status.second_circuit is None:
        return {}
    shown = {k: v for k, v in status.second_circuit.items() if k != "write_failed"}
    return {"second_circuit": in_system_units(shown, _SECOND_UNITS, system)}


def water_source_attributes(source: WaterSource | None) -> dict[str, Any]:
    """W32 (R8): whose water the boiler gives now — why (calling, held after the last call, nobody),
    the circuits' IDs, "<circuit>:floor" for the floor rooms of a straight one with water of their
    own, or "main" for the main curve, their rooms, and the rooms of which VT gives nothing; nothing
    where control does not say (``ControlStatus.water_source``)."""
    if source is None:
        return {}
    return {
        "water_basis": source.basis.value,
        "water_groups": list(source.groups),
        "water_rooms": list(source.rooms),
        "water_unknown_rooms": list(source.unknown_rooms),
    }


def _boiler_setpoint(status: Any) -> dict[str, Any]:
    """W32 (Q2): what the boiler's own setpoint shows beside control's: a probe while it runs —
    the warmer value it asks for once, and whether the request goes out again already —, and the
    boiler's own lowest water while it holds that above the request. Nothing otherwise."""
    shown: dict[str, Any] = {}
    if status.setpoint_probe is not None:
        shown["setpoint_probe"] = status.setpoint_probe
        shown["setpoint_probe_value"] = _round(status.setpoint_probe_value, 1)
    if status.boiler_lowest_water is not None:
        shown["boiler_lowest_water"] = _round(status.boiler_lowest_water, 1)
    return shown


class DemandCountSensor(ControlEntity, SensorEntity):
    """The rooms calling for heat now (2026-10-14); unknown with no zone known. Which they are,
    and the circuits they are on, in its attributes. The circuits are recorded: the Boiler page
    replays from them which circuits took water (I12.12), and from ``calling_emitters`` which
    branch of a circuit did (W31.2); the rooms are not."""

    _unrecorded_attributes = frozenset({"calling_zones"})
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "demand_count")

    @property
    def native_value(self) -> int | None:
        return self.control.status.demand_count

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        return {
            "calling_zones": list(status.calling_zones),
            "calling_circuits": list(status.calling_circuits),
            # W31.2 (D2 b): recorded too, so the page tells a past moment's branches.
            "calling_emitters": {
                circuit: list(kinds) for circuit, kinds in status.calling_emitters
            },
        }


class ControlSetpointSensor(ControlEntity, SensorEntity):
    """The flow setpoint as the device confirms it — unknown otherwise, never the requested one —
    with the value written and what the device reports back."""

    _unrecorded_attributes = frozenset({"requested", "read_back", "confirmation", "last_change"})

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "control_setpoint")

    @property
    def native_value(self) -> float | None:
        return _round(self.control.status.confirmed_setpoint, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        attributes = {
            "requested": _round(status.requested, 1),
            "read_back": _round(status.read_back, 1),
            "confirmation": status.setpoint_check,
            "last_change": _time(status.last_change_at),
        }
        units = {"requested": ("°C", 1), "read_back": ("°C", 1)}
        return in_system_units(attributes, units, self.system)


class CurveOutdoorSensor(ControlEntity, SensorEntity):
    """I12.22: the outdoor temperature the curve uses — the lower of the last reading and its
    mean, moved in steps of at least half a kelvin — with the mean, the last reading, where it
    came from and the mean's time constant; unknown before control has decided once."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "curve_outdoor")

    @property
    def native_value(self) -> float | None:
        return _round(self.control.status.curve_outdoor, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        attributes = {
            "mean": _round(status.outdoor_mean, 1),
            "now": _round(status.outdoor_now, 1),
            "source": status.outdoor_source,
            "mean_hours": status.outdoor_mean_hours,
        }
        return in_system_units(attributes, {"mean": ("°C", 1), "now": ("°C", 1)}, self.system)


def _finite(value: float | None) -> float | None:
    """A number to show; ``None`` where it is not known or not a finite number."""
    return value if value is not None and math.isfinite(value) else None


def curve_water_now(options: ControlOptions, outdoor: float | None) -> float | None:
    """I20.9: the water the curve gives at ``outdoor`` — the outdoor temperature control uses
    now — between the lowest and the highest water, by ``core.curve_view.curve_water``, as the
    Boiler page draws the curve. Without a lowest water entered, nothing holds it up (never the
    stand-in control waits on). Unknown where control sets no water (not configured, a relay) or
    the outdoor temperature is not known."""
    loop = options.loop.control
    outdoor = _finite(outdoor)
    if not options.configured or loop.on_off or outdoor is None:
        return None
    return curve_water(
        loop.curve,
        loop.limits,
        loop.circuit_max,
        loop.boiler_max,
        outdoor,
        lowest=not options.lowest_water_stand_in,
    )


def curve_water_attributes(
    options: ControlOptions, status: ControlStatus, *, drives_boiler: bool
) -> dict[str, Any]:
    """I20.9: what the value rests on — the curve (slope, shift, bend), its limits, the outdoor
    temperature used and its source —, whether it drives the boiler now, and, where it is
    offered (I22: not in this version), the comfort correction beside it, never in it; in °C
    and K."""
    loop = options.loop.control
    curve = options.configured and not loop.on_off
    correction = (
        {"comfort_correction": _round(_finite(status.correction), 2)}
        if comfort_correction_offered()
        else {}
    )
    return {
        "slope": round(slope_of(loop.curve), 2) if curve else None,
        "shift": round(loop.curve.offset, 1) if curve else None,
        "exponent": loop.curve.exponent if curve else None,
        "lowest_water": (
            loop.limits.hard_min if curve and not options.lowest_water_stand_in else None
        ),
        "highest_water": highest_water_temperature(loop) if curve else None,
        "outdoor": _round(_finite(status.outdoor_effective), 1),
        "outdoor_source": status.outdoor_source,
        "drives_boiler": drives_boiler,
        **correction,
    }


# I20.9: the attributes holding a temperature or a difference, by unit and decimals.
CURVE_WATER_UNITS = {
    "shift": ("K", 1),
    "lowest_water": ("°C", 1),
    "highest_water": ("°C", 1),
    "outdoor": ("°C", 1),
    "comfort_correction": ("K", 2),
}


class CurveWaterNowSensor(ControlEntity, SensorEntity):
    """I20.9: the water the plugin's curve gives now, control on or off — set beside the water
    the boiler runs on today, on one chart. With control off it is a preview only
    (``drives_boiler`` false). Never what the boiler got ("Control flow setpoint" shows that),
    never the comfort correction, the ramp or a circuit's need; it feeds nothing — not control,
    not Control state's ``target``, no write.

    The outdoor temperature and the comfort correction change at nearly every step: shown, not
    recorded (P33). The curve, its limits, the source and ``drives_boiler`` change only with the
    settings or the switch: recorded, so the history says which curve gave a value."""

    _unrecorded_attributes = frozenset({"outdoor", "comfort_correction"})

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "curve_water_now")

    @property
    def native_value(self) -> float | None:
        return _round(
            curve_water_now(self.control.options, self.control.status.outdoor_effective), 1
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attributes = curve_water_attributes(
            self.control.options, self.control.status, drives_boiler=curve_drives(self.control)
        )
        return in_system_units(attributes, CURVE_WATER_UNITS, self.system)


class MixingSetpointSensor(ControlEntity, SensorEntity):
    """I29.1: a circuit behind a mixing valve the plugin runs — its setpoint, the water control
    gives the valve now, recorded so the page draws its day (Control state's ``mixing_circuits``
    is not recorded: its mixed water changes with every reading). Unknown while control gives
    none — a drive not running, a circuit's settings incomplete. Its drive's state and a safety
    close's cause, recorded too, are the page's lane; the mixed water is the user's own sensor."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: SmartBoilerCoordinator, circuit: str) -> None:
        super().__init__(coordinator, "mixing_setpoint", circuit=circuit)

    def _item(self) -> Mapping[str, Any] | None:
        return next(
            (item for item in self.control.status.mixing if item.get("circuit") == self.circuit),
            None,
        )

    @property
    def native_value(self) -> float | None:
        item = self._item()
        return None if item is None else _round(_temperature(item.get("target")), 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        item = self._item() or {}
        state = item.get("state")
        safety = item.get("safety")
        return {
            "drive_state": state if state in _DRIVE_STATES else None,
            "safety": safety if safety in _SAFETY_CAUSES else None,
        }


_DRIVE_STATES = frozenset(state.value for state in DriveState)
_SAFETY_CAUSES = frozenset(cause.value for cause in SafetyCause)


def _temperature(value: Any) -> float | None:
    """A number that can be a temperature, else ``None`` (a bool, a text, NaN or infinity)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def curve_drives(control: ControlUnit) -> bool:
    """I20.9: whether the curve drives the boiler now — only while control is on and holds it,
    not while another controller has it."""
    status = control.status
    return status.enabled and control.controlling and not status.writes_stopped
