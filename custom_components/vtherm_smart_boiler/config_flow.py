"""Config flow and options flow.

The level (simple or advanced) changes which fields are shown, never how the plugin behaves:
a field that is not shown keeps its cautious default. Every step reads and writes one part of
the options dictionary that ``config.EntryConfig`` interprets.

What the forms offer is checked again on submit (P-79): each entity field's domain, integration
and — for an entity that has reported — device class, zones being Versatile Thermostat climates
only; one entity for one signal and one role; the gateway or MQTT integration set up; the
curve's values fitting together. A value stored that this version does not know shows on its
section's step, never as an exception (P-70). An options edit that would add a blocker to
control asks for confirmation first (Open after R6 #3); every save but the level's reloads the
integration, which hands the boiler back while control holds it (P-67, provisional, K4).

The setup opens with how the boiler is connected (I6): the connection, the heat source and the
boiler type, then the control mode — chosen on purpose, no default — with condensing and the
hot-water priority where they apply, then the name and the level. The boiler class follows from
the connection; an entry made before the panels keeps its stored class and is offered the panels
in the options, pre-filled where its stored write path names the connection.

The write path suits the boiler class: a flow-setpoint boiler gets the setpoint paths, an on/off
boiler the relay (X8), the other classes only "no control"; monitoring only, or room values until
0.3, offers "no control" alone. The relay path asks for the relay and
its own settings — pre-filled from Versatile Thermostat's central boiler where it can be moved
over, shown for confirmation and never saved without the user — then its behaviour step, which
shows VT's activation delay at every level; no signal is required for the entry.
"""

from __future__ import annotations

import copy
import math
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from enum import StrEnum
from types import MappingProxyType
from typing import Any

import probatio as vol  # voluptuous's successor in Home Assistant (2026.9; typed from 2026.10)
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector
from homeassistant.helpers.translation import async_get_translations

from .boiler_decider import vt_asks_decider
from .config import (
    ANTI_CYCLING,
    BOILER_CONTROLS_CIRCUIT,
    BOILER_FACT_BOUNDS,
    CIRCUIT_BOUNDS,
    CIRCUIT_DEVICES,
    CIRCUIT_EMITTERS,
    CIRCUIT_ZONES,
    FLOOR_CHOICE,
    FLOOR_LIMITER,
    FLOOR_SHIFT,
    FLOOR_SLOPE,
    FLOOR_TEMPERATURE,
    GAS_METER_KEY,
    GAS_USE,
    HAS_MIXER,
    HAS_MIXER_ANSWERS,
    IGNITION_TRIES,
    MIXING_DRIVE,
    MIXING_DRIVE_ENTITIES,
    MIXING_SHIFT,
    MIXING_SLOPE,
    MIXING_TARGET,
    MIXING_TARGET_ENTITY,
    MIXING_TEMPERATURE,
    MIXING_VALVE_ENTITY,
    MONITOR_BOUNDS,
    NEEDED_ENTITY,
    NEEDED_TEMPERATURE,
    OUTSIDE_BOILER,
    OWN_WAY,
    OWN_WAY_ENTITY,
    REQUEST_ENTITY,
    RETURN_ENTITY,
    SECOND_ACTIVE,
    SECOND_ENTITIES,
    SECOND_PRESENT,
    SECOND_PUMP_WITH_SETPOINT,
    SECOND_READ_BACK,
    SECOND_SETPOINT,
    SECOND_SWITCH,
    SECTION_CODES,
    TECHNOLOGY,
    UNMIXED_UNDERFLOOR,
    UNMIXED_UNDERFLOOR_ANSWERS,
    WATER_CHOICE,
    WATER_EXCESS,
    WATER_SHIFT,
    WATER_SLOPE,
    WATER_TEMPERATURE,
    YES_NO_ANSWERS,
    ConfigError,
    EntryConfig,
    boiler_fact,
    circuit_label,
    lowest_water_rule,
    rooms_from_vt,
    section_fits,
    stored_excess,
    text_placeholders,
    water_temperature_bounds,
    with_default_curve,
    zones_on_circuits,
)
from .config import gas_use as stored_gas_use
from .const import (
    BOILER,
    CH_ENABLED,
    CIRCUITS,
    CONTROL,
    CONTROL_RESTARTING,
    DHW_ENABLE_CONTROL,
    DHW_SETPOINT_CONTROL,
    DOMAIN,
    LEVEL,
    LEVEL_ADVANCED,
    LEVEL_SIMPLE,
    MONITOR,
    MQTT_DOMAIN,
    OPENTHERM_GW_DOMAIN,
    PARAMETERS,
    READ_BACK_SIGNALS,
    RELAY_READS,
    RELAY_SIGNALS,
    SETUP_LEFT,
    SIDEBAR_PAGE,
    SIGNALS,
    VT_DOMAIN,
    WEATHER,
    has_control_section,
    sidebar_page_on,
)
from .control_config import (
    COMFORT_CORRECTION_KEYS,
    CONFIRMATION_BLOCKERS,
    CONTROL_BOUNDS,
    CONTROL_DEFAULTS,
    CURVE_BOUNDS,
    CURVE_DEFAULTS,
    CUTOFF_BOUNDS,
    CUTOFF_DEFAULTS,
    FALL_RATE,
    GATEWAY_TOPOLOGIES,
    GUARD_BOUNDS,
    GUARD_DEFAULTS,
    HAND_BACK_TIMEOUT_DEFAULT_MIN,
    HAND_BACK_TIMEOUT_MIN,
    HARD_MIN_FOR,
    HOLD_LAST_VALVES,
    INTERFACE_CONTROL_KEYS,
    LEAST_PAUSE,
    LEAST_PAUSE_MIN,
    MQTT_TOPIC_KEYS,
    NO_CONTROL_MODES,
    OUTDOOR_CUTOFF,
    OUTDOOR_CUTOFF_BAND,
    OUTDOOR_CUTOFF_TEMPERATURE,
    PATH_TOPOLOGIES,
    PAUSE_BOUNDS,
    PAUSE_DEFAULTS,
    READ_BACK_IN_ANOTHER_ROLE,
    READ_BACK_PATHS,
    RELAY_DEFAULTS,
    RELAY_DOMAINS,
    RELAY_KEYS,
    SECOND_SETPOINT_DOMAINS,
    SECOND_STATE_DOMAINS,
    SECOND_SWITCH_DOMAINS,
    TARGET_KEYS,
    VALVE_GUARD,
    VALVE_GUARD_FROST_KEPT,
    VALVE_GUARD_OPENING_MIN,
    VALVE_GUARD_SMALL_ROOMS,
    VALVE_GUARD_START,
    VALVE_GUARD_STOP,
    VALVE_GUARD_WAIT_MIN,
    VT_DEVICE_THRESHOLD,
    VT_HELPER,
    VT_HELPER_DOMAIN,
    VT_POWER_THRESHOLD,
    VT_THRESHOLD_KEYS,
    AlarmReaction,
    Connection,
    ConnectionForm,
    ControlMode,
    ControlOptions,
    HandBack,
    Suggestions,
    ThermostatKind,
    Topology,
    ValueEffect,
    WritePath,
    boiler_class_for,
    comfort_correction_offered,
    config_blockers,
    connection_abilities,
    connection_fixed_write_types,
    connection_form,
    connection_modes,
    connection_suggested_by,
    connection_topologies,
    connection_write_path,
    curve_problems,
    fixed_keys,
    hand_back_value_problems,
    heating_writes,
    kind_contradicts_topology,
    lowest_above_max,
    mqtt_topic_valid,
    off_too_close_to_lowest,
    offered_connections,
    own_room_controller_offered,
    parse_thermostat_kind,
    read_backs_in_another_role,
    safety_for,
    second_device,
    shown_as,
    stored_frost_kept,
    stored_small_rooms,
    vt_helper_valid,
    water_fall_applies,
    with_boiler_inputs,
    write_ignored_offered,
)
from .core.alarms import (
    ADD_WATER_RANGE_BAR,
    CIRCUIT_ALARM_MIN,
    CIRCUIT_ALARM_RISE_K,
    FLUE_GAS_CONDENSING_BAND,
)
from .core.building import trusted
from .core.curve import DEFAULT_SLOPE_UNDERFLOOR, HeatingCurve, curve_of, default_slope
from .core.device_template import (
    BY_TOPIC,
    BY_UNIQUE_ID,
    LIMIT_TEXTS,
    is_route_id,
    topic_fields,
)
from .core.guards import WriteType
from .core.hand_back import RestartKind
from .core.installation import (
    BoilerClass,
    BoilerTechnology,
    BoilerType,
    CircuitControl,
    DhwType,
    EmitterType,
    HeatSource,
    Installation,
    MixingDrive,
    MixingTarget,
    SecondDevice,
)
from .core.least_times import pause_problem
from .core.limits import LOWEST_WATER_CONDENSING, FlowLimits
from .core.metrics import ModulationScale
from .core.mixing import excess_first as kind_excess_first
from .core.near_freezing import FROST_BELOW, FROST_RELEASE
from .core.outdoor_cutoff import RETURN_FLOOR_C, STEP, CutoffProblem, cutoff_problem
from .core.parameters import Estimate, ParameterKey, ParameterSet, Source
from .core.relay import TIMER_MIN_S, RelayPowerOn, RelayReports, RelayRest, RelayTimer
from .core.signals import SIGNAL_SPECS, Signal, SignalKind
from .core.valve_guard import (
    GAP_PCT,
    OPENING_DEFAULT_MIN,
    START_DEFAULT_PCT,
    STOP_DEFAULT_PCT,
    WAIT_DEFAULT_MIN,
    WAIT_DEFAULT_RELAY_MIN,
    GuardProblem,
    advised_wait_min,
    guard_problem,
    opening_time_s,
)
from .core.water import WaterChoice
from .device_template_loader import async_read_device_files
from .mixing_drive import TARGET_DOMAINS, VALVE_DOMAINS, target_cannot_take, valve_cannot_take
from .transport.entities import (
    read_bounds,
    read_grid,
    relay_hvac_modes,
    restart_reading,
    temperature_unit_of,
    through_cloud,
    unitless,
)
from .units import (
    FAHRENHEIT,
    format_temperature,
    number_text,
    shown_bounds,
    shown_kind,
    shown_step,
    shown_unit,
    shown_value,
    stored_value,
    system_unit,
)
from .vtherm_link import (
    RoomOpenings,
    VThermLink,
    any_handed_over,
    holds_thermostats,
    not_counted,
    relay_of_boiler_interface,
    relay_used_by_zone,
    room_devices,
    room_name,
    rooms,
    rooms_in_area,
    vt_climates_registered,
    vt_delay_last_told,
    vt_entity,
    vt_holds_valves,
    vt_threshold_entities,
    zones_on_boiler_thermostat,
)

# --- field definitions ----------------------------------------------------------------------

_BINARY = {"domain": "binary_sensor"}
_TEMPERATURE = {"domain": "sensor", "device_class": "temperature"}

# signal -> (entity filter, shown at the simple level), in the signals' precedence
# (``core.signals.SIGNAL_PRECEDENCE``): where one entity is picked for two, the later is refused.
SIGNAL_FIELDS: dict[str, tuple[dict[str, Any], bool]] = {
    "flame": (_BINARY, True),
    "flow": (_TEMPERATURE, True),
    "return": (_TEMPERATURE, True),
    "modulation": ({"domain": "sensor"}, True),  # in %: no device class, checked on submit
    "dhw_active": (_BINARY, True),
    # I14.20: hot water as the boiler runs it, only shown — its temperature (ID 26), the setpoint
    # the boiler confirms (ID 56) and the user's own entity that changes it, hot water enabled by
    # the master; at the advanced level the user's hot-water on/off and the boiler's own
    # switch-on difference (EMS-ESP's "hysteresis on"). Each only where the boiler heats hot
    # water. I22.4 (the owner's decision 3 of 2026-12-08): the "heat now" script or button went
    # with the built-in run — a press is a request the user's automation acts on.
    "dhw_temperature": (_TEMPERATURE, True),
    "dhw_setpoint": (_TEMPERATURE, True),
    # The setpoint's own entity may be a climate too (the owner, 2026-11-30: hot water has no VT
    # thermostat) — never one of VT's, refused on submit (``hot_water_control_error``).
    DHW_SETPOINT_CONTROL: (
        {"domain": ["number", "input_number", "water_heater", "climate"]},
        True,
    ),
    "dhw_enabled": (_BINARY, True),
    DHW_ENABLE_CONTROL: ({"domain": ["switch", "select", "input_boolean"]}, False),
    "dhw_hysteresis": ({"domain": ["sensor", "number", "input_number"]}, False),
    "pressure": ({"domain": "sensor", "device_class": "pressure"}, True),
    "outdoor": (_TEMPERATURE, True),
    # I8.5b (decision D3): the setpoint the boiler received — control's setpoint read-back,
    # taken as the read-back was (no device class asked) — and heating on/off as the boiler gets
    # it, control's read-back only: both shown at any level where control reads them back.
    "ch_setpoint": ({"domain": ["sensor", "number", "input_number"]}, False),
    CH_ENABLED: ({"domain": ["binary_sensor", "switch", "input_boolean"]}, False),
    "ch_active": (_BINARY, False),
    "pump_running": (_BINARY, False),
    "flue_gas": (_TEMPERATURE, False),
    "gas_meter": ({"domain": "sensor", "device_class": ["gas", "energy"]}, False),
    # X8: the boiler's electric power, only a relay's proof that the boiler heats.
    "boiler_power": ({"domain": "sensor", "device_class": "power"}, False),
    "room_setpoint": (_TEMPERATURE, False),
    "room_temperature": (_TEMPERATURE, False),
    # Y1, boiler protection: the boiler's own low-water-pressure fault (simple level) and
    # another fault it reports as stopping it (advanced), each a binary sensor; the boiler's
    # general fault indication, which the gateway's fault flags need (Q3.9).
    "low_pressure_fault": (_BINARY, True),
    "boiler_lockout": (_BINARY, False),
    "fault_indication": (_BINARY, True),
    # I14.14: the boiler's own counts of unsuccessful burner starts (OpenTherm ID 113) and of a
    # flame signal too low (ID 114), at the advanced level: unstable ignition judged by them.
    "failed_ignitions": ({"domain": "sensor"}, False),
    "flame_losses": ({"domain": "sensor"}, False),
}


def _entity(
    filter_: dict[str, Any] | list[dict[str, Any]], multiple: bool = False
) -> selector.EntitySelector:
    filters = filter_ if isinstance(filter_, list) else [filter_]
    return selector.EntitySelector(
        selector.EntitySelectorConfig(filter=filters, multiple=multiple)  # type: ignore[typeddict-item]
    )


def _select(key: str, options: list[str]) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options, translation_key=key, mode=selector.SelectSelectorMode.DROPDOWN
        )
    )


class FiniteNumberSelector(selector.NumberSelector):
    """Home Assistant's number box, which takes "nan" as a number neither below its lowest nor
    above its highest: refused here, as a value out of the bounds is — stored, one in a circuit
    makes the options unreadable and stops the plugin."""

    def __call__(self, data: Any) -> float:
        value = super().__call__(data)
        if not math.isfinite(value):
            raise vol.Invalid(f"Value {value} is not a finite number")
        return value


def _number(
    low: float, high: float, step: float, unit: str | None = None
) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(
        min=low, max=high, step=step, mode=selector.NumberSelectorMode.BOX
    )
    if unit is not None:
        config["unit_of_measurement"] = unit
    return FiniteNumberSelector(config)


# --- I14.13: the forms in Home Assistant's unit ---------------------------------------------
# A number field's unit names its kind as the plugin stores it: "°C" a temperature, "K" a
# difference, "K/min" a ramp (``units.shown_kind``). The form shows each in Home Assistant's
# unit — its bounds and step too — and the answer is stored in the plugin's own.


@dataclass(frozen=True, slots=True)
class ShownField:
    """A field a form showed in °F: its own unit and bounds, and the value stored before with
    the value shown for it — an answer left as shown keeps the stored one, so a save never moves
    it (``answers_in_own_units``)."""

    unit: str
    bounds: tuple[float, float]
    stored: float | None
    shown: float | None


def marker_value(marker: Any) -> Any:
    """A field's value as its form fills it: its default, else its suggested value."""
    default = getattr(marker, "default", vol.UNDEFINED)
    value = default() if callable(default) else None
    if value is None or value is vol.UNDEFINED:
        value = (getattr(marker, "description", None) or {}).get("suggested_value")
    return value


def _constant(value: float) -> Callable[[], float]:
    return lambda: value


def in_system_unit(schema: vol.Schema, system: str) -> tuple[vol.Schema, dict[str, ShownField]]:
    """``schema`` with each temperature and difference in Home Assistant's unit ``system`` —
    bounds, step, unit and the value it is filled with — and what was shown in °F, by key. In
    °C only the unit of a difference changes: K is shown as °C (the owner's decision 3, I14.13).
    """
    fields: dict[Any, Any] = {}
    shown: dict[str, ShownField] = {}
    for marker, field in schema.schema.items():
        config: dict[str, Any] = (
            dict(field.config) if isinstance(field, selector.NumberSelector) else {}
        )
        unit = config.get("unit_of_measurement")
        if not shown_kind(unit):
            fields[marker] = field
            continue
        config["unit_of_measurement"] = shown_unit(unit, system)
        if system != FAHRENHEIT:
            fields[marker] = FiniteNumberSelector(config)  # type: ignore[arg-type]
            continue
        step = shown_step(config["step"], unit, system)
        bounds = shown_bounds(config["min"], config["max"], unit, system, step)
        own = (float(field.config["min"]), float(field.config["max"]))
        config |= {"min": bounds[0], "max": bounds[1], "step": step}
        marker = copy.copy(marker)
        stored = marker_value(marker)
        value = None
        if isinstance(stored, int | float) and not isinstance(stored, bool):
            value = shown_value(float(stored), unit, system, step, bounds)
            default = getattr(marker, "default", None)
            if callable(default) and default() is not None:
                marker.default = _constant(value)
            else:
                marker.description = {**(marker.description or {}), "suggested_value": value}
        fields[marker] = FiniteNumberSelector(config)  # type: ignore[arg-type]
        shown[str(marker)] = ShownField(unit, own, stored if value is not None else None, value)
    return vol.Schema(fields), shown


def answers_in_own_units(
    user_input: dict[str, Any], shown: Mapping[str, ShownField], system: str
) -> dict[str, Any]:
    """A form's answers with each temperature and difference back in the plugin's own unit:
    one left as shown keeps the value stored, any other converted and kept inside its bounds."""
    answers = dict(user_input)
    for key, field in shown.items():
        value = answers.get(key)
        if isinstance(value, bool) or not isinstance(value, int | float):
            continue
        if field.shown is not None and float(value) == field.shown:
            answers[key] = field.stored
        else:
            answers[key] = stored_value(float(value), field.unit, system, field.bounds)
    return answers


def _fields_of(schema: vol.Schema) -> set[str]:
    """The fields a form's schema asks, by key."""
    return {str(marker) for marker in schema.schema}


def _optional(key: str, current: dict[str, Any]) -> vol.Optional:
    value = current.get(key)
    return vol.Optional(key, description={"suggested_value": value} if value is not None else None)


def _advanced(options: Mapping[str, Any]) -> bool:
    return options.get(LEVEL) == LEVEL_ADVANCED


def _choice(stored: Any, kind: type[StrEnum], default: Any) -> Any:
    """A stored choice as its field's default; one this version does not know is offered to be
    chosen again (no default), never passed off as a known one (P-70)."""
    if stored is None:
        return default
    return stored if stored in {member.value for member in kind} else vol.UNDEFINED


# --- what the forms offer, checked again on submit (P-79) ---------------------------------------

type EntityFilter = Mapping[str, Any] | Sequence[Mapping[str, Any]]


def _listed(value: Any) -> list[Any]:
    if value is None:
        return []
    return list(value) if isinstance(value, list | tuple | set | frozenset) else [value]


def entity_suitable(hass: HomeAssistant, entity_id: object, filters: EntityFilter) -> bool:
    """Whether an entity passes a field's selector filter as the form offers it: its domain, from
    the entity ID, always; its integration from the entity registry; its device class only once
    it has reported — an entity with no state yet, or unavailable or unknown without a device
    class, passes on its domain."""
    if not isinstance(entity_id, str) or "." not in entity_id:
        return False
    domain = entity_id.split(".", 1)[0]
    registered = er.async_get(hass).async_get(entity_id)
    state = hass.states.get(entity_id)
    device_class = None if state is None else state.attributes.get("device_class")
    reported = device_class is not None or (
        state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
    )
    for filter_ in [filters] if isinstance(filters, Mapping) else filters:
        if "domain" in filter_ and domain not in _listed(filter_["domain"]):
            continue
        if "integration" in filter_ and (
            registered is None or registered.platform != filter_["integration"]
        ):
            continue
        if (
            "device_class" in filter_
            and reported
            and device_class not in _listed(filter_["device_class"])
        ):
            continue
        return True
    return False


def unitless_temperature_errors(
    hass: HomeAssistant, user_input: Mapping[str, Any]
) -> dict[str, str]:
    """I14.2: with Home Assistant in °F, a temperature signal whose entity states no unit is
    refused — its value could be a device's own °C or a template's °F, and it would read as
    unknown; a unit given to the entity settles it. In °C no unit is °C, as ever."""
    if unitless(hass) is not None:
        return {}
    errors: dict[str, str] = {}
    for key, entity in user_input.items():
        signal = _known(Signal, key)
        if signal is None or SIGNAL_SPECS[signal].kind not in (
            SignalKind.TEMPERATURE,
            SignalKind.TEMPERATURE_DIFFERENCE,  # I14.20: the boiler's switch-on difference
        ):
            continue
        state = hass.states.get(entity) if isinstance(entity, str) and entity else None
        if state is not None and state.attributes.get("unit_of_measurement") in (None, ""):
            errors[key] = "temperature_without_unit"
    return errors


def entity_errors(
    hass: HomeAssistant, user_input: Mapping[str, Any], fields: Mapping[str, EntityFilter]
) -> dict[str, str]:
    """``entity_not_suitable`` on each field whose entity — or one of whose entities — the form
    would not have offered; a field left empty is no answer, never an error."""
    errors: dict[str, str] = {}
    for key, filters in fields.items():
        picked = _listed(user_input.get(key))
        if any(entity not in (None, "") for entity in picked) and not all(
            entity_suitable(hass, entity, filters) for entity in picked
        ):
            errors[key] = "entity_not_suitable"
    return errors


def entities_not_in_home_assistant(
    hass: HomeAssistant, user_input: Mapping[str, Any], fields: Collection[str]
) -> dict[str, str]:
    """I19.10: ``entity_not_in_home_assistant`` on each field whose entity Home Assistant has
    neither in its states nor in its entity registry — an ID typed in, or one removed since. One
    in the registry that has not loaded yet (Home Assistant starting, its integration reloading)
    is taken; a field left empty is no answer, never an error."""
    registry = er.async_get(hass)
    return {
        key: "entity_not_in_home_assistant"
        for key in fields
        if any(
            isinstance(entity, str)
            and entity != ""
            and hass.states.get(entity) is None
            and registry.async_get(entity) is None
            for entity in _listed(user_input.get(key))
        )
    }


# --- schemas ----------------------------------------------------------------------------------


DEFAULT_NAME = "Boiler"  # the English text; the form offers the translated one (PB-83)
DEFAULT_NAME_KEY = "boiler"  # its translation key, under "device"


def user_schema(current: dict[str, Any], name: str = DEFAULT_NAME) -> vol.Schema:
    """The setup's "General": the name, the level of detail and the Boiler page in the sidebar
    (the owner, 2026-12-05) — what only changes what is shown."""
    return vol.Schema(
        {
            vol.Required("name", default=current.get("name", name)): str,
            vol.Required(LEVEL, default=current.get(LEVEL, LEVEL_SIMPLE)): _select(
                "level", [LEVEL_SIMPLE, LEVEL_ADVANCED]
            ),
            vol.Required(
                SIDEBAR_PAGE, default=sidebar_page_on(current)
            ): selector.BooleanSelector(),
        }
    )


def level_schema(options: dict[str, Any]) -> vol.Schema:
    """The options' "General": the level of detail — switching to simple may restore the
    advanced defaults — and the Boiler page in the sidebar (the owner, 2026-12-05: its switch
    before)."""
    return vol.Schema(
        {
            vol.Required(LEVEL, default=options.get(LEVEL, LEVEL_SIMPLE)): _select(
                "level", [LEVEL_SIMPLE, LEVEL_ADVANCED]
            ),
            vol.Required("restore_defaults", default=False): selector.BooleanSelector(),
            vol.Required(
                SIDEBAR_PAGE, default=sidebar_page_on(options)
            ): selector.BooleanSelector(),
        }
    )


# --- the first panels: how the boiler is connected, and the control mode (I6) ----------------

CONNECTION = "connection"
CONTROL_MODE = "control_mode"
# I11.1: control switched in the settings — the user's wish, shown and applied at "Save and
# finish", never stored in the options.
CONTROL_ON = "control_on"
HEAT_SOURCE = "heat_source"
BOILER_TYPE = "type"
DHW_PRIORITY = "dhw_priority"
COUNT_PAUSES = "count_pauses"  # W64: "Gives no heat" on in the boiler's own pauses too
CONNECTION_STEP_KEYS = (CONNECTION, HEAT_SOURCE, BOILER_TYPE)
# The boiler's keys the connection's form writes — I15.4: the technology beside the boiler type
# (the owner's decision 2 of 2026-11-30): a stored value of them this version cannot read is fixed
# there (P-70).
PANEL_BOILER_KEYS = ("class", "dhw", "condensing", TECHNOLOGY)
# What the mode panel asks (I8, decision D1): a stored value of it is fixed there.
MODE_STEP_SUBJECTS = (CONTROL_MODE,)
# T4: the mode panel's note where the stored mode waits for the connection's device file — its
# placeholder, and its text in the translations' selectors.
WAITS = "waits"
MODE_NOTE = "mode_note"
WAITS_FOR_DEVICE_FILE = "waits_for_device_file"
OFF_SETPOINT = "off_setpoint"
# W33 (W33-D2): the mode panel's hint of the monitor's measured heating threshold — its
# placeholder, its text in the translations' selectors (under ``MODE_NOTE``), and the value's
# placeholder in that text. Empty at setup (no monitor yet), and wherever it is not below the
# point where heating returns: there the cut-off itself shapes the days the fit reads.
CUTOFF_HINT = "cutoff_hint"
OUTDOOR_CUTOFF_HINT = "outdoor_cutoff_hint"
MEASURED = "{measured}"
# W33's refusals in "Control mode", by ``CutoffProblem``: the field each is shown on, and its
# error. The floor's names the floor in Home Assistant's unit (``cutoff_placeholders``).
CUTOFF_ERRORS: Mapping[CutoffProblem, tuple[str, str]] = MappingProxyType(
    {
        CutoffProblem.THRESHOLD: (
            OUTDOOR_CUTOFF_TEMPERATURE,
            "outdoor_cutoff_temperature_out_of_range",
        ),
        CutoffProblem.BAND: (OUTDOOR_CUTOFF_BAND, "outdoor_cutoff_band_out_of_range"),
        CutoffProblem.FLOOR: (OUTDOOR_CUTOFF_BAND, "outdoor_cutoff_below_floor"),
    }
)


def _stored_boiler(options: Mapping[str, Any]) -> Mapping[str, Any]:
    boiler = options.get(BOILER)
    return boiler if isinstance(boiler, Mapping) else {}


def _known[E: StrEnum](kind: type[E], raw: object) -> E | None:
    try:
        return kind(str(raw)) if raw is not None else None
    except ValueError:
        return None


def _offered_connection(stored: Any) -> Any:
    """A stored connection as the first panel's default, where the panel offers it (T10); one it
    does not — no checked file gives it — is chosen again (no default), never passed off as a
    known one (P-70). T11: a route kept as another name shows as the route it names."""
    shown = shown_as(stored) if isinstance(stored, str) else stored
    return shown if shown in offered_connections() else vol.UNDEFINED


def _suggested_connection(options: Mapping[str, Any]) -> Any:
    """The stored connection; for an entry made before the question, the one its stored write
    path names (decision 12); else none — chosen on purpose."""
    boiler = _stored_boiler(options)
    if CONNECTION in boiler:
        return _offered_connection(boiler[CONNECTION])
    control = options.get(CONTROL)
    suggested = connection_suggested_by(
        control.get("write_path") if isinstance(control, Mapping) else None
    )
    return vol.UNDEFINED if suggested is None else suggested.value


def technology_asked(options: Mapping[str, Any], answers: Mapping[str, Any] | None = None) -> bool:
    """I15.4: the boiler's technology is asked beside the heat source (the owner's decision 2 of
    2026-11-30) for a boiler that burns fuel — the heat source as the form answers it, else as
    stored; one not said yet too."""
    raw = (answers or {}).get(HEAT_SOURCE) or _stored_boiler(options).get(HEAT_SOURCE)
    source = _known(HeatSource, raw)
    return source is None or source.burns_fuel


def connection_schema(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> vol.Schema:
    """The setup's first panel (decisions 1, 7, 8): how the boiler is connected, what it burns
    or uses, and its type by the standard names — each chosen on purpose, with no default; an
    entry made before the panel is offered its type from its stored hot-water kind. I15.4: the
    technology beside them for a boiler that burns fuel — condensing, low-temperature or
    standard (the mode panel asked it before). ``answers``: the form's so far, shown again where
    the heat source revealed the technology (A2)."""
    boiler = {**_stored_boiler(options), **(answers or {})}
    if BOILER_TYPE in boiler:
        kind = _choice(boiler[BOILER_TYPE], BoilerType, vol.UNDEFINED)
    else:
        suggested = BoilerType.suggested_for(boiler.get("dhw"))
        kind = vol.UNDEFINED if suggested is None else suggested.value
    connection = (
        _offered_connection(boiler[CONNECTION])
        if answers and CONNECTION in answers
        else _suggested_connection(options)
    )
    fields: dict[Any, Any] = {
        # T10: every route the run's checked device files give, each its file's translated name.
        vol.Required(CONNECTION, default=connection): _select(
            CONNECTION, list(offered_connections())
        ),
        vol.Required(
            HEAT_SOURCE, default=_choice(boiler.get(HEAT_SOURCE), HeatSource, vol.UNDEFINED)
        ): _select(HEAT_SOURCE, [s.value for s in HeatSource]),
        vol.Required(BOILER_TYPE, default=kind): _select(
            "boiler_type", [k.value for k in BoilerType]
        ),
    }
    if technology_asked(options, answers):
        fields[vol.Required(TECHNOLOGY, default=_suggested_technology(boiler))] = _select(
            TECHNOLOGY, [t.value for t in BoilerTechnology]
        )
    return vol.Schema(fields)


def mode_waiting(options: Mapping[str, Any]) -> ControlMode | None:
    """The stored mode that waits for the connection's device file (T4): no checked file gives
    the stored connection — its file broken or missing until a plugin update — and the mode
    stored with it controls. The mode panel keeps it, so a save that does not change it keeps
    it; the blocker ``device_file_not_checked`` keeps control off until the file is checked
    again, then control comes back as stored. ``None`` otherwise."""
    connection = stored_connection(options)
    if connection is None or connection_abilities(connection) is not None:
        return None
    mode = _known(ControlMode, _stored_boiler(options).get(CONTROL_MODE))
    return None if mode is None or mode in NO_CONTROL_MODES else mode


def modes_offered(options: Mapping[str, Any]) -> list[str]:
    """The control modes the stored connection can do (decision 6), as its device file says —
    monitoring only where no checked file gives it (T4), beside the stored mode that waits for
    the file (``mode_waiting``); every mode for an entry made before the question."""
    connection = stored_connection(options)
    modes = connection_modes(connection) if connection is not None else tuple(ControlMode)
    waiting = mode_waiting(options)
    if waiting is not None:
        modes = (waiting, *modes)
    return [mode.value for mode in modes]


def _suggested_mode(options: Mapping[str, Any], modes: list[str]) -> Any:
    """The stored mode where the connection can do it, or where it waits for the connection's
    device file (T4); for an entry made before the question, the one its stored control section
    shows — a relay switches on and off, any other path sets the water; else none — chosen on
    purpose (decision 6)."""
    boiler = _stored_boiler(options)
    if CONTROL_MODE in boiler:
        stored = boiler[CONTROL_MODE]
        return stored if stored in modes else vol.UNDEFINED
    control = options.get(CONTROL)
    path = control.get("write_path") if isinstance(control, Mapping) else None
    if not path:
        return vol.UNDEFINED
    suggested = ControlMode.ON_OFF if path == WritePath.RELAY else ControlMode.FULL
    return suggested.value if suggested.value in modes else vol.UNDEFINED


def mode_due(options: Mapping[str, Any]) -> bool:
    """Whether the mode is asked at once after the connection (I8, decision D1): none stored,
    or one the connection cannot do — a mode that waits for the connection's device file is
    kept (``mode_waiting``). The heat source and the boiler type no longer change what the mode
    panel asks (I15.4: the technology is the connection's, the hot-water priority the hot
    water's)."""
    return _stored_boiler(options).get(CONTROL_MODE) not in modes_offered(options)


def _suggested_technology(boiler: Mapping[str, Any]) -> Any:
    """The boiler's technology as the connection's panel offers it (the owner's decision of
    2026-11-30): the one stored; for an entry made before the question, condensing where it said
    so or said nothing — the earlier default —, else none: low-temperature or standard, chosen
    on purpose."""
    if TECHNOLOGY in boiler:
        return _choice(boiler[TECHNOLOGY], BoilerTechnology, vol.UNDEFINED)
    if boiler.get("condensing", True) is False:
        return vol.UNDEFINED
    return BoilerTechnology.CONDENSING.value


def _with_mode(options: Mapping[str, Any], answers: Mapping[str, Any] | None) -> dict[str, Any]:
    """The options as the mode panel's answers so far would leave its mode."""
    candidate = copy.deepcopy(dict(options))
    if answers and CONTROL_MODE in answers:
        candidate[BOILER] = {**_stored_boiler(options), CONTROL_MODE: answers[CONTROL_MODE]}
    return candidate


def off_setpoint_shown(options: Mapping[str, Any]) -> bool:
    """I15.4 (the owner's decision 5): the "off" setpoint, in the control mode's form now —
    where control sets the water through a known path that is no relay: at the advanced level
    where "off" is written as a low setpoint, not with a heating switch nor where "off" is the
    connection's own, as EMS-ESP's 0 (I8, decision H3); at the simple level only where S-49
    refuses it, shown to be fixed."""
    path = control_path(options)
    if not control_offered(options) or path in (None, NO_CONTROL, WritePath.RELAY):
        return False
    if not _advanced(options):
        return hand_back_value_problem(dict(options), "off_setpoint_near_hand_back_value")
    # The path as control will run it, where the connection decides it and none is stored yet.
    control = {**_mapping(options.get(CONTROL)), "write_path": path}
    return not fixed_off({**options, CONTROL: control}) and not heating_writes(
        control, stored_connection(options)
    )


def cutoff_shown(options: Mapping[str, Any], answers: Mapping[str, Any] | None = None) -> bool:
    """W33 (W33-D11): the outdoor cut-off in "Control mode" where a control mode is picked —
    answered in the form so far, else stored; for an entry made before the mode question, where a
    write path is stored. Hidden in monitoring only, and at setup until a control mode is picked
    (the "A2" round reveals it); a stored value is kept, unused (R4)."""
    candidate = _with_mode(options, answers)
    if CONTROL_MODE in _stored_boiler(candidate):
        return wants_control(candidate)
    return has_control_section(candidate)


def _stored_cutoff_on(options: Mapping[str, Any]) -> bool:
    """The cut-off's switch as the form starts from it: the one stored, else its default (on) —
    also where the stored one is no yes or no, which the save then replaces."""
    stored = _mapping(options.get(CONTROL)).get(OUTDOOR_CUTOFF)
    return stored if isinstance(stored, bool) else bool(CUTOFF_DEFAULTS[OUTDOOR_CUTOFF])


def _stored_control_number(options: Mapping[str, Any], key: str) -> float | None:
    """A number stored in the control section, as a finite float; ``None`` for anything else, a
    whole number too large for a float included."""
    stored = _mapping(options.get(CONTROL)).get(key)
    if isinstance(stored, bool) or not isinstance(stored, int | float):
        return None
    try:
        number = float(stored)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _stored_cutoff_number(options: Mapping[str, Any], key: str) -> float:
    """The cut-off's threshold or band as the form starts from it: the one stored where it is a
    finite number — out of range too, so the form shows what is stored and refuses it until it is
    fixed —, else its default."""
    stored = _stored_control_number(options, key)
    return float(CUTOFF_DEFAULTS[key]) if stored is None else stored


def cutoff_returns_at(options: Mapping[str, Any]) -> float:
    """Where heating returns under the stored cut-off, threshold − band (°C): the stored pair
    where it can be used, else the defaults'."""
    threshold = _stored_cutoff_number(options, OUTDOOR_CUTOFF_TEMPERATURE)
    band = _stored_cutoff_number(options, OUTDOOR_CUTOFF_BAND)
    if cutoff_problem(threshold, band) is not None:
        threshold = float(CUTOFF_DEFAULTS[OUTDOOR_CUTOFF_TEMPERATURE])
        band = float(CUTOFF_DEFAULTS[OUTDOOR_CUTOFF_BAND])
    return threshold - band


def cutoff_placeholders(system: str) -> dict[str, str]:
    """The degrees "Control mode"'s texts and errors name for the cut-off, in Home Assistant's
    unit ``system`` (I14.13): the defaults, the bounds and the floor of the point where heating
    returns. The threshold and the band are fields: in °F they read as the field shows them — on
    its whole-degree step, inside its bounds (``in_system_unit``) — so the default named is the
    one the field holds and the range named is one it takes. The floor is no field: its exact
    conversion."""
    texts: dict[str, str] = {"cutoff_floor": format_temperature(RETURN_FLOOR_C, system)}
    for prefix, key, unit in (
        ("cutoff", OUTDOOR_CUTOFF_TEMPERATURE, "°C"),
        ("cutoff_band", OUTDOOR_CUTOFF_BAND, "K"),
    ):
        low, high = CUTOFF_BOUNDS[key]
        default = float(CUTOFF_DEFAULTS[key])
        if system == FAHRENHEIT:
            step = shown_step(STEP, unit, system)
            low, high = shown_bounds(low, high, unit, system, step)
            default = shown_value(default, unit, system, step, (low, high))
        texts[f"{prefix}_default"] = f"{number_text(default)} {system}"
        texts[f"{prefix}_min"] = f"{number_text(low)} {system}"
        texts[f"{prefix}_max"] = f"{number_text(high)} {system}"
    return texts


def cutoff_errors(options: Mapping[str, Any], answers: Mapping[str, Any]) -> dict[str, str]:
    """W33 (R1): the cut-off's answers refused — the threshold outside its range, the band
    outside its own, or the two putting the point where heating returns below the floor (with
    the parser's tolerance; a value off the form's step is taken). Only where the threshold and
    the band are asked — the cut-off shown and switched on: hidden, the stored ones are kept and
    never refused. A missing outdoor source refuses nothing (W33-D11)."""
    if not cutoff_shown(options, answers) or answers.get(OUTDOOR_CUTOFF) is not True:
        return {}
    problem = cutoff_problem(
        answers.get(OUTDOOR_CUTOFF_TEMPERATURE), answers.get(OUTDOOR_CUTOFF_BAND)
    )
    if problem is None:
        return {}
    field, error = CUTOFF_ERRORS[problem]
    return {field: error}


def _cutoff_fields(options: Mapping[str, Any], given: Mapping[str, Any]) -> dict[Any, Any]:
    """The cut-off's fields where they are shown (``cutoff_shown``): the switch, on by default,
    and — while it is on — the threshold (°C) and the band (K), each from the answer so far, else
    the one stored, else its default; shown in Home Assistant's unit (``in_system_unit``)."""
    if not cutoff_shown(options, given):
        return {}
    on = given.get(OUTDOOR_CUTOFF, _stored_cutoff_on(options))
    fields: dict[Any, Any] = {vol.Required(OUTDOOR_CUTOFF, default=on): selector.BooleanSelector()}
    if on is not True:
        return fields
    for key, unit in ((OUTDOOR_CUTOFF_TEMPERATURE, "°C"), (OUTDOOR_CUTOFF_BAND, "K")):
        value = given.get(key, _stored_cutoff_number(options, key))
        fields[vol.Required(key, default=value)] = _number(*CUTOFF_BOUNDS[key], STEP, unit)
    return fields


def apply_cutoff(options: dict[str, Any], user_input: Mapping[str, Any]) -> None:
    """The cut-off's answers into the control section, where the form asked them: the switch,
    and the threshold and the band only while it is on — switched off, or hidden, the stored
    ones stay as they are (R1). An answer equal to the default of a key none is stored for is
    not written: the form confirmed unchanged leaves the options as they were, so nothing reads
    as changed (and the upgrade wrote nothing either)."""
    if not cutoff_shown(options, user_input) or OUTDOOR_CUTOFF not in user_input:
        return
    control = dict(_mapping(options.get(CONTROL)))
    on = user_input[OUTDOOR_CUTOFF] is True
    answers: dict[str, Any] = {OUTDOOR_CUTOFF: on}
    if on:
        for key in (OUTDOOR_CUTOFF_TEMPERATURE, OUTDOOR_CUTOFF_BAND):
            if key in user_input:
                answers[key] = float(user_input[key])
    changed = False
    for key, value in answers.items():
        stored = control.get(key)
        if _same_answer(stored, value) or (
            stored is None and _same_answer(CUTOFF_DEFAULTS[key], value)
        ):
            continue  # as stored, or the default read as such where nothing is stored
        control[key] = value
        changed = True
    if changed:
        options[CONTROL] = control


def _same_answer(stored: object, answer: object) -> bool:
    """Whether a stored value is the answer: a yes or no the same, or a number of the same value
    (never a flag for a number, nor a number for a flag)."""
    if isinstance(stored, bool) or isinstance(answer, bool):
        return stored is answer
    return isinstance(stored, int | float) and stored == answer


# --- W61: the guard of open valves, in "Control mode" --------------------------------------------
# The choice and its four numbers follow the cut-off's; the rooms' valves and VT's activation delay
# are read as VT gives them (``GuardView``). ``GUARD_NOTES`` is the description's placeholder: what
# applies now, each in the user's language (the ``mode_note`` texts).
GUARD_NOTES = "guard_notes"
# The form asks one of two words (the owner, 2027-01-01): the low-flow alarm alone, or heating held
# too. Stored, and everywhere but in the field itself, it is a yes or no: whether heating is held.
GUARD_CHOICES: Mapping[str, bool] = MappingProxyType({"alarm_only": False, "hold_and_alarm": True})
# An opening time under this — the longer of VT's activation delay and the field — protects little
# with relays: thermal actuators need 3 to 5 minutes
# (``docs/en/development/plans/plan-w61-enough-flow.md``, R2; the plugin's own, K4).
GUARD_SHORT_DELAY_S = 120.0
# W61's refusals in "Control mode", by ``GuardProblem``: the field each is shown on, and its error.
GUARD_ERRORS: Mapping[GuardProblem, tuple[str, str]] = MappingProxyType(
    {
        GuardProblem.START: (VALVE_GUARD_START, "valve_guard_start_out_of_range"),
        GuardProblem.STOP: (VALVE_GUARD_STOP, "valve_guard_stop_out_of_range"),
        GuardProblem.OPENING: (VALVE_GUARD_OPENING_MIN, "valve_guard_opening_out_of_range"),
        GuardProblem.WAIT: (VALVE_GUARD_WAIT_MIN, "valve_guard_wait_out_of_range"),
    }
)


@dataclass(frozen=True, slots=True)
class GuardView:
    """What the guard's form reads of VT: whether the running VT asks a decider (the guard is
    offered only there), each room's valves and relays as VT names them — the plugin's rooms and
    those outside the boiler on purpose (``outside``) —, the rooms' names, VT's activation delay
    for the boiler, seconds, and whether VT has handed its thermostats over and holds them now: it
    does so only once the plugin's entry is set up, so a first setup knows no room, and holds none
    while it reloads. ``holds_valves`` (W9): whether the running VT lets a valve be held open."""

    offered: bool = False
    holds_valves: bool = False
    handed_over: bool = True
    rooms: tuple[RoomOpenings, ...] = ()
    outside: frozenset[str] = frozenset()
    names: Mapping[str, str] = dataclass_field(default_factory=dict)
    vt_delay_s: float | None = None

    @property
    def relay(self) -> bool:
        """Whether a room has a relay: its actuator's opening time matters, and the wait before
        the stop starts longer."""
        return any(opening.relay for room in self.rooms for opening in room.openings)


def _outside_rooms(options: Mapping[str, Any]) -> list[str]:
    """The rooms the circuits leave outside the boiler on purpose (I14.8), as stored."""
    return [
        str(room)
        for item in _circuit_list(options)
        if isinstance(item, Mapping)
        for room in _listed(item.get(OUTSIDE_BOILER))
    ]


def form_rooms(hass: HomeAssistant, options: Mapping[str, Any]) -> tuple[RoomOpenings, ...]:
    """The rooms' valves and relays as the guard's form reads them, those outside the boiler on
    purpose too: of the rooms VT holds now, without one the running plugin only remembers, as
    where the user has disabled it in VT. The assistants' tools tell the form's start values and
    notes by the same rooms."""
    link = VThermLink(hass)
    return link.openings([*link.rooms(), *_outside_rooms(options)])


def _stored_guard_on(options: Mapping[str, Any]) -> bool:
    """Whether the stored guard is on."""
    return _mapping(options.get(CONTROL)).get(VALVE_GUARD) is True


def guard_shown(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None, view: GuardView
) -> bool:
    """W61: the guard of open valves in "Control mode", where the cut-off is shown and the running
    VT asks a decider — or the guard is stored as anything but off: one stored must be shown, to
    be switched off or mended, whatever VT is now (an older VT put back must not take the boiler's
    protection away). Hidden, what is stored stays, and is neither read nor judged."""
    stored = _mapping(options.get(CONTROL)).get(VALVE_GUARD)
    return cutoff_shown(options, answers) and (
        view.offered or (stored is not None and stored is not False)
    )


def guard_default(key: str, view: GuardView) -> float:
    """A guard number's start value: the default; the wait 10 minutes where a room has a relay."""
    if key == VALVE_GUARD_WAIT_MIN and view.relay:
        return float(WAIT_DEFAULT_RELAY_MIN)
    return float(GUARD_DEFAULTS[key])


def _stored_guard_number(options: Mapping[str, Any], key: str, view: GuardView) -> float:
    """A guard number as the form starts from it: the one stored where it is a finite number — out
    of range too, so the form shows what is stored and refuses it until it is fixed —, else its
    start value."""
    stored = _stored_control_number(options, key)
    return guard_default(key, view) if stored is None else stored


def _guard_value(
    options: Mapping[str, Any], given: Mapping[str, Any], key: str, view: GuardView
) -> float:
    """A guard number now: as answered so far, else as stored, else its start value."""
    return float(given.get(key, _stored_guard_number(options, key, view)))


def guard_answered(user_input: dict[str, Any] | None) -> dict[str, Any] | None:
    """The form's answers with the guard's word as the yes or no it stands for
    (``GUARD_CHOICES``); the field's own selector refuses any other word."""
    word = None if user_input is None else user_input.get(VALVE_GUARD)
    if user_input is None or not isinstance(word, str) or word not in GUARD_CHOICES:
        return user_input
    return {**user_input, VALVE_GUARD: GUARD_CHOICES[word]}


def _guard_on(options: Mapping[str, Any], given: Mapping[str, Any]) -> bool:
    """Whether heating is held as answered so far, else as stored (not held where none)."""
    return given.get(VALVE_GUARD, _stored_guard_on(options)) is True


def guard_placeholders(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None, view: GuardView
) -> dict[str, str]:
    """The numbers "Control mode"'s errors name for the guard: each one's bounds; the stop's top
    is the start chosen less the gap (as ``guard_problem`` asks), within the field's own."""
    given = answers or {}
    answered = given.get(VALVE_GUARD_START)
    start = (
        float(answered)
        if isinstance(answered, int | float)
        and not isinstance(answered, bool)
        and math.isfinite(answered)
        else _stored_guard_number(options, VALVE_GUARD_START, view)
    )
    stop_low, stop_high = GUARD_BOUNDS[VALVE_GUARD_STOP]
    stop_high = min(stop_high, max(stop_low, start - GAP_PCT))
    texts = {
        "guard_start": (*GUARD_BOUNDS[VALVE_GUARD_START], "%"),
        "guard_stop": (stop_low, stop_high, "%"),
        "guard_opening": (*GUARD_BOUNDS[VALVE_GUARD_OPENING_MIN], "min"),
        "guard_wait": (*GUARD_BOUNDS[VALVE_GUARD_WAIT_MIN], "min"),
    }
    found: dict[str, str] = {}
    for prefix, (low, high, unit) in texts.items():
        found[f"{prefix}_min"] = f"{number_text(low)} {unit}"
        found[f"{prefix}_max"] = f"{number_text(high)} {unit}"
    return found


def guard_errors(
    options: Mapping[str, Any], answers: Mapping[str, Any], view: GuardView
) -> dict[str, str]:
    """W61 (R9): the guard's answers refused, each on its own field by ``guard_problem`` alone —
    the start or the stop outside its range or the stop too close to the start, the opening time,
    the wait — and the choice itself, the hold newly picked where no room can tell its opening: none
    does, or VT holds no room handed over, as in a first setup or while it reloads, which is told
    apart. Only where the numbers are asked: the guard shown and heating held; hidden, the stored
    ones are kept and never refused. The opening time is asked only where a room has a relay:
    without one it is taken as its default."""
    if not guard_shown(options, answers, view) or answers.get(VALVE_GUARD) is not True:
        return {}
    if not _stored_guard_on(options) and not any(room.tells for room in view.rooms):
        if not view.handed_over:
            return {VALVE_GUARD: "valve_guard_no_rooms_yet"}
        return {VALVE_GUARD: "valve_guard_no_opening"}
    problem = guard_problem(
        answers.get(VALVE_GUARD_START),
        answers.get(VALVE_GUARD_STOP),
        answers.get(VALVE_GUARD_OPENING_MIN, OPENING_DEFAULT_MIN),
        answers.get(VALVE_GUARD_WAIT_MIN),
    )
    if problem is None:
        return {}
    field_name, error = GUARD_ERRORS[problem]
    return {field_name: error}


def _guard_fields(
    options: Mapping[str, Any], given: Mapping[str, Any], view: GuardView
) -> dict[Any, Any]:
    """The guard's fields where they are shown (``guard_shown``): the choice, the alarm only at
    first, and — while heating is held too — the start sum (%), the stop sum (%), the actuators'
    opening time (min; only where a room has a relay) and the wait before the stop (min), each from
    the answer so far, else the one stored, else its start value. How each room counts is an item of
    its own (W67, ``room_limits_schema``)."""
    if not guard_shown(options, given, view):
        return {}
    on = _guard_on(options, given)
    word = next(word for word, holds in GUARD_CHOICES.items() if holds is on)
    fields: dict[Any, Any] = {
        vol.Required(VALVE_GUARD, default=word): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=list(GUARD_CHOICES),
                translation_key=VALVE_GUARD,
                mode=selector.SelectSelectorMode.LIST,  # both words at once
            )
        )
    }
    if not on:
        return fields
    asked = [(VALVE_GUARD_START, 5, "%"), (VALVE_GUARD_STOP, 5, "%")]
    if view.relay:
        asked.append((VALVE_GUARD_OPENING_MIN, 1, "min"))
    asked.append((VALVE_GUARD_WAIT_MIN, 1, "min"))
    for key, step, unit in asked:
        value = _guard_value(options, given, key, view)
        fields[vol.Required(key, default=value)] = _number(*GUARD_BOUNDS[key], step, unit)
    return fields


def _opening_usable(stored: object) -> bool:
    """Whether a stored opening time can be used, by the rule control reads it with."""
    found = guard_problem(START_DEFAULT_PCT, STOP_DEFAULT_PCT, stored, WAIT_DEFAULT_MIN)
    return found is None


def apply_guard(options: dict[str, Any], user_input: Mapping[str, Any]) -> None:
    """The guard's answers into the control section, where the form asked them: the choice, stored
    as a yes or no, and the numbers only while it is on — off, or hidden, the stored ones stay.
    The numbers are written when the guard is switched on, whatever their value: the wait's start
    value must not follow a relay room added later. A form confirmed unchanged leaves the options
    as they were: an "off" where nothing is stored is not written. Only the opening time can be
    stored and not shown while the guard is on (no room has a relay): one that cannot be used would
    keep the guard out of use, and its notice up, with nothing to mend in the form, so its default
    takes its place; a usable one stays."""
    if not cutoff_shown(options, user_input) or VALVE_GUARD not in user_input:
        return
    control = dict(_mapping(options.get(CONTROL)))
    on = user_input[VALVE_GUARD] is True
    answers: dict[str, Any] = {VALVE_GUARD: on}
    if on:
        hidden = None
        if VALVE_GUARD_OPENING_MIN not in user_input:
            hidden = control.get(VALVE_GUARD_OPENING_MIN)
        if hidden is not None and not _opening_usable(hidden):
            answers[VALVE_GUARD_OPENING_MIN] = GUARD_DEFAULTS[VALVE_GUARD_OPENING_MIN]
        for key in (
            VALVE_GUARD_START,
            VALVE_GUARD_STOP,
            VALVE_GUARD_OPENING_MIN,
            VALVE_GUARD_WAIT_MIN,
        ):
            if key in user_input:
                answers[key] = float(user_input[key])
    changed = False
    for key, value in answers.items():
        stored = control.get(key)
        if _same_answer(stored, value) or (key == VALVE_GUARD and stored is None and not value):
            continue
        control[key] = value
        changed = True
    if changed:
        options[CONTROL] = control


def guard_notes(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None, view: GuardView
) -> list[tuple[str, dict[str, str]]]:
    """W61: what the guard's form names without refusing — each a ``mode_note`` text's key with the
    words put in it — only what applies now, and nothing with the guard hidden. With either choice:
    a bypass or a low-loss header, which needs neither the limit nor the low-flow alarm; without
    one, what keeps that alarm from coming (as ``core.alarms.low_flow`` judges): neither signal of a
    running pump mapped, rooms that never tell their opening — those outside the boiler on purpose
    too —, and a boiler with hot water but no signal of it. With heating held: circuits that ask by
    an entity and are not ticked; rooms that never tell their opening, and rooms whose valves
    together cannot reach the start sum (or whose largest opening could not be read) — only rooms
    that can call, not those outside the boiler on purpose —; with a relay, which opening time
    counts now and the rooms whose VT cycle is not longer than it, and a wait under 10 minutes.
    The signals are judged only once the options hold any: a first setup asks for them later. The
    rooms' silence only while VT holds its rooms: before, none of them has told anything yet."""
    given = answers or {}
    if not guard_shown(options, given, view):
        return []
    notes: list[tuple[str, dict[str, str]]] = []

    def named(rooms_: list[RoomOpenings]) -> str:
        return ", ".join(view.names.get(room.room_id, room.room_id) for room in rooms_)

    boiler, signals = _stored_boiler(options), _stored_signals(options)
    signals_asked = SIGNALS in options
    silent = [room for room in view.rooms if not room.tells] if view.handed_over else []
    if boiler.get("bypass") is True:
        notes.append(("guard_note_bypass", {}))
    else:
        pump = any(signals.get(s) for s in (Signal.PUMP_RUNNING, Signal.CH_ACTIVE))
        if signals_asked and not pump:
            notes.append(("guard_note_no_alarm", {}))
        if silent:
            notes.append(("guard_note_alarm_rooms", {"rooms": named(silent)}))
        # Hot water as the monitor takes it: a boiler not declared without it has it.
        hot_water = boiler.get("dhw") != DhwType.NONE
        if signals_asked and hot_water and not signals.get(Signal.DHW_ACTIVE):
            notes.append(("guard_note_alarm_hot_water", {}))
    if not _guard_on(options, given):
        return notes
    start = _guard_value(options, given, VALVE_GUARD_START, view)
    wait = _guard_value(options, given, VALVE_GUARD_WAIT_MIN, view)
    own = _guard_value(options, given, VALVE_GUARD_OPENING_MIN, view)
    callers = [room for room in view.rooms if room.room_id not in view.outside]
    labels = [
        circuit_label(item, index)
        for index, item in enumerate(_circuit_list(options))
        if isinstance(item, Mapping)
        and item.get("control") == CircuitControl.SEPARATE
        and item.get(REQUEST_ENTITY)
        and item.get(OWN_WAY) is not True
    ]
    if labels:
        notes.append(("guard_note_circuits", {"circuits": ", ".join(labels)}))
    never = [room for room in silent if room.room_id not in view.outside]
    if never:
        notes.append(("guard_note_never_tells", {"rooms": named(never)}))
    # W66: not a room stored as too small to heat alone: a lower sum would not let it call alone.
    small = frozenset(stored_small_rooms(_mapping(options.get(CONTROL))))
    short = [
        room
        for room in callers
        if room.reach is not None and room.reach < start and room.room_id not in small
    ]
    if short:
        notes.append(
            ("guard_note_reach", {"rooms": named(short), "start": f"{number_text(start)} %"})
        )
    unread = [room for room in callers if room.reach_unread]
    if unread:
        notes.append(("guard_note_reach_unread", {"rooms": named(unread)}))
    if not view.relay:
        return notes
    delay = view.vt_delay_s
    counting_s = opening_time_s(delay, own)
    # The time that counts is the longer of VT's delay (capped) and the field (R2): the note says
    # which of the two it is now, and one warns where it is short, whichever it is.
    if counting_s > opening_time_s(None, own):
        notes.append(("guard_note_time_vt", {"minutes": number_text(counting_s / 60)}))
    else:
        notes.append(("guard_note_time_own", {"minutes": number_text(counting_s / 60)}))
    if counting_s < GUARD_SHORT_DELAY_S:
        notes.append(("guard_note_time_short", {}))
    cycling = [
        room
        for room in view.rooms
        if room.cycle_s is not None
        and room.cycle_s <= counting_s
        and any(opening.relay for opening in room.openings)
    ]
    if cycling:
        notes.append(
            (
                "guard_note_short_cycle",
                {"rooms": named(cycling), "minutes": number_text(counting_s / 60)},
            )
        )
    # The wait advised with relays follows the time that counts (``advised_wait_min``: 10 minutes
    # up to 3 minutes, more for a longer one); a shorter wait is named with that number.
    advised = advised_wait_min(counting_s)
    if wait < advised:
        notes.append(("guard_note_wait_short", {"minutes": number_text(advised)}))
    return notes


# --- W67: how each room counts for the guard, an item of its own right after "Control mode" -------
# Two lists of ticks, one for each room: the rooms too small to heat alone (W66), and those that may
# lift the limits near freezing. The second one is not stored: the rooms not ticked are, as the
# ones that keep the limits there (``VALVE_GUARD_FROST_KEPT``), so a room added later lifts them.
ROOM_LIMITS = "room_limits"
VALVE_GUARD_FROST_ROOMS = "valve_guard_frost_rooms"
# The description's placeholder for the sentence that VT names no rooms now, and its text among the
# ``mode_note`` ones.
NO_ROOMS = "no_rooms"
LIMITS_NO_ROOMS = "room_limits_no_rooms"


def room_limits_placeholders(system: str) -> dict[str, str]:
    """Below which temperature a room is near freezing, and from which one no longer, in Home
    Assistant's unit ``system`` (I14.13)."""
    return {
        "frost": format_temperature(FROST_BELOW, system),
        "release": format_temperature(FROST_RELEASE, system),
    }


def frost_rooms_offered(view: GuardView) -> tuple[str, ...]:
    """The rooms that may lift the limits near freezing: the boiler's own, as VT hands them over
    now; none while it holds none."""
    rooms = [room.room_id for room in view.rooms if room.room_id not in view.outside]
    return tuple(dict.fromkeys(rooms))


def _small_offered(options: Mapping[str, Any], view: GuardView) -> list[str]:
    """W66: the rooms that may be marked as too small to heat alone: the boiler's own that tell an
    opening, and those stored, a room that is gone too, until it is unticked."""
    rooms = [r.room_id for r in view.rooms if r.tells and r.room_id not in view.outside]
    stored = stored_small_rooms(_mapping(options.get(CONTROL)))
    return list(dict.fromkeys([*rooms, *stored]))


def _small_ticked(options: Mapping[str, Any], given: Mapping[str, Any]) -> list[str]:
    """The rooms marked as small now: as answered, else as stored."""
    if VALVE_GUARD_SMALL_ROOMS not in given:
        return list(stored_small_rooms(_mapping(options.get(CONTROL))))
    return sorted({str(room) for room in _listed(given[VALVE_GUARD_SMALL_ROOMS])})


def _frost_kept(
    options: Mapping[str, Any], given: Mapping[str, Any], offered: Collection[str]
) -> list[str]:
    """The rooms that keep the limits near freezing now: as answered — those the form ``offered``
    and that are not ticked, with the stored ones it did not offer —, else as stored. A room VT
    handed over after the form was shown is in neither, so it lifts them."""
    stored = stored_frost_kept(_mapping(options.get(CONTROL)))
    if VALVE_GUARD_FROST_ROOMS not in given:
        return list(stored)
    ticked = {str(room) for room in _listed(given[VALVE_GUARD_FROST_ROOMS])}
    return sorted((set(offered) - ticked) | (set(stored) - set(offered)))


def room_limits_errors(
    options: Mapping[str, Any], answers: Mapping[str, Any], view: GuardView
) -> dict[str, str]:
    """W66: the rooms marked as too small to heat alone refused, where they leave none of the
    boiler's that tells its opening: heating could never start. Judged only while VT holds its
    rooms, and only where the list is another than the one stored: a form confirmed unchanged is
    taken."""
    if VALVE_GUARD_SMALL_ROOMS not in answers or not view.handed_over:
        return {}
    ticked = frozenset(_small_ticked(options, answers))
    if ticked == frozenset(_small_ticked(options, {})) or not ticked - view.outside:
        return {}
    left_out = ticked | view.outside
    if any(room.tells and room.room_id not in left_out for room in view.rooms):
        return {}
    return {VALVE_GUARD_SMALL_ROOMS: "valve_guard_small_rooms_never"}


def _room_ticks(rooms: Collection[str], names: Mapping[str, str]) -> selector.SelectSelector:
    """A tick for each of the ``rooms``, by its name and sorted by it; by its entity ID where VT no
    longer names it, and with it where two share a name."""
    shown = {room: names.get(room, room) for room in rooms}
    twice = {name for name, count in Counter(shown.values()).items() if count > 1}
    labels = {room: f"{name} ({room})" if name in twice else name for room, name in shown.items()}
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[
                selector.SelectOptionDict(value=room, label=labels[room])
                for room in sorted(labels, key=lambda room: (labels[room].casefold(), room))
            ],
            multiple=True,
            mode=selector.SelectSelectorMode.LIST,
        )
    )


def room_limits_schema(
    options: Mapping[str, Any],
    view: GuardView,
    answers: Mapping[str, Any] | None = None,
    offered: Collection[str] = (),
) -> vol.Schema:
    """The form "Rooms and limits": the rooms too small to heat alone, none ticked at first; and
    those that lift the limits near freezing, all ticked but the stored exceptions. Each list only
    where it has a room to offer. After a refusal, with its ``answers``, given to a form that
    ``offered`` these rooms in the second list."""
    given = answers or {}
    fields: dict[Any, Any] = {}
    if small := _small_offered(options, view):
        ticked = [room for room in _small_ticked(options, given) if room in small]
        fields[vol.Optional(VALVE_GUARD_SMALL_ROOMS, default=ticked)] = _room_ticks(
            small, view.names
        )
    if rooms_now := frost_rooms_offered(view):
        kept = _frost_kept(options, given, offered)
        lifting = [room for room in rooms_now if room not in kept]
        fields[vol.Optional(VALVE_GUARD_FROST_ROOMS, default=lifting)] = _room_ticks(
            rooms_now, view.names
        )
    return vol.Schema(fields)


def apply_room_limits(
    options: dict[str, Any], user_input: Mapping[str, Any], offered: Collection[str]
) -> None:
    """The answers into the control section, each list only where it differs from the one stored: a
    form confirmed unchanged leaves the options as they were. ``offered``: the rooms the form
    answered offered in its second list (``_frost_kept``)."""
    section = _mapping(options.get(CONTROL))
    answers = {
        VALVE_GUARD_SMALL_ROOMS: _small_ticked(options, user_input),
        VALVE_GUARD_FROST_KEPT: _frost_kept(options, user_input, offered),
    }
    stored = {
        VALVE_GUARD_SMALL_ROOMS: stored_small_rooms(section),
        VALVE_GUARD_FROST_KEPT: stored_frost_kept(section),
    }
    changed = {key: rooms for key, rooms in answers.items() if set(rooms) != set(stored[key])}
    if changed:
        options[CONTROL] = {**section, **changed}


# --- W4: the least pause after heating, in "Control mode", right after the guard ------------------
# Its tick and its length, at the advanced level where VT asks a decider. The one error is shown on
# the length's field; the form names nothing beside it.
PAUSE_ERROR = "least_pause_out_of_range"


def _stored_pause_on(options: Mapping[str, Any]) -> bool:
    """Whether the stored least pause is on."""
    return _mapping(options.get(CONTROL)).get(LEAST_PAUSE) is True


def pause_shown(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None, view: GuardView
) -> bool:
    """W4: the least pause in "Control mode", at the advanced level where the running VT asks a
    decider — or where one is stored as anything but off, at either level: one stored must be
    shown, to be switched off or mended, whatever VT is now (an older VT put back must not take
    the boiler's protection away). Hidden, what is stored stays, and is neither read nor judged."""
    stored = _mapping(options.get(CONTROL)).get(LEAST_PAUSE)
    held_stored = stored is not None and stored is not False
    return cutoff_shown(options, answers) and (held_stored or (_advanced(options) and view.offered))


def _stored_pause_minutes(options: Mapping[str, Any]) -> float:
    """The pause's length as the form starts from it: the one stored where it is a finite number —
    out of range too, so the form shows what is stored and refuses it until it is fixed —, else
    its start value."""
    stored = _stored_control_number(options, LEAST_PAUSE_MIN)
    return float(PAUSE_DEFAULTS[LEAST_PAUSE_MIN]) if stored is None else stored


def pause_placeholders() -> dict[str, str]:
    """The numbers "Control mode"'s error names for the pause: its bounds."""
    low, high = PAUSE_BOUNDS
    return {"pause_min": f"{number_text(low)} min", "pause_max": f"{number_text(high)} min"}


def pause_errors(
    options: Mapping[str, Any], answers: Mapping[str, Any], view: GuardView
) -> dict[str, str]:
    """W4: the pause's length refused — outside its range, or no number — by ``pause_problem``
    alone, shared with the reader of the stored value. Only where it is asked: the pause shown and
    switched on; hidden, the stored one is kept and never refused."""
    if not pause_shown(options, answers, view) or answers.get(LEAST_PAUSE) is not True:
        return {}
    if pause_problem(answers.get(LEAST_PAUSE_MIN)):
        return {LEAST_PAUSE_MIN: PAUSE_ERROR}
    return {}


def _pause_fields(
    options: Mapping[str, Any], given: Mapping[str, Any], view: GuardView
) -> dict[Any, Any]:
    """The pause's fields where they are shown (``pause_shown``): the tick, off at first, and —
    while it is on — its length in minutes, from the answer so far, else the one stored, else its
    start value."""
    if not pause_shown(options, given, view):
        return {}
    on = given.get(LEAST_PAUSE, _stored_pause_on(options)) is True
    fields: dict[Any, Any] = {vol.Required(LEAST_PAUSE, default=on): selector.BooleanSelector()}
    if not on:
        return fields
    value = given.get(LEAST_PAUSE_MIN, _stored_pause_minutes(options))
    fields[vol.Required(LEAST_PAUSE_MIN, default=value)] = _number(*PAUSE_BOUNDS, 1, "min")
    return fields


def apply_pause(options: dict[str, Any], user_input: Mapping[str, Any]) -> None:
    """The pause's answers into the control section, where the form asked them: the tick, and the
    length only while it is on — switched off, or hidden, the stored one stays as it is. The length
    is written when the pause is switched on, whatever its value. A form confirmed unchanged leaves
    the options as they were: an "off" where nothing is stored is not written."""
    if not cutoff_shown(options, user_input) or LEAST_PAUSE not in user_input:
        return
    control = dict(_mapping(options.get(CONTROL)))
    on = user_input[LEAST_PAUSE] is True
    answers: dict[str, Any] = {LEAST_PAUSE: on}
    if on and LEAST_PAUSE_MIN in user_input:
        answers[LEAST_PAUSE_MIN] = float(user_input[LEAST_PAUSE_MIN])
    changed = False
    for key, value in answers.items():
        stored = control.get(key)
        if _same_answer(stored, value) or (key == LEAST_PAUSE and stored is None and not value):
            continue
        control[key] = value
        changed = True
    if changed:
        options[CONTROL] = control


# --- W9: the last valves held open until the boiler's pump stops, in "Control mode" ---------------
# One tick after the least pause, at the advanced level and only where it can act. What the form
# names of it stands among the guard's notes (``GUARD_NOTES``).
HOLD_ERROR = "hold_last_valves_no_rooms_yet"


def _stored_hold_on(options: Mapping[str, Any]) -> bool:
    """Whether the last valves are held open, as stored: only a yes is one, as control reads it."""
    return _mapping(options.get(CONTROL)).get(HOLD_LAST_VALVES) is True


def rooms_to_hold(
    installation: Installation | None, rooms: Sequence[RoomOpenings]
) -> frozenset[str]:
    """W9 (R32): the rooms whose valves may be held open: VT regulates them, and the room's
    circuits let one be held, by control's own rule (``control.holding_rooms``). ``None``: the
    circuits cannot be read, so VT's word alone counts."""
    regulated = [room.room_id for room in rooms if room.regulated]
    if installation is None or not regulated:
        return frozenset(regulated)
    from .control import holding_rooms  # imported here: the running plugin imports this module

    return holding_rooms(installation, regulated)


def _rooms_to_hold(options: Mapping[str, Any], view: GuardView) -> frozenset[str]:
    """``rooms_to_hold`` by the circuits as stored, or while being set up."""
    try:
        installation = EntryConfig.from_options(options, strict_control=False).installation
    except AttributeError, ConfigError, KeyError, TypeError, ValueError:
        installation = None  # the save's own check names options that cannot be read
    return rooms_to_hold(installation, view.rooms) - view.outside


def hold_shown(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None, view: GuardView
) -> bool:
    """W9 (R32): the tick in "Control mode", only with a VT that lets a valve be held. One stored on
    is always shown there, to be switched off, also where it does nothing now (``hold_notes`` says
    why). Otherwise at the advanced level and only where it can act: the heating water has no way
    of its own (a bypass or a low-loss header), and a room has a valve that may be held — or VT
    holds no room now. Hidden, what is stored stays and does nothing."""
    if not cutoff_shown(options, answers) or not view.holds_valves:
        return False
    if _stored_hold_on(options):
        return True
    if not _advanced(options) or _stored_boiler(options).get("bypass") is True:
        return False
    return not view.handed_over or bool(_rooms_to_hold(options, view))


def hold_errors(
    options: Mapping[str, Any], answers: Mapping[str, Any], view: GuardView
) -> dict[str, str]:
    """W9: the tick newly set while VT has told no room, as in a first setup or while it reloads:
    refused, as the guard's hold is, for nobody can tell yet whether any valve may be held."""
    if answers.get(HOLD_LAST_VALVES) is not True or _stored_hold_on(options):
        return {}
    if not hold_shown(options, answers, view) or view.handed_over:
        return {}
    return {HOLD_LAST_VALVES: HOLD_ERROR}


def _hold_fields(
    options: Mapping[str, Any], given: Mapping[str, Any], view: GuardView
) -> dict[Any, Any]:
    """The tick where it is shown (``hold_shown``), off at first."""
    if not hold_shown(options, given, view):
        return {}
    on = given.get(HOLD_LAST_VALVES, _stored_hold_on(options)) is True
    return {vol.Required(HOLD_LAST_VALVES, default=on): selector.BooleanSelector()}


def apply_hold(options: dict[str, Any], user_input: Mapping[str, Any]) -> None:
    """The tick into the control section, where the form asked it; hidden, the stored one stays. A
    form confirmed unchanged leaves the options as they were: an "off" where nothing is stored is
    not written, and one in place of a stored value that is no yes or no mends it."""
    if not cutoff_shown(options, user_input) or HOLD_LAST_VALVES not in user_input:
        return
    control = dict(_mapping(options.get(CONTROL)))
    on = user_input[HOLD_LAST_VALVES] is True
    stored = control.get(HOLD_LAST_VALVES)
    if stored is on or (stored is None and not on):
        return
    options[CONTROL] = control | {HOLD_LAST_VALVES: on}


def hold_notes(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None, view: GuardView
) -> list[tuple[str, dict[str, str]]]:
    """W9: what the form names of the tick, as ``guard_notes`` does for the guard — wherever the
    tick is shown, off too: setting it shows the form no second time. With a bypass or a low-loss
    header, only that it does nothing. Neither the flame's signal nor a boiler relay the plugin
    switches: nothing tells that the boiler heated, so no valve is ever held. No room with a valve
    that may be held: it does nothing; else, the limit of open valves not holding heating: a hold
    is seldom. The rooms whose valves are never held."""
    given = answers or {}
    if not hold_shown(options, given, view):
        return []
    if _stored_boiler(options).get("bypass") is True:
        return [("hold_note_bypass", {})]
    notes: list[tuple[str, dict[str, str]]] = []
    flame = SIGNALS not in options or _stored_signals(options).get(Signal.FLAME)  # not asked yet
    if control_path(options) != WritePath.RELAY and not flame:
        notes.append(("hold_note_no_flame", {}))
    held = _rooms_to_hold(options, view)
    if view.handed_over and not held:
        notes.append(("hold_note_no_room", {}))
    elif not _guard_on(options, given):
        notes.append(("hold_note_seldom", {}))
    left_out = [
        view.names.get(room.room_id, room.room_id)
        for room in view.rooms
        if room.room_id not in held | view.outside and (room.tells or view.handed_over)
    ]
    if left_out:
        notes.append(("hold_note_left_out", {"rooms": ", ".join(left_out)}))
    return notes


def mode_schema(
    options: Mapping[str, Any],
    control_on: bool | None = None,
    answers: Mapping[str, Any] | None = None,
    view: GuardView | None = None,
) -> vol.Schema:
    """The control mode (decisions 6, 8): the mode the connection can do, with no default.
    ``control_on``: the running entry's wish to control, shown first where control runs (I11.1);
    ``None``: not shown. I15.4: the "off" setpoint where it applies (``off_setpoint_shown``;
    "Control behaviour" asked it before); the technology and the hot-water priority are the
    connection's and the hot water's now. ``answers``: the form's so far — a mode chosen may
    reveal the "off" setpoint (A2). W33: the outdoor cut-off where a control mode is picked, at
    both levels (``_cutoff_fields``) — a mode chosen, or the switch turned on, reveals its
    fields (A2). W61: the guard of open valves after it (``_guard_fields``), where ``view`` says
    the running VT asks a decider, or one is stored; ``None``: VT read as asking none. W4, W9: the
    least pause and the last valves held open come last (``_pause_fields``, ``_hold_fields``)."""
    given = answers or {}
    modes = modes_offered(options)
    fields: dict[Any, Any] = {}
    if control_on is not None:
        wish = given.get(CONTROL_ON, control_on)
        fields[vol.Required(CONTROL_ON, default=wish)] = selector.BooleanSelector()
    mode = given[CONTROL_MODE] if CONTROL_MODE in given else _suggested_mode(options, modes)
    fields[vol.Required(CONTROL_MODE, default=mode)] = _select(CONTROL_MODE, modes)
    if off_setpoint_shown(_with_mode(options, answers)):
        stored = _mapping(options.get(CONTROL)).get(OFF_SETPOINT, CONTROL_DEFAULTS[OFF_SETPOINT])
        fields[vol.Required(OFF_SETPOINT, default=given.get(OFF_SETPOINT, stored))] = _number(
            *CONTROL_BOUNDS[OFF_SETPOINT], 0.5, "°C"
        )
    fields |= _cutoff_fields(options, given)
    shown_view = GuardView() if view is None else view
    fields |= _guard_fields(options, given, shown_view)
    fields |= _pause_fields(options, given, shown_view)
    fields |= _hold_fields(options, given, shown_view)
    return vol.Schema(fields)


def apply_connection(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The first panel's answers; the hot-water kind follows the boiler type, so a version
    without the type reads the entry the same. Topics of a connection no longer chosen go. The
    class follows the connection where the stored mode stays one it can do (I8, decision D1);
    otherwise the mode, asked at once, sets it — a mode stored with another connection is
    dropped first where no checked file gives the new one (T4). I15.4: the technology is stored
    with "condensing" beside it, which the monitor and a version without the question read; a
    boiler that burns nothing does not condense and has none. One without hot water keeps no
    hot-water priority. T11: a route kept as another name stays stored where the panel's answer
    is the route it is shown as."""
    boiler = dict(_stored_boiler(options))
    for key in CONNECTION_STEP_KEYS:
        boiler[key] = user_input[key]
    kind = BoilerType(user_input[BOILER_TYPE])
    boiler["dhw"] = kind.dhw.value
    technology = user_input.get(TECHNOLOGY) if technology_asked(options, user_input) else None
    boiler["condensing"] = technology == BoilerTechnology.CONDENSING.value
    if technology is None:
        boiler.pop(TECHNOLOGY, None)  # it burns nothing
    else:
        boiler[TECHNOLOGY] = technology
    if not kind.heats_hot_water:
        boiler.pop(DHW_PRIORITY, None)
    connection = str(user_input[CONNECTION])
    stored = stored_connection(options)
    if stored is not None and shown_as(stored) == connection:
        # T11: a route kept as another name stays as stored where the route it names is chosen
        # again — with its own class, as before.
        connection = boiler[CONNECTION] = stored
    mode = _known(ControlMode, boiler.get(CONTROL_MODE))
    if mode is not None and mode in connection_modes(connection):
        _set_class(boiler, connection, mode)
    elif mode is not None and connection != stored and connection_abilities(connection) is None:
        # T4: a mode waits for a device file only for the connection it was stored with
        # (``mode_waiting``); with another connection no checked file gives, it is asked again
        # at once, monitoring only offered — never kept for a connection it was not chosen for.
        del boiler[CONTROL_MODE]
    form = connection_form(connection)
    if form is not None:  # T5: where no checked file gives the connection, its topics stay
        kept = _topic_fields(form.setup_fields)
        for key in ALL_TOPIC_KEYS:
            if key not in kept:
                boiler.pop(key, None)
    options[BOILER] = boiler


# The MQTT topics a connection over MQTT publishes under (I6, decision 9), each with its field in
# the "Boiler interface" item (I8, D2): asked where the connection's device file names them in
# its setup fields (T5), so the plugin hears the repeats whether or not control is set up — and
# the OTGW firmware's are the ones its writes go to (one copy, minor version 15).
EMS_ESP_BASE = "ems_esp_base"
ALL_TOPIC_KEYS = (*MQTT_TOPIC_KEYS, EMS_ESP_BASE)
GATEWAY_ID = "gateway_id"  # the OpenTherm Gateway integration's gateway, a setup field too


INTERFACE = "interface"


# For an entry made before the connection question: the connection its write path stands for in
# the "Boiler interface" item — a writable entity of any kind asks what any of them may.
_INTERFACE_BY_PATH: Mapping[str, str] = {
    WritePath.OPENTHERM_GW.value: Connection.OPENTHERM_GW,
    WritePath.OTGW_MQTT.value: Connection.OTGW_MQTT,
    WritePath.ENTITY.value: Connection.OTHER_ENTITY,
    WritePath.RELAY.value: Connection.RELAY,
}
# T5: for an entry made before the connection question, which no device file describes, the
# interface's own fields its write path's writer needs, as before — the gateway, the firmware's
# topics.
_PATH_SETUP_FIELDS: Mapping[str, tuple[str, ...]] = {
    WritePath.OPENTHERM_GW.value: (GATEWAY_ID,),
    WritePath.OTGW_MQTT.value: MQTT_TOPIC_KEYS,
}


def interface_connection(options: Mapping[str, Any]) -> str | None:
    """The connection the "Boiler interface" item follows: the stored one; for an entry made
    before the question, the one its control section's write path stands for."""
    connection = stored_connection(options)
    if connection is not None:
        return connection
    return _INTERFACE_BY_PATH.get(str(_mapping(options.get(CONTROL)).get("write_path")))


def setup_fields(options: Mapping[str, Any]) -> tuple[str, ...]:
    """The interface's own fields the connection needs (T5): the setup fields its device file
    names; none where no checked file gives the connection — it monitors only, and nothing is
    asked that it could not use; for an entry made before the question, its write path's."""
    connection = stored_connection(options)
    if connection is not None:
        form = connection_form(connection)
        return () if form is None else form.setup_fields
    return _PATH_SETUP_FIELDS.get(str(_mapping(options.get(CONTROL)).get("write_path")), ())


def _topic_fields(fields: Sequence[str]) -> tuple[str, ...]:
    """The MQTT topics among a connection's setup fields: kept with the connection."""
    return tuple(key for key in fields if key in ALL_TOPIC_KEYS)


def control_wanted(options: Mapping[str, Any]) -> bool:
    """Full control or on/off chosen; for an entry made before the mode, a control section that
    writes."""
    if _stored_boiler(options).get(CONTROL_MODE) is not None:
        return wants_control(options)
    control = options.get(CONTROL)
    return isinstance(control, Mapping) and control.get("write_path") not in (None, "", NO_CONTROL)


def interface_fields(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None, *, gateways: int = 1
) -> list[str]:
    """What the "Boiler interface" item asks (I8, decision D2), its form following the
    connection and its device file's setup fields (T5): the MQTT topics of a connection over
    MQTT always — the plugin hears the device's repeats on them, with control or without; with
    control wanted, the gateway where not exactly one is set up (the one is taken without
    asking), the topology where the connection does not decide it (a controller on Home
    Assistant's side is virtual), what is wired to a gateway's thermostat terminals and the
    thermostat's own request where its topology has them, and the restart indicator.
    ``answers``: the form's answers so far, which may reveal fields."""
    connection = interface_connection(options)
    if connection is None:
        return []
    own = setup_fields(options)
    fields = list(_topic_fields(own))
    if not control_wanted(options) or connection == Connection.READ_ONLY:
        return fields
    control = {**_mapping(options.get(CONTROL)), **(answers or {})}
    if GATEWAY_ID in own and gateways != 1:
        fields.append(GATEWAY_ID)
    if _topology_asked(options):
        fields.append("topology")
        # I14.5 (N3): the terminals asked beside the topology at once, and only where a
        # thermostat is on them — stand-alone says the terminals hold nothing.
        topology = control.get("topology")
        if topology in (None, "", Topology.GATEWAY_WITH_THERMOSTAT.value):
            fields.append(THERMOSTAT_KIND)
        if topology == Topology.GATEWAY_WITH_THERMOSTAT.value:
            fields.append("thermostat_setpoint_entity")
    fields.append("restart_entity")
    return fields


def _mapping(raw: object) -> Mapping[str, Any]:
    return raw if isinstance(raw, Mapping) else {}


def _interface_path(options: Mapping[str, Any]) -> WritePath | None:
    """The write path the "Boiler interface" item follows: the stored connection's, from its
    device file (T4); for an entry made before the question, its stored one."""
    connection = stored_connection(options)
    if connection is not None:
        return connection_write_path(connection)
    return _known(WritePath, _mapping(options.get(CONTROL)).get("write_path"))


def interface_topologies(options: Mapping[str, Any]) -> list[str]:
    """The topologies the connection's write path can control through (P-44's table)."""
    path = _interface_path(options)
    allowed = PATH_TOPOLOGIES.get(path, frozenset()) if path is not None else frozenset()
    return [topology.value for topology in Topology if topology in allowed]


def _own_topologies(options: Mapping[str, Any]) -> frozenset[Topology]:
    """The topologies the connection takes: its device file's (T4) — none where no checked
    file gives it; for an entry made before the question, its write path's, as before."""
    connection = stored_connection(options)
    if connection is not None:
        return connection_topologies(connection)
    return frozenset(Topology(topology) for topology in interface_topologies(options))


def _topology_asked(options: Mapping[str, Any]) -> bool:
    """Whether the form asks the topology: not where the connection decides it — the virtual
    one alone, a controller on Home Assistant's side — nor where it takes none (the relay)."""
    own = _own_topologies(options)
    return bool(own) and own != {Topology.VIRTUAL}


def offered_topologies(options: Mapping[str, Any]) -> list[str]:
    """The topologies the form offers: those the write path can control through that the
    connection takes."""
    own = _own_topologies(options)
    return [topology for topology in interface_topologies(options) if Topology(topology) in own]


def interface_schema(
    options: Mapping[str, Any],
    answers: Mapping[str, Any] | None = None,
    gateways: Sequence[str] = (),
) -> vol.Schema:
    """The "Boiler interface" form: the fields ``interface_fields`` names, each with its stored
    answer — the topics where the connection keeps them, EMS-ESP's ``ems-esp`` and the
    firmware's ``OTGW`` unless stored."""
    boiler = _stored_boiler(options)
    topics = {k: boiler[k] for k in ALL_TOPIC_KEYS if k in boiler}
    # A control section's own topics (a hand edit) are what the writes use: shown first.
    stored = {**topics, **_mapping(options.get(CONTROL))}
    current = {**stored, **{k: v for k, v in (answers or {}).items() if v not in (None, "")}}
    topologies = offered_topologies(options)
    fields: dict[Any, Any] = {}
    for key in interface_fields(options, answers, gateways=len(gateways)):
        if key == "mqtt_top":
            fields[vol.Required(key, default=current.get(key) or "OTGW")] = str
        elif key == "mqtt_node":
            fields[vol.Required(key, default=current.get(key) or vol.UNDEFINED)] = str
        elif key == EMS_ESP_BASE:
            fields[vol.Required(key, default=current.get(key) or "ems-esp")] = str
        elif key == "gateway_id":
            field: Any = (
                selector.SelectSelector(
                    # Only a gateway set up and enabled in Home Assistant can take a write (P-106).
                    selector.SelectSelectorConfig(
                        options=list(gateways),
                        custom_value=False,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
                if gateways
                else str
            )
            fields[vol.Required(key, default=current.get(key) or vol.UNDEFINED)] = field
        elif key == "topology":
            chosen = current.get(key)
            default = chosen if chosen in topologies else vol.UNDEFINED
            fields[vol.Required(key, default=default)] = _select("topology", topologies)
        elif key == THERMOSTAT_KIND:  # with a thermostat: "nothing" is stand-alone's (I14.5)
            fields[_thermostat_kind_field(current)] = _select(
                THERMOSTAT_KIND, [k.value for k in ThermostatKind if k is not ThermostatKind.NONE]
            )
        elif key == "thermostat_setpoint_entity":
            fields[_optional(key, dict(current))] = _entity(_THERMOSTAT_SETPOINT_ENTITY)
        else:  # the restart indicator
            fields[_optional(key, dict(current))] = _entity(_RESTART_ENTITY)
    return vol.Schema(fields)


def interface_error(
    options: Mapping[str, Any],
    user_input: Mapping[str, Any],
    gateways: Sequence[str],
    loaded: Collection[str],
) -> dict[str, str]:
    """What the "Boiler interface" item needs: valid MQTT topics; a gateway set up and running
    (P-69); the answer about a gateway's thermostat terminals, one that fits its topology
    (decision 1); the thermostat's own request not the boiler's read-back (PB-70)."""
    for key in ALL_TOPIC_KEYS:
        if key in user_input and not mqtt_topic_valid(user_input[key]):
            return {key: "mqtt_topic_invalid"}
    fields = interface_fields(options, user_input, gateways=len(gateways))
    if "gateway_id" in fields:
        picked = str(user_input.get("gateway_id") or "")
        if picked not in gateways:
            return {"gateway_id": "gateway_unknown"}  # every write would fail
        if picked not in loaded:
            return {"gateway_id": "gateway_not_set_up"}  # not running: nothing arrives
    elif (
        GATEWAY_ID in setup_fields(options)
        and control_wanted(options)
        and len(gateways) == 1
        and gateways[0] not in loaded
    ):
        return {"base": "gateway_not_set_up"}
    topology = user_input.get("topology")
    kind = parse_thermostat_kind(user_input.get(THERMOSTAT_KIND))
    with_thermostat = topology == Topology.GATEWAY_WITH_THERMOSTAT.value
    if THERMOSTAT_KIND in fields and with_thermostat and kind is None:
        return {THERMOSTAT_KIND: "thermostat_kind_missing"}  # "nothing" is not offered there
    if topology == Topology.GATEWAY_STANDALONE.value and kind not in (None, ThermostatKind.NONE):
        # I14.5: stand-alone needs no answer, but one naming a thermostat contradicts it.
        return {THERMOSTAT_KIND: "thermostat_kind_contradicts_topology"}
    thermostat = user_input.get("thermostat_setpoint_entity")
    if thermostat and thermostat == setpoint_read_back(options):
        return {"thermostat_setpoint_entity": "thermostat_setpoint_same_as_read_back"}
    return {}


def restart_indicator_error(
    hass: HomeAssistant, user_input: Mapping[str, Any], stored: object
) -> dict[str, str]:
    """W29.3: a sensor picked as the restart indicator that cannot show a restart is refused —
    control would take each change of a temperature for one (``restart_reading``). Judged only
    where it is not the one ``stored``, and only where it has a value now: one missing from the
    states, unavailable or unknown is taken. In this order: a time or a duration is taken; any
    other device class and what is no number are refused; a number is taken in a unit of time the
    plugin knows and refused in any other; without a unit it is a counter, unless its state class
    says it is a measurement."""
    entity = user_input.get("restart_entity")
    if not isinstance(entity, str) or not entity or entity == stored:
        return {}
    state = hass.states.get(entity)
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return {}
    refused = {"restart_entity": "restart_entity_no_restart"}
    device_class = state.attributes.get("device_class")
    if device_class in ("timestamp", "duration"):
        return {}
    if device_class not in (None, ""):
        return refused
    value, kind = restart_reading(state)
    if value is None:
        return refused
    if state.attributes.get("unit_of_measurement") not in (None, ""):
        return {} if kind is RestartKind.UPTIME else refused
    return refused if state.attributes.get("state_class") == "measurement" else {}


def apply_interface(
    options: dict[str, Any], user_input: Mapping[str, Any], gateways: Sequence[str]
) -> None:
    """The "Boiler interface" answers: the topics with the connection (one copy), the rest in
    the control section where they were stored before the item — each field shown set, or
    dropped where left empty; the one gateway set up taken, a controller on Home Assistant's
    side virtual; no thermostat answers where the topology has no terminals, none for a relay.
    The topics and the gateway are those the connection's setup fields name (T5)."""
    connection = interface_connection(options)
    own = setup_fields(options)
    boiler = dict(_stored_boiler(options))
    for key in _topic_fields(own):
        if key in user_input:
            boiler[key] = str(user_input[key]).strip()
    if boiler:
        options[BOILER] = boiler
    if any(key in own for key in MQTT_TOPIC_KEYS) and isinstance(options.get(CONTROL), Mapping):
        # One copy (minor version 15): a control section's own topics would be read first.
        options[CONTROL] = {k: v for k, v in options[CONTROL].items() if k not in MQTT_TOPIC_KEYS}
    if not control_wanted(options) or connection in (None, Connection.READ_ONLY):
        return
    fields = interface_fields(options, user_input, gateways=len(gateways))
    control = dict(_mapping(options.get(CONTROL)))
    _set_or_drop(control, dict(user_input), tuple(k for k in fields if k in INTERFACE_CONTROL_KEYS))
    if GATEWAY_ID in own and len(gateways) == 1:
        control[GATEWAY_ID] = gateways[0]
    if _own_topologies(options) == {Topology.VIRTUAL}:
        control["topology"] = Topology.VIRTUAL.value  # the connection decides it
    if control.get("topology") == Topology.GATEWAY_STANDALONE.value:
        control[THERMOSTAT_KIND] = ThermostatKind.NONE.value  # I14.5: nothing on the terminals
    elif not _gateway_topology(control.get("topology")):
        control.pop(THERMOSTAT_KIND, None)
    if control.get("topology") != Topology.GATEWAY_WITH_THERMOSTAT.value:
        control.pop("thermostat_setpoint_entity", None)
    if connection == Connection.RELAY:
        for key in ("topology", THERMOSTAT_KIND, "thermostat_setpoint_entity"):
            control.pop(key, None)
    if control:
        options[CONTROL] = control


def _set_class(boiler: dict[str, Any], connection: str, mode: ControlMode) -> None:
    """The class the connection's device file gives with this mode (decision 2); where no
    checked file gives the connection, the class stored stays (T4)."""
    boiler_class = boiler_class_for(connection, mode)
    if boiler_class is not None:
        boiler["class"] = boiler_class.value


def apply_mode(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The mode panel's answers; the class follows the connection and the mode (decision 2) —
    an entry made before the connection question keeps the class it has, which no connection
    decides. I15.4: the "off" setpoint where the form shows it, in the control section as
    before; hidden, the one stored is kept (A3). W33: the outdoor cut-off likewise
    (``apply_cutoff``); W61: so is the guard of open valves (``apply_guard``)."""
    boiler = dict(_stored_boiler(options))
    boiler[CONTROL_MODE] = user_input[CONTROL_MODE]
    connection = stored_connection(options)
    if connection is not None:
        _set_class(boiler, connection, ControlMode(user_input[CONTROL_MODE]))
    options[BOILER] = boiler
    if OFF_SETPOINT in user_input and off_setpoint_shown(options):
        control = _mapping(options.get(CONTROL))
        options[CONTROL] = {**control, OFF_SETPOINT: user_input[OFF_SETPOINT]}
    apply_cutoff(options, user_input)
    apply_guard(options, user_input)
    apply_pause(options, user_input)
    apply_hold(options, user_input)


def mqtt_entities(
    hass: HomeAssistant, suggest: Suggestions, setup: Mapping[str, Any]
) -> dict[str, str]:
    """I14.6 (N4): the entities the device's MQTT topics feed, for each field — the topics its
    device file suggests by (T5: the one list the device's reports are listened to on), under
    the prefix its setup fields fill in — read from the MQTT integration's debug data, the only
    place Home Assistant keeps an entity's topics. It is not a public interface: anything
    unexpected there gives no suggestion, never an error; the user picks the entities either
    way. None without every field the prefix names; none for a field the form does not have."""
    named = topic_fields(suggest.prefix)
    given = {name: setup.get(name) for name in named or ()}
    if named is None or not all(isinstance(value, str) and value for value in given.values()):
        return {}
    base = suggest.prefix.format_map({name: str(value).strip("/") for name, value in given.items()})
    try:
        entities = hass.data["mqtt"].debug_info_entities
        topics = {
            entity_id: set(info["subscriptions"])
            for entity_id, info in entities.items()
            if isinstance(entity_id, str)
        }
    except Exception:  # an internal shape of another version: no suggestion
        return {}
    # I14.20: domains suggested only where no entity of the field's other domains reads the
    # topic — the OTGW firmware's own "DHW Control" climate, where the user has no writable
    # entity of their own.
    suggested_last = dict(suggest.last_domains)
    found: dict[str, str] = {}
    for field_name, label in suggest.labels:
        if field_name not in SIGNAL_FIELDS:
            continue
        # Only the entities the field takes: the firmware's climates read the same topics.
        domains = _listed(SIGNAL_FIELDS[field_name][0]["domain"])
        feeding = sorted(
            e
            for e, subscribed in topics.items()
            if f"{base}/{label}" in subscribed and e.split(".", 1)[0] in domains
        )
        last = suggested_last.get(field_name, ())
        first = [e for e in feeding if e.split(".", 1)[0] not in last]
        feeding = first or feeding
        if len(feeding) == 1:  # more than one: nothing to suggest
            found[field_name] = feeding[0]
    return found


# The texts the heating panel reads into its description: one per connection (I6, decision 2),
# the one its device file names (T5); and one per heat source that changes what to pick (I6).
SOURCE_HINT = "source_hint"
# Under the hint, the device's known limits its file names, as a list (the owner's choice of
# 2026-12-05): the placeholder, empty where the file names none.
KNOWN_LIMITS = "known_limits"


def gateways_set_up(hass: HomeAssistant) -> tuple[list[str], set[str]]:
    """The gateways set up and enabled in the OpenTherm Gateway integration (P-69), by ID, and
    those of them running."""
    entries = [
        entry
        for entry in hass.config_entries.async_entries(
            OPENTHERM_GW_DOMAIN, include_ignore=False, include_disabled=False
        )
        if entry.data.get("id")
    ]
    ids = sorted({str(entry.data["id"]) for entry in entries})
    loaded = {str(entry.data["id"]) for entry in entries if entry.state is ConfigEntryState.LOADED}
    return ids, loaded


def gateway_entities(hass: HomeAssistant, wanted: Mapping[str, tuple[str, str]]) -> dict[str, str]:
    """The entities of the one OpenTherm Gateway set up and running, for each field, by the
    unique IDs its integration gives them, ``<gateway>-boiler-<key>`` (Home Assistant 2026.9.3,
    ``opentherm_gw/entity.py``): the field's domain and key as its device file suggests them
    (T5). None where there is no gateway or more than one, and none disabled."""
    gateways = [
        entry
        for entry in hass.config_entries.async_entries(
            OPENTHERM_GW_DOMAIN, include_ignore=False, include_disabled=False
        )
        if entry.state is ConfigEntryState.LOADED and entry.data.get("id")
    ]
    if len(gateways) != 1:
        return {}
    gateway = str(gateways[0].data["id"])
    registry = er.async_get(hass)
    found: dict[str, str] = {}
    for field_name, (domain, key) in wanted.items():
        entity_id = registry.async_get_entity_id(
            domain, OPENTHERM_GW_DOMAIN, f"{gateway}-boiler-{key}"
        )
        registered = registry.async_get(entity_id) if entity_id else None
        if registered is not None and registered.disabled_by is None:
            found[field_name] = registered.entity_id
    return found


# --- I15.4: the boiler's signals and facts in panels (the owner's decisions 1–3, 2026-11-30) ----
# "Boiler signals" and "Boiler" became five menu items, one per set of functions, each shown only
# where it can work. A field keeps its stored key and section: a form reads and writes its own
# section, so nothing stored moves.

HEATING = "heating"
HOT_WATER = "hot_water"
FAULTS = "faults"
GAS_POWER = "gas_power"
WIRED_THERMOSTAT = "wired_thermostat"
PANELS = (HEATING, HOT_WATER, FAULTS, GAS_POWER, WIRED_THERMOSTAT)
# Each panel's signals, in the order its form shows them; every signal in one panel.
PANEL_SIGNALS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        HEATING: (
            "flame", "flow", "return", "modulation", "ch_setpoint", CH_ENABLED, "ch_active",
            "pump_running", "outdoor",
        ),
        HOT_WATER: (
            "dhw_active", "dhw_temperature", "dhw_setpoint", DHW_SETPOINT_CONTROL, "dhw_enabled",
            DHW_ENABLE_CONTROL, "dhw_hysteresis",
        ),
        FAULTS: (
            "pressure", "low_pressure_fault", "boiler_lockout", "fault_indication", "flue_gas",
            "failed_ignitions", "flame_losses",
        ),
        GAS_POWER: (GAS_METER_KEY, "boiler_power"),
        WIRED_THERMOSTAT: ("room_setpoint", "room_temperature"),
    }
)  # fmt: skip
SIGNAL_PANEL: Mapping[str, str] = MappingProxyType(
    {key: panel for panel, keys in PANEL_SIGNALS.items() for key in keys}
)
# A circuit's too-hot alarm in "Faults and safety" (the owner's decision 3): its temperature and
# minutes, one pair per circuit, by the circuit's place in the list.
CIRCUIT_ALARM = "circuit_{}_alarm"
CIRCUIT_ALARM_MINUTES = "circuit_{}_alarm_min"
# The monitor section's values the panels ask: the pressure's limits and the flue gas's.
MONITOR_KEYS = (
    "add_water_below",
    "pressure_high_warning",
    "pressure_high_alarm",
    "flue_gas_warning",
    "flue_gas_alarm",
)


def _stored_signals(options: Mapping[str, Any]) -> dict[str, Any]:
    """The stored signals; a section of another shape entirely reads as none, so the panels can
    show and replace it (P-70)."""
    signals = options.get(SIGNALS)
    return dict(signals) if isinstance(signals, Mapping) else {}


def _mapped_now(
    options: Mapping[str, Any], key: str, panel: str, answers: Mapping[str, Any] | None
) -> bool:
    """Whether a signal is mapped as ``panel``'s form answers it so far — a field of its own,
    left empty or not — else as stored; one stored empty maps nothing, as the config reads it."""
    if answers is not None and key in PANEL_SIGNALS[panel]:
        return answers.get(key) not in (None, "")
    return bool(_stored_signals(options).get(key))


def panel_signals(
    options: Mapping[str, Any], panel: str, answers: Mapping[str, Any] | None = None
) -> list[str]:
    """The signals ``panel`` asks at the options' level (``signal_shown``); hot water's only
    where the boiler heats it. The gas meter is asked with gas use (``gas_power_fields``)."""
    if panel == HOT_WATER and not heats_hot_water(options):
        return []
    return [
        key
        for key in PANEL_SIGNALS[panel]
        if key != GAS_METER_KEY and signal_shown(options, key, SIGNAL_FIELDS[key][1], answers)
    ]


def heating_fields(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> list[str]:
    """Heating (decision 1): for a relay first whether the boiler is read through another
    integration too (I8, D4) — its answer decides every panel's signals —, the heating signals,
    the modulation's meaning with a modulation signal and the weather beside the outdoor sensor;
    at the advanced level the boiler's highest heating setpoint but for a relay, the bypass
    with a pump or a heating-active signal (I8, E1), and whether the boiler's own pauses count
    (W64). A stored value the options cannot read is shown wherever it is, to be fixed.
    ``answers``: the form's so far, which may reveal fields."""
    advanced = _advanced(options)
    fields = [RELAY_READS] if stored_connection(options) == Connection.RELAY else []
    for key in panel_signals(options, HEATING, answers):
        fields.append(key)
        if key == "modulation" and advanced and _mapped_now(options, key, HEATING, answers):
            fields.append("modulation_scale")
        if key == "outdoor":  # asked of every boiler (X2), so the weather is too
            fields.append(WEATHER)
    relay = interface_connection(options) == Connection.RELAY
    if (advanced and not relay) or _parameter_unreadable(options, "max_ch_setpoint"):
        fields.append("max_ch_setpoint")
    if advanced and any(
        _mapped_now(options, key, HEATING, answers) for key in ("pump_running", "ch_active")
    ):
        fields.append("bypass")
    if _count_pauses_shown(options, answers):
        fields.append(COUNT_PAUSES)
    return fields


def _count_pauses_shown(options: Mapping[str, Any], answers: Mapping[str, Any] | None) -> bool:
    """W64: "Count the boiler's own pauses" at the advanced level, where it can work: control set
    up — "Gives no heat" exists only then —, the flame and "Pump running" picked, and hot water
    known to be off: by its signal, or on a boiler that heats none. One switched on stays shown
    wherever it is, so that it can be switched off; one that is no yes or no, to be fixed."""
    stored = _stored_boiler(options).get(COUNT_PAUSES)
    if stored is True or not isinstance(stored, bool | None):
        return True
    return (
        _advanced(options)
        and has_control_section(options)
        and not control_mode_off(options)
        and all(_mapped_now(options, key, HEATING, answers) for key in ("flame", "pump_running"))
        and (not heats_hot_water(options) or _mapped_now(options, "dhw_active", HOT_WATER, None))
    )


def hot_water_fields(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> list[str]:
    """Hot water (decisions 1, 2), where the boiler heats it: its signals and the user's own
    controls (I14.20), and whether hot water has priority — the mode panel asked it before. A
    stored priority this version cannot read is shown to be fixed."""
    fields = panel_signals(options, HOT_WATER, answers)
    stored = _stored_boiler(options).get(DHW_PRIORITY)
    if heats_hot_water(options) or not isinstance(stored, bool | None):
        fields.append(DHW_PRIORITY)
    return fields


def faults_fields(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> list[str]:
    """Faults and safety (decision 3): the pressure with its limits (I7: with a pressure sensor),
    the boiler's own faults, the flue gas with its limits (a condensing boiler's at the advanced
    level, I7), the ignition counts with the boiler's ignition tries and its anti-cycling time
    (the owner's decision of 2026-11-30, at the advanced level), and each circuit's too-hot
    alarm — the circuit form asked it before. A stored value the options cannot read is shown
    to be fixed."""
    advanced = _advanced(options)
    fields: list[str] = []
    signals = panel_signals(options, FAULTS, answers)
    for key in signals:
        fields.append(key)
        if key == "pressure" and _mapped_now(options, key, FAULTS, answers):
            fields.extend(PRESSURE_KEYS)
        if key == "flue_gas" and advanced and flue_gas_limits_shown(options, answers):
            fields.extend(FLUE_GAS_LIMITS)
    counters = any(
        _mapped_now(options, key, FAULTS, answers) for key in ("failed_ignitions", "flame_losses")
    )
    facts = boiler_facts_shown(options)
    if (advanced and counters) or IGNITION_TRIES in facts:
        fields.append(IGNITION_TRIES)
    if ANTI_CYCLING in facts:
        fields.append(ANTI_CYCLING)
    for index in circuit_alarms_shown(options):
        fields += [CIRCUIT_ALARM.format(index + 1), CIRCUIT_ALARM_MINUTES.format(index + 1)]
    return fields


def gas_power_fields(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> list[str]:
    """Gas and power (decision 1): gas use with its meter and the gas rates (I14.7), the
    boiler's lowest output always and its highest with a modulation signal (I8, E1), and its
    electric power — a relay-driven boiler's proof of heat. A stored value the options cannot
    read is shown to be fixed."""
    fields: list[str] = []
    if gas_offered(options):
        fields.append(GAS_USE)
        if gas_use_on(options, answers):
            fields.append(GAS_METER_KEY)
    shown = boiler_parameters_shown(options, answers)
    fields += [key for key in _GAS_RATES if key in shown]
    fields += [key for key in ("boiler_min_power", "boiler_max_power") if key in shown]
    fields += panel_signals(options, GAS_POWER, answers)
    return fields


def wired_thermostat_fields(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> list[str]:
    """The wired thermostat (decision 1), where one may be wired (I14.6, N5): its setpoint and
    room temperature."""
    return panel_signals(options, WIRED_THERMOSTAT, answers)


_PANEL_FIELDS: Mapping[str, Callable[[Mapping[str, Any], Mapping[str, Any] | None], list[str]]] = {
    HEATING: heating_fields,
    HOT_WATER: hot_water_fields,
    FAULTS: faults_fields,
    GAS_POWER: gas_power_fields,
    WIRED_THERMOSTAT: wired_thermostat_fields,
}


def panel_fields(
    options: Mapping[str, Any], panel: str, answers: Mapping[str, Any] | None = None
) -> list[str]:
    """What ``panel``'s form asks for the options and the answers so far."""
    return _PANEL_FIELDS[panel](options, answers)


def panel_shown(options: Mapping[str, Any], panel: str) -> bool:
    """A panel is on the menu where its form asks something (decision 1: each only where it
    makes sense)."""
    return bool(panel_fields(options, panel))


def circuit_alarms_shown(options: Mapping[str, Any]) -> list[int]:
    """The circuits whose too-hot alarm "Faults and safety" asks, by index: at the advanced
    level, each with a highest water temperature and a flow reading — its own sensor, or the
    boiler's flow for a circuit fed straight from it (decision 10 of I8; the owner's decision 3
    of 2026-11-30). Without a maximum a circuit keeps no alarm."""
    if not _advanced(options):
        return []
    flow = "flow" in _stored_signals(options)
    shown: list[int] = []
    for index, circuit in enumerate(_circuit_list(options)[:CIRCUITS_MAX]):
        if not isinstance(circuit, Mapping) or circuit.get("max_flow") in (None, ""):
            continue
        kind = _known(CircuitControl, circuit.get("control")) or CircuitControl.UNMIXED_SHARED
        direct = kind is CircuitControl.UNMIXED_SHARED
        own = not direct and circuit.get("flow_entity") not in (None, "")
        if own or (direct and flow):
            shown.append(index)
    return shown


# What each field of the panels is, where it is no signal: a number with its bounds, step and
# unit, a choice, or a tick — and the section it is stored in.
_PANEL_NUMBERS: Mapping[str, tuple[float, float, float, str | None]] = MappingProxyType(
    {
        "boiler_min_power": (0.3, 200, 0.1, "kW"),
        "boiler_max_power": (1, 500, 0.1, "kW"),
        "max_ch_setpoint": (20, 95, 1, "°C"),
        "gas_at_min_power": (0, 200, 0.01, "m³/h"),
        "gas_at_max_power": (0, 500, 0.01, "m³/h"),
        "add_water_below": (*ADD_WATER_RANGE_BAR, 0.1, "bar"),
        "pressure_high_warning": (*MONITOR_BOUNDS["pressure_high_warning"], 0.1, "bar"),
        "pressure_high_alarm": (*MONITOR_BOUNDS["pressure_high_alarm"], 0.1, "bar"),
        ANTI_CYCLING: (*BOILER_FACT_BOUNDS[ANTI_CYCLING], 0.5, "min"),
        IGNITION_TRIES: (*BOILER_FACT_BOUNDS[IGNITION_TRIES], 1, None),
    }
)


def _panel_current(
    options: Mapping[str, Any],
    suggested: Mapping[str, str] | None,
    answers: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Each field's value as the panels show it: the entities suggested, the stored values of
    every section the panels write, and the form's answers so far."""
    current: dict[str, Any] = {
        **(suggested or {}),
        **_stored_signals(options),
        WEATHER: options.get(WEATHER),
        **_stored_boiler(options),
        **_mapping(options.get(PARAMETERS)),
        **_mapping(options.get(MONITOR)),
    }
    for index, circuit in enumerate(_circuit_list(options)[:CIRCUITS_MAX]):
        if isinstance(circuit, Mapping):
            current[CIRCUIT_ALARM.format(index + 1)] = circuit.get(MAX_FLOW_ALARM)
            current[CIRCUIT_ALARM_MINUTES.format(index + 1)] = circuit.get(MAX_FLOW_ALARM_MIN)
    current |= {k: v for k, v in (answers or {}).items() if v not in (None, "")}
    return current


def panel_schema(
    options: Mapping[str, Any],
    panel: str,
    suggested: Mapping[str, str] | None = None,
    answers: Mapping[str, Any] | None = None,
) -> vol.Schema:
    """``panel``'s form: the fields ``panel_fields`` names, each filled from the options, every
    one optional but the ticks and choices that have a default (I8, X8: a home with only a relay
    is monitored too). ``suggested``: entities the connection names for signals not mapped yet
    (I6, decision 2), shown for the user to check; ``answers``: the form's so far."""
    current = _panel_current(options, suggested, answers)
    boiler = _stored_boiler(options)
    fields: dict[Any, Any] = {}
    for key in panel_fields(options, panel, answers):
        if key in SIGNAL_FIELDS:
            fields[_optional(key, current)] = _entity(SIGNAL_FIELDS[key][0])
        elif key == WEATHER:
            fields[_optional(key, current)] = _entity({"domain": "weather"})
        elif key == RELAY_READS:
            fields[vol.Required(key, default=relay_reads_boiler(options, answers))] = (
                selector.BooleanSelector()
            )
        elif key == "modulation_scale":
            default = _choice(boiler.get(key), ModulationScale, ModulationScale.RANGE.value)
            fields[vol.Required(key, default=default)] = _select(
                key, [m.value for m in ModulationScale]
            )
        elif key == "bypass":
            fields[vol.Required(key, default=boiler.get(key, False))] = selector.BooleanSelector()
        elif key == COUNT_PAUSES:  # one that is no yes or no is offered as "off", never as "on"
            fields[vol.Required(key, default=boiler.get(key) is True)] = selector.BooleanSelector()
        elif key == DHW_PRIORITY:
            stored = boiler.get(key)
            default = stored if isinstance(stored, bool) else True  # as the plugin took it before
            fields[vol.Required(key, default=default)] = selector.BooleanSelector()
        elif key == GAS_USE:
            fields[vol.Required(key, default=gas_use_on(options))] = selector.BooleanSelector()
        elif key in FLUE_GAS_LIMITS:
            fields |= _flue_gas_limit(_mapping(options.get(MONITOR)), key)
        elif key in _PANEL_NUMBERS:
            low, high, step, unit = _PANEL_NUMBERS[key]
            fields[_optional(key, current)] = _number(low, high, step, unit)
        elif key.endswith("_alarm_min"):
            fields[_optional(key, current)] = _number(*CIRCUIT_BOUNDS[MAX_FLOW_ALARM_MIN], 1, "min")
        else:  # a circuit's too-hot alarm
            fields[_optional(key, current)] = _number(*CIRCUIT_BOUNDS[MAX_FLOW_ALARM], 1, "°C")
    return vol.Schema(fields)


def boiler_facts_shown(options: Mapping[str, Any]) -> set[str]:
    """The owner's decision of 2026-11-30: the boiler's anti-cycling time at the advanced level
    with the flame mapped on a boiler that burns fuel — the starts alarm counts the flame's
    starts. A stored value of either fact the options cannot read is shown wherever it is, to
    be fixed; the ignition tries follow the boiler's ignition counters (``faults_fields``)."""
    shown: set[str] = set()
    burns_fuel = stored_heat_source(options) is not HeatSource.ELECTRIC
    if _advanced(options) and "flame" in _stored_signals(options) and burns_fuel:
        shown.add(ANTI_CYCLING)
    stored = _stored_boiler(options)
    for key in BOILER_FACT_KEYS:
        try:
            boiler_fact(stored, key)
        except ConfigError:
            shown.add(key)
    return shown


def boiler_parameters_shown(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> set[str]:
    """The boiler's parameters "Gas and power" asks where they can work (I8, decision E1): the
    lowest output always; the highest with a modulation signal, which it scales; at the advanced
    level the gas rates with gas use switched on, the modulation and no gas meter — a gas
    boiler's, or one whose fuel is not said (I6, I14.7). A stored value the options cannot read
    is shown wherever it is, to be fixed. ``answers``: the form's so far."""
    shown = {"boiler_min_power"}
    if _modulation_mapped(options):
        shown.add("boiler_max_power")
    if _advanced(options) and gas_rates_shown(options, answers):
        shown |= set(_GAS_RATES)
    broken = {key for key in BOILER_PARAMETER_KEYS if _parameter_unreadable(options, key)}
    if broken & set(_GAS_RATES):
        broken |= set(_GAS_RATES)  # the pair goes together
    return shown | (broken - {"max_ch_setpoint"})


def _modulation_mapped(options: Mapping[str, Any]) -> bool:
    return "modulation" in _stored_signals(options)


def _parameter_unreadable(options: Mapping[str, Any], key: str) -> bool:
    """A stored parameter the options cannot take (``implausible_parameter``): a hand edit."""
    raw = _mapping(options.get(PARAMETERS)).get(key)
    if raw in (None, ""):
        return False
    try:
        ParameterSet().with_estimate(ParameterKey(key), Estimate(float(raw), Source.ENTERED))
    except TypeError, ValueError:
        return True
    return False


# The water pressure's limits, from the boiler's manual and the safety valve's rating: facts about
# the boiler, asked with the pressure in "Faults and safety" at both levels and kept by "restore
# defaults" (I6); stored in the monitor section, whose alarms they set. Asked with a pressure
# sensor mapped (I7).
PRESSURE_KEYS = ("add_water_below", "pressure_high_warning", "pressure_high_alarm")


def pressure_error(user_input: Mapping[str, Any]) -> dict[str, str]:
    """The high-pressure alarm above its warning, where both are set."""
    warning, alarm = user_input.get("pressure_high_warning"), user_input.get("pressure_high_alarm")
    if warning is None or alarm is None or alarm > warning:
        return {}
    return {"pressure_high_alarm": "alarm_limits_out_of_order"}


def _flue_gas_limit(monitor: Mapping[str, Any], key: str) -> dict[Any, Any]:
    """A flue-gas limit, in whole degrees, offered at its default (a condensing boiler's, I6
    decision 7: the alarm is off for any other)."""
    default = getattr(FLUE_GAS_CONDENSING_BAND, key.removeprefix("flue_gas_"))
    low, high = MONITOR_BOUNDS[key]
    return {vol.Required(key, default=monitor.get(key, default)): _number(low, high, 1.0, "°C")}


def circuit_alarm_errors(
    options: Mapping[str, Any], user_input: Mapping[str, Any]
) -> dict[str, str]:
    """A circuit's too-hot alarm must lie above its maximum (decision 10 of I8)."""
    circuits = _circuit_list(options)
    for index in circuit_alarms_shown(options):
        key = CIRCUIT_ALARM.format(index + 1)
        circuit = {**circuits[index], MAX_FLOW_ALARM: user_input.get(key)}
        if circuit_alarm_error(circuit):
            return {key: "max_flow_alarm_not_above_max"}
    return {}


def apply_panel(options: dict[str, Any], panel: str, user_input: Mapping[str, Any]) -> None:
    """A panel's answers: each field it shows set, or dropped where left empty, in the section
    it is stored in; a hidden one kept (I8, decision A3). A relay read through nothing else keeps
    only what it can read (I8, D4): the other boiler signals go, whichever panel asks them."""
    shown = set(panel_fields(options, panel, user_input))
    signals = _stored_signals(options)
    relay = stored_connection(options) == Connection.RELAY
    reads = relay_reads_boiler(options, user_input if RELAY_READS in shown else None)
    for key in SIGNAL_FIELDS:
        if key in shown:  # one not shown keeps what is stored
            if user_input.get(key):
                signals[key] = user_input[key]
            else:
                signals.pop(key, None)
        elif relay and not reads and key not in RELAY_SIGNALS:
            signals.pop(key, None)
    options[SIGNALS] = signals
    boiler = dict(_stored_boiler(options))
    if GAS_USE in shown and GAS_USE in user_input:  # I14.7: off, the meter is kept unasked (A3)
        boiler[GAS_USE] = user_input[GAS_USE] is True
    if WEATHER in shown:
        options[WEATHER] = user_input.get(WEATHER) or None
    if relay and RELAY_READS in shown:
        boiler[RELAY_READS] = reads
    as_given = ("modulation_scale", "bypass", COUNT_PAUSES)
    boiler.update({k: user_input[k] for k in as_given if k in shown and k in user_input})
    if DHW_PRIORITY in shown:
        boiler[DHW_PRIORITY] = user_input.get(DHW_PRIORITY) is not False
    _set_or_drop(boiler, dict(user_input), tuple(k for k in BOILER_FACT_KEYS if k in shown))
    options[BOILER] = boiler
    params = dict(_mapping(options.get(PARAMETERS)))
    _set_or_drop(params, dict(user_input), tuple(k for k in BOILER_PARAMETER_KEYS if k in shown))
    if shown & set(BOILER_PARAMETER_KEYS) or PARAMETERS in options:
        options[PARAMETERS] = params
    monitor = dict(_mapping(options.get(MONITOR)))
    _set_or_drop(monitor, dict(user_input), tuple(k for k in MONITOR_KEYS if k in shown))
    if monitor:
        options[MONITOR] = monitor
    else:
        options.pop(MONITOR, None)  # no section where nothing is set: the defaults apply
    _apply_circuit_alarms(options, shown, user_input)


def _apply_circuit_alarms(
    options: dict[str, Any], shown: Collection[str], user_input: Mapping[str, Any]
) -> None:
    """Each circuit's too-hot alarm "Faults and safety" showed: as answered; where left empty,
    the pre-fill — the maximum + 5 K and 10 min — as the circuit form gave it (decision 10)."""
    circuits = _circuit_list(options)
    changed = False
    for index, circuit in enumerate(circuits[:CIRCUITS_MAX]):
        key, minutes = CIRCUIT_ALARM.format(index + 1), CIRCUIT_ALARM_MINUTES.format(index + 1)
        if key not in shown or not isinstance(circuit, Mapping):
            continue
        alarm, length = user_input.get(key), user_input.get(minutes)
        maximum = circuit["max_flow"]
        circuits[index] = {
            **circuit,
            MAX_FLOW_ALARM: maximum + CIRCUIT_ALARM_RISE_K if alarm in (None, "") else alarm,
            MAX_FLOW_ALARM_MIN: CIRCUIT_ALARM_MIN if length in (None, "") else length,
        }
        changed = True
    if changed:
        options[CIRCUITS] = circuits


def circuit_schema(
    options: dict[str, Any],
    current: dict[str, Any],
    answers: Mapping[str, Any] | None = None,
    *,
    names: Sequence[str] = (),
    removable: bool = False,
    devices: Mapping[str, str] | None = None,
    rooms: Sequence[str] = (),
    every_room: bool = False,
    outside: Sequence[str] = (),
) -> vol.Schema:
    """One circuit's form (I8, decisions F1 and F2): its name — ``names`` suggested, any text
    taken; the internal ID is never shown —, its type, for one fed straight from the boiler
    whether it feeds underfloor loops without their own mixer (I14.1), and its highest water
    temperature beside them (N11); a field shows where it can work: the fixed temperature for a
    fixed valve; every circuit's own flow and return sensors, optional (I30). Its too-hot alarm
    is asked in "Faults and safety" (I15.4, the owner's decision 3).
    ``answers``: the form's so far, which may reveal fields (A2). ``removable``: a tick that
    removes it — never the only one. ``current`` as the form shows it (``circuit_form_view``).
    ``rooms``: VT's rooms now (I12.11). ``every_room``: the only circuit, which every room is
    on — no room field, nor devices nor area, and the emitter lists offer every room; else the
    room field offers the rooms and those it lists already (one VT has not handed over yet is
    kept, not dropped by a save). ``devices``: the
    rooms' own devices offered, each with its room (I8.8c) — at the advanced level, where there
    are any; the emitter lists offer their rooms too. ``outside``: VT's thermostats its central
    boiler leaves out that may be marked as outside the boiler on purpose here (I14.8,
    ``outside_offered``) — the field only where there are any."""
    given = {**current, **(answers or {})}
    zones = circuit_rooms(given, current, devices or {}, rooms, every_room=every_room)
    shown = circuit_fields(options, given, every_room=every_room, fed=zones)
    listed = [str(z) for z in _listed(current.get(CIRCUIT_ZONES))]
    fields: dict[Any, Any] = {
        _optional(CIRCUIT_NAME, given): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=sorted(set(names)),
                custom_value=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Required(
            "control",
            default=_choice(
                given.get("control"), CircuitControl, CircuitControl.UNMIXED_SHARED.value
            ),
        ): _select("circuit_control", [c.value for c in CircuitControl]),
    }
    through = circuit_kind(given) is CircuitControl.THROUGH_BOILER
    if UNMIXED_UNDERFLOOR in shown and HAS_MIXER not in shown and not through:
        # I14.1: asked whatever VT has handed over; beside the mixer's question, after it, and of
        # a circuit the boiler mixes, with its water (W32).
        fields[_optional(UNMIXED_UNDERFLOOR, given)] = _select(
            UNMIXED_UNDERFLOOR, list(UNMIXED_UNDERFLOOR_ANSWERS)
        )
    fields.update(_water_fields(shown, given))
    maximum = given
    set_floor = _mixing_floor(given) or (SECOND_SETPOINT in shown and second_floor(given))
    if set_floor and given.get("max_flow") is None:
        # I28.1 (the literature): a floor behind a mixing valve the plugin runs, or on a circuit
        # it sets through the boiler (W32), is offered the mastic asphalt screed's limit, the
        # lowest of the screeds' — the user raises it to the floor's own.
        maximum = {**given, "max_flow": MIXING_FLOOR_MAX_C}
    fields[_optional("max_flow", maximum)] = _number(*CIRCUIT_BOUNDS["max_flow"], 1, "°C")
    if not every_room:
        fields[vol.Optional(CIRCUIT_ZONES, default=_listed(given.get(CIRCUIT_ZONES)))] = (
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    include_entities=list(dict.fromkeys([*rooms, *listed])), multiple=True
                )
            )
        )
        fields[vol.Optional(AREA)] = selector.AreaSelector(selector.AreaSelectorConfig())
    if devices and _advanced(options) and not every_room:
        fields[vol.Optional(CIRCUIT_DEVICES, default=_listed(given.get(CIRCUIT_DEVICES)))] = (
            selector.EntitySelector(
                selector.EntitySelectorConfig(include_entities=sorted(devices), multiple=True)
            )
        )
    for key in EMITTER_LISTS if zones else ():
        picked = [str(z) for z in _listed(given.get(key)) if z in zones]
        fields[vol.Optional(key, default=picked)] = selector.EntitySelector(
            selector.EntitySelectorConfig(include_entities=zones, multiple=True)
        )
        if key == EMITTER_LISTS[0]:  # W32: the floor's own water, right under the list of its rooms
            fields.update(_floor_water_fields(shown, given))
    if not zones:  # no room known now: an answer stored is asked all the same
        fields.update(_floor_water_fields(shown, given))
    if outside:  # I14.8: left out of VT's boiler on purpose — a bypass, say
        picked = [str(z) for z in _listed(given.get(OUTSIDE_BOILER)) if z in outside]
        fields[vol.Optional(OUTSIDE_BOILER, default=picked)] = selector.EntitySelector(
            selector.EntitySelectorConfig(include_entities=list(outside), multiple=True)
        )
    if "fixed_temperature" in shown:
        fields[_optional("fixed_temperature", given)] = _number(
            *CIRCUIT_BOUNDS["fixed_temperature"], 1, "°C"
        )
    fields.update(_mixing_fields(shown, given))
    fields.update(_second_circuit_fields(shown, given))  # W32: a circuit the boiler mixes
    if WATER_EXCESS in shown:  # W32: the stored one; none or a wrong one: its kind's first value
        stored_one = stored_excess(given)
        fields[
            vol.Required(
                WATER_EXCESS, default=excess_first(given) if stored_one is None else stored_one
            )
        ] = _number(*CIRCUIT_BOUNDS[WATER_EXCESS], 0.5, "K")
    if REQUEST_ENTITY in shown:  # run by other automation (I8, decision F3)
        fields[_optional(REQUEST_ENTITY, given)] = _entity(_REQUEST_FILTER)
        if OWN_WAY in shown:  # W61 (R8): off at first; ticked, the entity that says it is open
            fields[vol.Optional(OWN_WAY, default=given.get(OWN_WAY) is True)] = (
                selector.BooleanSelector()
            )
            if OWN_WAY_ENTITY in shown:
                fields[_optional(OWN_WAY_ENTITY, given)] = _entity(_OWN_WAY_FILTER)
        if NEEDED_TEMPERATURE in shown:  # W32: until the mixer's question is answered
            fields[_optional(NEEDED_TEMPERATURE, given)] = _number(
                *CIRCUIT_BOUNDS[NEEDED_TEMPERATURE], 1, "°C"
            )
        fields[_optional(NEEDED_ENTITY, given)] = _entity(_NEEDED_FILTER)
    # I30: every circuit's own flow and return sensors (``circuit_fields`` shows them always).
    fields[_optional("flow_entity", given)] = _entity(_TEMPERATURE)
    fields[_optional(RETURN_ENTITY, given)] = _entity(_TEMPERATURE)
    if removable:
        fields[vol.Required(REMOVE_CIRCUIT, default=False)] = selector.BooleanSelector()
    return vol.Schema(fields)


# I8 (decision F1): each circuit its own menu item, "Add circuit" after them — at most four
# (CH1 and CH2 the boiler can serve, two more behind mixers); one circuit, no list, at the
# simple level. One form serves them, the circuit it edits kept in the flow.
CIRCUITS_MAX = 4
ADD_CIRCUIT = "add_circuit"
CIRCUIT_NAME = "name"
REMOVE_CIRCUIT = "remove_circuit"


def _circuit_list(options: Mapping[str, Any]) -> list[Any]:
    circuits = options.get(CIRCUITS)
    return list(circuits) if isinstance(circuits, list) else []


def circuit_items(options: Mapping[str, Any]) -> list[str]:
    """The menu's circuit items: one per circuit stored (the one the options imply where none
    is), then "Add circuit" below the limit — at the advanced level; the first alone at the
    simple level, the others kept."""
    if not _advanced(options):
        return ["circuit_1"]
    count = min(max(1, len(_circuit_list(options))), CIRCUITS_MAX)
    items = [f"circuit_{index + 1}" for index in range(count)]
    return [*items, ADD_CIRCUIT] if count < CIRCUITS_MAX else items


def circuit_placeholders(options: Mapping[str, Any]) -> dict[str, str]:
    """What the menu's circuit items name, one placeholder each."""
    circuits = _circuit_list(options)
    return {
        f"circuit_{index + 1}": circuit_label(
            circuits[index] if index < len(circuits) else None, index
        )
        for index in range(CIRCUITS_MAX)
    }


# I15.5 (the owner's decision 9): the forms say what a field does and risks; its detail is in the
# user guide's "Options and risks", which the menus link — in Home Assistant's language where the
# guide has one, else in English. A URL is a placeholder: hassfest refuses one in a text.
GUIDE = "https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/{}/user-guide/user-guide.md#{}"
GUIDE_SECTIONS = {"en": "12-options-and-risks", "pl": "12-opcje-i-ryzyko"}
# The section on the circuits, which the repairs that ask their water link.
GUIDE_CIRCUITS = {"en": "410-circuits-and-zones", "pl": "410-obiegi-i-strefy"}


def guide_link(language: str, sections: Mapping[str, str] = GUIDE_SECTIONS) -> str:
    """The user guide's section on the settings, or another one (``sections``: its anchor by
    language), in ``language`` where the guide has one."""
    code = language.split("-")[0].lower()
    lang = code if code in sections else "en"
    return GUIDE.format(lang, sections[lang])


def _new_circuit_id(circuits: Sequence[Any]) -> str:
    """The internal ID of a circuit added: ``main`` for the first, else the first free number."""
    used = {str(c.get("id")) for c in circuits if isinstance(c, Mapping)}
    if not circuits:
        return "main"
    number = len(circuits) + 1
    while f"circuit_{number}" in used:
        number += 1
    return f"circuit_{number}"


def menu_items(options: Mapping[str, Any], section: str) -> list[str]:
    """A menu section's items: the circuits' for theirs (I8, decision F1), else itself."""
    return circuit_items(options) if section == "circuit" else [section]


def outside_offered(
    hass: HomeAssistant, circuits: Sequence[Any], index: int, current: Mapping[str, Any]
) -> list[str]:
    """I14.8: what a circuit's form offers as outside the boiler on purpose — VT's thermostats
    its central boiler does not count, but parents (``vtherm_link.not_counted``) and those
    another circuit marks — and those this circuit marks already, sorted."""
    others = {
        str(zone)
        for position, circuit in enumerate(circuits)
        if position != index and isinstance(circuit, Mapping)
        for zone in _listed(circuit.get(OUTSIDE_BOILER))
    }
    stored = {str(zone) for zone in _listed(current.get(OUTSIDE_BOILER))}
    return sorted((set(not_counted(hass)) - others) | stored)


def circuit_rooms(
    given: Mapping[str, Any],
    stored: Mapping[str, Any],
    devices: Mapping[str, str],
    found: Sequence[str],
    *,
    every_room: bool,
) -> list[str]:
    """The rooms a circuit's form takes as fed by it, which its emitter lists offer: with several
    circuits those its answers name (``fed_zones``); for the only one every room VT hands over
    now (``found``) and those its lists hold already (I12.11)."""
    if not every_room:
        return fed_zones(given, devices)
    named = [str(z) for key in EMITTER_LISTS for z in _listed(stored.get(key))]
    return list(dict.fromkeys([*found, *named]))


def circuit_kind(circuit: Mapping[str, Any]) -> CircuitControl:
    """A circuit's kind, as its form reads it: straight from the boiler where none is stored."""
    return _known(CircuitControl, circuit.get("control")) or CircuitControl.UNMIXED_SHARED


def mixer_answer(circuit: Mapping[str, Any]) -> bool | None:
    """W32: whether a circuit run by other automation has a mixer; ``None``: not answered, or
    the circuit is of another kind, which is not asked."""
    if circuit_kind(circuit) is not CircuitControl.SEPARATE:
        return None
    return HAS_MIXER_ANSWERS.get(str(circuit.get(HAS_MIXER)))


def water_choice(circuit: Mapping[str, Any], key: str = WATER_CHOICE) -> WaterChoice | None:
    """W32: a circuit's water as chosen — ``key``: ``FLOOR_CHOICE`` for its floor rooms' —;
    ``None`` where not answered."""
    return _known(WaterChoice, circuit.get(key))


def water_asked(options: Mapping[str, Any]) -> bool:
    """W32: whether the circuits' forms ask which water each one gets: only where control may set
    the water's temperature — not with monitoring only, nor through a relay."""
    return control_offered(options) and control_path(options) != WritePath.RELAY


def floor_among_others(circuit: Mapping[str, Any], fed: Collection[str]) -> bool:
    """W32: a straight circuit whose rooms marked underfloor share it with others (``fed``: every
    room it feeds)."""
    floor = {str(z) for z in _listed(circuit.get(EMITTER_LISTS[0]))}
    return (
        circuit_kind(circuit) is CircuitControl.UNMIXED_SHARED
        and not floor.isdisjoint(fed)
        and not floor.issuperset(fed)
    )


def floor_water_asked(
    circuit: Mapping[str, Any], fed: Collection[str], *, every_room: bool
) -> bool:
    """W32: whether the form asks the water of a circuit's rooms marked underfloor: where they
    share it with others; on the only circuit, which every room is on, also where an answer is
    stored — control takes them to share it, and not every room may be known now."""
    if floor_among_others(circuit, fed):
        return True
    return (
        every_room
        and circuit_kind(circuit) is CircuitControl.UNMIXED_SHARED
        and bool(_listed(circuit.get(EMITTER_LISTS[0])))
        and water_choice(circuit, FLOOR_CHOICE) is not None
    )


def without_stale_floor(
    circuit: Mapping[str, Any], fed: Collection[str], *, every_room: bool
) -> dict[str, Any]:
    """W32: ``circuit`` as saved, without the floor rooms' own water where its form asks none —
    no such rooms beside others any more, or a circuit of another kind —, so that an old answer
    never stands beside the circuit's own."""
    if floor_water_asked(circuit, fed, every_room=every_room):
        return dict(circuit)
    return {key: value for key, value in circuit.items() if key not in FLOOR_WATER_KEYS}


FLOOR_WATER_KEYS = (FLOOR_CHOICE, FLOOR_SLOPE, FLOOR_SHIFT, FLOOR_TEMPERATURE)


def second_asked(options: Mapping[str, Any], circuit: Mapping[str, Any]) -> SecondDevice | None:
    """W32 (R6.3): what sets ``circuit`` where the boiler mixes it itself, on the connection
    stored; ``None`` for a circuit of another kind, and where nothing here sets it — control's
    blocker says so, and what was entered for another connection is kept, not asked."""
    if circuit_kind(circuit) is not CircuitControl.THROUGH_BOILER or not water_asked(options):
        return None
    return second_device(stored_connection(options), _known(WritePath, control_path(options)))


def second_set_here(circuit: Mapping[str, Any], device: SecondDevice | None) -> bool:
    """W32 (R6.3): whether the plugin sets the circuit the boiler mixes: over ESPHome always,
    through EMS-ESP once the user said that no control unit of the boiler runs it."""
    if device is SecondDevice.EMS_ESP:
        return circuit.get(BOILER_CONTROLS_CIRCUIT) == "no"
    return device is SecondDevice.ESPHOME


# W32 (R6.3): what the form asks of a circuit the boiler mixes, by the device that sets it; and
# the one entity that may stay empty: a setpoint that shows what it holds is read itself.
SECOND_FIELDS: Mapping[SecondDevice, tuple[str, ...]] = MappingProxyType(
    {
        SecondDevice.ESPHOME: SECOND_ENTITIES,
        SecondDevice.EMS_ESP: (SECOND_SETPOINT, SECOND_SWITCH, SECOND_PUMP_WITH_SETPOINT),
    }
)
SECOND_OPTIONAL = SECOND_READ_BACK


def _second_questions(circuit: Mapping[str, Any], device: SecondDevice | None) -> set[str]:
    """W32 (R6.3): the questions of a circuit the boiler mixes, as answered so far: through
    EMS-ESP first whether a control unit of the boiler runs it, and only once it does not, whether
    it feeds a floor — which may have no room in VT —, its water and its entities."""
    if device is None:
        return set()
    first = {BOILER_CONTROLS_CIRCUIT} if device is SecondDevice.EMS_ESP else set()
    if not second_set_here(circuit, device):
        return first
    return {*first, UNMIXED_UNDERFLOOR, WATER_CHOICE, *SECOND_FIELDS[device]}


def _own_water_fields(
    circuit: Mapping[str, Any],
    *,
    every_room: bool,
    fed: Collection[str],
    second: SecondDevice | None = None,
) -> set[str]:
    """W32: the questions of a circuit's own water that apply to ``circuit`` as answered so far.
    A circuit fed straight from the boiler is asked its water beside another one, or where it has
    an answer — the only one has the boiler's curve itself —, and the water of the rooms marked
    underfloor where they share it with others; one behind a fixed valve is asked; one run by
    other automation first whether it has a mixer, then, without one, whether it feeds underfloor
    loops: its floor may have no room in VT; one the boiler mixes by what sets it (``second``,
    ``second_asked``). A temperature only for a fixed water. None behind a mixing valve the plugin
    runs, which has its own."""
    kind = circuit_kind(circuit)
    shown: set[str] = set()
    if kind is CircuitControl.UNMIXED_SHARED:
        if not every_room or water_choice(circuit) is not None:
            shown.add(WATER_CHOICE)
        if floor_water_asked(circuit, fed, every_room=every_room):
            shown.add(FLOOR_CHOICE)
    elif kind is CircuitControl.PASSIVE_FIXED:
        shown.add(WATER_CHOICE)
    elif kind is CircuitControl.SEPARATE:
        shown.add(HAS_MIXER)
        if mixer_answer(circuit) is not None:
            shown.add(WATER_CHOICE)
        if mixer_answer(circuit) is False:
            shown.add(UNMIXED_UNDERFLOOR)
    elif kind is CircuitControl.THROUGH_BOILER:
        shown |= _second_questions(circuit, second)
    for choice, temperature in OWN_TEMPERATURES.items():
        if choice in shown and water_choice(circuit, choice) is WaterChoice.FIXED:
            shown.add(temperature)
    return shown


# W32: each choice of a water, with the temperature a fixed one needs; the questions of a water,
# each of which may stay unanswered; and the warning as a floor gets water of its own (R4.3).
OWN_TEMPERATURES: Mapping[str, str] = {
    WATER_CHOICE: WATER_TEMPERATURE,
    FLOOR_CHOICE: FLOOR_TEMPERATURE,
}
WATER_QUESTIONS = (HAS_MIXER, BOILER_CONTROLS_CIRCUIT, *OWN_TEMPERATURES)
FLOOR_OWN_WATER = "floor_own_water"
NEED_ON_UNDERFLOOR = "need_on_underfloor"


def circuit_fields(
    options: Mapping[str, Any],
    circuit: Mapping[str, Any],
    *,
    every_room: bool = False,
    fed: Collection[str] = (),
) -> set[str]:
    """The circuit form's fields that can work for ``circuit`` as answered so far (I8, decision
    F2): its type and highest water temperature always; for one fed straight from the boiler,
    whether it feeds underfloor loops without their own mixer (I14.1); its rooms and the area
    shortcut where there are several circuits — the only one takes every room (I12.11) —, and
    of its rooms
    those with underfloor and convectors; the fixed temperature for a fixed valve; which water it
    gets, where that is the user's to choose (W32, ``_own_water_fields``; ``fed``: the rooms it
    feeds, as the form resolves them); the excess of the boiler's water where it has one (W32,
    ``excess_first``; before the boiler's own mixer only through EMS-ESP, R6.3); at the
    advanced level the own flow sensor for a mixed or fixed-valve circuit. The too-hot alarm is
    "Faults and safety"'s (I15.4, ``circuit_alarms_shown``)."""
    kind = circuit_kind(circuit)
    asked = water_asked(options)
    second = second_asked(options, circuit)
    shown = {"control", "max_flow"}
    if kind is CircuitControl.UNMIXED_SHARED:  # I14.1: whether it feeds unmixed underfloor
        shown.add(UNMIXED_UNDERFLOOR)
    if every_room:
        shown |= set(EMITTER_LISTS)  # of every room, those with underfloor and convectors
    else:
        shown |= {CIRCUIT_ZONES, AREA}
        if _listed(circuit.get(CIRCUIT_ZONES)) or _listed(circuit.get(CIRCUIT_DEVICES)):
            shown |= set(EMITTER_LISTS)  # of its rooms, those with underfloor and convectors
    if kind is CircuitControl.PASSIVE_FIXED:
        shown.add("fixed_temperature")
    if kind is CircuitControl.SEPARATE:  # whether it asks, and the water it needs (I8, F3)
        shown |= {REQUEST_ENTITY, NEEDED_ENTITY}
        if circuit.get(REQUEST_ENTITY):  # W61 (R8): asking by an entity, it may have its own way
            shown.add(OWN_WAY)
            if circuit.get(OWN_WAY) is True:
                shown.add(OWN_WAY_ENTITY)
        if not asked or mixer_answer(circuit) is None:
            # W32: once the mixer's question is answered, the water is the circuit's own choice;
            # the need entered before counts no longer, and is kept unasked (A3).
            shown.add(NEEDED_TEMPERATURE)
    if asked:
        shown |= _own_water_fields(circuit, every_room=every_room, fed=fed, second=second)
    if kind is CircuitControl.MIXING_VALVE:  # I28.1: its water, the mixed water, its drive
        shown |= {"flow_entity", MIXING_TARGET, MIXING_DRIVE}
        # Its own curve's slope and shift are the Boiler page's, as the main curve's (I14.12,
        # ``page_circuits``); a fixed water is asked here.
        if _known(MixingTarget, circuit.get(MIXING_TARGET)) is MixingTarget.FIXED:
            shown.add(MIXING_TEMPERATURE)
        drive = _known(MixingDrive, circuit.get(MIXING_DRIVE)) or MixingDrive.TARGET
        shown.add(MIXING_DRIVE_ENTITIES[drive])
        if _mixing_floor(circuit):  # EN 1264-4: the floor's own safety limiter, confirmed
            shown.add(FLOOR_LIMITER)
    if kind is CircuitControl.THROUGH_BOILER:  # over ESPHome the boiler adds its own
        excess = second is SecondDevice.EMS_ESP and second_set_here(circuit, second)
    else:
        excess = asked or kind is CircuitControl.MIXING_VALVE
    if excess and excess_first(circuit) is not None:
        shown.add(WATER_EXCESS)  # W32: how much warmer the boiler's water must be
    # I30 (the owner, 2026-12-11: whoever has the sensors can add them): every circuit asks its own
    # flow and return sensors, at every level — also one fed straight from the boiler, whose water
    # behind a buffer or a separator is not the boiler's; left empty, a straight circuit's are the
    # boiler's.
    shown |= {"flow_entity", RETURN_ENTITY}
    return shown


def _mixing_fields(shown: Collection[str], given: Mapping[str, Any]) -> dict[Any, Any]:
    """I28.1: a mixing valve the plugin runs — what its water follows, the fixed temperature,
    how the valve is driven and the drive's entity. A curve of its own starts from the slope its
    rooms give, stored at the save (``mixing_slope_default``), and a shift of 0; both are changed
    on the Boiler page, as the main curve's (I14.12, the owner's decision of 2026-12-10)."""
    fields: dict[Any, Any] = {}
    if MIXING_TARGET not in shown:
        return fields
    target = _choice(given.get(MIXING_TARGET), MixingTarget, MixingTarget.CURVE.value)
    fields[vol.Required(MIXING_TARGET, default=target)] = _select(
        MIXING_TARGET, [t.value for t in MixingTarget]
    )
    if MIXING_TEMPERATURE in shown:
        fields[_optional(MIXING_TEMPERATURE, dict(given))] = _number(
            *CIRCUIT_BOUNDS[MIXING_TEMPERATURE], 0.5, "°C"
        )
    drive = _choice(given.get(MIXING_DRIVE), MixingDrive, MixingDrive.TARGET.value)
    fields[vol.Required(MIXING_DRIVE, default=drive)] = _select(
        MIXING_DRIVE, [d.value for d in MixingDrive]
    )
    for key, domains in MIXING_ENTITY_FILTERS.items():
        if key in shown:
            fields[_optional(key, dict(given))] = _entity(dict(domains))
    if FLOOR_LIMITER in shown:
        fields[vol.Required(FLOOR_LIMITER, default=given.get(FLOOR_LIMITER) is True)] = (
            selector.BooleanSelector()
        )
    return fields


WATER_ANSWERS = tuple(choice.value for choice in WaterChoice)
# W32: the answers that say whether other automation's circuit without a mixer feeds a floor.
FLOOR_ANSWERS = ("yes", "no")


def _answer_field(
    key: str, given: Mapping[str, Any], answers: Sequence[str], texts: str
) -> dict[Any, Any]:
    """W32: a question of a circuit's water, its answer so far suggested — never one this version
    does not know, which counts as none; ``texts``: the selector's key in the translations."""
    answer = given.get(key)
    return {
        _optional(key, {key: answer if answer in answers else None}): _select(texts, list(answers))
    }


def _floor_water_fields(shown: Collection[str], given: dict[str, Any]) -> dict[Any, Any]:
    """W32: the water of the rooms marked underfloor where they share a straight circuit, with a
    fixed one's temperature, as ``shown`` (``circuit_fields``)."""
    fields: dict[Any, Any] = {}
    if FLOOR_CHOICE in shown:
        fields.update(_answer_field(FLOOR_CHOICE, given, WATER_ANSWERS, WATER_CHOICE))
    if FLOOR_TEMPERATURE in shown:
        fields[_optional(FLOOR_TEMPERATURE, given)] = _number(
            *CIRCUIT_BOUNDS[FLOOR_TEMPERATURE], 0.5, "°C"
        )
    return fields


def _water_fields(shown: Collection[str], given: Mapping[str, Any]) -> dict[Any, Any]:
    """W32: a circuit's own water — whether one run by other automation has a mixer and, without
    one, whether it feeds underfloor loops ("I don't know" is not offered: leaving the mixer
    unanswered keeps all as before), which water it gets, and the temperature of a fixed one, the
    need entered before (``needed_temperature``) suggested where it can be one. No question has a
    default: an empty one is not answered, and switches nothing on. A curve's slope is stored at
    the save (``with_own_slopes``), and changed on the Boiler page with its shift, as the main
    curve's (I14.12). R6.3: through EMS-ESP first whether a control unit of the boiler runs the
    circuit it mixes, then of every such circuit whether it feeds a floor; a floor on it is not
    offered the main curve, which is the radiators'."""
    fields: dict[Any, Any] = {}
    if HAS_MIXER in shown:
        fields.update(_answer_field(HAS_MIXER, given, tuple(HAS_MIXER_ANSWERS), HAS_MIXER))
        if UNMIXED_UNDERFLOOR in shown:
            fields.update(
                _answer_field(UNMIXED_UNDERFLOOR, given, FLOOR_ANSWERS, UNMIXED_UNDERFLOOR)
            )
    if BOILER_CONTROLS_CIRCUIT in shown:
        fields.update(
            _answer_field(
                BOILER_CONTROLS_CIRCUIT, given, tuple(YES_NO_ANSWERS), BOILER_CONTROLS_CIRCUIT
            )
        )
    if UNMIXED_UNDERFLOOR in shown and circuit_kind(given) is CircuitControl.THROUGH_BOILER:
        fields.update(_answer_field(UNMIXED_UNDERFLOOR, given, FLOOR_ANSWERS, UNMIXED_UNDERFLOOR))
    if WATER_CHOICE in shown:
        floor = second_floor(given)
        answers = [c for c in WATER_ANSWERS if not (floor and c == WaterChoice.MAIN)]
        fields.update(_answer_field(WATER_CHOICE, given, answers, WATER_CHOICE))
    if WATER_TEMPERATURE in shown:
        fields[_optional(WATER_TEMPERATURE, with_need_as_water(given))] = _number(
            *water_temperature_bounds(circuit_kind(given)), 0.5, "°C"
        )
    return fields


def _second_circuit_fields(shown: Collection[str], given: Mapping[str, Any]) -> dict[Any, Any]:
    """W32 (R6.3): the entities of a circuit the boiler mixes, and whether its pump's command
    carries its water: "yes" where not answered, the cautious one — the pump is never tried
    before the module has taken the water."""
    fields: dict[Any, Any] = {
        _optional(key, dict(given)): _entity(dict(SECOND_ENTITY_FILTERS[key]))
        for key in SECOND_ENTITIES
        if key in shown
    }
    if SECOND_PUMP_WITH_SETPOINT in shown:
        answer = given.get(SECOND_PUMP_WITH_SETPOINT)
        fields[
            vol.Required(
                SECOND_PUMP_WITH_SETPOINT, default=answer if answer in ("yes", "no") else "yes"
            )
        ] = _select(SECOND_PUMP_WITH_SETPOINT, list(YES_NO_ANSWERS))
    return fields


def with_need_as_water(circuit: Mapping[str, Any]) -> dict[str, Any]:
    """W32: ``circuit`` with the need entered before the mixer's question as its fixed water,
    where it has none yet and the need is within its bounds."""
    found = dict(circuit)
    need = _plain_number(circuit.get(NEEDED_TEMPERATURE))
    low, high = water_temperature_bounds(circuit_kind(circuit))
    if (
        mixer_answer(circuit) is not None
        and circuit.get(WATER_TEMPERATURE) is None
        and need is not None
        and low <= need <= high
    ):
        found[WATER_TEMPERATURE] = need
    return found


def excess_first(circuit: Mapping[str, Any]) -> float | None:
    """W32: the first value of a circuit's excess, K, by its kind and its mixer
    (``core.mixing.excess_first``); ``None`` for one without the field: a circuit without a
    mixer, and any but a mixing valve the plugin runs without water of its own — the excess is
    added to nothing else."""
    kind = _known(CircuitControl, circuit.get("control"))
    if kind is None:
        return None
    own = water_choice(circuit) in (WaterChoice.CURVE, WaterChoice.FIXED)
    if kind is not CircuitControl.MIXING_VALVE and not own:
        return None
    return kind_excess_first(kind, mixer_answer(circuit))


def mixer_kind(circuit: Mapping[str, Any]) -> tuple[CircuitControl, bool | None]:
    """W32: what an excess was entered for — the circuit's kind and, for one run by other
    automation, whether it has a mixer. One stored for another is never kept: a motor-driven
    mixer's 5 K must not stand before a fixed valve unasked."""
    return circuit_kind(circuit), mixer_answer(circuit)


# W32: each answer about a circuit's floor and water, with the question it goes with.
ANSWERS_OF_KIND: Mapping[str, str] = {
    UNMIXED_UNDERFLOOR: UNMIXED_UNDERFLOOR,
    HAS_MIXER: HAS_MIXER,
    WATER_CHOICE: WATER_CHOICE,
    WATER_SLOPE: WATER_CHOICE,
    WATER_SHIFT: WATER_CHOICE,
    WATER_TEMPERATURE: WATER_TEMPERATURE,
}


def without_other_kinds_answers(
    stored: Mapping[str, Any], circuit: Mapping[str, Any], shown: Collection[str]
) -> dict[str, Any]:
    """W32: ``stored`` without the answers about its floor and its water given for another kind of
    circuit, or for a mixer it no longer has, that the form of ``circuit`` — the questions
    ``shown`` — asks no more: kept, one would block control with no question left to take it
    back, or come back unseen with the kind. Of the same kind, a hidden answer stays (I8, A3)."""
    if mixer_kind(stored) == mixer_kind(circuit):
        return dict(stored)
    gone = {key for key, question in ANSWERS_OF_KIND.items() if question not in shown}
    return {key: value for key, value in stored.items() if key not in gone}


def own_slope_default(circuit: Mapping[str, Any], fed: Collection[str]) -> float:
    """W32: the slope a circuit's own curve starts from: its rooms' (``mixing_slope_default``,
    over every room it feeds, ``fed``); for a straight one said to feed underfloor loops, none of
    its rooms marked with an emitter, underfloor heating's; so too for one run by other automation
    with a floor on it, and one the boiler mixes said to feed a floor, whatever else it feeds."""
    said = circuit.get(UNMIXED_UNDERFLOOR) == "yes"
    if other_floor(circuit) or (said and second_floor(circuit)):
        return DEFAULT_SLOPE_UNDERFLOOR
    marked = any(_listed(circuit.get(key)) for key in EMITTER_LISTS)
    if circuit_kind(circuit) is CircuitControl.UNMIXED_SHARED and said and not marked:
        return DEFAULT_SLOPE_UNDERFLOOR
    return mixing_slope_default({**circuit, CIRCUIT_ZONES: list(fed)})


def follows_mixing_curve(circuit: Mapping[str, Any]) -> bool:
    """I28.1: whether a circuit's mixed water follows a curve of its own, as where not said."""
    target = _known(MixingTarget, circuit.get(MIXING_TARGET)) or MixingTarget.CURVE
    return target is MixingTarget.CURVE


def with_own_slopes(circuit: Mapping[str, Any], fed: Collection[str]) -> dict[str, Any]:
    """W32: ``circuit`` as saved, a curve of its own with the slope it starts from where none is
    stored — once, so a later change of its rooms never moves its water —: its rooms'
    (``own_slope_default``), the floor rooms' underfloor heating's; behind a mixing valve the
    plugin runs its rooms' too (I28.1), ``fed`` naming them also for the only circuit, which lists
    none (the owner, 2026-12-30). While no room of that one is known — a first setup, before VT
    hands its thermostats over — none is stored: control and the page take the radiators' until a
    save that knows them. Where the circuit's kind asks no such water, nothing is added."""
    found = dict(circuit)
    kind = circuit_kind(circuit)
    if kind is CircuitControl.MIXING_VALVE:
        if fed and follows_mixing_curve(circuit) and found.get(MIXING_SLOPE) is None:
            found[MIXING_SLOPE] = own_slope_default(circuit, fed)
        return found
    if water_choice(circuit) is WaterChoice.CURVE and found.get(WATER_SLOPE) is None:
        found[WATER_SLOPE] = own_slope_default(circuit, fed)
    if (
        kind is CircuitControl.UNMIXED_SHARED
        and water_choice(circuit, FLOOR_CHOICE) is WaterChoice.CURVE
        and found.get(FLOOR_SLOPE) is None
    ):
        found[FLOOR_SLOPE] = DEFAULT_SLOPE_UNDERFLOOR
    return found


def _has_floor(circuit: Mapping[str, Any]) -> bool:
    """A room on the circuit marked underfloor."""
    return bool(_listed(circuit.get(EMITTER_LISTS[0])))


def other_floor(circuit: Mapping[str, Any]) -> bool:
    """W32: run by other automation, with a floor on it: a room marked underfloor or, without a
    mixer, underfloor loops as the user said — those need no room in VT."""
    if circuit_kind(circuit) is not CircuitControl.SEPARATE:
        return False
    said = mixer_answer(circuit) is False and circuit.get(UNMIXED_UNDERFLOOR) == "yes"
    return said or _has_floor(circuit)


def second_floor(circuit: Mapping[str, Any]) -> bool:
    """W32 (R6.3): mixed by the boiler itself, with a floor on it: a room marked underfloor, or
    floor loops as the user said — those need no room in VT."""
    if circuit_kind(circuit) is not CircuitControl.THROUGH_BOILER:
        return False
    return circuit.get(UNMIXED_UNDERFLOOR) == "yes" or _has_floor(circuit)


def floor_without_mixer(circuit: Mapping[str, Any]) -> bool:
    """W32 (R4.4): run by other automation, said to have no mixer, with a floor on it
    (``other_floor``): the boiler's water reaches that floor as it is."""
    return mixer_answer(circuit) is False and other_floor(circuit)


def floor_unanswered(circuit: Mapping[str, Any]) -> bool:
    """W32: run by other automation, said to have no mixer, and neither a room marked underfloor
    nor an answer tells whether the boiler's water reaches a floor there: control waits for it."""
    return (
        mixer_answer(circuit) is False
        and not _has_floor(circuit)
        and circuit.get(UNMIXED_UNDERFLOOR) not in FLOOR_ANSWERS
    )


def circuit_water_error(
    options: Mapping[str, Any],
    circuit: Mapping[str, Any],
    fed: Collection[str],
    *,
    every_room: bool = False,
) -> dict[str, str]:
    """W32: what a circuit's own water still needs, on its field — so an answer in part is never
    stored: a fixed water its temperature; a circuit run by other automation, once said to have a
    mixer or none, its water — with a floor one of its own, as the main curve is the radiators'
    —, and without a mixer whether it feeds a floor, with one its highest water temperature
    (R4.4). One the boiler mixes, where the plugin sets it (R6.3): its water, whether it feeds a
    floor, and with a floor (``second_floor``) water of its own and its highest."""
    if not water_asked(options):
        return {}
    second = second_asked(options, circuit)
    shown = _own_water_fields(circuit, every_room=every_room, fed=fed, second=second)
    for temperature in OWN_TEMPERATURES.values():
        if temperature in shown and circuit.get(temperature) is None:
            return {temperature: "water_temperature_missing"}
    if second_set_here(circuit, second):
        if water_choice(circuit) is None:
            return {WATER_CHOICE: "second_water_missing"}
        floor = second_floor(circuit)
        if not floor and circuit.get(UNMIXED_UNDERFLOOR) not in FLOOR_ANSWERS:
            return {UNMIXED_UNDERFLOOR: "second_floor_answer_missing"}
        if floor and water_choice(circuit) is WaterChoice.MAIN:
            return {WATER_CHOICE: "floor_needs_own_water"}
        if floor and circuit.get("max_flow") is None:
            return {"max_flow": "max_flow_needed_for_second"}
    if mixer_answer(circuit) is None:
        return {}
    if water_choice(circuit) is None:
        return {WATER_CHOICE: "water_choice_missing"}
    if floor_unanswered(circuit):
        return {UNMIXED_UNDERFLOOR: "underfloor_answer_missing"}
    if other_floor(circuit) and water_choice(circuit) is WaterChoice.MAIN:
        return {WATER_CHOICE: "floor_needs_own_water"}
    if floor_without_mixer(circuit) and circuit.get("max_flow") is None:
        return {"max_flow": "max_flow_needed_for_underfloor"}
    return {}


def floor_water(circuit: Mapping[str, Any]) -> tuple[Any, ...] | None:
    """W32: how a circuit's floor gets water of its own — the choice that gives it, the circuit's
    kind and its mixer —; ``None`` where no room marked underfloor does, nor a floor the user said
    it feeds. Beside other rooms, or alone: the floor rooms' own choice first."""
    said = (
        circuit_kind(circuit) is CircuitControl.UNMIXED_SHARED
        and circuit.get(UNMIXED_UNDERFLOOR) == "yes"
    )
    if not (said or _has_floor(circuit) or other_floor(circuit) or second_floor(circuit)):
        return None
    own = (WaterChoice.CURVE, WaterChoice.FIXED)
    kind = circuit_kind(circuit)
    if kind is CircuitControl.MIXING_VALVE:
        return None
    if kind is CircuitControl.UNMIXED_SHARED and (floor := water_choice(circuit, FLOOR_CHOICE)):
        # Left on the main curve, the floor rooms take none of their circuit's own water.
        return (FLOOR_CHOICE, floor, *mixer_kind(circuit)) if floor in own else None
    if water_choice(circuit) in own:
        return (WATER_CHOICE, water_choice(circuit), *mixer_kind(circuit))
    return None


def floor_water_new(circuit: Mapping[str, Any], stored: Mapping[str, Any]) -> bool:
    """W32 (R4.3): ``circuit`` gives a floor water of its own that ``stored`` did not: the form
    says once what must protect the floor, and what to look at."""
    water = floor_water(circuit)
    return water is not None and water != floor_water(stored)


def _mixing_floor(circuit: Mapping[str, Any]) -> bool:
    """I28.1: a mixing valve the plugin runs with a room on it marked underfloor."""
    return circuit.get("control") == CircuitControl.MIXING_VALVE and bool(
        _listed(circuit.get(EMITTER_LISTS[0]))
    )


MAX_FLOW_ALARM = "max_flow_alarm"
MAX_FLOW_ALARM_MIN = "max_flow_alarm_min"


def circuit_form_view(circuit: Mapping[str, Any]) -> dict[str, Any]:
    """A stored circuit as its form shows it (I8.8c): its zones fed whole, and the devices it
    feeds of the others, in one list."""
    stored = circuit.get(CIRCUIT_DEVICES)
    by_zone = stored if isinstance(stored, Mapping) else {}
    view = dict(circuit)
    view[CIRCUIT_ZONES] = [z for z in _listed(circuit.get(CIRCUIT_ZONES)) if z not in by_zone]
    view[CIRCUIT_DEVICES] = [d for listed in by_zone.values() for d in _listed(listed)]
    return view


def stored_device_zones(circuits: Sequence[Any]) -> dict[str, str]:
    """Each device the circuits list, with its zone (I8.8c)."""
    found: dict[str, str] = {}
    for circuit in circuits:
        stored = circuit.get(CIRCUIT_DEVICES) if isinstance(circuit, Mapping) else None
        for zone, listed in (stored if isinstance(stored, Mapping) else {}).items():
            for device in _listed(listed):
                found[str(device)] = str(zone)
    return found


def fed_zones(answers: Mapping[str, Any], devices: Mapping[str, str]) -> list[str]:
    """The zones a circuit's answers feed (I8.8c): those picked whole, then the zones of the
    devices picked, each once."""
    fed = [str(z) for z in _listed(answers.get(CIRCUIT_ZONES))]
    for device in _listed(answers.get(CIRCUIT_DEVICES)):
        zone = devices.get(str(device))
        if zone is not None and zone not in fed:
            fed.append(zone)
    return fed


def _first_takes_the_rest(
    first: Mapping[str, Any], added: Mapping[str, Any], found_rooms: Sequence[str]
) -> dict[str, Any]:
    """I12.11: a second circuit added — the first, which took every room, lists the rooms VT
    hands over now and those its emitter lists name, but those the new one takes (whole or by
    devices): the rooms stay where they were until the user moves them."""
    taken = {str(z) for z in _listed(added.get(CIRCUIT_ZONES))}
    named = [str(z) for key in EMITTER_LISTS for z in _listed(first.get(key))]
    kept = [z for z in dict.fromkeys([*found_rooms, *named]) if z not in taken]
    result = {k: v for k, v in first.items() if k not in (CIRCUIT_ZONES, CIRCUIT_DEVICES)}
    result[CIRCUIT_ZONES] = kept
    for key in EMITTER_LISTS:
        result.pop(key, None)
        if listed := [str(z) for z in _listed(first.get(key)) if z in kept]:
            result[key] = listed
    return without_stale_floor(result, kept, every_room=False)


def reload_hint_due(hass: HomeAssistant) -> bool:
    """I12.11 (gap 18): VT has thermostats — Home Assistant's registry lists VT climates — and
    has handed none over in this Home Assistant run: at a first installation while VT runs, VT
    hands them over only once reloaded. What the setup's last step says then."""
    return not any_handed_over(hass) and vt_climates_registered(hass)


def circuit_need_warning(circuit: Mapping[str, Any]) -> dict[str, str]:
    """The user's decision of 2026-10-14: a circuit run by other automation with a water need and
    underfloor zones raises the boiler to that need at every call of those zones, while a floor
    behind a mixer needs none — the curve is enough. A warning the form shows once, by the field
    of the need: the temperature entered, else its entity."""
    if circuit.get("control") != CircuitControl.SEPARATE:
        return {}
    # W32: the need entered counts only until the mixer's question is answered.
    entered = mixer_answer(circuit) is None and circuit.get(NEEDED_TEMPERATURE) is not None
    if not entered and not circuit.get(NEEDED_ENTITY):
        return {}
    if not other_floor(circuit):  # its zones with underfloor heating, or a floor it feeds (W32)
        return {}
    return {NEEDED_TEMPERATURE if entered else NEEDED_ENTITY: NEED_ON_UNDERFLOOR}


def _need_on_floor(circuit: Mapping[str, Any]) -> tuple[Any, ...] | None:
    """The need ``circuit_need_warning`` warns of; ``None`` where it does not."""
    if not circuit_need_warning(circuit):
        return None
    return (circuit.get(NEEDED_TEMPERATURE), circuit.get(NEEDED_ENTITY), mixer_answer(circuit))


def circuit_underfloor_error(circuit: Mapping[str, Any]) -> dict[str, str]:
    """I14.1: a circuit fed straight from the boiler that feeds underfloor loops without their
    own mixer needs its highest water temperature — too hot water can damage a floor."""
    if (
        circuit.get("control") != CircuitControl.UNMIXED_SHARED
        or circuit.get("max_flow") is not None
    ):
        return {}
    if circuit.get(UNMIXED_UNDERFLOOR) != "yes":
        return {}
    return {"max_flow": "max_flow_needed_for_underfloor"}


# I22.18 (the owner, 2026-12-08): on underfloor loops without their own mixer, a highest water
# above 55 °C is asked to be confirmed, naming the risk; confirmed, it is kept, and the value
# confirmed is stored with the circuit, so a later save does not ask again. The user guide's
# §4.10 evidence the field's text names: EN 1264's 29 °C floor surface in living areas, which a
# typical floor passes above a supply of about 54 °C. The plugin's limit cuts nothing.
HOT_FLOOR_ABOVE_C = 55.0
FLOOR_SURFACE_MAX_C = 29.0
FLOOR_SUPPLY_TYPICAL_C = 54.0
MAX_FLOW_CONFIRMED = "max_flow_confirmed"
HOT_FLOOR = "max_flow_hot_floor"
# I28.1 (the literature): a floor's highest water — 55 °C for cement and calcium-sulphate
# screeds, 45 °C for mastic asphalt (DIN 18560-2, EN 1264-4); the latter is what a floor behind a
# mixing valve the plugin runs is offered, the lower and more cautious one.
SCREED_MAX_C = 55.0
MIXING_FLOOR_MAX_C = 45.0
# What a floor's water is advised not to pass in everyday use (the owner, 2026-12-27); 55 °C above
# is the safety limit of the screed and the pipes.
FLOOR_ADVISED_MAX_C = 45.0


def _feeds_unmixed_floor(circuit: Mapping[str, Any]) -> bool:
    """Fed straight from the boiler, it feeds underfloor loops without their own mixer: the
    user said so, or a room on it is marked underfloor — the more cautious reading, as
    ``Installation.unmixed_underfloor`` takes it. I28.1: a mixing valve the plugin runs with a
    room on it marked underfloor too — the plugin sets that floor's water up to its maximum —, and
    so a circuit the boiler mixes (W32), by such a room or as the user said (``second_floor``).
    And one run by other automation said to have no mixer, with such a room or such loops as the
    user said (``floor_without_mixer``)."""
    if circuit.get("control") == CircuitControl.MIXING_VALVE:
        return bool(_listed(circuit.get(EMITTER_LISTS[0])))
    if second_floor(circuit) or floor_without_mixer(circuit):
        return True
    if circuit.get("control") != CircuitControl.UNMIXED_SHARED:
        return False
    return circuit.get(UNMIXED_UNDERFLOOR) == "yes" or bool(_listed(circuit.get(EMITTER_LISTS[0])))


def hot_floor(circuit: Mapping[str, Any]) -> bool:
    """I22.18: an unmixed floor's highest water above ``HOT_FLOOR_ABOVE_C``."""
    maximum = _plain_number(circuit.get("max_flow"))
    return maximum is not None and maximum > HOT_FLOOR_ABOVE_C and _feeds_unmixed_floor(circuit)


def with_hot_floor_confirmed(
    circuit: Mapping[str, Any], stored: Mapping[str, Any]
) -> dict[str, Any]:
    """``circuit`` as saved, with the confirmation ``stored`` holds where it is for this very
    maximum on a floor that still needs one; else without: a new value is asked again."""
    found = {key: value for key, value in circuit.items() if key != MAX_FLOW_CONFIRMED}
    confirmed = _plain_number(stored.get(MAX_FLOW_CONFIRMED))
    if hot_floor(found) and confirmed is not None and confirmed == found["max_flow"]:
        found[MAX_FLOW_CONFIRMED] = confirmed
    return found


def hot_floor_to_confirm(circuit: Mapping[str, Any]) -> bool:
    """An unmixed floor's highest water above 55 °C that has not been confirmed."""
    return hot_floor(circuit) and _plain_number(circuit.get(MAX_FLOW_CONFIRMED)) != _plain_number(
        circuit.get("max_flow")
    )


# A circuit's curve keeps its slope once stored, whatever its rooms become (``with_own_slopes``,
# ``mixing_slope_default``): underfloor heating usually needs about 0.3 to 0.6 (the user guide,
# §4.4), and a floor on a steeper one is told of (the owner, 2026-12-30). The slope stays the
# user's: nothing changes it here. The slope kept is stored with the circuit, as the hot floor's
# highest water is, so a later save asks again only of another one.
FLOOR_SLOPE_USUAL_MAX = 0.6
FLOOR_SLOPE_KEPT = "floor_slope_kept"
FLOOR_SLOPE_CONFIRMED = "floor_slope_confirmed"


def steep_floor_slope(
    options: Mapping[str, Any], circuit: Mapping[str, Any], fed: Collection[str]
) -> float | None:
    """The slope of ``circuit``'s curve of its own — behind a mixing valve the plugin runs, or its
    own water (W32) — where it is steeper than underfloor heating usually needs and the rooms it
    feeds (``fed``) would start it from underfloor heating's (``own_slope_default``); ``None``
    elsewhere, and where the Boiler page sets no curve (``water_asked``)."""
    if circuit_kind(circuit) is CircuitControl.MIXING_VALVE:
        key, own = MIXING_SLOPE, follows_mixing_curve(circuit)
    else:
        key, own = WATER_SLOPE, water_choice(circuit) is WaterChoice.CURVE
    slope = _plain_number(circuit.get(key))
    if not own or slope is None or not water_asked(options):
        return None
    steep = slope > FLOOR_SLOPE_USUAL_MAX  # never of a stored NaN, which no answer would settle
    floor = own_slope_default(circuit, fed) == DEFAULT_SLOPE_UNDERFLOOR
    return slope if steep and floor else None


# What a circuit's form warns of, not refuses: the same answers given again are saved. The settings
# page offers to keep them (``settings_ws.WARNINGS``).
CIRCUIT_WARNINGS = (NEED_ON_UNDERFLOOR, FLOOR_OWN_WATER, HOT_FLOOR, FLOOR_SLOPE_KEPT)


def circuit_warnings(
    options: Mapping[str, Any],
    circuit: Mapping[str, Any],
    stored: Mapping[str, Any],
    shown: Collection[str],
    steep_slope: float | None = None,
) -> tuple[dict[str, str], dict[str, Any]]:
    """Every warning ``circuit`` calls for, all at once, so that one confirmation keeps the
    answers (the owner, 2026-12-26): each by the field it is about — the form's top where
    ``shown`` has not got it —, and what each was given for, warned of again only once that
    changes: a need on a floor (only where ``shown`` has the need) for that need, a floor's own
    water (W32, R4.3) for that water, a hot floor (I22.18) for its highest water, a floor's
    slope too steep (``steep_slope``: ``steep_floor_slope``, given only by the form that asks the
    rooms) for that slope, unless ``stored`` holds it confirmed."""
    errors = circuit_need_warning(circuit)
    if not errors.keys() <= set(shown) or _need_on_floor(circuit) == _need_on_floor(stored):
        errors = {}  # no question of this form, or kept before and nothing of it changed
    if water_asked(options) and floor_water_new(circuit, stored):
        water = floor_water(circuit) or (WATER_CHOICE,)
        errors[str(water[0])] = FLOOR_OWN_WATER
    if hot_floor_to_confirm(circuit):
        errors["max_flow"] = HOT_FLOOR
    if steep_slope is not None and steep_slope != stored.get(FLOOR_SLOPE_CONFIRMED):
        errors[EMITTER_LISTS[0] if _has_floor(circuit) else UNMIXED_UNDERFLOOR] = FLOOR_SLOPE_KEPT
    given = {
        NEED_ON_UNDERFLOOR: _need_on_floor(circuit),
        FLOOR_OWN_WATER: floor_water(circuit),
        HOT_FLOOR: circuit.get("max_flow"),
        FLOOR_SLOPE_KEPT: steep_slope,
    }
    about = {code: given[code] for code in errors.values()}
    return {key if key in shown else "base": code for key, code in errors.items()}, about


def warnings_new(about: Mapping[str, Any], told: Mapping[str, Any]) -> bool:
    """Whether a warning has not been given yet for these very answers (``circuit_warnings``)."""
    return any(code not in told or told[code] != what for code, what in about.items())


def hot_floor_placeholders(system: str) -> dict[str, str]:
    """The degrees the highest water's texts name (I14.13), in Home Assistant's unit — I28.1: the
    screeds' limits too."""
    return {
        "hot_floor": _degrees(HOT_FLOOR_ABOVE_C, system),
        "floor_surface": _degrees(FLOOR_SURFACE_MAX_C, system),
        "floor_supply": _degrees(FLOOR_SUPPLY_TYPICAL_C, system),
        "screed_max": _degrees(SCREED_MAX_C, system),
        "asphalt_max": _degrees(MIXING_FLOOR_MAX_C, system),
    }


def circuit_alarm_error(circuit: Mapping[str, Any]) -> dict[str, str]:
    """The too-hot alarm must lie above the circuit's maximum (decision 10). The circuit's form
    does not show the alarm — "Faults and safety" does (I15.4) —: the maximum's field says it."""
    maximum, alarm = circuit.get("max_flow"), circuit.get(MAX_FLOW_ALARM)
    if maximum is None or alarm is None or alarm > maximum:
        return {}
    return {"max_flow": "max_flow_alarm_not_above_max"}


# I8 (decision F3): a circuit run by other automation's request — on while it asks — and the
# water it needs, a temperature.
_REQUEST_FILTER = {"domain": ["binary_sensor", "input_boolean", "switch"]}
# W61 (R8): the entity that says whether such a circuit's own way for the water is open.
_OWN_WAY_FILTER = {"domain": ["binary_sensor", "switch", "input_boolean", "valve"]}
_NEEDED_FILTER = {"domain": ["sensor", "number", "input_number"]}
# I28.1: a mixing valve's drive — A a controller that takes a target, B a valve that takes a
# position.
MIXING_ENTITY_FILTERS: Mapping[str, Mapping[str, Any]] = {
    MIXING_TARGET_ENTITY: {"domain": list(TARGET_DOMAINS)},
    MIXING_VALVE_ENTITY: {"domain": list(VALVE_DOMAINS)},
}
# W32 (R6.3): the entities of a circuit the boiler mixes — the kinds control takes.
SECOND_ENTITY_FILTERS: Mapping[str, Mapping[str, Any]] = {
    SECOND_SETPOINT: {"domain": list(SECOND_SETPOINT_DOMAINS)},
    SECOND_SWITCH: {"domain": list(SECOND_SWITCH_DOMAINS)},
    SECOND_PRESENT: {"domain": list(SECOND_STATE_DOMAINS)},
    SECOND_ACTIVE: {"domain": list(SECOND_STATE_DOMAINS)},
    SECOND_READ_BACK: {"domain": ["sensor", *SECOND_SETPOINT_DOMAINS]},
}
# The circuit form's entity fields and what each takes (checked again on submit, P-79).
_CIRCUIT_ENTITY_FIELDS: Mapping[str, EntityFilter] = {
    "flow_entity": _TEMPERATURE,
    RETURN_ENTITY: _TEMPERATURE,  # I30
    REQUEST_ENTITY: _REQUEST_FILTER,
    OWN_WAY_ENTITY: _OWN_WAY_FILTER,
    NEEDED_ENTITY: _NEEDED_FILTER,
    **MIXING_ENTITY_FILTERS,
    **SECOND_ENTITY_FILTERS,
}


def _second_entities(options: Mapping[str, Any], circuit: Mapping[str, Any]) -> tuple[str, ...]:
    """W32: the fields of the entities a circuit names as one the boiler mixes; none for a
    circuit of another kind, which may keep them, unused. What it is read through counts over
    ESPHome alone: on another connection nothing reads it (``control_config.second_blockers``)."""
    if circuit_kind(circuit) is not CircuitControl.THROUGH_BOILER:
        return ()
    if second_asked(options, circuit) is SecondDevice.ESPHOME:
        return SECOND_ENTITIES
    return (SECOND_SETPOINT, SECOND_SWITCH)


def circuit_return_error(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    circuit: Mapping[str, Any],
    others: Sequence[Any],
) -> dict[str, str]:
    """I30: a circuit's own flow or return sensor mixed up — one of the boiler's signals as its
    flow (left empty, a straight circuit's is the boiler's; a mixing valve the plugin runs has its
    own check), as its return the circuit's own flow sensor, a boiler signal, another circuit's
    sensor or entity, a room. Nothing refused without one."""
    signals = {str(e) for e in _stored_signals(options).values() if e}
    flow = circuit.get("flow_entity")
    if flow and flow in signals and circuit.get("control") != CircuitControl.MIXING_VALVE:
        return {"flow_entity": "circuit_flow_is_boiler"}
    picked = circuit.get(RETURN_ENTITY)
    if not picked:
        return {}
    if picked == circuit.get("flow_entity"):
        return {RETURN_ENTITY: "circuit_return_is_flow"}
    if picked in signals:
        return {RETURN_ENTITY: "circuit_return_is_boiler"}
    taken: set[str] = set()
    for other in others:
        if not isinstance(other, Mapping):
            continue
        for field in (
            "flow_entity",
            RETURN_ENTITY,
            REQUEST_ENTITY,
            OWN_WAY_ENTITY,
            NEEDED_ENTITY,
            *MIXING_DRIVE_ENTITIES.values(),
            *_second_entities(options, other),
        ):
            if other.get(field):
                taken.add(str(other[field]))
        taken |= {str(z) for z in _listed(other.get(CIRCUIT_ZONES))}
    taken |= {str(z) for z in _listed(circuit.get(CIRCUIT_ZONES))}
    own = (*MIXING_DRIVE_ENTITIES.values(), *_second_entities(options, circuit))
    taken |= {str(circuit[k]) for k in own if circuit.get(k)}
    taken |= set(rooms(hass))
    if picked in taken:
        return {RETURN_ENTITY: "circuit_return_twice"}
    return {}


def circuit_mixing_error(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    circuit: Mapping[str, Any],
    others: Sequence[Any],
) -> dict[str, str]:
    """I28.1: what a mixing valve the plugin runs needs, and what it refuses mixed up — its
    highest water temperature (the valve is never driven above it), its mixed water's sensor, the
    fixed temperature where its water is fixed, its drive's entity; the sensor or the drive one
    entity, the sensor the boiler's own flow, either one any other circuit's, a boiler signal or
    a room; a target entity that cannot take the circuit's water, a valve that cannot take a
    position from 0 to 100 %. ``others``: the other circuits as stored."""
    if circuit.get("control") != CircuitControl.MIXING_VALVE:
        return {}
    drive = _known(MixingDrive, circuit.get(MIXING_DRIVE)) or MixingDrive.TARGET
    key = MIXING_DRIVE_ENTITIES[drive]
    sensor, entity, maximum = circuit.get("flow_entity"), circuit.get(key), circuit.get("max_flow")
    if maximum is None:
        return {"max_flow": "max_flow_needed_for_mixing"}
    if not sensor:
        return {"flow_entity": "mixing_sensor_needed"}
    if circuit.get(MIXING_TARGET) == MixingTarget.FIXED and circuit.get(MIXING_TEMPERATURE) is None:
        return {MIXING_TEMPERATURE: "mixing_temperature_missing"}
    if not entity:
        return {key: "mixing_entity_needed"}
    signals = _stored_signals(options)
    if sensor == signals.get(Signal.FLOW.value):
        return {"flow_entity": "mixing_sensor_is_boiler_flow"}
    taken = {str(e) for e in signals.values() if e}
    for other in others:
        if not isinstance(other, Mapping):
            continue
        for field in (
            "flow_entity",
            REQUEST_ENTITY,
            OWN_WAY_ENTITY,
            NEEDED_ENTITY,
            *MIXING_DRIVE_ENTITIES.values(),
            *_second_entities(options, other),
        ):
            if other.get(field):
                taken.add(str(other[field]))
        taken |= {str(z) for z in _listed(other.get(CIRCUIT_ZONES))}
    taken |= {str(z) for z in _listed(circuit.get(CIRCUIT_ZONES))}
    taken |= set(rooms(hass))
    for field, picked in (("flow_entity", sensor), (key, entity)):
        if picked in taken or sensor == entity:
            return {field: "mixing_entity_twice"}
    if drive is MixingDrive.TARGET and target_cannot_take(hass, str(entity), float(maximum)):
        return {key: "mixing_target_cannot_take"}
    if drive is MixingDrive.POSITION and valve_cannot_take(hass, str(entity)):
        return {key: "mixing_valve_cannot_take"}
    return {}


def circuit_second_error(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    circuit: Mapping[str, Any],
    others: Sequence[Any],
) -> dict[str, str]:
    """W32 (R6.3): what a circuit the boiler mixes needs where the plugin sets it, and what it
    refuses mixed up — every entity its device is set and read through; none picked twice (a
    setpoint may read itself back), none another circuit's, a boiler signal, one control writes or
    reads, or a room; a setpoint that cannot take the circuit's water. Its water is
    ``circuit_water_error``'s. ``others``: the other circuits as stored."""
    device = second_asked(options, circuit)
    if device is None or not second_set_here(circuit, device):
        return {}
    keys = [key for key in SECOND_FIELDS[device] if key in SECOND_ENTITIES]
    for key in keys:
        if not circuit.get(key) and key != SECOND_OPTIONAL:
            return {key: "second_entity_needed"}
    taken = {str(e) for e in _stored_signals(options).values() if e}
    control = _mapping(options.get(CONTROL))
    # A relay is stored for another connection: never in force beside a writable entity.
    names = [key for key in CONTROL_ENTITY_KEYS if key != RELAY_ENTITY]
    taken |= {str(control[key]) for key in names if control.get(key)}
    for other in others:
        if not isinstance(other, Mapping):
            continue
        for field in (
            *_CIRCUIT_READS,
            *MIXING_DRIVE_ENTITIES.values(),
            *_second_entities(options, other),
        ):
            if other.get(field):
                taken.add(str(other[field]))
        taken |= {str(z) for z in _listed(other.get(CIRCUIT_ZONES))}
    taken |= {str(z) for z in _listed(circuit.get(CIRCUIT_ZONES))}
    taken |= {str(circuit[key]) for key in ("flow_entity", RETURN_ENTITY) if circuit.get(key)}
    taken |= set(rooms(hass))
    for key in keys:
        picked = circuit.get(key)
        if not picked or (key == SECOND_READ_BACK and picked == circuit[SECOND_SETPOINT]):
            continue
        if picked in taken:
            return {key: "second_entity_twice"}
        taken.add(str(picked))
    maximum = _plain_number(circuit.get("max_flow"))
    highest = FlowLimits().hard_max if maximum is None else maximum
    if target_cannot_take(hass, str(circuit[SECOND_SETPOINT]), highest):
        return {SECOND_SETPOINT: "mixing_target_cannot_take"}
    return {}


# What a circuit of any kind is read by.
_CIRCUIT_READS = ("flow_entity", RETURN_ENTITY, REQUEST_ENTITY, OWN_WAY_ENTITY, NEEDED_ENTITY)


def circuit_reads_second_error(
    options: Mapping[str, Any],
    circuit: Mapping[str, Any],
    others: Sequence[Any],
    shown: Collection[str],
) -> dict[str, str]:
    """W32 (R6.3), the other order: a circuit read through an entity another circuit, one the
    boiler mixes, is set or read back through (``circuit_second_error``) — only where the plugin
    sets that one with it, and only in a field the form shows. Control would refuse to run with it
    (``second_circuit_entities``). The return sensor's check is ``circuit_return_error``."""
    taken: set[str] = set()
    for other in others:
        if not isinstance(other, Mapping):
            continue
        device = second_asked(options, other)
        if device is None or not second_set_here(other, device):
            continue
        keys = [key for key in SECOND_FIELDS[device] if key in SECOND_ENTITIES]
        taken |= {str(other[key]) for key in keys if other.get(key)}
    for field in _CIRCUIT_READS:
        if field != RETURN_ENTITY and field in shown and circuit.get(field) in taken:
            return {field: "second_entity_twice"}
    return {}


# I8 (decisions F2, F4): what a circuit lists — among several, the rooms it feeds, an area as a
# shortcut filled in at the save — and of its rooms those with underfloor heating and with
# convectors; the only circuit takes every room (I12.11).
AREA = "area"
EMITTER_LISTS = tuple(CIRCUIT_EMITTERS)


# --- control ----------------------------------------------------------------------------------

NO_CONTROL = "none"
_RELAY_ENTITY = {"domain": list(RELAY_DOMAINS)}  # a switch, or a boiler thermostat entity
_SETPOINT_ENTITY = {"domain": ["number", "input_number"]}
_ON_OFF_ENTITY = {"domain": ["switch", "input_boolean"]}
_THERMOSTAT_SETPOINT_ENTITY = {"domain": ["sensor", "number"], "device_class": "temperature"}
_RESTART_ENTITY = {"domain": "sensor"}
# The one alarm whose reaction the user may choose (decision 7, Y1): a write the boiler ignores,
# offered only where a thermostat or the boiler's own control takes over, at both levels. The
# others are the allow-list's to decide: an internal error, the lost link, another controller,
# the monitor failing and heating off ignored from the start always hand back; every other alarm
# informs.
REACTION_ALARMS = ("write_ignored",)
# Control fields only the advanced level shows — the ramp and the interval on the Boiler page
# (I14.12); at the simple level they keep their defaults.
CONTROL_ADVANCED_KEYS = (
    "ramp_k_per_min",
    "decision_interval_min",
    "off_setpoint",
    "alarm_reactions",
)
# I14.11: the curve as boiler makers set it, at both levels.
CURVE_KEYS = ("slope", "shift")
# I14.12 (the owner's decisions 1 and 8; notes 12 and 18): the numbers that tune control — the
# curve's slope and shift, the ramp and the decision interval — are changed on the Boiler page,
# never in a settings form. The page's save opens this flow at its own step (``PAGE_STEP``, off
# the menu: ``PAGE_START`` is the data it starts the flow with), so the checks and the save are
# the settings' own (I10.4). The ramp and the interval stay the advanced level's, as they were in
# "Control behaviour"; each keeps its cautious default until the page changes it. They stay
# stored where they were, in the control section: no migration.
PAGE_STEP = "page"
PAGE_START = {"source": "boiler_page"}
# I19.7: the options stored since the window opened differ from those it opened with — a rename
# the plugin followed, a repair, the page's save or another window's — so its save, which stores
# its copy whole, would undo them: it stops and saves nothing. Control switched in it is the one
# thing still applied where it was off (I11.1: off is never refused nor lost), or where the save
# had switched it already: told apart.
CHANGED_MEANWHILE = "changed_meanwhile"
CHANGED_MEANWHILE_SWITCHED = "changed_meanwhile_switched"
PACE_KEYS = ("ramp_k_per_min", "decision_interval_min")
PAGE_KEYS = (*CURVE_KEYS, *PACE_KEYS)
# I28.9 (the owner's decision of 2026-12-10): a mixing circuit's own curve, set on the page as the
# main curve's — its fields named by the circuit (``page_circuit_field``).
# W32: any circuit's own curve too, and its floor rooms' (``page_circuit_curves``).
PAGE_CIRCUIT_KEYS = (
    MIXING_SLOPE, MIXING_SHIFT, WATER_SLOPE, WATER_SHIFT, FLOOR_SLOPE, FLOOR_SHIFT,
)  # fmt: skip
OWN_ROOM_CONTROLLER = "own_room_controller"
HAND_BACK_TIMEOUT = "hand_back_timeout_min"
# What an absent hand-back answer means: the form fills in this default (an entry saved before
# the answer existed has none). What a hand-back goes through and what judges it
# (``fixed_keys``) and the writable-entity step's answers (``TARGET_KEYS``) are listed once, in
# the control options.
_HAND_BACK_DEFAULTS = {
    "hand_back_entity_write_type": WriteType.UNKNOWN.value,
    "relay_rest_state": RELAY_DEFAULTS["relay_rest_state"],
    "write_type": WriteType.UNKNOWN.value,
    "ch_write_type": WriteType.UNKNOWN.value,
    "hard_min": CONTROL_DEFAULTS["hard_min"],
    HAND_BACK_TIMEOUT: HAND_BACK_TIMEOUT_DEFAULT_MIN,
}
HAND_BACK_PENDING = "hand_back_pending"


THERMOSTAT_KIND = "thermostat_kind"


def _thermostat_kind_field(control: Mapping[str, Any]) -> vol.Optional:
    """Decision 1: what is wired to the gateway's thermostat terminals — no default: a gateway
    topology needs an answer; one this version cannot read is offered to be answered again."""
    kind = parse_thermostat_kind(control.get(THERMOSTAT_KIND))
    return vol.Optional(
        THERMOSTAT_KIND,
        description={"suggested_value": kind.value} if kind is not None else None,
    )


# The write paths each boiler class may take (R1): the setpoint paths for a flow-setpoint
# boiler, the relay for an on/off boiler; the other classes are monitored only.
_PATHS_BY_CLASS: Mapping[str, tuple[str, ...]] = {
    BoilerClass.FLOW_SETPOINT.value: (
        WritePath.ENTITY.value,
        WritePath.OPENTHERM_GW.value,
        WritePath.OTGW_MQTT.value,
    ),
    BoilerClass.ON_OFF.value: (WritePath.RELAY.value,),
}


def wants_control(options: Mapping[str, Any]) -> bool:
    """Full control or on/off chosen on the second panel: the setup goes through the control
    steps (I6, decision 11). The control switch starts off all the same."""
    mode = _known(ControlMode, _stored_boiler(options).get(CONTROL_MODE))
    return mode in (ControlMode.FULL, ControlMode.ON_OFF)


def control_mode_off(options: Mapping[str, Any]) -> bool:
    """Monitoring only chosen on the mode panel (decision 6)."""
    mode = _known(ControlMode, _stored_boiler(options).get(CONTROL_MODE))
    return mode is ControlMode.MONITOR


def paths_for_class(options: Mapping[str, Any]) -> list[str]:
    """The write paths the form offers for the boiler class: "no control" and those that suit
    it — for an entry made before the connection question (I8, decision B7)."""
    connection = stored_connection(options)
    if connection is not None:
        path = connection_write_path(connection)  # I6, decision 2; T4: from its device file
        return [NO_CONTROL] if path is None else [NO_CONTROL, path.value]
    boiler_class = _stored_boiler(options).get("class")
    return [NO_CONTROL, *_PATHS_BY_CLASS.get(str(boiler_class), ())]


def stored_heat_source(options: Mapping[str, Any]) -> HeatSource | None:
    """The heat source the first panel stored; ``None`` for an entry made before it — every field
    shown, as before (I6, decision 7)."""
    return _known(HeatSource, _stored_boiler(options).get(HEAT_SOURCE))


# What one heat source lacks (I6, decision 7): an electric boiler has no flue gas; an oil boiler
# no gas meter.
_SIGNALS_NOT_FOR = {HeatSource.ELECTRIC: ("flue_gas",), HeatSource.OIL: ("gas_meter",)}
# Gas per hour at minimum and maximum power: a gas boiler's, or one whose fuel is not said.
_GAS_RATES = ("gas_at_min_power", "gas_at_max_power")
# The flue-gas limits: they judge a condensing boiler only (the alarm is off for any other).
FLUE_GAS_LIMITS = ("flue_gas_warning", "flue_gas_alarm")


def relay_reads_boiler(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> bool:
    """The relay's answer to "Do you also read the boiler through another integration?": as
    given in the form, as stored, else Yes where a boiler signal beyond the relay's is mapped."""
    if answers is not None and RELAY_READS in answers:
        return answers[RELAY_READS] is True
    stored = _stored_boiler(options).get(RELAY_READS)
    if isinstance(stored, bool):
        return stored
    return any(key not in RELAY_SIGNALS for key in _stored_signals(options))


def signal_shown(
    options: Mapping[str, Any],
    key: str,
    simple: bool,
    answers: Mapping[str, Any] | None = None,
) -> bool:
    """Whether a panel shows a signal: by the level, by the heat source, and for a relay read
    through nothing else, only what it can read (I8, decision D4). ``panel_signals`` asks the
    hot-water ones only where the boiler heats hot water (I14.20) and the gas meter with gas use
    (I14.7). ``answers``: the form's answers so far."""
    source = stored_heat_source(options)
    if source is not None and key in _SIGNALS_NOT_FOR.get(source, ()):
        return False
    if (
        stored_connection(options) == Connection.RELAY
        and not relay_reads_boiler(options, answers)
        and key not in RELAY_SIGNALS
    ):
        return False
    if key in WIRED_THERMOSTAT_SIGNALS and not thermostat_possible(options):
        return False  # I14.6 (N5): the gateway's terminals hold nothing
    if key == BOILER_POWER and stored_connection(options) not in (None, Connection.RELAY):
        return False  # I14.6 (N5): proof of heat for a relay-driven boiler only
    if key in READ_BACK_SIGNALS and read_backs_asked(options):
        return True  # control checks its writes against them, at any level (I8.5b)
    if key == CH_ENABLED:
        return False  # control's read-back only: a value kept where it is not asked (A3)
    return simple or options.get(LEVEL) == LEVEL_ADVANCED


def pump_signal_offered(options: Mapping[str, Any]) -> bool:
    """O10: whether the settings can offer "Pump running" at the advanced level — not for a relay
    that reads nothing else, which only sees its own signals; the page's no-pump note names the
    field only where this holds."""
    return signal_shown({**options, LEVEL: LEVEL_ADVANCED}, "pump_running", False)


def heats_hot_water(options: Mapping[str, Any]) -> bool:
    """I14.20: whether the boiler may heat hot water — unless its type says it does not; an entry
    whose type is not known keeps the hot-water fields."""
    kind = _known(BoilerType, _stored_boiler(options).get(BOILER_TYPE))
    return kind is None or kind.heats_hot_water


# The user's own hot-water controls the forms ask (I14.20): the setpoint's entity and hot
# water's on/off. I22.4: the "heat now" script or button went with the built-in run.
USER_HOT_WATER_CONTROLS = (DHW_SETPOINT_CONTROL, DHW_ENABLE_CONTROL)


def hot_water_control_error(
    hass: HomeAssistant, options: Mapping[str, Any], user_input: Mapping[str, Any]
) -> dict[str, str]:
    """I14.20: a hot-water control must not be an entity control writes or reads — the page
    would change a value the plugin sets —, nor one of VT's: hot water has no VT thermostat,
    and a room's climate would be set to the hot water's temperature (the owner, 2026-11-30)."""
    control = _mapping(options.get(CONTROL))
    targets = {str(control[key]) for key in CONTROL_ENTITY_KEYS if control.get(key)}
    for key in USER_HOT_WATER_CONTROLS:
        picked = user_input.get(key)
        if not picked:
            continue
        if str(picked) in targets:
            return {key: "dhw_control_used_by_control"}
        if vt_entity(hass, str(picked)):
            return {key: "dhw_control_of_vt"}
    return {}


def control_entity_hot_water_error(
    options: Mapping[str, Any], user_input: Mapping[str, Any], fields: Collection[str]
) -> dict[str, str]:
    """I19.2: the other order of ``hot_water_control_error`` — an entity control writes or
    reads, answered in ``fields``, is none of the user's hot-water controls the options hold:
    control would write heating water into hot water's setpoint, or switch hot water off. The
    same error, on the field. Only where the boiler heats hot water: for a type without it the
    panel is hidden, and its stored controls are used by nothing (``hot_water_controls_in_use``)."""
    if not heats_hot_water(options):
        return {}
    stored = _stored_signals(options)
    controls = {str(stored[key]) for key in USER_HOT_WATER_CONTROLS if stored.get(key)}
    for key in fields:
        picked = user_input.get(key)
        if picked and str(picked) in controls:
            return {key: "dhw_control_used_by_control"}
    return {}


# I19.6: the target each read-back, by its signal, may read back itself — the setpoint entity
# shows what it holds, the heating switch its own state (both unverified, S-09).
READ_BACK_TARGETS: Mapping[str, str] = MappingProxyType(
    {"ch_setpoint": "setpoint_entity", CH_ENABLED: "ch_entity"}
)


def read_back_role_error(
    options: Mapping[str, Any], user_input: Mapping[str, Any], panel: str
) -> dict[str, str]:
    """I19.6: with control reading its writes back, the read-backs Heating holds are no entity
    the options name in another role — a circuit's flow, request or need entity, a room's
    device, the weather, another entity of control's, VT's helper or thresholds: control would
    judge its writes, and a hand-back's release, by that entity's value. The options with the
    panel's answers are judged as control judges them (``read_backs_in_another_role``); the
    error stands on the read-back's field, which Heating shows wherever control reads it
    (``panel_shows``). Another signal is ``shared_signal_error``'s; options that cannot be read
    are the other checks' to name."""
    if panel != SIGNAL_PANEL["ch_setpoint"]:
        return {}
    candidate = copy.deepcopy(dict(options))
    apply_panel(candidate, panel, user_input)
    if not read_backs_asked(candidate):
        return {}
    try:
        config = EntryConfig.from_options(candidate, strict_control=False)
    except AttributeError, KeyError, TypeError, ValueError:
        return {}
    found = read_backs_in_another_role(
        config.control, config.signals, config.shared_signals, config.entities_beside_control
    )
    if not found:
        return {}
    signal = {key: signal for signal, key in READ_BACK_SIGNALS.items()}[found[0]]
    return {signal: READ_BACK_IN_ANOTHER_ROLE}


def read_back_used_error(
    options: Mapping[str, Any], user_input: Mapping[str, Any], fields: Collection[str]
) -> dict[str, str]:
    """I19.6, the other order: with control reading its writes back, an entity answered in
    ``fields`` — a circuit's, its rooms' devices, an entity control writes, the interface's, VT's
    helper or thresholds — is none of the read-backs the options hold (Heating's, or the control
    section's own, a hand edit), unless it is that read-back's own target. The same error, on
    the field."""
    if not read_backs_asked(options):
        return {}
    control = _mapping(options.get(CONTROL))
    signals = _stored_signals(options)
    for key in fields:
        picked = user_input.get(key)
        values = picked if isinstance(picked, list) else [picked]
        for signal, read_back in READ_BACK_SIGNALS.items():
            if key == READ_BACK_TARGETS[signal]:
                continue
            stored = {
                str(entity) for entity in (control.get(read_back), signals.get(signal)) if entity
            }
            if any(value and str(value) in stored for value in values):
                return {key: READ_BACK_IN_ANOTHER_ROLE}
    return {}


# I14.6: a thermostat wired to the boiler or its interface — its setpoint and room temperature.
WIRED_THERMOSTAT_SIGNALS = ("room_setpoint", "room_temperature")
BOILER_POWER = "boiler_power"


def thermostat_possible(options: Mapping[str, Any]) -> bool:
    """I14.6 (N5): whether a thermostat may be wired to the boiler or its interface — not where
    the gateway's answers say its terminals hold nothing: stand-alone, or nothing on them."""
    control = _mapping(options.get(CONTROL))
    return (
        control.get("topology") != Topology.GATEWAY_STANDALONE.value
        and control.get(THERMOSTAT_KIND) != ThermostatKind.NONE.value
    )


def read_backs_asked(options: Mapping[str, Any]) -> bool:
    """Whether the signals step asks control's read-backs (I8.5b): with control wanted on a
    path that reads its writes back — the connection's, or for an entry made before the
    question, its control section's."""
    if not control_wanted(options):
        return False
    if stored_connection(options) is not None:
        return connection_path(options) in READ_BACK_PATHS
    return _mapping(options.get(CONTROL)).get("write_path") in READ_BACK_PATHS


def setpoint_read_back(options: Mapping[str, Any]) -> str | None:
    """The setpoint read-back control is judged with: the control section's own (a hand edit),
    else the "CH setpoint" signal (I8.5b)."""
    found = _given(_mapping(options.get(CONTROL)), "confirmed_entity")
    found = found or _given(_stored_signals(options), "ch_setpoint")
    return None if found is None else str(found)


def gas_rates_shown(options: Mapping[str, Any], answers: Mapping[str, Any] | None = None) -> bool:
    """A gas boiler's, or one whose fuel is not said (I6), with gas use switched on (I14.7); with
    the modulation they scale, and without a gas meter, which measures the gas then (I8,
    decision E1). ``answers``: the boiler step's so far — its switch and meter."""
    given = answers or {}
    meter = (
        given[GAS_METER_KEY]
        if GAS_METER_KEY in given
        else _stored_signals(options).get(GAS_METER_KEY)
    )
    return (
        stored_heat_source(options) not in (HeatSource.ELECTRIC, HeatSource.OIL)
        and gas_use_on(options, answers)
        and "modulation" in _stored_signals(options)
        and not meter
    )


def gas_offered(options: Mapping[str, Any]) -> bool:
    """I14.7 (N6): "Gas use estimates" is asked at the advanced level where its meter can apply
    — every boiler but an oil one, as the gas meter was offered before (an electric boiler's is
    an energy meter); the gas rates stay a gas boiler's (``gas_rates_shown``)."""
    return _advanced(options) and stored_heat_source(options) is not HeatSource.OIL


def gas_use_on(options: Mapping[str, Any], answers: Mapping[str, Any] | None = None) -> bool:
    """I14.7: gas use switched on — as the boiler step answers it, else as stored (an entry from
    before the switch: on with a gas meter or a gas rate)."""
    if answers is not None and GAS_USE in answers:
        return answers[GAS_USE] is True
    return stored_gas_use(options)


def gas_error(options: Mapping[str, Any], user_input: Mapping[str, Any]) -> dict[str, str]:
    """I14.7: the gas meter, asked with gas use, must not be an entity another signal reads —
    one entity feeds one signal (X5.2)."""
    meter = user_input.get(GAS_METER_KEY)
    if user_input.get(GAS_USE) is not True or not meter:
        return {}
    others = {v for k, v in _stored_signals(options).items() if k != GAS_METER_KEY}
    return {GAS_METER_KEY: "gas_meter_in_another_role"} if meter in others else {}


def flue_gas_limits_shown(
    options: Mapping[str, Any], answers: Mapping[str, Any] | None = None
) -> bool:
    """A condensing boiler's, or one never declared otherwise (as before), with a flue-gas
    sensor mapped — the limits judge it (I7, decision 4). ``answers``: "Faults and safety"'s so
    far."""
    condensing = _stored_boiler(options).get("condensing") is not False
    return condensing and _mapped_now(options, "flue_gas", FAULTS, answers)


def stored_connection(options: Mapping[str, Any]) -> str | None:
    """How the boiler is connected, as the first panel stored it: a route's id, whether or not a
    checked device file gives it (T10) — one none gives monitors only; ``None`` for an entry
    made before the question, or a value no route can have (the save names it)."""
    raw = _stored_boiler(options).get(CONNECTION)
    return str(raw) if is_route_id(raw) else None


def control_schema(options: dict[str, Any]) -> vol.Schema:
    """The first control step: the write path, only for an entry made before the connection
    question — the connection decides it otherwise (I8, decision B7), and the step asks nothing:
    the interface's questions are an item of their own (D2), the read-backs boiler signals
    (D3)."""
    control = _mapping(options.get(CONTROL))
    fields: dict[Any, Any] = {}
    if connection_path(options) is None:
        paths = paths_for_class(options)
        stored = control.get("write_path", NO_CONTROL)
        # A stored path the class no longer suits is not offered: the user chooses again.
        default = stored if stored in paths else vol.UNDEFINED
        fields[vol.Required("write_path", default=default)] = _select("write_path", paths)
    return vol.Schema(fields)


def control_with_inputs(options: Mapping[str, Any]) -> Any:
    """The control section as control runs it: the connection's MQTT topics (I8.4b) and the
    signals' read-backs (I8.5b) in it, where it has none of its own."""
    return with_boiler_inputs(options.get(CONTROL), options.get(BOILER), options.get(SIGNALS))


def connection_path(options: Mapping[str, Any]) -> str | None:
    """The write path the stored connection decides (I6, decision 2), no longer asked (I8,
    decision B7), as its device file says (T4); ``None`` for an entry made before the question —
    which still picks it —, a connection that writes nothing, or one no checked file gives."""
    connection = stored_connection(options)
    path = connection_write_path(connection) if connection is not None else None
    return None if path is None else path.value


def _entity_form(options: Mapping[str, Any]) -> ConnectionForm:
    """What the writable entity's form starts from where nothing is stored (I6, decision 2): the
    stored connection's device file (T5) — ESPHome holds both write types and has no own control
    to return to; EMS-ESP's setpoint lapses within about a minute. Nothing known for an entry
    made before the connection question, or a connection no checked file gives: the user
    declares it."""
    connection = stored_connection(options)
    form = None if connection is None else connection_form(connection)
    return ConnectionForm() if form is None else form


def _hand_back_default(form: ConnectionForm) -> Any:
    return vol.UNDEFINED if form.hand_back is None else form.hand_back.value


def _hand_back_timeout_default(form: ConnectionForm) -> float:
    """The timeout method's device timeout the form suggests (decision 5 of 0.2.3): the device
    file's, in whole minutes as the form asks, rounded down — a release missed is then told
    rather too early than too late, as with the code's default; else that default."""
    timeout = form.hand_back_timeout_s
    if timeout is None:
        return HAND_BACK_TIMEOUT_DEFAULT_MIN
    return float(math.floor(timeout / 60))


# The hand-back method's own fields (I8, decision H1): shown once the method is picked.
_HAND_BACK_FIELDS: Mapping[str, tuple[str, ...]] = {
    HandBack.VALUE: ("hand_back_value", "hand_back_value_effect"),
    HandBack.SWITCH: ("hand_back_entity", "hand_back_entity_write_type"),
    HandBack.TIMEOUT: (HAND_BACK_TIMEOUT,),
}


def fixed_write_types(options: Mapping[str, Any]) -> dict[str, str]:
    """The write types the connection fixes (I8, decision H1), as its device file says (T5):
    ESPHome holds the setpoint and the heating switch, EMS-ESP's setpoint lapses. Not asked; the
    device's type wins over a value stored earlier — one kept from another connection —, as
    control runs with it."""
    fixed = connection_fixed_write_types(stored_connection(options))
    return {key: value.value for key, value in fixed.items()}


def entity_form_fields(options: Mapping[str, Any], answers: Mapping[str, Any]) -> set[str]:
    """The writable entity's form (I8, decisions A3, H1): a write type only where the connection
    does not fix it — the heating switch's with a heating switch picked —, the hand-back
    method's own fields once it is picked; the rest always, the ticks where they apply."""
    given = {**_mapping(options.get(CONTROL)), **answers}
    fixed = fixed_write_types(options)
    shown = {"setpoint_entity", "ch_entity", "hand_back"}
    if "write_type" not in fixed:
        shown.add("write_type")
    if given.get("ch_entity") and "ch_write_type" not in fixed:
        shown.add("ch_write_type")
    method = given.get("hand_back", _hand_back_default(_entity_form(options)))
    shown |= set(_HAND_BACK_FIELDS.get(str(method), ()))
    return shown


def control_entity_schema(
    options: dict[str, Any], answers: Mapping[str, Any] | None = None
) -> vol.Schema:
    """The writable entity's form: the fields ``entity_form_fields`` shows for the answers so
    far (A2), each with its stored value, else the connection's default (its device file's,
    T5); and each tick the file names."""
    control = options.get(CONTROL, {})
    given = {**control, **(answers or {})}
    shown = entity_form_fields(options, answers or {})
    form = _entity_form(options)
    write_type, ch_write_type = form.write_type.value, form.ch_write_type.value
    every: dict[Any, Any] = {
        vol.Required(
            "setpoint_entity", default=given.get("setpoint_entity", vol.UNDEFINED)
        ): _entity(_SETPOINT_ENTITY),
        vol.Required("write_type", default=given.get("write_type", write_type)): _select(
            "write_type", [t.value for t in WriteType]
        ),
        _optional("ch_entity", given): _entity(_ON_OFF_ENTITY),
        vol.Required("ch_write_type", default=given.get("ch_write_type", ch_write_type)): (
            _select("write_type", [t.value for t in WriteType])
        ),
        vol.Required("hand_back", default=given.get("hand_back", _hand_back_default(form))): (
            _select("hand_back", [h.value for h in HandBack])
        ),
        _optional("hand_back_value", given): _number(*CONTROL_BOUNDS["hand_back_value"], 0.5, "°C"),
        _optional("hand_back_value_effect", given): _select(
            "hand_back_value_effect", [e.value for e in ValueEffect]
        ),
        _optional("hand_back_entity", given): _entity(_ON_OFF_ENTITY),
        vol.Required(
            "hand_back_entity_write_type",
            default=given.get("hand_back_entity_write_type", WriteType.UNKNOWN.value),
        ): _select("write_type", [t.value for t in WriteType]),
        # The timeout method's device timeout (decision 5 of 0.2.3), with its cautious default.
        vol.Optional(
            HAND_BACK_TIMEOUT,
            description={
                "suggested_value": given.get(HAND_BACK_TIMEOUT, _hand_back_timeout_default(form))
            },
        ): _number(*HAND_BACK_TIMEOUT_MIN, 1, "min"),
    }
    fields = {marker: field for marker, field in every.items() if str(marker) in shown}
    if _offers_own_room_controller(control):
        # Next to the hand-back fields, at the simple level; off by default (answers F, M).
        fields[
            vol.Required(OWN_ROOM_CONTROLLER, default=given.get(OWN_ROOM_CONTROLLER) is True)
        ] = selector.BooleanSelector()
    for tick in form.must_confirm:
        # Decision 3 (ESPHome's safe start): never pre-filled, as the relay's separate-contact
        # tick (answer G).
        fields[vol.Required(tick, default=given.get(tick) is True)] = selector.BooleanSelector()
    return vol.Schema(fields)


def _offers_own_room_controller(control: Mapping[str, Any]) -> bool:
    """The tick "the boiler has its own room controller" is offered on the entity path with
    the virtual topology — not with a gateway (answer M) — and on the relay step."""
    try:
        path = WritePath(str(control.get("write_path")))
    except ValueError:
        return False
    if path is WritePath.RELAY:
        return True
    try:
        topology = Topology(str(control.get("topology")))
    except ValueError:
        return False
    return own_room_controller_offered(path, topology)


_VT_HELPER_ENTITY = {"domain": VT_HELPER_DOMAIN}


def vt_helper_field(control: Mapping[str, Any]) -> dict[Any, Any]:
    """I12: the helper VT's central boiler switches — VT's decision whether the boiler heats — at
    every level and on every path. No default: the user picks the ``input_boolean`` they created
    and pointed VT's central boiler commands at."""
    stored = control.get(VT_HELPER)
    return {vol.Required(VT_HELPER, default=stored or vol.UNDEFINED): _entity(_VT_HELPER_ENTITY)}


# I14.12 (N30): VT's central boiler's two thresholds — the count of active heating devices and
# their total power that start the boiler — as VT's own ``number`` entities, picked here for the
# Boiler page, which shows them and lets an administrator change them through Home Assistant's
# ``number.set_value``. The plugin reads their states for the analyses and the advice only — the
# zones that cannot call the boiler by themselves (I16.3) —, never for control.
VT_THRESHOLD_FIELDS = {VT_DEVICE_THRESHOLD: "devices", VT_POWER_THRESHOLD: "power"}
# The "Link with Versatile Thermostat" item's entities: VT's helper and its two thresholds.
BEHAVIOUR_ENTITY_FIELDS = (VT_HELPER, *VT_THRESHOLD_KEYS)
_VT_NUMBER = {"domain": "number", "integration": VT_DOMAIN}


def vt_threshold_fields(
    control: Mapping[str, Any], suggested: Mapping[str, str] | None = None
) -> dict[Any, Any]:
    """I14.12: VT's two thresholds, optional, at every level and on every path: each the entity
    stored, else the one Home Assistant's registry holds for it (``suggested``, by
    ``VT_THRESHOLD_FIELDS``' names) — the user confirms or changes it; empty where there is
    none."""
    fields: dict[Any, Any] = {}
    for key, name in VT_THRESHOLD_FIELDS.items():
        value = control.get(key) or (suggested or {}).get(name)
        fields[_optional(key, {key: value or None})] = _entity(_VT_NUMBER)
    return fields


def picked_vt_thresholds(options: Mapping[str, Any]) -> dict[str, str | None] | None:
    """VT's two threshold entities the settings name, by ``VT_THRESHOLD_FIELDS``' names;
    ``None`` where the settings do not ask them ("Control behaviour" not shown: no control) —
    for the Boiler page's tile (I14.12) and the zones that cannot call the boiler alone
    (I16.3)."""
    if not section_shown(options, "control_behaviour"):
        return None
    stored = _mapping(options.get(CONTROL))
    return {name: stored.get(key) or None for key, name in VT_THRESHOLD_FIELDS.items()}


def vt_threshold_errors(hass: HomeAssistant, user_input: Mapping[str, Any]) -> dict[str, str]:
    """I14.12, checked again on submit (P-79): each picked threshold one of VT's ``number``
    entities, as the form offers them."""
    return entity_errors(hass, user_input, dict.fromkeys(VT_THRESHOLD_FIELDS, _VT_NUMBER))


def vt_helper_error(hass: HomeAssistant, entity: object) -> str | None:
    """I12, in the form: the helper is an ``input_boolean`` that exists. The error key, or
    ``None``."""
    if not vt_helper_valid(entity):
        return "vt_helper_not_input_boolean"
    if hass.states.get(str(entity)) is None:
        return "vt_helper_missing"
    return None


def lowest_water_default(options: Mapping[str, Any]) -> Any:
    """The lowest water temperature the "Heating curve" item offers (the owner's decision of
    2026-11-30): the one stored, where it stands for the boiler's technology; else the
    technology's default — none for a standard boiler, or one not said to condense: its
    manual's value is entered on purpose. A stored value is never lowered: a low-temperature
    boiler's below 40 °C, kept from a condensing answer, is offered as 40 °C."""
    rule = lowest_water_rule(options)
    control = _mapping(options.get(CONTROL))
    stored = control.get("hard_min")
    if stored not in (None, "") and rule.confirmed(control.get(HARD_MIN_FOR)):
        return stored
    default = rule.default
    if default is None:
        return vol.UNDEFINED
    if isinstance(stored, int | float) and not isinstance(stored, bool):
        return max(float(stored), default)
    return default


def fall_applies(options: Mapping[str, Any]) -> bool:
    """W55: whether the fall's own rate is asked — where control reads it
    (``water_fall_applies``). Told without the control section's values: a wrong one stored leaves
    control out, and only this field can mend it."""
    if not section_shown(options, "control_curve"):
        return False
    try:
        installation = EntryConfig.from_options(options, strict_control=False).installation
    except AttributeError, ConfigError, KeyError, TypeError, ValueError:
        return False  # the save's own check names options that cannot be read
    second = second_device(stored_connection(options), _known(WritePath, control_path(options)))
    return water_fall_applies(installation, second)


def _usable_fall(control: Mapping[str, Any]) -> float | None:
    """The stored rate where control can use it; a wrong one is offered empty, to be entered
    again or left as the ramp's."""
    stored = _plain_number(control.get(FALL_RATE))
    low, high = CONTROL_BOUNDS[FALL_RATE]
    return stored if stored is not None and low <= stored <= high else None


def control_curve_schema(options: dict[str, Any]) -> vol.Schema:
    """The "Boiler water temperature" item (I8, decision H2; so named by W55): the lowest water
    temperature — its default by the boiler's technology (``lowest_water_default``) —, the
    setpoint's fall after a warmer circuit where it applies (W55, ``fall_applies``), and the
    comfort correction and its limit together; all at both levels. The curve's slope and shift are
    the Boiler page's (I14.12, ``page_schema``); no room temperature, bend or fallback setpoint is
    asked (I14.11, the owner's notes 14, 16, 17). I22 (the owner's decision of 2026-12-08): the
    comfort correction is not offered in this version — neither it nor its limit is asked, and the
    step's description says so."""
    control = options.get(CONTROL, {})

    def default(key: str) -> Any:
        return control.get(key, CONTROL_DEFAULTS[key])

    fields: dict[Any, Any] = {
        vol.Required("hard_min", default=lowest_water_default(options)): _number(
            *CONTROL_BOUNDS["hard_min"], 0.5, "°C"
        ),
        # I8 (decision F2): the highest water temperature is the circuit's.
    }
    if fall_applies(options):
        fields[_optional(FALL_RATE, {FALL_RATE: _usable_fall(control)})] = _number(
            *CONTROL_BOUNDS[FALL_RATE], 0.1, "K/min"
        )
    if comfort_correction_offered():
        # G11 B, I8 (H2): with its limit, in one place at both levels.
        fields |= {
            vol.Required("comfort_correction", default=default("comfort_correction")): (
                selector.BooleanSelector()
            ),
            vol.Required(
                "comfort_correction_max_k", default=default("comfort_correction_max_k")
            ): _number(*CONTROL_BOUNDS["comfort_correction_max_k"], 0.5, "K"),
        }
    return vol.Schema(fields)


def page_circuit_field(circuit_id: str, key: str) -> str:
    """I28.9: the page's form's field for a circuit's slope or shift (``PAGE_CIRCUIT_KEYS``),
    by the circuit's internal ID: ``mixing_slope.circuit_2``."""
    return f"{key}.{circuit_id}"


def page_circuits(options: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """I28.9 (the owner's decision of 2026-12-10, I14.12): the circuits whose curve the Boiler
    page sets — behind a mixing valve the plugin runs, on a curve of their own — in the
    settings' order; one without an ID, or stored in another shape, is left out."""
    circuits = options.get(CIRCUITS)
    if not isinstance(circuits, list):
        return []
    return [
        circuit
        for circuit in circuits
        if isinstance(circuit, Mapping)
        and circuit.get("id") not in (None, "")
        and _known(CircuitControl, circuit.get("control")) is CircuitControl.MIXING_VALVE
        and (_known(MixingTarget, circuit.get(MIXING_TARGET)) or MixingTarget.CURVE)
        is MixingTarget.CURVE
    ]


def own_curve_keys(circuit: Mapping[str, Any]) -> list[tuple[str, str]]:
    """W32: the slope and the shift of each curve of its own a circuit runs on, of every kind but
    a mixing valve the plugin runs (``page_circuits``): the circuit's, then its floor rooms'.
    One without a slope is not complete — the settings' form completes it, never the page."""
    kind = circuit_kind(circuit)
    if kind is CircuitControl.MIXING_VALVE:
        return []
    found: list[tuple[str, str]] = []
    answered = kind is not CircuitControl.SEPARATE or mixer_answer(circuit) is not None
    if answered and water_choice(circuit) is WaterChoice.CURVE:
        found.append((WATER_SLOPE, WATER_SHIFT))
    rooms = [str(z) for z in _listed(circuit.get(CIRCUIT_ZONES))]
    if (
        kind is CircuitControl.UNMIXED_SHARED
        and water_choice(circuit, FLOOR_CHOICE) is WaterChoice.CURVE
        # The only circuit lists no room: its floor rooms are among every other (I12.11).
        and (floor_among_others(circuit, rooms) if rooms else _has_floor(circuit))
    ):
        found.append((FLOOR_SLOPE, FLOOR_SHIFT))
    return [keys for keys in found if _plain_number(circuit.get(keys[0])) is not None]


def page_circuit_curves(options: Mapping[str, Any]) -> dict[str, tuple[Any, Any]]:
    """The slope and the shift of each circuit's own curve the Boiler page sets, as stored, by
    the slope's field of the page's form — in the settings' order: behind a mixing valve the
    plugin runs (I28.9), its slope its rooms' default where none is stored, as control uses it;
    and of any other circuit or its floor rooms (W32)."""
    mixing = {str(circuit["id"]) for circuit in page_circuits(options)}
    circuits = options.get(CIRCUITS)
    found: dict[str, tuple[Any, Any]] = {}
    for circuit in circuits if isinstance(circuits, list) else ():
        if not isinstance(circuit, Mapping) or circuit.get("id") in (None, ""):
            continue
        circuit_id = str(circuit["id"])
        keys = own_curve_keys(circuit)
        if circuit_kind(circuit) is CircuitControl.MIXING_VALVE and circuit_id in mixing:
            keys = [(MIXING_SLOPE, MIXING_SHIFT)]
        for slope_key, shift_key in keys:
            slope = circuit.get(slope_key)
            if slope in (None, ""):
                slope = mixing_slope_default(circuit)
            found[page_circuit_field(circuit_id, slope_key)] = (slope, circuit.get(shift_key))
    return found


def _shift_field(slope_field: str) -> str:
    """The page's form's field of the shift beside a circuit's slope: ``water_shift.main``."""
    key, circuit_id = slope_field.split(".", 1)
    return page_circuit_field(circuit_id, f"{key.removesuffix('slope')}shift")


def page_fields(options: Mapping[str, Any]) -> list[str]:
    """I14.12: what the Boiler page may change, where control sets the water (the "Heating
    curve" item shown): the curve's slope and shift at both levels, and each circuit's curve of
    its own (I28.9, W32); at the advanced level also the ramp and the decision interval, as
    "Control behaviour" asked them. Nothing on the relay path, with monitoring only, or before a
    write path is known."""
    if not section_shown(options, "control_curve"):
        return []
    circuits = [
        field for slope in page_circuit_curves(options) for field in (slope, _shift_field(slope))
    ]
    return [*CURVE_KEYS, *circuits, *(PACE_KEYS if _advanced(options) else ())]


def page_schema(options: Mapping[str, Any]) -> vol.Schema:
    """I14.12: the page's own form, which no menu shows — each number it may change with the
    settings' bounds and steps, filled from the options. The slope stored is suggested — every
    save stores one, the default where none was set (``with_default_curve``) —, so a save that
    leaves it alone keeps it."""
    control = _mapping(options.get(CONTROL))
    curve = _mapping(control.get("curve"))
    shown = page_fields(options)
    fields: dict[Any, Any] = {}
    if "slope" in shown:
        fields[_optional("slope", dict(curve))] = _number(*CURVE_BOUNDS["slope"], 0.05)
        fields[vol.Required("shift", default=curve.get("shift", CURVE_DEFAULTS["shift"]))] = (
            _number(*CURVE_BOUNDS["shift"], 0.5, "K")
        )
    curves = page_circuit_curves(options) if "slope" in shown else {}
    for field, (slope, shift) in curves.items():
        # I28.9: as its form bounded them; its slope stored at the save, else its rooms' default
        # — what control uses —, its shift 0 until changed.
        fields[vol.Required(field, default=slope)] = _number(*CIRCUIT_BOUNDS[MIXING_SLOPE], 0.05)
        fields[vol.Required(_shift_field(field), default=0.0 if shift in (None, "") else shift)] = (
            _number(*CIRCUIT_BOUNDS[MIXING_SHIFT], 0.5, "K")
        )
    if "ramp_k_per_min" in shown:
        for key, step, unit in (
            ("ramp_k_per_min", 0.1, "K/min"),
            ("decision_interval_min", 1, "min"),
        ):
            default = control.get(key, CONTROL_DEFAULTS[key])
            fields[vol.Required(key, default=default)] = _number(*CONTROL_BOUNDS[key], step, unit)
    return vol.Schema(fields)


def apply_page(options: dict[str, Any], user_input: Mapping[str, Any]) -> None:
    """I14.12: the page's answers — each field its form showed, as answered: the curve's in its
    section, the ramp and the interval in the control section, where the settings kept them, and
    a circuit's own curve's slope and shift in that circuit (I28.9, W32). A slope behind a mixing
    valve not stored yet stays so while its curve is left as shown, to start from the circuit's
    rooms once they are known (``with_own_slopes``); a changed shift was set to go with the slope
    shown, so both are stored then."""
    shown = {str(marker) for marker in page_schema(options).schema}
    curves = page_circuit_curves(options)
    control = dict(_mapping(options.get(CONTROL)))
    if "slope" in shown:
        control["curve"] = {
            key: user_input[key] for key in CURVE_KEYS if user_input.get(key) not in (None, "")
        }
    _set_or_drop(control, dict(user_input), tuple(key for key in PACE_KEYS if key in shown))
    options[CONTROL] = control
    circuits = options.get(CIRCUITS)
    if not isinstance(circuits, list):
        return
    stored: list[Any] = []
    for circuit in circuits:
        if isinstance(circuit, Mapping):
            circuit_id = str(circuit.get("id"))
            fields = {key: page_circuit_field(circuit_id, key) for key in PAGE_CIRCUIT_KEYS}
            answered = {
                key: user_input[field]
                for key, field in fields.items()
                if field in shown and user_input.get(field) not in (None, "")
            }
            if circuit.get(MIXING_SLOPE) in (None, "") and MIXING_SLOPE in answered:
                slope, shift = curves[fields[MIXING_SLOPE]]
                as_shown = (slope, 0.0 if shift in (None, "") else shift)
                if (answered[MIXING_SLOPE], answered.get(MIXING_SHIFT)) == as_shown:
                    del answered[MIXING_SLOPE]
            circuit = {**circuit, **answered} if answered else circuit
        stored.append(circuit)
    options[CIRCUITS] = stored


def stored_curve(options: Mapping[str, Any]) -> HeatingCurve | None:
    """The curve the options' slope and shift set (I14.11); ``None`` before a slope is entered,
    or where the stored values make no curve — the save's own check names that."""
    curve = _mapping(_mapping(options.get(CONTROL)).get("curve"))
    slope = curve.get("slope")
    if slope in (None, ""):
        return None
    try:
        return curve_of(float(slope), float(curve.get("shift", CURVE_DEFAULTS["shift"])))
    except TypeError, ValueError:
        return None


# --- the relay path (X8) ------------------------------------------------------------------------

RELAY_ENTITY = "relay_entity"
RELAY_TIMER_MIN = "relay_off_timer_min"
HEATS_ABOVE = "boiler_heats_above_w"
RELAY_STEP_KEYS = (*RELAY_KEYS, OWN_ROOM_CONTROLLER)


def relay_form_fields(options: Mapping[str, Any], answers: Mapping[str, Any]) -> set[str]:
    """The relay's form (I8, decisions A3, H1): the timer's length only with a declared timer;
    the repeat interval only where something is repeated — without state reports, or with a
    timer that may lapse; "boiler heats above" at the advanced level with the boiler's power
    mapped; the rest always."""
    given = {**_mapping(options.get(CONTROL)), **answers}
    timer = given.get("relay_off_timer", RELAY_DEFAULTS["relay_off_timer"])
    reports = given.get("relay_reports_state", RELAY_DEFAULTS["relay_reports_state"])
    shown = {
        RELAY_ENTITY, "relay_is_separate_contact", "relay_reports_state", "relay_power_on_state",
        "relay_off_timer", "relay_rest_state", OWN_ROOM_CONTROLLER,
    }  # fmt: skip
    if timer == RelayTimer.MINUTES:
        shown.add(RELAY_TIMER_MIN)
    if reports != RelayReports.YES or timer != RelayTimer.NONE:
        shown.add("relay_repeat_s")
    if _advanced(options) and Signal.BOILER_POWER.value in _stored_signals(options):
        shown.add(HEATS_ABOVE)
    return shown


def control_relay_schema(
    options: dict[str, Any], answers: Mapping[str, Any] | None = None
) -> vol.Schema:
    """The relay and its own settings (R3) — the user's declaration, each with its cautious
    default — and the tick "the boiler has its own room controller" (answer M); the fields
    ``relay_form_fields`` shows for the answers so far (A2). The separate-contact tick is never
    pre-filled (answer G)."""
    control = {**options.get(CONTROL, {}), **(answers or {})}
    shown = relay_form_fields(options, answers or {})

    def choice(key: str, kind: type[StrEnum]) -> Any:
        return _choice(control.get(key), kind, RELAY_DEFAULTS[key])

    relay = control.get(RELAY_ENTITY)
    repeat = control.get("relay_repeat_s")
    fields: dict[Any, Any] = {
        vol.Required(RELAY_ENTITY, default=relay or vol.UNDEFINED): _entity(_RELAY_ENTITY),
        vol.Required(
            "relay_is_separate_contact", default=control.get("relay_is_separate_contact") is True
        ): selector.BooleanSelector(),
        vol.Required(
            "relay_reports_state", default=choice("relay_reports_state", RelayReports)
        ): _select("relay_reports_state", [r.value for r in RelayReports]),
        vol.Required(
            "relay_power_on_state", default=choice("relay_power_on_state", RelayPowerOn)
        ): _select("relay_power_on_state", [p.value for p in RelayPowerOn]),
        vol.Required("relay_off_timer", default=choice("relay_off_timer", RelayTimer)): _select(
            "relay_off_timer", [t.value for t in RelayTimer]
        ),
        # 10 to 120 min (K4.2); the box takes less, so the step answers it with its own
        # translated error rather than Home Assistant's untranslated range check.
        _optional(RELAY_TIMER_MIN, control): _number(1, 120, 1, "min"),
        _optional("relay_repeat_s", {"relay_repeat_s": repeat}): _number(10, 300, 10, "s"),
        vol.Required("relay_rest_state", default=choice("relay_rest_state", RelayRest)): _select(
            "relay_rest_state", [r.value for r in RelayRest]
        ),
        vol.Required(
            OWN_ROOM_CONTROLLER, default=control.get(OWN_ROOM_CONTROLLER) is True
        ): selector.BooleanSelector(),
        _optional(HEATS_ABOVE, control): _number(10, 10000, 10, "W"),
    }
    return vol.Schema({m: f for m, f in fields.items() if str(m) in shown})


def relay_entity_error(
    hass: HomeAssistant, options: Mapping[str, Any], entity: object
) -> str | None:
    """R2, in the form: the relay is a switch, or a boiler thermostat entity that can be set to
    both heat and off — never a helper; one no VT thermostat drives for a room; no entity of the
    boiler's gateway integration or of VT; none the options already use in another role. The
    error key, or ``None``."""
    if not isinstance(entity, str) or "." not in entity:
        return "entity_not_suitable"
    if entity.split(".", 1)[0] not in RELAY_DOMAINS:
        return "relay_domain_not_supported"
    if relay_used_by_zone(hass, entity):
        return "relay_used_by_zone"
    # VT's own entities are refused by the registry before any state is read (I12.13).
    if relay_of_boiler_interface(hass, entity):
        return "relay_of_boiler_interface"
    modes = relay_hvac_modes(hass.states.get(entity))
    if entity.startswith("climate.") and modes is not None and not {"heat", "off"} <= modes:
        return "relay_climate_modes"
    if through_cloud(hass, entity):
        return "write_through_cloud"
    from .config import named_entities

    fields = named_entities(options).get(entity, ())
    if any(field != f"{CONTROL}.{RELAY_ENTITY}" for field in fields):
        return "relay_in_another_role"
    return None


def apply_control_relay(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The relay step's answers: each field shown as answered, a hidden one as stored (I8,
    decision A3); a timer's length only with a declared length."""
    control = dict(options.get(CONTROL, {}))
    shown = relay_form_fields(options, user_input)
    _set_or_drop(control, user_input, tuple(key for key in RELAY_STEP_KEYS if key in shown))
    if control.get("relay_off_timer") != RelayTimer.MINUTES:
        control.pop(RELAY_TIMER_MIN, None)
    options[CONTROL] = control


def control_behaviour_schema(
    options: Mapping[str, Any], suggested: Mapping[str, str] | None = None
) -> vol.Schema:
    """The "Link with Versatile Thermostat" item (I8, decision H3; I15.4, the owner's decision
    5): the helper VT's central boiler switches, at every level and on every path (I12), with
    VT's two thresholds the Boiler page shows (I14.12, ``vt_threshold_fields``; ``suggested``:
    the entities Home Assistant's registry holds). The "off" setpoint is the control mode's now
    (``mode_schema``); the ramp and the decision interval are the Boiler page's (I14.12)."""
    control = _mapping(options.get(CONTROL))
    return vol.Schema({**vt_helper_field(control), **vt_threshold_fields(control, suggested)})


def reaction_alarms(options: Mapping[str, Any]) -> tuple[str, ...]:
    """The alarms whose reaction the form offers (decision 7): an ignored write, only where a
    hand-back returns the boiler to a thermostat or its own control — never stand-alone, with an
    undeclared effect, or on the relay path."""
    control = options.get(CONTROL)
    return REACTION_ALARMS if write_ignored_offered(control) else ()


def control_alarms_schema(options: dict[str, Any]) -> vol.Schema:
    """The alarm step: the reaction to an ignored write where it is offered, at both levels —
    a reaction stored earlier is never hidden (Y1)."""
    control = options.get(CONTROL, {})
    reactions = control.get("alarm_reactions", {})
    choices = [r.value for r in AlarmReaction]
    return vol.Schema(
        {
            vol.Required(alarm, default=reactions.get(alarm, AlarmReaction.INFO.value)): _select(
                "alarm_reaction", choices
            )
            for alarm in reaction_alarms(options)
        }
    )


def alarm_step_offered(options: Mapping[str, Any]) -> bool:
    """Whether the alarm step has anything to ask."""
    return bool(reaction_alarms(options))


def confirm_blocking_schema() -> vol.Schema:
    """Saving an edit that keeps control from running: off by default, nothing saved."""
    return vol.Schema({vol.Required("save_anyway", default=False): selector.BooleanSelector()})


CONTROL_STEP_KEYS = ("write_path",)
# Where a problem the first control step finds is fixed, when it asks nothing (I8.5b).
_CONTROL_PROBLEM_STEPS = {
    "confirmed_entity_missing": HEATING,
    "thermostat_setpoint_same_as_read_back": HEATING,
    "interface_not_answered": INTERFACE,
}


# What the relay path does not read (X8): it has no topology, no thermostat terminals and no
# setpoint read-back; a restart indicator of the relay's device stays a trace of an outage.
_NOT_FOR_RELAY = (
    "topology",
    THERMOSTAT_KIND,
    "confirmed_entity",
    "ch_confirmed_entity",
    "thermostat_setpoint_entity",
)


def apply_control(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The first control step: the write path; "none" removes control but
    keeps the "Boiler interface" answers, which are the interface's (I8, decision D2). The relay
    path keeps no topology, thermostat answers or read-backs: it reads none of them."""
    control = dict(_mapping(options.get(CONTROL)))
    if user_input["write_path"] == NO_CONTROL:
        kept = {k: v for k, v in control.items() if k in INTERFACE_CONTROL_KEYS}
        if kept:
            options[CONTROL] = kept
        else:
            options.pop(CONTROL, None)
        return
    if control.get("write_path") != user_input["write_path"]:
        for key in TARGET_KEYS:
            control.pop(key, None)
    _set_or_drop(control, user_input, CONTROL_STEP_KEYS)
    if user_input["write_path"] == WritePath.RELAY:
        for key in _NOT_FOR_RELAY:
            control.pop(key, None)
    options[CONTROL] = control


def _gateway_topology(raw: object) -> bool:
    try:
        return Topology(str(raw)) in GATEWAY_TOPOLOGIES
    except ValueError:
        return False


def apply_control_details(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The writable-entity step's answers: each field shown as answered, a hidden one as
    stored (I8, decision A3) — but a write type the connection fixes, its value over any stored
    (another connection's); the device's timeout only with the timeout method."""
    control = dict(options.get(CONTROL, {}))
    shown = {str(marker) for marker in control_entity_schema(options, user_input).schema}
    _set_or_drop(control, user_input, tuple(k for k in TARGET_KEYS if k in shown))
    control |= fixed_write_types(options)
    if control.get("hand_back") != HandBack.TIMEOUT:
        control.pop(HAND_BACK_TIMEOUT, None)
    for tick in (OWN_ROOM_CONTROLLER, *CONFIRMATION_BLOCKERS):
        if tick not in shown:
            control.pop(tick, None)  # a declaration only where it is asked (answers F, M)
    options[CONTROL] = control


def highest_water_of(options: Mapping[str, Any]) -> float:
    """The highest water temperature control writes (I8, decision F2), as control caps it (the
    user's answer of 2026-10-12): the lowest of the circuits fed straight from the boiler, each
    the default where empty, the default where there is none; one the control section still
    holds (a hand edit) first, as the parser takes it."""
    stored = _plain_number(_mapping(options.get(CONTROL)).get("hard_max"))
    if stored is not None:
        return stored
    default = float(CONTROL_DEFAULTS["hard_max"])
    return min(
        (default if own is None else own for own in _straight_maxima(options)), default=default
    )


def _straight_maxima(options: Mapping[str, Any]) -> list[float | None]:
    """Each circuit fed straight from the boiler's highest water temperature as entered, ``None``
    where none is (I8.8: only these cap the boiler's water)."""
    circuits = options.get(CIRCUITS)
    return [
        _plain_number(c.get("max_flow"))
        for c in (circuits if isinstance(circuits, list) else [])
        if isinstance(c, Mapping)
        and c.get("control", CircuitControl.UNMIXED_SHARED.value)
        == CircuitControl.UNMIXED_SHARED.value
    ]


def _plain_number(value: object) -> float | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return None


def water_limits(options: Mapping[str, Any], system: str = "°C") -> dict[str, str]:
    """The curve step's (decision 10 of I6): the boiler's maximum and the circuits', which cap
    the water — the lower applies (I8, decision F2: a circuit's is its highest water
    temperature, its default where none; I8.8: the lowest entered of those fed straight from
    the boiler); "—" where one is not entered."""
    params = options.get(PARAMETERS)
    boiler = params.get("max_ch_setpoint") if isinstance(params, Mapping) else None
    entered = [own for own in _straight_maxima(options) if own is not None]
    circuit = min(entered, default=None)
    return {"boiler_max": _degrees(boiler, system), "circuit_max": _degrees(circuit, system)}


def lowest_water_text(options: Mapping[str, Any], system: str) -> str:
    """W32: the "Lowest water temperature" in force, for the texts that send the user to it: the
    one stored, else the boiler technology's default, else the condensing one, which control takes
    where there is none (``control_config.parse_control``)."""
    stored = _mapping(options.get(CONTROL)).get("hard_min")
    if stored is not None:
        return _degrees(stored, system)
    default = lowest_water_rule(options).default
    return _degrees(LOWEST_WATER_CONDENSING if default is None else default, system)


def _degrees(value: object, system: str) -> str:
    """A stored temperature as the form shows it, in Home Assistant's unit ``system`` (I14.13);
    anything but a number (none stored, a hand edit) as "—"."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return "—"
    return format_temperature(float(value), system)


def apply_control_curve(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The "Boiler water temperature" item's answers: the lowest water temperature, the fall's own
    rate (W55) and the comfort correction. The curve's own slope and shift stay as stored — the
    Boiler page's (I14.12). What the form did not show stays as stored: the fall's rate where it
    does not apply, the comfort correction not offered (I22)."""
    control = dict(options.get(CONTROL, {}))
    keys = ("hard_min", *(COMFORT_CORRECTION_KEYS if comfort_correction_offered() else ()))
    if fall_applies(options):
        keys = (*keys, FALL_RATE)
    _set_or_drop(control, user_input, keys)
    # The owner's decision of 2026-11-30: the technology the lowest was entered for, so a
    # low-temperature or standard boiler runs only on a value entered for it.
    technology = lowest_water_rule(options).technology
    if technology is None or "hard_min" not in control:
        control.pop(HARD_MIN_FOR, None)
    else:
        control[HARD_MIN_FOR] = technology.value
    options[CONTROL] = control


def apply_control_behaviour(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The behaviour's answers: each field shown as answered, a hidden one as stored."""
    control = dict(options.get(CONTROL, {}))
    shown = tuple(str(marker) for marker in control_behaviour_schema(options).schema)
    _set_or_drop(control, user_input, shown)
    options[CONTROL] = control


def apply_control_alarms(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    """The alarm step's answers: only the fields it showed are changed (Y1)."""
    control = dict(options.get(CONTROL, {}))
    control["alarm_reactions"] = {
        alarm: user_input[alarm] for alarm in reaction_alarms(options) if alarm in user_input
    }
    options[CONTROL] = control


def _set_or_drop(target: dict[str, Any], user_input: dict[str, Any], keys: tuple[Any, ...]) -> None:
    for key in (str(k) for k in keys):
        value = user_input.get(key)
        if value in (None, ""):
            target.pop(key, None)
        else:
            target[key] = value


# The "Boiler interface" item's entity fields (I8, decision D2).
INTERFACE_ENTITY_FIELDS: Mapping[str, EntityFilter] = {
    "thermostat_setpoint_entity": _THERMOSTAT_SETPOINT_ENTITY,
    "restart_entity": _RESTART_ENTITY,
}
# The writable-entity step's entity fields.
TARGET_ENTITY_FIELDS: Mapping[str, EntityFilter] = {
    "setpoint_entity": _SETPOINT_ENTITY,
    "ch_entity": _ON_OFF_ENTITY,
    "hand_back_entity": _ON_OFF_ENTITY,
}


def control_error(
    user_input: dict[str, Any], options: Mapping[str, Any] | None = None
) -> dict[str, str]:
    """What the first control step needs: a write path the boiler class suits (X8; ``options``:
    the options it is chosen in, where known); every write is checked against a read-back, and
    the topology decides what a hand-back does — both required, and suited to the write path
    (one table with the blockers, P-44). A gateway topology needs the answer about its
    thermostat terminals, one that fits it (decision 1). The relay needs none of them: its own
    state is its read-back, and its rest state what a hand-back does."""
    path = user_input.get("write_path")
    if path in (None, NO_CONTROL):
        return {}
    connection = None if options is None else stored_connection(options)
    if options is not None and control_mode_off(options):
        return {"write_path": "path_not_for_control_mode"}  # I6, decision 6
    if options is not None and path not in paths_for_class(options):
        # I6, decision 2: the connection decides the path where it is answered.
        return {
            "write_path": "path_not_for_connection" if connection else "path_not_for_boiler_class"
        }
    if path == WritePath.RELAY:
        return {}
    # The read-back is a boiler signal (I8.5b); given here only by an older caller.
    read_back = _given(user_input, "confirmed_entity") or (
        None if options is None else setpoint_read_back(options)
    )
    if read_back is None:
        return {"base": "confirmed_entity_missing"}
    # The interface's answers (I8, decision D2): stored by its own item; given here only by an
    # older caller.
    given = {**(_mapping(options.get(CONTROL)) if options is not None else {}), **user_input}
    if interface_answers_problem(given, WritePath(path), connection):
        if options is not None and interface_connection(options) is None:
            # An entry made before the connection question, without control: the interface
            # item follows the connection, so that comes first.
            return {"base": "connection_not_answered"}
        return {"base": "interface_not_answered"}
    thermostat = given.get("thermostat_setpoint_entity")
    if thermostat and thermostat == read_back:
        # The boiler's read-back shows the plugin's value, not the thermostat's own request.
        return {"base": "thermostat_setpoint_same_as_read_back"}
    return {}


def interface_answers_problem(
    given: Mapping[str, Any], path: WritePath, connection: str | None
) -> str | None:
    """What the "Boiler interface" answers lack for a water path (one table with the blockers,
    P-44): the topology, one the path can control through and the connection suits — a
    controller on Home Assistant's side is virtual — and, with a gateway topology, the answer
    about its thermostat terminals, one that fits it (decision 1). ``None`` where they do."""
    raw = given.get("topology")
    try:
        topology = Topology(str(raw)) if raw else None
    except ValueError:
        topology = None
    if topology is None:
        return "topology_missing"
    if topology not in PATH_TOPOLOGIES[path]:
        return "topology_not_for_path"
    if connection is not None and topology not in connection_topologies(connection):
        return "topology_not_for_connection"  # T4: the topologies its device file gives
    if topology in GATEWAY_TOPOLOGIES:
        kind = parse_thermostat_kind(given.get(THERMOSTAT_KIND))
        if kind is None:
            return "thermostat_kind_missing"
        if kind_contradicts_topology(topology, kind):
            return "thermostat_kind_contradicts_topology"
    return None


def mqtt_set_up(hass: HomeAssistant) -> bool:
    """P-69: the MQTT integration is set up and running, so a published command goes out."""
    return any(
        entry.state is ConfigEntryState.LOADED
        for entry in hass.config_entries.async_entries(
            MQTT_DOMAIN, include_ignore=False, include_disabled=False
        )
    )


def targets_used_by_zone(hass: HomeAssistant, user_input: Mapping[str, Any]) -> dict[str, str]:
    """PB-54: the entity path's write targets checked against the entities VT thermostats
    drive, as the relay is (R2) — VT's toggles would read as another controller's."""
    return {
        key: "entity_used_by_zone"
        for key in TARGET_ENTITY_FIELDS
        if isinstance(user_input.get(key), str) and relay_used_by_zone(hass, user_input[key])
    }


def targets_through_cloud(hass: HomeAssistant, user_input: Mapping[str, Any]) -> dict[str, str]:
    """The entity path's write targets of an integration that works through a cloud service."""
    return {
        key: "write_through_cloud"
        for key in TARGET_ENTITY_FIELDS
        if isinstance(user_input.get(key), str) and through_cloud(hass, user_input[key])
    }


def control_details_error(
    user_input: dict[str, Any], bounds: tuple[float | None, float | None] = (None, None)
) -> dict[str, str]:
    """What the write types and the chosen hand-back method need; ``bounds``: what the setpoint
    entity accepts. Nothing goes to the boiler's persistent memory, so the setpoint entity and a
    heating switch must each be declared expiring or held."""
    writable = (WriteType.EXPIRING, WriteType.HELD)
    if "write_type" in user_input and user_input["write_type"] not in writable:
        return {"write_type": "write_type_not_supported"}
    if user_input.get("ch_entity") and user_input.get("ch_write_type") not in writable:
        return {"ch_write_type": "ch_write_type_not_supported"}
    method = user_input.get("hand_back")
    value = user_input.get("hand_back_value")
    if method == HandBack.VALUE:
        if value in (None, ""):
            return {"hand_back_value": "hand_back_value_missing"}
        low, high = bounds
        if (low is not None and value < low) or (high is not None and value > high):
            return {"hand_back_value": "hand_back_value_out_of_range"}
        if not user_input.get("hand_back_value_effect"):
            # 0 means "no heat" on one device and "own control" on another: never assumed.
            return {"hand_back_value_effect": "hand_back_value_effect_missing"}
    if method == HandBack.SWITCH:
        if not user_input.get("hand_back_entity"):
            return {"hand_back_entity": "hand_back_entity_missing"}
        if user_input["hand_back_entity"] in (
            user_input.get("ch_entity"),
            user_input.get("setpoint_entity"),
        ):
            # One entity, one role (P-03, T-38): each hand-back would switch it on and off.
            return {"hand_back_entity": "hand_back_switch_is_heating_switch"}
        if user_input.get("hand_back_entity_write_type") not in writable:
            # Turned on at every take and off at every hand-back: never a stored setting (P-40).
            return {"hand_back_entity_write_type": "hand_back_entity_write_type_not_supported"}
    if method == HandBack.TIMEOUT and user_input.get("write_type") != WriteType.EXPIRING:
        # Only a value that lapses goes back on its own; any other would stay for good.
        return {"hand_back": "hand_back_timeout_not_expiring"}
    if (
        user_input.get(OWN_ROOM_CONTROLLER) is True
        and method == HandBack.VALUE
        and user_input.get("hand_back_value_effect") == ValueEffect.HEATING_STOPS
    ):
        # Nothing would be left for the boiler's own room controller to take over.
        return {OWN_ROOM_CONTROLLER: "own_room_controller_but_heating_stops"}
    return {}


def control_of(options: dict[str, Any]) -> ControlOptions | None:
    """The control options as the plugin reads them; ``None`` while they cannot be read (the
    save's own check then names the problem)."""
    try:
        return EntryConfig.from_options(options).control
    except AttributeError, ConfigError, KeyError, TypeError, ValueError:
        return None


def fixed_off(options: Mapping[str, Any]) -> bool:
    """Without a heating switch, "off" is the device's own low setpoint where its file gives one
    (T6) — EMS-ESP's 0 (I6, decision 4) —, not the option: neither asked nor checked."""
    control = options.get(CONTROL)
    if not isinstance(control, Mapping):
        return False
    connection = stored_connection(options)
    own = safety_for(connection, control.get("write_path")).own_off_setpoint
    return own is not None and not heating_writes(control, connection)


def off_too_close_in(options: Mapping[str, Any], hard_min: float | None = None) -> bool:
    """P-25: on a path without heating writes, "off" (stored, else its default) must stay at
    least 1 K below the lowest water temperature (``hard_min``: as entered, else stored). With a
    heating switch "off" is no setpoint: nothing to check. Decision 11 blocks control without
    one in 0.2.2; the check stays for when the block is lifted."""
    control = options.get(CONTROL)
    if not isinstance(control, Mapping) or not control.get("write_path"):
        return False
    if heating_writes(control, stored_connection(options)) or fixed_off(options):
        return False
    try:
        off = float(control.get("off_setpoint", CONTROL_DEFAULTS["off_setpoint"]))
        lowest = float(control.get("hard_min", CONTROL_DEFAULTS["hard_min"]))
    except TypeError, ValueError:
        return False  # the save's own check names options that cannot be read
    return off_too_close_to_lowest(off, lowest if hard_min is None else hard_min)


def options_blockers(options: Mapping[str, Any]) -> list[str] | None:
    """The blockers the configuration itself gives control (no run-time ones); ``None`` without
    a control section, or where the options cannot be read."""
    try:
        config = EntryConfig.from_options(options)
    except AttributeError, KeyError, TypeError, ValueError:
        return None
    if not config.control.configured:
        return None
    return config_blockers(
        config.control,
        config.installation,
        config.shared_signals,
        signals=config.signals,
        others=config.watched_entities,
        hot_water=config.hot_water_controls_in_use,
        named=config.entities_beside_control,
        returns=config.circuit_return_entities.values(),
    )


def hand_back_value_problem(options: dict[str, Any], problem: str) -> bool:
    """Whether the options have this problem with the hand-back value (S-21, S-49), as the
    blockers find it."""
    control = control_of(options)
    return control is not None and problem in hand_back_value_problems(control)


def _outside(value: Any, bounds: tuple[float | None, float | None]) -> bool:
    low, high = bounds
    if value in (None, ""):
        return False
    return (low is not None and value < low) or (high is not None and value > high)


# --- applying user input ----------------------------------------------------------------------

# The owner's decision of 2026-11-30: the boiler's facts the monitor's alarms follow, each optional.
BOILER_FACT_KEYS = (ANTI_CYCLING, IGNITION_TRIES)
BOILER_PARAMETER_KEYS = (
    "boiler_min_power",
    "boiler_max_power",
    "max_ch_setpoint",
    "gas_at_min_power",
    "gas_at_max_power",
)


def read_back_error(options: Mapping[str, Any], user_input: Mapping[str, Any]) -> dict[str, str]:
    """The setpoint the boiler received is not the thermostat's own request (PB-70): with a
    gateway's thermostat, its own entity is the "Boiler interface"'s (I8.5b)."""
    thermostat = _given(_mapping(options.get(CONTROL)), "thermostat_setpoint_entity")
    if thermostat and thermostat == _given(user_input, "ch_setpoint"):
        return {"ch_setpoint": "thermostat_setpoint_same_as_read_back"}
    return {}


def panel_entity_fields(
    options: Mapping[str, Any], panel: str, answers: Mapping[str, Any] | None = None
) -> dict[str, EntityFilter]:
    """A panel's entity fields as its form shows them, and what each takes (P-79) — the
    weather any weather entity: it is no signal."""
    fields: dict[str, EntityFilter] = {}
    for key in panel_fields(options, panel, answers):
        if key in SIGNAL_FIELDS:
            fields[key] = SIGNAL_FIELDS[key][0]
        elif key == WEATHER:
            fields[key] = {"domain": "weather"}
    return fields


def _shared_pair(
    options: Mapping[str, Any], panel: str, user_input: Mapping[str, Any]
) -> tuple[str, str] | None:
    """The first two signals, in the signals' precedence, that one entity would feed with
    ``panel``'s answers, one of them the panel's own; ``None`` without such a pair."""
    candidate = copy.deepcopy(dict(options))
    apply_panel(candidate, panel, user_input)
    own = set(PANEL_SIGNALS[panel])
    owner: dict[str, str] = {}
    for key in SIGNAL_FIELDS:
        entity = candidate[SIGNALS].get(key)
        if not entity:
            continue
        first = owner.setdefault(str(entity), key)
        if first != key and own & {first, key}:
            return first, key
    return None


def shared_signal_error(
    options: Mapping[str, Any], user_input: Mapping[str, Any], panel: str
) -> dict[str, str]:
    """X5.2 (P-16, T-32): one entity feeds one signal — no pair may share one in 0.2.2
    (provisional, K4). Refused on the later field in the signals' order; where that field is
    not shown in this panel (a stored advanced signal, another panel's), on the earlier one,
    which is. A field left empty is never a duplicate. I15.4: a pair of other panels' signals
    is theirs to refuse. The other field of the pair is ``shared_with``'s."""
    pair = _shared_pair(options, panel, user_input)
    if pair is None:
        return {}
    first, later = pair
    shown = set(panel_entity_fields(options, panel, user_input))
    field = later if later in shown else first if first in shown else "base"
    return {field: "entity_for_two_signals"}


def shared_with(
    options: Mapping[str, Any], user_input: Mapping[str, Any], panel: str
) -> str | None:
    """I14.6 (N21): of the pair ``shared_signal_error`` refuses, the field the error does not
    stand on — the one its text names; ``None`` without a pair."""
    pair = _shared_pair(options, panel, user_input)
    if pair is None:
        return None
    on = next(iter(shared_signal_error(options, user_input, panel)))
    others = [key for key in pair if key != on]
    return others[0] if len(others) == 1 else None


def mixing_slope_default(circuit: Mapping[str, Any]) -> float:
    """I28.1 (the owner, 2026-12-10): the slope a mixing circuit's curve starts from where none is
    given — its rooms' (``core.curve.default_slope``, as the main curve's, I14.12): the underfloor
    one where every room it feeds is marked underfloor, else the radiators' — the warmer, where in
    doubt or with no room yet. Stored once, at the first save that knows its rooms
    (``with_own_slopes``), so a later change of them never moves its water."""
    rooms = [str(z) for z in _listed(circuit.get(CIRCUIT_ZONES))]
    kinds = {key: {str(z) for z in _listed(circuit.get(key))} for key in EMITTER_LISTS}
    emitters = {
        next(
            (CIRCUIT_EMITTERS[key] for key in EMITTER_LISTS if room in kinds[key]),
            EmitterType.RADIATOR,
        )
        for room in rooms
    }
    return default_slope(emitters)


def circuit_from_input(
    user_input: dict[str, Any],
    circuit_id: str,
    current: Mapping[str, Any] | None = None,
    shown: Collection[str] | None = None,
) -> dict[str, Any]:
    """A circuit as the options store it: each field ``shown`` (all where ``None``) as answered,
    a hidden one as stored (I8, decision A3). With a maximum, its too-hot alarm (decision 10):
    as entered where shown — "Faults and safety" asks it since I15.4, so the circuit's form
    keeps the one stored —; where none is given, the pre-fill — the maximum + 5 K and 10 min —
    so never empty, and not changed by itself later. Without a maximum, no alarm."""
    current = current or {}
    circuit: dict[str, Any] = {"id": circuit_id, "control": user_input["control"]}
    for key in (
        "name", "max_flow", "fixed_temperature", "flow_entity", RETURN_ENTITY,
        REQUEST_ENTITY, OWN_WAY, OWN_WAY_ENTITY, NEEDED_TEMPERATURE, NEEDED_ENTITY,
        UNMIXED_UNDERFLOOR, OUTSIDE_BOILER,
        MIXING_TARGET, MIXING_TEMPERATURE, MIXING_SLOPE, MIXING_SHIFT, MIXING_DRIVE,
        MIXING_TARGET_ENTITY, MIXING_VALVE_ENTITY, FLOOR_LIMITER, WATER_EXCESS,
        HAS_MIXER, WATER_CHOICE, WATER_SLOPE, WATER_SHIFT, WATER_TEMPERATURE,
        FLOOR_CHOICE, FLOOR_SLOPE, FLOOR_SHIFT, FLOOR_TEMPERATURE,
        BOILER_CONTROLS_CIRCUIT, SECOND_PUMP_WITH_SETPOINT, *SECOND_ENTITIES,
    ):  # fmt: skip
        given = user_input if shown is None or key in shown else current
        if given.get(key) not in (None, "", []):  # I14.8: none outside, none stored
            circuit[key] = given[key]
    if circuit.get(OWN_WAY) is False and OWN_WAY not in current:
        del circuit[OWN_WAY]  # W61: the tick left off stores nothing where none was stored
    maximum = circuit.get("max_flow")
    if maximum is None:
        return circuit
    given = user_input if shown is None or MAX_FLOW_ALARM in shown else current
    alarm, minutes = given.get(MAX_FLOW_ALARM), given.get(MAX_FLOW_ALARM_MIN)
    circuit[MAX_FLOW_ALARM] = maximum + CIRCUIT_ALARM_RISE_K if alarm in (None, "") else alarm
    circuit[MAX_FLOW_ALARM_MIN] = CIRCUIT_ALARM_MIN if minutes in (None, "") else minutes
    return circuit


# The control options that name an entity control writes to or reads (``ControlOptions.entities``).
CONTROL_ENTITY_KEYS = (
    "setpoint_entity",
    "ch_entity",
    "hand_back_entity",
    "confirmed_entity",
    "ch_confirmed_entity",
    "thermostat_setpoint_entity",
    "restart_entity",
    "relay_entity",
)


def boiler_side_entities(options: Mapping[str, Any]) -> list[str]:
    """What the plugin maps as a boiler signal, or control writes to or reads: a zone built on a
    climate of one of their devices would be the boiler's own thermostat (X5.19)."""
    signals = options.get(SIGNALS) or {}
    control = options.get(CONTROL) or {}
    found = [str(e) for e in signals.values() if e] if isinstance(signals, Mapping) else []
    if isinstance(control, Mapping):
        found += [str(control[key]) for key in CONTROL_ENTITY_KEYS if control.get(key)]
    return found


def _circuit_alarm_hidden(circuit: Mapping[str, Any]) -> bool:
    """A circuit's too-hot alarm set otherwise than its pre-fill (an advanced setting)."""
    maximum = circuit.get("max_flow")
    if maximum is None:
        return False
    alarm, minutes = circuit.get(MAX_FLOW_ALARM), circuit.get(MAX_FLOW_ALARM_MIN)
    return (alarm is not None and alarm != maximum + CIRCUIT_ALARM_RISE_K) or (
        minutes is not None and minutes != CIRCUIT_ALARM_MIN
    )


# The pressure limits, facts about the boiler (I6): "restore defaults" keeps them, as it keeps the
# facts (P-65).
MONITOR_KEPT = PRESSURE_KEYS


def restore_advanced_defaults(options: dict[str, Any]) -> None:
    """Drop every tuning value only the advanced level shows, so its default applies again.
    Facts about the installation — what is mapped, the boiler, circuits, zones, values the user
    entered — stay (``docs/en/specification/scope.md`` principle 10), and so do the monitor's
    periods. Of the boiler's section only "Count the boiler's own pauses" goes (W64): it is a
    choice, where the bypass, the modulation's meaning and the rest are facts."""
    monitor = options.get(MONITOR, {})
    kept = {key: monitor[key] for key in MONITOR_KEPT if key in monitor}
    if kept:
        options[MONITOR] = kept
    else:
        options.pop(MONITOR, None)
    control = options.get(CONTROL, {})
    for key in CONTROL_ADVANCED_KEYS:
        control.pop(key, None)
    boiler = options.get(BOILER)
    if isinstance(boiler, dict):  # one of another shape stays, to be fixed (P-70)
        boiler.pop(COUNT_PAUSES, None)


ADVANCED_SIGNALS = tuple(key for key, (_f, simple) in SIGNAL_FIELDS.items() if not simple)
_MISSING = object()


def _schema_defaults(schema: vol.Schema) -> dict[str, Any]:
    """The defaults a form offers, read from its schema so they are written once."""
    return {
        str(key): key.default()
        for key in schema.schema
        if isinstance(key, vol.Required) and callable(key.default)
    }


def _differ(values: dict[str, Any], defaults: dict[str, Any], keys: Any) -> bool:
    return any(key in values and values[key] != defaults.get(key, _MISSING) for key in keys)


# The advanced fields' defaults in the boiler section: the modulation's meaning, the bypass and
# whether the boiler's own pauses count (Heating). The flue-gas limits stored count as set,
# whatever their value (I8, E4).
_BOILER_DEFAULTS = {
    "modulation_scale": ModulationScale.RANGE.value,
    "bypass": False,
    COUNT_PAUSES: False,
}


def has_hidden_advanced(options: dict[str, Any]) -> bool:
    """At the simple level: whether anything only the advanced level shows is active — a fact
    the user gave, or a setting that differs from its default."""
    if _advanced(options):
        return False
    advanced = {LEVEL: LEVEL_ADVANCED}
    params = options.get(PARAMETERS, {})
    circuits = options.get(CIRCUITS, [])
    control = options.get(CONTROL, {})
    monitor = options.get(MONITOR, {})
    curve_defaults = _schema_defaults(control_curve_schema(advanced))
    control_defaults = (
        curve_defaults
        | {OFF_SETPOINT: CONTROL_DEFAULTS[OFF_SETPOINT]}
        # I14.12: the ramp and the interval, the Boiler page's at the advanced level.
        | {key: CONTROL_DEFAULTS[key] for key in PACE_KEYS}
    )
    return bool(
        any(key in options.get(SIGNALS, {}) for key in ADVANCED_SIGNALS)
        or _differ(options.get(BOILER, {}), _BOILER_DEFAULTS, _BOILER_DEFAULTS)
        or any(
            key in params
            for key in (
                "max_ch_setpoint",
                "gas_at_min_power",
                "gas_at_max_power",
            )
        )
        or len(circuits) > 1
        or any("flow_entity" in c for c in circuits)
        or any(_circuit_alarm_hidden(c) for c in circuits)
        or any(key not in PRESSURE_KEYS for key in monitor)  # the flue gas's (Faults and safety)
        or _differ(
            control, control_defaults, [k for k in CONTROL_ADVANCED_KEYS if k != "alarm_reactions"]
        )
        # The ignored write's reaction is shown at both levels, and a stored one it does not
        # offer only informs (decision 7, Y1): none is hidden.
        # PB-71: a fact about the boiler the user gave at the advanced level; "restore
        # defaults" keeps it, as it keeps the other facts.
        or HEATS_ABOVE in control
        # So are the boiler's anti-cycling time and ignition tries (2026-11-30).
        or any(key in options.get(BOILER, {}) for key in BOILER_FACT_KEYS)
    )


def validate_problem(options: dict[str, Any]) -> tuple[str, str | None] | None:
    """The first problem as a translation key and what it concerns, or None. Options this
    version cannot read at all are a problem too, shown on the signals step — never an
    exception at a save (P-70)."""
    try:
        EntryConfig.from_options(options)
    except ConfigError as err:
        return err.code, err.subject
    except AttributeError, KeyError, TypeError, ValueError:
        return "unreadable_options", None
    return None


_PROBLEM_STEPS = {
    "missing_signal": HEATING,
    "duplicate_circuit": "circuit",
    "fixed_temperature_missing": "circuit",
    "duplicate_zone": "circuit",
    "duplicate_device": "circuit",
    "alarm_limits_out_of_order": FAULTS,  # I15.4: every limit of the monitor's is there
    # A stored value this version does not know: its section's step (P-70).
    "invalid_boiler": HEATING,
    "invalid_circuit": "circuit",
    "invalid_monitor": FAULTS,
    "invalid_signals": HEATING,
    "invalid_parameters": GAS_POWER,
    "unreadable_options": HEATING,
    "invalid_control": "control",
    # I6 (decision 12): an answer of the first panels this version cannot read.
    "invalid_connection": "connection",
    # Found at the save (P-12): control took the boiler, or began to owe it a hand-back, after
    # the control steps were answered; what the hand-back goes through is picked there.
    "hand_back_pending": "control",
    "control_holds_boiler": "control",
    # Found at the save: a later step lowered a maximum under the hand-back value, or moved
    # "off" next to it — the control mode's since I15.4.
    "hand_back_value_above_max": "control_entity",
    "off_setpoint_near_hand_back_value": "mode",
}
# I15.4: where each of the boiler section's values is asked now, where it is not the connection's
# or the mode's.
_BOILER_KEY_STEPS = {
    "modulation_scale": HEATING,
    "bypass": HEATING,
    COUNT_PAUSES: HEATING,
    RELAY_READS: HEATING,
    DHW_PRIORITY: HOT_WATER,
    ANTI_CYCLING: FAULTS,
    IGNITION_TRIES: FAULTS,
    GAS_USE: GAS_POWER,
}


def _given(data: Mapping[str, Any], key: str) -> Any:
    """An answer as given; an emptied field (``None`` or ``""``) is no answer."""
    found = data.get(key)
    return None if found in (None, "") else found


def _hand_back_answer(data: Mapping[str, Any], key: str) -> Any:
    """A hand-back answer as given, or the default the form fills in for it. The device's
    timeout judges the timeout method only: with another, the save drops it."""
    if key == HAND_BACK_TIMEOUT and _given(data, "hand_back") != HandBack.TIMEOUT:
        return None
    found = _given(data, key)
    return _HAND_BACK_DEFAULTS.get(key) if found is None else found


def problem_step(code: str, subject: str | None) -> str:
    """The step where the user can fix a problem the last check found."""
    if code in ("implausible_parameter", "invalid_parameters"):
        # The boiler's are the only parameters entered (I14.11): the highest heating setpoint
        # is Heating's, the others Gas and power's (I15.4).
        return HEATING if subject == "max_ch_setpoint" else GAS_POWER
    if subject in MODE_STEP_SUBJECTS and code in ("invalid_boiler", "invalid_connection"):
        return "mode"  # I8 (decision D1): the mode panel is a menu item of its own
    if code in ("invalid_boiler", "invalid_connection") and subject in PANEL_BOILER_KEYS:
        return "connection"  # I6: the class and the hot water follow it; I15.4: the technology
    if code in ("invalid_boiler", "invalid_connection") and subject in _BOILER_KEY_STEPS:
        return _BOILER_KEY_STEPS[subject]
    return _PROBLEM_STEPS.get(code, HEATING)


# --- the menu (I7) ------------------------------------------------------------------------------

# The texts the menu reads into its description: what is left, what to fix, what changed.
MENU_STATE = "menu_state"
# I15.4 (the owner's decision 8): the placeholder that opens each form's description with what
# the plugin sees now (``settings_state``).
NOW = "now"
# I14.4: the setup in two parts — these sections, where shown, make the entry; the others may
# wait, and the options' sections left since the setup are kept here until confirmed there.
# I15.4: the boiler's panels are the first part, as "Boiler signals" and "Boiler" were.
SETUP_FIRST = ("name", "connection", "mode", INTERFACE, *PANELS)
# I15.4: a section an earlier version left for later, as this one names it; one it no longer has
# is not named.
_LEFT_RENAMED = {"monitor": FAULTS}
_SECTION_OF_STEP = {
    "level_hidden": "level",
}


# I8 (decision H): control's menu items, each one form, in the menu's order — the control
# device, how each room counts for the limit of open valves (W67), the heating curve, the link with
# VT, what happens when the boiler does not listen or another controller drives it. Frost
# protection is VT's (I12.10, decision 4): its item went.
CONTROL_ITEMS = ("control", ROOM_LIMITS, "control_curve", "control_behaviour", "control_alarms")
# I15.4: the menu, in its order (the owner's decisions 1–8 of 2026-11-30) — the level of detail
# ("General") first, then how the boiler is connected, the boiler's panels, the circuits, and
# control, its mode among its items. The setup asks its name with the level.
SECTIONS = (
    "connection", INTERFACE, *PANELS, "circuit",
    "control", "mode", ROOM_LIMITS, "control_curve", "control_behaviour", "control_alarms",
)  # fmt: skip
# The forms an item opens after its first: the device's, by the write path.
_CONTROL_ITEM_OF_STEP = {
    "control_entity": "control",
    "control_relay": "control",
}


def section_of(step: str) -> str:
    """The menu's section a step belongs to: each control item with the forms it opens (I8,
    decision H)."""
    return _CONTROL_ITEM_OF_STEP.get(step) or _SECTION_OF_STEP.get(step, step)


def control_path(options: Mapping[str, Any]) -> str | None:
    """The write path control runs: the connection's, else — an entry made before the
    connection question — the one stored; ``None`` where none is picked yet."""
    stored = _mapping(options.get(CONTROL)).get("write_path")
    return connection_path(options) or (str(stored) if stored else None)


def control_item_shown(options: Mapping[str, Any], item: str) -> bool:
    """Whether a control item applies (I8, decision H): the device where it asks something —
    the writable entity, the relay, or the path of an entry made before the connection
    question —; once a path is known, the curve with full control, the behaviour always, the
    alarm reactions where any applies; and the rooms and limits (W67) where the limit of open
    valves is stored as holding heating, at either level, whatever VT is now."""
    if item == "control":
        return connection_path(options) in (None, WritePath.ENTITY, WritePath.RELAY)
    if control_path(options) in (None, NO_CONTROL):
        return False  # an entry made before the connection question picks its path first
    if item == ROOM_LIMITS:
        return _stored_guard_on(options)
    if item == "control_curve":
        return control_path(options) != WritePath.RELAY
    if item == "control_alarms":
        return alarm_step_offered(options)
    return True


def control_offered(options: Mapping[str, Any]) -> bool:
    """Whether the menu offers the control section: with full control or on/off; for an entry
    made before the control mode, as before. Monitoring only is itself "no control" (I8,
    decision B7): a control section stored beside it is kept, unused and not shown (A3)."""
    if _stored_boiler(options).get(CONTROL_MODE) is None:
        return True
    return wants_control(options)


def section_shown(options: Mapping[str, Any], section: str) -> bool:
    """A section that does not apply is not on the menu (decision 2): a panel of the boiler's
    that asks nothing (I15.4), the interface where it asks nothing, control as above."""
    if section in PANELS:
        return panel_shown(options, section)
    if section == INTERFACE:
        return bool(interface_fields(options))  # where there is something to ask (I8, D2)
    if section in CONTROL_ITEMS:
        return control_offered(options) and control_item_shown(options, section)
    return True


# --- flows ------------------------------------------------------------------------------------


def _problem_shown_on(target: str, step_id: str) -> bool:
    """Whether a problem meant for ``target`` shows on the form ``step_id``: its own, or — for
    the first control step, which asks nothing where the connection decides the path (I8.5b) —
    the first control form after it."""
    return step_id == target or (target == "control" and step_id.startswith("control"))


class _Steps:
    """Steps shared by the config flow and the options flow."""

    options: dict[str, Any]
    _circuit_index: int | None = None  # the circuit the form edits (I8, decision F1)
    # A problem the last check found: shown on its step, which the flow goes back to.
    _problem: tuple[str, dict[str, str]] | None = None
    # I7: the menu's step, and where its section labels are in the translations.
    _MENU = "menu"
    _CATEGORY = "config"
    _confirmed: set[str]  # the sections confirmed in this flow
    _mode_due = False  # the mode must be answered again after the connection (I8, D1)
    _interface_draft: dict[str, Any] | None = None  # the interface form's answers so far (A2)
    _connection_draft: dict[str, Any] | None = None  # the connection's answers so far (I15.4)
    _mode_draft: dict[str, Any] | None = None  # the mode's answers so far (I15.4)
    _frost_offered: tuple[str, ...] = ()  # the rooms "Rooms and limits" last offered (W67)
    _panel_drafts: dict[str, dict[str, Any]]  # each panel's answers so far (A2, I15.4)
    _shared_with: str | None = None  # I14.6: the other field of a pair sharing an entity
    _circuit_draft: dict[str, Any] | None = None  # the circuit form's answers so far (A2)
    # Each warning of the circuit's form given, with what it was given for (``circuit_warnings``).
    _circuit_told: Mapping[str, Any] = MappingProxyType({})
    _entity_draft: dict[str, Any] | None = None  # the writable entity's answers so far (A2)
    _relay_draft: dict[str, Any] | None = None  # the relay's answers so far (A2)
    # I14.13: the temperatures and differences the form last shown had in °F, by key.
    _shown: Mapping[str, ShownField] = MappingProxyType({})
    _changed: list[str]  # the sections whose answers changed the options, in that order
    _at_menu: dict[str, Any] | None  # the options as the menu last showed them

    def _stored_control(self) -> Mapping[str, Any]:
        """The control section as stored before this flow; the setup has none."""
        return {}

    async def _async_hand_back_blocker(self) -> str | None:
        """Why what the hand-back goes through must not change now; the setup has none."""
        return None

    def _changed_read_back(self, candidate: Mapping[str, Any], blocker: str) -> str | None:
        """The read-back signal ``candidate`` (the options as the answer would leave them)
        re-picks on the path kept, where it judges a hand-back's release: a gateway's (R6, H2
        with C1), the setpoint's and the heating switch's on the entity path (PB-09; I8.5b:
        boiler signals); ``None`` where none is."""
        current = self._stored_control()
        new = _mapping(control_with_inputs(candidate))
        path = current.get("write_path")
        if new.get("write_path") != path:
            return None
        fixed = fixed_keys(path, owed=blocker == HAND_BACK_PENDING)
        return next(
            (
                signal
                for signal, key in READ_BACK_SIGNALS.items()
                if key in fixed and _given(new, key) != _given(current, key)
            ),
            None,
        )

    async def _async_now(self, step_id: str) -> str:
        """I15.4 (the owner's decision 8): the line of what the plugin sees now that opens the
        form ``step_id``; the setup has none — the plugin is not running yet."""
        return ""

    async def _async_form(
        self,
        step_id: str,
        data_schema: vol.Schema,
        errors: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> ConfigFlowResult:
        problem = self._problem
        if not errors and problem is not None and _problem_shown_on(problem[0], step_id):
            errors = problem[1]
            self._problem = None
        # I14.13: the temperatures and differences in Home Assistant's unit, and every degree a
        # text names (its description, a field's, an error) as a placeholder in it.
        system = self._system_unit()
        data_schema, self._shown = in_system_unit(data_schema, system)
        placeholders = {
            **text_placeholders(system),
            NOW: await self._async_now(step_id),
            **kwargs.pop("description_placeholders", {}),
        }
        result: ConfigFlowResult = self.async_show_form(  # type: ignore[attr-defined]
            step_id=step_id,
            data_schema=data_schema,
            errors=errors or {},
            description_placeholders=placeholders,
            **kwargs,
        )
        return result

    def _system_unit(self) -> str:
        """Home Assistant's temperature unit: °C or °F (I14.13)."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        return system_unit(hass.config.units.temperature_unit)

    def _own_units(self, user_input: dict[str, Any] | None) -> dict[str, Any] | None:
        """The answers of the form last shown with its temperatures and differences back in the
        plugin's own units (I14.13): °C and K, as stored. Called first by each step whose form
        has one; once per form shown."""
        if user_input is None:
            return None
        shown, self._shown = self._shown, {}
        return answers_in_own_units(user_input, shown, self._system_unit())

    def _problem_step(self, code: str, subject: str | None) -> str:
        return problem_step(code, subject)

    async def _back_to_problem(self, code: str, subject: str | None) -> ConfigFlowResult:
        """The answers stay: the step that can fix the problem is shown again, with it."""
        step = self._problem_step(code, subject)
        self._problem = (step, {"base": code})
        return await self._goto(step)

    def _next_after(self, step: str) -> str:
        raise NotImplementedError

    async def _goto(self, step: str) -> ConfigFlowResult:
        result: ConfigFlowResult = await getattr(self, f"async_step_{step}")()
        return result

    async def _after(self, step: str) -> ConfigFlowResult:
        """A step answered: the next one of its section, or the menu — nothing is saved (I7).
        Its section counts as confirmed, and as changed where the options differ from those the
        menu last showed."""
        section = section_of(step)
        self._confirmed.add(section)
        changed = self._at_menu is not None and self.options != self._at_menu
        if changed and section not in self._changed:
            self._changed.append(section)
        return await self._goto(self._next_after(step))

    def _menu_shown(self) -> None:
        self._at_menu = copy.deepcopy(self.options)

    async def _async_menu_text(self, state: str, sections: Sequence[str] = ()) -> str:
        """The menu's line for ``state``, naming ``sections`` by their menu labels, in Home
        Assistant's language."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        language = hass.config.language
        states = await async_get_translations(hass, language, "selector", [DOMAIN])
        text = states.get(f"component.{DOMAIN}.selector.{MENU_STATE}.options.{state}", "")
        if not sections:
            return text
        labels = await async_get_translations(hass, language, self._CATEGORY, [DOMAIN])
        prefix = f"component.{DOMAIN}.{self._CATEGORY}.step.{self._MENU}.menu_options"
        names = ", ".join(labels.get(f"{prefix}.{section}", section) for section in sections)
        return f"{text} {names}."

    async def async_step_connection(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The first panel (I6): how the boiler is connected, the heat source, the boiler type
        and — I15.4 — its technology, shown again where the heat source revealed it (A2). The
        mode follows at once where it must be answered again (I8, decision D1; ``mode_due``);
        the interface's own questions are an item of their own (D2)."""
        if user_input is not None:
            draft, self._connection_draft = self._connection_draft, dict(user_input)
            before = _fields_of(connection_schema(self.options, draft))
            if _fields_of(connection_schema(self.options, user_input)) - before:
                return await self._async_form(
                    step_id="connection", data_schema=connection_schema(self.options, user_input)
                )
            apply_connection(self.options, user_input)
            self._connection_draft = None
            self._mode_due = mode_due(self.options)
            return await self._after("connection")
        return await self._async_form(
            step_id="connection",
            data_schema=connection_schema(self.options, self._connection_draft),
        )

    async def async_step_mode(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The control mode, a menu item of its own (I8, decision D1): the mode the connection
        can do and — I15.4 — the "off" setpoint where it applies, shown again where a mode
        revealed it (A2) and checked as "Control behaviour" checked it."""
        user_input = self._own_units(user_input)  # I14.13
        user_input = guard_answered(user_input)  # W61: its word as the yes or no stored
        errors: dict[str, str] = {}
        view = self._guard_view()  # W61: read once for this step
        if user_input is not None:
            draft, self._mode_draft = self._mode_draft, dict(user_input)
            before = _fields_of(mode_schema(self.options, None, draft, view))
            if _fields_of(mode_schema(self.options, None, user_input, view)) - before:
                return await self._async_mode_form(user_input, view=view)
            # W33: the cut-off's refusals beside the "off" setpoint's (each on its own field);
            # W61: the guard's; W4, W9: the least pause's and the last valves'.
            errors = {
                **cutoff_errors(self.options, user_input),
                **guard_errors(self.options, user_input, view),
                **pause_errors(self.options, user_input, view),
                **hold_errors(self.options, user_input, view),
                **self._off_setpoint_errors(user_input),
            }
            if not errors:
                if CONTROL_ON in user_input:
                    self._note_wish(bool(user_input[CONTROL_ON]))
                apply_mode(self.options, user_input)
                self._mode_due = False
                self._mode_draft = None
                return await self._after("mode")
        return await self._async_mode_form(self._mode_draft, errors, view)

    def _guard_view(self) -> GuardView:
        """W61: what the guard's form reads of VT now — whether it asks a decider, the rooms' valves
        and relays (the plugin's rooms and those outside the boiler on purpose), their names, and
        VT's activation delay — read through ``vtherm_api`` and the link to VT only."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        found = form_rooms(hass, self.options)
        return GuardView(
            offered=vt_asks_decider(hass),
            holds_valves=vt_holds_valves(hass),
            handed_over=any_handed_over(hass) and holds_thermostats(hass),
            rooms=found,
            outside=frozenset(_outside_rooms(self.options)),
            names={room.room_id: room_name(hass, room.room_id) for room in found},
            vt_delay_s=vt_delay_last_told(hass),
        )

    async def _async_guard_notes(self, answers: Mapping[str, Any] | None, view: GuardView) -> str:
        """W61: what the guard's form names without refusing (``guard_notes``), and W9's tick after
        it (``hold_notes``), one line each in Home Assistant's language, under the description;
        empty where nothing applies."""
        notes = [
            *guard_notes(self.options, answers, view),
            *hold_notes(self.options, answers, view),
        ]
        if not notes:
            return ""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        texts = await async_get_translations(hass, hass.config.language, "selector", [DOMAIN])
        prefix = f"component.{DOMAIN}.selector.{MODE_NOTE}.options."
        lines = []
        for key, words in notes:
            text = texts.get(f"{prefix}{key}", "")
            for name, value in words.items():
                text = text.replace("{" + name + "}", value)
            lines.append(f"- {text}")
        return "\n\n" + "\n".join(lines)

    async def _async_mode_form(
        self,
        answers: Mapping[str, Any] | None,
        errors: dict[str, str] | None = None,
        view: GuardView | None = None,
    ) -> ConfigFlowResult:
        """The mode's form with ``answers`` so far; where the stored mode waits for the
        connection's device file (``mode_waiting``, T4), a note under its description says that
        control waits for the file, in Home Assistant's language. W33: the cut-off's degrees in
        Home Assistant's unit, and the monitor's measured heating threshold as a hint where it
        applies (``_async_cutoff_hint``). W61: the guard's notes and the bounds its errors name
        (``view``: what it read of VT, ``_guard_view``)."""
        view = self._guard_view() if view is None else view
        note = ""
        if mode_waiting(self.options) is not None:
            hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
            texts = await async_get_translations(hass, hass.config.language, "selector", [DOMAIN])
            key = f"component.{DOMAIN}.selector.{MODE_NOTE}.options.{WAITS_FOR_DEVICE_FILE}"
            note = f"\n\n{texts.get(key, '')}"
        return await self._async_form(
            step_id="mode",
            data_schema=mode_schema(self.options, self._control_on_shown(), answers, view),
            errors=errors,
            description_placeholders={
                WAITS: note,
                CUTOFF_HINT: await self._async_cutoff_hint(),
                GUARD_NOTES: await self._async_guard_notes(answers, view),
                **cutoff_placeholders(self._system_unit()),
                **guard_placeholders(self.options, answers, view),
                **pause_placeholders(),
            },
        )

    async def async_step_room_limits(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The "Rooms and limits" item (W67): which rooms are too small to heat alone, and which
        lift the limits near freezing. The rooms offered are remembered with the form: VT may hand
        another one over before it is answered. With none to offer, a sentence says so."""
        errors: dict[str, str] = {}
        view = self._guard_view()  # read once for this step
        answered = self._frost_offered
        if user_input is not None:
            errors = room_limits_errors(self.options, user_input, view)
            if not errors:
                apply_room_limits(self.options, user_input, answered)
                return await self._after(ROOM_LIMITS)
        self._frost_offered = frost_rooms_offered(view)
        note = ""
        if not self._frost_offered:
            hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
            texts = await async_get_translations(hass, hass.config.language, "selector", [DOMAIN])
            key = f"component.{DOMAIN}.selector.{MODE_NOTE}.options.{LIMITS_NO_ROOMS}"
            note = f"\n\n{texts.get(key, '')}"
        return await self._async_form(
            step_id=ROOM_LIMITS,
            data_schema=room_limits_schema(self.options, view, user_input, answered),
            errors=errors,
            description_placeholders={
                NO_ROOMS: note,
                **room_limits_placeholders(self._system_unit()),
            },
        )

    async def _async_cutoff_hint(self) -> str:
        """W33-D2: the monitor's measured heating threshold, as a hint under "Control mode"'s
        description — never applied. The setup has none: no monitor runs yet."""
        return ""

    async def _async_cutoff_hint_text(self, measured: float | None) -> str:
        """The hint's text for a ``measured`` heating threshold (°C) — only where it lies below
        the point where heating returns under the stored cut-off (threshold − band); at or above
        it the cut-off itself shapes the days the fit reads (W33-D14), so the value would only
        echo the setting. Empty where it does not apply, or the cut-off is not shown."""
        if (
            measured is None
            or not math.isfinite(measured)
            or not cutoff_shown(self.options)
            or not measured < cutoff_returns_at(self.options)
        ):
            return ""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        texts = await async_get_translations(hass, hass.config.language, "selector", [DOMAIN])
        key = f"component.{DOMAIN}.selector.{MODE_NOTE}.options.{OUTDOOR_CUTOFF_HINT}"
        text = texts.get(key, "")
        if not text:
            return ""
        shown = format_temperature(measured, self._system_unit())
        return f"\n\n{text.replace(MEASURED, shown)}"

    def _off_setpoint_errors(self, user_input: Mapping[str, Any]) -> dict[str, str]:
        """The "off" setpoint as answered (I15.4: "Control behaviour" checked it before): within
        what the setpoint entity takes and at least 1 K below the lowest water temperature where
        it is written as a setpoint (P-43; PB-69: with a heating switch it is never written as
        one); never next to a hand-back value that returns the boiler to its own control
        (S-49)."""
        if OFF_SETPOINT not in user_input:
            return {}
        control = _mapping(self.options.get(CONTROL))
        off = float(user_input[OFF_SETPOINT])
        hard_min = float(control.get("hard_min", CONTROL_DEFAULTS["hard_min"]))
        as_setpoint = not heating_writes(control, stored_connection(self.options))
        if as_setpoint and _outside(off, self._setpoint_bounds()):
            return {OFF_SETPOINT: "off_setpoint_outside_entity_range"}
        if as_setpoint and off_too_close_to_lowest(off, hard_min):
            return {OFF_SETPOINT: "off_setpoint_not_below_hard_min"}
        candidate = copy.deepcopy(self.options)
        apply_mode(candidate, dict(user_input))
        if hand_back_value_problem(candidate, "off_setpoint_near_hand_back_value"):
            return {OFF_SETPOINT: "off_setpoint_near_hand_back_value"}
        return {}

    def _setpoint_bounds(self) -> tuple[float | None, float | None]:
        """What the picked setpoint entity accepts; nothing to check on the gateway paths."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        control = _mapping(self.options.get(CONTROL))
        entity = control.get("setpoint_entity")
        if control.get("write_path") != WritePath.ENTITY or not entity:
            return None, None
        return read_bounds(hass, entity)

    def _control_on_shown(self) -> bool | None:
        """The wish to control the "Control mode" item shows; ``None``: not shown (I11.1)."""
        return None

    def _note_wish(self, wish: bool) -> None:
        """The wish answered in "Control mode", applied at "Save and finish" (I11.1)."""

    # --- I15.4: the boiler's panels, each one form saved to the menu

    async def async_step_heating(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_panel(HEATING, user_input)

    async def async_step_hot_water(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_panel(HOT_WATER, user_input)

    async def async_step_faults(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_panel(FAULTS, user_input)

    async def async_step_gas_power(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_panel(GAS_POWER, user_input)

    async def async_step_wired_thermostat(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_panel(WIRED_THERMOSTAT, user_input)

    async def _async_panel(self, panel: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        """One of the boiler's panels (I15.4): its form shows itself again with the fields an
        answer revealed (A2) — a relay read through another integration, a modulation, a pressure
        sensor, gas use —; its answers are checked as the signals and the boiler steps checked
        theirs (P-79), and saved to the menu."""
        user_input = self._own_units(user_input)  # I14.13
        errors: dict[str, str] = {}
        draft = self._panel_drafts.get(panel)
        if user_input is not None:
            shown = set(panel_fields(self.options, panel, draft))
            self._panel_drafts[panel] = dict(user_input)
            if set(panel_fields(self.options, panel, user_input)) - shown:
                return await self._async_panel_form(panel, user_input)
            errors = await self._async_panel_errors(panel, user_input)
            if not errors:
                apply_panel(self.options, panel, user_input)
                self._panel_drafts.pop(panel, None)
                return await self._after(panel)
        return await self._async_panel_form(panel, user_input or draft, errors)

    async def _async_panel_form(
        self,
        panel: str,
        answers: Mapping[str, Any] | None,
        errors: dict[str, str] | None = None,
    ) -> ConfigFlowResult:
        """A panel's form; the connection's entities suggested only when it is first shown."""
        suggested = self._suggested(panel) if answers is None else None
        return await self._async_form(
            step_id=panel,
            data_schema=panel_schema(self.options, panel, suggested, answers),
            errors=errors,
            description_placeholders=await self._async_panel_placeholders(panel),
        )

    async def _async_panel_errors(
        self, panel: str, user_input: Mapping[str, Any]
    ) -> dict[str, str]:
        """What a panel's answers need: each entity of the kind its field takes (P-79), the
        modulation in percent, the lowest output below the highest, a temperature with its unit
        in °F (I14.2), one entity for one signal (X5.2), the read-back not the thermostat's own
        request (PB-70) nor an entity the options name in another role (I19.6), a hot-water
        control no entity control uses nor VT's (I14.20), the
        limits in order, the gas meter in no other role (I14.7), a circuit's too-hot alarm above
        its maximum; and what judges a hand-back's release unchanged while one is owed or control
        holds the boiler (PB-09, I8.5b)."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        modulation = user_input.get("modulation")
        state = hass.states.get(modulation) if modulation else None
        unit = None if state is None else state.attributes.get("unit_of_measurement")
        low, high = user_input.get("boiler_min_power"), user_input.get("boiler_max_power")
        fields = panel_entity_fields(self.options, panel, user_input)
        errors = entity_errors(hass, user_input, fields)
        if not errors and unit not in (None, "%"):
            errors = {"modulation": "modulation_not_percent"}  # e.g. a power sensor
        if not errors and low is not None and high is not None and low >= high:
            errors = {"base": "min_power_not_below_max"}
        errors = errors or (
            unitless_temperature_errors(hass, user_input)
            or shared_signal_error(self.options, user_input, panel)
            or read_back_error(self.options, user_input)
            or read_back_role_error(self.options, user_input, panel)
            or hot_water_control_error(hass, self.options, user_input)
            or pressure_error(user_input)
            or gas_error(self.options, user_input)
            or circuit_alarm_errors(self.options, user_input)
        )
        self._shared_with = shared_with(self.options, user_input, panel)
        if not errors and (blocker := await self._async_hand_back_blocker()):
            # What judges a hand-back's release cannot change now (PB-09, I8.5b).
            candidate = copy.deepcopy(self.options)
            apply_panel(candidate, panel, user_input)
            if key := self._changed_read_back(candidate, blocker):
                errors = {key: blocker}
        return errors

    def _suggested(self, panel: str) -> dict[str, str]:
        """The entities the connection names for a panel's signals (I6, decision 2), found as its
        device file says (T5): by the OpenTherm Gateway integration's unique IDs, or by the
        device's MQTT topics; none where no checked file gives the connection. Only where none
        of the panel's own is mapped yet — one the user cleared beside another is not offered
        again —, and only the panel's own fields."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        stored = _stored_signals(self.options)
        if any(key in stored for key in PANEL_SIGNALS[panel]):
            return {}
        connection = stored_connection(self.options)
        form = None if connection is None else connection_form(connection)
        suggest = Suggestions() if form is None else form.suggest
        found: dict[str, str] = {}
        if suggest.by == BY_UNIQUE_ID:
            found = gateway_entities(hass, dict(suggest.keys))
        elif suggest.by == BY_TOPIC:
            found = mqtt_entities(hass, suggest, _stored_boiler(self.options))
        return {key: entity for key, entity in found.items() if SIGNAL_PANEL.get(key) == panel}

    async def _async_panel_placeholders(self, panel: str) -> dict[str, str]:
        """A panel's description and its errors' words: Heating's hint and the device's known
        limits under it, the other field of a pair sharing an entity by its label (I14.6, N21) —
        in the panel that asks it — and each circuit's name for its too-hot alarm."""
        limits = {KNOWN_LIMITS: await self._async_known_limits()} if panel == HEATING else {}
        other = ""
        if self._shared_with is not None:
            hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
            labels = await async_get_translations(
                hass, hass.config.language, self._CATEGORY, [DOMAIN]
            )
            home = SIGNAL_PANEL[self._shared_with]
            key = f"component.{DOMAIN}.{self._CATEGORY}.step.{home}.data.{self._shared_with}"
            other = labels.get(key, self._shared_with)
        return {
            "hint": await self._async_signal_hint(),
            **limits,
            "other_signal": other,
            **circuit_placeholders(self.options),
        }

    async def _async_known_limits(self) -> str:
        """What the user should know about the connection's device — the known limits its
        checked file names, each a line of a list under Heating's hint, in Home Assistant's
        language (the owner's choice of 2026-12-05); nothing where it names none, or where no
        checked file gives the connection."""
        connection = stored_connection(self.options)
        form = None if connection is None else connection_form(connection)
        if form is None or not form.known_limits:
            return ""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        texts = await async_get_translations(hass, hass.config.language, "selector", [DOMAIN])
        prefix = f"component.{DOMAIN}.{LIMIT_TEXTS}"
        found = (texts.get(f"{prefix}.{name}", "") for name in form.known_limits)
        lines = "\n".join(f"- {text}" for text in found if text)
        return f"\n\n{lines}" if lines else ""

    async def _async_signal_hint(self) -> str:
        """What to pick for the connection — the hint its device file names (T5), none where no
        checked file gives it —, then for the heat source, in Home Assistant's language; nothing
        for an entry made before the questions."""
        connection = stored_connection(self.options)
        form = None if connection is None else connection_form(connection)
        hint = None if form is None else form.hint  # a choice's text in the selectors (the check)
        source = stored_heat_source(self.options)
        if hint is None and source is None:
            return ""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        texts = await async_get_translations(hass, hass.config.language, "selector", [DOMAIN])
        prefix = f"component.{DOMAIN}"
        found = [
            "" if hint is None else texts.get(f"{prefix}.{hint}", ""),
            texts.get(f"{prefix}.selector.{SOURCE_HINT}.options.{source.value}", "")
            if source is not None
            else "",
        ]
        return " ".join(text for text in found if text)

    async def async_step_circuit_1(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._open_circuit(0)

    async def async_step_circuit_2(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._open_circuit(1)

    async def async_step_circuit_3(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._open_circuit(2)

    async def async_step_circuit_4(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._open_circuit(3)

    async def async_step_add_circuit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._open_circuit(len(_circuit_list(self.options)))

    async def _open_circuit(self, index: int) -> ConfigFlowResult:
        """A circuit's menu item (I8, decision F1): its form, the circuit kept in the flow."""
        self._circuit_index = index
        self._circuit_draft = None
        self._circuit_told = {}
        return await self.async_step_circuit()

    async def async_step_circuit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """One circuit's form — the one its menu item opened, else the first (the wizard, a
        problem to fix); a new one where "Add circuit" opened it. Its save replaces it in the
        list, or adds it; its tick removes it, never the only one (P-64). The rooms are VT's
        (I12.11): the only circuit takes every room and asks for none; with several, each lists
        its own — the first circuit's list starts as every room the new one does not take, as
        the rooms were all its; one left alone again lists none. I22.18: an unmixed floor's
        highest water above 55 °C is asked to be confirmed, naming the risk — the same answer
        submitted again confirms it, and it is kept with the value confirmed. W32: the circuit's
        own water, never stored in part (``circuit_water_error``); a floor given water of its own
        is told once what must protect it. A floor on a curve too steep for one is told once,
        and the slope kept (``steep_floor_slope``)."""
        user_input = self._own_units(user_input)  # I14.13
        errors: dict[str, str] = {}
        circuits = _circuit_list(self.options)
        index = self._circuit_index or 0
        new = index >= len(circuits)
        stored = None if new else circuits[index]
        current: dict[str, Any] = dict(stored) if isinstance(stored, Mapping) else {}
        removable = not new and len(circuits) > 1
        every_room = len(circuits) + (1 if new else 0) <= 1
        names = self._circuit_names()
        placeholders = {
            "name": circuit_label(current, index),
            "zone": "-",
            **hot_floor_placeholders(self._system_unit()),
            "lowest_water": lowest_water_text(self.options, self._system_unit()),
            "kept_slope": "-",
        }
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        found_rooms = rooms(hass)
        outside = outside_offered(hass, circuits, index, current)  # I14.8
        # I8.8c: the rooms' own devices offered at the advanced level, each with its room from
        # VT — and this circuit's stored ones VT no longer drives, to be refused at the save;
        # without the field, those stored are kept, their rooms as stored. None for the only
        # circuit: a room is split between circuits only.
        live = room_devices(hass) if _advanced(self.options) and not every_room else {}
        stored_zones = stored_device_zones(circuits)
        view = circuit_form_view(current)
        stale = {d: stored_zones[d] for d in view[CIRCUIT_DEVICES] if d not in live}
        offered = {**stale, **live} if live else {}
        devices = live or {**stored_zones, **room_devices(hass)}

        def fields_for(given: Mapping[str, Any]) -> set[str]:
            """The fields the form shows for ``given``, its rooms resolved as the form does."""
            fed = circuit_rooms(given, view, offered, found_rooms, every_room=every_room)
            return circuit_fields(self.options, given, every_room=every_room, fed=fed)

        if user_input is not None and user_input.get(REMOVE_CIRCUIT) and removable:
            # Its rooms go with it (I8, decision F4); one circuit left takes every room.
            self.options[CIRCUITS] = [*circuits[:index], *circuits[index + 1 :]]
            self.options.update(rooms_from_vt(self.options))
            self._circuit_index = self._circuit_draft = None
            return await self._after("circuit")
        elif user_input is not None:
            draft = {**view, **(self._circuit_draft or {})}
            shown = fields_for(draft)
            # W32: a question of the circuit's water left empty is no answer: the stored one must
            # not come back for it.
            emptied = {k: None for k in WATER_QUESTIONS if k in shown and not user_input.get(k)}
            user_input = {**user_input, **emptied}
            after = {**view, **user_input}
            if mixer_kind(draft) != mixer_kind(after):
                # W32: an excess shown for the mixer the circuit had says nothing of the new one,
                # which starts from its own first value.
                user_input.pop(WATER_EXCESS, None)
            if mixer_kind(view) != mixer_kind(after):  # nor does the one stored for it
                view.pop(WATER_EXCESS, None)
                current.pop(WATER_EXCESS, None)
            # W32: nor may a fixed water stay that the new kind cannot have: it is asked again.
            low, high = water_temperature_bounds(circuit_kind(after))
            for answers in (user_input, view, current):
                fixed = _plain_number(answers.get(WATER_TEMPERATURE))
                if fixed is not None and not low <= fixed <= high:
                    del answers[WATER_TEMPERATURE]
            self._circuit_draft = dict(user_input)
            if every_room:  # no room field: every room is its (I12.11)
                user_input = {k: v for k, v in user_input.items() if k not in (CIRCUIT_ZONES, AREA)}
            elif not offered:  # no field for them: the devices stored are kept (I8, A3)
                user_input = {**user_input, CIRCUIT_DEVICES: view[CIRCUIT_DEVICES]}
            # A sensor that is no temperature, a room the circuit cannot take, are refused
            # before they reveal anything (P-79); so is one of control's read-backs, as is a room's
            # device the form offers (I19.6).
            flow = entity_errors(self.hass, user_input, _CIRCUIT_ENTITY_FIELDS)  # type: ignore[attr-defined]
            asked = (*_CIRCUIT_ENTITY_FIELDS, *([CIRCUIT_DEVICES] if offered else []))
            flow = flow or read_back_used_error(self.options, user_input, asked)
            zones, zone_error, named = self._circuit_zones(
                user_input,
                circuits,
                index,
                devices,
                CIRCUIT_DEVICES if offered else CIRCUIT_ZONES,
                found_rooms=found_rooms,
                every_room=every_room,
            )
            # Rooms the emitter lists did not offer yet: shown again with them (I8, A2, F2).
            known = offered or devices  # as the form resolves them
            if every_room:
                added: set[str] = set()
            else:
                listed = set(fed_zones(draft, known)) if EMITTER_LISTS[0] in shown else set()
                added = set(fed_zones(user_input, known)) - listed
            after = {**view, **user_input}
            revealed = fields_for(after) - shown
            if not flow and not zone_error and (revealed or added):
                # The type or the flow sensor revealed fields: shown again with them (I8, A2).
                return await self._async_form(
                    step_id="circuit",
                    data_schema=circuit_schema(
                        self.options,
                        view,
                        user_input,
                        names=names,
                        removable=removable,
                        devices=offered,
                        rooms=found_rooms,
                        every_room=every_room,
                        outside=outside,
                    ),
                    description_placeholders=placeholders,
                )
            shown = fields_for(after) | {CIRCUIT_NAME, *([OUTSIDE_BOILER] if outside else [])}
            shown |= emptied.keys()  # W32: hidden now, but emptied by the user: not as stored
            circuit_id = current.get("id") or _new_circuit_id(circuits)
            kept = without_other_kinds_answers(current, after, shown)  # W32
            circuit = circuit_from_input(user_input, str(circuit_id), kept, shown)
            circuit |= zones
            fed = circuit_rooms(circuit, circuit, {}, found_rooms, every_room=every_room)
            circuit = without_stale_floor(circuit, fed, every_room=every_room)  # W32
            if water_asked(self.options) or circuit_kind(circuit) is CircuitControl.MIXING_VALVE:
                circuit = with_own_slopes(circuit, fed)
            circuit = with_hot_floor_confirmed(circuit, current)  # I22.18
            if flow:
                errors = flow
            elif zone_error:
                errors = zone_error
                placeholders["zone"] = named
            elif (
                circuit["control"] == CircuitControl.PASSIVE_FIXED
                and "fixed_temperature" not in circuit
            ):
                errors["fixed_temperature"] = "fixed_temperature_missing"
            elif underfloor_error := circuit_underfloor_error(circuit):
                errors = underfloor_error
            elif water_error := circuit_water_error(  # W32
                self.options, circuit, fed, every_room=every_room
            ):
                errors = water_error
            elif mixing_error := circuit_mixing_error(
                hass, self.options, circuit, [c for i, c in enumerate(circuits) if i != index]
            ):
                errors = mixing_error
            elif second_error := circuit_second_error(  # W32: a circuit the boiler mixes
                hass, self.options, circuit, [c for i, c in enumerate(circuits) if i != index]
            ):
                errors = second_error
            elif reads_error := circuit_reads_second_error(  # W32: ... another circuit does so
                self.options, circuit, [c for i, c in enumerate(circuits) if i != index], shown
            ):
                errors = reads_error
            elif return_error := circuit_return_error(
                hass, self.options, circuit, [c for i, c in enumerate(circuits) if i != index]
            ):
                errors = return_error
            elif alarm_error := circuit_alarm_error(circuit):
                errors = alarm_error
            else:
                steep_slope = steep_floor_slope(self.options, circuit, fed)
                if steep_slope is not None:  # stored where this save goes in: kept, or before
                    placeholders["kept_slope"] = number_text(steep_slope, 2)
                    circuit[FLOOR_SLOPE_CONFIRMED] = steep_slope
                warnings, about = circuit_warnings(
                    self.options, circuit, current, shown, steep_slope
                )
                if warnings_new(about, self._circuit_told):
                    # Warnings, not refusals: the same answers submitted again are saved.
                    self._circuit_told = {**self._circuit_told, **about}
                    errors = warnings
            if not errors:
                if hot_floor_to_confirm(circuit):  # confirmed: kept, with the value confirmed
                    circuit[MAX_FLOW_CONFIRMED] = circuit["max_flow"]
                if new:
                    if len(circuits) == 1 and isinstance(circuits[0], Mapping):
                        circuits[0] = _first_takes_the_rest(circuits[0], circuit, found_rooms)
                    circuits.append(circuit)
                else:
                    circuits[index] = circuit
                self.options[CIRCUITS] = circuits
                self._circuit_index = self._circuit_draft = None
                self._circuit_told = {}
                return await self._after("circuit")
        return await self._async_form(
            step_id="circuit",
            data_schema=circuit_schema(
                self.options,
                view,
                user_input or self._circuit_draft,
                names=names,
                removable=removable,
                devices=offered,
                rooms=found_rooms,
                every_room=every_room,
                outside=outside,
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _circuit_zones(
        self,
        user_input: Mapping[str, Any],
        circuits: Sequence[Any],
        index: int,
        devices: Mapping[str, str],
        devices_field: str,
        *,
        found_rooms: Sequence[str] = (),
        every_room: bool = False,
    ) -> tuple[dict[str, Any], dict[str, str], str]:
        """A circuit's rooms as answered (I8, decisions F2 and F4): those picked whole, an
        area's added — the shortcut filled in at the save, of VT's rooms —, those of the devices
        picked (I8.8c; ``devices``: each device's room), and of them those with underfloor and
        with convectors; with the problem the answer has, and the rooms or devices it names — a
        device's on ``devices_field``, the field that shows them. The only circuit lists no room
        (I12.11): every room is its; of them, its emitter lists. Refused: a room that is none of
        VT's rooms now (``found_rooms``) nor listed by the circuit already — one VT has not
        handed over yet stays —, one built on the boiler's own thermostat (X5.19), one another
        circuit feeds — a room may be in two only by its devices —, one in both emitter lists; a
        device of no room, one another circuit lists, one of a room picked whole too."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        if every_room:
            lists: dict[str, Any] = {}
            for key in EMITTER_LISTS:
                if listed := [str(z) for z in _listed(user_input.get(key))]:
                    lists[key] = listed
            if set(lists.get("underfloor", ())) & set(lists.get("convectors", ())):
                return lists, {"underfloor": "emitter_twice"}, "-"
            return lists, {}, "-"
        stored = circuits[index] if index < len(circuits) else None
        held_now = stored.get(CIRCUIT_ZONES) if isinstance(stored, Mapping) else None
        before = {str(z) for z in _listed(held_now)}
        whole = [str(z) for z in _listed(user_input.get(CIRCUIT_ZONES))]
        chosen = [str(d) for d in _listed(user_input.get(CIRCUIT_DEVICES))]
        by_zone: dict[str, list[str]] = {}
        for device in chosen:
            if device in devices:
                by_zone.setdefault(devices[device], []).append(device)
        area = user_input.get(AREA)
        for zone in rooms_in_area(hass, str(area)) if area else []:
            if zone not in whole and zone not in by_zone:
                whole.append(zone)
        picked = fed_zones({CIRCUIT_ZONES: whole, CIRCUIT_DEVICES: chosen}, devices)
        lists = {CIRCUIT_ZONES: picked}
        if by_zone:
            lists[CIRCUIT_DEVICES] = by_zone
        for key in EMITTER_LISTS:
            listed = [str(z) for z in _listed(user_input.get(key)) if z in picked]
            if listed:
                lists[key] = listed
        others = [c for i, c in enumerate(circuits) if i != index and isinstance(c, Mapping)]
        split = stored_device_zones(others)
        held = {str(z) for c in others for z in _listed(c.get(CIRCUIT_ZONES))}
        held_whole = held - set(split.values())

        def named(entities: Sequence[str]) -> str:
            return ", ".join(room_name(hass, e) for e in entities)

        if strange := [z for z in whole if z not in found_rooms and z not in before]:
            return lists, {CIRCUIT_ZONES: "zone_not_room"}, named(strange)
        if unknown := [d for d in chosen if d not in devices]:
            return lists, {devices_field: "device_not_in_zone"}, named(unknown)
        thermostat = zones_on_boiler_thermostat(hass, picked, boiler_side_entities(self.options))
        if thermostat:
            # X5.19: it would ask for heat whenever the flame burns.
            return lists, {CIRCUIT_ZONES: "zone_on_boiler_thermostat"}, named(thermostat)
        if shared := [z for z in whole if z in held]:
            return lists, {CIRCUIT_ZONES: "zone_in_another_circuit"}, named(shared)
        if both := [z for z in whole if z in by_zone]:
            return lists, {devices_field: "zone_whole_and_devices"}, named(both)
        if shared := [z for z in by_zone if z in held_whole]:
            return lists, {devices_field: "zone_in_another_circuit"}, named(shared)
        if taken := [d for d in chosen if d in split]:
            return lists, {devices_field: "device_in_another_circuit"}, named(taken)
        if set(lists.get("underfloor", ())) & set(lists.get("convectors", ())):
            return lists, {"underfloor": "emitter_twice"}, "-"
        return lists, {}, "-"

    def _circuit_names(self) -> list[str]:
        """Names a circuit may take (I8, decision F2): Home Assistant's areas and the rooms'."""
        hass: HomeAssistant = self.hass  # type: ignore[attr-defined]
        areas = [area.name for area in ar.async_get(hass).async_list_areas()]
        return [*areas, *(room_name(hass, room) for room in rooms(hass))]


class _ControlSteps(_Steps):
    """The control steps, shared by the setup — where control is set up in the wizard (I6,
    decision 11) — and the options. The setup has no stored control and nothing to hand back:
    its hooks say so."""

    hass: HomeAssistant  # the flow's, from Home Assistant's flow classes
    _contact_asked_for: str | None = None  # the new relay whose tick was asked again (PB-45)

    async def async_step_interface(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The "Boiler interface" item (I8, decision D2): its form follows the connection, and
        shows itself again with the fields an answer revealed (decision A2) — a gateway topology
        reveals what is wired to its thermostat terminals. While a hand-back is owed, or control
        holds the boiler, what the hand-back goes through cannot change (PB-09)."""
        gateways, loaded = gateways_set_up(self.hass)
        errors: dict[str, str] = {}
        draft = self._interface_draft or {}
        if user_input is not None:
            user_input = {
                key: value.strip() if key in ALL_TOPIC_KEYS and isinstance(value, str) else value
                for key, value in user_input.items()
            }
            shown = interface_fields(self.options, draft, gateways=len(gateways))
            revealed = set(interface_fields(self.options, user_input, gateways=len(gateways)))
            self._interface_draft = dict(user_input)
            if revealed - set(shown):
                return await self._async_form(
                    step_id=INTERFACE,
                    data_schema=interface_schema(self.options, user_input, gateways),
                )
            errors = (
                interface_error(self.options, user_input, gateways, loaded)
                or entity_errors(self.hass, user_input, INTERFACE_ENTITY_FIELDS)
                or control_entity_hot_water_error(self.options, user_input, INTERFACE_ENTITY_FIELDS)
                or read_back_used_error(self.options, user_input, INTERFACE_ENTITY_FIELDS)
                or restart_indicator_error(
                    self.hass, user_input, self._stored_control().get("restart_entity")
                )
            )
            blocker = await self._async_hand_back_blocker()
            if not errors and blocker and self._changes_hand_back(user_input, shown, blocker):
                errors = {"base": blocker}
            if not errors:
                apply_interface(self.options, user_input, gateways)
                self._interface_draft = None
                return await self._after(INTERFACE)
        return await self._async_form(
            step_id=INTERFACE,
            data_schema=interface_schema(self.options, user_input or draft, gateways),
            errors=errors,
        )

    def _changes_hand_back(
        self, user_input: dict[str, Any], shown: vol.Schema | Collection[str], blocker: str
    ) -> bool:
        """Whether the answer changes how the boiler is given back, or what judges it, while
        ``blocker`` holds (PB-09). A field the form shows but the answer leaves out was cleared:
        the frontend leaves an emptied optional field out."""
        if isinstance(shown, vol.Schema):
            shown = {str(marker) for marker in shown.schema}
        current = self._stored_control()
        return any(
            _hand_back_answer(user_input, key) != _hand_back_answer(current, key)
            for key in fixed_keys(current.get("write_path"), owed=blocker == HAND_BACK_PENDING)
            if key in shown
        )

    # --- control: its five items (I8, decision H), each one form saved to the menu

    async def _path_errors(self, user_input: Mapping[str, Any]) -> dict[str, str]:
        """What the write path answered still needs, or may not do now (a hand-back owed)."""
        path = user_input["write_path"]
        current = self._stored_control().get("write_path")
        blocker = await self._async_hand_back_blocker()
        errors = control_error(dict(user_input), self.options)
        if (
            path not in (NO_CONTROL, current)
            and blocker
            and errors.get("base") == ("interface_not_answered")
        ):
            # What the hand-back goes through cannot change now: said first, before what the
            # new path would still need (I8, decision D2).
            errors = {"write_path": blocker}
        if not errors and path == WritePath.OTGW_MQTT and not mqtt_set_up(self.hass):
            errors = {"base": "mqtt_not_set_up"}  # the commands would go nowhere (P-69)
        if not errors and path not in (NO_CONTROL, current) and blocker:
            # "No control" stays possible: the hand-back goes through the old path, retried
            # by a unit that only hands back.
            errors = {"write_path": blocker}
        return errors

    async def _control_path(self) -> ConfigFlowResult | None:
        """A control item opened (I8, decision H): the write path's own checks first — made
        until now at the chain's first step —, the path applied; ``None`` where all is well,
        else the step that shows the problem or picks the path."""
        path = control_path(self.options)
        if path is None or await self._path_errors({"write_path": path}):
            return await self._goto("control")
        if _mapping(self.options.get(CONTROL)).get("write_path") != path:
            apply_control(self.options, {"write_path": path})
        return None

    async def async_step_control(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The "Control device" item. The connection decides the write path (I8, decision B7):
        only an entry made before the question picks it. Otherwise the step asks nothing — the
        read-backs are boiler signals (I8.5b) — and goes on to the path's own form; a problem
        is shown where it can be fixed."""
        fixed = connection_path(self.options)
        if user_input is None and fixed is not None:
            user_input = {}
        if user_input is not None:
            if fixed is not None:
                user_input = {**user_input, "write_path": fixed}
            path = user_input["write_path"]
            errors = await self._path_errors(user_input)
            if errors and fixed is not None:
                # Nothing asked here: the problem goes where it can be fixed, else it is said.
                code = next(iter(errors.values()))
                target = _CONTROL_PROBLEM_STEPS.get(code)
                if target is not None and hasattr(self, f"async_step_{target}"):
                    self._problem = (target, {"base": code})
                    return await self._goto(target)
                errors = {"base": code}
            if errors:
                return await self._async_form(
                    step_id="control", data_schema=control_schema(self.options), errors=errors
                )
            apply_control(self.options, user_input)
            if path == NO_CONTROL:
                return await self._after("control")
            if path == WritePath.RELAY:
                return await self._goto("control_relay")
            if path == WritePath.ENTITY:
                return await self._goto("control_entity")
            # The gateway and the firmware's topics are the interface's (I8, decision D2): no
            # device form — a problem for control shows on the curve's.
            problem = self._problem
            if problem is not None and _problem_shown_on(problem[0], "control_curve"):
                return await self._goto("control_curve")
            return await self._after("control")
        return await self._async_form(step_id="control", data_schema=control_schema(self.options))

    async def async_step_control_entity(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The writable entity's form; it shows itself again with the fields an answer reveals
        — the hand-back method's own, the heating switch's write type (I8, decisions A2, H1)."""
        user_input = self._own_units(user_input)  # I14.13
        errors: dict[str, str] = {}
        if user_input is not None:
            shown = entity_form_fields(self.options, self._entity_draft or {})
            self._entity_draft = dict(user_input)
            # A write type the connection fixes is judged as the device fixes it, whatever is
            # stored: it is not asked, and the save stores it.
            user_input = {**user_input, **fixed_write_types(self.options)}
            grid = read_grid(self.hass, user_input["setpoint_entity"])
            found = (
                entities_not_in_home_assistant(self.hass, user_input, TARGET_ENTITY_FIELDS)
                or entity_errors(self.hass, user_input, TARGET_ENTITY_FIELDS)
                or targets_used_by_zone(self.hass, user_input)  # PB-54
                or targets_through_cloud(self.hass, user_input)
                or control_entity_hot_water_error(self.options, user_input, TARGET_ENTITY_FIELDS)
                or read_back_used_error(self.options, user_input, TARGET_ENTITY_FIELDS)
            )
            if found:
                errors = found
            elif temperature_unit_of(self.hass, user_input["setpoint_entity"]) is False:
                errors = {"setpoint_entity": "setpoint_unit_not_supported"}
            elif grid is not None and grid.too_coarse:
                # A value rounded to so coarse a step could read back as ignored (P-15).
                errors = {"setpoint_entity": "setpoint_step_too_coarse"}
            elif entity_form_fields(self.options, user_input) - shown:
                # Fields the answer revealed: shown again with them, nothing saved (A2).
                return await self._async_form(
                    step_id="control_entity",
                    data_schema=control_entity_schema(self.options, user_input),
                )
            else:
                errors = control_details_error(
                    user_input, read_bounds(self.hass, user_input["setpoint_entity"])
                )
            if not errors and user_input.get("hand_back") == HandBack.VALUE:
                candidate = copy.deepcopy(self.options)
                apply_control_details(candidate, user_input)
                if hand_back_value_problem(candidate, "hand_back_value_above_max"):
                    # Never clamped: a clamped value would mean something else to the device.
                    errors = {"hand_back_value": "hand_back_value_above_max"}
            blocker = await self._async_hand_back_blocker()
            if (
                not errors
                and blocker
                and self._changes_hand_back(
                    user_input, control_entity_schema(self.options, user_input), blocker
                )
            ):
                errors = {"base": blocker}
            if not errors:
                apply_control_details(self.options, user_input)
                self._entity_draft = None
                return await self._after("control")
        return await self._async_form(
            step_id="control_entity",
            data_schema=control_entity_schema(self.options, user_input or self._entity_draft),
            errors=errors,
        )

    async def async_step_control_relay(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The relay and its own settings (R2, R3): refused in the form where the relay is no
        switch or boiler thermostat entity, cannot be set to heat and off, is driven by a VT
        zone, belongs to the boiler's gateway integration or to VT, or has another role; a
        declared timer needs its length, 10 min at least (K4.2). What the hand-back goes
        through — the relay and its rest state — cannot change while a hand-back is owed or
        control holds the relay. The form shows itself again with the fields an answer reveals
        (I8, decisions A2, H1)."""
        step_id = "control_relay"
        schema = control_relay_schema(self.options, user_input or self._relay_draft)
        errors: dict[str, str] = {}
        if user_input is not None:
            shown = relay_form_fields(self.options, self._relay_draft or {})
            self._relay_draft = dict(user_input)
            problem = relay_entity_error(self.hass, self.options, user_input.get(RELAY_ENTITY))
            if problem is not None:
                errors = {RELAY_ENTITY: problem}
            elif relay_form_fields(self.options, user_input) - shown:
                # Fields the answer revealed: shown again with them, nothing saved (A2).
                return await self._async_form(step_id=step_id, data_schema=schema)
            elif self._contact_to_confirm(user_input):
                errors = {"relay_is_separate_contact": "relay_contact_confirm_again"}
            elif user_input.get("relay_off_timer") == RelayTimer.MINUTES:
                length = user_input.get(RELAY_TIMER_MIN)
                if length in (None, ""):
                    errors = {RELAY_TIMER_MIN: "relay_off_timer_min_missing"}
                elif float(length) * 60.0 < TIMER_MIN_S:
                    # Decided by the user 2026-10-03 (K4.2): a shorter timer would start the
                    # boiler again at every lapse.
                    errors = {RELAY_TIMER_MIN: "relay_off_timer_min_short"}
            blocker = await self._async_hand_back_blocker()
            if not errors and blocker and self._changes_hand_back(user_input, schema, blocker):
                errors = {"base": blocker}
            if not errors:
                apply_control_relay(self.options, user_input)
                self._relay_draft = None
                return await self._after("control")
        return await self._async_form(step_id=step_id, data_schema=schema, errors=errors)

    def _contact_to_confirm(self, user_input: Mapping[str, Any]) -> bool:
        """PB-45: the separate-contact tick declares one entity's contact. Where the relay
        changes from a stored one with the tick kept, the step asks once more, so a declaration
        about the old relay does not carry over to the new one."""
        stored = self.options.get(CONTROL, {}).get(RELAY_ENTITY)
        relay = user_input.get(RELAY_ENTITY)
        if not stored or relay == stored or user_input.get("relay_is_separate_contact") is not True:
            return False
        if self._contact_asked_for == relay:
            return False
        self._contact_asked_for = relay if isinstance(relay, str) else None
        return True

    async def async_step_control_curve(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The "Heating curve" item (I8, decision H2)."""
        user_input = self._own_units(user_input)  # I14.13
        if (elsewhere := await self._control_path()) is not None:
            return elsewhere
        errors: dict[str, str] = {}
        if user_input is not None:
            bounds = self._setpoint_bounds()
            highest = highest_water_of(self.options)  # the circuit's (I8, decision F2)
            if _outside(user_input["hard_min"], bounds):
                errors["hard_min"] = "limits_outside_entity_range"
            elif _outside(highest, bounds):
                errors["base"] = "highest_outside_entity_range"
            elif problems := self._curve_problems(user_input):
                field, key = problems[0]
                errors[field] = key
            elif off_too_close_in(self.options, user_input["hard_min"]):
                # P-25, at both levels: "off" as a low setpoint next to the lowest water.
                errors["hard_min"] = "off_setpoint_not_below_hard_min"
            elif self._lowest_above_max(user_input):
                errors["hard_min"] = "hard_min_above_max"
            elif (blocker := await self._async_hand_back_blocker()) and self._changes_hand_back(
                user_input, ("hard_min",), blocker
            ):
                # PB-09: an owed hand-back wrote the lowest first and is judged by it.
                errors["hard_min"] = blocker
            else:
                apply_control_curve(self.options, user_input)
                return await self._after("control_curve")
        return await self._async_form(
            step_id="control_curve",
            data_schema=control_curve_schema(self.options),
            errors=errors,
            description_placeholders=water_limits(self.options, self._system_unit()),
        )

    async def async_step_control_behaviour(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The "Link with Versatile Thermostat" item (I8, decision H3; I15.4): VT's helper and
        its two thresholds."""
        if (elsewhere := await self._control_path()) is not None:
            return elsewhere
        errors: dict[str, str] = {}
        schema = control_behaviour_schema(self.options, vt_threshold_entities(self.hass))
        if user_input is not None:
            if (helper := vt_helper_error(self.hass, user_input.get(VT_HELPER))) is not None:
                errors[VT_HELPER] = helper
            elif found := vt_threshold_errors(self.hass, user_input) or read_back_used_error(
                self.options, user_input, BEHAVIOUR_ENTITY_FIELDS
            ):
                errors = found
            else:
                apply_control_behaviour(self.options, user_input)
                return await self._after("control_behaviour")
        return await self._async_form(
            step_id="control_behaviour",
            data_schema=schema,
            errors=errors,
        )

    def _curve_problems(self, user_input: dict[str, Any]) -> list[tuple[str, str]]:
        """X5.8 (P-68) at both levels, on the stored curve (its slope and shift the Boiler
        page's, I14.12) with the lowest water temperature as entered."""
        return curve_problems(stored_curve(self.options), float(user_input["hard_min"]))

    def _lowest_above_max(
        self, user_input: dict[str, Any], apply: Any = apply_control_curve
    ) -> bool:
        """PB-26: the lowest water temperature above a circuit's or the boiler's maximum, which
        the hand-back would send first — with the answers ``apply`` takes, the options as they
        stand otherwise."""
        candidate = copy.deepcopy(self.options)
        apply(candidate, user_input)
        control = control_of(candidate)
        return control is not None and lowest_above_max(control.loop.control)

    async def async_step_control_alarms(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The "Alarm reactions" item (I8, decision H5)."""
        if (elsewhere := await self._control_path()) is not None:
            return elsewhere
        if user_input is not None:
            apply_control_alarms(self.options, user_input)
            return await self._after("control_alarms")
        return await self._async_form(
            step_id="control_alarms", data_schema=control_alarms_schema(self.options)
        )


class SmartBoilerConfigFlow(_ControlSteps, ConfigFlow, domain=DOMAIN):
    VERSION = 1
    # 2: the options 0.2.1 removed are gone; 3: a control section without the lowest water
    # temperature keeps 25 °C; 4: the "add water" threshold replaces the low-pressure limits, and
    # alarm reactions no longer offered go; 5: the high-pressure limits have no default, and an
    # entry from before keeps those it ran with; 6: the design outdoor temperature is one value,
    # the building's, the curve's moved there; 7: the comfort correction, then on by default, stays
    # off in a control section that never stored it; 8: the curve's room temperature, now Auto
    # by default, stays Manual where a curve stored no mode; 9: the reference room is gone, its
    # settings with it; 10: foreign heat is gone, the zones' sources and the hold time with it;
    # 11: the zones' emitter output and exponent and "near room temperature" go; 12: the curve's
    # "correction range" goes, a narrower one becoming the correction's limit; 13: the floor
    # area, insulation and thermal mass go, an entered loss coefficient becoming the design load
    # it gives; 14: "room temperature only" reads as monitoring only; 15: the OTGW firmware's
    # topics are stored once, with the connection; 16: a gateway's "monitor mode" topology is
    # the control mode monitoring only (see async_migrate_entry); 24: the frost settings go
    # (I12.10: frost protection is VT's); 25: the zones' section goes, the only circuit takes
    # every room (I12.11: the rooms are VT's); 26: the modulation cap's tick and value go (I14.3);
    # 27: the monitor's values that lost their fields go (I14.14).
    # 28: the curve is its slope and shift, the building and the fallback setpoint go (I14.11).
    # 29: a control section that sets the water and holds no slope gets the default (I14.12).
    # 30: each default the evidence changed moves where the entry kept the old one.
    # 31: the freshness limits and the Boiler page's sidebar settings go (I15.4).
    # 32: the Boiler page's switch is the setting "Boiler page in the sidebar", its choice kept.
    # 33: the option "your heat hot water now script or button" goes (I22.4, agent A).
    # 34: the comfort correction, not offered in this version, is stored off (I22, agent G).
    # 35: the outdoor cut-off, on by default — nothing written; an entry with control set up is
    # told once by a repair issue (W33-D2).
    # 36: the return by itself after another controller goes, with both its options: the latch's
    # repair issue restores control (the owner, 2026-12-25).
    MINOR_VERSION = 36

    def __init__(self) -> None:
        self.options: dict[str, Any] = {}
        self._title = DEFAULT_NAME
        self._confirmed = set()
        self._changed = []
        self._at_menu = None
        self._panel_drafts = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SmartBoilerOptionsFlow()

    # I7: the connection, the mode, the name and the level come first — they decide what follows;
    # then the menu, in this order (I15.4: "General" — the name and the level — first), each
    # section shown where it applies.
    SECTIONS = ("name", *SECTIONS)

    def _next_after(self, step: str) -> str:
        if step == "connection" and self._mode_due:
            return "mode"
        if step == "mode" and "name" not in self._confirmed:
            return "name"
        return "menu"

    def _missing(self) -> list[str]:
        """The sections the entry needs (I14.4: ``SETUP_FIRST``), shown and not confirmed yet."""
        return [
            section
            for section in self.SECTIONS
            if section in SETUP_FIRST
            and section_shown(self.options, section)
            and section not in self._confirmed
        ]

    def _later(self) -> list[str]:
        """I14.4: the other sections shown and not confirmed yet — they may be finished later,
        in the options."""
        return [
            section
            for section in self.SECTIONS
            if section not in SETUP_FIRST
            and section_shown(self.options, section)
            and section not in self._confirmed
        ]

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The setup opens with how the boiler is connected (I6) — once the device files are
        read: what each connection can do comes from them (T4)."""
        await async_read_device_files(self.hass)
        return await self.async_step_connection()

    async def async_step_name(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._title = user_input["name"]
            self.options[LEVEL] = user_input[LEVEL]
            self.options[SIDEBAR_PAGE] = bool(user_input.get(SIDEBAR_PAGE, True))
            return await self._after("name")
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "device", [DOMAIN]
        )
        name = texts.get(f"component.{DOMAIN}.device.{DEFAULT_NAME_KEY}.name") or DEFAULT_NAME
        current = {"name": self._title, **self.options} if "name" in self._confirmed else {}
        return self.async_show_form(step_id="name", data_schema=user_schema(current, name))

    async def async_step_menu(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The setup's menu (I7): every section that applies, then "Create" once those the entry
        needs have been confirmed (I14.4) and the whole passes the check — else "Configuration
        incomplete", the description naming what is left or what to fix; the sections that may
        wait are named too."""
        missing = self._missing()
        problem = None if missing else validate_problem(self.options)
        if missing:
            state = await self._async_menu_text("left", missing)
        elif problem is not None:
            state = await self._async_menu_text("fix", [section_of(self._problem_step(*problem))])
        elif later := self._later():
            state = await self._async_menu_text("ready_later", later)
        else:
            state = await self._async_menu_text("ready")
        shown = [
            item
            for section in self.SECTIONS
            if section_shown(self.options, section)
            for item in menu_items(self.options, section)
        ]
        if missing or problem is not None:
            last = ["incomplete"]
        else:  # I14.4: "Create" now, or on to the sections that may wait
            last = ["incomplete", "finish"] if self._later() else ["finish"]
        return self.async_show_menu(
            step_id="menu",
            menu_options=[*shown, *last],
            description_placeholders={
                "state": state,
                "guide": guide_link(self.hass.config.language),
                **circuit_placeholders(self.options),
            },
        )

    async def async_step_incomplete(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The first section the entry needs not confirmed yet; with none, the step with the
        problem the check found; then the first that may wait (I14.4)."""
        missing = self._missing()
        if missing:
            return await self._goto(missing[0])
        if validate_problem(self.options) is None and (later := self._later()):
            return await self._goto(later[0])
        return await self.async_step_finish()

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The entry, made (I14.4): the sections left for later kept, so a repair leads to them;
        where VT runs already, the dialog says to reload it (VT hands its thermostats over only
        when it starts them). A control section that sets the water gets its default slope
        stored (I14.12)."""
        problem = validate_problem(self.options)
        if problem is not None:
            return await self._back_to_problem(*problem)
        options = with_default_curve(self.options, rooms(self.hass))
        if later := self._later():
            options[SETUP_LEFT] = later
        return self.async_create_entry(
            title=self._title,
            data={},
            options=options,
            description="reload_vt" if reload_hint_due(self.hass) else None,
        )


def options_to_edit(stored: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The options a settings window edits, made from those stored, and the stored sections of
    another shape. PB-06: such a section is edited from empty, so its step and the menu can
    show; the save first sends the user to that step, with its reason — nothing of it is
    dropped unseen. I8.7c: the zones are the circuits' — an entry from before is edited so (F4);
    and the rooms are VT's (I12.11): no zones' section, the only circuit lists none."""
    options = copy.deepcopy(dict(stored))
    unreadable = [key for key in SECTION_CODES if not section_fits(key, options.get(key))]
    for key in unreadable:
        options[key] = [] if key == CIRCUITS else {}
    if (moved := zones_on_circuits(options)) is not None:
        options.update(moved)
    return rooms_from_vt(options), unreadable


def left_since_setup(options: Mapping[str, Any], confirmed: Collection[str] = ()) -> list[str]:
    """I14.4: the sections left since the setup that the menu shows and ``confirmed`` does not
    hold — one an earlier version named otherwise under its name now (I15.4), one it no longer
    has not at all."""
    stored = options.get(SETUP_LEFT)
    named = [str(section) for section in (stored if isinstance(stored, list) else [])]
    return [
        section
        for section in dict.fromkeys(_LEFT_RENAMED.get(name, name) for name in named)
        if section in SECTIONS and section_shown(options, section) and section not in confirmed
    ]


class SmartBoilerOptionsFlow(_ControlSteps, OptionsFlow):
    """A menu of sections, each returning to it; "Save and finish" saves them together (I7)."""

    _MENU = "init"
    _CATEGORY = "options"

    def __init__(self) -> None:
        self._confirmed = set()
        self._changed = []
        self._at_menu = None
        self._options: dict[str, Any] | None = None
        self._first: dict[str, Any] = {}  # the options as this flow first made them
        self._opened_with: dict[str, Any] = {}  # the stored options it made them from (I19.7)
        # Blockers the edit would add to control, awaiting confirmation; confirmed: saved anyway.
        self._blocking: list[str] = []
        self._blocking_confirmed = False
        # I11.1: the wish to control answered in "Control mode", applied at "Save and finish";
        # the blockers that refused switching it on.
        self._wish: bool | None = None
        self._on_refused: list[str] = []
        # Stored sections of another shape, each shown first at the save (PB-06).
        self._unreadable: list[str] = []
        # The new relay whose separate-contact tick was asked again (PB-45).
        self._contact_asked_for: str | None = None
        self._panel_drafts = {}

    @property
    def options(self) -> dict[str, Any]:  # type: ignore[override]
        if self._options is None:
            self._opened_with = copy.deepcopy(dict(self.config_entry.options))
            options, self._unreadable = options_to_edit(self._opened_with)
            self._options = options
            self._first = copy.deepcopy(options)
        return self._options

    def _changed_meanwhile(self) -> bool:
        """I19.7: whether the stored options differ from those this window opened with. Its
        save stores its copy whole, so it would undo what was stored meanwhile — a renamed
        entity the plugin followed, a repair's answer, the Boiler page's save or another
        window's. The same options written again, or a change undone, are no change."""
        _ = self.options  # made at first use, keeping what they were made from
        return dict(self.config_entry.options) != self._opened_with

    async def _async_stop_changed_meanwhile(self) -> ConfigFlowResult:
        """I19.7: nothing of this window's copy is saved. Control switched off in it is still
        switched off — off is never refused nor lost (I11.1, O1); on is not switched: it is
        judged against the options a save stores, and none is."""
        if self._wish is not False:
            self._wish = None
            return self.async_abort(reason=CHANGED_MEANWHILE)
        await self._async_apply_wish()  # off: never refused
        return self.async_abort(reason=CHANGED_MEANWHILE_SWITCHED)

    def _next_unreadable(self) -> str | None:
        """The next stored section of another shape not shown yet (PB-06)."""
        _ = self.options  # made at first use, finding them
        return self._unreadable.pop(0) if self._unreadable else None

    def _stored_control(self) -> Mapping[str, Any]:
        """The stored control section as control runs it — the connection's MQTT topics (I8.4b)
        and the signals' read-backs (I8.5b) in it; one of another shape reads as none (PB-06)."""
        current = control_with_inputs(self.config_entry.options)
        return current if isinstance(current, Mapping) else {}

    def _next_after(self, step: str) -> str:
        if step == "connection" and self._mode_due:
            return "mode"
        return "init"

    async def _async_hand_back_blocker(self) -> str | None:
        """Why what the hand-back goes through must not change now: it has not reached the
        boiler yet, or control holds the boiler — its hand-back must go through the device
        that has it, which the user gets by switching control off first. With the entry not
        running — its setup failed, say — its store tells: the next start makes what the last
        run left owed through what the options say then."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if coordinator is None:
            return HAND_BACK_PENDING if await self._async_owed_in_store() else None
        found = (getattr(coordinator, name, None) for name in ("control", "hand_back_unit"))
        units = [unit for unit in found if unit is not None]
        if any(unit.hand_back_owed for unit in units):
            return HAND_BACK_PENDING
        if any(unit.holding for unit in units):
            return "control_holds_boiler"
        return None

    async def _async_owed_in_store(self) -> bool:
        """What the entry's stored control state says, read as at setup: one that cannot be
        read owes a hand-back wherever control is configured."""
        from homeassistant.helpers.importlib import async_import_module

        await async_import_module(self.hass, f"{__package__}.coordinator")
        from .coordinator import async_read_control_state

        entry = self.config_entry
        read = await async_read_control_state(self.hass, entry.entry_id, entry.options)
        return read.owed

    def _saves_another_hand_back(self, *, owed: bool) -> bool:
        """Whether the options to be saved change what a hand-back goes through or what judges
        it: the path, what it writes to, the gateway or its topics, the read-backs, the write
        types, the device's timeout, and with a hand-back owed the lowest water temperature
        (P-12, PB-09). Taking control out changes nothing: the options that took the boiler
        still hand it back, through a unit that only does that."""
        return self._hand_back_change(owed=owed) is not None

    def _hand_back_change(self, *, owed: bool) -> str | None:
        """The first answer ``_saves_another_hand_back`` finds changed; ``None`` where none is.
        The MQTT topics are the connection's (I8.4b) and the read-backs the signals' (I8.5b),
        read with the section as control runs it."""
        new = control_with_inputs(self.options)
        if not isinstance(new, Mapping) or not new.get("write_path"):
            return None  # control taken out (its interface answers may stay): nothing changes
        current = self._stored_control()
        keys = ["write_path", *fixed_keys(new.get("write_path"), owed=owed)]
        return next(
            (k for k in keys if _hand_back_answer(new, k) != _hand_back_answer(current, k)), None
        )

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The menu (I7): "General" first — the level of detail (I15.4, the owner's decision
        6) —, the sections that apply in their order (``SECTIONS``), then "Save and finish"; the
        description names the sections changed in this flow — closing the window discards them.
        Started by the Boiler page's save (``PAGE_START``), the page's own form instead
        (I14.12). The device files are read first, once per run: what each connection can do
        comes from them (T4)."""
        await async_read_device_files(self.hass)
        if user_input == PAGE_START:
            return await self.async_step_page()
        # At the simple level, say when hidden advanced settings are still active.
        menu = ["level_hidden" if has_hidden_advanced(self.options) else "level"]
        menu += [
            item
            for section in SECTIONS
            if section_shown(self.options, section)
            for item in menu_items(self.options, section)
        ]
        menu.append("save")
        if self._changed and self.options != self._first:
            changes = await self._async_menu_text("changed", self._changed)
        else:
            changes = await self._async_menu_text("unchanged")
        if left := self._left():  # I14.4: what the setup left for later
            changes = f"{changes}\n\n{await self._async_menu_text('left_since_setup', left)}"
        self._menu_shown()
        return self.async_show_menu(
            step_id="init",
            menu_options=menu,
            description_placeholders={
                "changes": changes,
                "guide": guide_link(self.hass.config.language),
                **circuit_placeholders(self.options),
            },
        )

    async def _async_now(self, step_id: str) -> str:
        """I15.4 (the owner's decision 8): what the running plugin sees now, for the form
        ``step_id`` — one line, in Home Assistant's language and unit; nothing while it does not
        run, or for a form that only confirms."""
        from .settings_state import async_state_line

        coordinator = getattr(self.config_entry, "runtime_data", None)
        if coordinator is None:
            return ""
        return await async_state_line(self.hass, coordinator, step_id, self._circuit_index)

    async def _async_cutoff_hint(self) -> str:
        """W33-D2: the heating threshold the running monitor measured, where it has one that
        counts (W34: confidence asked, as everywhere the building values decide anything — a
        fit that does not count, and the early value beside it, never reach the user here);
        nothing while the plugin does not run."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        data = getattr(coordinator, "data", None)
        parameters = getattr(data, "parameters", None)
        if not isinstance(parameters, ParameterSet):
            return ""
        measured = parameters.get(ParameterKey.HEATING_THRESHOLD).estimate(Source.MEASURED)
        if measured is None or not trusted(measured):
            return await self._async_cutoff_hint_text(None)
        return await self._async_cutoff_hint_text(measured.value)

    async def async_step_page(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """I14.12: the numbers the Boiler page changes — no menu offers this form; the page's
        save fills it with the stored values and its changes, then saves as "Save and finish"
        does. The checks are the settings' own: the bounds in the form, then the curve against
        the lowest water temperature and the circuits' and the boiler's maxima."""
        user_input = self._own_units(user_input)  # I14.13
        if (elsewhere := await self._control_path()) is not None:
            return elsewhere
        errors: dict[str, str] = {}
        if user_input is not None:
            candidate = copy.deepcopy(self.options)
            apply_page(candidate, user_input)
            hard_min = _mapping(candidate.get(CONTROL)).get(
                "hard_min", CONTROL_DEFAULTS["hard_min"]
            )
            if problems := curve_problems(stored_curve(candidate), float(hard_min)):
                field, key = problems[0]
                errors[field] = key
            elif self._lowest_above_max(user_input, apply_page):
                errors["hard_min"] = "hard_min_above_max"
            else:
                apply_page(self.options, user_input)
                return await self._after(PAGE_STEP)
        return await self._async_form(
            step_id=PAGE_STEP, data_schema=page_schema(self.options), errors=errors
        )

    async def async_step_level_hidden(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self.async_step_level(user_input)

    async def async_step_level(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """ "General" (I15.4, the owner's decision 6): the level of detail, first on the menu;
        switching to simple may restore the advanced defaults. And the Boiler page in the
        sidebar (2026-12-05): a save of it alone shows or hides the page at once, no reload."""
        errors: dict[str, str] = {}
        if user_input is not None:
            candidate = copy.deepcopy(self.options)
            restoring = user_input[LEVEL] == LEVEL_SIMPLE and user_input.get("restore_defaults")
            if restoring:
                restore_advanced_defaults(candidate)
            if restoring and off_too_close_in(candidate):
                # P-25: the default "off" next to the lowest water temperature kept.
                errors = {"base": "off_setpoint_not_below_hard_min"}
            else:
                self._options = candidate
                self.options[LEVEL] = user_input[LEVEL]
                self.options[SIDEBAR_PAGE] = bool(
                    user_input.get(SIDEBAR_PAGE, sidebar_page_on(candidate))
                )
                return await self._after("level")
        return await self._async_form(
            step_id="level", data_schema=level_schema(self.options), errors=errors
        )

    async def async_step_save(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        # A confirmation holds for the save right after it only: any way back to a step asks
        # again at the next save.
        confirmed, self._blocking_confirmed = self._blocking_confirmed, False
        if self._changed_meanwhile():
            # I19.7: first, before any check of this window's copy sends the user to a step.
            return await self._async_stop_changed_meanwhile()
        if (key := self._next_unreadable()) is not None:
            # PB-06: a section stored in another shape is shown once, from empty, with its reason.
            return await self._back_to_problem(SECTION_CODES[key], key)
        problem = validate_problem(self.options)
        if problem is not None:
            return await self._back_to_problem(*problem)
        control = control_of(self.options)
        if control is not None and (problems := hand_back_value_problems(control)):
            # A maximum lowered under the hand-back value, or "off" moved next to it, since the
            # step that checks it (S-21, S-49): back to that step.
            return await self._back_to_problem(problems[0], None)
        if self._saves_another_hand_back(owed=True):
            # Checked again here, not only at the control steps: control may have taken the
            # boiler, or begun to owe it a hand-back, since they were answered (P-12). Nothing
            # is saved; the control step says why.
            blocker = await self._async_hand_back_blocker()
            changed = (
                None
                if blocker is None
                else self._hand_back_change(owed=blocker == HAND_BACK_PENDING)
            )
            if blocker is not None and changed is not None:
                if changed in (*INTERFACE_CONTROL_KEYS, *MQTT_TOPIC_KEYS):
                    # The interface's answer is what changed: its own item says why (I8, D2).
                    self._problem = (INTERFACE, {"base": blocker})
                    return await self._goto(INTERFACE)
                if changed in READ_BACK_SIGNALS.values():
                    # A read-back is a boiler signal (I8.5b), Heating's (I15.4): it says why.
                    self._problem = (HEATING, {"base": blocker})
                    return await self._goto(HEATING)
                return await self._back_to_problem(blocker, None)
        if not confirmed and (blocking := self._new_blockers()):
            # Open after R6 #3: an edit that would keep control from running is confirmed first.
            self._blocking = blocking
            return await self.async_step_confirm_blocking()
        switching = self._wish is not None
        if (refused := await self._async_apply_wish()) is not None:
            return refused
        if self._changed_meanwhile():  # stored while the save waited on control's switch
            reason = CHANGED_MEANWHILE_SWITCHED if switching else CHANGED_MEANWHILE
            return self.async_abort(reason=reason)
        entry = self.config_entry
        if entry.state in (ConfigEntryState.SETUP_ERROR, ConfigEntryState.SETUP_RETRY):
            # The failed setup left no update listener to reload it (H9): the new options are
            # put in place first, then the entry is set up again with them.
            self.hass.config_entries.async_update_entry(entry, options=self._with_left())
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(data=self._with_left())

    def _left(self) -> list[str]:
        """I14.4: the sections left since the setup, shown and not confirmed in this flow — one
        an earlier version named otherwise under its name now (I15.4), one it no longer has not
        at all."""
        return left_since_setup(self.options, self._confirmed)

    def _with_left(self) -> dict[str, Any]:
        """The options saved: the sections left since the setup that are still left; a control
        section that sets the water and holds no slope gets its default one, stored once
        (I14.12, the owner's decision of 2026-11-30)."""
        stored = with_default_curve(self.options, rooms(self.hass))
        options = {key: value for key, value in stored.items() if key != SETUP_LEFT}
        if left := self._left():
            options[SETUP_LEFT] = left
        return options

    def _control_unit(self) -> Any:
        """The running entry's control unit, where control runs; ``None`` otherwise."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        unit = None if coordinator is None else getattr(coordinator, "control", None)
        return None if unit is None or unit.hand_back_only else unit

    def _control_on_shown(self) -> bool | None:
        """The wish as it stands — one kept for the reload's run too (I17.3)."""
        unit = self._control_unit()
        if unit is None:
            return None
        return unit.wish if self._wish is None else self._wish

    def _note_wish(self, wish: bool) -> None:
        unit = self._control_unit()
        self._wish = None if unit is None or wish == unit.wish else wish

    async def _async_apply_wish(self) -> ConfigFlowResult | None:
        """I11.1: the wish to control, applied as the switch applied it — off at once, with the
        safe hand-back (where the boiler does not take it, its alarm and repair issue say so);
        on refused while a blocker that needs the user remains, its text shown. O1 (I17.3): on
        is judged against the options as this save stores them — saved with other changes, or
        while an earlier save has not reloaded the entry yet, by the same blockers for them,
        then kept for the reload's run, which judges again before it takes the boiler: this
        run, its options being replaced, does not take it. Off is never lost: while the run
        ends, or with the entry between two runs, the next run starts off."""
        wish, self._wish = self._wish, None
        if wish is None:
            return None
        unit = self._control_unit()
        if unit is None:
            # Shown while a run ran, which has ended since (a reload under way).
            if wish:
                self._on_refused = [CONTROL_RESTARTING]
                return await self.async_step_control_blocked()
            await self._async_hand_over_off()
            return None
        if wish == unit.wish:
            return None
        if not wish:
            await unit.async_set_enabled(False)
            return None
        refused = await unit.async_switch_on(self._with_left())
        if refused:
            self._on_refused = refused
            return await self.async_step_control_blocked()
        return None

    async def _async_hand_over_off(self) -> None:
        """O1 (I17.3): control switched off with no run to take it — the entry's next run starts
        off."""
        from homeassistant.helpers.importlib import async_import_module

        await async_import_module(self.hass, f"{__package__}.coordinator")
        from .coordinator import hand_over_wish

        if (unit := self._control_unit()) is not None:
            await unit.async_set_enabled(False)  # a run became reachable while the import waited
            return
        hand_over_wish(self.hass, self.config_entry.entry_id, False)

    async def async_step_control_blocked(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """I11.1: control not switched on — the first blocker that needs the user and how many
        more; nothing is changed, and the menu shows again."""
        if user_input is not None or not self._on_refused:
            self._on_refused = []
            return await self.async_step_init()
        first, *others = self._on_refused
        return self.async_show_form(
            step_id="control_blocked",
            data_schema=vol.Schema({}),
            description_placeholders={
                "first": await self._async_blocker_text(first),
                "more": str(len(others)),
            },
        )

    def _new_blockers(self) -> list[str]:
        """The configuration blockers the options to be saved give control that the stored ones
        do not — only where both hold a control section (adding control stops nothing; taking it
        out is its own choice). Run-time blockers are not compared."""
        new = options_blockers(self.options)
        old = options_blockers(self.config_entry.options)
        if new is None or old is None:
            return []
        return [blocker for blocker in new if blocker not in old]

    async def async_step_confirm_blocking(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Open after R6 #3: the first new blocker's text and how many more; saved only when the
        user ticks "save anyway", else nothing is saved and the menu shows again — with this
        flow's answers, to change, save or discard by closing the window (I7)."""
        if user_input is not None:
            if user_input.get("save_anyway") is True and self._blocking:
                self._blocking_confirmed = True
                return await self.async_step_save()
            self._blocking = []
            return await self.async_step_init()
        first, *others = self._blocking
        return self.async_show_form(
            step_id="confirm_blocking",
            data_schema=confirm_blocking_schema(),
            description_placeholders={
                "first": await self._async_blocker_text(first),
                "more": str(len(others)),
            },
        )

    async def _async_blocker_text(self, blocker: str) -> str:
        """A blocker's text as the control switch gives it, in Home Assistant's language,
        without its sentence naming the other reasons — the form counts them; its key where
        there is none."""
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "exceptions", [DOMAIN]
        )
        text = texts.get(f"component.{DOMAIN}.exceptions.blocked_{blocker}.message")
        if not text:
            return blocker
        for name, value in text_placeholders(self._system_unit()).items():  # I14.13
            text = text.replace(f"{{{name}}}", value)
        if "{circuits}" in text:  # W32: the circuits a reason concerns, by their names
            config = EntryConfig.from_options(self.options)  # read already, for its blockers
            text = text.replace("{circuits}", config.blocker_circuits(blocker))
        at = text.find("{count}")  # the sentence counting the others (P-74)
        if at < 0:
            return text
        start = text.rfind(". ", 0, at)
        return text[: start + 1] if start >= 0 else text.replace("{count}", "-")


# --- I22.19, I22.20: the settings as the menu groups them --------------------------------------
# What a settings save changed (the journal) and the settings in force (the AI assistants'
# "Settings" tool) read each field here: the menu item it is set in, the form whose label names
# it, its unit as the options store it, its default and whether it names an entity. A field not
# listed is still told, under its section, without a unit or a default.


@dataclass(frozen=True, slots=True)
class Setting:
    """One setting: its field in the options (``<section>.<key>``, a circuit's
    ``circuits.<key>``), the menu item it is set in, the form whose label names it, its unit as
    stored, its default — ``default``, or ``default_of`` worked out from the options (a
    circuit's from the circuit); ``None``: none, the user's to enter or nothing without it — and
    whether it names an entity."""

    field: str
    group: str
    step: str
    unit: str | None = None
    default: Any = None
    default_of: Callable[[Mapping[str, Any]], Any] | None = None
    entity: bool = False

    def default_for(self, scope: Mapping[str, Any]) -> Any:
        """The default where ``scope`` holds the options (a circuit's field: the circuit)."""
        if self.default_of is not None:
            try:
                return self.default_of(scope)
            except Exception:  # options of another shape: no default to tell
                return None
        return self.default


def _lowest_water_default_of(options: Mapping[str, Any]) -> Any:
    return lowest_water_rule(options).default


def _hand_back_timeout_default_of(options: Mapping[str, Any]) -> Any:
    return _hand_back_timeout_default(_entity_form(options))


def _flue_gas_default_of(key: str) -> Callable[[Mapping[str, Any]], Any]:
    return lambda _options: getattr(FLUE_GAS_CONDENSING_BAND, key.removeprefix("flue_gas_"))


def _alarm_default_of(circuit: Mapping[str, Any]) -> Any:
    """A circuit's too-hot alarm where none is entered: its maximum + 5 K (decision 10)."""
    maximum = _plain_number(circuit.get("max_flow"))
    return None if maximum is None else maximum + CIRCUIT_ALARM_RISE_K


def _alarm_minutes_of(circuit: Mapping[str, Any]) -> Any:
    """Its minutes where none are entered: 10 min — with a maximum; without one, no alarm."""
    return None if _plain_number(circuit.get("max_flow")) is None else CIRCUIT_ALARM_MIN


def _mixing_slope_default_of(circuit: Mapping[str, Any]) -> Any:
    """The slope behind a mixing valve where none is stored: its rooms' (``mixing_slope_default``).
    None to tell with a floor on the only circuit, which lists no rooms (I12.11): whether
    radiators share its curve is not known here."""
    if _has_floor(circuit) and not _listed(circuit.get(CIRCUIT_ZONES)):
        return None
    return mixing_slope_default(circuit)


def _own_shift_default(key: str) -> Callable[[Mapping[str, Any]], Any]:
    """W32: the shift ``key`` of a circuit's own curve: 0 while it runs on one, else none."""
    return lambda circuit: 0.0 if any(key == own[1] for own in own_curve_keys(circuit)) else None


# The menu items, in the menu's order, with the Boiler page's own fields after the curve's.
SETTING_GROUPS = (
    "connection",
    INTERFACE,
    HEATING,
    HOT_WATER,
    FAULTS,
    GAS_POWER,
    WIRED_THERMOSTAT,
    "circuit",
    "mode",
    ROOM_LIMITS,
    "control",
    "control_alarms",
    "control_curve",
    "control_behaviour",
    "level",
)
_SIGNAL_SETTINGS = tuple(
    Setting(f"{SIGNALS}.{key}", panel, panel, entity=True)
    for panel, keys in PANEL_SIGNALS.items()
    for key in keys
)
SETTINGS: tuple[Setting, ...] = (
    Setting(f"{BOILER}.{CONNECTION}", "connection", "connection"),
    Setting(f"{BOILER}.{HEAT_SOURCE}", "connection", "connection"),
    Setting(f"{BOILER}.{BOILER_TYPE}", "connection", "connection"),
    Setting(f"{BOILER}.{TECHNOLOGY}", "connection", "connection"),
    Setting(f"{BOILER}.mqtt_top", INTERFACE, INTERFACE, default="OTGW"),
    Setting(f"{BOILER}.mqtt_node", INTERFACE, INTERFACE),
    Setting(f"{BOILER}.{EMS_ESP_BASE}", INTERFACE, INTERFACE, default="ems-esp"),
    Setting(f"{CONTROL}.{GATEWAY_ID}", INTERFACE, INTERFACE),
    Setting(f"{CONTROL}.topology", INTERFACE, INTERFACE),
    Setting(f"{CONTROL}.{THERMOSTAT_KIND}", INTERFACE, INTERFACE),
    Setting(f"{CONTROL}.thermostat_setpoint_entity", INTERFACE, INTERFACE, entity=True),
    Setting(f"{CONTROL}.restart_entity", INTERFACE, INTERFACE, entity=True),
    Setting(f"{BOILER}.{RELAY_READS}", HEATING, HEATING),
    *(s for s in _SIGNAL_SETTINGS if s.group == HEATING),
    Setting(WEATHER, HEATING, HEATING, entity=True),
    Setting(f"{BOILER}.modulation_scale", HEATING, HEATING, default=ModulationScale.RANGE.value),
    Setting(f"{PARAMETERS}.max_ch_setpoint", HEATING, HEATING, unit="°C"),
    Setting(f"{BOILER}.bypass", HEATING, HEATING, default=False),
    Setting(f"{BOILER}.{COUNT_PAUSES}", HEATING, HEATING, default=False),
    *(s for s in _SIGNAL_SETTINGS if s.group == HOT_WATER),
    Setting(f"{BOILER}.{DHW_PRIORITY}", HOT_WATER, HOT_WATER, default=True),
    *(s for s in _SIGNAL_SETTINGS if s.group == FAULTS),
    Setting(f"{MONITOR}.add_water_below", FAULTS, FAULTS, unit="bar"),
    Setting(f"{MONITOR}.pressure_high_warning", FAULTS, FAULTS, unit="bar"),
    Setting(f"{MONITOR}.pressure_high_alarm", FAULTS, FAULTS, unit="bar"),
    *(
        Setting(f"{MONITOR}.{key}", FAULTS, FAULTS, "°C", default_of=_flue_gas_default_of(key))
        for key in FLUE_GAS_LIMITS
    ),
    Setting(f"{BOILER}.{IGNITION_TRIES}", FAULTS, FAULTS),
    Setting(f"{BOILER}.{ANTI_CYCLING}", FAULTS, FAULTS, unit="min"),
    Setting(f"{BOILER}.{GAS_USE}", GAS_POWER, GAS_POWER, default=False),
    *(s for s in _SIGNAL_SETTINGS if s.group == GAS_POWER),
    Setting(f"{PARAMETERS}.gas_at_min_power", GAS_POWER, GAS_POWER, unit="m³/h"),
    Setting(f"{PARAMETERS}.gas_at_max_power", GAS_POWER, GAS_POWER, unit="m³/h"),
    Setting(f"{PARAMETERS}.boiler_min_power", GAS_POWER, GAS_POWER, unit="kW"),
    Setting(f"{PARAMETERS}.boiler_max_power", GAS_POWER, GAS_POWER, unit="kW"),
    *(s for s in _SIGNAL_SETTINGS if s.group == WIRED_THERMOSTAT),
    Setting(f"{CIRCUITS}.{CIRCUIT_NAME}", "circuit", "circuit"),
    Setting(
        f"{CIRCUITS}.control", "circuit", "circuit", default=CircuitControl.UNMIXED_SHARED.value
    ),
    Setting(f"{CIRCUITS}.{UNMIXED_UNDERFLOOR}", "circuit", "circuit"),
    Setting(f"{CIRCUITS}.max_flow", "circuit", "circuit", "°C", FlowLimits().hard_max),
    Setting(f"{CIRCUITS}.{MAX_FLOW_ALARM}", FAULTS, FAULTS, "°C", default_of=_alarm_default_of),
    Setting(
        f"{CIRCUITS}.{MAX_FLOW_ALARM_MIN}", FAULTS, FAULTS, "min", default_of=_alarm_minutes_of
    ),
    Setting(f"{CIRCUITS}.fixed_temperature", "circuit", "circuit", "°C"),
    Setting(f"{CIRCUITS}.{CIRCUIT_ZONES}", "circuit", "circuit", entity=True),
    Setting(f"{CIRCUITS}.{CIRCUIT_DEVICES}", "circuit", "circuit", entity=True),
    *(Setting(f"{CIRCUITS}.{key}", "circuit", "circuit", entity=True) for key in EMITTER_LISTS),
    Setting(f"{CIRCUITS}.{OUTSIDE_BOILER}", "circuit", "circuit", entity=True),
    Setting(f"{CIRCUITS}.{REQUEST_ENTITY}", "circuit", "circuit", entity=True),
    # W61 (R8): a circuit that asks by its entity may have its own way for the water.
    Setting(f"{CIRCUITS}.{OWN_WAY}", "circuit", "circuit", default=False),
    Setting(f"{CIRCUITS}.{OWN_WAY_ENTITY}", "circuit", "circuit", entity=True),
    Setting(f"{CIRCUITS}.{NEEDED_TEMPERATURE}", "circuit", "circuit", "°C"),
    Setting(f"{CIRCUITS}.{NEEDED_ENTITY}", "circuit", "circuit", entity=True),
    Setting(f"{CIRCUITS}.flow_entity", "circuit", "circuit", entity=True),
    Setting(f"{CIRCUITS}.{RETURN_ENTITY}", "circuit", "circuit", entity=True),  # I30
    Setting(f"{CIRCUITS}.{MAX_FLOW_CONFIRMED}", "circuit", "circuit", "°C"),
    Setting(f"{CIRCUITS}.{FLOOR_SLOPE_CONFIRMED}", "circuit", "circuit"),
    # I28.1: a mixing valve the plugin runs.
    Setting(f"{CIRCUITS}.{MIXING_TARGET}", "circuit", "circuit", default=MixingTarget.CURVE.value),
    Setting(f"{CIRCUITS}.{MIXING_TEMPERATURE}", "circuit", "circuit", "°C"),
    # I28.9: its curve's slope and shift, set on the Boiler page as the main curve's.
    Setting(
        f"{CIRCUITS}.{MIXING_SLOPE}", "circuit", PAGE_STEP, default_of=_mixing_slope_default_of
    ),
    Setting(f"{CIRCUITS}.{MIXING_SHIFT}", "circuit", PAGE_STEP, "K", 0.0),
    Setting(f"{CIRCUITS}.{MIXING_DRIVE}", "circuit", "circuit", default=MixingDrive.TARGET.value),
    Setting(f"{CIRCUITS}.{MIXING_TARGET_ENTITY}", "circuit", "circuit", entity=True),
    Setting(f"{CIRCUITS}.{MIXING_VALVE_ENTITY}", "circuit", "circuit", entity=True),
    Setting(f"{CIRCUITS}.{FLOOR_LIMITER}", "circuit", "circuit", default=False),
    # W32: a difference, its default by the circuit's kind.
    Setting(f"{CIRCUITS}.{WATER_EXCESS}", "circuit", "circuit", "K", default_of=excess_first),
    # W32: water of a circuit's own — no choice: the main curve's, or not answered yet —, its
    # curves' slopes and shifts set on the Boiler page.
    Setting(f"{CIRCUITS}.{HAS_MIXER}", "circuit", "circuit"),
    Setting(f"{CIRCUITS}.{WATER_CHOICE}", "circuit", "circuit"),
    Setting(f"{CIRCUITS}.{WATER_TEMPERATURE}", "circuit", "circuit", "°C"),
    Setting(f"{CIRCUITS}.{WATER_SLOPE}", "circuit", PAGE_STEP),
    Setting(
        f"{CIRCUITS}.{WATER_SHIFT}",
        "circuit",
        PAGE_STEP,
        "K",
        default_of=_own_shift_default(WATER_SHIFT),
    ),
    Setting(f"{CIRCUITS}.{FLOOR_CHOICE}", "circuit", "circuit"),
    Setting(f"{CIRCUITS}.{FLOOR_TEMPERATURE}", "circuit", "circuit", "°C"),
    Setting(f"{CIRCUITS}.{FLOOR_SLOPE}", "circuit", PAGE_STEP),
    Setting(
        f"{CIRCUITS}.{FLOOR_SHIFT}",
        "circuit",
        PAGE_STEP,
        "K",
        default_of=_own_shift_default(FLOOR_SHIFT),
    ),
    # W32 (R6.3): a circuit the boiler mixes itself.
    Setting(f"{CIRCUITS}.{BOILER_CONTROLS_CIRCUIT}", "circuit", "circuit"),
    *(Setting(f"{CIRCUITS}.{key}", "circuit", "circuit", entity=True) for key in SECOND_ENTITIES),
    Setting(f"{CIRCUITS}.{SECOND_PUMP_WITH_SETPOINT}", "circuit", "circuit", default="yes"),
    Setting(f"{BOILER}.{CONTROL_MODE}", "mode", "mode"),
    Setting(f"{CONTROL}.{OFF_SETPOINT}", "mode", "mode", "°C", CONTROL_DEFAULTS[OFF_SETPOINT]),
    # W33: the outdoor cut-off. The band is a difference: "K" (shown in °C or °F, and converted
    # without the 32 offset).
    Setting(f"{CONTROL}.{OUTDOOR_CUTOFF}", "mode", "mode", default=CUTOFF_DEFAULTS[OUTDOOR_CUTOFF]),
    Setting(
        f"{CONTROL}.{OUTDOOR_CUTOFF_TEMPERATURE}",
        "mode",
        "mode",
        "°C",
        CUTOFF_DEFAULTS[OUTDOOR_CUTOFF_TEMPERATURE],
    ),
    Setting(
        f"{CONTROL}.{OUTDOOR_CUTOFF_BAND}",
        "mode",
        "mode",
        "K",
        CUTOFF_DEFAULTS[OUTDOOR_CUTOFF_BAND],
    ),
    # W61: the guard of open valves, off by default; the wait's start value is 10 minutes where a
    # room has a relay (``guard_default``).
    Setting(f"{CONTROL}.{VALVE_GUARD}", "mode", "mode", default=GUARD_DEFAULTS[VALVE_GUARD]),
    Setting(
        f"{CONTROL}.{VALVE_GUARD_START}", "mode", "mode", "%", GUARD_DEFAULTS[VALVE_GUARD_START]
    ),
    Setting(f"{CONTROL}.{VALVE_GUARD_STOP}", "mode", "mode", "%", GUARD_DEFAULTS[VALVE_GUARD_STOP]),
    Setting(
        f"{CONTROL}.{VALVE_GUARD_OPENING_MIN}",
        "mode",
        "mode",
        "min",
        GUARD_DEFAULTS[VALVE_GUARD_OPENING_MIN],
    ),
    Setting(
        f"{CONTROL}.{VALVE_GUARD_WAIT_MIN}",
        "mode",
        "mode",
        "min",
        GUARD_DEFAULTS[VALVE_GUARD_WAIT_MIN],
    ),
    # W66, W67: the rooms too small to heat alone and those that keep the limits near freezing, none
    # at first. The second is told as stored, under its own label: the form's says the opposite.
    Setting(f"{CONTROL}.{VALVE_GUARD_SMALL_ROOMS}", ROOM_LIMITS, ROOM_LIMITS, entity=True),
    Setting(f"{CONTROL}.{VALVE_GUARD_FROST_KEPT}", ROOM_LIMITS, ROOM_LIMITS, entity=True),
    # W4: the least pause after heating, off by default.
    Setting(f"{CONTROL}.{LEAST_PAUSE}", "mode", "mode", default=PAUSE_DEFAULTS[LEAST_PAUSE]),
    Setting(f"{CONTROL}.{LEAST_PAUSE_MIN}", "mode", "mode", "min", PAUSE_DEFAULTS[LEAST_PAUSE_MIN]),
    # W9: the last valves held open until the boiler's pump stops, off by default.
    Setting(f"{CONTROL}.{HOLD_LAST_VALVES}", "mode", "mode", default=False),
    Setting(f"{CONTROL}.write_path", "control", "control"),
    Setting(f"{CONTROL}.setpoint_entity", "control", "control_entity", entity=True),
    Setting(f"{CONTROL}.write_type", "control", "control_entity"),
    Setting(f"{CONTROL}.ch_entity", "control", "control_entity", entity=True),
    Setting(f"{CONTROL}.ch_write_type", "control", "control_entity"),
    Setting(f"{CONTROL}.confirmed_entity", "control", HEATING, entity=True),
    Setting(f"{CONTROL}.ch_confirmed_entity", "control", HEATING, entity=True),
    Setting(f"{CONTROL}.hand_back", "control", "control_entity"),
    Setting(f"{CONTROL}.hand_back_value", "control", "control_entity", "°C"),
    Setting(f"{CONTROL}.hand_back_value_effect", "control", "control_entity"),
    Setting(f"{CONTROL}.hand_back_entity", "control", "control_entity", entity=True),
    Setting(f"{CONTROL}.hand_back_entity_write_type", "control", "control_entity"),
    Setting(
        f"{CONTROL}.{HAND_BACK_TIMEOUT}",
        "control",
        "control_entity",
        "min",
        default_of=_hand_back_timeout_default_of,
    ),
    Setting(
        f"{CONTROL}.{OWN_ROOM_CONTROLLER}",
        "control",
        "control_entity",
        default=CONTROL_DEFAULTS[OWN_ROOM_CONTROLLER],
    ),
    Setting(f"{CONTROL}.esphome_safe_start", "control", "control_entity", default=False),
    Setting(f"{CONTROL}.{RELAY_ENTITY}", "control", "control_relay", entity=True),
    *(
        Setting(f"{CONTROL}.{key}", "control", "control_relay", default=default)
        for key, default in RELAY_DEFAULTS.items()
    ),
    Setting(f"{CONTROL}.{RELAY_TIMER_MIN}", "control", "control_relay", "min"),
    Setting(f"{CONTROL}.relay_repeat_s", "control", "control_relay", "s"),
    Setting(f"{CONTROL}.{HEATS_ABOVE}", "control", "control_relay", "W"),
    *(
        Setting(
            f"{CONTROL}.alarm_reactions.{alarm}",
            "control_alarms",
            "control_alarms",
            default=AlarmReaction.INFO.value,
        )
        for alarm in REACTION_ALARMS
    ),
    Setting(f"{CONTROL}.curve.slope", "control_curve", PAGE_STEP),
    Setting(f"{CONTROL}.curve.shift", "control_curve", PAGE_STEP, "K", CURVE_DEFAULTS["shift"]),
    Setting(
        f"{CONTROL}.hard_min",
        "control_curve",
        "control_curve",
        "°C",
        default_of=_lowest_water_default_of,
    ),
    Setting(f"{CONTROL}.{HARD_MIN_FOR}", "control_curve", "control_curve"),
    Setting(f"{CONTROL}.{FALL_RATE}", "control_curve", "control_curve", "K/min"),
    Setting(f"{CONTROL}.hard_max", "control_curve", "control_curve", "°C"),
    *(
        Setting(f"{CONTROL}.{key}", "control_curve", PAGE_STEP, unit, CONTROL_DEFAULTS[key])
        for key, unit in (("ramp_k_per_min", "K/min"), ("decision_interval_min", "min"))
    ),
    Setting(
        f"{CONTROL}.comfort_correction",
        "control_curve",
        "control_curve",
        default=CONTROL_DEFAULTS["comfort_correction"],
    ),
    Setting(
        f"{CONTROL}.comfort_correction_max_k",
        "control_curve",
        "control_curve",
        "K",
        CONTROL_DEFAULTS["comfort_correction_max_k"],
    ),
    *(
        Setting(f"{CONTROL}.{key}", "control_behaviour", "control_behaviour", entity=True)
        for key in BEHAVIOUR_ENTITY_FIELDS
    ),
    Setting(LEVEL, "level", "level", default=LEVEL_SIMPLE),
    Setting(SIDEBAR_PAGE, "level", "level", default=True),
)
SETTING_BY_FIELD: Mapping[str, Setting] = MappingProxyType({s.field: s for s in SETTINGS})
# The journal's units by field, as ``core.journal.option_changes`` reads them.
SETTING_UNITS: Mapping[str, str] = MappingProxyType(
    {s.field: s.unit for s in SETTINGS if s.unit is not None}
)
# I22.19, I22.20 (the owner's decision 2a): the MQTT top topic and node are told only as
# changed, or set — never their values, as the diagnostics redact them.
REDACTED_SETTINGS = frozenset(MQTT_TOPIC_KEYS)
