"""T2 of the device templates (``docs/en/development/plans/plan-t-device-templates-2.md``): what
every boiler connection does today, recorded before T3–T8 move it out of the code's tables. The
record is ``connections_record.json`` beside this file; T3–T8 must leave it as it is — the same
forms, the same stored options, the same calls.

The test builds the record again, in-process (no Home Assistant instance), and compares it with
the file, text for text. A difference fails the test with each place that differs, by its path
in the record. Regenerate the file only on purpose — a change of behaviour the owner agreed to:

    SB_RECORD_CONNECTIONS=1 scripts/env.sh python -m pytest -q \\
        tests/integration/test_connections_record.py

What it covers and what it leaves out is in the record's own ``about``.
"""

from __future__ import annotations

import copy
import dataclasses
import difflib
import functools
import json
import math
import os
import re
from collections.abc import Awaitable, Callable, Mapping
from datetime import timedelta
from enum import Enum
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import config_flow
from custom_components.vtherm_smart_boiler.config import EntryConfig, text_placeholders
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import (
    ROUTE_ALIASES,
    Connection,
    ControlMode,
    ControlOptions,
    HandBack,
    WritePath,
    boiler_class_for,
    connection_suggested_by,
    hand_back_effect,
    off_as_low_setpoint_allowed,
    offered_connections,
    parse_control,
    working_thermostat,
)
from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
)
from custom_components.vtherm_smart_boiler.transport.writers import (
    HandBackCheck,
    HandBackFailed,
    WriteError,
    make_writer,
    writer_entities,
)

from . import control_chain
from .harness import VT_HELPER
from .test_writers import record

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

RECORD = Path(__file__).with_name("connections_record.json")
WRITE = os.environ.get("SB_RECORD_CONNECTIONS") == "1"

ABOUT = {
    "what": (
        "T2 of plan-t-device-templates-2.md: today's behaviour of every boiler connection, "
        "recorded before T3-T8 move it into device templates. T3-T8 must leave this file as "
        "it is; a difference stops the work and goes to the owner."
    ),
    "regenerate": (
        "SB_RECORD_CONNECTIONS=1 scripts/env.sh python -m pytest -q "
        "tests/integration/test_connections_record.py -- only for a change of behaviour the "
        "owner agreed to."
    ),
    "covers": [
        "connections: for each connection, the modes offered, the boiler class by mode, the "
        "write path, the topologies its write path takes, what the interface form asks with "
        "each mode, and the write types the connection fixes.",
        "walks: for each connection x topology x mode the code allows (a topology only where "
        "the interface asks it), the options flow walked from an entry with no answers yet: "
        "the connection, the mode, then every item the menu shows, then Save. Every form "
        "shown, in order, with its fields, errors, hint keys and the answer given; the menu; "
        "the boiler, control and signals sections saved; the blockers; control as the plugin "
        "reads the saved options; the signals the coordinator counts as the gateway's own and "
        "the MQTT topics it listens to for report times; and every call the writer makes. "
        "A route kept only as another name for one the form offers (T11: boiler_module) is "
        "walked from an entry that stored it: its first panel shows the route it is offered "
        "as, and is answered so.",
        "writer calls: write_setpoint(55), write_heating(on), write_heating(off), off as the "
        "loop writes it without a heating switch (off_as_setpoint), keep_alive at once, after "
        "30 s and after 300 s, keep_alive(returned), renew_external, hand_back(release_from="
        "55), a gateway's retry with its read-back left out, hand_back(once=True), a refused "
        "write, and the checks each hand-back returns.",
        "suggestions: the OpenTherm Gateway integration's from a fake entity registry (every "
        "entity it names, under one gateway); the OTGW firmware's from fake MQTT debug data "
        "(every topic it names, its DHW Control climate beside the hot-water setpoint). "
        "gateway_interface: the gateway's interface form and Heating with no gateway set up, "
        "one and two.",
        "before_the_question: an entry stored before the connection question (a write path, "
        "no connection) for each write path: its menu and its connection, mode, interface and "
        "control forms.",
        "entity_writer: the entity path's writer apart from any connection, for each hand-back "
        "method, with and without a heating switch, expiring and held.",
    ],
    "format": [
        "A field: [name, required or optional, default, suggested value, selector]; null "
        "where there is none. A selector: entity with its domains, /device classes and "
        "@integration; select with its translation key and options; number with its bounds, "
        "step and unit; boolean; text.",
        "A call: [domain.service, data]. A check: what the target must show once the "
        "hand-back reached it, without held false, target, release_from, lowest and baseline "
        "null, written true and known on/off, its usual values.",
    ],
    "picks": [
        "Home Assistant in degrees Celsius, the advanced level, one circuit fed straight from "
        "the boiler, no underfloor. The walks answer each form with what it shows (its "
        "defaults and suggestions) and: gas, a combi boiler, condensing; the topology of the "
        "walk, with a thermostat on the gateway's terminals an OpenTherm one; the firmware's "
        "node otgw-1; where nothing is suggested, the flame, flow and setpoint read-back "
        "sensors; a number for the setpoint and a heating switch (no switch on EMS-ESP, whose "
        "off is its setpoint 0); where the connection fixes no write type, expiring; where it "
        "names no hand-back, the value 0 with own control; on ESPHome the value 0, heating "
        "stops, its safe start ticked; the relay a switch, its separate contact ticked, its "
        "own settings left as the form has them; VT's helper.",
    ],
    "leaves_out": [
        "Home Assistant in degrees Fahrenheit, and the simple level: the forms ask less there; "
        "their own tests cover them.",
        "The General and Circuits items and the Boiler page's form, which no connection changes.",
        "Answers other than the picks, and the forms' refusals: their own tests.",
        "When the control loop writes: the guards are recorded as their settings only; the "
        "loop's own tests cover the timing.",
        "Readings beyond the gateway's own signals and the topics listened to: the zero rule, "
        "the gateway outdoor rule, the fault-indication gate and the ESPHome repeat warning "
        "follow from those and have their own tests.",
        "Texts: only translation keys, never a text.",
    ],
}

# The fake installation: one OpenTherm Gateway, the OTGW firmware's MQTT entities, the entity
# connections' own entities, a relay and VT's helper. Generic names only.
GATEWAY = "gateway_1"
OTGW_TOP, OTGW_NODE = "OTGW", "otgw-1"
FLAME = "binary_sensor.boiler_flame"
FLOW = "sensor.boiler_flow"
READ_BACK = "sensor.boiler_setpoint_read_back"
SETPOINT = "number.boiler_setpoint"
HEATING_SWITCH = "switch.boiler_heating"
EXTERNAL_SWITCH = "switch.boiler_external_control"
RELAY = "switch.boiler_relay"
WRITTEN = 55.0  # the setpoint each writer is asked to write

BASE_OPTIONS: dict[str, Any] = {
    "level": "advanced",
    "signals": {},
    "circuits": [{"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"}],
}
# Every service a writer may call: recorded, never run.
SERVICES = (
    ("opentherm_gw", "set_control_setpoint"),
    ("opentherm_gw", "set_central_heating_ovrd"),
    ("mqtt", "publish"),
    ("number", "set_value"),
    ("input_number", "set_value"),
    ("switch", "turn_on"),
    ("switch", "turn_off"),
    ("input_boolean", "turn_on"),
    ("input_boolean", "turn_off"),
    ("climate", "set_hvac_mode"),
)


@pytest.fixture(autouse=True)
async def _mocked_integrations_stop_unloaded(hass: HomeAssistant):
    """The MQTT and OpenTherm Gateway entries are marks only: not running when Home Assistant
    stops, so it does not try to unload them (as in ``test_config_flow``)."""
    yield
    await hass.async_block_till_done()
    for entry in hass.config_entries.async_entries():
        if entry.domain in ("mqtt", "opentherm_gw") and entry.state is ConfigEntryState.LOADED:
            entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_every_connection_behaves_as_recorded(hass: HomeAssistant, freezer: Any) -> None:
    """T2: the record built again equals the file. A difference is a change of behaviour: T3–T8
    must make none; regenerate only for one the owner agreed to (the module's docstring)."""
    built = await build_record(hass, freezer)
    text = dump(built) + "\n"
    if WRITE:
        RECORD.write_text(text, encoding="utf-8")
        return
    assert RECORD.is_file(), f"{RECORD.name} is missing: regenerate it (the module's docstring)"
    expected = RECORD.read_text(encoding="utf-8")
    if text != expected:
        found = differences(json.loads(expected), json.loads(text))
        if not found:  # the same record written otherwise: the lines that differ
            found = list(
                difflib.unified_diff(
                    expected.splitlines(), text.splitlines(), "recorded", "now", lineterm=""
                )
            )
        shown = "\n".join(found[:100])
        more = f"\n... and {len(found) - 100} more" if len(found) > 100 else ""
        pytest.fail(f"the connections no longer behave as recorded:\n{shown}{more}")


def differences(recorded: Any, now: Any, path: str = "") -> list[str]:
    """Each place the record differs, by its path: ``path: recorded -> now``."""
    if isinstance(recorded, dict) and isinstance(now, dict):
        found: list[str] = []
        for key in sorted(set(recorded) | set(now)):
            where = f"{path}/{key}"
            if key not in now:
                found.append(f"{where}: gone (was {json.dumps(recorded[key])[:200]})")
            elif key not in recorded:
                found.append(f"{where}: new {json.dumps(now[key])[:200]}")
            else:
                found += differences(recorded[key], now[key], where)
        return found
    if isinstance(recorded, list) and isinstance(now, list) and len(recorded) == len(now):
        return [
            line
            for index, (old, new) in enumerate(zip(recorded, now, strict=True))
            for line in differences(old, new, f"{path}[{index}]")
        ]
    if recorded == now and type(recorded) is type(now):
        return []
    return [f"{path}: {json.dumps(recorded)[:200]} -> {json.dumps(now)[:200]}"]


WIDTH = 120  # a structure that fits in a line of this width is written on one


def dump(value: Any, level: int = 0) -> str:
    """JSON, keys sorted, each structure on one line where it fits ``WIDTH``, else one item per
    line: the same text for the same record, and a difference shows as a few lines."""
    line = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    if not isinstance(value, dict | list) or not value or 2 * level + len(line) <= WIDTH:
        return line
    pad = "  " * (level + 1)
    if isinstance(value, dict):
        items = [
            f"{pad}{json.dumps(key, ensure_ascii=False)}: {dump(item, level + 1)}"
            for key, item in sorted(value.items())
        ]
        return "{\n" + ",\n".join(items) + "\n" + "  " * level + "}"
    items = [pad + dump(item, level + 1) for item in value]
    return "[\n" + ",\n".join(items) + "\n" + "  " * level + "]"


def test_the_record_holds_no_time_or_random_value() -> None:
    """The record is the same at every run: no entry, flow, device or context ID (a ULID or
    a hex UUID), no date or time."""
    text = RECORD.read_text(encoding="utf-8")
    assert not re.search(r"\b[0-9A-HJKMNP-TV-Z]{26}\b", text)  # a ULID
    assert not re.search(r"\b[0-9a-f]{32}\b", text)  # a UUID's hex
    assert not re.search(r"\d{4}-\d{2}-\d{2}", text)  # a date
    for key in ("entry_id", "flow_id", "device_id", "before_at", "last_reported"):
        assert f'"{key}"' not in text, key


def test_no_recorded_action_calls_a_modulation_cap() -> None:
    """W18: nothing a writer does, on any connection, is a modulation cap: no
    ``set_max_modulation`` call, no publish to a ``maxmodulation`` topic, no cap entry in the
    record at all — and no writer lists such a service."""
    text = RECORD.read_text(encoding="utf-8")
    for word in ("set_max_modulation", "maxmodulation", "cap_release", "cap_services"):
        assert word not in text, word
    record = json.loads(text)
    calls = [
        call[0]
        for walk in record["walks"].values()
        for action in walk.get("writer", {}).get("actions", {}).values()
        for call in action.get("calls", [])
    ]
    assert calls, "the record holds no writer call: its shape changed"
    assert not [name for name in calls if "modulation" in name]


# --- the record ---------------------------------------------------------------------------


async def build_record(hass: HomeAssistant, freezer: Any) -> dict[str, Any]:
    """The whole record, in one Home Assistant: no gateway set up first, then the walks' one
    gateway, then a second one (a gateway's entry is never removed: its integration is not
    installed for the tests)."""
    await _installation(hass)
    gateways = {"none": await _gateway_interface(hass)}
    _gateway(hass, GATEWAY)
    walks: dict[str, Any] = {}
    for connection, topology, mode in combinations():
        name = "/".join(part for part in (connection, topology, mode.value) if part)
        walks[name] = await _walk(hass, freezer, connection, topology, mode)
    gateways["one"] = await _gateway_interface(hass)
    before = await _before_the_question(hass)
    entity_writer = await _entity_writer(hass, freezer)
    _gateway(hass, "gateway_2")
    gateways["two"] = await _gateway_interface(hass)
    return {
        "about": ABOUT,
        "connections": connections(),
        "walks": walks,
        "gateway_interface": gateways,
        "before_the_question": before,
        "entity_writer": entity_writer,
    }


def _options(connection: str, mode: ControlMode | None = None) -> dict[str, Any]:
    boiler: dict[str, Any] = {"connection": connection}
    if mode is not None:
        boiler["control_mode"] = mode.value
    return {"level": "advanced", "boiler": boiler}


def routes() -> tuple[str, ...]:
    """Every route the shipped files give: those the form offers (T10), then those kept only as
    another name for one of them, which entries stored before (T11)."""
    return (*offered_connections(), *ROUTE_ALIASES)


def connections() -> dict[str, Any]:
    """What each connection can do, from the code's own questions: every route the shipped
    files give (``routes``)."""
    found: dict[str, Any] = {}
    for connection in routes():
        options = _options(connection)
        modes = config_flow.modes_offered(options)
        found[connection] = {
            "modes": modes,
            "class": {
                mode: boiler_class_for(connection, ControlMode(mode)).value for mode in modes
            },
            "write_path": config_flow.connection_path(options),
            "topologies": config_flow.interface_topologies(options),
            "interface_fields": {
                mode: config_flow.interface_fields(_options(connection, ControlMode(mode)))
                for mode in modes
            },
            "fixed_write_types": config_flow.fixed_write_types(options),
        }
    return found


def combinations() -> list[tuple[str, str | None, ControlMode]]:
    """Each connection x topology x mode the code allows: a topology only where control is
    wanted and the interface asks it."""
    found: list[tuple[str, str | None, ControlMode]] = []
    for connection in routes():
        for mode in map(ControlMode, config_flow.modes_offered(_options(connection))):
            options = _options(connection, mode)
            if "topology" in config_flow.interface_fields(options):
                found += [(connection, t, mode) for t in config_flow.interface_topologies(options)]
            else:
                found.append((connection, None, mode))
    return found


# --- the fake installation ----------------------------------------------------------------
# The devices as Home Assistant shows them, written out here — not taken from the plugin's own
# tables, which T3–T8 move: a change there shows in the suggestions recorded.

_OFF = ("off", {})
_TEMPERATURE = ("40", {"device_class": "temperature", "unit_of_measurement": "°C"})
_PRESSURE = ("1.5", {"device_class": "pressure", "unit_of_measurement": "bar"})
_PERCENT = ("30", {"unit_of_measurement": "%"})
_COUNT = ("0", {})
_DHW_CLIMATE = ("heat", {"temperature": 50, "current_temperature": 48})

# Home Assistant's OpenTherm Gateway integration: its entities by domain and the key of their
# unique ID ``<gateway>-<device>-<key>`` (pyotgw's keys), on its boiler device; one of its
# thermostat device's, which shows what the thermostat sees and is never suggested.
GATEWAY_ENTITIES: tuple[tuple[str, str, str, tuple[str, dict[str, Any]]], ...] = (
    ("binary_sensor", "boiler", "slave_flame_on", _OFF),
    ("sensor", "boiler", "ch_water_temp", _TEMPERATURE),
    ("sensor", "boiler", "return_water_temp", _TEMPERATURE),
    ("sensor", "boiler", "relative_mod_level", _PERCENT),
    ("binary_sensor", "boiler", "slave_dhw_active", _OFF),
    ("sensor", "boiler", "ch_water_pressure", _PRESSURE),
    ("binary_sensor", "boiler", "slave_low_water_pressure", _OFF),
    ("binary_sensor", "boiler", "slave_fault_indication", _OFF),
    ("binary_sensor", "boiler", "slave_ch_active", _OFF),
    ("sensor", "boiler", "dhw_temp", _TEMPERATURE),
    ("sensor", "boiler", "dhw_setpoint", _TEMPERATURE),
    ("binary_sensor", "boiler", "master_dhw_enabled", _OFF),
    ("sensor", "boiler", "control_setpoint", _TEMPERATURE),
    ("binary_sensor", "boiler", "master_ch_enabled", _OFF),
    ("sensor", "thermostat", "control_setpoint", _TEMPERATURE),
)
# The OTGW firmware's MQTT entities: domain, the label of the value topic they read under
# ``<top>/value/<node>/`` and their object ID. Its "DHW Control" climate reads the hot water's
# temperature and setpoint; the room temperature ``Tr`` no field takes; one entity reads another
# gateway's node.
OTGW_ENTITIES: tuple[tuple[str, tuple[str, ...], str, tuple[str, dict[str, Any]]], ...] = (
    ("binary_sensor", ("flame",), "otgw_flame", _OFF),
    ("sensor", ("Tboiler",), "otgw_tboiler", _TEMPERATURE),
    ("sensor", ("Tret",), "otgw_tret", _TEMPERATURE),
    ("sensor", ("RelModLevel",), "otgw_relmodlevel", _PERCENT),
    ("sensor", ("CHPressure",), "otgw_chpressure", _PRESSURE),
    ("binary_sensor", ("domestichotwater",), "otgw_domestichotwater", _OFF),
    ("binary_sensor", ("centralheating",), "otgw_centralheating", _OFF),
    ("binary_sensor", ("fault",), "otgw_fault", _OFF),
    ("sensor", ("Toutside",), "otgw_toutside", _TEMPERATURE),
    ("sensor", ("Texhaust",), "otgw_texhaust", _TEMPERATURE),
    ("sensor", ("TSet",), "otgw_tset", _TEMPERATURE),
    ("sensor", ("BurnerUnsuccessfulStarts",), "otgw_burnerunsuccessfulstarts", _COUNT),
    ("sensor", ("FlameSignalTooLow",), "otgw_flamesignaltoolow", _COUNT),
    ("sensor", ("Tdhw",), "otgw_tdhw", _TEMPERATURE),
    ("sensor", ("TdhwSet",), "otgw_tdhwset", _TEMPERATURE),
    ("binary_sensor", ("dhw_enable",), "otgw_dhw_enable", _OFF),
    ("climate", ("Tdhw", "TdhwSet"), "otgw_dhw_control", _DHW_CLIMATE),
    ("sensor", ("Tr",), "otgw_tr", _TEMPERATURE),
)
OTHER_NODE_ENTITY = ("sensor", "otgw-2", "Tboiler", "otgw_2_tboiler")


async def _installation(hass: HomeAssistant) -> None:
    """MQTT set up; the OpenTherm Gateway integration's entities (the gateway is set up later);
    the OTGW firmware's MQTT entities on one device, in the MQTT integration's debug data; the
    entity connections' own entities; a relay; VT's helper."""
    mqtt = MockConfigEntry(domain="mqtt", state=ConfigEntryState.LOADED)
    mqtt.add_to_hass(hass)
    registry = er.async_get(hass)
    for domain, device, key, (state, attributes) in GATEWAY_ENTITIES:
        entity = registry.async_get_or_create(
            domain,
            "opentherm_gw",
            f"{GATEWAY}-{device}-{key}",
            suggested_object_id=f"gw_{device}_{key}",
        ).entity_id
        hass.states.async_set(entity, state, attributes)
    devices = dr.async_get(hass)
    firmware = devices.async_get_or_create(
        config_entry_id=mqtt.entry_id, identifiers={("mqtt", "otgw_firmware")}
    )
    other = devices.async_get_or_create(
        config_entry_id=mqtt.entry_id, identifiers={("mqtt", "otgw_firmware_2")}
    )
    debug: dict[str, Any] = {}
    base = f"{OTGW_TOP}/value/{OTGW_NODE}/"
    for domain, labels, name, (state, attributes) in OTGW_ENTITIES:
        entity = registry.async_get_or_create(
            domain, "mqtt", name, suggested_object_id=name, device_id=firmware.id
        ).entity_id
        debug[entity] = {"subscriptions": {f"{base}{label}": 1 for label in labels}}
        hass.states.async_set(entity, state, attributes)
    domain, node, label, name = OTHER_NODE_ENTITY
    entity = registry.async_get_or_create(
        domain, "mqtt", name, suggested_object_id=name, device_id=other.id
    ).entity_id
    debug[entity] = {"subscriptions": {f"{OTGW_TOP}/value/{node}/{label}": 1}}
    hass.states.async_set(entity, *_TEMPERATURE)
    hass.data["mqtt"] = SimpleNamespace(debug_info_entities=debug)
    hass.states.async_set(FLAME, *_OFF)
    hass.states.async_set(FLOW, *_TEMPERATURE)
    hass.states.async_set(READ_BACK, "40", {"unit_of_measurement": "°C"})
    hass.states.async_set(
        SETPOINT, "40", {"min": 0, "max": 90, "step": 0.5, "unit_of_measurement": "°C"}
    )
    hass.states.async_set(HEATING_SWITCH, "on")
    hass.states.async_set(EXTERNAL_SWITCH, "on")
    hass.states.async_set(RELAY, "on")
    hass.states.async_set(VT_HELPER, "on")


# --- a walk through the settings ----------------------------------------------------------

# The menu's items a walk leaves alone: the level and the circuits, which no connection changes;
# the connection and the mode, answered first; the save, last.
NOT_WALKED = ("level", "level_hidden", "connection", "mode", "add_circuit", "save")


def _walked(item: str) -> bool:
    return item not in NOT_WALKED and not item.startswith("circuit")


def _picks(
    connection: str, topology: str | None, mode: ControlMode
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The walk's answers beside what each form shows: choices that override a default, and
    entities that fill a field left empty."""
    choose: dict[str, Any] = {
        # T11: a route kept as another name is answered as the route the panel shows it as.
        "connection": ROUTE_ALIASES.get(connection, connection),
        "heat_source": "gas",
        "type": "combi",
        "technology": "condensing",
        "control_mode": mode.value,
        "mqtt_node": OTGW_NODE,
        "vt_boiler_helper": VT_HELPER,
        "relay_entity": RELAY,
        "relay_is_separate_contact": True,
    }
    if topology is not None:
        choose["topology"] = topology
    if topology == "gateway_with_thermostat":
        choose["thermostat_kind"] = "opentherm"
    # A write type is asked only where the connection does not fix it.
    choose |= {"write_type": "expiring", "ch_write_type": "expiring"}
    fill: dict[str, Any] = {"flame": FLAME, "flow": FLOW, "ch_setpoint": READ_BACK}
    fill["setpoint_entity"] = SETPOINT
    if connection != Connection.EMS_ESP:
        fill["ch_entity"] = HEATING_SWITCH
    if connection == Connection.ESPHOME:
        choose |= {
            "hand_back_value": 0,
            "hand_back_value_effect": "heating_stops",
            "esphome_safe_start": True,
        }
    fill |= {
        "hand_back": HandBack.VALUE.value,
        "hand_back_value": 0,
        "hand_back_value_effect": "own_control",
    }
    return choose, fill


async def _walk(
    hass: HomeAssistant,
    freezer: Any,
    connection: str,
    topology: str | None,
    mode: ControlMode,
) -> dict[str, Any]:
    """The options flow walked from an entry with no answers yet: the connection and the mode,
    then every item the menu shows, then "Save and finish". A route kept as another name, which
    the form no longer offers, from an entry that stored it and nothing else (T11)."""
    options = copy.deepcopy(BASE_OPTIONS)
    if connection in ROUTE_ALIASES:
        options["boiler"] = {"connection": connection}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    picks = _picks(connection, topology, mode)
    forms: list[dict[str, Any]] = []
    result = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "connection"})
    result = await _answer(manager, result, picks, forms)
    found: dict[str, Any] = {"forms": forms}
    if result["type"] is FlowResultType.MENU:
        found["menu"] = list(result["menu_options"])
    opened: set[str] = set()
    while result["type"] is FlowResultType.MENU:
        item = next((i for i in result["menu_options"] if _walked(i) and i not in opened), None)
        if item is None:
            break
        opened.add(item)
        result = await manager.async_configure(result["flow_id"], {"next_step_id": item})
        result = await _answer(manager, result, picks, forms)
    if result["type"] is FlowResultType.MENU:
        result = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    if result["type"] is not FlowResultType.CREATE_ENTRY:
        found["not_saved"] = _form(result) if result["type"] is FlowResultType.FORM else None
        manager.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    stored = dict(entry.options)
    found["stored"] = {key: stored.get(key) for key in ("boiler", "control", "signals")}
    found |= await _as_run(hass, freezer, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    return found


async def _answer(
    manager: Any,
    result: dict[str, Any],
    picks: tuple[dict[str, Any], dict[str, Any]],
    forms: list[dict[str, Any]],
) -> dict[str, Any]:
    """Every form until the menu: each recorded, then answered with what it shows and the
    picks. A form that refuses its answer ends the walk there, recorded with its errors."""
    choose, fill = picks
    for _ in range(12):
        if result["type"] is not FlowResultType.FORM:
            return result
        shown = _form(result)
        forms.append(shown)
        if result.get("errors"):
            return result
        fields = {field[0] for field in shown["fields"]}
        answer = {
            key: value
            for key, value in control_chain.form_values(result).items()
            if value is not None
        }
        answer |= {key: value for key, value in choose.items() if key in fields}
        answer |= {key: value for key, value in fill.items() if key in fields and key not in answer}
        shown["answer"] = answer
        result = await manager.async_configure(result["flow_id"], answer)
    raise AssertionError(f"the walk did not reach the menu: {result.get('step_id')}")


def _form(result: dict[str, Any]) -> dict[str, Any]:
    """A form as shown: its step, each field in order — ``[name, "required" or "optional",
    default, suggested value, selector]``, ``null`` where there is none — its errors and the
    translation keys of its hint and of the device's known limits listed under it."""
    fields: list[list[Any]] = []
    for marker, validator in result["data_schema"].schema.items():
        default = marker.default
        description = marker.description if isinstance(marker.description, dict) else {}
        fields.append(
            [
                str(marker),
                "required" if isinstance(marker, vol.Required) else "optional",
                None
                if default is vol.UNDEFINED
                else _plain(default() if callable(default) else default),
                _plain(description.get("suggested_value")),
                _selector(validator),
            ]
        )
    found: dict[str, Any] = {"step": result["step_id"], "fields": fields}
    if result.get("errors"):
        found["errors"] = dict(result["errors"])
    placeholders = dict(result.get("description_placeholders") or {})
    if hint := placeholders.pop("hint", ""):
        found["hint"] = _hint_keys(hint)
    if limits := placeholders.pop("known_limits", ""):
        found["known_limits"] = _hint_keys(limits)
    for name in (*text_placeholders("°C"), "now"):
        placeholders.pop(name, None)
    if shown := {k: v for k, v in placeholders.items() if v not in (None, "")}:
        found["placeholders"] = shown
    return found


def _listed(value: Any) -> list[str]:
    return [str(v) for v in (value if isinstance(value, list | tuple) else [value])]


def _selector(validator: Any) -> str:
    """A field's selector in one line, by what decides it: ``entity`` with its filters
    (domains, ``/`` device classes, ``@`` integration), ``select`` with its translation key and
    options, ``number`` with its bounds, step and unit, ``boolean``, ``text``."""
    if isinstance(validator, selector.EntitySelector):
        filters = []
        for item in validator.config.get("filter", []):
            text = ",".join(_listed(item.get("domain", [])))
            if "device_class" in item:
                text += "/" + ",".join(_listed(item["device_class"]))
            if "integration" in item:
                text += "@" + str(item["integration"])
            filters.append(text)
        multiple = " multiple" if validator.config.get("multiple") else ""
        return f"entity {' | '.join(filters)}{multiple}"
    if isinstance(validator, selector.SelectSelector):
        options = [
            str(option["value"]) if isinstance(option, Mapping) else str(option)
            for option in validator.config["options"]
        ]
        return f"select {validator.config.get('translation_key')}: {'|'.join(options)}"
    if isinstance(validator, selector.NumberSelector):
        config = validator.config
        unit = config.get("unit_of_measurement") or ""
        low, high, step = (_plain(config.get(key)) for key in ("min", "max", "step"))
        return f"number {low}..{high} step {step} {unit}".rstrip()
    if isinstance(validator, selector.BooleanSelector):
        return "boolean"
    if validator is str:
        return "text"
    return type(validator).__name__


@functools.cache
def _hints() -> dict[str, str]:
    """The hint texts and the known limits' by translation key, in English (Home Assistant's
    language here)."""
    path = Path(config_flow.__file__).parent / "translations" / "en.json"
    selectors = json.loads(path.read_text(encoding="utf-8"))["selector"]
    return {
        f"{group}.{key}": value
        for group in ("signal_hint", "source_hint", "known_limit")
        for key, value in selectors[group]["options"].items()
    }


def _hint_keys(text: str) -> list[str]:
    """The translation keys whose texts make up a panel's hint, in the hint's order."""
    found = [(text.find(value), key) for key, value in _hints().items() if value and value in text]
    return [key for _at, key in sorted(found)]


# --- control as it runs: what it reads, and what its writer calls --------------------------


async def _as_run(hass: HomeAssistant, freezer: Any, entry: MockConfigEntry) -> dict[str, Any]:
    """The saved options as the plugin reads them: the blockers; the coordinator made for them
    (not set up) — the signals it counts as the gateway's own and the MQTT topics it listens to
    for report times; control; the writer's calls."""
    stored = dict(entry.options)
    found: dict[str, Any] = {"blockers": config_flow.options_blockers(stored)}
    config = EntryConfig.from_options(stored)
    coordinator = SmartBoilerCoordinator(hass, entry, config)
    topics = coordinator._report_topics()
    found["readings"] = {
        "gateway_signals": sorted(coordinator.transport.gateway),
        "listen": {topic: sorted(signals) for topic, signals in sorted(topics.items())},
    }
    control = config.control
    if control.configured:
        found["control"] = _control(control)
        found["writer"] = await _writer(hass, freezer, control)
    return found


def _control(control: ControlOptions) -> dict[str, Any]:
    loop = control.loop
    found = {
        field.name: _plain(getattr(control, field.name))
        for field in dataclasses.fields(control)
        if field.name not in ("loop", "alarm_reactions")
    }
    found["loop"] = {
        "ch_writes": loop.ch_writes,
        "off_setpoint": loop.off_setpoint,
        "setpoint_guard": _plain(loop.setpoint_guard),
        "switch_guard": _plain(loop.switch_guard),
        "relay": _plain(loop.relay),
        "hard_min": loop.control.limits.hard_min,
        "on_off": loop.control.on_off,
        "working_thermostat": loop.control.working_thermostat,
    }
    found["hand_back_effect"] = _plain(hand_back_effect(control))
    found["off_as_low_setpoint_allowed"] = off_as_low_setpoint_allowed(control)
    found["working_thermostat"] = working_thermostat(control)
    return found


async def _writer(hass: HomeAssistant, freezer: Any, control: ControlOptions) -> dict[str, Any]:
    """Every call the writer makes, each action from the targets as a device shows them."""
    calls = record(hass, *SERVICES)
    try:
        writer = make_writer(hass, control)
    except ValueError as err:
        return {"refused": str(err)}
    found: dict[str, Any] = {
        "class": type(writer).__name__,
        "services": sorted(map(list, writer.services)),
        "entities": list(writer_entities(control)),
    }
    actions: dict[str, Any] = {}

    async def act(name: str, action: Callable[[], Awaitable[Any]]) -> None:
        calls.clear()
        outcome: dict[str, Any] = {}
        try:
            returned = await action()
        except HandBackFailed as err:
            outcome["raises"] = "HandBackFailed"
            returned = err.checks
        except WriteError:
            outcome["raises"] = "WriteError"
            returned = None
        outcome["calls"] = [
            [f"{domain}.{service}", _plain(data)] for domain, service, data in calls
        ]
        if isinstance(returned, tuple):
            outcome["checks"] = [_check(check) for check in returned]
        elif returned is not None:
            outcome["returns"] = _plain(returned)
        actions[name] = outcome

    await act("write_setpoint", lambda: writer.write_setpoint(WRITTEN))
    await act("write_heating_on", lambda: writer.write_heating(True))
    await act("write_heating_off", lambda: writer.write_heating(False))
    if not control.loop.ch_writes and control.loop.relay is None:
        # Without a heating switch the loop writes "off" as this setpoint (EMS-ESP's 0).
        await act("off_as_setpoint", lambda: writer.write_setpoint(control.loop.off_setpoint))
    await act("keep_alive", writer.keep_alive)
    freezer.tick(timedelta(seconds=30))
    await act("keep_alive_after_30_s", writer.keep_alive)
    freezer.tick(timedelta(seconds=270))
    await act("keep_alive_after_300_s", writer.keep_alive)
    await act("keep_alive_returned", lambda: writer.keep_alive(returned=True))
    await act("renew_external", writer.renew_external)
    await act("hand_back", lambda: writer.hand_back(release_from=WRITTEN))
    if control.write_path in (WritePath.OPENTHERM_GW, WritePath.OTGW_MQTT):
        # A gateway's retry once its commands went through: the read-back left out (PB-10).
        retry = (control.confirmed_entity or "",)
        await act("hand_back_retry", lambda: writer.hand_back(release_from=WRITTEN, skip=retry))
    await act("hand_back_once", lambda: writer.hand_back(release_from=WRITTEN, once=True))
    found["actions"] = actions
    return found


# A check's fields left out where they hold these values (``HandBackCheck``'s defaults, fixed
# here); ``before`` and ``before_at`` are the read-back's state and its time: never recorded.
_CHECK_USUAL: Mapping[str, Any] = {
    "held": False,
    "target": None,
    "release_from": None,
    "lowest": None,
    "baseline": None,
    "written": True,
    "known": ["on", "off"],
}


def _check(check: HandBackCheck) -> dict[str, Any]:
    """What a target must show once the hand-back reached it; the usual values left out."""
    found = {
        field.name: _plain(getattr(check, field.name))
        for field in dataclasses.fields(check)
        if field.name not in ("before", "before_at")
    }
    return {
        key: value
        for key, value in found.items()
        if key not in _CHECK_USUAL or value != _CHECK_USUAL[key]
    }


# --- the gateway's interface by the number of gateways set up ------------------------------


def _gateway(hass: HomeAssistant, gateway_id: str) -> None:
    """An OpenTherm Gateway set up and running in Home Assistant."""
    MockConfigEntry(
        domain="opentherm_gw", data={"id": gateway_id}, state=ConfigEntryState.LOADED
    ).add_to_hass(hass)


async def _gateway_interface(hass: HomeAssistant) -> dict[str, Any]:
    """The OpenTherm Gateway's interface form and Heating's suggestions as they open for an
    entry with full control: the gateway is asked unless exactly one is set up (the walks'), and
    its entities are suggested only then."""
    return await _opened(hass, "opentherm_gw", ("interface", "heating"))


async def _opened(
    hass: HomeAssistant,
    connection: str,
    items: tuple[str, ...],
    control: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The forms ``items`` open first for an entry with full control on ``connection``."""
    options = copy.deepcopy(BASE_OPTIONS)
    options["boiler"] = {
        "connection": connection,
        "heat_source": "gas",
        "type": "combi",
        "dhw": "combi",
        "technology": "condensing",
        "condensing": True,
        "control_mode": "full",
        "class": "flow_setpoint",
    }
    if control is not None:
        options["control"] = control
    return await _forms_of(hass, options, items)


async def _forms_of(
    hass: HomeAssistant, options: dict[str, Any], items: tuple[str, ...]
) -> dict[str, Any]:
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    manager = hass.config_entries.options
    found: dict[str, Any] = {}
    menu = await manager.async_init(entry.entry_id)
    found["menu"] = list(menu["menu_options"])
    manager.async_abort(menu["flow_id"])
    for item in items:
        menu = await manager.async_init(entry.entry_id)
        if item not in menu["menu_options"]:
            manager.async_abort(menu["flow_id"])
            continue
        result = await manager.async_configure(menu["flow_id"], {"next_step_id": item})
        found[item] = _form(result) if result["type"] is FlowResultType.FORM else None
        if result["type"] in (FlowResultType.FORM, FlowResultType.MENU):
            manager.async_abort(result["flow_id"])
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    return found


# --- entries stored before the connection question ------------------------------------------


async def _before_the_question(hass: HomeAssistant) -> dict[str, Any]:
    """An entry made before the connection question, for each write path: its class, its write
    path, nothing else stored. Which connection and mode it is offered, and its interface and
    control forms."""
    found: dict[str, Any] = {}
    for path in WritePath:
        boiler_class = "on_off" if path is WritePath.RELAY else "flow_setpoint"
        options = copy.deepcopy(BASE_OPTIONS)
        options["boiler"] = {"class": boiler_class, "dhw": "combi"}
        options["control"] = {"write_path": path.value}
        suggested = connection_suggested_by(path.value)
        found[path.value] = {
            "connection_suggested": None if suggested is None else suggested.value,
            "forms": await _forms_of(hass, options, ("connection", "mode", "interface", "control")),
        }
    return found


# --- the entity path's writer apart from any connection -------------------------------------

_INSTALLATION = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("main"),))


async def _entity_writer(hass: HomeAssistant, freezer: Any) -> dict[str, Any]:
    """The entity path's writer for each hand-back method, with and without a heating switch,
    held and expiring (``test_writers``' own way of building its options)."""
    found: dict[str, Any] = {}
    methods: dict[str, dict[str, Any]] = {
        "value_own_control": {
            "hand_back": "value",
            "hand_back_value": 0,
            "hand_back_value_effect": "own_control",
        },
        "value_heating_stops": {
            "hand_back": "value",
            "hand_back_value": 0,
            "hand_back_value_effect": "heating_stops",
        },
        "timeout": {"hand_back": "timeout", "hand_back_timeout_min": 5},
        "switch_expiring": {
            "hand_back": "switch",
            "hand_back_entity": EXTERNAL_SWITCH,
            "hand_back_entity_write_type": "expiring",
        },
        "switch_held": {
            "hand_back": "switch",
            "hand_back_entity": EXTERNAL_SWITCH,
            "hand_back_entity_write_type": "held",
        },
    }
    for write_type in ("expiring", "held"):
        for switch in (True, False):
            for method, answers in methods.items():
                data: dict[str, Any] = {
                    "write_path": "entity",
                    "setpoint_entity": SETPOINT,
                    "write_type": write_type,
                    "confirmed_entity": READ_BACK,
                    "topology": "virtual",
                    **answers,
                }
                if switch:
                    data |= {"ch_entity": HEATING_SWITCH, "ch_write_type": write_type}
                name = f"{write_type}/{'switch' if switch else 'no_switch'}/{method}"
                control = parse_control(data, _INSTALLATION, None)
                found[name] = {"control": _control(control)["loop"]}
                found[name]["writer"] = await _writer(hass, freezer, control)
    return found


# --- plain values for JSON --------------------------------------------------------------------


def _plain(value: Any) -> Any:
    """A value as JSON writes it the same every time: enums by value, data classes as their
    fields, tuples as lists, sets sorted, floats as they are (no NaN)."""
    if isinstance(value, Enum):
        return value.value
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    if isinstance(value, set | frozenset):
        return sorted(_plain(v) for v in value)
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value
