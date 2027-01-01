"""The config entry's options as core objects. No Home Assistant imports.

The config flow writes one options dictionary; everything else reads it through
``EntryConfig.from_options``, so there is a single definition of what each key means and of its
cautious default. A stored value this version does not know raises a ``ConfigError`` naming its
section (``invalid_boiler``, ``invalid_circuit``, ...), which the options flow shows on that
section's step (P-70); so does a section of another shape (PB-06), and a number the form bounds
stored not finite or outside the form's bounds — refused, never used or widened (PB-24). One
entity mapped to two signals is kept for the first in the form's order; the later signal is
dropped and recorded in ``shared_signals`` — control gets a blocker, the monitor runs (X5.2). No
signal is required (X8): flame and flow serve the monitor and water-temperature control, which
gets a blocker without them.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any, SupportsFloat

from .const import (
    BOILER,
    CIRCUITS,
    CONTROL,
    DHW_SETPOINT_CONTROL,
    HOT_WATER_CONTROLS,
    LEVEL,
    LEVEL_SIMPLE,
    MONITOR,
    NOT_SIGNALS,
    PARAMETERS,
    SIGNALS,
    WEATHER,
    ZONES,
    has_control_section,
)
from .control_config import (
    CONTROL_DEFAULTS,
    OFF_BELOW_LOWEST_K,
    OFF_NEAR_HAND_BACK_K,
    VT_THRESHOLD_KEYS,
    ControlMode,
    ControlOptions,
    boiler_class_for,
    circuit_blockers,
    connection_abilities,
    curve_emitters,
    exponent_before,
    map_control_entities,
    mqtt_topic_valid,
    parse_control,
    vt_helper_valid,
    with_boiler_inputs,
    with_default_slope,
)
from .core.alarms import (
    ADD_WATER_RANGE_BAR,
    ANTI_CYCLING_RANGE_MIN,
    CIRCUIT_ALARM_MIN,
    CIRCUIT_ALARM_RISE_K,
    FLUE_GAS_CONDENSING_BAND,
    FLUE_GAS_DATASHEET_MARGIN_K,
    IGNITION_TRIES_RANGE,
    Band,
    add_water_band,
    pressure_high_band,
)
from .core.controller import CORRECTION_DAY_K, CORRECTION_MAX_K
from .core.curve import CURVE_REFERENCE_OUTDOOR_C, SHIFT_BOUNDS, SLOPE_BOUNDS
from .core.device_template import is_route_id
from .core.diagnosis import DiagnosisOptions, good_condensing_for
from .core.installation import (
    Boiler,
    BoilerClass,
    BoilerTechnology,
    BoilerType,
    Circuit,
    CircuitControl,
    DhwType,
    EmitterType,
    HeatSource,
    Installation,
    MixingDrive,
    MixingTarget,
    Zone,
)
from .core.limits import (
    LOWEST_WATER_LOW_TEMPERATURE,
    MAX_STEP_K,
    FlowLimits,
    LowestWaterRule,
)
from .core.loop import DEFAULT_OFF_SETPOINT
from .core.lowest_water import WALL_THERMOSTAT_LOW
from .core.metrics import DEFAULT_SHORT_BURN_S, ModulationScale, condensing_return_for
from .core.mixing import CIRCUIT_MAXIMUM_BOUNDS_C, excess_first
from .core.monitor import MonitorOptions
from .core.parameters import Estimate, ParameterKey, ParameterSet, Source
from .core.signals import SIGNAL_PRECEDENCE, Signal
from .core.starts import link_window
from .core.water import EXCESS_BOUNDS_K, WaterChoice
from .units import format_difference, format_temperature

_LOGGER = logging.getLogger(__name__)


def _ignore_unknown(section: str, key: str) -> None:
    """PB-68: a key this version does not know — saved by a later version, then a downgrade —
    is left out rather than stopping the entry; the user sees it in the log."""
    _LOGGER.warning("Ignoring the unknown %s key %r in the options", section, key)


class ConfigError(ValueError):
    """The options cannot be used; ``code`` is a translation key, ``subject`` what it concerns."""

    def __init__(self, code: str, subject: str | None = None) -> None:
        super().__init__(f"{code}: {subject}" if subject else code)
        self.code = code
        self.subject = subject


# The options form's bounds of every stored number it takes (PB-24); the form reads them here. A
# stored one not finite or outside them — a hand edit, an import — is refused with its section's
# reason. Freshness limits are stored in seconds, the form's 1 to 1440 minutes.
CIRCUIT_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType(
    {
        "max_flow": CIRCUIT_MAXIMUM_BOUNDS_C,  # W42: a stored hold's maximum is judged by it too
        "fixed_temperature": (20.0, 70.0),
        "max_flow_alarm": (20.0, 100.0),
        "max_flow_alarm_min": (1.0, 120.0),
        "needed_temperature": (20.0, 90.0),  # I8 (F3): a circuit run by other automation's
        # I28.1: a mixing valve the plugin runs — its fixed water temperature, and its own
        # curve's slope and shift within the main curve's bounds.
        "mixing_temperature": (20.0, 70.0),
        "mixing_slope": SLOPE_BOUNDS,
        "mixing_shift": SHIFT_BOUNDS,
        # W32: the excess before a circuit's mixer, K — the one a wrong stored value of which is
        # not refused but left out (``stored_excess``).
        "water_excess": EXCESS_BOUNDS_K,
        # W32: water of a circuit's own, and of the floor rooms on a straight one they share.
        "water_slope": SLOPE_BOUNDS,
        "water_shift": SHIFT_BOUNDS,
        "water_temperature": (20.0, 70.0),  # one kind's go higher: ``water_temperature_bounds``
        "floor_slope": SLOPE_BOUNDS,
        "floor_shift": SHIFT_BOUNDS,
        "floor_temperature": (20.0, 70.0),
    }
)
# I14.14: the monitor's judgements have no fields (the owner's decision of 2026-11-29); their
# values live in the code. The days of data the boiler diagnosis needs: 7, the shortest a week
# of weather gives (the integration tests lower it in their one place, to judge at once). The
# days the diagnosis covers: the latest 28 with data — four weeks, longer than the three a
# heat-loss signature needs (Annex 71); no standard sets one (provisional, K4;
# research/2026-11-29-i14-curves-and-thresholds.md). Stored values from before go at minor
# version 27 ("verdict_window_days" below: the key the diagnosis had as the control verdict).
MONITORING_DAYS = 7.0
DIAGNOSIS_WINDOW_DAYS = 28
MONITOR_REMOVED = (
    "condensing_return",
    "short_burn_min",
    "monitoring_days",
    "verdict_window_days",
    "starts_per_hour_limit",
    "unstable_burns_limit",
)
MONITOR_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType(
    {
        "pressure_high_warning": (1.5, 4.0),
        "pressure_high_alarm": (1.5, 4.0),
        "flue_gas_warning": (40.0, 200.0),
        "flue_gas_alarm": (40.0, 200.0),
    }
)
# The owner's decision of 2026-11-30: two facts about the boiler the monitor's alarms follow, each
# optional, in the boiler section — its anti-cycling time (minutes) and its ignition tries before a
# lockout. Neither is a limit: the limits follow from them in the code (``core.alarms``).
ANTI_CYCLING = "anti_cycling_min"
IGNITION_TRIES = "ignition_tries"
BOILER_FACT_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType(
    {
        ANTI_CYCLING: ANTI_CYCLING_RANGE_MIN,
        IGNITION_TRIES: (float(IGNITION_TRIES_RANGE[0]), float(IGNITION_TRIES_RANGE[1])),
    }
)

# I14.13: each temperature (°C) and difference (K) the settings' and messages' texts name, a
# placeholder shown in Home Assistant's unit (``text_placeholders``) — no text holds a degree of
# its own.
TEXT_VALUES: Mapping[str, tuple[str, float | None]] = MappingProxyType(
    {
        "zero": ("°C", 0.0),  # a hand-back value some devices read as "own control"
        "max_flow_default": ("°C", FlowLimits().hard_max),  # a circuit's where none is entered
        "alarm_margin": ("K", CIRCUIT_ALARM_RISE_K),
        "flue_gas_warning_default": ("°C", FLUE_GAS_CONDENSING_BAND.warning),
        "flue_gas_alarm_default": ("°C", FLUE_GAS_CONDENSING_BAND.alarm),
        "flue_gas_datasheet_margin": ("K", FLUE_GAS_DATASHEET_MARGIN_K),  # over the datasheet's
        # The datasheet's full-power test water, 80/60 °C (EN 15502-1).
        "datasheet_flow": ("°C", 80.0),
        "datasheet_return": ("°C", 60.0),
        "wall_thermostat_low": ("°C", WALL_THERMOSTAT_LOW),  # the WHO's lowest indoors
        "hard_min_default": ("°C", float(CONTROL_DEFAULTS["hard_min"])),
        # The owner's decision of 2026-11-30: the lowest water's texts by the boiler's
        # technology — a low-temperature boiler's default and EU Directive 92/42's 35–40 °C, and
        # ASHRAE Guideline 36's lowest supply for non-condensing plants.
        "hard_min_low_temperature": ("°C", LOWEST_WATER_LOW_TEMPERATURE),
        "low_temperature_from": ("°C", 35.0),
        "standard_supply_g36": ("°C", 68.0),
        "correction_day": ("K", CORRECTION_DAY_K),
        "correction_default": ("K", CORRECTION_MAX_K),
        "off_setpoint_default": ("°C", DEFAULT_OFF_SETPOINT),
        "off_gap": ("K", OFF_BELOW_LOWEST_K),
        "hand_back_gap": ("K", OFF_NEAR_HAND_BACK_K),
        "step_limit": ("K", MAX_STEP_K),
        "cold_day_outdoor": ("°C", CURVE_REFERENCE_OUTDOOR_C),
        # W32, the text of a circuit's excess: the makers' usual values before a motor-driven mixer
        # and before a fixed thermostatic valve (``plan-w32-water-by-callers.md``, "The field for
        # the excess").
        "excess_motor_low": ("K", 5.0),
        "excess_motor_high": ("K", 10.0),
        "excess_fixed_low": ("K", 10.0),
        "excess_fixed_high": ("K", 15.0),
    }
)


def text_placeholders(system: str) -> dict[str, str]:
    """``TEXT_VALUES`` as texts in Home Assistant's unit ``system`` (I14.13), to two decimals."""
    return {
        name: format_temperature(value, system, 2)
        if unit == "°C"
        else format_difference(value, system, 2)
        for name, (unit, value) in TEXT_VALUES.items()
        if value is not None
    }


# Each section's reason where it is stored in another shape (PB-06); the circuits are a list,
# every other section a mapping. The zones' own section went with I12.11: the rooms are VT's.
SECTION_CODES: Mapping[str, str] = MappingProxyType(
    {
        SIGNALS: "invalid_signals",
        BOILER: "invalid_boiler",
        CIRCUITS: "invalid_circuit",
        PARAMETERS: "invalid_parameters",
        MONITOR: "invalid_monitor",
        CONTROL: "invalid_control",
    }
)
_LIST_SECTIONS = frozenset({CIRCUITS})


def section_fits(key: str, value: object) -> bool:
    """Whether a stored section has its shape: nothing, a list of mappings for the circuits, a
    mapping for every other section."""
    if value is None:
        return True
    if key in _LIST_SECTIONS:
        return isinstance(value, list | tuple) and all(isinstance(i, Mapping) for i in value)
    return isinstance(value, Mapping)


# I14.7 (N6): gas use estimates, a feature switched on in the boiler's section — the gas meter
# and the gas rates are its inputs.
GAS_USE = "gas_use"
GAS_METER_KEY = "gas_meter"
GAS_RATE_KEYS = ("gas_at_min_power", "gas_at_max_power")


def gas_use(options: Mapping[str, Any]) -> bool:
    """I14.7: whether gas use is estimated — as switched in the boiler's section; an entry from
    before the switch (or with an answer this version cannot read) keeps it on where it has a
    gas meter or a gas rate, off otherwise: a new entry starts off."""
    boiler = options.get(BOILER)
    stored = boiler.get(GAS_USE) if isinstance(boiler, Mapping) else None
    if isinstance(stored, bool):
        return stored
    signals = options.get(SIGNALS)
    parameters = options.get(PARAMETERS)
    metered = isinstance(signals, Mapping) and bool(signals.get(GAS_METER_KEY))
    rated = isinstance(parameters, Mapping) and any(
        parameters.get(key) not in (None, "") for key in GAS_RATE_KEYS
    )
    return metered or rated


def _weather(stored: object) -> str | None:
    """The weather entity: none where nothing, or something empty, is stored. Anything else that
    is no entity ID — a list, a mapping, a number from a hand edit — raises
    ``ConfigError(invalid_signals, weather)``, the form it is picked in, as a section of another
    shape does (PB-06): it once failed the setup before the stored control state was read
    (I19.10)."""
    if not stored:
        return None
    if not isinstance(stored, str):
        raise ConfigError(SECTION_CODES[SIGNALS], WEATHER)
    return stored


def _section(options: Mapping[str, Any], key: str) -> Any:
    """A stored section; none stored, an empty one. One of another shape — a list where a mapping
    belongs, text where a section belongs — raises ``ConfigError(invalid_<section>, key)``
    (PB-06)."""
    value = options.get(key)
    if not section_fits(key, value):
        raise ConfigError(SECTION_CODES[key], key)
    if value is None:
        return [] if key in _LIST_SECTIONS else {}
    return value


@dataclass(frozen=True, slots=True)
class AlarmThresholds:
    """Limits of the current alarms (advanced options). ``pressure_low``: the "add water" band
    from the threshold the user took from the boiler's manual — none by default, and then no
    low-pressure alarm at all (Y1)."""

    pressure_low: Band | None = None
    pressure_high: Band | None = None  # decision 13: none without the user's limits
    flue_gas: Band = FLUE_GAS_CONDENSING_BAND
    # The owner's decision of 2026-11-30: the boiler's anti-cycling time (min) and its ignition
    # tries before a lockout, where the user gives them — the starts and ignition limits follow.
    anti_cycling_min: float | None = None
    ignition_tries: int | None = None

    @property
    def add_water_below(self) -> float | None:
        """The "add water" threshold, bar; ``None``: not entered."""
        return None if self.pressure_low is None else self.pressure_low.alarm


@dataclass(frozen=True, slots=True)
class MonitorConfig:
    monitor: MonitorOptions = field(default_factory=MonitorOptions)
    monitoring_days: float = MONITORING_DAYS
    alarms: AlarmThresholds = field(default_factory=AlarmThresholds)


# The setup's first answers (I6), stored in the boiler section: the connection, the control mode,
# the heat source, the boiler type and its hot-water priority. The boiler class and the hot-water
# kind follow from them and are stored too, so a version without them reads the entry the same.
INVALID_CONNECTION = "invalid_connection"
TECHNOLOGY = "technology"  # the boiler's technology, in the boiler section


@dataclass(frozen=True, slots=True)
class BoilerPanel:
    """The setup's first answers (I6, decisions 1, 6, 7, 8); ``None`` for an entry made before
    them, which works as before."""

    connection: str | None = None  # the route's id (T10)
    control_mode: ControlMode | None = None
    heat_source: HeatSource | None = None
    boiler_type: BoilerType | None = None
    # The owner's decision of 2026-11-30: condensing, low-temperature or standard (EU Directive
    # 92/42's types), for a boiler that burns fuel; ``None`` for an entry made before the
    # question — its ``condensing`` answer says the rest (``LowestWaterRule.of``).
    technology: BoilerTechnology | None = None
    dhw_priority: bool = True  # hot water takes the heat from the rooms while it runs
    # The MQTT topics the boiler interface publishes under (decision 9): the OTGW firmware's top
    # level and node, EMS-ESP's base; ``None`` where not given.
    mqtt_top: str | None = None
    mqtt_node: str | None = None
    ems_esp_base: str | None = None


def _answer[E: StrEnum](kind: type[E], data: Mapping[str, Any], key: str) -> E | None:
    """One of the setup's first answers; none stored, ``None``; one this version does not know
    raises ``ConfigError(invalid_connection, key)`` (decision 12)."""
    raw = data.get(key)
    if raw is None:
        return None
    try:
        return kind(raw)
    except ValueError as err:
        raise ConfigError(INVALID_CONNECTION, key) from err


def _route(data: Mapping[str, Any]) -> str | None:
    """The connection stored: a route's id, whether or not a checked device file gives it
    (T10) — one none gives, from a later version or with its file gone, is read, and monitors
    only (T4); none stored, ``None``; a value no route can have (a hand edit) raises
    ``ConfigError(invalid_connection, "connection")`` (decision 12)."""
    raw = data.get("connection")
    if raw is None:
        return None
    if not is_route_id(raw):
        raise ConfigError(INVALID_CONNECTION, "connection")
    return str(raw)


def _panel(data: Mapping[str, Any]) -> BoilerPanel:
    """The setup's first answers from the boiler section. A mode the connection cannot do, as
    its device file says — a hand edit — cannot be read either; where no checked file gives the
    connection, the mode is read as stored: control is blocked for it, the monitor runs (T4)."""
    connection = _route(data)
    mode = _answer(ControlMode, data, "control_mode")
    abilities = None if connection is None else connection_abilities(connection)
    if abilities is not None and mode is not None and mode not in abilities.modes:
        raise ConfigError(INVALID_CONNECTION, "control_mode")
    return BoilerPanel(
        connection=connection,
        control_mode=mode,
        heat_source=_answer(HeatSource, data, "heat_source"),
        boiler_type=_answer(BoilerType, data, "type"),
        technology=_answer(BoilerTechnology, data, TECHNOLOGY),
        dhw_priority=_flag(INVALID_CONNECTION, data, "dhw_priority", True),
        mqtt_top=_topic(data, "mqtt_top"),
        mqtt_node=_topic(data, "mqtt_node"),
        ems_esp_base=_topic(data, "ems_esp_base"),
    )


def _topic(data: Mapping[str, Any], key: str) -> str | None:
    """A stored MQTT topic level; none stored, ``None``; one with a wildcard, a space or a
    slash at an end cannot be read (decision 12)."""
    raw = data.get(key)
    if raw in (None, ""):
        return None
    if not isinstance(raw, str) or not mqtt_topic_valid(raw) or raw != raw.strip():
        raise ConfigError(INVALID_CONNECTION, key)
    return raw


def lowest_water_rule(options: Mapping[str, Any]) -> LowestWaterRule:
    """What the stored options' lowest water temperature rests on (the owner's decision of
    2026-11-30): the boiler's technology, and whether it burns fuel — read leniently for the
    forms, an answer this version cannot read counting as not given; the parser names it."""
    raw = options.get(BOILER)
    boiler: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    try:
        technology = BoilerTechnology(boiler[TECHNOLOGY]) if TECHNOLOGY in boiler else None
    except ValueError:
        technology = None
    try:
        source = HeatSource(boiler["heat_source"]) if "heat_source" in boiler else None
    except ValueError:
        source = None
    burns_fuel = source is None or source.burns_fuel
    return LowestWaterRule.of(technology, boiler.get("condensing", True) is not False, burns_fuel)


def _resolved_boiler(data: Mapping[str, Any], panel: BoilerPanel) -> Mapping[str, Any]:
    """The boiler section as the analysis reads it: where the panel is answered, the class and
    the hot-water kind follow from it, whatever a hand edit left beside them — the class from
    the connection's device file; where no checked file gives it, the class stored stays."""
    resolved = dict(data)
    if panel.connection is not None and panel.control_mode is not None:
        boiler_class = boiler_class_for(panel.connection, panel.control_mode)
        if boiler_class is not None:
            resolved["class"] = boiler_class.value
    if panel.boiler_type is not None:
        resolved["dhw"] = panel.boiler_type.dhw.value
    return resolved


@dataclass(frozen=True, slots=True)
class EntryConfig:
    level: str
    signals: dict[Signal, str]
    weather: str | None
    # The circuits and how the options map the rooms to them; the rooms themselves are VT's,
    # known at run time (I12.11, ``Installation.with_rooms``).
    installation: Installation
    parameters: ParameterSet
    circuit_flow_entities: dict[str, str]
    monitor: MonitorConfig
    control: ControlOptions = field(default_factory=ControlOptions)
    control_problem: str | None = None  # why control was left out (non-strict parsing only)
    # Signals dropped because their entity feeds an earlier signal, each with the signal that
    # kept it (X5.2): inactive and named; control is blocked.
    shared_signals: Mapping[Signal, Signal] = field(default_factory=dict)
    panel: BoilerPanel = field(default_factory=BoilerPanel)  # the setup's first answers (I6)
    # I14.7: gas use estimated; off, neither the gas meter nor the gas rates reach the monitor.
    gas_use: bool = True
    # I8 (decision F3): circuits run by other automation's request and need entities.
    circuit_request_entities: dict[str, str] = field(default_factory=dict)
    # W61 (R8): the entity that says whether a ticked circuit's own way is open, by circuit — only
    # for a circuit that asks by its entity, has its own way and names one.
    circuit_way_entities: dict[str, str] = field(default_factory=dict)
    # Each circuit as the user knows it — its name, else its number (I8, decision F2) — by ID.
    circuit_names: dict[str, str] = field(default_factory=dict)
    circuit_need_entities: dict[str, str] = field(default_factory=dict)
    # I28.1: each mixing circuit's drive entity — A's target entity, B's valve entity.
    mixing_drive_entities: dict[str, str] = field(default_factory=dict)
    # I30: each circuit's own return sensor, for the page only — control never reads it.
    circuit_return_entities: dict[str, str] = field(default_factory=dict)
    # I14.20: the user's own hot-water controls by their field (``const.HOT_WATER_CONTROLS``):
    # the Boiler page's, which nothing of the plugin's reads or writes.
    hot_water_controls: Mapping[str, str] = field(default_factory=dict)
    # I14.12: VT's threshold entities the user picked under "Link with Versatile Thermostat",
    # read for the analyses only — kept here so that no read-back is one of them (I19.6).
    vt_thresholds: tuple[str, ...] = ()

    @property
    def hot_water_controls_in_use(self) -> tuple[str, ...]:
        """I19.2: the user's hot-water controls where the boiler type has hot water — as the
        hot-water panel shows them; a type that is not known keeps them. For a type without hot
        water they stay stored, hidden and used by nothing: none."""
        kind = self.panel.boiler_type
        if kind is not None and not kind.heats_hot_water:
            return ()
        return tuple(self.hot_water_controls.values())

    @property
    def setpoint_read_back(self) -> str | None:
        """The control's setpoint read-back, recorded into the history where the boiler's CH
        setpoint signal is not mapped: the lowest water temperature's evidence reads the setpoint
        from it while the plugin sets the water (X6). ``None`` otherwise."""
        if Signal.CH_SETPOINT in self.signals or not self.control.configured:
            return None
        return self.control.confirmed_entity

    @property
    def vt_boiler_helper(self) -> str | None:
        """I12.7b: the helper VT's central boiler switches, where control picks a valid one — its
        history says when VT called for heat; ``None`` otherwise (monitoring only)."""
        helper = self.control.vt_boiler_helper
        return helper if vt_helper_valid(helper) else None

    def blocker_circuits(self, blocker: str) -> str:
        """W32: the names of the circuits a configuration blocker concerns, as its text gives them
        (``control_config.circuit_blockers``); a dash for a blocker that names none."""
        named = (
            *self.entities_beside_control,
            *self.hot_water_controls_in_use,
            *self.circuit_return_entities.values(),
        )
        concerned = circuit_blockers(self.installation, self.control, self.signals, named).get(
            blocker, ()
        )
        return ", ".join(self.circuit_names.get(cid, cid) for cid in concerned) or "-"

    @property
    def watched_entities(self) -> tuple[str, ...]:
        """Every entity whose changes the plugin follows — never VT's climates: the rooms are
        read through ``vtherm_api`` at each refresh and control step (I12.11)."""
        entities = [
            *self.signals.values(),
            *self.circuit_flow_entities.values(),
            *self.circuit_request_entities.values(),
            *self.circuit_way_entities.values(),
            *self.circuit_need_entities.values(),
        ]
        if self.weather:
            entities.append(self.weather)
        if self.setpoint_read_back:
            entities.append(self.setpoint_read_back)
        return tuple(dict.fromkeys(entities))

    @property
    def entities_beside_control(self) -> tuple[str, ...]:
        """I19.6: every entity the options name beside the signals and what control writes and
        reads — each circuit's flow, request and need entities as read, the rooms with their
        devices and those left outside the boiler, the weather, VT's thresholds —, none of which
        may be a read-back. The circuits' return sensors bind the circuit the boiler mixes alone
        (``config_blockers``)."""
        entities = [
            *self.circuit_flow_entities.values(),
            *self.circuit_request_entities.values(),
            *self.circuit_way_entities.values(),
            *self.circuit_need_entities.values(),
            *self.mixing_drive_entities.values(),  # I28.1
        ]
        for zone in self.installation.zones:
            entities += [zone.zone_id, *sorted(zone.devices)]
        for circuit in self.installation.circuits:
            entities += sorted(circuit.outside_zones)
        if self.weather:
            entities.append(self.weather)
        entities += self.vt_thresholds
        return tuple(dict.fromkeys(entities))

    @classmethod
    def from_options(cls, options: Mapping[str, Any], strict_control: bool = True) -> EntryConfig:
        """The entry's configuration. ``strict_control=False`` (at setup): a control section that
        cannot be used leaves control out with ``control_problem`` set instead of failing, so
        the monitor keeps running and a hand-back still owed can go out."""
        signals, shared = _signals(_section(options, SIGNALS))
        gas = gas_use(options)
        if not gas:  # I14.7: the gas inputs stay in the options, unused
            signals.pop(Signal.GAS_METER, None)
        stored_boiler = _section(options, BOILER)
        panel_problem: str | None = None
        try:
            panel = _panel(stored_boiler)
        except ConfigError as err:
            # Decision 12: an answer this version does not know leaves control out at setup,
            # the monitor running; the options show it on its panel.
            if strict_control:
                raise
            panel, panel_problem = BoilerPanel(), str(err)
        boiler_data = _resolved_boiler(stored_boiler, panel)
        boiler = Boiler(
            _enum(BoilerClass, boiler_data, "class", BoilerClass.READ_ONLY, "invalid_boiler"),
            _enum(DhwType, boiler_data, "dhw", DhwType.NONE, "invalid_boiler"),
            _flag("invalid_boiler", boiler_data, "condensing", True),
            _flag("invalid_boiler", boiler_data, "bypass", False),
            _flag("invalid_boiler", boiler_data, "count_pauses", False),
        )
        circuits, circuit_entities = _circuits(_section(options, CIRCUITS))
        installation = Installation(boiler, circuits, _zones(_section(options, CIRCUITS)))
        errors = [i for i in installation.issues() if i.severity.value == "error"]
        if errors:
            raise ConfigError(errors[0].code.value, errors[0].subject)
        stored_parameters = _section(options, PARAMETERS)
        if not gas:
            stored_parameters = {
                k: v for k, v in stored_parameters.items() if k not in GAS_RATE_KEYS
            }
        parameters = _parameters(stored_parameters)
        monitor = _monitor(_section(options, MONITOR), boiler_data)
        control_problem: str | None = None
        try:
            control = _control(
                _section(options, CONTROL),
                installation,
                parameters,
                panel,
                _section(options, SIGNALS),
                frozenset(circuit_entities.requests),
                circuit_entities,
            )
        except ConfigError as err:
            if strict_control:
                raise
            control, control_problem = ControlOptions(), str(err)
        if panel_problem is not None and has_control_section(options):
            control, control_problem = ControlOptions(), panel_problem
        return cls(
            level=str(options.get(LEVEL, LEVEL_SIMPLE)),
            signals=signals,
            weather=_weather(options.get(WEATHER)),
            installation=installation,
            parameters=parameters,
            circuit_flow_entities=circuit_entities.flow,
            circuit_request_entities=circuit_entities.requests,
            circuit_way_entities=circuit_entities.ways,
            circuit_names=circuit_names(options),
            circuit_need_entities=circuit_entities.needs,
            mixing_drive_entities=circuit_entities.drives,
            circuit_return_entities=circuit_entities.returns,
            monitor=monitor,
            control=control,
            control_problem=control_problem,
            shared_signals=shared,
            panel=panel,
            gas_use=gas,
            hot_water_controls=_hot_water_controls(_section(options, SIGNALS)),
            vt_thresholds=_vt_thresholds(options.get(CONTROL)),
        )


type EntityVisit = Callable[[str, str], str]


def named_entities(options: Mapping[str, Any]) -> dict[str, tuple[str, ...]]:
    """Every entity the options name, each with the fields that name it (``signals.flame``,
    ``zones`` — a circuit's rooms —, ``control.setpoint_entity``, ...) — what a rename is
    followed in and a removal names (P-19). Options of another shape (a hand edit) are read as
    far as they go."""
    found: dict[str, list[str]] = {}

    def note(field_name: str, entity: str) -> str:
        found.setdefault(entity, []).append(field_name)
        return entity

    _map_entities(options, note)
    return {entity: tuple(fields) for entity, fields in found.items()}


def rename_entity(options: Mapping[str, Any], old: str, new: str) -> dict[str, Any]:
    """The options with the entity ``old`` renamed ``new`` wherever they name it (P-19: Home
    Assistant renamed it); equal to them where they do not. The stored options are not
    touched."""
    return _map_entities(options, lambda _field, entity: new if entity == old else entity)


def _map_entities(options: Mapping[str, Any], visit: EntityVisit) -> dict[str, Any]:
    """The options rebuilt with ``visit(field, entity)`` for every entity they name — one list
    of fields for following and for renaming. A part of another shape stays as it is."""
    result = dict(options)
    signals = options.get(SIGNALS)
    if isinstance(signals, Mapping):
        result[SIGNALS] = {
            key: _visit(visit, f"{SIGNALS}.{key}", value) for key, value in signals.items()
        }
    if WEATHER in options:
        result[WEATHER] = _visit(visit, WEATHER, options[WEATHER])
    circuits = options.get(CIRCUITS)
    if isinstance(circuits, list):
        result[CIRCUITS] = [_circuit_entities(visit, item) for item in circuits]
    control = options.get(CONTROL)
    if isinstance(control, Mapping):
        result[CONTROL] = map_control_entities(
            control, lambda key, entity: visit(f"{CONTROL}.{key}", entity)
        )
    return result


def _visit(visit: EntityVisit, field_name: str, value: Any) -> Any:
    return visit(field_name, value) if isinstance(value, str) and value else value


def _visit_item(
    visit: EntityVisit, item: Mapping[str, Any], key: str, field_name: str
) -> dict[str, Any]:
    result = dict(item)
    if key in item:
        result[key] = _visit(visit, field_name, item[key])
    return result


def _circuit_entities(visit: EntityVisit, item: Any) -> Any:
    """A circuit with its sensors, the entities of its own controller or mixing valve and the
    zones it lists visited (I8, decision F4: the zones are the circuits')."""
    if not isinstance(item, Mapping):
        return item
    prefix = f"{CIRCUITS}.{item.get('id')}"
    result = _visit_item(visit, item, "flow_entity", f"{prefix}.flow_entity")
    result = _visit_item(visit, result, RETURN_ENTITY, f"{prefix}.{RETURN_ENTITY}")  # I30
    # I8 (F3); W42: a mixing valve's entity too, of the drive in force — the other drive's, kept
    # hidden, names nothing: not followed, not missed, free for another field.
    drive = _mixing_drive(item)
    driven = () if drive is None else (MIXING_DRIVE_ENTITIES[drive],)
    # W32: the entities of a circuit the boiler mixes, while it is one; kept hidden otherwise.
    second = SECOND_ENTITIES if item.get("control") == CircuitControl.THROUGH_BOILER else ()
    for key in (REQUEST_ENTITY, OWN_WAY_ENTITY, NEEDED_ENTITY, *driven, *second):
        result = _visit_item(visit, result, key, f"{prefix}.{key}")
    for key in (CIRCUIT_ZONES, *CIRCUIT_EMITTERS):
        listed = item.get(key)
        if isinstance(listed, list):  # named as the zones, as before: no internal ID shown
            result[key] = [_visit(visit, ZONES, entity) for entity in listed]
    devices = item.get(CIRCUIT_DEVICES)
    if isinstance(devices, Mapping):  # by zone (I8.8b): the zone and its devices both
        result[CIRCUIT_DEVICES] = {
            _visit(visit, ZONES, zone): (
                [_visit(visit, CIRCUIT_DEVICES, e) for e in entities]
                if isinstance(entities, list)
                else entities
            )
            for zone, entities in devices.items()
        }
    return result


def _enum[E: StrEnum](kind: type[E], data: Mapping[str, Any], key: str, default: E, code: str) -> E:
    """A stored choice; one this version does not know raises ``ConfigError(code, key)``."""
    try:
        return kind(data.get(key, default))
    except ValueError as err:
        raise ConfigError(code, key) from err


def _signals(data: Mapping[str, Any]) -> tuple[dict[Signal, str], dict[Signal, Signal]]:
    """The mapped signals, in the form's order, and those dropped because their entity feeds an
    earlier one (each with the signal that kept it): one entity feeds one signal (X5.2). A field
    left empty maps nothing."""
    given: dict[Signal, str] = {}
    for key, entity in data.items():
        # Control's read-back only (I8.5b), the user's hot-water controls (I14.20).
        if not entity or key in NOT_SIGNALS:
            continue
        try:
            signal = Signal(key)
        except ValueError:
            _ignore_unknown("signals", key)
            continue
        given[signal] = str(entity)
    # I14.20: one entity picked for the hot-water setpoint serves both — a writable number whose
    # value is the boiler's own (EMS-ESP's) is read as the setpoint where none other is picked.
    control = _hot_water_controls(data).get(DHW_SETPOINT_CONTROL)
    if (
        Signal.DHW_SETPOINT not in given
        and control is not None
        and control.split(".", 1)[0] in ("number", "input_number")
        and control not in given.values()
    ):
        given[Signal.DHW_SETPOINT] = control
    signals: dict[Signal, str] = {}
    shared: dict[Signal, Signal] = {}
    owner: dict[str, Signal] = {}
    for signal in SIGNAL_PRECEDENCE:
        entity = given.get(signal)
        if entity is None:
            continue
        if entity in owner:
            shared[signal] = owner[entity]
            continue
        owner[entity] = signal
        signals[signal] = entity
    # No signal is required for the entry (X8): a home with only a relay is monitored too, and
    # water-temperature control gets a blocker where flame or flow is missing.
    return signals, shared


def _hot_water_controls(data: Mapping[str, Any]) -> dict[str, str]:
    """I14.20: the user's hot-water controls the signals section names; another shape names none."""
    return {
        key: data[key] for key in HOT_WATER_CONTROLS if isinstance(data.get(key), str) and data[key]
    }


def _vt_thresholds(data: Any) -> tuple[str, ...]:
    """I14.12: VT's threshold entities the control section names; a section or a value of
    another shape names none — read leniently, so a control section that cannot be used leaves
    the monitor running (``strict_control=False``)."""
    if not isinstance(data, Mapping):
        return ()
    return tuple(
        str(data[key]) for key in VT_THRESHOLD_KEYS if isinstance(data.get(key), str) and data[key]
    )


def _read[T](code: str, key: str, read: Callable[[], T]) -> T:
    """A stored value read by ``read``; one that cannot be read — of a kind this version does
    not know, not a number, missing where required — raises ``ConfigError(code, key)``."""
    try:
        return read()
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise ConfigError(code, key) from err


def _bounded(
    code: str, data: Mapping[str, Any], key: str, bounds: tuple[float, float]
) -> float | None:
    """A stored number the form bounds; none stored, ``None``. One that is not a finite number
    within ``bounds`` — nan, inf, out of range, a flag — raises ``ConfigError(code, key)``: never
    used, never widened (PB-24)."""
    raw = data.get(key)
    value = None if isinstance(raw, bool) else _read(code, key, lambda: _float_or_none(raw))
    if value is None and raw in (None, ""):
        return None
    low, high = bounds
    if value is None or not low <= value <= high:  # nan fails too
        raise ConfigError(code, key)
    return value


def _flag(code: str, data: Mapping[str, Any], key: str, default: bool) -> bool:
    """A stored yes or no; none stored, ``default``. Anything else — "false" as text, a number —
    raises ``ConfigError(code, key)``: never read as true (PB-24)."""
    value = data.get(key)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ConfigError(code, key)
    return value


def _item_text(item: Any, key: str, code: str) -> str:
    """A list item's required text (a circuit's ID, a zone's entity); missing or of another
    shape, ``ConfigError(code, key)``."""
    try:
        return str(item[key])
    except (KeyError, TypeError, IndexError) as err:
        raise ConfigError(code, key) from err


def _circuit_number(item: Mapping[str, Any], key: str) -> float | None:
    return _bounded("invalid_circuit", item, key, CIRCUIT_BOUNDS[key])


def water_temperature_bounds(control: CircuitControl) -> tuple[float, float]:
    """W32: what a circuit's own fixed water may be, °C: of one run by other automation what its
    "Water temperature needed" takes, whose place it takes — a fan heater, a tank —, else
    ``CIRCUIT_BOUNDS``'s."""
    other = control is CircuitControl.SEPARATE
    return CIRCUIT_BOUNDS[NEEDED_TEMPERATURE if other else WATER_TEMPERATURE]


# W32 (the owner, 2026-12-24): how much warmer the boiler's water must be than the water after a
# circuit's mixer, K — the user's, asked for the kinds of ``core.mixing.EXCESS_FIRST_K``.
WATER_EXCESS = "water_excess"
# W32: a circuit's water as the user chose it (``core.water.WaterChoice``: the main curve, a curve
# of its own or one temperature), for every kind but a mixing valve the plugin runs, and the
# numbers the choice reads; what merely stands without the choice switches nothing on.
WATER_CHOICE = "water_choice"
WATER_SLOPE = "water_slope"
WATER_SHIFT = "water_shift"
WATER_TEMPERATURE = "water_temperature"
# W32: the same for the rooms marked underfloor on a straight circuit they share with others.
FLOOR_CHOICE = "floor_choice"
FLOOR_SLOPE = "floor_slope"
FLOOR_SHIFT = "floor_shift"
FLOOR_TEMPERATURE = "floor_temperature"
# W32: whether a circuit run by other automation has a mixer — "yes" or "no"; anything else is no
# answer.
HAS_MIXER = "has_mixer"
HAS_MIXER_ANSWERS = {"yes": True, "no": False}


def stored_excess(circuit: Mapping[str, Any]) -> float | None:
    """A stored circuit's excess, K; ``None`` where none is stored. A wrong one — a hand edit: no
    number, not finite, out of bounds — is left out with a warning in the log, so its kind's first
    value holds: it never raises the water, and never stops the heating as a refused entry
    would."""
    raw = circuit.get(WATER_EXCESS)
    if raw in (None, ""):
        return None
    low, high = CIRCUIT_BOUNDS[WATER_EXCESS]
    number = isinstance(raw, int | float) and not isinstance(raw, bool)
    if number and low <= raw <= high:  # nan fails too
        return float(raw)
    _LOGGER.warning("Ignoring a circuit's stored %s: %r is no value it takes", WATER_EXCESS, raw)
    return None


# What a circuit run by other automation reads (I8, decision F3): whether it asks for heat,
# and the water it needs.
REQUEST_ENTITY = "request_entity"
# W61 (R8): such a circuit may have its own way for the water — its request then passes the guard
# of open valves — and an entity that says whether that way is open (``on`` or ``open``).
OWN_WAY = "own_way"
OWN_WAY_ENTITY = "own_way_entity"
NEEDED_ENTITY = "needed_entity"
NEEDED_TEMPERATURE = "needed_temperature"
# I14.1: whether a circuit fed straight from the boiler feeds underfloor loops without their own
# mixer — "yes", "no" or "dont_know", asked beside its type.
UNMIXED_UNDERFLOOR = "unmixed_underfloor"
UNMIXED_UNDERFLOOR_ANSWERS = {"yes": True, "no": False, "dont_know": None}
# I14.8 (N28): the VT thermostats on a circuit that VT's central boiler leaves out on purpose —
# by the user's choice in the repair or the circuit's form: no rooms, never asking for heat.
OUTSIDE_BOILER = "outside_boiler"
# I28.1: a mixing valve the plugin runs — what its water follows ("fixed" or "curve"), the fixed
# temperature, its own curve's slope and shift, how the valve is driven ("target": A, a
# controller that takes a target; "position": B, a valve that takes a position) and the drive's
# entity for each. Its mixed water's sensor is the circuit's own flow sensor (``flow_entity``).
MIXING_TARGET = "mixing_target"
MIXING_TEMPERATURE = "mixing_temperature"
MIXING_SLOPE = "mixing_slope"
MIXING_SHIFT = "mixing_shift"
MIXING_DRIVE = "mixing_drive"
MIXING_TARGET_ENTITY = "mixing_target_entity"
MIXING_VALVE_ENTITY = "mixing_valve_entity"
# I28.1 (EN 1264-4 §4.2.2.5.1; Buderus, Viessmann, Wolf, ESBE make it a condition): a floor behind a
# mixing valve the plugin runs has its own safety limiter — "independent of the control unit, and
# which operates even in the absence of electric power" —, as the user confirms; without it,
# control is blocked.
FLOOR_LIMITER = "floor_limiter"
# I30 (the owner, 2026-12-11: whoever has the sensors can add them): a circuit's own return sensor,
# beside its own flow sensor (``flow_entity``), for every circuit — a straight one's left empty are
# the boiler's. Shown on the page only: control never reads it.
RETURN_ENTITY = "return_entity"
# W32 (R6.3): a circuit the boiler mixes itself — the entities that set its water and switch it
# (ESPHome: the second circuit's setpoint and enable; EMS-ESP: the module's water and its pump),
# and on ESPHome those that say whether the boiler has it, whether it runs and what its water is.
SECOND_SETPOINT = "second_setpoint"
SECOND_SWITCH = "second_switch"
SECOND_PRESENT = "second_present"
SECOND_ACTIVE = "second_active"
SECOND_READ_BACK = "second_read_back"
SECOND_ENTITIES = (
    SECOND_SETPOINT, SECOND_SWITCH, SECOND_PRESENT, SECOND_ACTIVE, SECOND_READ_BACK,
)  # fmt: skip
# EMS-ESP: whether a control unit of the boiler runs the circuit, and whether the module's pump
# command carries the water it reported last — "yes" or "no"; no answer to the second is "yes".
BOILER_CONTROLS_CIRCUIT = "boiler_controls_circuit"
SECOND_PUMP_WITH_SETPOINT = "second_pump_with_setpoint"
YES_NO_ANSWERS = {"yes": True, "no": False}
MIXING_DRIVE_ENTITIES = {
    MixingDrive.TARGET: MIXING_TARGET_ENTITY,
    MixingDrive.POSITION: MIXING_VALVE_ENTITY,
}


@dataclass(frozen=True, slots=True)
class CircuitEntities:
    """The entities circuits name: a mixed or fixed circuit's own flow sensor, and a circuit
    run by other automation's request and need (I8, decision F3) — each by circuit."""

    flow: dict[str, str] = field(default_factory=dict)
    requests: dict[str, str] = field(default_factory=dict)
    ways: dict[str, str] = field(default_factory=dict)  # W61: a circuit's "its way is open"
    needs: dict[str, str] = field(default_factory=dict)
    drives: dict[str, str] = field(default_factory=dict)  # I28.1: a mixing valve's drive entity
    returns: dict[str, str] = field(default_factory=dict)  # I30: a circuit's own return sensor


def _circuits(data: Any) -> tuple[tuple[Circuit, ...], CircuitEntities]:
    if not data:
        return (Circuit("main"),), CircuitEntities()
    circuits: list[Circuit] = []
    entities = CircuitEntities()
    for item in data:
        circuit_id = _item_text(item, "id", "invalid_circuit")
        max_flow = _circuit_number(item, "max_flow")
        alarm_at = alarm_s = None
        if max_flow is not None:
            # Decision 10: the too-hot alarm's temperature and time, pre-filled with the maximum
            # + 5 K and 10 minutes where none is stored — never empty.
            alarm_at = _circuit_number(item, "max_flow_alarm")
            if alarm_at is None:
                alarm_at = max_flow + CIRCUIT_ALARM_RISE_K
            minutes = _circuit_number(item, "max_flow_alarm_min")
            alarm_s = (CIRCUIT_ALARM_MIN if minutes is None else minutes) * 60.0
        control = _enum(
            CircuitControl, item, "control", CircuitControl.UNMIXED_SHARED, "invalid_circuit"
        )
        other = control is CircuitControl.SEPARATE  # its request and need, kept otherwise
        own_way = other and _own_way(item)  # W61: its own way for the water, kept otherwise
        # I14.1: an answer this version does not know, or one edited by hand, is no answer.
        answer = item.get(UNMIXED_UNDERFLOOR)
        underfloor = UNMIXED_UNDERFLOOR_ANSWERS.get(answer) if isinstance(answer, str) else None
        # I14.8: the thermostats outside the boiler on purpose; anything but entity IDs passed.
        outside = item.get(OUTSIDE_BOILER)
        mixing = control is CircuitControl.MIXING_VALVE  # I28.1: its settings, kept otherwise
        drive = _mixing_drive(item)
        # W32: the questions of the circuit's kind; another kind's answers are kept, never read.
        straight = control is CircuitControl.UNMIXED_SHARED
        through = control is CircuitControl.THROUGH_BOILER
        own_water = straight or other or through or control is CircuitControl.PASSIVE_FIXED
        second = {
            key: str(item[key])
            for key in (SECOND_ENTITIES if through else ())
            if isinstance(item.get(key), str) and item[key]
        }
        mixer = item.get(HAS_MIXER)
        has_mixer = HAS_MIXER_ANSWERS.get(mixer) if other and isinstance(mixer, str) else None
        circuits.append(
            Circuit(
                circuit_id,
                control,
                _circuit_number(item, "fixed_temperature"),
                max_flow,
                alarm_at,
                alarm_s,
                _circuit_number(item, NEEDED_TEMPERATURE) if other else None,
                unmixed_underfloor=underfloor,
                outside_zones=frozenset(
                    zone
                    for zone in (outside if isinstance(outside, list) else [])
                    if isinstance(zone, str) and zone
                ),
                mixing_target=_stored_answer(MixingTarget, item.get(MIXING_TARGET))
                if mixing
                else None,
                mixing_temperature=_circuit_number(item, MIXING_TEMPERATURE) if mixing else None,
                mixing_slope=_circuit_number(item, MIXING_SLOPE) if mixing else None,
                mixing_shift=_circuit_number(item, MIXING_SHIFT) if mixing else None,
                mixing_drive=drive,
                floor_limiter=mixing and item.get(FLOOR_LIMITER) is True,
                water_excess=(
                    None if excess_first(control, has_mixer) is None else stored_excess(item)
                ),
                water_choice=(
                    _stored_answer(WaterChoice, item.get(WATER_CHOICE)) if own_water else None
                ),
                water_slope=_circuit_number(item, WATER_SLOPE) if own_water else None,
                water_shift=_circuit_number(item, WATER_SHIFT) if own_water else None,
                water_temperature=(
                    _bounded(
                        "invalid_circuit",
                        item,
                        WATER_TEMPERATURE,
                        water_temperature_bounds(control),
                    )
                    if own_water
                    else None
                ),
                floor_choice=(
                    _stored_answer(WaterChoice, item.get(FLOOR_CHOICE)) if straight else None
                ),
                floor_slope=_circuit_number(item, FLOOR_SLOPE) if straight else None,
                floor_shift=_circuit_number(item, FLOOR_SHIFT) if straight else None,
                floor_temperature=_circuit_number(item, FLOOR_TEMPERATURE) if straight else None,
                has_mixer=has_mixer,
                second_setpoint=second.get(SECOND_SETPOINT),
                second_switch=second.get(SECOND_SWITCH),
                second_present=second.get(SECOND_PRESENT),
                second_active=second.get(SECOND_ACTIVE),
                second_read_back=second.get(SECOND_READ_BACK),
                boiler_controls=_yes_no(item, BOILER_CONTROLS_CIRCUIT) if through else None,
                second_pump_with_setpoint=(
                    not through or _yes_no(item, SECOND_PUMP_WITH_SETPOINT) is not False
                ),
                own_way=own_way,
            )
        )
        if drive is not None and item.get(MIXING_DRIVE_ENTITIES[drive]):
            entities.drives[circuit_id] = str(item[MIXING_DRIVE_ENTITIES[drive]])
        if item.get("flow_entity"):
            entities.flow[circuit_id] = str(item["flow_entity"])
        if item.get(RETURN_ENTITY):
            entities.returns[circuit_id] = str(item[RETURN_ENTITY])
        for key, found in ((REQUEST_ENTITY, entities.requests), (NEEDED_ENTITY, entities.needs)):
            if other and item.get(key):
                found[circuit_id] = str(item[key])
        # W61 (R8): the entity of its way counts only with the tick, and only where the circuit
        # asks by an entity; unticked, it stays stored and unused.
        if own_way and circuit_id in entities.requests and item.get(OWN_WAY_ENTITY):
            entities.ways[circuit_id] = str(item[OWN_WAY_ENTITY])
    return tuple(circuits), entities


def _own_way(item: Mapping[str, Any]) -> bool:
    """W61 (R8): whether a circuit is ticked "has its own way for the water"; a stored value that
    is no yes or no counts as not ticked, with a log line."""
    raw = item.get(OWN_WAY)
    if raw is None or isinstance(raw, bool):
        return raw is True
    _LOGGER.warning("Ignoring a circuit's stored %s: %r is no yes or no", OWN_WAY, raw)
    return False


def _yes_no(item: Mapping[str, Any], key: str) -> bool | None:
    """A stored "yes" or "no"; anything else — none stored, a hand edit — is no answer."""
    answer = item.get(key)
    return YES_NO_ANSWERS.get(answer) if isinstance(answer, str) else None


def _mixing_drive(item: Mapping[str, Any]) -> MixingDrive | None:
    """How a circuit's mixing valve is driven; ``None`` for a circuit without one the plugin runs,
    or without an answer."""
    if item.get("control") != CircuitControl.MIXING_VALVE:
        return None
    return _stored_answer(MixingDrive, item.get(MIXING_DRIVE))


def _stored_answer[E: StrEnum](kind: type[E], raw: object) -> E | None:
    """A stored answer of ``kind``; ``None`` for none, or one this version does not know (a hand
    edit, a later version's): no answer — control waits for it."""
    try:
        return kind(raw) if isinstance(raw, str) else None
    except ValueError:
        return None


def circuit_label(circuit: object, index: int) -> str:
    """A circuit as the menu and its form name it: its name, else its number (I8, F2)."""
    name = circuit.get("name") if isinstance(circuit, Mapping) else None
    return str(name) if name not in (None, "") else str(index + 1)


def circuit_names(options: Mapping[str, Any]) -> dict[str, str]:
    """Each stored circuit's name as the user knows it, by its internal ID, which is never
    shown; the one the options imply where none is stored."""
    circuits = options.get(CIRCUITS)
    if not isinstance(circuits, list) or not circuits:
        return {"main": circuit_label(None, 0)}
    return {
        str(circuit["id"]): circuit_label(circuit, index)
        for index, circuit in enumerate(circuits)
        if isinstance(circuit, Mapping) and circuit.get("id") not in (None, "")
    }


def circuits_hold_zones(circuits: Any) -> bool:
    """I8 (decision F4): the zones are the circuits' — each lists those it feeds; an entry from
    before minor version 20 (or a hand edit) still names a circuit in each zone."""
    return isinstance(circuits, list) and any(
        isinstance(item, Mapping) and CIRCUIT_ZONES in item for item in circuits
    )


# I8 (decisions F2, F4): what a circuit lists — the rooms it feeds, and of them those with
# underfloor heating and those with convectors (the rest radiators). With one circuit every room
# is its (I12.11): only the emitter lists are kept.
CIRCUIT_ZONES = "zones"
CIRCUIT_EMITTERS = {"underfloor": EmitterType.UNDERFLOOR, "convectors": EmitterType.CONVECTOR}
# I8.8b (decision F2): of a room a circuit feeds only in part — a room in two circuits — the
# room's devices it feeds, by room; a room without an entry is the circuit's whole.
CIRCUIT_DEVICES = "devices"


def zones_on_circuits(options: Mapping[str, Any]) -> dict[str, Any] | None:
    """The circuits and the zones' section as minor version 20 stored them (I8.7c, decisions F2
    and F4), from an entry that names a circuit in each zone: each circuit lists the zones it
    feeds, and of them those with underfloor heating and with convectors; the zones' section
    keeps whether a zone's valves close when it is off (minor version 25 drops it). A zone
    naming no circuit is the one circuit's, where there is one; with none stored, the one the
    options imply (``main``, fed straight) gets them. ``None`` where the circuits hold the zones
    already, or the stored shapes leave nothing to move safely — zones or circuits of another
    shape, a zone naming a circuit that is not there, or none among several: the check reports
    them."""
    zones = options.get(ZONES)
    circuits = options.get(CIRCUITS)
    if circuits_hold_zones(circuits):
        return None
    if circuits is None or circuits == []:
        if not isinstance(zones, list) or not zones:
            return None
        circuits = [{"id": "main", "control": CircuitControl.UNMIXED_SHARED.value}]
    listed = [] if zones is None else zones
    if not isinstance(circuits, list) or not isinstance(listed, list):
        return None
    if not all(isinstance(c, Mapping) and c.get("id") not in (None, "") for c in circuits):
        return None
    if not all(isinstance(z, Mapping) and z.get("entity_id") for z in listed):
        return None
    lists: dict[str, dict[str, list[str]]] = {
        str(c["id"]): {CIRCUIT_ZONES: [], "underfloor": [], "convectors": []} for c in circuits
    }
    only = next(iter(lists)) if len(lists) == 1 else None
    for zone in listed:
        circuit = zone.get("circuit") or only
        if circuit is None or str(circuit) not in lists:
            return None
        found = lists[str(circuit)]
        entity = str(zone["entity_id"])
        found[CIRCUIT_ZONES].append(entity)
        for key, emitter in CIRCUIT_EMITTERS.items():
            if zone.get("emitter") == emitter.value:
                found[key].append(entity)
    moved: dict[str, Any] = {
        CIRCUITS: [
            {**c, **{k: v for k, v in lists[str(c["id"])].items() if v or k == CIRCUIT_ZONES}}
            for c in circuits
        ]
    }
    if zones is not None:
        moved[ZONES] = [
            {"entity_id": str(z["entity_id"]), "closes_when_off": True}
            for z in listed
            if z.get("closes_when_off") is True
        ]
    return moved


def rooms_from_vt(options: Mapping[str, Any]) -> dict[str, Any]:
    """I12.11 (minor version 25, the user's decision of 2026-11-25): the rooms are VT's — the
    thermostats VT hands over and counts for its central boiler — so the zones' own section
    goes, and with it whether a zone's valves close when it is off (it served only the plugin's
    frost protection, gone at minor version 24). With one circuit every room is its: its own list
    of rooms and the devices it fed of them go, its emitter lists stay. With several, each keeps
    its list — the mapping of rooms to circuits. A circuit list of another shape is left as it
    is, for the options' check to report."""
    moved = {key: value for key, value in options.items() if key != ZONES}
    circuits = options.get(CIRCUITS)
    if isinstance(circuits, list) and len(circuits) == 1 and isinstance(circuits[0], Mapping):
        moved[CIRCUITS] = [
            {k: v for k, v in circuits[0].items() if k not in (CIRCUIT_ZONES, CIRCUIT_DEVICES)}
        ]
    return moved


def _zones(circuits: Sequence[Any]) -> tuple[Zone, ...]:
    """How the options map the rooms to the circuits (I12.11; I8, decisions F2 and F4). With one
    circuit, every room is its at run time (``Installation.with_rooms``): only the rooms its
    emitter lists name are kept here, with their emitter — a list of rooms or devices stored
    beside them (a hand edit) is not read. With several, each circuit's rooms, their emitters as
    it lists them and, for a room it feeds in part, its devices (I8.8b); a room in two circuits
    whole is the installation check's to report."""
    zones: list[Zone] = []
    for circuit in circuits:
        if not isinstance(circuit, Mapping):
            raise ConfigError("invalid_circuit", "-")
        circuit_id = _item_text(circuit, "id", "invalid_circuit")
        emitters: dict[str, EmitterType] = {}
        for key, emitter in CIRCUIT_EMITTERS.items():
            for entity in _zone_list(circuit, key, circuit_id):
                emitters.setdefault(entity, emitter)
        if len(circuits) == 1:
            zones.extend(Zone(entity, circuit_id, emitter) for entity, emitter in emitters.items())
            continue
        listed = _zone_list(circuit, CIRCUIT_ZONES, circuit_id)
        devices = _device_lists(circuit, circuit_id, listed)
        for entity_id in listed:
            emitter = emitters.get(entity_id, EmitterType.RADIATOR)
            zones.append(Zone(entity_id, circuit_id, emitter, devices.get(entity_id, frozenset())))
    return tuple(zones)


def curve_exponent_before(options: Mapping[str, Any]) -> float:
    """I14.11: the exponent the curve ran with before, where the user entered none
    (``control_config.exponent_before``), from the circuits as stored; the radiators' where they
    cannot be read."""
    try:
        circuits, _ = _circuits(_section(options, CIRCUITS))
        zones = _zones(_section(options, CIRCUITS) or ())
    except ConfigError:
        circuits, zones = (), ()
    return exponent_before(circuits, zones)


def with_default_curve(options: Mapping[str, Any], rooms: Sequence[str]) -> dict[str, Any]:
    """I14.12 (the owner's decision of 2026-11-30): the options with the default slope stored in
    a control section that sets the water and holds none (``control_config.with_default_slope``),
    from the rooms the curve serves — the circuits as stored, with the rooms VT hands over now
    (``rooms``); none known where the options cannot be read. Anything else as it is."""
    result = dict(options)
    control = result.get(CONTROL)
    if not isinstance(control, Mapping):
        return result
    try:
        installation = EntryConfig.from_options(options, strict_control=False).installation
        emitters = curve_emitters(installation.with_rooms(rooms))
    except AttributeError, KeyError, TypeError, ValueError:  # ConfigError among them
        emitters = frozenset()
    result[CONTROL] = with_default_slope(control, emitters)
    return result


def _device_lists(
    circuit: Mapping[str, Any], circuit_id: str, listed: Sequence[str]
) -> dict[str, frozenset[str]]:
    """A circuit's devices by zone (I8.8b): only for a zone it lists, each a list of entities."""
    raw = circuit.get(CIRCUIT_DEVICES)
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ConfigError("invalid_circuit", circuit_id)
    devices: dict[str, frozenset[str]] = {}
    for zone, entities in raw.items():
        if zone not in listed or not isinstance(entities, list) or not entities:
            raise ConfigError("invalid_circuit", circuit_id)
        if not all(isinstance(e, str) and e for e in entities):
            raise ConfigError("invalid_circuit", circuit_id)
        devices[zone] = frozenset(entities)
    return devices


def _zone_list(circuit: Mapping[str, Any], key: str, circuit_id: str) -> list[str]:
    raw = circuit.get(key)
    if raw is None:
        return []
    if not isinstance(raw, list) or not all(isinstance(e, str) and e for e in raw):
        raise ConfigError("invalid_circuit", circuit_id)
    return list(raw)


# I14.11 (the owner's note 8): the building's values are measured only — the heat loss, the
# heating threshold — and its design outdoor temperature is no longer asked: the design load is
# reckoned at the parameter's own default. One still stored (a hand edit; the migration drops
# them) is left out.
NOT_ENTERED = frozenset(
    {ParameterKey.LOSS_COEFFICIENT, ParameterKey.HEATING_THRESHOLD, ParameterKey.DESIGN_OUTDOOR}
)


def _parameters(data: Mapping[str, Any]) -> ParameterSet:
    parameters = ParameterSet()
    for key, value in data.items():
        if value is None or value == "":
            continue
        try:
            parameter = ParameterKey(key)
        except ValueError:
            _ignore_unknown("parameters", key)
            continue
        if parameter in NOT_ENTERED:
            _LOGGER.warning("Ignoring the %s in the options: it is measured, not entered", key)
            continue
        try:
            parameters = parameters.with_estimate(parameter, Estimate(float(value), Source.ENTERED))
        except ValueError as err:
            raise ConfigError("implausible_parameter", key) from err
    return parameters


def _monitor_value(data: Mapping[str, Any], key: str, default: float | None) -> float:
    """A stored monitor number within the form's bounds; none stored, ``default``."""
    value = _bounded("invalid_monitor", data, key, MONITOR_BOUNDS[key])
    if value is None:
        value = default
    if value is None:  # a band without a default limit: nothing to fall back on
        raise ConfigError("invalid_monitor", key)
    return value


def _monitor(data: Mapping[str, Any], boiler: Mapping[str, Any]) -> MonitorConfig:
    """The monitor's settings: the flue-gas and pressure limits the user enters; the rest in the
    code (I14.14) — the condensing return and the "good condensing" share from the heat source
    (a fuel not said is judged as natural gas), the short burn, the days of data and the
    diagnosis's window; "shortly before" a heating start from the boiler's anti-cycling time
    (I16.4). A value from before stored for them is not read."""
    monitoring_days = MONITORING_DAYS
    alarms = _alarm_thresholds(data, boiler)
    return MonitorConfig(
        monitor=MonitorOptions(
            condensing_return=condensing_return_for(boiler.get("heat_source")),
            short_burn_s=DEFAULT_SHORT_BURN_S,
            modulation_scale=_enum(
                ModulationScale, boiler, "modulation_scale", ModulationScale.RANGE, "invalid_boiler"
            ),
            # Declared without hot water: every burn heats. Never declared: burns are told apart.
            has_dhw=boiler.get("dhw") != DhwType.NONE,
            diagnosis=DiagnosisOptions(
                min_days=monitoring_days,
                condensing_boiler=_flag("invalid_boiler", boiler, "condensing", True),
                good_condensing_share=good_condensing_for(boiler.get("heat_source")),
            ),
            # Never shorter than the monitoring period: the diagnosis could not be reached.
            diagnosis_window_days=max(DIAGNOSIS_WINDOW_DAYS, math.ceil(monitoring_days)),
            # I16.4: "shortly before" a heating start follows the boiler's anti-cycling time.
            start_link_s=link_window(alarms.anti_cycling_min),
        ),
        monitoring_days=monitoring_days,
        alarms=alarms,
    )


def _band(data: Mapping[str, Any], name: str, default: Band) -> Band:
    warning = _monitor_value(data, f"{name}_warning", default.warning)
    alarm = _monitor_value(data, f"{name}_alarm", default.alarm)
    # The alarm limit lies beyond the warning limit, on the dangerous side.
    if (alarm <= warning) if default.rising else (alarm >= warning):
        raise ConfigError("alarm_limits_out_of_order", name)
    return Band(warning, alarm, default.rising, default.hysteresis)


def _pressure_high(data: Mapping[str, Any]) -> Band | None:
    """The high-pressure band (decision 13): each limit optional, none by default; the alarm
    above the warning only where both are set."""
    warning, alarm = (
        _bounded("invalid_monitor", data, key, MONITOR_BOUNDS[key])
        for key in ("pressure_high_warning", "pressure_high_alarm")
    )
    if warning is not None and alarm is not None and alarm <= warning:
        raise ConfigError("alarm_limits_out_of_order", "pressure_high")
    return pressure_high_band(warning, alarm)


# Decision 13 of 0.2.3 (SB-18): minor version 5 took the high-pressure limits' defaults away;
# an entry from before keeps the ones it ran with (2.5 / 2.8 bar), so no alarm drops silently.
MIGRATED_PRESSURE_HIGH = (("pressure_high_warning", 2.5), ("pressure_high_alarm", 2.8))


def migrated_pressure_high(options: Mapping[str, Any]) -> dict[str, Any] | None:
    """The monitor section of an entry from before decision 13 with the water pressure mapped,
    each high-pressure limit it did not store set to the one it ran with; a stored limit stays
    as stored. ``None``: nothing to write — the pressure not mapped, both limits stored, or a
    section of another shape, which the reader refuses with its reason."""
    signals = options.get("signals")
    monitor = options.get("monitor", {})
    if not isinstance(signals, Mapping) or not isinstance(monitor, Mapping):
        return None
    if not signals.get(Signal.PRESSURE.value):
        return None
    missing = {k: v for k, v in MIGRATED_PRESSURE_HIGH if monitor.get(k) in (None, "")}
    return {**monitor, **missing} if missing else None


# 0.2.1's low-pressure limits and their defaults (Y1's migration).
OLD_LOW_PRESSURE = (("pressure_low_warning", 1.0), ("pressure_low_alarm", 0.7))


def migrated_monitor(monitor: Mapping[str, Any]) -> dict[str, Any]:
    """Y1's entry migration of the monitor section: 0.2.1's two low-pressure limits go; the
    first of them stored with a value other than its default — the warning, else the alarm —
    becomes the "add water" threshold, where it lies within 0.1–2.0 bar (provisional, K4);
    at their defaults (1.0 / 0.7 bar) nothing is carried over: none by default. A threshold
    already stored is kept."""
    result = {k: v for k, v in monitor.items() if k not in dict(OLD_LOW_PRESSURE)}
    if result.get("add_water_below") not in (None, ""):
        return result
    for key, default in OLD_LOW_PRESSURE:
        try:
            value = _float_or_none(monitor.get(key))
        except TypeError, ValueError:
            continue
        if value is None or not math.isfinite(value) or value == default:
            continue
        low, high = ADD_WATER_RANGE_BAR
        if low <= value <= high:
            result["add_water_below"] = round(value, 1)
        break
    return result


def _add_water(data: Mapping[str, Any]) -> Band | None:
    """The "add water" band (Y1): none without a threshold; one outside 0.1–2.0 bar — a hand
    edit — cannot be used. 0.2.1's two low-pressure limits are no longer read."""
    key = "add_water_below"
    threshold = _read("invalid_monitor", key, lambda: _float_or_none(data.get(key)))
    if threshold is None:
        return None
    low, high = ADD_WATER_RANGE_BAR
    if not low <= threshold <= high:
        raise ConfigError("invalid_monitor", key)
    return add_water_band(threshold)


def boiler_fact(boiler: Mapping[str, Any], key: str) -> float | None:
    """A fact about the boiler the alarms follow (``BOILER_FACT_BOUNDS``), as stored; none
    stored, ``None``. One outside its bounds, not a number, or tries that are not whole raises
    ``ConfigError(invalid_boiler, key)`` (PB-24)."""
    value = _bounded("invalid_boiler", boiler, key, BOILER_FACT_BOUNDS[key])
    if key == IGNITION_TRIES and value is not None and not value.is_integer():
        raise ConfigError("invalid_boiler", key)
    return value


def _alarm_thresholds(data: Mapping[str, Any], boiler: Mapping[str, Any]) -> AlarmThresholds:
    tries = boiler_fact(boiler, IGNITION_TRIES)
    return AlarmThresholds(
        pressure_low=_add_water(data),
        pressure_high=_pressure_high(data),
        flue_gas=_band(data, "flue_gas", FLUE_GAS_CONDENSING_BAND),
        anti_cycling_min=boiler_fact(boiler, ANTI_CYCLING),
        ignition_tries=None if tries is None else int(tries),
    )


def _control(
    data: Mapping[str, Any],
    installation: Installation,
    parameters: ParameterSet,
    panel: BoilerPanel | None = None,
    signals: Mapping[str, Any] | None = None,
    requests: frozenset[str] = frozenset(),
    circuit_entities: CircuitEntities | None = None,
) -> ControlOptions:
    panel = BoilerPanel() if panel is None else panel
    # I8.4b: the firmware's topics are the connection's, stored once; I8.5b: the read-backs are
    # boiler signals.
    topics = {"mqtt_top": panel.mqtt_top, "mqtt_node": panel.mqtt_node}
    burns_fuel = panel.heat_source is None or panel.heat_source.burns_fuel
    lowest_water = LowestWaterRule.of(panel.technology, installation.boiler.condensing, burns_fuel)
    try:
        return parse_control(
            with_boiler_inputs(data, topics, signals),
            installation,
            parameters.value(ParameterKey.MAX_CH_SETPOINT),
            connection=panel.connection,
            control_mode=panel.control_mode,
            requests=requests,
            ways=frozenset() if circuit_entities is None else frozenset(circuit_entities.ways),
            lowest_water=lowest_water,
            mixing_sensors={} if circuit_entities is None else circuit_entities.flow,
            mixing_drives={} if circuit_entities is None else circuit_entities.drives,
        )
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise ConfigError("invalid_control", str(err)) from err


def _float_or_none(value: object) -> float | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str | SupportsFloat):
        raise TypeError(f"not a number: {value!r}")
    return float(value)


def _value_or(value: float | None, default: float) -> float:
    return default if value is None else value
