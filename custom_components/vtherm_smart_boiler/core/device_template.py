"""Device templates (T3 of ``docs/en/development/plans/plan-t-device-templates-2.md``): the rules a
device's file must meet, and the checked file as a read-only object. What a connection can do
(T4), what the forms ask and suggest (T5), the safety layer (T6) — how heating stops, the
lowest lapsing setpoint, the hand-back and what confirms it — and the writing (T7) — a gateway's
commands, topic and payloads, and how often each value goes out again — and the readings (T8) —
the topics heard for report times, how the gateway's own entities are told, their zero rule and
fault gate, and the "never repeats" warning — come from the checked files.

A file describes one device in three layers: its ``protocol``, its ``behaviour`` (how it keeps a
setpoint, how it stops heating, how it gives the boiler back), and ``access``, the routes from Home
Assistant to it. A route's ``id`` is the connection name an entry stores, so no entry moves. Values
are in °C (``_c``) and seconds (``_s``); texts are translation keys, never text.

The loader (``device_template_loader``) reads the YAML and checks each field's type and value with
Home Assistant's schemas; this module applies the rules that tie fields together. A file that
breaks one is not used. The rules never loosen a safety rule of the code: the water limits and the
write guards are not fields, nothing is written to a boiler's memory, hot water is never written
through a connection, and a route through a cloud monitors only. The safety layer only chooses
among the code's mechanisms, each tied to the writer that has it, on every route that writes — one
that only monitors too, as a hand-back owed goes out through it (I19.8): a gateway's writer stops
heating by its flag, hands back by its release — ``CH=1``, then ``CS=0``, in the code's order —
and is confirmed by its own read-back; a relay's by the relay, at rest, judged by its state; only
a read-back confirms a hand-back. The writing only names what
the code's writers send: a gateway's commands and how its payloads are written, never a data field
or a step; its writes count only while its read-back is there; its own write types, ``CS`` lapsing
and ``CH=`` held and repeated with it; and every repeat within the code's limits. The readings only
choose among the code's readers, and never hide a reading: the gateway's own entities are told
only on a gateway's route, each the way its writer reads them, with the gateway's zero rule and
fault gate, and nobody else's are; a report time is heard only through Home Assistant's MQTT, one
topic each, for every signal the route suggests; on a JSON topic, only by each signal's own field
(I19.4); a rhythm is one freshness can judge; and the "never repeats" warning keeps to the text the
plugin has for it.
"""

from __future__ import annotations

import re
import string
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, TypeIs

from .freshness import FRESHNESS_CAP_S, PAUSE_FACTOR
from .guards import HELD_REFRESH_S, MIN_WRITE_INTERVAL_S
from .hand_back import DEVICE_TIMEOUT_BOUNDS_S
from .limits import LOWEST_WATER_FLOOR
from .signals import Signal

SCHEMA_VERSION = 1

# The words each field may take (``docs/en/specification/device-connections.md`` §3).
PROTOCOLS = frozenset({"opentherm", "ems", "ebus", "bsb", "on_off", "proprietary", "unknown"})
TOPOLOGIES = frozenset({"gateway_standalone", "gateway_with_thermostat", "virtual"})
GATEWAY_TOPOLOGIES = frozenset({"gateway_standalone", "gateway_with_thermostat"})
WRITE_TYPES = frozenset({"expiring", "held", "persistent", "unknown"})
# What control may write with: nothing the boiler stores in its memory.
WRITABLE_TYPES = frozenset({"expiring", "held"})
# What a file may declare: a writable type, or "unknown" — the user declares it, and until then
# nothing is written.
DECLARABLE_TYPES = WRITABLE_TYPES | {"unknown"}
# How heating stops (``ch.off_method``), the hand-back's methods and what confirms it: the words
# the code acts on (T6).
SWITCH_OFF = "switch"
GATEWAY_FLAG = "gateway_flag"  # a gateway's CH=0, kept until CH=1 or a reset
OFF_BY_SETPOINT = "setpoint"  # a low setpoint: only where the device falls back by itself
RELAY_OFF = "relay"
OFF_METHODS = frozenset({SWITCH_OFF, GATEWAY_FLAG, OFF_BY_SETPOINT, RELAY_OFF})
GATEWAY_RELEASE = "gateway_release"  # CS=<lowest>, CH=1, then CS=0
RELAY_REST = "relay_rest"
HAND_BACK_METHODS = frozenset({"value", "timeout", "switch", GATEWAY_RELEASE, RELAY_REST})
SEPARATE_READ_BACK = "separate_read_back"  # a gateway's own; the thermostat's request counts too
ENTITY_READ_BACK = "entity_read_back"
RELAY_STATE = "relay_state"
NOT_CONFIRMED = "none"
CONFIRMED_BY = frozenset({SEPARATE_READ_BACK, ENTITY_READ_BACK, RELAY_STATE, NOT_CONFIRMED})
HA_STOP_EFFECTS = frozenset({"setpoint_lapses", "held_until_restart", "stays", "unknown"})
DHW_WRITES = frozenset({"none"})  # the plugin never writes hot water through a connection
DHW_ACTIVE_SOURCES = frozenset({"status_bit", "entity", "inferred", "none"})
DHW_ENABLE_KEPT_BY = frozenset({"thermostat", "device", "not_kept", "unknown"})
DHW_FLOW_DURING_DRAW = frozenset({"dhw_water", "ch_water", "unknown"})
DHW_SIGNALS = frozenset(
    {
        "active", "enable", "setpoint", "setpoint_bounds", "temperature", "flow_rate",
        "burner_starts", "burner_hours", "pump_starts", "pump_hours",
    }
)  # fmt: skip
DHW_SETPOINT_STORED = frozenset({"gateway_eeprom", "device", "unknown"})
LINKS = frozenset({"local", "cloud"})
VERIFIED = frozenset({"real_device", "simulator", "documents", "none"})
BOILER_CLASSES = frozenset({"flow_setpoint", "on_off", "read_only", "by_mode"})
CONTROL_MODES = frozenset({"full", "on_off", "monitor"})
MONITOR = "monitor"
# The ticks a device may ask the user to confirm before control (T5): each is a field of the
# writable entity's form, and control stays off until it is ticked.
CONFIRMATIONS = frozenset({"esphome_safe_start"})
# What the user should know about a device (``safety.known_limits``): each limit is a text under
# this key, shown on the Heating panel; a file naming a limit with no text is refused (the
# loader's check; the owner's choice of 2026-12-05).
LIMIT_TEXTS = "selector.known_limit.options"
# The interface form's fields a route may ask: each one needs its field in the code's form.
SETUP_FIELDS = frozenset({"gateway_id", "mqtt_top", "mqtt_node", "ems_esp_base"})
TRANSPORTS = frozenset({"service", "mqtt", "entity", "relay", "none"})
# The write path each transport writes through, as an entry stores it (``WritePath``).
TRANSPORT_PATHS: Mapping[str, str | None] = MappingProxyType(
    {
        "service": "opentherm_gw",
        "mqtt": "otgw_mqtt",
        "entity": "entity",
        "relay": "relay",
        "none": None,
    }
)
GATEWAY_TRANSPORTS = frozenset({"service", "mqtt"})
WATER_TRANSPORTS = frozenset({"service", "mqtt", "entity"})
READ_BACK = "read_back"  # a write counts as failed while the gateway's read-back is unavailable
REACHABLE_BY = frozenset({READ_BACK, "none"})
# T7: the setup fields each gateway writer writes with — the gateway's ID in every service call;
# the top topic and the node in every MQTT command topic, the only fields that writer fills in.
WRITER_SETUP_FIELDS: Mapping[str, frozenset[str]] = MappingProxyType(
    {"service": frozenset({"gateway_id"}), "mqtt": frozenset({"mqtt_top", "mqtt_node"})}
)
COMMAND_TOPIC_FIELDS = WRITER_SETUP_FIELDS["mqtt"]
# The gateway writers send a setpoint to a tenth of a kelvin: a payload with fewer decimals would
# write another value than the one the guard allowed and judges.
SETPOINT_DECIMALS = 1
# How the gateway's own entities are told (T8): by their integration (``platform``), or by the
# Home Assistant device of the setpoint read-back (``same_device``) — each the way its writer reads
# them: the integration's services its own entities, the firmware's MQTT commands its MQTT ones.
BY_PLATFORM = "platform"
SAME_DEVICE = "same_device"
NO_GATEWAY_SOURCE = "none"
GATEWAY_SOURCES = frozenset({BY_PLATFORM, SAME_DEVICE, NO_GATEWAY_SOURCE})
TRANSPORT_GATEWAY_SOURCE: Mapping[str, str] = MappingProxyType(
    {"service": BY_PLATFORM, "mqtt": SAME_DEVICE}
)
PERIODIC = "periodic"
ON_CHANGE = "on_change"
REPORT_MODES = frozenset({PERIODIC, ON_CHANGE, "unknown"})
# T8: the longest report rhythm a file may give — half the freshness cap of the signals control
# and the alarms age (30 minutes, ``core.freshness.FRESHNESS_CAP_S``; a file's rhythm is its
# route's, for all its signals), so a source that keeps it earns a limit two of its gaps long at
# least: one lost report is not stale.
REPORT_GAP_MAX_S = FRESHNESS_CAP_S / PAUSE_FACTOR
GATEWAY_ZERO_RULE = "gateway"  # the gateway's 0 is unknown, with its outdoor rule
ZERO_RULES = frozenset({GATEWAY_ZERO_RULE, "none"})
# T8: report times are heard through Home Assistant's MQTT, for its MQTT entities only; a topic
# names one topic — a wildcard would take any message as the signal's report.
LISTENS_THROUGH = "mqtt"
MQTT_WILDCARDS = frozenset("+#")
# The setup fields a listen prefix may name: the topics an entry stores, which the report times
# fill in.
LISTEN_PREFIX_FIELDS = frozenset({"mqtt_top", "mqtt_node", "ems_esp_base"})
# T8: the "never repeats" warning — the platforms the plugin has its text for, each with the time
# the text names ("in six hours" for ESPHome).
REPEAT_WARNING_AFTER_S: Mapping[str, float] = MappingProxyType({"esphome": 6 * 3600.0})
# How a route's forms find the device's own entities to suggest (``suggest.by``, T5): by the
# unique IDs its integration gives them, by the MQTT topics they read, or not at all.
BY_UNIQUE_ID = "registry_unique_id"
BY_TOPIC = "mqtt_topic"
NO_SUGGESTION = "none"
SUGGEST_BY = frozenset({BY_UNIQUE_ID, BY_TOPIC, NO_SUGGESTION})
SIGNALS = frozenset(signal.value for signal in Signal)
# A JSON topic: a message on it carries many signals at once, each by its field
# (``readings.fields``, I19.4).
EVERY_SIGNAL = "*"
COMMAND = "command"  # the placeholder of a command's name in a command topic

# Each rule's name, as a problem reports it.
WRITE_TYPE_NOT_ALLOWED = "write_type_not_allowed"
EXPIRING_NEEDS_TIMING = "expiring_needs_timing"
REPEAT_TOO_SLOW = "repeat_too_slow"
REPEAT_TOO_FAST = "repeat_too_fast"
ZERO_RELEASE_NEEDS_MIN = "zero_release_needs_min"
MIN_ABOVE_LOWEST_WATER = "min_c_above_lowest_water"
RELEASE_NEEDS_ZERO = "gateway_release_needs_zero_release"
TIMEOUT_NEEDS_EXPIRING = "timeout_needs_expiring_setpoint"
TIMEOUT_OUT_OF_BOUNDS = "hand_back_timeout_out_of_bounds"
OFF_SETPOINT_NEEDS_FALL_BACK = "off_setpoint_needs_fall_back"
OFF_SETPOINT_TOO_HIGH = "off_setpoint_below_lowest_water"
FALL_BACK_WITHIN_EXPIRY = "fall_back_within_expiry"
GATEWAY_FLAG_NEEDS_RELEASE = "gateway_flag_needs_gateway_release"
GATEWAY_FLAG_NEEDS_TERMINALS = "gateway_flag_needs_terminals_asked"
DHW_WRITE_NOT_NONE = "dhw_write_not_none"
HA_STOP_CONTRADICTS = "ha_stop_contradicts_setpoint"
ROUTE_IDS_NOT_UNIQUE = "route_ids_not_unique"
MONITOR_NOT_OFFERED = "monitor_not_offered"
CLOUD_ROUTE_CONTROLS = "cloud_route_controls"
MODES_NOT_FOR_TRANSPORT = "modes_not_for_transport"
CONTROL_NEEDS_BEHAVIOUR = "control_needs_behaviour"
MECHANISM_NOT_FOR_TRANSPORT = "mechanism_not_for_transport"
CONFIRMATION_NEEDS_READ_BACK = "confirmation_needs_read_back"
TOPOLOGY_NOT_FOR_TRANSPORT = "topology_not_for_transport"
TRANSPORT_INCOMPLETE = "transport_incomplete"
TOPIC_FIELD_UNKNOWN = "topic_field_unknown"
LISTEN_INVALID = "listen_invalid"
SUGGEST_INVALID = "suggest_invalid"
GATEWAY_WRITE_TYPES = "gateway_write_types"
WRITER_NEEDS_SETUP_FIELDS = "writer_needs_setup_fields"
PAYLOADS_CANNOT_WRITE = "payloads_cannot_write"
GATEWAY_SOURCE_NOT_FOR_TRANSPORT = "gateway_source_not_for_transport"
ZERO_RULE_NOT_FOR_SOURCE = "zero_rule_not_for_gateway_source"
FAULT_GATE_NOT_FOR_SOURCE = "fault_gate_not_for_gateway_source"
LISTEN_NOT_MQTT = "listen_needs_mqtt"
LISTEN_WILDCARD = "listen_wildcard"
LISTEN_MISSES_SUGGESTED = "listen_misses_suggested_signal"
REPORT_RHYTHM_INVALID = "report_rhythm_invalid"
REPEAT_WARNING_INVALID = "repeat_warning_invalid"
LISTEN_FIELDS_INVALID = "listen_fields_invalid"
FIELDS_NEED_JSON_TOPIC = "fields_need_json_topic"
RULES = (
    WRITE_TYPE_NOT_ALLOWED, EXPIRING_NEEDS_TIMING, REPEAT_TOO_SLOW, REPEAT_TOO_FAST,
    ZERO_RELEASE_NEEDS_MIN, MIN_ABOVE_LOWEST_WATER, RELEASE_NEEDS_ZERO, TIMEOUT_NEEDS_EXPIRING,
    TIMEOUT_OUT_OF_BOUNDS, OFF_SETPOINT_NEEDS_FALL_BACK, OFF_SETPOINT_TOO_HIGH,
    FALL_BACK_WITHIN_EXPIRY, GATEWAY_FLAG_NEEDS_RELEASE,
    GATEWAY_FLAG_NEEDS_TERMINALS, DHW_WRITE_NOT_NONE, HA_STOP_CONTRADICTS, ROUTE_IDS_NOT_UNIQUE,
    MONITOR_NOT_OFFERED, CLOUD_ROUTE_CONTROLS, MODES_NOT_FOR_TRANSPORT, CONTROL_NEEDS_BEHAVIOUR,
    MECHANISM_NOT_FOR_TRANSPORT, CONFIRMATION_NEEDS_READ_BACK, TOPOLOGY_NOT_FOR_TRANSPORT,
    TRANSPORT_INCOMPLETE, TOPIC_FIELD_UNKNOWN, LISTEN_INVALID, SUGGEST_INVALID,
    GATEWAY_WRITE_TYPES, WRITER_NEEDS_SETUP_FIELDS, PAYLOADS_CANNOT_WRITE,
    GATEWAY_SOURCE_NOT_FOR_TRANSPORT, ZERO_RULE_NOT_FOR_SOURCE, FAULT_GATE_NOT_FOR_SOURCE,
    LISTEN_NOT_MQTT, LISTEN_WILDCARD, LISTEN_MISSES_SUGGESTED, REPORT_RHYTHM_INVALID,
    REPEAT_WARNING_INVALID, LISTEN_FIELDS_INVALID, FIELDS_NEED_JSON_TOPIC,
)  # fmt: skip


def _map(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def problems(data: Mapping[str, Any]) -> list[str]:
    """Every rule the file breaks, each as ``"rule: where"``; none where it passes. ``data`` is
    the file as the loader's schema checked it (each field's type and words)."""
    behaviour = _map(data.get("behaviour"))
    found = _behaviour_problems(behaviour)
    routes = [_map(route) for route in data.get("access", ()) or ()]
    ids = [route.get("id") for route in routes]
    if len(set(ids)) != len(ids):
        found.append(f"{ROUTE_IDS_NOT_UNIQUE}: access")
    for index, route in enumerate(routes):
        found.extend(_route_problems(route, behaviour, f"access[{index}]"))
    told = any(
        route.get("gateway_source", NO_GATEWAY_SOURCE) != NO_GATEWAY_SOURCE for route in routes
    )
    if (_map(behaviour.get("fault_details")).get("needs_indication") is True) != told:
        # T8: the gateway's fault flags may be stale — it reads them once per new fault —, so
        # they count only with its fault indication on; nobody else's wait for it.
        found.append(f"{FAULT_GATE_NOT_FOR_SOURCE}: behaviour.fault_details")
    return found


def _behaviour_problems(behaviour: Mapping[str, Any]) -> list[str]:
    found: list[str] = []
    setpoint = _map(behaviour.get("setpoint"))
    ch = _map(behaviour.get("ch"))
    hand_back = _map(behaviour.get("hand_back"))
    for name, section in (("setpoint", setpoint), ("ch", ch)):
        where = f"behaviour.{name}"
        write_type = section.get("write_type")
        if write_type is not None and (
            write_type not in DECLARABLE_TYPES
            or (section.get("fixed") and write_type not in WRITABLE_TYPES)
        ):
            found.append(f"{WRITE_TYPE_NOT_ALLOWED}: {where}.write_type")
        found.extend(_timing_problems(section, where))
    expiring = setpoint.get("write_type") == "expiring"
    if setpoint.get("zero_releases") and not (expiring and _number(setpoint.get("min_c"))):
        # 0 releases the override; a value between 0 and the device's minimum would never lapse.
        found.append(f"{ZERO_RELEASE_NEEDS_MIN}: behaviour.setpoint")
    min_c = _number(setpoint.get("min_c"))
    if min_c is not None and min_c > LOWEST_WATER_FLOOR:
        # Control never writes below the lowest water temperature it may hold; a device's lowest
        # lapsing value above that would refuse control's own writes.
        found.append(f"{MIN_ABOVE_LOWEST_WATER}: behaviour.setpoint.min_c")
    if hand_back.get("method") == GATEWAY_RELEASE and not setpoint.get("zero_releases"):
        # The release ends with CS=0, after CH=1 — the code's order, never the file's: the device
        # must take 0 as its release.
        found.append(f"{RELEASE_NEEDS_ZERO}: behaviour.setpoint.zero_releases")
    if hand_back.get("method") == "timeout":
        if not expiring:
            found.append(f"{TIMEOUT_NEEDS_EXPIRING}: behaviour.hand_back")
        timeout = _number(hand_back.get("timeout_s"))
        low, high = DEVICE_TIMEOUT_BOUNDS_S
        if timeout is None or not low <= timeout <= high:
            found.append(f"{TIMEOUT_OUT_OF_BOUNDS}: behaviour.hand_back.timeout_s")
    off_method = ch.get("off_method")
    falls_back = _number(ch.get("falls_back_s"))
    if (off_method == OFF_BY_SETPOINT or falls_back is not None) and not (
        expiring
        and falls_back is not None
        and (off_method != OFF_BY_SETPOINT or "off_setpoint_c" in ch)
    ):
        # "Off" as a low setpoint only where the device falls back by itself, within a known
        # time, and its setpoint lapses (decision 11 of 0.2.2 and its one exception).
        found.append(f"{OFF_SETPOINT_NEEDS_FALL_BACK}: behaviour.ch")
    off_c = _number(ch.get("off_setpoint_c"))
    if off_c is not None and off_c >= LOWEST_WATER_FLOOR:
        # "Off" always below any water control asks for heating, or it would keep heating.
        found.append(f"{OFF_SETPOINT_TOO_HIGH}: behaviour.ch.off_setpoint_c")
    expires = _number(setpoint.get("expires_after_s"))
    if falls_back is not None and (expires is None or falls_back > expires):
        # The fall-back is the lapse: a stopped Home Assistant leaves "off" no later than the
        # setpoint lapses (decision 4 of I6: within about a minute).
        found.append(f"{FALL_BACK_WITHIN_EXPIRY}: behaviour.ch.falls_back_s")
    if off_method == GATEWAY_FLAG:
        # CH=0 stays through CS=0 and the lapse: only the gateway's release (CH=1 first) undoes
        # it, and an on/off contact on the terminals must be asked so that control can refuse it.
        if hand_back.get("method") != GATEWAY_RELEASE:
            found.append(f"{GATEWAY_FLAG_NEEDS_RELEASE}: behaviour.hand_back")
        topologies = set(behaviour.get("topologies") or ())
        if not topologies or not topologies <= GATEWAY_TOPOLOGIES:
            found.append(f"{GATEWAY_FLAG_NEEDS_TERMINALS}: behaviour.topologies")
    if _map(behaviour.get("dhw")).get("write") not in DHW_WRITES:
        found.append(f"{DHW_WRITE_NOT_NONE}: behaviour.dhw.write")
    effect = _map(behaviour.get("on_ha_stop")).get("effect")
    if (effect == "setpoint_lapses" and not expiring) or (
        effect == "held_until_restart" and setpoint.get("write_type") != "held"
    ):
        found.append(f"{HA_STOP_CONTRADICTS}: behaviour.on_ha_stop.effect")
    return found


def _timing_problems(section: Mapping[str, Any], where: str) -> list[str]:
    """A lapsing value is repeated at least twice within its lapse, so one lost repeat does not
    let it lapse; a held one no less often than the code refreshes one (T7: the file's repeat is
    the one control runs with); no value is repeated faster than the guards allow a write."""
    found: list[str] = []
    repeat = _number(section.get("repeat_every_s"))
    if repeat is not None and repeat <= MIN_WRITE_INTERVAL_S:
        found.append(f"{REPEAT_TOO_FAST}: {where}.repeat_every_s")
    if section.get("write_type") == "held" and repeat is not None and repeat > HELD_REFRESH_S:
        found.append(f"{REPEAT_TOO_SLOW}: {where}.repeat_every_s")
    if section.get("write_type") != "expiring":
        return found
    expires = _number(section.get("expires_after_s"))
    if repeat is None or expires is None:
        found.append(f"{EXPIRING_NEEDS_TIMING}: {where}")
    elif repeat * 2 > expires:
        found.append(f"{REPEAT_TOO_SLOW}: {where}.repeat_every_s")
    return found


def _route_problems(
    route: Mapping[str, Any], behaviour: Mapping[str, Any], where: str
) -> list[str]:
    found: list[str] = []
    transport = _map(route.get("transport"))
    kind = transport.get("type")
    modes = set(route.get("control_modes") or ())
    boiler_class = route.get("boiler_class")
    controls = bool(modes - {MONITOR})
    if MONITOR not in modes:
        found.append(f"{MONITOR_NOT_OFFERED}: {where}.control_modes")
    if route.get("link") == "cloud" and (controls or kind != "none"):
        found.append(f"{CLOUD_ROUTE_CONTROLS}: {where}")
    if not _modes_fit(kind, modes, boiler_class):
        found.append(f"{MODES_NOT_FOR_TRANSPORT}: {where}")
    if controls:
        found.extend(_control_problems(kind, modes, behaviour, where))
    if kind != "none":
        # I19.8: on every route that writes, not only on one that controls — a hand-back owed
        # goes out, and is judged, through its write path by the file's safety layer.
        found.extend(_mechanism_problems(kind, behaviour, where))
    if kind in GATEWAY_TRANSPORTS and not _gateway_writes(behaviour):
        found.append(f"{GATEWAY_WRITE_TYPES}: {where}")
    found.extend(_transport_problems(route, transport, where))
    found.extend(_reading_problems(route, where))
    return found


def _gateway_writes(behaviour: Mapping[str, Any]) -> bool:
    """T7: a gateway's writer writes with its own types — ``CS`` lapses unless repeated, ``CH=``
    is held until ``CH=1`` or a reset — and sends ``CH=`` again with every ``CS`` repeat at
    least, so a gateway reset nothing traces loses "off" for one repeat at most. Whatever the
    route offers: a hand-back owed goes out through it too."""
    setpoint = _map(behaviour.get("setpoint"))
    ch = _map(behaviour.get("ch"))
    repeat = _number(setpoint.get("repeat_every_s"))
    ch_repeat = _number(ch.get("repeat_every_s"))
    return (
        setpoint.get("write_type") == "expiring"
        and ch.get("write_type") == "held"
        and repeat is not None
        and ch_repeat is not None
        and ch_repeat <= repeat
    )


def _modes_fit(kind: object, modes: set[str], boiler_class: object) -> bool:
    """What a route offers suits how it writes: nothing without a writer; heating on and off
    only through a relay, on an on/off boiler; the water temperature only through a setpoint."""
    if boiler_class == "read_only" and modes != {MONITOR}:
        return False
    if kind == "none":
        return modes == {MONITOR}
    if kind == "relay":
        return boiler_class == "on_off" and modes <= {"on_off", MONITOR}
    return boiler_class in ("flow_setpoint", "by_mode") and modes <= {"full", MONITOR}


def _mechanism_problems(kind: object, behaviour: Mapping[str, Any], where: str) -> list[str]:
    """T6: a gateway's or a relay's own mechanism only through its own writer; and a gateway's
    writer only with its own — off by its flag, its release, its read-back —, a relay's only with
    its own — off by the relay, back at rest, judged by its state (I19.8)."""
    setpoint = _map(behaviour.get("setpoint"))
    ch = _map(behaviour.get("ch"))
    hand_back = _map(behaviour.get("hand_back"))
    confirmed_by = hand_back.get("confirmed_by")
    gateway_only = (
        ch.get("off_method") == GATEWAY_FLAG
        or hand_back.get("method") == GATEWAY_RELEASE
        or confirmed_by == SEPARATE_READ_BACK
        or bool(setpoint.get("zero_releases"))
    )
    relay_only = (
        ch.get("off_method") == RELAY_OFF
        or hand_back.get("method") == RELAY_REST
        or confirmed_by == RELAY_STATE
    )
    gateway_all = (
        ch.get("off_method") == GATEWAY_FLAG
        and hand_back.get("method") == GATEWAY_RELEASE
        and confirmed_by == SEPARATE_READ_BACK
    )
    relay_all = (
        ch.get("off_method") == RELAY_OFF
        and hand_back.get("method") == RELAY_REST
        and confirmed_by == RELAY_STATE
    )
    if (
        (gateway_only and kind not in GATEWAY_TRANSPORTS)
        or (kind in GATEWAY_TRANSPORTS and not gateway_all)
        or (relay_only and kind != "relay")
        or (kind == "relay" and not relay_all)
    ):
        return [f"{MECHANISM_NOT_FOR_TRANSPORT}: {where}"]
    return []


def _control_problems(
    kind: object, modes: set[str], behaviour: Mapping[str, Any], where: str
) -> list[str]:
    found: list[str] = []
    setpoint = _map(behaviour.get("setpoint"))
    ch = _map(behaviour.get("ch"))
    hand_back = _map(behaviour.get("hand_back"))
    confirmed_by = hand_back.get("confirmed_by")
    if "full" in modes and not (
        setpoint.get("write_type")
        and ch.get("off_method") not in (None, RELAY_OFF)
        and confirmed_by not in (None, NOT_CONFIRMED, RELAY_STATE)
        and hand_back.get("method") != RELAY_REST
    ):
        found.append(f"{CONTROL_NEEDS_BEHAVIOUR}: {where}")
    if "on_off" in modes and not (
        ch.get("off_method") == RELAY_OFF
        and hand_back.get("method") == RELAY_REST
        and confirmed_by == RELAY_STATE
    ):
        found.append(f"{CONTROL_NEEDS_BEHAVIOUR}: {where}")
    if confirmed_by in (None, NOT_CONFIRMED):
        # T6: only a read-back confirms a hand-back — a command's return proves nothing.
        found.append(f"{CONFIRMATION_NEEDS_READ_BACK}: {where}")
    if _map(behaviour.get("safety")).get("must_confirm") and kind != "entity":
        # The ticks are asked on the writable entity's form: elsewhere none could be ticked.
        found.append(f"{MECHANISM_NOT_FOR_TRANSPORT}: behaviour.safety.must_confirm")
    topologies = set(behaviour.get("topologies") or ())
    if (
        (kind in GATEWAY_TRANSPORTS and not (topologies and topologies <= GATEWAY_TOPOLOGIES))
        or (kind == "entity" and not topologies)
        or (kind == "relay" and topologies)
    ):
        # The gateways need a gateway topology, an entity one at least; the relay none (P-44).
        found.append(f"{TOPOLOGY_NOT_FOR_TRANSPORT}: {where}")
    return found


def _transport_problems(
    route: Mapping[str, Any], transport: Mapping[str, Any], where: str
) -> list[str]:
    found: list[str] = []
    kind = transport.get("type")
    needed: tuple[str, ...] = ()
    if kind == "service":
        needed = ("domain", "setpoint_command", "ch_command")
    elif kind == "mqtt":
        needed = ("command_topic", "setpoint_command", "ch_command", "payloads")
    commands = ("domain", "setpoint_command", "ch_command", "command_topic", "payloads")
    if any(not transport.get(key) for key in needed) or any(
        key in transport for key in commands if key not in needed
    ):
        found.append(f"{TRANSPORT_INCOMPLETE}: {where}.transport")
    if (transport.get("reachable_by") == READ_BACK) != (kind in GATEWAY_TRANSPORTS):
        # A gateway's commands return proving nothing (T7): its writes count only while its
        # read-back is there. Nothing else has that read-back.
        found.append(f"{MECHANISM_NOT_FOR_TRANSPORT}: {where}.transport.reachable_by")
    fields = set(route.get("setup_fields") or ())
    if not WRITER_SETUP_FIELDS.get(str(kind), frozenset()) <= fields:
        # T7: the gateway's ID in every service call; the topics in every MQTT command.
        found.append(f"{WRITER_NEEDS_SETUP_FIELDS}: {where}.setup_fields")
    topic = transport.get("command_topic")
    if topic is not None:
        named = topic_fields(topic)
        if (
            named is None
            or COMMAND not in named
            or not named - {COMMAND} <= fields & COMMAND_TOPIC_FIELDS
        ):
            found.append(f"{TOPIC_FIELD_UNKNOWN}: {where}.transport.command_topic")
    payloads = _map(transport.get("payloads"))
    decimals = payloads.get("setpoint_decimals")
    if payloads and (
        not isinstance(decimals, int)
        or isinstance(decimals, bool)
        or decimals < SETPOINT_DECIMALS
        or payloads.get("ch_on") == payloads.get("ch_off")
    ):
        # T7: every setpoint the guard allows written as it is, to a tenth of a kelvin, and
        # heating on told from off.
        found.append(f"{PAYLOADS_CANNOT_WRITE}: {where}.transport.payloads")
    return found


def _reading_problems(route: Mapping[str, Any], where: str) -> list[str]:
    found: list[str] = []
    readings = _map(route.get("readings"))
    fields = set(route.get("setup_fields") or ())
    prefix = readings.get("listen_prefix")
    listen = _map(readings.get("listen"))
    if prefix is not None:
        named = topic_fields(prefix)
        if named is None or not named <= fields & LISTEN_PREFIX_FIELDS:
            found.append(f"{TOPIC_FIELD_UNKNOWN}: {where}.readings.listen_prefix")
    if (listen and prefix is None) or (prefix is not None and not listen):
        found.append(f"{LISTEN_INVALID}: {where}.readings")
    for key, topic in listen.items():
        every = key == EVERY_SIGNAL
        if (every and not (isinstance(topic, tuple | list) and topic)) or (
            not every and (key not in SIGNALS or not isinstance(topic, str))
        ):
            found.append(f"{LISTEN_INVALID}: {where}.readings.listen.{key}")
    if (prefix is not None or listen) and route.get("integration") != LISTENS_THROUGH:
        # T8: the report times are heard through Home Assistant's MQTT, for its entities only.
        found.append(f"{LISTEN_NOT_MQTT}: {where}.readings")
    topics = [prefix, *(topic for _key, topic in listen_pairs(listen))]
    if any(isinstance(topic, str) and MQTT_WILDCARDS & set(topic) for topic in topics):
        # T8: a wildcard would take any message on it as the signal's report.
        found.append(f"{LISTEN_WILDCARD}: {where}.readings")
    found.extend(_field_problems(readings, listen, where))
    found.extend(_source_problems(route, readings, where))
    found.extend(_rhythm_problems(route, readings, where))
    suggest = _map(route.get("suggest"))
    by = suggest.get("by", NO_SUGGESTION)
    keys = _map(suggest.get("keys"))
    valid = {
        NO_SUGGESTION: not keys and not suggest.get("last_domains"),
        BY_UNIQUE_ID: bool(keys) and all(isinstance(v, Mapping) for v in keys.values()),
        # Each extra field reads the topic of a signal listened to: the one OTGW topic list.
        BY_TOPIC: bool(listen)
        and EVERY_SIGNAL not in listen
        and all(isinstance(v, str) and v in listen for v in keys.values()),
    }.get(str(by), False)
    if not valid:
        found.append(f"{SUGGEST_INVALID}: {where}.suggest")
    suggested = {str(field) for field in keys if str(field) in SIGNALS}
    heard = {str(key) for key in listen if key != EVERY_SIGNAL}
    if EVERY_SIGNAL in listen:
        heard |= set(listen_fields(readings.get("fields")))  # I19.4: by its field only
    if listen and not suggested <= heard:
        # T8: a signal the route suggests is heard on its own topic, or its steady value would
        # earn no limit.
        found.append(f"{LISTEN_MISSES_SUGGESTED}: {where}.readings.listen")
    return found


def _field_problems(
    readings: Mapping[str, Any], listen: Mapping[str, Any], where: str
) -> list[str]:
    """I19.4: a message on a JSON topic carries many values at once, so it reports a signal only
    by that signal's own field. A route that listens on one names its fields — each a signal's,
    each a name of its own — and listens on no topic of one value; a route that does not names
    none."""
    given = readings.get("fields")
    if EVERY_SIGNAL not in listen:
        return [] if given is None else [f"{FIELDS_NEED_JSON_TOPIC}: {where}.readings.fields"]
    names = list(_map(given).values())
    if (
        not isinstance(given, Mapping)
        or not given
        or any(key not in SIGNALS for key in given)
        or any(not isinstance(name, str) or not name.strip() for name in names)
        or len(set(names)) != len(names)
        or any(key != EVERY_SIGNAL for key in listen)
    ):
        return [f"{LISTEN_FIELDS_INVALID}: {where}.readings.fields"]
    return []


def _source_problems(
    route: Mapping[str, Any], readings: Mapping[str, Any], where: str
) -> list[str]:
    """T8: the gateway's own entities are told only on a gateway's route, each the way its writer
    reads them; theirs, and only theirs, read 0 as unknown (the gateway shows 0 after a reset)."""
    found: list[str] = []
    source = route.get("gateway_source", NO_GATEWAY_SOURCE)
    kind = str(_map(route.get("transport")).get("type"))
    if source != TRANSPORT_GATEWAY_SOURCE.get(kind, NO_GATEWAY_SOURCE):
        found.append(f"{GATEWAY_SOURCE_NOT_FOR_TRANSPORT}: {where}.gateway_source")
    if (readings.get("zero_rule") == GATEWAY_ZERO_RULE) != (source != NO_GATEWAY_SOURCE):
        found.append(f"{ZERO_RULE_NOT_FOR_SOURCE}: {where}.readings.zero_rule")
    return found


def _rhythm_problems(
    route: Mapping[str, Any], readings: Mapping[str, Any], where: str
) -> list[str]:
    """T8: a rhythm freshness can judge — a period only where the device reports periodically, a
    heartbeat only where it reports changes, each no longer than half the freshness cap; and the
    "never repeats" warning only for its route's own platform, one the plugin has the text for,
    and never sooner than that text says."""
    found: list[str] = []
    mode = readings.get("report_mode")
    every = _number(readings.get("report_every_s"))
    beat = _number(readings.get("heartbeat_s"))
    if (
        (every is not None and mode != PERIODIC)
        or (beat is not None and mode != ON_CHANGE)
        or any(gap > REPORT_GAP_MAX_S for gap in (every, beat) if gap is not None)
    ):
        found.append(f"{REPORT_RHYTHM_INVALID}: {where}.readings")
    warning = readings.get("repeat_warning")
    if warning is not None:
        given = _map(warning)
        platform = given.get("platform")
        after = _number(given.get("after_s"))
        text_after = REPEAT_WARNING_AFTER_S.get(str(platform))
        if (
            platform != route.get("integration")
            or text_after is None
            or after is None
            or after < text_after
        ):
            found.append(f"{REPEAT_WARNING_INVALID}: {where}.readings.repeat_warning")
    return found


def topic_fields(topic: str) -> frozenset[str] | None:
    """The setup fields a topic names, as ``{field}``; ``None`` where it holds anything else in
    braces (a format, a conversion, an attribute) — a topic names fields, nothing more."""
    try:
        parsed = list(string.Formatter().parse(topic))
    except ValueError:
        return None
    names: set[str] = set()
    for _text, name, spec, conversion in parsed:
        if name is None:
            continue
        if not name.isidentifier() or spec or conversion:
            return None
        names.add(name)
    return frozenset(names)


def _frozen(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _frozen(item) for key, item in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_frozen(item) for item in value)
    if isinstance(value, str):
        return str(value)  # a plain string, not the YAML loader's own kind
    return value


@dataclass(frozen=True, slots=True)
class DeviceTemplate:
    """A checked device file, read-only: its layers as the file gives them, each mapping and
    list frozen."""

    id: str
    name_key: str
    protocol: str
    behaviour: Mapping[str, Any]
    routes: tuple[Mapping[str, Any], ...]

    @property
    def route_ids(self) -> tuple[str, ...]:
        return tuple(str(route["id"]) for route in self.routes)

    def route(self, route_id: str) -> Mapping[str, Any] | None:
        return next((route for route in self.routes if route["id"] == route_id), None)


def template_from(data: Mapping[str, Any]) -> DeviceTemplate:
    """The template a checked file gives (``problems`` found none)."""
    frozen = _frozen(data)
    return DeviceTemplate(
        id=frozen["id"],
        name_key=frozen["name_key"],
        protocol=frozen["protocol"],
        behaviour=frozen.get("behaviour", MappingProxyType({})),
        routes=frozen["access"],
    )


# A route's id, as a file's must be: the connection an entry stores (T10). The code knows only the
# routes it names itself; every other is known by its file alone, so a stored one that could be a
# route's id is read whether or not a checked file gives it — one none gives monitors only.
ROUTE_ID = re.compile(r"[a-z][a-z0-9_]*")


def is_route_id(value: object) -> TypeIs[str]:
    """Whether a stored connection is a route's id — given by a checked file or not (T10)."""
    return isinstance(value, str) and ROUTE_ID.fullmatch(value) is not None


def text_keys(template: DeviceTemplate) -> tuple[str, ...]:
    """Every translation key the template names: its name, each route's hint and each known
    limit's text."""
    hints = (_map(route.get("texts")).get("hint") for route in template.routes)
    limits = _map(template.behaviour.get("safety")).get("known_limits") or ()
    return (
        template.name_key,
        *(str(hint) for hint in hints if hint),
        *(f"{LIMIT_TEXTS}.{limit}" for limit in limits),
    )


def stored_path_matches(route: Mapping[str, Any], write_path: object) -> bool:
    """Whether an entry's stored write path is the one the route's transport writes through;
    one that is not leaves the entry at monitoring (no write path stored: nothing to match)."""
    if write_path in (None, ""):
        return True
    kind = _map(route.get("transport")).get("type")
    return TRANSPORT_PATHS.get(str(kind)) == write_path


def listen_topics(
    route: Mapping[str, Any], setup: Mapping[str, str], signals: Iterable[str]
) -> dict[str, frozenset[str]]:
    """Each topic the route's device reports on, with the mapped signals a message on it
    reports: under the route's prefix, its setup fields filled in as given. None without a prefix
    or a field's value."""
    readings = _map(route.get("readings"))
    return heard_on(
        readings.get("listen_prefix"),
        listen_pairs(readings.get("listen")),
        setup,
        signals,
        listen_fields(readings.get("fields")),
    )


def listen_pairs(listen: object) -> tuple[tuple[str, str], ...]:
    """A route's ``readings.listen`` as pairs, in its order: each signal with its topic, and
    ``"*"`` with each JSON topic, whose message carries many signals at once."""
    pairs: list[tuple[str, str]] = []
    for key, topic in _map(listen).items():
        if isinstance(topic, str):
            pairs.append((str(key), str(topic)))
        elif isinstance(topic, list | tuple):
            pairs.extend((str(key), str(each)) for each in topic)
    return tuple(pairs)


def listen_fields(fields: object) -> dict[str, str]:
    """A route's ``readings.fields`` (I19.4), in its order: each signal's field in a message on
    the route's JSON topics."""
    return {str(key): name for key, name in _map(fields).items() if isinstance(name, str)}


def heard_on(
    prefix: object,
    pairs: Iterable[tuple[str, str]],
    setup: Mapping[str, str],
    signals: Iterable[str],
    fields: Mapping[str, str] | None = None,
) -> dict[str, frozenset[str]]:
    """Each topic heard for report times, with the mapped ``signals`` a message on it may
    report: under ``prefix``, its setup fields filled in as given — each signal's own topic; on
    a ``"*"`` topic (``listen_pairs``), a JSON one, each signal that has a field there
    (``fields``, I19.4), and none without one. None without a prefix or a field's value."""
    if not isinstance(prefix, str):
        return {}
    try:
        base = prefix.format_map({key: str(value) for key, value in setup.items()})
    except KeyError, ValueError:
        return {}
    wanted = frozenset(signals)
    by_field = wanted & frozenset(fields or {})
    found: dict[str, frozenset[str]] = {}
    for key, topic in pairs:
        if key == EVERY_SIGNAL:
            if by_field:
                found[f"{base}/{topic}"] = by_field
        elif key in wanted:
            found[f"{base}/{topic}"] = frozenset({key})
    return found


def suggested_keys(route: Mapping[str, Any]) -> dict[str, tuple[str, str]]:
    """For a route suggested by unique ID: each form field, with its entity's domain and the key
    that ends the unique ID its integration gives it."""
    suggest = _map(route.get("suggest"))
    if suggest.get("by") != BY_UNIQUE_ID:
        return {}
    return {
        str(field): (str(given["domain"]), str(given["key"]))
        for field, given in _map(suggest.get("keys")).items()
    }


def suggested_labels(route: Mapping[str, Any]) -> dict[str, str]:
    """For a route suggested by MQTT topic: each form field and the topic label it is suggested
    from — every signal listened to, and each extra field by the signal whose topic it reads."""
    suggest = _map(route.get("suggest"))
    if suggest.get("by") != BY_TOPIC:
        return {}
    listen = {
        key: str(topic)
        for key, topic in _map(_map(route.get("readings")).get("listen")).items()
        if key != EVERY_SIGNAL
    }
    keys = _map(suggest.get("keys")).items()
    extra = {str(field): listen[str(signal)] for field, signal in keys if str(signal) in listen}
    return listen | extra
