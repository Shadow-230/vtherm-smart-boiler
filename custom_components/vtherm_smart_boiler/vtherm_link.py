"""The only module that reads Versatile Thermostat's thermostats and VT's settings.

They go only through ``vtherm_api`` (the user's rule, 2026-11-24/25; I12.7): VT hands each of
its thermostats to the plugin's feature manager, which keeps it here (``register_thermostat``).
The plugin's rooms are the thermostats VT hands over whose ``entry_infos`` say VT's central
boiler counts them (``used_by_controls_central_boiler``; I12.11, the user's decision of
2026-11-25): VT's central boiler decides whether the boiler heats from those alone (``rooms``).
One handed over and not marked is no room (``not_counted``). The link keeps a room it knew while
VT holds no thermostat for it — VT reloading it, or not started yet — as not known rather than
gone (``VThermLink.rooms``, decision 3). A room is matched by its declared
``entity_id`` and named by its declared ``name``; its live values are the members the API
declares (``vtherm_attributes.RUNTIME_MEMBERS``), its settings its ``entry_infos`` — the
thermostat's settings merged over VT's central entry's (VT 10.6.5 ``base_thermostat.py``). VT
started it once it called the manager's ``refresh_state`` (``thermostat_started``: VT calls it
first only once the thermostat is ready), and the duty and valve opening VT applied come from its
power hook (``thermostat_power``: each cycle start, valve update and stop; never for a plain
over_climate). A thermostat VT has not handed over — one VT started before the plugin
registered, until VT's reload — is no room yet: nothing of VT's climate entity stands in for it.
Nothing of SmartPI is read (I12.9), nor VT's central mode (I12.11).

Nothing of VT's climate entities is read, nor goes into the history: the rooms' history is what
the plugin read here, kept in its own store (I12.7b). What the plugin takes from Home Assistant
about VT is Home Assistant's own information, not VT's data (gap 19): VT's version and whether VT
is loaded (its integrations and config entries), and its entity registry — whether VT has climate
entities at all (the first installation's reload repair, ``vt_climates_registered``) and an
entity's area (a circuit's area shortcut, ``rooms_in_area``) and the entities of VT's central
boiler's two thresholds, suggested in the settings for the Boiler page (I14.12,
``vt_threshold_entities``), and the climate entity of one of VT's config entries, by which the
VTherm Dashboard names a thermostat (``plan-vd-vtherm-dashboard.md`` VD5, ``thermostat_of_entry``).
The thresholds' states are read — the one exception to "VT's data only through
``vtherm_api``" (the owner's, 2026-12-01, ``plan-i16-long-burn.md`` decision 6: ``vtherm_api``
0.13.1 has neither) — for the analyses and the advice only, never for control: the zones that cannot
call the boiler by themselves (I16.3, ``read_vt_thresholds``, ``VThermLink.zone_loads``).

VT's central boiler decides whether the boiler heats (I12): its settings reach the plugin in each
handed-over thermostat's ``entry_infos``, read here only to check that its commands switch the
helper the user picked, never the boiler (``vt_central_boiler``). The commands are split by the
plugin's own reading of VT's documented format ``entity_id/domain.service[/attribute:value]``.

The rooms' trust (I12, decision 8): a room's temperature judges the curve only while VT does not
run its thermostat in safety mode — VT's safety event, listened to here while the plugin runs
(``VThermLink.start``) and kept per thermostat until it ends or VT hands over another one —, its
thermometer is available — the room's sensor ``entry_infos`` names, the user's device, its state
read from Home Assistant —, and VT's ``last_temperature_measure`` for it is newer than the
plugin's start (``core.zones.room_trusted``). A room's window is open while VT holds it off for a
window (``hvac_off_reason``), VT's automatic window detection says so (its event), or the window
sensor ``entry_infos`` names reads on (the critical zone's window rule, ``core.critical_zone``).

The outdoor sensor's silence (W21, for the warning only, never for control): the outdoor sensor VT
names in ``entry_infos`` — the user's device, its state read from Home Assistant — and VT's outdoor
clock (``last_ext_temperature_measure``), with VT's safety settings, give each room's views for
``core.vt_safety`` (``safety_rooms``); VT's safety event is also followed, apart from the rooms'
trust, for a watch kept in ``hass.data`` across the plugin's reloads (``outdoor_silence``).
``ZoneState`` and ``RUNTIME_MEMBERS`` hold none of it.

A room's way for the water (W62, for the low-flow warning only, never for control): the user's own
valves and relays ``entry_infos`` names — an over_valve's, an over_climate's regulated valves',
an over_switch's relays — read from Home Assistant, a valve's state over its ``max``, a relay's
state beside VT's own ``is_device_active`` (``_water_path``, ``core.water_path``); VT's share of
the valve (``valve_open``) stays what control and the analyses read.

The rooms' openings (W61, for the start only with enough valves open, ``core.valve_guard``): the
same devices, each with its own reading rather than a room's widest (``VThermLink.openings``), and
from ``entry_infos`` the closed position VT leaves a valve at, the largest openings its user set
and the cycle. What cannot be read is not known, never guessed. While VT reloads a thermostat, the
devices it named last go on being read by their own states.

The valves held open (W9, ``valve_writer``): what a hold judges of a room whose valve VT regulates
(``VThermLink.hold_room``), whether VT still regulates a noted valve (``regulates_valve``), how a
valve's entity reads (``valve_entity``), and what VT last asked to write to each valve, kept with
the thermostat across the plugin's reloads (``thermostat_valve``). Which rooms and valves
the plugin holds that module tells (``VThermLink.held``); nothing is written here.
"""

from __future__ import annotations

import itertools
import logging
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version
from typing import Any

from awesomeversion import AwesomeVersion
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback, valid_entity_id
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_loaded_integration
from homeassistant.util import dt as dt_util

from .const import DOMAIN, OPENTHERM_GW_DOMAIN, VT_DOMAIN
from .core.quiet_thermometer import safety_delay_s
from .core.readings import ZoneState
from .core.valve_guard import Opening
from .core.vt_safety import (
    DEFAULT_MINIMUM,
    OutdoorSilence,
    SafetyRoom,
    SafetyWatch,
    cut_started,
    follow,
)
from .core.water_path import relay_path, valve_reading, widest_valve
from .core.zone_boiler_demand import DemandNow, demand_now
from .core.zone_call import VtThresholds, ZoneLoad
from .core.zones import room_trusted
from .failed_reads import count_failed
from .units import parse_number
from .vtherm_attributes import HOLD_MEMBERS, RUNTIME_MEMBERS, live_zone

_LOGGER = logging.getLogger(__name__)

# VT's thermostats as VT handed them to the plugin's feature manager, for this Home Assistant run:
# kept across the plugin's reloads, as the managers are (``feature_manager``).
THERMOSTATS_KEY = f"{DOMAIN}_vt_thermostats"
# Whether VT has handed any thermostat over in this Home Assistant run (I12.11): one stopped
# while VT reloads leaves it set.
HANDED_OVER_KEY = f"{DOMAIN}_vt_handed_over"
# VT's central boiler settings as a thermostat last handed them over in this Home Assistant run
# (I12): while VT reloads its thermostats none is held, and the last ones stand.
VT_SETTINGS_KEY = f"{DOMAIN}_vt_central_boiler"
# Likewise (W61) VT's activation delay as last told (``vt_delay_last_told``), and by thermostat
# the valves and relays it last named (``_NamedDevices``): both stand while VT reloads.
VT_DELAY_KEY = f"{DOMAIN}_vt_activation_delay"
NAMED_DEVICES_KEY = f"{DOMAIN}_vt_named_devices"
# And each thermostat's name as last declared, and the parent that last drove it (``room_name``): a
# room stays called as it was while VT reloads its thermostats, or has stopped them.
NAMES_KEY = f"{DOMAIN}_vt_names"
PARENTS_KEY = f"{DOMAIN}_vt_parents"
# VT's central boiler commands, as ``entry_infos`` carries them from VT's central entry (VT 10.6.5
# ``const.py``). Set up means both commands: VT's own flow sets "use a central boiler" from them and
# deletes them when it is unticked (``config_flow.py`` 109–112, 1317–1321). That flag is not read:
# VT's flow stores it in every zone too, ``False`` there, and a zone's settings are laid over the
# central entry's (``base_thermostat.py`` 443–446), so a thermostat hands over ``False`` on every
# installation set up through VT (J4 on qas 434f767, 2026-11-27).
ACTIVATION_SERVICE = "central_boiler_activation_service"
DEACTIVATION_SERVICE = "central_boiler_deactivation_service"
# VT's central boiler event (``vtherm_api``'s ``EventType.CENTRAL_BOILER_EVENT``; the same name
# in VT 10.4.0 to 10.6.5): ``central_boiler`` once its command has gone out, or
# ``delayed_activation_sec`` when its activation delay starts (``feature_central_boiler_manager``).
CENTRAL_BOILER_EVENT = "versatile_thermostat_central_boiler_event"
EVENT_SWITCHED = "central_boiler"
EVENT_DELAY = "delayed_activation_sec"
# VT's safety and automatic window events (``vtherm_api``'s ``EventType.SAFETY_EVENT`` and
# ``WINDOW_AUTO_EVENT``; VT 10.6.5 ``feature_safety_manager.py`` 199–227,
# ``feature_window_manager.py`` 301–304 and 357–360): ``type`` "start" or "end", the thermostat
# in ``entity_id`` (``const.py`` ``send_vtherm_event``, 654).
SAFETY_EVENT = "versatile_thermostat_safety_event"
WINDOW_AUTO_EVENT = "versatile_thermostat_window_auto_event"
EVENT_START = "start"
EVENT_END = "end"
# What VT's central boiler commands may do to the helper (I12): turn it on to heat, off to stop.
HELPER_ON = frozenset({("input_boolean", "turn_on"), ("homeassistant", "turn_on")})
HELPER_OFF = frozenset({("input_boolean", "turn_off"), ("homeassistant", "turn_off")})
# The oldest VT supported (I12.6, the user's decision of 2026-11-25): 10.6.5, the newest stable at
# the beta. Its manifest says 10.6.4 (the tag's ``manifest.json``), and Home Assistant reports what
# the manifest says, so the floor is compared as 10.6.4 and named 10.6.5 to the user; a real
# 10.6.4, which drops its API with its last entry, gets the factory again when a VT entry is set
# up (``feature_manager``). Older VT: no registration, control blocked (``vt_too_old``).
VT_OLDEST = "10.6.4"
VT_OLDEST_SHOWN = "10.6.5"
# The VT version the plugin is tested with: the newest release (the owner's rule of 2026-12-07;
# 13.0.1 until 2026-12-25, 13.0.0 until 2026-12-24, 12.1.1 until 2026-12-22, 12.0.0 until
# 2026-12-15, 10.6.5 until 2026-12-07, 10.5.1 until 2026-11-25). The oldest supported stays
# 10.6.5 (the owner, 2026-12-07).
VT_TESTED = "13.0.2"
# From this major version VT keeps the fractional part of its power threshold (VT 13.0.0
# ``feature_central_boiler_manager.py`` 531–534: ``float(...)``); older VT truncates it with
# ``int()`` (12.1.1).
VT_POWER_DECIMALS_FROM = 13
HVAC_OFF_REASON = "hvac_off_reason"  # a member ``vtherm_api`` declares (0.9.0 ``interfaces.py``)
WINDOW_DETECTION = "hvac_off_window_detection"  # VT holds the zone off for a window (``const.py``)
# VT holds the zone off by its central mode — "Stopped", or one it cannot follow — and clears the
# reason once the zone heats again (``const.py``, ``state_manager.py``; VT 10.4.0 to 10.6.5).
CENTRAL_MODE_OFF = "hvac_off_central_mode"
# A thermostat's settings in its ``entry_infos`` (VT 10.6.5 ``const.py``): the user's devices VT
# reads for a room (65, 72), its type (111; the type of a zone VT switches on and off, 113), its
# cycle in minutes (90) and whether VT's central boiler counts it (240).
ROOM_THERMOMETER = "temperature_sensor_entity_id"
WINDOW_SENSOR = "window_sensor_entity_id"
THERMOSTAT_TYPE = "thermostat_type"
OVER_SWITCH = "thermostat_over_switch"
# A thermostat over climates (VT 10.6.5 ``const.py:114``): a radiator head's, or — I14.8 — a
# parent over other VT thermostats, which only its climates tell apart.
OVER_CLIMATE = "thermostat_over_climate"
CYCLE_MIN = "cycle_min"
USED_BY_CENTRAL_BOILER = "used_by_controls_central_boiler"
# I19.5: the thermostat's safety delay in minutes (VT 10.6.5 ``const.py:108``), the user's own
# setting — its own or VT's central entry's, merged into ``entry_infos`` — which VT's safety
# manager reads from them (``feature_safety_manager.py:54``) and compares with the age of its
# ``last_temperature_measure`` (117). Only to name a quiet thermometer (``core.quiet_thermometer``).
SAFETY_DELAY = "safety_delay_min"
# I20.4: the room's humidity sensor, the user's device, and whether VT's humidity feature is on
# for the thermostat (VT 10.6.5 ``const.py`` 66-67): VT reads none where it is off
# (``feature_humidity_manager.py`` 66). ``vtherm_api`` 0.9.0 declares no humidity; VT's sensor
# found by itself on the thermometer's device is not in ``entry_infos``, so the plugin does not
# see it. For the long burn's why only.
HUMIDITY_SENSOR = "humidity_sensor_entity_id"
USE_HUMIDITY = "use_humidity_feature"
# The kinds of device VT's power hook names (``vtherm_api`` 0.9.0 ``underlying_hooks.py``
# ``UnderlyingPowerCommand.underlying_type``: "switch", "valve" or "valve_regulation"): for a
# valve, the applied value is its opening.
VALVE_DEVICES = frozenset({"valve", "valve_regulation"})
# I16.3: what VT's central boiler counts of a zone (VT 10.6.5 ``const.py`` 74-75, 126-128): its
# configured power and that power's unit, and whether an over_climate is regulated by valve —
# then VT runs a proportional algorithm on it, its power following its demand.
DEVICE_POWER = "device_power"
POWER_UNIT = "power_unit"
AUTO_REGULATION_MODE = "auto_regulation_mode"
AUTO_REGULATION_VALVE = "auto_regulation_valve"
# I16.4: what the why of frequent starts tells of VT's set-up (VT 10.6.5 ``const.py`` 104, 237): a
# zone's minimal activation — the shortest "on" VT gives its devices, in seconds
# (``prop_handler_tpi.py`` 94) — and VT's central boiler activation delay, in seconds, from VT's
# central entry (``feature_central_boiler_manager.py`` 82).
MINIMAL_ACTIVATION = "minimal_activation_delay"
ACTIVATION_DELAY = "central_boiler_activation_delay_sec"
# VT turns a power into watts by its unit: only kW is converted (``const.py`` 678-712, its own
# selector key or Home Assistant's unit); any other unit is taken as watts.
_KILOWATT = frozenset({"kw", "kW"})
# A device of the user's that has no state at all: removed, or not set up yet.
_MISSING = "missing"
# The room thermometer's states that leave the room's temperature out (I12, decision 8): gone too,
# as VT then keeps its last reading.
_LOST = frozenset({STATE_UNAVAILABLE, STATE_UNKNOWN, _MISSING})
# The entities a thermostat drives — switches, valves or climates — in its ``entry_infos`` (VT
# 10.6.5 ``const.py:63``, ``CONF_UNDERLYING_LIST``).
UNDERLYING = "underlying_entity_ids"
# W62: what tells a zone's way for the water (VT 10.4.0 to 13.0.2 ``const.py``): an over_valve's
# valves are its underlying entities; an over_climate VT regulates by valve names the valves it
# writes in ``opening_degree_entity_ids``; an over_switch's relays are its underlying entities,
# which ``inverse_switch_command`` turns round.
OVER_VALVE = "thermostat_over_valve"
OPENING_DEGREE = "opening_degree_entity_ids"
INVERSE_SWITCH = "inverse_switch_command"
_RELAY_DOMAINS = ("switch.", "input_boolean.")
# W61: what the user set in VT for the valves it drives, of an over_valve and of an over_climate it
# regulates by valve alike (VT 10.4.0 to 13.0.2 ``thermostat_valve.py``,
# ``thermostat_climate_valve.py``; both steps of ``config_schema.py`` ask for them): VT leaves a
# closed valve at 100 minus ``max_closing_degree`` (0 to 100, normally 100), and opens the valves
# no further than ``max_opening_degrees``, a text with one whole number for each, "80,100".
MAX_CLOSING = "max_closing_degree"
MAX_OPENINGS = "max_opening_degrees"
# W9: the closing entities of an over_climate's regulated valves, each at the place of its opening
# entity in ``OPENING_DEGREE``; VT's two thresholds, percent, of which the larger counts: a share
# under it is a closed valve (VT 14.0.0-beta1 ``thermostat_climate_valve.py`` 78-112); and the first
# major version the plugin holds a valve with: older ones call the boiler for any open valve.
CLOSING_DEGREE = "closing_degree_entity_ids"
OPENING_THRESHOLDS = ("opening_threshold_degree", "auto_regulation_dtemp")
VT_HOLDS_FROM = 14
# W21 (the warning about the outdoor sensor, never for control; VT 13.0.2 ``const.py``,
# ``feature_safety_manager.py``): the outdoor sensor VT names in ``entry_infos`` — the user's own
# device —, its safety minimum, the outdoor clock ``vtherm_api`` declares beside the room's
# (``last_ext_temperature_measure``), and the reason VT gives a room it switched off in safety
# mode. Read apart from ``RUNTIME_MEMBERS``: the rooms' ``ZoneState``, the power hook and control
# see none of it.
OUTDOOR_SENSOR = "external_temperature_sensor_entity_id"
SAFETY_MIN_ON = "safety_min_on_percent"
OUTDOOR_CLOCK = "last_ext_temperature_measure"
SAFETY_OFF = "hvac_off_safety_detection"
HVAC_ACTION = "hvac_action"
HVAC_MODE = "vtherm_hvac_mode"
SAFETY_MEMBERS = (HVAC_MODE, HVAC_ACTION, HVAC_OFF_REASON, OUTDOOR_CLOCK)
# The watch (``core.vt_safety``): VT's ``start`` by room and since when each outdoor sensor has
# been gone, kept for this Home Assistant run across the plugin's reloads, as VT's thermostats are.
SAFETY_WATCH_KEY = f"{DOMAIN}_vt_safety_watch"
# What a thermostat's serial counts from: tells a thermostat VT hands over anew from the old one
# (``_Handed.serial``).
_SERIALS = itertools.count(1)


@dataclass(frozen=True, slots=True)
class ZoneAlgorithm:
    """A zone's settings, from its thermostat's ``entry_infos`` (I12.7)."""

    used_by_central_boiler: bool | None = None
    # K4 (2026-11-17): VT's thermostat type ("thermostat_over_switch", "thermostat_over_valve",
    # "thermostat_over_climate") and its cycle in minutes.
    vtherm_type: str | None = None
    cycle_min: float | None = None
    # PB-47: the thermostat's settings were read; else none of the above can be told (VT has not
    # handed the thermostat over).
    known: bool = False

    @property
    def switches_on_off(self) -> bool:
        """VT switches the zone's heating on and off in its cycle (over_switch, TPI or SmartPI):
        each gap between its pulses can stop the boiler. Valve zones open in proportion."""
        return self.vtherm_type == OVER_SWITCH


@dataclass(frozen=True, slots=True)
class VtCommand:
    """One of VT's central boiler commands, as its documented format gives it."""

    entity_id: str
    domain: str
    service: str
    attribute: str | None = None
    value: str | None = None


class VtBoilerCheck(StrEnum):
    """What VT's central boiler settings say against the helper picked (I12): the blockers."""

    NOT_SET = "vt_central_boiler_not_set"  # not ticked, or a command missing
    NOT_HELPER = "vt_command_not_helper"  # a command switches anything but the helper: two
    # controllers


@dataclass(frozen=True, slots=True)
class VtCentralBoiler:
    """VT's central boiler settings as ``entry_infos`` carries them (I12): its two commands as VT
    keeps them — ``None`` where empty, as when it is unticked in VT, which deletes them."""

    activation: str | None = None
    deactivation: str | None = None

    def check(self, helper: str | None) -> tuple[VtBoilerCheck | None, str | None]:
        """Whether VT's central boiler switches the helper alone: set up, with both commands —
        with one only, the helper would never turn back — the activation command turning
        ``helper`` on, the deactivation command turning it off. The problem, and the entity a
        command targets instead — the command as VT keeps it where the plugin cannot read it —
        for the user to see; ``(None, None)`` where all is right."""
        if self.activation is None or self.deactivation is None:
            return VtBoilerCheck.NOT_SET, None
        for raw, allowed in ((self.activation, HELPER_ON), (self.deactivation, HELPER_OFF)):
            command = parse_vt_command(raw)
            if command is None:
                return VtBoilerCheck.NOT_HELPER, raw
            does = (command.domain, command.service)
            if command.entity_id != helper or does not in allowed or command.attribute:
                return VtBoilerCheck.NOT_HELPER, command.entity_id
        return None, None


@dataclass(frozen=True, slots=True)
class RoomOpenings:
    """W61: a room's valves and relays, each as it reads now (``VThermLink.openings``).

    ``tells``: whether the room's thermostat names devices that tell an opening at all — not a
    plain over_climate, nor a thermostat VT has not handed over in this Home Assistant run.
    ``reach``: the most its devices can add up to, percent points; ``None`` where it tells none.
    ``reach_unread``: VT's largest openings are set but cannot be read, so each counts as 100.
    ``regulated``: an over_climate whose valves VT regulates. ``cycle_s``: VT's cycle."""

    room_id: str
    tells: bool
    openings: tuple[Opening, ...] = ()
    reach: float | None = None
    reach_unread: bool = False
    regulated: bool = False
    cycle_s: float | None = None


@dataclass(frozen=True, slots=True)
class HoldTold:
    """W9: a room whose valve VT regulates, as the rule of the valves held open sees it
    (``VThermLink.hold_room``). ``heats``: in mode heat, not "auto" or heat_cool. ``shed``: VT's
    power shedding holds it. ``temperature``: ``None`` where it is not trusted. ``shut_at``: VT's
    closed position, percent. ``valves``: each opening entity with its closing entity, if it has
    one. ``thresholds``: VT's two, percent; the larger counts. ``share``: what VT last applied, 0 to
    1, since it started the room. ``last_asked``: what VT last asked to write to each opening
    entity since it handed the room over."""

    heats: bool
    window_open: bool
    shed: bool
    temperature: float | None
    target: float | None
    shut_at: float
    valves: tuple[tuple[str, str | None], ...]
    thresholds: tuple[float | None, ...]
    cycle_s: float | None
    share: float | None
    started: bool
    last_asked: tuple[tuple[str, float], ...] = ()


@dataclass(frozen=True, slots=True)
class ValveEntity:
    """W9: a valve's opening or closing entity as it reads now, in its own units; ``None``: not
    told, or no number. ``known``: Home Assistant has a state or a registry entry of it. ``name``:
    as the user sees it, while it has a state."""

    position: float | None = None
    least: float | None = None
    greatest: float | None = None
    step: float | None = None
    known: bool = False
    name: str | None = None


@dataclass(frozen=True, slots=True)
class VtCapabilities:
    vt_loaded: bool
    vt_version: str | None
    vtherm_api_version: str | None


def zone_underlying_entities(hass: HomeAssistant, entity_id: str) -> tuple[str, ...] | None:
    """The entities VT drives for a zone, from its thermostat's ``entry_infos``; ``None`` where
    they cannot be read — VT has not handed the thermostat over, or its settings hold no list."""
    thermostat = vt_thermostat(hass, entity_id)
    return None if thermostat is None else _underlying(thermostat)


def _underlying(thermostat: Any) -> tuple[str, ...] | None:
    raw = _entry_infos(thermostat).get(UNDERLYING)
    if not isinstance(raw, list | tuple):
        return None
    return tuple(item for item in raw if isinstance(item, str) and item)


def zones_on_boiler_thermostat(
    hass: HomeAssistant, zones: Sequence[str], boiler_entities: Sequence[str]
) -> list[str]:
    """X5.19, the wall-thermostat decision: the zones VT builds on the boiler's or the gateway's
    own thermostat — a climate among the zone's underlying entities that ``opentherm_gw``
    registered, or that sits on the same device as an entity the plugin maps as a boiler signal
    or controls through (``boiler_entities``; provisional, K4: also the OTGW firmware's MQTT
    climate and an EMS thermostat's). Such a zone would ask for heat whenever the flame burns. A
    zone whose thermostat VT has not handed over cannot be read and is not counted: the check
    repeats at every step."""
    registry = er.async_get(hass)
    devices = {
        registered.device_id
        for entity in boiler_entities
        if (registered := registry.async_get(entity)) is not None and registered.device_id
    }
    found: list[str] = []
    for zone in zones:
        for underlying in zone_underlying_entities(hass, zone) or ():
            if not underlying.startswith("climate."):
                continue
            registered = registry.async_get(underlying)
            if registered is None:
                continue
            if registered.platform == OPENTHERM_GW_DOMAIN or (
                registered.device_id is not None and registered.device_id in devices
            ):
                found.append(zone)
                break
    return found


def relay_used_by_zone(hass: HomeAssistant, entity_id: str) -> bool:
    """R2: a VT thermostat — any of them, not only the plugin's zones — lists the entity among
    the devices it drives (its ``entry_infos``): it switches it for a room, so it cannot be the
    boiler's relay. A thermostat VT has not handed over is not seen: the check repeats at every
    step."""
    return any(entity_id in (_underlying(kept.thermostat) or ()) for kept in _handed_over(hass))


def relay_of_boiler_interface(hass: HomeAssistant, entity_id: str) -> bool:
    """R2: the entity belongs to the boiler's gateway integration or to VT — a setting of the
    boiler interface or a VT entity, never a relay contact."""
    registered = er.async_get(hass).async_get(entity_id)
    return registered is not None and registered.platform in (OPENTHERM_GW_DOMAIN, VT_DOMAIN)


def vt_entity(hass: HomeAssistant, entity_id: str) -> bool:
    """I14.20: the entity is one of VT's own — by Home Assistant's registry, none of VT's data:
    a room's thermostat is never the hot-water setpoint's control."""
    registered = er.async_get(hass).async_get(entity_id)
    return registered is not None and registered.platform == VT_DOMAIN


def parse_vt_command(raw: object) -> VtCommand | None:
    """One of VT's central boiler commands in VT's documented format
    ``entity_id/domain.service[/attribute:value]`` (the plugin's own reading of the format; the
    value may hold a template, ``/`` included, VT 10.6.1); ``None`` for anything else."""
    if not isinstance(raw, str):
        return None
    parts = [part.strip() for part in raw.strip().split("/", 2)]
    if len(parts) not in (2, 3):
        return None
    entity_id, service = parts[0], parts[1]
    if entity_id.count(".") != 1 or service.count(".") != 1:
        return None
    domain, name = service.split(".")
    if not (entity_id.split(".")[0] and entity_id.split(".")[1] and domain and name):
        return None
    attribute = value = None
    if len(parts) == 3:
        if ":" not in parts[2]:
            return None
        attribute, value = (item.strip() for item in parts[2].split(":", 1))
        if not attribute:
            return None
    return VtCommand(entity_id, domain, name, attribute, value)


def rooms_in_area(hass: HomeAssistant, area_id: str) -> list[str]:
    """The rooms in an area (I8, decision F2: a circuit's shortcut to its rooms), in the rooms'
    order: a room's entity in it, or its device — Home Assistant's registries, not VT's data."""
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    found: list[str] = []
    for room in rooms(hass):
        entry = entities.async_get(room)
        if entry is None:
            continue
        area = entry.area_id
        if area is None and entry.device_id is not None:
            device = devices.async_get(entry.device_id)
            area = device.area_id if device is not None else None
        if area == area_id:
            found.append(room)
    return found


class ThermostatRole(StrEnum):
    """What one of VT's thermostats is to the plugin now (``plan-vd-vtherm-dashboard.md``, VD5)."""

    ROOM = "room"  # VT's central boiler counts it: one of the plugin's rooms (I12.11)
    OUTSIDE = "outside"  # VT holds it, and its central boiler does not count it
    PARENT = "parent"  # over other VT thermostats, which VT's central boiler counts (I14.8)
    UNKNOWN = "unknown"  # VT holds no thermostat for it now, or it is none of VT's


def thermostat_of_entry(hass: HomeAssistant, vt_entry_id: str) -> str | None:
    """VD5: the climate entity of one of VT's config entries — a thermostat's; the VTherm
    Dashboard names a thermostat by its entry — from Home Assistant's entity registry, Home
    Assistant's own information (gap 19). ``None`` for VT's central configuration, which has no
    climate, for another integration's entry, and for an entry Home Assistant does not know."""
    registry = er.async_get(hass)
    return next(
        (
            found.entity_id
            for found in er.async_entries_for_config_entry(registry, vt_entry_id)
            if found.domain == "climate" and found.platform == VT_DOMAIN
        ),
        None,
    )


# Zone Boiler Demand for Versatile Thermostat (the owner, 2026-12-27): with it VT's central boiler
# asks that plugin zone by zone, and VT's two thresholds are only its reserve. Its first beta had
# the second name.
ZONE_BOILER_DEMAND_DOMAINS = ("vtherm_zone_boiler_demand", "vtherm_fine_grained_demand")


def zone_boiler_demand_set_up(hass: HomeAssistant) -> bool:
    """Whether Zone Boiler Demand is set up in Home Assistant and not disabled — by its config
    entry alone, whatever it decides now."""
    return any(
        hass.config_entries.async_entries(domain, include_ignore=False, include_disabled=False)
        for domain in ZONE_BOILER_DEMAND_DOMAINS
    )


def zone_boiler_demand_heat_call(hass: HomeAssistant) -> tuple[str, str | None] | None:
    """Where Zone Boiler Demand is set up: its domain, with its heat call — the binary sensor that
    shows its answer to VT — found in Home Assistant's entity registry by its unique ID, never by
    name; ``None`` in its place where there is none or it is disabled. ``None`` where the plugin is
    not set up. Shown only (the owner, 2027-01-01): never for control."""
    registry = er.async_get(hass)
    found: tuple[str, str | None] | None = None
    for domain in ZONE_BOILER_DEMAND_DOMAINS:
        for entry in hass.config_entries.async_entries(
            domain, include_ignore=False, include_disabled=False
        ):
            entity_id = registry.async_get_entity_id(
                "binary_sensor", domain, f"{entry.entry_id}_heat_call"
            )
            entity = registry.async_get(entity_id) if entity_id else None
            if entity is not None and entity.disabled_by is None:
                return domain, entity.entity_id
            found = found or (domain, None)
    return found


def read_zone_boiler_demand(hass: HomeAssistant) -> DemandNow | None:
    """What Zone Boiler Demand says of the boiler now (``core.zone_boiler_demand``), for the AI
    assistants and the diagnostics — the page reads the same state in the browser; ``None`` where
    it is not set up. Never for control."""
    set_up = zone_boiler_demand_heat_call(hass)
    if set_up is None:
        return None
    state = hass.states.get(set_up[1]) if set_up[1] else None
    return DemandNow() if state is None else demand_now(state.state, state.attributes)


def vt_climates_registered(hass: HomeAssistant) -> bool:
    """Whether Home Assistant's entity registry holds a climate entity of VT's that is not
    disabled — Home Assistant's information, no state of VT's: VT has thermostats (I12.11, the
    first installation's reload repair)."""
    return any(
        entry.platform == VT_DOMAIN and entry.domain == "climate" and entry.disabled_by is None
        for entry in er.async_get(hass).entities.values()
    )


# I14.12 (N30, the owner's decision of 2026-11-29): VT's central boiler starts the boiler when its
# count of active heating devices, or their total power, reaches one of two thresholds — VT's own
# ``number`` entities, by their unique IDs (the same in VT 10.4.0, 10.5.1 and 10.6.5,
# ``number.py`` 180 and 246). The settings suggest them, from Home Assistant's entity registry;
# the Boiler page shows and changes them as a dashboard card would. The plugin reads their states
# for the analyses and the advice only (I16.3, ``read_vt_thresholds``), never for control.
VT_THRESHOLD_IDS = {
    "devices": "boiler_activation_threshold",
    "power": "boiler_power_activation_threshold",
}


def vt_threshold_entities(hass: HomeAssistant) -> dict[str, str]:
    """VT's threshold entities Home Assistant's entity registry holds, by ``VT_THRESHOLD_IDS``'
    names — Home Assistant's information, no state of VT's; none before VT's central
    configuration made them."""
    registry = er.async_get(hass)
    found: dict[str, str] = {}
    for name, unique_id in VT_THRESHOLD_IDS.items():
        entity_id = registry.async_get_entity_id("number", VT_DOMAIN, unique_id)
        if entity_id:
            found[name] = entity_id
    return found


def power_in_watts(value: object, unit: object) -> float | None:
    """A power as VT turns it into watts (``const.py`` 678-687): kW times 1000, any other unit
    as it is; ``None`` for no number."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return number * 1000.0 if unit in _KILOWATT else number


def _vt_keeps_power_decimals(version: str | None) -> bool:
    """Whether VT of this version keeps the fractional part of its power threshold: from its
    major version 13 (VT 13.0.0 ``feature_central_boiler_manager.py`` 531–534). A version not
    known, or not readable as one, is read as the tested VT reads it: kept. A pre-release of
    major 13 counts as 13."""
    if not version:
        return True
    try:
        major = AwesomeVersion(version).major
        return True if major is None else int(major) >= VT_POWER_DECIMALS_FROM
    except Exception:  # a version of another form: not known
        return True


def _threshold(hass: HomeAssistant, entity_id: str | None) -> tuple[float, object] | None:
    """A threshold entity's value as the number entity holds it — finite and not below 0 — with
    its unit; ``None`` where none is picked, or its state is no number (unavailable, unknown,
    gone). ``read_vt_thresholds`` turns it into what the running VT reads."""
    if not entity_id:
        return None
    state = hass.states.get(entity_id)
    if state is None:
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return value, state.attributes.get("unit_of_measurement")


def read_vt_thresholds(
    hass: HomeAssistant, devices_entity: str | None, power_entity: str | None
) -> VtThresholds:
    """I16.3: VT's two thresholds from the number entities the user picked (I14.12) — the
    owner's exception of 2026-12-01, for the analyses and the advice only, never for control.
    Each as the running VT judges it: the device count, from VT's ``int()`` of the value
    (VT 13.0.0 ``feature_central_boiler_manager.py`` 509–516, the same in 10.6.5); the
    power in watts, from the value in its unit — with its fractional part from VT 13 (or where
    VT's version is not known), VT's ``int()`` of it before. ``None`` where not picked or not
    readable now."""
    devices = _threshold(hass, devices_entity)
    power = _threshold(hass, power_entity)
    keep = _vt_keeps_power_decimals(vt_version(hass))
    return VtThresholds(
        devices=None if devices is None else int(devices[0]),
        power_w=None
        if power is None
        else power_in_watts(power[0] if keep else int(power[0]), power[1]),
    )


def room_devices(hass: HomeAssistant) -> dict[str, str]:
    """Each room's own devices with the room, as a circuit's form offers them (I8.8c): what each
    thermostat's ``entry_infos`` lists. A device two rooms name stays with the first, in the
    rooms' order."""
    found: dict[str, str] = {}
    for room in rooms(hass):
        for device in zone_underlying_entities(hass, room) or ():
            found.setdefault(device, room)
    return found


def vt_version(hass: HomeAssistant) -> str | None:
    """VT's version as its manifest gives it (Home Assistant refuses a custom integration
    without a valid one); ``None`` while VT is not loaded or on any loader problem. Home
    Assistant's information about its integrations, not VT's data (gap 19)."""
    try:
        integration = async_get_loaded_integration(hass, VT_DOMAIN)
        return None if integration.version is None else str(integration.version)
    except Exception:  # any loader problem just means "unknown"
        _LOGGER.debug("VT's version could not be read", exc_info=True)
        return None


def vt_holds_valves(hass: HomeAssistant) -> bool:
    """W9 (R32): whether the running VT is one the plugin may hold a valve open with: version
    ``VT_HOLDS_FROM`` or newer, a pre-release of it included. A version not known: no."""
    version = vt_version(hass)
    if not version:
        return False
    try:
        major = AwesomeVersion(version).major
        return major is not None and int(major) >= VT_HOLDS_FROM
    except Exception:  # a version of another form: not known
        return False


def valve_entity(hass: HomeAssistant, entity_id: str) -> ValveEntity:
    """W9: a valve's opening or closing entity VT named in its question — the user's device, a
    ``number`` or an ``input_number`` — as Home Assistant has it now."""
    state = hass.states.get(entity_id)
    if state is None:
        return ValveEntity(known=er.async_get(hass).async_get(entity_id) is not None)
    return ValveEntity(
        position=parse_number(state.state),
        least=parse_number(state.attributes.get("min")),
        greatest=parse_number(state.attributes.get("max")),
        step=parse_number(state.attributes.get("step")),
        known=True,
        name=state.name,
    )


def regulates_valve(hass: HomeAssistant, room_id: str, valve: str) -> bool | None:
    """W9: whether VT regulates this valve through this room's thermostat now. ``False`` only where
    the thermostat is there, started and read: of another kind, or with other valves. ``None``, not
    known: VT holds no such thermostat (it reloads it, or it is gone), has not started it, or its
    settings cannot be read."""
    kept = _kept(hass, room_id)
    infos = {} if kept is None or not kept.started else _entry_infos(kept.thermostat)
    kind = infos.get(THERMOSTAT_TYPE)
    if not isinstance(kind, str):
        return None
    if kind != OVER_CLIMATE or infos.get(AUTO_REGULATION_MODE) != AUTO_REGULATION_VALVE:
        return False
    devices = _path_devices(infos)
    return None if devices is None else valve in devices[1]


def thermostats_naming(hass: HomeAssistant, device_id: str) -> set[str]:
    """W9: every thermostat VT holds now that drives this valve, one its central boiler does not
    count too."""
    found: set[str] = set()
    for kept in _handed_over(hass):
        devices = _path_devices(_entry_infos(kept.thermostat))
        entity_id = _declared(kept)
        if entity_id is not None and devices is not None and device_id in devices[1]:
            found.add(entity_id)
    return found


def vt_supported(version: str | None) -> bool | None:
    """Whether a VT version is one the plugin supports (``VT_OLDEST``); ``None`` when the version
    is unknown or cannot be compared — capability detection decides then. A beta of the oldest
    counts as older: support is under-claimed, never over."""
    if not version:
        return None
    try:
        return AwesomeVersion(version) >= AwesomeVersion(VT_OLDEST)
    except Exception:  # a version of another form
        return None


@dataclass(slots=True)
class _Handed:
    """A thermostat VT handed to the plugin's feature manager, with what VT told the manager of
    it since: started (its ``refresh_state``), and the duty and valve opening VT last applied (its
    power hook) — ``None`` until VT's first call."""

    thermostat: Any
    started: bool = False
    duty: float | None = None
    valve: float | None = None
    # W9: what VT last asked to write to each of its valves, in the entity's units.
    asked: dict[str, float] = field(default_factory=dict)
    # W21: which handing-over this is, for the watch of VT's safety event (never reused, unlike an
    # object's ``id``).
    serial: int = field(default_factory=lambda: next(_SERIALS))


def _handed_over(hass: HomeAssistant) -> list[_Handed]:
    kept: list[_Handed] = hass.data.setdefault(THERMOSTATS_KEY, [])
    return kept


def _record(hass: HomeAssistant, thermostat: Any) -> _Handed | None:
    return next((kept for kept in _handed_over(hass) if kept.thermostat is thermostat), None)


def register_thermostat(hass: HomeAssistant, thermostat: Any) -> None:
    """Keep a thermostat VT handed to the plugin's feature manager (``vtherm_api``)."""
    if _record(hass, thermostat) is None:
        _handed_over(hass).append(_Handed(thermostat))
    hass.data[HANDED_OVER_KEY] = True


def any_handed_over(hass: HomeAssistant) -> bool:
    """Whether VT has handed any thermostat over in this Home Assistant run (I12.11)."""
    return hass.data.get(HANDED_OVER_KEY) is True


def holds_thermostats(hass: HomeAssistant) -> bool:
    """Whether VT holds any thermostat handed over now — none while it reloads them."""
    return bool(_handed_over(hass))


def _declared(kept: _Handed) -> str | None:
    """A thermostat's declared ``entity_id``; ``None`` where VT's property fails or is no
    entity."""
    try:
        declared = kept.thermostat.entity_id
    except Exception:  # VT's property failed: not this one
        return None
    return declared if isinstance(declared, str) and declared else None


def _marked(hass: HomeAssistant) -> dict[str, bool]:
    """Each thermostat VT holds now by its declared entity — the newest where two declare one,
    as ``_kept`` picks — with whether its ``entry_infos`` say VT's central boiler counts it
    (only a clear true counts)."""
    found: dict[str, bool] = {}
    for kept in reversed(_handed_over(hass)):
        entity_id = _declared(kept)
        if entity_id is None or entity_id in found:
            continue
        found[entity_id] = _entry_infos(kept.thermostat).get(USED_BY_CENTRAL_BOILER) is True
    return found


def rooms(hass: HomeAssistant) -> list[str]:
    """The plugin's rooms (I12.11): the thermostats VT holds now whose ``entry_infos`` say VT's
    central boiler counts them, by their declared entity, sorted — VT hands them over in no set
    order."""
    return sorted(entity_id for entity_id, marked in _marked(hass).items() if marked)


def not_counted(hass: HomeAssistant, outside: Iterable[str] = ()) -> list[str]:
    """The thermostats VT holds now that VT's central boiler does not count — no rooms of the
    plugin's (I12.11), sorted — but a parent over other VT thermostats (``parents``) and those
    ``outside`` the boiler on purpose by the user's choice (I14.8): neither is a forgotten
    tick."""
    left_out = set(parents(hass)) | set(outside)
    return sorted(
        entity_id
        for entity_id, marked in _marked(hass).items()
        if not marked and entity_id not in left_out
    )


def parents(hass: HomeAssistant) -> dict[str, tuple[str, ...]]:
    """I14.8 (N28): the thermostats VT holds now that drive other VT thermostats, each with
    them — a room with two kinds of devices has a VT thermostat per kind and a parent over
    them, which VT's central boiler must not count, or it would count the room twice. A
    parent is an over_climate whose climates (its ``entry_infos``) include a VT thermostat: one
    VT handed over, or one Home Assistant's registry lists as VT's climate — a child VT has not
    handed over yet would otherwise leave its parent looking like a forgotten tick. One child or
    several; the newest thermostat where two declare one entity, as ``_kept`` picks."""
    registry = er.async_get(hass)
    vt_climates = {
        entry.entity_id
        for entry in registry.entities.values()
        if entry.platform == VT_DOMAIN and entry.domain == "climate"
    } | set(_marked(hass))
    found: dict[str, tuple[str, ...]] = {}
    seen: set[str] = set()
    for kept in reversed(_handed_over(hass)):
        entity_id = _declared(kept)
        if entity_id is None or entity_id in seen:
            continue
        seen.add(entity_id)
        if _entry_infos(kept.thermostat).get(THERMOSTAT_TYPE) != OVER_CLIMATE:
            continue
        children = tuple(
            child
            for child in _underlying(kept.thermostat) or ()
            if child in vt_climates and child != entity_id
        )
        if children:
            found[entity_id] = children
    return found


def room_name(hass: HomeAssistant, entity_id: str) -> str:
    """A room's name: its thermostat's declared ``name`` — the parent's for a thermostat a
    parent drives (I14.8: the room is the parent's) —; while VT holds no thermostat for it, as
    it was last declared in this Home Assistant run; its entity ID where it never was, or the
    name cannot be read."""
    parent = _parent_or_last(hass, entity_id)
    return _name_or_last(hass, entity_id if parent is None else parent) or entity_id


def thermostat_name(hass: HomeAssistant, entity_id: str) -> str:
    """A thermostat's own declared ``name`` — a child's under a parent too (I14.8) —, as
    ``room_name`` gives a room's."""
    return _name_or_last(hass, entity_id) or entity_id


def _name_or_last(hass: HomeAssistant, entity_id: str) -> str | None:
    """The thermostat's declared ``name``, noted; the one noted last while VT holds no thermostat
    for the entity; ``None`` where there is none, or it cannot be read."""
    last: dict[str, str] = hass.data.setdefault(NAMES_KEY, {})
    thermostat = vt_thermostat(hass, entity_id)
    if thermostat is None:
        return last.get(entity_id)
    try:
        name = thermostat.name
    except Exception:  # VT's property failed
        return None
    if not isinstance(name, str) or not name:
        return None
    last[entity_id] = name
    return name


def _parent_or_last(hass: HomeAssistant, entity_id: str) -> str | None:
    """The thermostat that drives this one, noted; while VT holds none that does, the one noted
    last, until VT hands that one over without it, or Home Assistant's registry no longer lists
    it (removed or renamed)."""
    last: dict[str, str] = hass.data.setdefault(PARENTS_KEY, {})
    parent = next((p for p, children in parents(hass).items() if entity_id in children), None)
    if parent is not None:
        last[entity_id] = parent
        return parent
    before = last.get(entity_id)
    if before is None:
        return None
    if before in _marked(hass) or er.async_get(hass).async_get(before) is None:
        del last[entity_id]
        return None
    return before


def _note_names(hass: HomeAssistant, thermostat: Any) -> None:
    """A thermostat VT stops: its name, its parent and its children noted while VT still holds
    it."""
    record = _record(hass, thermostat)
    entity_id = None if record is None else _declared(record)
    if entity_id is None:
        return
    _name_or_last(hass, entity_id)
    for child in (entity_id, *parents(hass).get(entity_id, ())):
        _parent_or_last(hass, child)


def unregister_thermostat(hass: HomeAssistant, thermostat: Any) -> None:
    """Forget a thermostat VT stopped (its manager's ``stop_listening``), and with it what VT
    told of it but its names: a thermostat VT hands over again starts unknown."""
    try:
        _note_names(hass, thermostat)
    finally:  # forgotten whatever its names gave
        kept = _handed_over(hass)
        kept[:] = [record for record in kept if record.thermostat is not thermostat]


def thermostat_started(hass: HomeAssistant, thermostat: Any) -> None:
    """VT called the manager's ``refresh_state``: VT 10.6.5 calls it first in
    ``init_underlyings_completed`` and then in its control loop, each only once the thermostat is
    ready (``base_thermostat.py`` 735–760, 1959–2005) — the thermostat has started."""
    record = _record(hass, thermostat)
    if record is not None:
        record.started = True


def thermostat_power(hass: HomeAssistant, thermostat: Any, command: Any) -> None:
    """VT's power hook (``async_on_underlying_power``, ``vtherm_api`` 0.9.0
    ``underlying_hooks.py``): the share of the cycle VT applied to one of the thermostat's devices
    at a cycle start, a valve update or a stop (0 then) — the zone's duty, and for a valve its
    opening. A command that cannot be read changes nothing."""
    record = _record(hass, thermostat)
    applied = _applied(command)
    if record is None or applied is None:
        return
    record.duty, record.valve = applied


def thermostat_valve(hass: HomeAssistant, thermostat: Any, request: Any) -> None:
    """W9: VT asks before it writes one of the thermostat's valves (``vtherm_api``
    ``valve_write.py``): what it is about to write is kept with the thermostat. Also while no
    installation is attached — the plugin reloads —, so that a valve VT opened meanwhile is not
    taken for one it wants shut. A request that cannot be read changes nothing."""
    record = _record(hass, thermostat)
    valve = getattr(request, "opening_degree_entity_id", None)
    value = _percent(getattr(request, "opening_degree", None))
    if record is not None and isinstance(valve, str) and value is not None:
        record.asked[valve] = value


def _applied(command: Any) -> tuple[float, float | None] | None:
    """The duty VT applied, and the valve's opening where the device is a valve; ``None`` for a
    command without a share from 0 to 1."""
    try:
        applied = command.applied_on_percent
        device = command.underlying_type
    except Exception:  # not a power command of this ``vtherm_api``
        return None
    if (
        not isinstance(applied, int | float)
        or isinstance(applied, bool)
        or not math.isfinite(applied)
        or not 0.0 <= applied <= 1.0
    ):
        return None
    share = float(applied)
    return share, share if device in VALVE_DEVICES else None


def _kept(hass: HomeAssistant, entity_id: str) -> _Handed | None:
    """The thermostat behind a climate entity as VT handed it to the plugin: the one whose
    declared ``entity_id`` matches, the newest kept, as VT's own ``get_feature_manager`` picks.
    ``None`` for a thermostat VT never handed over — one VT started before the plugin
    registered, until VT's reload."""
    for kept in reversed(_handed_over(hass)):
        if _declared(kept) == entity_id:
            return kept
    return None


def vt_thermostat(hass: HomeAssistant, entity_id: str) -> Any | None:
    """The VT thermostat behind a climate entity, as VT handed it to the plugin (``_kept``)."""
    kept = _kept(hass, entity_id)
    return None if kept is None else kept.thermostat


def _cycle_min(infos: Mapping[str, Any]) -> float | None:
    """A thermostat's cycle in minutes from its ``entry_infos``; ``None`` where missing, not a
    number or not above 0."""
    cycle = infos.get(CYCLE_MIN)
    if isinstance(cycle, int | float) and not isinstance(cycle, bool) and cycle > 0:
        return float(cycle)
    return None


def _clock(raw: object) -> float | None:
    """A VT freshness clock as epoch seconds: a time with a time zone, as ``vtherm_api``
    declares it; ``None`` for anything else — a time without a zone, a text, a missing one."""
    if not isinstance(raw, datetime) or raw.tzinfo is None:
        return None
    try:
        moment = raw.timestamp()
    except OverflowError, OSError, ValueError:  # a time outside what a timestamp can hold
        return None
    return moment if math.isfinite(moment) else None


def _safe_delay(raw: object) -> float | None:
    """W21: VT's safety delay in seconds, from its setting in minutes; ``None`` where it is
    missing or no finite number above 0 — VT checks nothing then, and no default is made up (the
    warning would be a guess)."""
    if (
        isinstance(raw, int | float)
        and not isinstance(raw, bool)
        and math.isfinite(raw)
        and raw > 0
    ):
        return float(raw) * 60.0
    return None


def _safe_minimum(raw: object) -> float:
    """W21: VT's safety minimum, a share of the cycle: its own 0.5 where missing or no finite
    number of 0 or more; one above 1 is kept (the duty never reaches it)."""
    if (
        isinstance(raw, int | float)
        and not isinstance(raw, bool)
        and math.isfinite(raw)
        and raw >= 0
    ):
        return float(raw)
    return DEFAULT_MINIMUM


def _seconds(raw: object) -> float | None:
    """A number of seconds from a thermostat's settings; ``None`` where missing, not a finite
    number or below 0. A whole number too large for a float is not known, never an error."""
    if not isinstance(raw, int | float) or isinstance(raw, bool):
        return None
    try:
        seconds = float(raw)
    except OverflowError:
        return None
    return seconds if math.isfinite(seconds) and seconds >= 0 else None


def vt_activation_delay(hass: HomeAssistant) -> float | None:
    """I16.4: VT's central boiler activation delay in seconds, from the ``entry_infos`` of the
    newest thermostat VT handed over that gives it — VT's central entry's, merged into each;
    ``None`` while none does."""
    for kept in reversed(_handed_over(hass)):
        delay = _seconds(_entry_infos(kept.thermostat).get(ACTIVATION_DELAY))
        if delay is not None:
            return delay
    return None


def vt_delay_last_told(hass: HomeAssistant) -> float | None:
    """W61 (R2): VT's activation delay for the guard's opening time alone: ``vt_activation_delay``,
    and while VT holds no thermostat at all — it reloads them — the one this function last read in
    this Home Assistant run, if any."""
    if not _handed_over(hass):
        last = hass.data.get(VT_DELAY_KEY)
        return last if isinstance(last, float) else None
    delay = vt_activation_delay(hass)
    hass.data[VT_DELAY_KEY] = delay  # ``None`` too: VT tells none now, no earlier one stands for it
    return delay


@dataclass(frozen=True, slots=True)
class _NamedDevices:
    """W61: what a thermostat's ``entry_infos`` say of its valves or relays, kept in
    ``hass.data`` (``NAMED_DEVICES_KEY``) for while VT reloads it. ``device_ids`` is empty where
    it names none that tell an opening; ``parent``: it drives other VT thermostats (I14.8)."""

    device_ids: tuple[str, ...] = ()
    relays: bool = False
    inverted: bool = False
    shut_at: float = 0.0
    reach: float | None = None
    reach_unread: bool = False
    regulated: bool = False
    cycle_s: float | None = None
    parent: bool = False


def _named_devices(infos: Mapping[str, Any], parent: bool) -> _NamedDevices:
    """W61: a thermostat's valves or relays from its ``entry_infos`` (``_path_devices``), each
    once, with what VT's settings say of them."""
    cycle = _cycle_min(infos)
    cycle_s = None if cycle is None else cycle * 60.0
    regulated = (
        infos.get(THERMOSTAT_TYPE) == OVER_CLIMATE
        and infos.get(AUTO_REGULATION_MODE) == AUTO_REGULATION_VALVE
    )
    found = _path_devices(infos)
    if found is None:
        return _NamedDevices(regulated=regulated, cycle_s=cycle_s, parent=parent)
    valve, entity_ids, inverted = found
    device_ids = tuple(dict.fromkeys(entity_ids))
    if not valve:
        return _NamedDevices(
            device_ids,
            relays=True,
            inverted=inverted,
            reach=100.0 * len(device_ids),
            cycle_s=cycle_s,
            parent=parent,
        )
    largest = _largest_openings(infos.get(MAX_OPENINGS))
    # VT pairs the numbers with the valves in their order; a valve past the last one has none.
    by_position = dict(enumerate(largest or ()))
    return _NamedDevices(
        device_ids,
        shut_at=_shut_at(infos.get(MAX_CLOSING)),
        reach=sum(by_position.get(entity_ids.index(device), 100.0) for device in device_ids),
        reach_unread=largest is None,
        regulated=regulated,
        cycle_s=cycle_s,
        parent=parent,
    )


def _shut_at(max_closing: object) -> float:
    """W61: where VT leaves a closed valve, percent: 100 minus its ``max_closing_degree``; 0
    where that is missing or no number from 0 to 100."""
    if (
        isinstance(max_closing, int | float)
        and not isinstance(max_closing, bool)
        and 0 <= max_closing <= 100  # false for NaN
    ):
        return 100.0 - float(max_closing)
    return 0.0


def _percent(raw: object) -> float | None:
    """W9: a finite number VT gives; ``None`` for a text, a flag, NaN, ±inf or nothing."""
    return parse_number(raw) if isinstance(raw, int | float) else None


def _closing_entity(closings: object, place: int) -> str | None:
    """W9: the closing entity VT pairs with the opening entity at this place; ``None`` where its
    settings name none there, or something that is no entity."""
    if not isinstance(closings, list | tuple) or place >= len(closings):
        return None
    raw = closings[place]
    return raw if isinstance(raw, str) and valid_entity_id(raw) else None


def _largest_openings(raw: object) -> tuple[float, ...] | None:
    """W61: the largest openings the user set in VT, percent, in the valves' order — a text of
    whole numbers with commas between them, as VT reads it; empty where none is set; ``None``
    for anything that cannot be read so, or a number that is not above 0 and at most 100."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return ()
    if not isinstance(raw, str):
        return None
    try:
        largest = [int(item.strip()) for item in raw.split(",")]
    except ValueError:
        return None
    return tuple(map(float, largest)) if all(0 < item <= 100 for item in largest) else None


def _path_devices(infos: Mapping[str, Any]) -> tuple[bool, tuple[str, ...], bool] | None:
    """W62, W61: the devices that tell a zone's way for the water, from its ``entry_infos`` —
    ``(is a valve, their entity IDs, inverted)``; ``None`` where the zone cannot tell it: another
    type of thermostat, an over_climate VT does not regulate by valve, no list, an empty one,
    an item that is no entity ID, or relays that are no ``switch`` or ``input_boolean``."""
    kind = infos.get(THERMOSTAT_TYPE)
    if kind == OVER_VALVE:
        key, valve = UNDERLYING, True
    elif kind == OVER_CLIMATE and infos.get(AUTO_REGULATION_MODE) == AUTO_REGULATION_VALVE:
        key, valve = OPENING_DEGREE, True
    elif kind == OVER_SWITCH:
        key, valve = UNDERLYING, False
    else:
        return None
    raw = infos.get(key)
    if not isinstance(raw, list | tuple) or not raw:
        return None
    if not all(isinstance(item, str) and valid_entity_id(item) for item in raw):
        return None
    if not valve and not all(item.startswith(_RELAY_DOMAINS) for item in raw):
        return None
    return valve, tuple(raw), infos.get(INVERSE_SWITCH) is True


def _entry_infos(thermostat: Any) -> Mapping[str, Any]:
    """A thermostat's ``entry_infos``; empty where it is missing, fails or is not a mapping."""
    infos = runtime_readings(thermostat, ("entry_infos",)).get("entry_infos")
    return infos if isinstance(infos, Mapping) else {}


def vt_central_boiler(hass: HomeAssistant) -> VtCentralBoiler | None:
    """VT's central boiler settings (I12), from the ``entry_infos`` of the newest thermostat VT
    handed over — the thermostat's settings merged over VT's central entry's, so every
    thermostat carries them. While VT holds none (it reloads them all when its central entry
    changes), the settings last handed over in this Home Assistant run stand; ``None`` while VT
    has handed none over in this run (as at every start, until VT starts its thermostats). Read
    defensively: a thermostat whose ``entry_infos`` is missing, fails or is not a mapping is
    passed over."""
    for kept in reversed(_handed_over(hass)):
        infos = runtime_readings(kept.thermostat, ("entry_infos",)).get("entry_infos")
        if isinstance(infos, Mapping):
            settings = VtCentralBoiler(
                activation=_command(infos.get(ACTIVATION_SERVICE)),
                deactivation=_command(infos.get(DEACTIVATION_SERVICE)),
            )
            hass.data[VT_SETTINGS_KEY] = settings
            return settings
    last = hass.data.get(VT_SETTINGS_KEY)
    return last if isinstance(last, VtCentralBoiler) else None


def _command(raw: object) -> str | None:
    return raw.strip() if isinstance(raw, str) and raw.strip() else None


def _vt_event(member: str, fallback: str) -> str:
    """A VT event's name, as ``vtherm_api`` gives it; the name it has had in every VT supported
    where this ``vtherm_api`` does not."""
    try:
        from vtherm_api.const import EventType

        return str(getattr(EventType, member).value)
    except ImportError, AttributeError:
        return fallback


def central_boiler_event() -> str:
    """VT's central boiler event's name."""
    return _vt_event("CENTRAL_BOILER_EVENT", CENTRAL_BOILER_EVENT)


def safety_event() -> str:
    """VT's safety event's name."""
    return _vt_event("SAFETY_EVENT", SAFETY_EVENT)


def window_auto_event() -> str:
    """VT's automatic window detection event's name."""
    return _vt_event("WINDOW_AUTO_EVENT", WINDOW_AUTO_EVENT)


@dataclass(frozen=True, slots=True)
class VtBoilerEvent:
    """What VT's central boiler event says (I12): its command went out (``switched``), or its
    activation delay starts, this many seconds long (``delay_s``)."""

    switched: bool = False
    delay_s: float | None = None


def read_central_boiler_event(data: Mapping[str, Any]) -> VtBoilerEvent | None:
    """VT's central boiler event's data; ``None`` for anything this version does not read — a
    delay that is no positive, finite number of seconds included."""
    if EVENT_SWITCHED in data:
        return VtBoilerEvent(switched=True)
    delay = data.get(EVENT_DELAY)
    if (
        isinstance(delay, int | float)
        and not isinstance(delay, bool)
        and math.isfinite(delay)
        and delay > 0
    ):
        return VtBoilerEvent(delay_s=float(delay))
    return None


def runtime_readings(thermostat: Any, members: Sequence[str]) -> dict[str, object]:
    """The members a VT thermostat gives now; one that is missing, fails, or is a method where
    ``vtherm_api`` declares a property is left out — not known."""
    found: dict[str, object] = {}
    for member in members:
        try:
            value = getattr(thermostat, member)
        except Exception:  # missing in this VT, or its property failed
            continue
        if not callable(value):
            found[member] = value
    return found


class VThermLink:
    """The rooms as the core sees them, read through ``vtherm_api`` only (I12.7, I12.11)."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._api_version: str | None = None
        # The rooms the plugin knows (I12.11, decision 3): those VT counted while it held their
        # thermostat in this run, and those the last run knew (``expect``), in order.
        self._known: dict[str, None] = {}
        # The plugin's start: a room's temperature counts once VT measured it after this.
        self._started_at = dt_util.utcnow().timestamp()
        # The thermostats VT's events said are in safety mode, or have a window open by its
        # automatic detection: each with the thermostat VT handed over then (``None``: none), so
        # a new one handed over — VT reloaded it — is not taken for the old one.
        self._safety: dict[str, Any] = {}
        self._window_auto: dict[str, Any] = {}
        # W9: the rooms with a valve the plugin holds open or is closing (not one that did not
        # close in time), and every valve it has a note of; the coordinator puts its valve
        # writer's here.
        self.held: Callable[[], tuple[frozenset[str], frozenset[str]]] = lambda: (
            frozenset(),
            frozenset(),
        )
        # W21: whether the last look at the outdoor sensor failed, so a run of failures is logged
        # once (the watch itself is kept in ``hass.data``, ``SAFETY_WATCH_KEY``).
        self._watch_failing = False

    def start(self, now: float) -> CALLBACK_TYPE:
        """Start following VT's safety and automatic window events, from ``now`` — the plugin's
        start, which a room's measurement must be newer than. Returns what stops it. VT's safety
        event is followed twice: for the rooms' trust (``_safety``, cleared here) and, apart, for
        the outdoor sensor's watch (W21: ``_on_safety_start``, kept across the plugin's
        reloads)."""
        self._started_at = now
        self._safety.clear()
        self._window_auto.clear()
        stops = [
            self._hass.bus.async_listen(safety_event(), self._on_safety),
            self._hass.bus.async_listen(safety_event(), self._on_safety_start),
            self._hass.bus.async_listen(window_auto_event(), self._on_window_auto),
        ]

        @callback
        def stop() -> None:
            for unsubscribe in stops:
                unsubscribe()

        return stop

    @callback
    def _on_safety(self, event: Event[dict[str, Any]]) -> None:
        self._follow_event(self._safety, event.data)

    @callback
    def _on_window_auto(self, event: Event[dict[str, Any]]) -> None:
        self._follow_event(self._window_auto, event.data)

    @callback
    def _on_safety_start(self, event: Event[dict[str, Any]]) -> None:
        """W21: VT cut one of the plugin's rooms — its thermostat and outdoor clock noted in the
        watch. An event for a room the plugin does not count, without an entity, of another type,
        or an ``end`` is passed over; a failure is logged once per run and leaves the rest."""
        data = event.data
        entity_id = data.get("entity_id")
        if not isinstance(entity_id, str) or data.get("type") != EVENT_START:
            return
        try:
            if _marked(self._hass).get(entity_id) is not True:
                return
            room = self._safety_room(entity_id)
            self._hass.data[SAFETY_WATCH_KEY] = cut_started(self.safety_watch(), room)
        except Exception:  # the watch is information only: never a failure of VT's event
            self._watch_failed("noting VT's safety start")
        else:
            self._watch_works("noting VT's safety start")

    def _watch_failed(self, what: str) -> None:
        count_failed(self._hass, "outdoor_silence")
        if self._watch_failing:
            _LOGGER.debug("The outdoor sensor's watch failed again (%s)", what, exc_info=True)
        else:
            _LOGGER.exception(
                "The outdoor sensor's watch failed (%s); tried again at its next run", what
            )
            self._watch_failing = True

    def _watch_works(self, what: str) -> None:
        if self._watch_failing:
            _LOGGER.info("The outdoor sensor's watch works again (%s)", what)
            self._watch_failing = False

    def safety_watch(self) -> SafetyWatch:
        """The watch kept for this Home Assistant run; an empty one where none is kept or it is
        not one."""
        kept = self._hass.data.get(SAFETY_WATCH_KEY)
        return kept if isinstance(kept, SafetyWatch) else SafetyWatch()

    def safety_rooms(self) -> list[SafetyRoom]:
        """W21: each room as the outdoor sensor's rule reads it (``core.vt_safety``), for the
        warning only — never for control: the room's ``ZoneState`` holds none of it."""
        return [self._safety_room(entity_id) for entity_id in self.rooms()]

    def outdoor_silence(self, now: float) -> OutdoorSilence:
        """W21: the rooms VT has cut, or is about to, for the outdoor sensor's silence — one look
        at the rooms (``safety_rooms``) by the watch kept in ``hass.data``, which it brings up to
        date. Information only."""
        watch, found = follow(self.safety_watch(), self.safety_rooms(), now)
        self._hass.data[SAFETY_WATCH_KEY] = watch
        return found

    def _safety_room(self, entity_id: str) -> SafetyRoom:
        """One room's views for the rule. What cannot be read stays not known: no thermostat
        handed over, no outdoor clock, a delay that is no finite number above 0 (VT checks
        nothing then; no default is made up) — and the safety minimum is VT's 0.5 where it is
        missing or no finite number of 0 or more."""
        kept = _kept(self._hass, entity_id)
        if kept is None:
            return SafetyRoom(
                entity_id,
                0,
                False,
                None,
                False,
                None,
                None,
                DEFAULT_MINIMUM,
                None,
                None,
                False,
                False,
            )
        thermostat = kept.thermostat
        raw = runtime_readings(thermostat, SAFETY_MEMBERS)
        infos = _entry_infos(thermostat)
        sensor = infos.get(OUTDOOR_SENSOR)
        sensor = sensor if isinstance(sensor, str) and sensor else None
        cycle = _cycle_min(infos)
        mode = live_zone({HVAC_MODE: raw.get(HVAC_MODE)}).get("heating_enabled")
        off_by_safety = raw.get(HVAC_OFF_REASON) == SAFETY_OFF
        return SafetyRoom(
            entity_id,
            kept.serial,
            infos.get(THERMOSTAT_TYPE) in (OVER_SWITCH, OVER_VALVE),
            sensor,
            sensor is not None and self._device_state(sensor) in _LOST,
            _clock(raw.get(OUTDOOR_CLOCK)),
            _safe_delay(infos.get(SAFETY_DELAY)),
            _safe_minimum(infos.get(SAFETY_MIN_ON)),
            None if cycle is None else cycle * 60.0,
            kept.duty,
            mode is True and raw.get(HVAC_ACTION) != "cooling",
            off_by_safety,
        )

    def _follow_event(self, held: dict[str, Any], data: Mapping[str, Any]) -> None:
        """A VT event that starts or ends a state of one thermostat; anything else is passed
        over."""
        entity_id = data.get("entity_id")
        if not isinstance(entity_id, str):
            return
        kind = data.get("type")
        if kind == EVENT_START:
            held[entity_id] = vt_thermostat(self._hass, entity_id)
        elif kind == EVENT_END:
            held.pop(entity_id, None)

    def _held(self, held: dict[str, Any], entity_id: str, thermostat: Any) -> bool:
        """Whether an event's state still holds for a zone: started, not ended, and VT has not
        handed over another thermostat since — that one is forgotten."""
        if entity_id not in held:
            return False
        if held[entity_id] is not thermostat:
            del held[entity_id]
            return False
        return True

    async def async_detect(self) -> None:
        """Read what does not change while Home Assistant runs — the installed ``vtherm_api``
        — once, in the executor: package metadata is read from disk."""
        self._api_version = await self._hass.async_add_executor_job(_vtherm_api_version)

    def zone(self, entity_id: str) -> ZoneState:
        """A room as its thermostat gives it now (I12.7): its live members, the duty and valve
        VT last applied and whether VT has started it, as VT told the manager; read now, so fresh.
        Not known — not started, no mode — while VT has not handed the thermostat over."""
        kept = _kept(self._hass, entity_id)
        if kept is None:
            return ZoneState(entity_id, started=False, room_sensor_lost=True)
        thermostat = kept.thermostat
        raw = runtime_readings(thermostat, RUNTIME_MEMBERS)
        values = live_zone(raw, str(self._hass.config.units.temperature_unit))
        infos = _entry_infos(thermostat)
        trusted = room_trusted(
            safety=self._held(self._safety, entity_id, thermostat),
            thermometer_lost=self._device_state(infos.get(ROOM_THERMOMETER)) in _LOST,
            measured_at=values.get("temperature_at"),  # VT's own clock
            started_at=self._started_at,
        )
        window = (
            raw.get(HVAC_OFF_REASON) == WINDOW_DETECTION
            or self._held(self._window_auto, entity_id, thermostat)
            or self._device_state(infos.get(WINDOW_SENSOR)) == "on"
        )
        cycle = _cycle_min(infos)
        water_path, water_path_told = self._water_path(
            infos, values.get("device_active"), kept.started
        )
        return ZoneState(
            entity_id,
            **values,
            water_path=water_path,
            water_path_told=water_path_told,
            on_percent=kept.duty,
            valve_open=kept.valve,
            reported_at=dt_util.utcnow().timestamp(),
            started=kept.started,
            room_sensor_lost=not trusted,
            window_open=window,
            # VT's "Stopped": its "off" is then followed at once (the owner, 2026-12-07).
            central_off=raw.get(HVAC_OFF_REASON) == CENTRAL_MODE_OFF,
            # I13.3: the comfort correction's pace follows the rooms' own cycles.
            cycle_s=None if cycle is None else cycle * 60.0,
            # I16.1: since when the window sensor has read on, for the long burn's window rule.
            window_since=self._on_since(infos.get(WINDOW_SENSOR)),
            # I19.5, I20.7: VT's own safety delay for this thermostat, only to name a quiet
            # thermometer where the plugin judges the room — it never leaves the room out.
            safety_delay_s=safety_delay_s(infos.get(SAFETY_DELAY)),
            # I20.4: the room's humidity, for the long burn's why only.
            humidity=None if infos.get(USE_HUMIDITY) is False else self._humidity(infos),
            # W32: an over_climate VT regulates by valve — how its call is read for the choice of
            # the water (``core.water``).
            valve_regulated=(
                infos.get(THERMOSTAT_TYPE) == OVER_CLIMATE
                and infos.get(AUTO_REGULATION_MODE) == AUTO_REGULATION_VALVE
            ),
            valve_held=entity_id in self.held()[0],
        )

    def hold_room(self, entity_id: str) -> HoldTold | None:
        """W9: a room as the rule of the valves held open sees it now; ``None`` where VT holds no
        such thermostat, or does not regulate its valves."""
        kept = _kept(self._hass, entity_id)
        if kept is None:
            return None
        infos = _entry_infos(kept.thermostat)
        if (
            infos.get(THERMOSTAT_TYPE) != OVER_CLIMATE
            or infos.get(AUTO_REGULATION_MODE) != AUTO_REGULATION_VALVE
        ):
            return None
        zone = self.zone(entity_id)
        devices = _path_devices(infos)
        openings = () if devices is None else devices[1]
        shed = runtime_readings(kept.thermostat, HOLD_MEMBERS).get("is_overpowering_detected")
        return HoldTold(
            heats=zone.heating_enabled is True and not zone.auto_mode,
            window_open=zone.window_open,
            shed=shed is True,
            temperature=None if zone.room_sensor_lost else zone.temperature,
            target=zone.target,
            shut_at=_shut_at(infos.get(MAX_CLOSING)),
            valves=tuple(
                (opening, _closing_entity(infos.get(CLOSING_DEGREE), place))
                for place, opening in enumerate(openings)
            ),
            thresholds=tuple(_percent(infos.get(key)) for key in OPENING_THRESHOLDS),
            cycle_s=zone.cycle_s,
            share=kept.duty,
            started=kept.started,
            last_asked=tuple(kept.asked.items()),
        )

    def _water_path(
        self, infos: Mapping[str, Any], active: object, started: bool
    ) -> tuple[float | None, bool]:
        """W62: how far the zone lets water through as it stands, 0 to 1, and whether it can tell
        that at all — for the low-flow warning only, never for control. A valve by its own
        entity's opening, a relay by VT's word that a device is active and the relay's own state
        (``core.water_path``); ``(None, False)`` where its settings name no such device."""
        found = _path_devices(infos)
        if found is None:
            return None, False
        valve, entity_ids, inverted = found
        states = [self._path_state(entity_id) for entity_id in entity_ids]
        if valve:
            return widest_valve([valve_reading(state, top) for state, top in states]), True
        active = active if isinstance(active, bool) else None
        return relay_path(active, started, [state for state, _ in states], inverted), True

    def _path_state(self, entity_id: str) -> tuple[str | None, object]:
        """The state text and the ``max`` attribute of a valve or relay VT drives — the user's
        device, named in the thermostat's ``entry_infos`` —, read from Home Assistant; ``None``
        for the state of one that has none."""
        state = self._hass.states.get(entity_id)
        if state is None:
            return None, None
        return state.state, state.attributes.get("max")

    def openings(self, rooms: Iterable[str] | None = None) -> tuple[RoomOpenings, ...]:
        """W61: each room's valves and relays as they read now, for the start only with enough
        valves open: the plugin's rooms (``rooms``), or those named — one outside the boiler on
        purpose too —, each once. While VT holds no thermostat for a room, the devices it named
        last in this Home Assistant run go on being read. A parent over other VT thermostats is
        left out, as in ``zone_loads``: its devices are its children's."""
        asked = list(dict.fromkeys(self.rooms() if rooms is None else rooms))
        named = self._follow_named(asked)
        found = []
        for room_id in asked:
            devices = named.get(room_id, _NamedDevices())
            if devices.parent:
                continue
            found.append(
                RoomOpenings(
                    room_id,
                    tells=bool(devices.device_ids),
                    openings=tuple(self._opening(item, devices) for item in devices.device_ids),
                    reach=devices.reach,
                    reach_unread=devices.reach_unread,
                    regulated=devices.regulated,
                    cycle_s=devices.cycle_s,
                )
            )
        return tuple(found)

    def _follow_named(self, asked: Sequence[str]) -> Mapping[str, _NamedDevices]:
        """W61: the devices each thermostat names now, or named last while VT holds none for it.
        One VT holds is read anew, and forgotten where it is neither asked for nor counted by VT's
        central boiler; one VT does not hold is forgotten once Home Assistant's registry no longer
        lists its entity (removed or renamed), as ``rooms`` forgets it."""
        kept: dict[str, _NamedDevices] = self._hass.data.setdefault(NAMED_DEVICES_KEY, {})
        marked = _marked(self._hass)
        over_others = parents(self._hass)
        registry = er.async_get(self._hass)
        for room_id in {*asked, *kept}:
            if room_id not in marked:
                if registry.async_get(room_id) is None:
                    kept.pop(room_id, None)
            elif room_id in asked or marked[room_id]:
                infos = _entry_infos(vt_thermostat(self._hass, room_id))
                kept[room_id] = _named_devices(infos, room_id in over_others)
            else:
                kept.pop(room_id, None)
        return kept

    def _opening(self, device_id: str, devices: _NamedDevices) -> Opening:
        """W61: a valve or relay VT drives — the user's device, named in the thermostat's
        ``entry_infos`` — as it reads now from Home Assistant: a valve's opening in percent of its
        own maximum (``core.water_path.valve_reading``), a relay's on or off, turned round where
        VT is told so, and since when; not known for any other state, or none."""
        state = self._hass.states.get(device_id)
        text = None if state is None else state.state
        if not devices.relays:
            share = valve_reading(text, None if state is None else state.attributes.get("max"))
            percent = None if share is None else share * 100.0
            held = device_id in self.held()[1]
            return Opening(device_id, percent=percent, shut_at=devices.shut_at, held=held)
        if state is None or text not in ("on", "off"):
            return Opening(device_id, relay=True)
        on = (text == "off") if devices.inverted else (text == "on")
        since = state.last_changed.timestamp() if on else None
        return Opening(device_id, relay=True, on=on, on_since=since)

    def _humidity(self, infos: Mapping[str, Any]) -> float | None:
        """The relative humidity, %, of the humidity sensor VT names for a room — the user's
        device —, read from Home Assistant; ``None`` where VT names none or it reads no number
        from 0 to 100 (a relative humidity cannot lie outside)."""
        entity_id = infos.get(HUMIDITY_SENSOR)
        if not isinstance(entity_id, str) or not entity_id:
            return None
        state = self._hass.states.get(entity_id)
        if state is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        return value if math.isfinite(value) and 0.0 <= value <= 100.0 else None

    def _on_since(self, entity_id: object) -> float | None:
        """Since when a device of the user's that VT names for a room — its window sensor —
        has read "on": its state's last change, read from Home Assistant; ``None`` where it does
        not read on, or VT names none."""
        if not isinstance(entity_id, str) or not entity_id:
            return None
        state = self._hass.states.get(entity_id)
        if state is None or state.state != "on":
            return None
        return state.last_changed.timestamp()

    def _device_state(self, entity_id: object) -> str | None:
        """The state of a device of the user's that VT names for a room — its thermometer, its
        window sensor, the outdoor sensor (W21) —, read from Home Assistant: ``"missing"`` for
        one that has no state;
        ``None`` where VT names none."""
        if not isinstance(entity_id, str) or not entity_id:
            return None
        state = self._hass.states.get(entity_id)
        return _MISSING if state is None else state.state

    def expect(self, entity_ids: Iterable[str]) -> None:
        """The rooms the last run knew — its rooms' store (I12.7b) —, expected until VT hands
        their thermostats over: at a start, before VT has handed them over, a room is not known
        yet rather than no room, so decision 3's recognition period waits for it."""
        for entity_id in entity_ids:
            self._known.setdefault(entity_id, None)

    def rooms(self) -> list[str]:
        """The rooms now, read at each refresh and control step (I12.11): the thermostats VT
        holds and its central boiler counts (``rooms``), and those the plugin knew while VT
        holds no thermostat for them — VT reloading them, or not started yet — so a room VT
        reloads is not known for a while rather than gone, as decision 3 wants. A known room
        goes once VT hands its thermostat over not counted, or once Home Assistant's registry no
        longer lists its entity (removed or renamed: Home Assistant's information). Sorted."""
        marked = _marked(self._hass)
        for entity_id, counted in marked.items():
            if counted:
                self._known.setdefault(entity_id, None)
            else:
                self._known.pop(entity_id, None)
        registry = er.async_get(self._hass)
        for entity_id in list(self._known):
            if entity_id not in marked and registry.async_get(entity_id) is None:
                del self._known[entity_id]
        return sorted(self._known)

    def thermostats(self) -> list[str]:
        """``plan-m-mcp.md``, M2: each of VT's thermostats the plugin knows now — the rooms
        (``rooms``) and every other VT holds: a parent over other thermostats, one its central
        boiler does not count —, by entity, each once, sorted."""
        return sorted(set(self.rooms()) | set(_marked(self._hass)))

    def not_counted(self, outside: Iterable[str] = ()) -> list[str]:
        """The thermostats VT holds now that its central boiler does not count, but parents
        and those ``outside`` the boiler on purpose (I14.8)."""
        return not_counted(self._hass, outside)

    def role(self, entity_id: str) -> ThermostatRole:
        """VD5: what one of VT's thermostats is to the plugin now — one of its rooms (``rooms``:
        one it knew while VT reloads it too), a parent over other VT thermostats that VT's central
        boiler does not count (I14.8: it counts the children), one VT holds whose central boiler
        does not count it, or not known."""
        if entity_id in self.rooms():
            return ThermostatRole.ROOM
        if entity_id in parents(self._hass):
            return ThermostatRole.PARENT
        if entity_id in _marked(self._hass):
            return ThermostatRole.OUTSIDE
        return ThermostatRole.UNKNOWN

    def children(self, entity_id: str) -> list[str]:
        """I14.8: the VT thermostats a parent drives, by entity; none for any other."""
        return list(parents(self._hass).get(entity_id, ()))

    def zones(self) -> list[ZoneState]:
        """Each room as its thermostat gives it now."""
        return [self.zone(entity_id) for entity_id in self.rooms()]

    def zone_name(self, entity_id: str) -> str:
        """A room's name: its thermostat's declared ``name``, the last one while VT holds none
        (``room_name``)."""
        return room_name(self._hass, entity_id)

    def zone_names(self, entity_ids: Iterable[str]) -> list[str]:
        """The rooms' names in order, each once: two thermostats under one parent are one room
        (I14.8)."""
        return list(dict.fromkeys(self.zone_name(entity_id) for entity_id in entity_ids))

    def vt_too_old(self) -> bool:
        """VT is loaded and older than the oldest the plugin supports (I12.6); not while its
        version is unknown."""
        return vt_supported(vt_version(self._hass)) is False

    def relay_used_by_zone(self, relay: str) -> bool:
        """R2: a VT thermostat drives the relay for a room (``relay_used_by_zone``)."""
        return relay_used_by_zone(self._hass, relay)

    def relay_of_boiler_interface(self, relay: str) -> bool:
        """R2: the relay belongs to the boiler's gateway integration or to VT."""
        return relay_of_boiler_interface(self._hass, relay)

    def zones_on_boiler_thermostat(self, boiler_entities: Sequence[str]) -> list[str]:
        """The rooms built on the boiler's or the gateway's own thermostat (X5.19), as VT's
        settings say now: VT can be reconfigured without the plugin's options changing."""
        return zones_on_boiler_thermostat(self._hass, self.rooms(), boiler_entities)

    def zone_algorithm(self, entity_id: str) -> ZoneAlgorithm:
        """A zone's settings, from its thermostat's ``entry_infos`` (I12.7); not known while VT
        has not handed the thermostat over."""
        thermostat = vt_thermostat(self._hass, entity_id)
        if thermostat is None:
            return ZoneAlgorithm()
        infos = _entry_infos(thermostat)
        used = infos.get(USED_BY_CENTRAL_BOILER)
        kind = infos.get(THERMOSTAT_TYPE)
        return ZoneAlgorithm(
            used_by_central_boiler=used if isinstance(used, bool) else None,
            vtherm_type=kind if isinstance(kind, str) else None,
            cycle_min=_cycle_min(infos),
            known=bool(infos),
        )

    def zone_load(self, entity_id: str) -> ZoneLoad:
        """I16.3: what VT's central boiler counts of a zone, from its thermostat's ``entry_infos``
        (VT 10.6.5): the devices it drives, its configured power in watts, whether VT spreads
        its devices over its cycle (an over_switch's switches) and whether its power follows its
        demand (all but a plain over_climate); I16.4: its cycle and its minimal activation, in
        seconds. Not known while VT has not handed it over."""
        thermostat = vt_thermostat(self._hass, entity_id)
        infos = {} if thermostat is None else _entry_infos(thermostat)
        if not infos:
            return ZoneLoad(entity_id)
        devices = _underlying(thermostat)
        kind = infos.get(THERMOSTAT_TYPE)
        by_valve = infos.get(AUTO_REGULATION_MODE) == AUTO_REGULATION_VALVE
        cycle = _cycle_min(infos)
        return ZoneLoad(
            entity_id,
            known=True,
            devices=None if devices is None else len(devices),
            power_w=power_in_watts(infos.get(DEVICE_POWER), infos.get(POWER_UNIT)),
            staggered=kind == OVER_SWITCH,
            follows_demand=kind != OVER_CLIMATE or by_valve,
            cycle_s=None if cycle is None else cycle * 60.0,
            min_on_s=_seconds(infos.get(MINIMAL_ACTIVATION)),
        )

    def activation_delay(self) -> float | None:
        """I16.4: VT's central boiler activation delay in seconds (``vt_activation_delay``)."""
        return vt_activation_delay(self._hass)

    def delay_last_told(self) -> float | None:
        """W61 (R2): that delay, as last told while VT reloads (``vt_delay_last_told``)."""
        return vt_delay_last_told(self._hass)

    def zone_loads(self) -> list[ZoneLoad]:
        """I16.3: each room's ``zone_load``, a parent over other VT thermostats left out
        (I14.8): VT's central boiler counts its children."""
        parent_rooms = set(parents(self._hass))
        return [self.zone_load(room) for room in self.rooms() if room not in parent_rooms]

    def thermostat_name(self, entity_id: str) -> str:
        """A thermostat's own declared ``name`` — a child's under a parent too (I14.8)
        (``thermostat_name``)."""
        return thermostat_name(self._hass, entity_id)

    def capabilities(self) -> VtCapabilities:
        """VT loaded and its version, and the installed ``vtherm_api``: Home Assistant's
        information about its integrations and config entries, not VT's data (gap 19)."""
        components = self._hass.config.components
        # Loaded only with an entry that is: VT set up with every entry failed runs no zones.
        vt_loaded = VT_DOMAIN in components and any(
            entry.state is ConfigEntryState.LOADED
            for entry in self._hass.config_entries.async_entries(VT_DOMAIN)
        )
        return VtCapabilities(
            vt_loaded,
            vt_version(self._hass) if vt_loaded else None,
            self._api_version,
        )


def _vtherm_api_version() -> str | None:
    """The installed ``vtherm_api`` version; ``None`` when it cannot be imported."""
    try:
        import_module("vtherm_api")
        return version("vtherm_api")
    except ImportError, PackageNotFoundError:
        return None
