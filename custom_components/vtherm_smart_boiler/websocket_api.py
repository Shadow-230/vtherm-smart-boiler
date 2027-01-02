"""What the Boiler page reads, and the one change it can make
(``docs/en/development/plans/plan-i10-boiler-page.md``, I10.2, I10.4 and I10.6).

Read-only, for any signed-in user: the installation as the settings describe it, the curve's
points with the settings' own checks, the daily summaries, the monitor's burns — of its last
analysis, or of a window of the page's own within the history (I18.1) —, the journal and
the boiler's hot-water charges (I14.20) and the hot-water request (I22); with the
installation, the rooms that cannot call the boiler by themselves (I16.3); for the VTherm
Dashboard's Overview, the alarms and warnings active now with the check points beside them
(``plan-vd-vtherm-dashboard.md``, VD3, ``alarms``); for its thermostat widget, one of VT's
thermostats as the plugin sees it (VD5, ``zone``); and how often the boiler's interface restarted
and the boiler failed to light or lost its flame (W29, ``gateway``).
Two writes, for an administrator
only: the numbers that tune control saved — the curve's slope and shift, and at the advanced
level the ramp and the decision interval (I14.12) — through the plugin's own settings, so every
check and the save itself are theirs (I10.4); and a hot-water request made, its rules
``core.hot_water_request``'s (I22), which writes nothing to the boiler. Each answers from the
running entry; with none
running, the error ``not_running``. The page computes no law of its own: the curve comes from
``core.curve_view``, the checks from ``control_config`` and the settings. The commands are
registered once per run of Home Assistant — one cannot be taken back. The AI assistants' tools
(``llm.py``, ``plan-m-mcp.md``) answer from the same builders.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Iterable, Mapping
from contextlib import suppress
from dataclasses import asdict, replace
from typing import TYPE_CHECKING, Any

import probatio as vol  # Home Assistant's schemas for WebSocket commands since 2026.10
from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    require_admin,
    websocket_command,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType, InvalidData, UnknownFlow
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .binary_sensor import ALARM_LIMIT_UNITS, connection_problems
from .config_flow import (
    CHANGED_MEANWHILE,
    PAGE_CIRCUIT_KEYS,
    PAGE_KEYS,
    PAGE_START,
    PAGE_STEP,
    in_system_unit,
    marker_value,
    page_circuit_field,
    page_schema,
    picked_vt_thresholds,
    pump_signal_offered,
    signal_shown,
    stored_heat_source,
)
from .const import DOMAIN, HISTORY_DAYS, LEVEL, LEVEL_ADVANCED
from .control_config import (
    ControlOptions,
    curve_problems,
    lowest_above_max,
    second_device,
    water_answered,
)
from .coordinator import ZONE_MAX_AGE_S, gas_source
from .core.alarms import AlarmKind
from .core.building import MIN_FIT_DAYS, MIN_OUTDOOR_SPREAD_K
from .core.controller import HA_STARTING, KEPT_IN_RECOGNITION, ControlMode, water_groups
from .core.curve import curve_of, default_slope, slope_of
from .core.curve_view import curve_points
from .core.cycles import ClassifiedBurn
from .core.daily import DAY, burn_search, summarize_window
from .core.demand import zone_calls
from .core.diagnosis import Diagnosis, ReasonKind
from .core.hot_water import (
    MIN_CHARGES,
    Charge,
    charge_totals,
    charges,
    last_finished,
    ongoing,
    start_difference,
)
from .core.installation import (
    Circuit,
    CircuitControl,
    DhwType,
    HeatSource,
    Installation,
    SecondDevice,
)
from .core.journal import JOURNAL_DAYS, JOURNAL_MAX, Observed, entry_to_stored
from .core.metrics import condensing_return_for
from .core.mixing import excess_of
from .core.parameters import ParameterKey
from .core.signal_check import FAULT_SIGNALS, SignalStatus
from .core.signals import Signal
from .core.signature import Signature, SignatureFit, energy_signature
from .core.water import WaterChoice
from .core.water_source import ONE_WATER
from .core.weekly import weekly_use
from .core.why import why_to_stored
from .core.zones import SelectionStatus
from .entity import feature_active, feature_of, in_system_units
from .failed_reads import count_failed
from .feature_manager import reload_needed
from .gateway_health import gateway_view, ignition_view
from .journal import observed
from .panel import served_version
from .sensor import burner_metrics, water_source_attributes
from .units import system_unit
from .vtherm_link import ThermostatRole, thermostat_of_entry, zone_boiler_demand_heat_call

if TYPE_CHECKING:
    from .coordinator import MonitorData, SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

NOT_RUNNING = "not_running"
WEEKS_SHOWN = 12
NO_CURVE = "no_curve"
INVALID_RANGE = "invalid_range"
INVALID_CURVE = "invalid_curve"  # the values cannot make a curve at all
CURVE_KEYS = ("slope", "shift")  # I14.11: the curve as boiler makers set it
LIMIT_KEYS = ("hard_min", "hard_max")
# I18.1: why a window of the page's is refused; the page shows each in the user's language.
WINDOW_REVERSED = "window_reversed"
WINDOW_TOO_LONG = "window_too_long"
WINDOW_OUTSIDE = "window_outside"
WINDOW_REFUSALS = {
    WINDOW_REVERSED: "The window ends before it starts",
    WINDOW_TOO_LONG: f"The window is longer than the {HISTORY_DAYS} days the plugin keeps",
    WINDOW_OUTSIDE: f"The window lies outside the last {HISTORY_DAYS} days the plugin keeps",
}
_DATA = f"{DOMAIN}_websocket"


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the page's commands, once per run of Home Assistant."""
    if hass.data.get(_DATA):
        return
    from .settings_ws import HANDLERS as SETTINGS_HANDLERS  # it reads the settings' forms

    for handler in (
        ws_installation,
        ws_curve,
        ws_days,
        ws_burns,
        ws_journal,
        ws_hot_water,
        ws_hot_water_request,
        ws_hot_water_request_start,
        ws_curve_save,
        ws_zone,
        ws_alarms,
        ws_gateway,
        *SETTINGS_HANDLERS,  # the settings in the VTherm Dashboard (VD6)
    ):
        async_register_command(hass, handler)
    hass.data[_DATA] = True


def running_coordinator(hass: HomeAssistant) -> SmartBoilerCoordinator | None:
    """The running entry's coordinator; there is at most one entry. The AI assistants' tools
    answer from it too (``plan-m-mcp.md``)."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            coordinator: SmartBoilerCoordinator | None = getattr(entry, "runtime_data", None)
            if coordinator is not None:
                return coordinator
    return None


def _not_running(connection: ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_error(msg["id"], NOT_RUNNING, "Smart Boiler is not running")


def mixing_view(circuit: Circuit, installation: Installation) -> dict[str, Any]:
    """I28.5: what the page draws of a circuit behind a mixing valve the plugin runs — its target
    (fixed or a curve), the fixed water, the curve's slope and shift as control uses them (its
    rooms' default where none is stored, a shift of 0), its drive and its excess in force (W32, a
    difference in K); ``None`` for every other
    circuit."""
    if circuit.control is not CircuitControl.MIXING_VALVE:
        return dict.fromkeys(MIXING_VIEW_KEYS)
    return {
        "mixing_target": None if circuit.mixing_target is None else circuit.mixing_target.value,
        "mixing_temperature": circuit.mixing_temperature,
        "mixing_slope": (
            default_slope(installation.emitters_in(circuit.circuit_id))
            if circuit.mixing_slope is None
            else circuit.mixing_slope
        ),
        "mixing_shift": 0.0 if circuit.mixing_shift is None else circuit.mixing_shift,
        "mixing_drive": None if circuit.mixing_drive is None else circuit.mixing_drive.value,
        "water_excess": excess_of(circuit),
    }


def mixing_sensors(coordinator: SmartBoilerCoordinator) -> dict[str, str]:
    """I29.2: each mixing circuit's mixed water's sensor as control's options hold it; none
    without control or a sensor picked."""
    control = coordinator.control
    if control is None:
        return {}
    return {item.circuit_id: item.sensor for item in control.options.mixing if item.sensor}


def mixing_entities(
    circuit: Circuit, sensors: Mapping[str, str], entities: Mapping[str, str]
) -> dict[str, str | None]:
    """I29.2: a circuit behind a mixing valve the plugin runs — its mixed water's sensor and its
    setpoint's sensor (``None`` for one not there); both ``None`` for every other circuit."""
    if circuit.control is not CircuitControl.MIXING_VALVE:
        return dict.fromkeys(MIXING_ENTITY_KEYS)
    return {
        "mixing_sensor": sensors.get(circuit.circuit_id),
        "mixing_setpoint": entities.get(f"mixing_setpoint_{circuit.circuit_id}"),
    }


MIXING_ENTITY_KEYS = ("mixing_sensor", "mixing_setpoint")


def circuit_water_entities(circuit: Circuit, config: Any) -> dict[str, Any]:
    """I30 (the owner, 2026-12-11): the entities whose readings are a circuit's supply and return
    — its own sensors where picked; a circuit that gets the boiler's water as it is
    (``Circuit.unmixed``) without them shares the boiler's flow and return; any other ``None`` for
    one not picked. ``own_water``: whether they are the circuit's own — any mixed circuit, or one
    with a sensor of its own (behind a buffer or a separator)."""
    own_flow = config.circuit_flow_entities.get(circuit.circuit_id)
    own_return = config.circuit_return_entities.get(circuit.circuit_id)
    straight = circuit.unmixed
    return {
        "supply_sensor": own_flow or (config.signals.get(Signal.FLOW) if straight else None),
        "return_sensor": own_return or (config.signals.get(Signal.RETURN) if straight else None),
        "own_water": not straight or bool(own_flow or own_return),
    }


CIRCUIT_WATER_KEYS = ("supply_sensor", "return_sensor", "own_water")


MIXING_VIEW_KEYS = (
    "mixing_target",
    "mixing_temperature",
    "mixing_slope",
    "mixing_shift",
    "mixing_drive",
    "water_excess",
)


def own_water_view(
    circuit: Circuit, installation: Installation, excess: bool = True
) -> dict[str, Any]:
    """W32: what the settings say of a circuit's own water beside the mixing valves the plugin
    runs (``mixing_view``) — whether other automation's has a mixer, the choice (``None``: not
    answered, or none asked for its kind) and, only where the choice uses it, its fixed water or
    its curve's slope and shift, and its excess before a mixer, a difference in K; the same of the
    floor rooms that share a straight circuit, ``None`` where there are none. ``installation``: as
    control reads it. ``excess``: whether the boiler's water is asked for with one: not for a
    circuit the boiler mixes itself where the connection sets that circuit's water alone."""
    own = circuit.water_choice in (WaterChoice.CURVE, WaterChoice.FIXED)
    floor = circuit.floor_choice if installation.floor_rooms(circuit) else None
    view: dict[str, Any] = {
        "has_mixer": circuit.has_mixer,
        **_water_settings(
            "water",
            circuit.water_choice,
            circuit.water_slope,
            circuit.water_shift,
            circuit.water_temperature,
        ),
        **_water_settings(
            "floor", floor, circuit.floor_slope, circuit.floor_shift, circuit.floor_temperature
        ),
    }
    return view | {"water_excess": excess_of(circuit)} if own and excess else view


def asks_excess(circuit: Circuit, control: ControlOptions) -> bool:
    """W32 (R6.3): whether a circuit's own water is asked of the boiler with an excess: one the
    boiler mixes itself only through its mixing module (EMS-ESP)."""
    if circuit.control is not CircuitControl.THROUGH_BOILER:
        return True
    return second_device(control.connection, control.write_path) is SecondDevice.EMS_ESP


def _water_settings(
    of: str,
    choice: WaterChoice | None,
    slope: float | None,
    shift: float | None,
    temperature: float | None,
) -> dict[str, Any]:
    """One choice of water told under its keys, each number only where the choice uses it."""
    curve = choice is WaterChoice.CURVE
    return {
        f"{of}_choice": None if choice is None else choice.value,
        f"{of}_slope": slope if curve else None,
        f"{of}_shift": (0.0 if shift is None else shift) if curve else None,
        f"{of}_temperature": temperature if choice is WaterChoice.FIXED else None,
    }


def rooms_held_open(coordinator: SmartBoilerCoordinator) -> frozenset[str]:
    """W9: the rooms with a valve the plugin holds open for the boiler's pump, or is closing
    itself, as the writer shows them; not one an earlier run left that is not judged yet, nor one
    that did not close in time, which the alarm tells. Empty where the writer cannot say. Never
    raises: the rest of the answer does not hang on it."""
    try:
        return frozenset(held.room_id for held in coordinator.valve_writer.shown.for_pump)
    except Exception:
        count_failed(coordinator.hass, "held_valves_shown")
        _LOGGER.exception("Could not read which valves are held open")
        return frozenset()


def installation_view(hass: HomeAssistant, coordinator: SmartBoilerCoordinator) -> dict[str, Any]:
    """The installation as the settings describe it, with the plugin's own entities by key and
    the curve's settings — what the page needs to draw the schematic and the curve."""
    config = coordinator.config
    entry = coordinator.config_entry
    # I12.11: the rooms VT hands over now, on their circuits as the options map them (the page's
    # rooms are I12.12's).
    installation = config.installation.with_rooms(coordinator.link.rooms())
    held_open = rooms_held_open(coordinator)
    entities = own_entities(hass, coordinator)
    mixed_sensors = mixing_sensors(coordinator)
    boiler = installation.boiler
    picked = picked_vt_thresholds(entry.options)
    return {
        "entry_id": entry.entry_id,
        "title": entry.title,
        # The page this run serves: one still open from before an update says to reload.
        "page_version": served_version(hass),
        "boiler": {
            "type": None if config.panel.boiler_type is None else config.panel.boiler_type.value,
            "dhw": boiler.dhw.value,
            "condensing": boiler.condensing,
            # I14.20: hot water takes the rooms' heat while it runs (the setup's answer).
            "dhw_priority": config.panel.dhw_priority,
            # I22.9: the return below which the flue gas condenses, the heat source's (°C) — the
            # tile and the Overview draw it, never a fixed 55 °C (LPG's and oil's are lower).
            "condensing_return": condensing_return_for(config.panel.heat_source),
        },
        "circuits": [
            {
                "id": circuit.circuit_id,
                "name": config.circuit_names.get(circuit.circuit_id, circuit.circuit_id),
                "control": circuit.control.value,
                "fixed_temperature": circuit.fixed_temperature,
                "max_flow": circuit.max_flow,
                # W32: the water of its own takes the place of the need entered.
                "needed": None if water_answered(circuit) else circuit.needed,
                **mixing_view(circuit, installation),
                **own_water_view(  # W32
                    circuit, config.installation, asks_excess(circuit, config.control)
                ),
                # I29.2: a mixing circuit's mixed water's sensor (the user's own) and its
                # setpoint's sensor (I29.1), whose histories the page's chart draws.
                **mixing_entities(circuit, mixed_sensors, entities),
                # I30: every circuit's supply and return — a straight one's the boiler's.
                **circuit_water_entities(circuit, config),
                # W9: ``held_open`` as at this answer; the page then follows "Valve held open".
                "zones": [
                    {
                        "entity_id": zone.zone_id,
                        "emitter": zone.emitter.value,
                        "held_open": zone.zone_id in held_open,
                    }
                    for zone in installation.zones
                    if zone.circuit_id == circuit.circuit_id
                ],
            }
            for circuit in installation.circuits
        ],
        "signals": {signal.value: entity_id for signal, entity_id in config.signals.items()},
        # O10: the no-pump note names Pump running only where the settings offer it.
        "pump_offered": pump_signal_offered(entry.options),
        # I14.20: the user's own hot-water controls, used from the page through Home Assistant's
        # own actions — the plugin writes nothing for hot water.
        "hot_water_controls": dict(config.hot_water_controls),
        "weather": config.weather,
        # I14.16: the helper VT's central boiler switches — when VT asked for heat, for the
        # page's lane; the user's own entity, none of VT's data (I12). None without control.
        "heat_demand": config.vt_boiler_helper,
        "entities": dict(sorted(entities.items())),
        # F39: the feature each of those entities belongs to, so the page tells an alarm whose
        # feature is off now (the Features sensor's `inactive`) from one that cannot be judged.
        "features_of": {
            key: feature.value
            for key in sorted(entities)
            if (feature := feature_of(key)) is not None
        },
        "curve": _curve_settings(coordinator),
        # The monitor's own short-burn length, so the page marks short burns as the monitor does.
        "short_burn_min": config.monitor.monitor.short_burn_s / 60.0,
        # I14.4: VT has handed no room over and needs reloading once, as its repair says — the
        # Rooms tile says so.
        "vt_reload_needed": reload_needed(hass, coordinator),
        # I14.8: each room's name as the plugin gives it — a thermostat a parent drives by the
        # parent's — so the Rooms tile names each room once.
        "room_names": {room: coordinator.link.zone_name(room) for room in coordinator.link.rooms()},
        # I14.12 (N30): VT's central boiler's two thresholds as the user picked them, for the
        # page's tile, which reads their states in the browser.
        "vt_thresholds": picked,
        # I16.3: each room's answer — can it call the boiler by itself — against the thresholds
        # as the plugin read them now, with its wait at full demand; none without control.
        "zones_call": None if picked is None else zones_call_view(coordinator, picked),
        # The owner, 2027-01-01: where Zone Boiler Demand is set up, its domain and its heat call,
        # whose state the page reads in the browser, as the thresholds'. Shown only.
        "zone_boiler_demand": None
        if (demand := zone_boiler_demand_heat_call(hass)) is None
        else {"domain": demand[0], "heat_call": demand[1]},
    }


def own_entities(hass: HomeAssistant, coordinator: SmartBoilerCoordinator) -> dict[str, str]:
    """The plugin's own entities this run creates, by key. By domain and unique ID: an earlier
    version's entry with the same key in another domain (the Control switch, I11.3) never stands
    for one."""
    entry = coordinator.config_entry
    registry = er.async_get(hass)
    prefix = f"{entry.entry_id}_"
    created = coordinator.expected_entities
    return {
        found.unique_id.removeprefix(prefix): found.entity_id
        for found in er.async_entries_for_config_entry(registry, entry.entry_id)
        if found.unique_id.startswith(prefix) and (found.domain, found.unique_id) in created
    }


def zones_call_view(
    coordinator: SmartBoilerCoordinator, picked: dict[str, str | None]
) -> dict[str, Any]:
    """I16.3: VT's thresholds as read now — the device count, the power in watts; ``None`` where
    not known — and each room's answer, with its name (a thermostat under a parent by both,
    I14.8), and its wait over the last day and week in seconds, VT's activation delay
    (``activation_delay_s``; ``None`` where not known) left out of each wait. ``marked`` (W66): the
    user marked it as too small to heat alone and the mark holds (``small_rooms``); the answer
    beside it stays VT's own. Information only."""
    now = dt_util.utcnow().timestamp()
    thresholds, views = coordinator.zones_call(picked, now)
    link, marked = coordinator.link, coordinator.small_rooms
    zones = []
    for view in views:
        room, own = link.zone_name(view.zone_id), link.thermostat_name(view.zone_id)
        call = view.call
        zones.append(
            {
                "entity_id": view.zone_id,
                "name": room if own in (room, view.zone_id) else f"{room} ({own})",
                "answer": call.answer.value,
                "from_percent": None
                if call.from_demand is None
                else math.ceil(round(call.from_demand * 100, 6)),
                "decided_by": call.decided_by,
                "partial": call.partial,
                "marked": view.zone_id in marked,
                "day": None if view.day is None else asdict(view.day),
                "week": None if view.week is None else asdict(view.week),
            }
        )
    return {
        "devices": thresholds.devices,
        "power_w": thresholds.power_w,
        "activation_delay_s": link.activation_delay(),
        "zones": zones,
    }


def _page_bounds(options: Any, system: str) -> dict[str, dict[str, Any]]:
    """I14.12: what the page may change, each with the settings' bounds, step and unit — read
    from the page's own form, so the page and the settings never differ. I14.13: in Home
    Assistant's unit ``system``, as the form shows them, with the value the form shows: the page
    sends it back unchanged, and the value stored stays as it is."""
    found: dict[str, dict[str, Any]] = {}
    schema, _shown = in_system_unit(page_schema(options), system)
    for marker, field in schema.schema.items():
        config = field.config
        found[str(marker)] = {
            "min": config["min"],
            "max": config["max"],
            "step": config["step"],
            "unit": config.get("unit_of_measurement"),
            "value": marker_value(marker),
        }
    return found


def _curve_settings(coordinator: SmartBoilerCoordinator) -> dict[str, Any] | None:
    """The curve's settings where control sets the water; ``None`` otherwise (monitoring only,
    or a relay that switches heating on and off)."""
    control = coordinator.control_now()  # the outdoor mean from the rooms VT hands over (I13.8)
    loop = control.loop.control
    if not control.configured or loop.on_off:
        return None
    curve, limits = loop.curve, loop.limits
    return {
        # I14.11: the slope and shift from the 20 °C reference; the curve's own room temperature
        # and design point follow from them. I14.12: always set — the default until changed.
        "slope": round(slope_of(curve), 2),
        "shift": curve.offset,
        "room": curve.room,
        "design_outdoor": curve.design_outdoor,
        # The water at the curve's design point, the shift in it: where the page's handle sits.
        "design_flow": curve.flow(curve.design_outdoor),
        # The owner's decision of 2026-11-30: no lowest water entered where none is assumed —
        # the page shows "—" and asks for the manual's value, not the stand-in.
        "hard_min": None if control.lowest_water_stand_in else limits.hard_min,
        "hard_max": limits.hard_max,
        "circuit_max": loop.circuit_max,
        "boiler_max": loop.boiler_max,
        # I22 (the owner's decision of 2026-12-08): the comfort correction is not offered, and
        # the page says nothing of it.
        "advanced": coordinator.config_entry.options.get(LEVEL) == LEVEL_ADVANCED,
        # I14.12: the pace control keeps, and what the page may change, with the settings'
        # bounds.
        "ramp_k_per_min": loop.ramp_k_per_min,
        # W55: the fall after a warmer circuit; None: the ramp's rate.
        "fall_k_per_min": loop.fall_k_per_min,
        "decision_interval_min": loop.decision_interval_s / 60.0,
        "page": _page_bounds(
            coordinator.config_entry.options,
            system_unit(coordinator.hass.config.units.temperature_unit),
        ),
    }


@websocket_command({vol.Required("type"): f"{DOMAIN}/installation"})
@callback
def ws_installation(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    connection.send_result(msg["id"], installation_view(hass, coordinator))


_OUTDOOR = vol.All(vol.Coerce(float), vol.Range(min=-40.0, max=40.0))


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/curve",
        **{vol.Optional(key): vol.Coerce(float) for key in (*CURVE_KEYS, *LIMIT_KEYS)},
        vol.Optional("outdoor_from", default=-25.0): _OUTDOOR,
        vol.Optional("outdoor_to", default=20.0): _OUTDOOR,
        vol.Optional("step", default=0.5): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=10)),
    }
)
@callback
def ws_curve(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The curve's points for the settings in use, or for draft values given in the message —
    a preview only: nothing is saved. The problems are the settings' own checks, by their
    translation keys; ``invalid_curve`` where the values cannot make a curve at all."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    control = coordinator.control_now()  # the outdoor mean from the rooms VT hands over (I13.8)
    loop = control.loop.control
    if not control.configured or loop.on_off:
        connection.send_error(msg["id"], NO_CURVE, "control does not set the water")
        return
    try:
        slope = msg.get("slope", slope_of(loop.curve))
        curve = curve_of(slope, msg.get("shift", loop.curve.offset))
        limits = replace(loop.limits, **{key: msg[key] for key in LIMIT_KEYS if key in msg})
    except ValueError:
        connection.send_result(msg["id"], {"points": [], "problems": [INVALID_CURVE]})
        return
    problems = [key for _field, key in curve_problems(curve, limits.hard_min)]
    if lowest_above_max(replace(loop, curve=curve, limits=limits)):
        problems.append("hard_min_above_max")
    try:
        points = curve_points(
            curve,
            limits,
            loop.circuit_max,
            loop.boiler_max,
            msg["outdoor_from"],
            msg["outdoor_to"],
            step=msg["step"],
        )
    except ValueError as err:
        connection.send_error(msg["id"], INVALID_RANGE, str(err))
        return
    connection.send_result(
        msg["id"], {"points": [list(point) for point in points], "problems": problems}
    )


@websocket_command(
    {vol.Required("type"): f"{DOMAIN}/days", vol.Optional("since"): vol.Coerce(float)}
)
@callback
def ws_days(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The daily summaries kept (a year at most), oldest first, in their stored form; ``since``:
    only the days that start at or after it (a Unix time). With them, the last 12 weeks' gas per
    degree-day as ``core.weekly`` reckons it, each with its band from the signature's scatter,
    and the energy signature as ``core.signature``
    fits it through the heating threshold in use (I10.7), both over every day kept.

    W63: the signature is fitted over the days of the gas source in use only
    (``coordinator.gas_key``), saying how many it left out; the weeks' band keeps every day, as
    before, from a signature of its own. The answer also names the gas source (``gas_source``)
    and whether the settings offer gas rates at all (``gas_rates_offered``), so the page says
    what to set up where there is no day to show."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    since = msg.get("since")
    days = sorted(coordinator.daily.values(), key=lambda day: day.start)
    level = _heating_threshold(coordinator)
    signature = signature_in_use(coordinator)
    # The weeks keep their band from every day kept, whatever its gas source: unchanged (W63).
    every_day = energy_signature(days, level)
    connection.send_result(
        msg["id"],
        {
            "days": [day.to_dict() for day in days if since is None or day.start >= since],
            "weeks": [
                asdict(week)
                for week in weekly_use(
                    days,
                    WEEKS_SHOWN,
                    # I13.5: the band from the house's own scatter — the watched days' line,
                    # else the controlled days'.
                    every_day.observing.fitted or every_day.control.fitted,
                )
            ],
            "signature": _signature(signature),
            "gas_unit": gas_meter_unit(hass, coordinator),
            "gas_source": gas_source(coordinator.config),
            "gas_rates_offered": _gas_rates_offered(coordinator.config_entry.options),
        },
    )


def _heating_threshold(coordinator: SmartBoilerCoordinator) -> float | None:
    """The heating threshold in use, °C; unknown before the first look at the boiler."""
    data: MonitorData | None = coordinator.data  # none before the first look at the boiler
    if data is None:
        return None
    threshold = data.parameters.get(ParameterKey.HEATING_THRESHOLD).effective()
    return None if threshold is None else threshold.value


def signature_in_use(coordinator: SmartBoilerCoordinator) -> Signature:
    """The energy signature over the days kept of the gas source in use, through the heating
    threshold in use (I10.7, W63): the page's and the AI assistants'."""
    return energy_signature(
        coordinator.daily.values(), _heating_threshold(coordinator), coordinator.gas_key
    )


def _gas_rates_offered(options: Mapping[str, Any]) -> bool:
    """W63: whether the settings can offer the gas rates and the modulation they estimate the
    gas from — not for an electric or an oil boiler, and not for a relay that reads nothing
    else, which sees only its own signals; a fuel that is not said keeps them offered."""
    return stored_heat_source(options) not in (
        HeatSource.ELECTRIC,
        HeatSource.OIL,
    ) and signal_shown(options, Signal.MODULATION.value, True)


def gas_meter_unit(hass: HomeAssistant, coordinator: SmartBoilerCoordinator) -> str | None:
    """The gas meter's unit as its entity reports it now; ``None`` without a meter — the days'
    gas is then estimated in the unit of the boiler's gas figures (P-75)."""
    entity = coordinator.config.signals.get(Signal.GAS_METER)
    state = hass.states.get(entity) if entity else None
    unit = state.attributes.get("unit_of_measurement") if state is not None else None
    return str(unit) if unit else None


def _signature(signature: Signature) -> dict[str, Any]:
    def fit(found: SignatureFit) -> dict[str, Any]:
        line = found.line
        return {
            "line": None if line is None else {**asdict(line), "balance": line.balance},
            "reason": None if found.reason is None else found.reason.value,
            # W63: the heating days of the group and their spread, for the page's reason.
            "days": found.days,
            "spread_k": found.spread,
        }

    compared = signature.comparison
    return {
        "days": [asdict(day) for day in signature.days],
        "observing": fit(signature.observing),
        "control": fit(signature.control),
        "comparison": None if compared is None else asdict(compared),
        # W63: the days left out for their gas source.
        "left_out": signature.left_out,
        # What a line needs, so the page says why there is none (``core.building``'s rules).
        "min_days": MIN_FIT_DAYS,
        "min_spread_k": MIN_OUTDOOR_SPREAD_K,
    }


def _burns(burns: Iterable[ClassifiedBurn]) -> list[dict[str, Any]]:
    return [
        {
            "start": classified.burn.start,
            "end": classified.burn.end,
            "kind": classified.kind.value,
            "start_seen": classified.burn.start_seen,
            "end_seen": classified.burn.end_seen,
        }
        for classified in burns
    ]


def history_window(start: float, end: float, now: float) -> tuple[float, float] | str:
    """I18.1: a window of the page's within the plugin's history — its last ``HISTORY_DAYS``,
    never past now — or the code it is refused with: one that ends before it starts (or as it
    starts), one longer than the history, one with no part in it."""
    floor = now - HISTORY_DAYS * DAY
    if not (math.isfinite(start) and math.isfinite(end)):
        return WINDOW_OUTSIDE
    if end <= start:
        return WINDOW_REVERSED
    if end - start > HISTORY_DAYS * DAY:
        return WINDOW_TOO_LONG
    if end <= floor or start >= now:
        return WINDOW_OUTSIDE
    return max(start, floor), min(end, now)


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/burns",
        # I18.1: a window of the page's own, both or neither (Unix times).
        vol.Inclusive("start", "window"): vol.Coerce(float),
        vol.Inclusive("end", "window"): vol.Coerce(float),
    }
)
@async_response
async def ws_burns(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The burns of the monitor's last analysis, as it classified them — heating, hot water or
    unknown — with when that analysis ran: the page draws the monitor's own burns and judges
    none itself. None before the first analysis.

    I18.1: with ``start`` and ``end``, the burns of that window instead, worked out now by the
    monitor's own rules (``core.daily.summarize_window``) on a copy of the history, off the
    event loop — and with them the window used (within the history, never past now), the
    heating burns counted as a day's summary counts them and the Burner tab's tiles for it,
    each as its sensor computes it for the last 24 h (``sensor.burner_metrics``). A window the
    history cannot hold is refused with its own code (``history_window``)."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    if "start" not in msg:
        analysed = coordinator.analysis
        connection.send_result(
            msg["id"],
            {"at": None, "burns": []}
            if analysed is None
            else {"at": analysed.at, "burns": _burns(analysed.day.burns)},
        )
        return
    now = dt_util.utcnow().timestamp()
    window = history_window(msg["start"], msg["end"], now)
    if isinstance(window, str):
        connection.send_error(msg["id"], window, WINDOW_REFUSALS[window])
        return
    start, end = window
    low, high = burn_search(start, end, now)
    # Only what the search reads, cut where the analysis cuts its own copy.
    copy = coordinator.history.copy_window(max(low, now - HISTORY_DAYS * DAY), high)
    summary = await hass.async_add_executor_job(
        summarize_window,
        copy,
        coordinator.parameters,
        start,
        end,
        coordinator.monitor_options(),
        now,
    )
    heating = summary.heating
    connection.send_result(
        msg["id"],
        {
            "at": now,
            "start": start,
            "end": end,
            "burns": _burns(summary.burns),
            "heating": {
                "starts": heating.starts,
                "complete_burns": heating.complete_burns,
                "short_burns": heating.short_burns,
                "very_short_burns": heating.very_short_burns,
                "burn_s": heating.burn_s,
            },
            "metrics": burner_metrics(summary),
        },
    )


def _charge(charge: Charge | None, now: float) -> dict[str, Any] | None:
    if charge is None:
        return None
    return {
        "start": charge.start,
        "end": charge.end,
        "seconds": charge.seconds(now),
        "start_seen": charge.start_seen,
        "end_seen": charge.end_seen,
        "temperature_start": charge.temperature_start,
        "temperature_end": charge.temperature_end,
    }


def hot_water_view(
    coordinator: SmartBoilerCoordinator, since: float | None, now: float
) -> dict[str, Any]:
    """I14.20: the boiler's hot-water charges as ``core.hot_water`` reads them from the history —
    the last one ended, the one running, those since ``since`` (the page's midnight; Home
    Assistant's without it) and, for a tank, the start difference they show. Nothing without
    "hot water active"."""
    history = coordinator.history
    tank = coordinator.config.installation.boiler.dhw is DhwType.STORAGE
    found: list[Charge] = []
    if history.is_mapped(Signal.DHW_ACTIVE):
        temperature = (
            history.signal(Signal.DHW_TEMPERATURE)
            if history.is_mapped(Signal.DHW_TEMPERATURE)
            else None
        )
        found = charges(
            history.signal(Signal.DHW_ACTIVE), temperature, now - HISTORY_DAYS * DAY, now
        )
    start = dt_util.start_of_local_day().timestamp() if since is None else since
    totals = charge_totals(found, start, now)
    setpoint = (
        history.signal(Signal.DHW_SETPOINT) if history.is_mapped(Signal.DHW_SETPOINT) else None
    )
    difference = start_difference(found, setpoint) if tank else None
    return {
        "mapped": history.is_mapped(Signal.DHW_ACTIVE),
        "last": _charge(last_finished(found), now),
        "ongoing": _charge(ongoing(found), now),
        "since": start,
        "count": totals.count,
        "seconds": totals.seconds,
        "start_difference": None
        if difference is None
        else {"kelvin": difference.kelvin, "charges": difference.charges},
        "min_charges": MIN_CHARGES,
    }


@websocket_command(
    {vol.Required("type"): f"{DOMAIN}/hot_water", vol.Optional("since"): vol.Coerce(float)}
)
@callback
def ws_hot_water(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """I14.20: the boiler's hot-water charges (``hot_water_view``); ``since``: the start of the
    page's today, a Unix time."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    connection.send_result(
        msg["id"], hot_water_view(coordinator, msg.get("since"), dt_util.utcnow().timestamp())
    )


@websocket_command({vol.Required("type"): f"{DOMAIN}/hot_water_request"})
@callback
def ws_hot_water_request(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """I22: the hot-water request as the tile shows it — on or off, when asked and until when,
    why a press would be refused now, and how the last one ended."""
    coordinator = running_coordinator(hass)
    runner = None if coordinator is None else coordinator.hot_water_request
    if runner is None:
        _not_running(connection, msg)
        return
    connection.send_result(msg["id"], runner.view(dt_util.utcnow().timestamp()))


@websocket_command({vol.Required("type"): f"{DOMAIN}/hot_water_request/start"})
@require_admin
@async_response
async def ws_hot_water_request_start(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """I22: make a hot-water request — an administrator only. ``refused``: why it was not
    taken, ``None`` once it is on; with the tile's view after it. Nothing is written to the
    boiler."""
    coordinator = running_coordinator(hass)
    runner = None if coordinator is None else coordinator.hot_water_request
    if runner is None:
        _not_running(connection, msg)
        return
    refused = await runner.async_request()
    connection.send_result(
        msg["id"], {"refused": refused, **runner.view(dt_util.utcnow().timestamp())}
    )


@websocket_command(
    {vol.Required("type"): f"{DOMAIN}/journal", vol.Optional("since"): vol.Coerce(float)}
)
@async_response
async def ws_journal(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """The journal, oldest first — from ``since`` on where it is given — with how long and how
    many entries it keeps (I10.6). W34: a reset of a measured building value, and its undo, carry
    who pressed as ``user_name`` for an administrator only — the user's name, the empty text
    where the user no longer exists, the key absent for an automation; any other reader gets no
    name, and no reader gets a user ID."""
    coordinator = running_coordinator(hass)
    found = None
    if coordinator is not None:
        names = None
        journal = coordinator.journal
        if journal is not None and connection.user is not None and connection.user.is_admin:
            names = await _user_names(hass, journal.entries)
        found = journal_view(coordinator, msg.get("since"), names)
    if found is None:
        _not_running(connection, msg)
        return
    connection.send_result(msg["id"], found)


async def _user_names(hass: HomeAssistant, entries: Iterable[Any]) -> dict[str, str]:
    """The names of the users the journal's entries name, by their IDs; the empty text for a user
    that no longer exists."""
    names: dict[str, str] = {}
    for entry in entries:
        user_id = getattr(entry, "user", None)
        if user_id is None or user_id in names:
            continue
        user = await hass.auth.async_get_user(user_id)
        names[user_id] = "" if user is None or not user.name else user.name
    return names


def journal_view(
    coordinator: SmartBoilerCoordinator,
    since: float | None,
    names: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    """The journal's entries in their stored form, oldest first — from ``since`` on where it is
    given —, with how long and how many entries it keeps; ``None`` before the journal is set
    up. The page's command and the AI assistants' journal tool read it (``plan-m-mcp.md``).
    W34: no user ID is ever given; an entry that has a user — a person pressed — has
    ``by_person``, and ``user_name`` where ``names`` (the users' names by ID) is given, which
    only the page's command does, for an administrator."""
    journal = coordinator.journal
    if journal is None:
        return None
    entries = []
    for entry in journal.entries:
        if since is not None and entry.at < since:
            continue
        stored = entry_to_stored(entry)
        user_id = stored.pop("user", None)
        if user_id is not None:
            stored["by_person"] = True
            if names is not None:
                stored["user_name"] = names.get(user_id, "")
        entries.append(stored)
    return {"entries": entries, "days": JOURNAL_DAYS, "max": JOURNAL_MAX}


# VD5: a room's window as the thermostat widget tells it.
WINDOW_OPEN = "open"
WINDOW_WARMING_BACK = "warming_back"  # closed, the room still warming back (I12.10)
WINDOW_CLOSED = "closed"
WINDOW_STATES = (WINDOW_OPEN, WINDOW_WARMING_BACK, WINDOW_CLOSED)


def zone_view(
    hass: HomeAssistant, coordinator: SmartBoilerCoordinator, vt_entry_id: str
) -> dict[str, Any]:
    """VD5 (``plan-vd-vtherm-dashboard.md``): one of VT's thermostats by its config entry, as the
    VTherm Dashboard names it, from what the plugin knows — its last look for a room's values.
    ``role``: what it is to the plugin (``vtherm_link.ThermostatRole``). For a room: whether it
    calls for heat (``core.demand``), whether the plugin holds a valve of it open for the
    boiler's pump or is closing it (``held_open``, W9), its circuits, each with how its water is
    made (``CircuitControl``) and whether the room lacks most there (the critical zone,
    ``core.critical_zone``), ``critical`` for any of them, its shortfall in kelvin — its setpoint
    minus its temperature, below 0 above it; none while its temperature is not trusted — and its
    window (``WINDOW_STATES``). ``on_purpose``: one VT's central boiler does
    not count that the user left outside the boiler in the plugin's settings (I14.8); ``children``:
    a parent's thermostats, by name. ``None`` where not known; read only. In a house where anyone
    has water other than the main curve's, a room has two keys more (``room_water_view``)."""
    return thermostat_view(coordinator, thermostat_of_entry(hass, vt_entry_id))


def room_water_view(coordinator: SmartBoilerCoordinator, entity_id: str) -> dict[str, Any]:
    """W32 (R8): what a room's water is and whose water the boiler gives now, both as control has
    them (``core.controller.water_groups``, ``ControlStatus.water_source``). ``room_waters``: the
    groups the room is of — two where it is on two circuits —, each with its ID, what its water
    follows (``core.water.WaterChoice``) and whether that water is a value of its own the boiler
    is given apart (``own_setpoint``). ``water_source``: Control state's attributes, ``None``
    where control does not say. No keys at all in a house where everyone shares the main curve,
    nor for a room marked outside the boiler on purpose, whose call sets no water."""
    control, waters = coordinator.control, coordinator.waters
    if control is None or waters.groups == ONE_WATER.groups:
        return {}
    if entity_id in coordinator.config.installation.outside_zones:
        return {}
    return {
        "room_waters": [
            {
                "group": group.group_id,
                "choice": group.choice.value,
                "own_setpoint": group.own_setpoint,
            }
            for group in water_groups(coordinator.config.control.loop.control)
            if waters.has(group.group_id, entity_id)
        ],
        "water_source": water_source_attributes(control.status.water_source) or None,
    }


def thermostat_view(coordinator: SmartBoilerCoordinator, entity_id: str | None) -> dict[str, Any]:
    """One of VT's thermostats by its climate entity, as ``zone_view`` tells it — the AI
    assistants' rooms tool tells each this way (``plan-m-mcp.md``)."""
    link = coordinator.link
    role = ThermostatRole.UNKNOWN if entity_id is None else link.role(entity_id)
    view: dict[str, Any] = {
        "role": role.value,
        "entity_id": entity_id,
        "calling": None,
        "held_open": False,
        "circuits": [],
        "critical": None,
        "deficit": None,
        "window": None,
        "on_purpose": False,
        "children": [],
    }
    if entity_id is None or role is ThermostatRole.UNKNOWN:
        return view
    config = coordinator.config
    if role is ThermostatRole.OUTSIDE:
        view["on_purpose"] = entity_id in config.installation.outside_zones
        return view
    if role is ThermostatRole.PARENT:
        view["children"] = [link.thermostat_name(child) for child in link.children(entity_id)]
        return view
    view["held_open"] = entity_id in rooms_held_open(coordinator)
    data = coordinator.data
    installation = config.installation.with_rooms(link.rooms())
    controls = {c.circuit_id: c.control.value for c in installation.circuits}
    circuits = []
    for circuit_id in dict.fromkeys(
        z.circuit_id for z in installation.zones if z.zone_id == entity_id
    ):
        critical = None if data is None else data.critical.get(circuit_id)
        circuits.append(
            {
                "id": circuit_id,
                "name": config.circuit_names.get(circuit_id, circuit_id),
                # How its water is made: a circuit without a name is told by what it is (U2).
                "control": controls.get(circuit_id),
                "critical": None
                if critical is None or critical.status is not SelectionStatus.OK
                else critical.zone_id == entity_id,
            }
        )
    view["circuits"] = circuits
    lacks = [circuit["critical"] for circuit in circuits]
    view["critical"] = True if True in lacks else (False if lacks and None not in lacks else None)
    view |= room_water_view(coordinator, entity_id)
    seen = None if data is None else data.zones.get(entity_id)
    if seen is None:
        return view
    state = seen.state
    if state.is_known(data.now, ZONE_MAX_AGE_S):
        view["calling"] = zone_calls(state)
    if not state.room_sensor_lost and state.deficit is not None:
        view["deficit"] = round(state.deficit, 2)
    if state.reported_at is not None:
        hold = coordinator.window_hold(entity_id)
        view["window"] = (
            WINDOW_OPEN
            if state.window_open
            else WINDOW_WARMING_BACK
            if hold.closed_at is not None
            else WINDOW_CLOSED
        )
    return view


@websocket_command({vol.Required("type"): f"{DOMAIN}/zone", vol.Required("vt_entry_id"): str})
@callback
def ws_zone(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """VD5: the thermostat widget's room — one of VT's thermostats by its config entry, the
    ``thermostatId`` the VTherm Dashboard gives (``zone_view``)."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    connection.send_result(msg["id"], zone_view(hass, coordinator, msg["vt_entry_id"]))


# What the page may change (I14.12): the curve's slope and shift, the ramp and the decision
# interval, as the page's own form in the settings names them.
SAVE_KEYS = PAGE_KEYS
NOT_AVAILABLE = "not_available"


def _form_values(schema: Any) -> dict[str, Any]:
    """The values a settings form shows, filled from the stored options: each field's default,
    or, where it has none, its suggested value — a save without one would drop what is stored
    (J4 I10.10, F16)."""
    values: dict[str, Any] = {}
    for marker in schema.schema:
        value: Any = None
        default = getattr(marker, "default", None)
        if callable(default):
            value = default()
        if value is vol.UNDEFINED or value is None or repr(value) == "...":
            value = (getattr(marker, "description", None) or {}).get("suggested_value")
        if value is not None:
            values[str(marker)] = value
    return values


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/curve/save",
        **{vol.Optional(key): vol.Coerce(float) for key in SAVE_KEYS},
        # I28.9, W32: a circuit's own curve and its floor rooms', by the circuit's ID — only those
        # the page's form offers are taken.
        vol.Optional("circuits"): vol.Schema(
            {str: {vol.Optional(key): vol.Coerce(float) for key in PAGE_CIRCUIT_KEYS}}
        ),
    }
)
@require_admin
@async_response
async def ws_curve_save(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Save what the page changed — an administrator only — through the plugin's own settings:
    their form for the page (I14.12; no menu shows it) with the stored values and these changes,
    then "Save and finish". Every check is the settings' own and the save is theirs, with its one
    reload. A value the form does not take now — the ramp at the simple level, say — cannot be
    changed; a form that refuses answers its errors by their translation keys; a save the
    settings would take the user through first (a confirmation, another section) is not made —
    the answer names the step, for the user to finish in the settings; one stored while it ran
    is not saved over (I19.7). Nothing is changed then."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    changes = {key: msg[key] for key in SAVE_KEYS if key in msg}
    for circuit_id, values in msg.get("circuits", {}).items():
        for key, value in values.items():
            changes[page_circuit_field(circuit_id, key)] = value
    options = hass.config_entries.options
    form = await options.async_init(coordinator.config_entry.entry_id, data=PAGE_START)
    flow_id = form["flow_id"]
    try:
        schema = form.get("data_schema")
        offered = set() if schema is None else {str(marker) for marker in schema.schema}
        if form.get("step_id") != PAGE_STEP or schema is None or not set(changes) <= offered:
            connection.send_error(msg["id"], NOT_AVAILABLE, "this cannot be changed now")
            return
        # I19.10: "nan" passes a number box's bounds, and only the save's last check would stop
        # it, as "finish in the settings" with nothing there to finish: refused by its field, as
        # an infinite value is by the box.
        if bad := next((key for key, value in changes.items() if not math.isfinite(value)), None):
            connection.send_result(msg["id"], {"saved": False, "errors": {bad: "out_of_range"}})
            return
        try:
            answer = await options.async_configure(flow_id, {**_form_values(schema), **changes})
        except InvalidData as err:  # outside a field's bounds, as the form's own number box
            field = str(err.path[0]) if err.path else "base"
            refused = {"saved": False, "errors": {field: "out_of_range"}}
            connection.send_result(msg["id"], refused)
            return
        if answer.get("type") is FlowResultType.FORM and answer.get("step_id") == PAGE_STEP:
            errors = dict(answer.get("errors") or {})
            connection.send_result(msg["id"], {"saved": False, "errors": errors})
            return
        journal = coordinator.journal
        if journal is not None:  # the save the settings report next is the page's (I10.6)
            journal.note_page_save(_saved_sections(changes))
        saved = await options.async_configure(flow_id, {"next_step_id": "save"})
        if saved.get("type") is FlowResultType.CREATE_ENTRY:
            connection.send_result(msg["id"], {"saved": True, "errors": {}})
            return
        if journal is not None:
            journal.forget_page_save()
        if saved.get("reason") == CHANGED_MEANWHILE:
            # I19.7: stored while this save ran — a rename the plugin followed, say: not saved
            # over; saved again, the page's flow starts from it.
            refused = {"saved": False, "errors": {"base": CHANGED_MEANWHILE}}
            connection.send_result(msg["id"], refused)
            return
        connection.send_result(
            msg["id"],
            {"saved": False, "errors": {"base": "needs_settings"}, "step": saved.get("step_id")},
        )
    finally:
        with suppress(UnknownFlow):  # a save finishes the flow itself
            options.async_abort(flow_id)


def _saved_sections(changes: dict[str, Any]) -> list[str]:
    """The journal's sections a page save names: the curve — the main one or a circuit's own
    (I28.9, W32) —, control's pace, or both — the curve's where nothing is changed."""
    circuits = any(key.split(".", 1)[0] in PAGE_CIRCUIT_KEYS for key in changes)
    sections = ["curve"] if circuits or {"slope", "shift"} & set(changes) else []
    if {"ramp_k_per_min", "decision_interval_min"} & set(changes):
        sections.append("control")
    return sections or ["curve"]


# --- VD3: the alarms and warnings for the VTherm Dashboard's Overview ----------------------------

# The levels as the Overview orders them: alarms above warnings.
LEVELS = ("alarm", "warning")
# The alarms that judge the water pressure: the pressure's check point names them while active.
PRESSURE_ALARMS = tuple(
    f"alarm_{kind.value}"
    for kind in (AlarmKind.PRESSURE_LOW, AlarmKind.PRESSURE_HIGH, AlarmKind.PRESSURE_FALLING)
)
# A check point: fine, a problem, not known, switched off, or nothing to check with.
OK, PROBLEM, UNKNOWN, OFF, NOT_SET_UP = "ok", "problem", "unknown", "off", "not_set_up"
_VERDICT_STATES = {
    Diagnosis.FINE: OK,
    Diagnosis.WORTH_A_LOOK: PROBLEM,
    Diagnosis.NOT_ENOUGH_DATA: UNKNOWN,
}


def _check(
    key: str, state: str, codes: Iterable[str] = (), value: float | None = None
) -> dict[str, Any]:
    return {"key": key, "state": state, "codes": list(codes), "value": value}


def alarms_view(hass: HomeAssistant, coordinator: SmartBoilerCoordinator) -> dict[str, Any]:
    """The alarms on now as the journal sees them (``journal.observed``: the plugin's own levels
    — a monitor alarm by its level, the long burn, "rooms keep calling" and the outdoor sensor
    warnings, control's alarms alarms), alarms above warnings and by key within each; each with
    its entity, why it is held or what it found, its limit in Home Assistant's unit as its entity
    shows it, when it came on and its evidence, where known. Then the alarms that cannot be
    judged now — each with an entity this run creates —, and the check points. Nothing is judged
    here that the plugin does not judge already."""
    seen = observed(coordinator)
    entities = own_entities(hass, coordinator)
    data: MonitorData | None = coordinator.data  # none before the first look at the boiler
    monitor = {} if data is None else {f"alarm_{k.value}": a for k, a in data.alarms.items()}
    system = system_unit(hass.config.units.temperature_unit)
    journal = coordinator.journal
    active = []
    for key, level in seen.alarms.items():
        if level is None:
            continue
        alarm = monitor.get(key)
        limit = None if alarm is None else alarm.limit
        unit = None if alarm is None else ALARM_LIMIT_UNITS.get(alarm.kind)
        if limit is not None and unit is not None:
            limit = in_system_units({"limit": limit}, {"limit": unit}, system)["limit"]
        why = seen.whys.get(key)
        active.append(
            {
                "key": key,
                "level": level,
                "entity_id": entities.get(key),
                "reason": None if alarm is None else alarm.reason,
                "finding": seen.findings.get(key),
                "limit": limit,
                "since": None if journal is None else journal.came_on(key),
                "why": None if why is None else why_to_stored(why),
            }
        )
    order = {level: index for index, level in enumerate(LEVELS)}
    active.sort(key=lambda found: (order.get(str(found["level"]), len(LEVELS)), str(found["key"])))
    # Those this run has an entity for: an alarm whose feature is inactive is not one — by the
    # configuration (no entity), nor by the zones as they report now (its entity unavailable;
    # F37: rooms that report no valve leave "low flow" off, not unknown).
    unknown = sorted(
        key
        for key, level in seen.alarms.items()
        if level is None and key in entities and feature_active(coordinator, key)
    )
    return {
        "alarms": active,
        "unknown": unknown,
        # I31.10: what each trend among them lacks — the window short of samples, how many it
        # has and how many it needs.
        "shortfalls": {
            key: asdict(short)
            for key in unknown
            if (alarm := monitor.get(key)) is not None and (short := alarm.shortfall) is not None
        },
        "checks": _checks(coordinator, seen),
    }


def _checks(coordinator: SmartBoilerCoordinator, seen: Observed) -> list[dict[str, Any]]:
    """The check points, in the Overview's order, from what the plugin's entities show: the
    boiler link ("Signals"), the signals' health ("Signal problems"), the boiler's own fault as
    boiler protection counts it, the water pressure with its alarms, control's state with its
    alarms, and the boiler diagnosis. Unknown — never "OK" — before the first look at the
    boiler, and wherever an input is not known."""
    data: MonitorData | None = coordinator.data  # none before the first look at the boiler
    config = coordinator.config
    checks: list[dict[str, Any]] = []
    # The boiler link: on while every mapped link signal is fresh (X8).
    if data is None:
        checks.append(_check("link", UNKNOWN))
    elif data.connected is None:
        checks.append(_check("link", NOT_SET_UP))
    else:
        problems = [] if data.connected else connection_problems(coordinator)
        checks.append(_check("link", OK if data.connected else PROBLEM, problems))
    # The signals: each mapped one known and fresh.
    if data is None:
        checks.append(_check("signals", UNKNOWN))
    else:
        mapped = {s: h for s, h in data.health.items() if h.status is not SignalStatus.NOT_MAPPED}
        bad = [s.value for s, h in mapped.items() if h.status is not SignalStatus.OK]
        state = NOT_SET_UP if not mapped else PROBLEM if bad else OK
        checks.append(_check("signals", state, bad))
    # The boiler's own fault: a mapped fault that counts now (unknown counts as none for
    # control; here it is unknown).
    faults = [signal for signal in FAULT_SIGNALS if signal in config.signals]
    if not faults:
        checks.append(_check("boiler_fault", NOT_SET_UP))
    elif data is None:
        checks.append(_check("boiler_fault", UNKNOWN))
    else:
        flags = coordinator.fault_flags(data.snapshot)
        counting = [signal.value for signal, on in flags.items() if on]
        known = all(
            data.health.get(s) is not None and data.health[s].status is SignalStatus.OK
            for s in faults
        )
        state = PROBLEM if counting else OK if known else UNKNOWN
        checks.append(_check("boiler_fault", state, counting))
    # The water pressure, in bar as the plugin reads it, with its alarms on now.
    if Signal.PRESSURE not in config.signals:
        checks.append(_check("pressure", NOT_SET_UP))
    elif data is None:
        checks.append(_check("pressure", UNKNOWN))
    else:
        bar = data.snapshot.number(Signal.PRESSURE, coordinator.max_age(Signal.PRESSURE))
        raised = [key for key in PRESSURE_ALARMS if seen.alarms.get(key)]
        state = PROBLEM if raised else UNKNOWN if bar is None else OK
        checks.append(_check("pressure", state, raised, None if bar is None else round(bar, 2)))
    # Control's state: its mode, then what keeps it from controlling — the blockers while it is not
    # allowed, the alarms that handed the boiler back while it stays so. Never "OK" then: a
    # problem, but for Home Assistant's own start, which passes by itself — VT's settings are not
    # known during it either, as VT hands its thermostats over only at its end.
    control = coordinator.control
    if control is None:
        checks.append(_check("control", NOT_SET_UP))
    else:
        status = control.status
        mode = status.mode
        kept_by = {
            ControlMode.NOT_ALLOWED: status.blockers,
            ControlMode.HANDED_BACK: status.latched_by,
        }
        starting = (
            mode is ControlMode.NOT_ALLOWED
            and HA_STARTING in status.blockers
            and set(status.blockers) <= KEPT_IN_RECOGNITION
        )
        state = (
            PROBLEM
            if status.alarms or (mode in kept_by and not starting)
            else UNKNOWN
            if starting
            else OFF
            if mode is ControlMode.DISABLED
            else OK
        )
        checks.append(_check("control", state, [mode.value, *kept_by.get(mode, ())]))
    # The boiler diagnosis: fine, worth a look, or not enough data yet. Worth a look names, after
    # its verdict, the problems it found, so the Overview says where to look (the owner,
    # 2026-12-11, I31.2).
    analysis = None if data is None else data.analysis
    if analysis is None:
        checks.append(_check("verdict", UNKNOWN))
    else:
        verdict = analysis.diagnosis.diagnosis
        found = (
            [r.code.value for r in analysis.diagnosis.reasons if r.kind is ReasonKind.PROBLEM]
            if verdict is Diagnosis.WORTH_A_LOOK
            else []
        )
        checks.append(_check("verdict", _VERDICT_STATES[verdict], [verdict.value, *found]))
    return checks


@websocket_command({vol.Required("type"): f"{DOMAIN}/alarms"})
@callback
def ws_alarms(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """VD3: the alarms and warnings active now and the check points, for the VTherm Dashboard's
    Overview — read only, for any signed-in user, as the plugin's entities are."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    connection.send_result(msg["id"], alarms_view(hass, coordinator))


@websocket_command({vol.Required("type"): f"{DOMAIN}/gateway"})
@callback
def ws_gateway(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """W29, for the page's card "The boiler and its interface" (``gateway_health``): how often the
    boiler's interface restarted (``gateway``; ``null`` where no restart indicator is followed)
    and the boiler's own counts of failed ignitions and flame losses (``ignition``, W29.8;
    ``null`` where neither is mapped) — read only, for any signed-in user."""
    coordinator = running_coordinator(hass)
    if coordinator is None:
        _not_running(connection, msg)
        return
    now = dt_util.utcnow().timestamp()
    answer = {
        "at": now,
        "gateway": gateway_view(hass, coordinator, now),
        "ignition": ignition_view(hass, coordinator, now),
    }
    connection.send_result(msg["id"], answer)
