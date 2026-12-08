"""T3 of the device templates: the rules a device's file must meet (``core.device_template``),
each with a file it refuses, and the checked file as a read-only object. T6: the rules that keep
the safety layer to the code's mechanisms — each one's refused file too. T7: the rules that keep a
writer's commands, payloads and repeats to what the code's writers can do — each one's refused
file too. T8: the rules that keep the readings to the code's readers and never hide a reading —
each one's refused file too."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core import device_template as dt
from custom_components.vtherm_smart_boiler.core.limits import LOWEST_WATER_FLOOR

# Files as the loader's schema hands them over (its defaults filled in), one per kind of route.
GATEWAY: dict[str, Any] = {
    "schema_version": 1,
    "id": "gateway",
    "name_key": "selector.device_template.options.gateway",
    "protocol": "opentherm",
    "behaviour": {
        "topologies": ["gateway_standalone", "gateway_with_thermostat"],
        "setpoint": {
            "write_type": "expiring",
            "fixed": True,
            "expires_after_s": 60,
            "repeat_every_s": 30,
            "min_c": 8,
            "zero_releases": True,
        },
        "ch": {"write_type": "held", "fixed": True, "repeat_every_s": 30,
               "off_method": "gateway_flag"},
        "hand_back": {"method": "gateway_release", "confirmed_by": "separate_read_back"},
        "on_ha_stop": {"effect": "setpoint_lapses", "within_s": 60},
        "dhw": {"write": "none", "active_source": "status_bit", "enable_kept_by": "unknown",
                "flow_during_draw": "unknown"},
        "fault_details": {"needs_indication": True},
    },
    "access": [
        {
            "id": "by_service",
            "verified": "documents",
            "boiler_class": "flow_setpoint",
            "control_modes": ["full", "monitor"],
            "setup_fields": ["gateway_id"],
            "transport": {
                "type": "service",
                "domain": "gateway",
                "setpoint_command": "set_setpoint",
                "ch_command": "set_heating",
                "reachable_by": "read_back",
            },
            "gateway_source": "platform",
            "readings": {"report_mode": "periodic", "zero_rule": "gateway"},
            "suggest": {"by": "registry_unique_id",
                        "keys": {"flame": {"domain": "binary_sensor", "key": "flame_on"}}},
            "texts": {"hint": "selector.signal_hint.options.by_service"},
        },
        {
            "id": "by_mqtt",
            "integration": "mqtt",
            "verified": "none",
            "boiler_class": "flow_setpoint",
            "control_modes": ["full", "monitor"],
            "setup_fields": ["mqtt_top", "mqtt_node"],
            "transport": {
                "type": "mqtt",
                "command_topic": "{mqtt_top}/set/{mqtt_node}/{command}",
                "setpoint_command": "setpoint",
                "ch_command": "heating",
                "payloads": {"setpoint_decimals": 1, "ch_on": "1", "ch_off": "0"},
                "reachable_by": "read_back",
            },
            "gateway_source": "same_device",
            "readings": {
                "report_mode": "on_change",
                "heartbeat_s": 60,
                "zero_rule": "gateway",
                "listen_prefix": "{mqtt_top}/value/{mqtt_node}",
                "listen": {"flow": "Tflow", "dhw_setpoint": "Tdhwset"},
            },
            "suggest": {"by": "mqtt_topic", "keys": {"dhw_setpoint_control": "dhw_setpoint"}},
        },
    ],
}  # fmt: skip
EXPIRING_ENTITY: dict[str, Any] = {
    "schema_version": 1,
    "id": "lapsing",
    "name_key": "selector.connection.options.lapsing",
    "protocol": "ems",
    "behaviour": {
        "topologies": ["virtual"],
        "setpoint": {"write_type": "expiring", "fixed": True, "expires_after_s": 60,
                     "repeat_every_s": 30},
        "ch": {"write_type": "unknown", "off_method": "setpoint", "off_setpoint_c": 0,
               "falls_back_s": 60},
        "hand_back": {"method": "timeout", "timeout_s": 60, "confirmed_by": "entity_read_back"},
        "on_ha_stop": {"effect": "setpoint_lapses", "within_s": 60},
        "dhw": {"write": "none", "active_source": "entity", "enable_kept_by": "device",
                "flow_during_draw": "unknown"},
    },
    "access": [
        {
            "id": "lapsing",
            "integration": "mqtt",
            "verified": "documents",
            "boiler_class": "flow_setpoint",
            "control_modes": ["full", "monitor"],
            "setup_fields": ["ems_esp_base"],
            "transport": {"type": "entity"},
            "readings": {
                "report_mode": "periodic",
                "report_every_s": 10,
                "listen_prefix": "{ems_esp_base}",
                "listen": {"*": ["data", "data_dhw"]},
                "fields": {"flow": "flowtemp", "flame": "burner"},
            },
        }
    ],
}  # fmt: skip
ENTITY: dict[str, Any] = {
    "schema_version": 1,
    "id": "entity",
    "name_key": "selector.connection.options.entity",
    "protocol": "unknown",
    "behaviour": {
        "topologies": ["gateway_standalone", "gateway_with_thermostat", "virtual"],
        "setpoint": {"write_type": "unknown"},
        "ch": {"write_type": "unknown", "off_method": "switch"},
        "hand_back": {"confirmed_by": "entity_read_back"},
        "on_ha_stop": {"effect": "unknown"},
        "dhw": {"write": "none", "active_source": "entity", "enable_kept_by": "unknown",
                "flow_during_draw": "unknown"},
    },
    "access": [
        {
            "id": "entity",
            "verified": "none",
            "boiler_class": "by_mode",
            "control_modes": ["full", "monitor"],
            "transport": {"type": "entity"},
            "readings": {"report_mode": "unknown"},
        }
    ],
}  # fmt: skip
RELAY: dict[str, Any] = {
    "schema_version": 1,
    "id": "relay",
    "name_key": "selector.connection.options.relay",
    "protocol": "on_off",
    "behaviour": {
        "ch": {"off_method": "relay"},
        "hand_back": {"method": "relay_rest", "confirmed_by": "relay_state"},
        "on_ha_stop": {"effect": "stays"},
        "dhw": {"write": "none", "active_source": "none", "enable_kept_by": "unknown",
                "flow_during_draw": "unknown"},
    },
    "access": [
        {
            "id": "relay",
            "verified": "simulator",
            "boiler_class": "on_off",
            "control_modes": ["on_off", "monitor"],
            "transport": {"type": "relay"},
            "readings": {"report_mode": "unknown"},
        }
    ],
}  # fmt: skip
READ_ONLY: dict[str, Any] = {
    "schema_version": 1,
    "id": "read_only",
    "name_key": "selector.connection.options.read_only",
    "protocol": "unknown",
    "behaviour": {"dhw": {"write": "none", "active_source": "entity", "enable_kept_by": "unknown",
                          "flow_during_draw": "unknown"}},
    "access": [
        {
            "id": "read_only",
            "verified": "none",
            "boiler_class": "read_only",
            "control_modes": ["monitor"],
            "transport": {"type": "none"},
            "readings": {"report_mode": "unknown"},
        }
    ],
}  # fmt: skip
VALID = {
    "gateway": GATEWAY,
    "expiring_entity": EXPIRING_ENTITY,
    "entity": ENTITY,
    "relay": RELAY,
    "read_only": READ_ONLY,
}


@pytest.mark.parametrize("name", VALID)
def test_each_kind_of_route_passes(name: str) -> None:
    assert dt.problems(VALID[name]) == []


def _rules(base: dict[str, Any], change: Callable[[dict[str, Any]], None]) -> set[str]:
    data = copy.deepcopy(base)
    change(data)
    return {problem.split(":")[0] for problem in dt.problems(data)}


def _set(path: str, value: Any) -> Callable[[dict[str, Any]], None]:
    """A change: the value at a dotted path (a number: an item of a list); ``None`` removes it."""

    def change(data: dict[str, Any]) -> None:
        *parents, last = path.split(".")
        node: Any = data
        for part in parents:
            node = node[int(part)] if part.isdigit() else node[part]
        if value is None:
            del node[last]
        else:
            node[last] = value

    return change


def _both(*changes: Callable[[dict[str, Any]], None]) -> Callable[[dict[str, Any]], None]:
    def change(data: dict[str, Any]) -> None:
        for each in changes:
            each(data)

    return change


BEHAVIOUR = "behaviour"
SETPOINT = "behaviour.setpoint"
CH = "behaviour.ch"
HAND_BACK = "behaviour.hand_back"
ROUTE = "access.0"
MQTT = "access.1"

# Each rule, and files it refuses: the base, the change.
REFUSED: list[tuple[str, dict[str, Any], Callable[[dict[str, Any]], None]]] = [
    # Write types only expiring or held: "unknown" leaves it to the user, never fixed.
    (dt.WRITE_TYPE_NOT_ALLOWED, GATEWAY, _set(f"{SETPOINT}.write_type", "persistent")),
    (dt.WRITE_TYPE_NOT_ALLOWED, ENTITY, _set(f"{CH}.write_type", "persistent")),
    (dt.WRITE_TYPE_NOT_ALLOWED, ENTITY, _set(f"{SETPOINT}.fixed", True)),
    (dt.WRITE_TYPE_NOT_ALLOWED, ENTITY, _set(f"{SETPOINT}.write_type", "stored")),
    # A lapsing value: its lapse and repeat given, at least two repeats per lapse.
    (dt.EXPIRING_NEEDS_TIMING, EXPIRING_ENTITY, _set(f"{SETPOINT}.expires_after_s", None)),
    (dt.EXPIRING_NEEDS_TIMING, EXPIRING_ENTITY, _set(f"{SETPOINT}.repeat_every_s", None)),
    (dt.REPEAT_TOO_SLOW, GATEWAY, _set(f"{SETPOINT}.repeat_every_s", 31)),
    (dt.REPEAT_TOO_FAST, GATEWAY, _set(f"{CH}.repeat_every_s", 5)),
    # T7: a held value goes out again no less often than the code refreshes one.
    (dt.REPEAT_TOO_SLOW, ENTITY, _set(SETPOINT, {"write_type": "held", "repeat_every_s": 301})),
    (dt.REPEAT_TOO_SLOW, GATEWAY, _set(f"{CH}.repeat_every_s", 3600)),
    # 0 as the release: the device's lowest lapsing value given.
    (dt.ZERO_RELEASE_NEEDS_MIN, GATEWAY, _set(f"{SETPOINT}.min_c", None)),
    (dt.ZERO_RELEASE_NEEDS_MIN, ENTITY, _set(f"{SETPOINT}.zero_releases", True)),
    # T6: the device's lowest lapsing value never above the lowest water temperature control
    # may hold, so control's own writes are never refused by it.
    (dt.MIN_ABOVE_LOWEST_WATER, GATEWAY, _set(f"{SETPOINT}.min_c", 10.5)),
    # T6: the gateway's release ends with CS=0, after CH=1 (the code's order): the device must
    # take 0 as its release.
    (dt.RELEASE_NEEDS_ZERO, GATEWAY, _set(f"{SETPOINT}.zero_releases", False)),
    (dt.RELEASE_NEEDS_ZERO, GATEWAY, _set(f"{SETPOINT}.zero_releases", None)),
    # A timeout hand-back needs an expiring setpoint, and a timeout the code takes.
    (dt.TIMEOUT_NEEDS_EXPIRING, ENTITY, _set(HAND_BACK, {"method": "timeout", "timeout_s": 60,
                                                        "confirmed_by": "entity_read_back"})),
    (dt.TIMEOUT_OUT_OF_BOUNDS, EXPIRING_ENTITY, _set(f"{HAND_BACK}.timeout_s", 30)),
    (dt.TIMEOUT_OUT_OF_BOUNDS, EXPIRING_ENTITY, _set(f"{HAND_BACK}.timeout_s", 3601)),
    (dt.TIMEOUT_OUT_OF_BOUNDS, EXPIRING_ENTITY, _set(f"{HAND_BACK}.timeout_s", None)),
    # "Off" as a low setpoint only where the device falls back by itself, its setpoint lapsing.
    (dt.OFF_SETPOINT_NEEDS_FALL_BACK, EXPIRING_ENTITY, _set(f"{CH}.falls_back_s", None)),
    (dt.OFF_SETPOINT_NEEDS_FALL_BACK, EXPIRING_ENTITY, _set(f"{CH}.off_setpoint_c", None)),
    (dt.OFF_SETPOINT_NEEDS_FALL_BACK, ENTITY, _set(CH, {"write_type": "unknown", "off_method":
                                                        "setpoint", "off_setpoint_c": 0})),
    (dt.OFF_SETPOINT_NEEDS_FALL_BACK, ENTITY, _set(f"{CH}.falls_back_s", 60)),
    # T6: "off" always below any water control asks for heating.
    (dt.OFF_SETPOINT_TOO_HIGH, EXPIRING_ENTITY, _set(f"{CH}.off_setpoint_c", LOWEST_WATER_FLOOR)),
    (dt.OFF_SETPOINT_TOO_HIGH, EXPIRING_ENTITY, _set(f"{CH}.off_setpoint_c", 60)),
    # T6: the device leaves "off" by itself no later than its setpoint lapses.
    (dt.FALL_BACK_WITHIN_EXPIRY, EXPIRING_ENTITY, _set(f"{CH}.falls_back_s", 61)),
    (dt.FALL_BACK_WITHIN_EXPIRY, EXPIRING_ENTITY, _set(f"{CH}.falls_back_s", 86400)),
    (dt.FALL_BACK_WITHIN_EXPIRY, EXPIRING_ENTITY, _set(f"{SETPOINT}.expires_after_s", None)),
    # A gateway flag as "off" needs the gateway's release and the thermostat terminals asked.
    (dt.GATEWAY_FLAG_NEEDS_RELEASE, GATEWAY, _set(f"{HAND_BACK}.method", "value")),
    (dt.GATEWAY_FLAG_NEEDS_TERMINALS, GATEWAY, _set(f"{BEHAVIOUR}.topologies", ["virtual"])),
    (dt.GATEWAY_FLAG_NEEDS_TERMINALS, GATEWAY, _set(f"{BEHAVIOUR}.topologies", None)),
    # Hot water is never written through a connection.
    (dt.DHW_WRITE_NOT_NONE, ENTITY, _set(f"{BEHAVIOUR}.dhw.write", "setpoint")),
    (dt.DHW_WRITE_NOT_NONE, ENTITY, _set(f"{BEHAVIOUR}.dhw", None)),
    # What a stop of Home Assistant leads to agrees with how the setpoint is kept.
    (dt.HA_STOP_CONTRADICTS, ENTITY, _set(f"{BEHAVIOUR}.on_ha_stop.effect", "setpoint_lapses")),
    (dt.HA_STOP_CONTRADICTS, GATEWAY, _set(f"{BEHAVIOUR}.on_ha_stop.effect",
                                           "held_until_restart")),
    # One route per id.
    (dt.ROUTE_IDS_NOT_UNIQUE, GATEWAY, _set(f"{MQTT}.id", "by_service")),
    # Monitoring always offered; through a cloud, nothing else.
    (dt.MONITOR_NOT_OFFERED, ENTITY, _set(f"{ROUTE}.control_modes", ["full"])),
    (dt.CLOUD_ROUTE_CONTROLS, ENTITY, _set(f"{ROUTE}.link", "cloud")),
    (dt.CLOUD_ROUTE_CONTROLS, READ_ONLY, _both(_set(f"{ROUTE}.link", "cloud"),
                                               _set(f"{ROUTE}.transport.type", "entity"))),
    # What a route offers suits how it writes.
    (dt.MODES_NOT_FOR_TRANSPORT, READ_ONLY, _set(f"{ROUTE}.control_modes", ["full", "monitor"])),
    (dt.MODES_NOT_FOR_TRANSPORT, RELAY, _set(f"{ROUTE}.boiler_class", "flow_setpoint")),
    (dt.MODES_NOT_FOR_TRANSPORT, ENTITY, _set(f"{ROUTE}.control_modes", ["on_off", "monitor"])),
    (dt.MODES_NOT_FOR_TRANSPORT, ENTITY, _set(f"{ROUTE}.boiler_class", "read_only")),
    # Control needs its behaviour.
    (dt.CONTROL_NEEDS_BEHAVIOUR, ENTITY, _set(HAND_BACK, None)),
    (dt.CONTROL_NEEDS_BEHAVIOUR, ENTITY, _set(f"{BEHAVIOUR}.setpoint", None)),
    (dt.CONTROL_NEEDS_BEHAVIOUR, RELAY, _set(f"{HAND_BACK}.method", "value")),
    # A gateway's or a relay's own mechanism only through its own writer.
    (dt.MECHANISM_NOT_FOR_TRANSPORT, ENTITY, _set(f"{HAND_BACK}.confirmed_by",
                                                  "separate_read_back")),
    (dt.MECHANISM_NOT_FOR_TRANSPORT, ENTITY, _set(f"{ROUTE}.transport.reachable_by",
                                                  "read_back")),
    (dt.MECHANISM_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{ROUTE}.transport", {"type": "entity"})),
    # T6: and a gateway's writer only with its own: off by its flag, its release, its read-back.
    (dt.MECHANISM_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{CH}.off_method", "switch")),
    (dt.MECHANISM_NOT_FOR_TRANSPORT, GATEWAY, _both(_set(f"{CH}.off_method", "setpoint"),
                                                    _set(f"{CH}.off_setpoint_c", 0),
                                                    _set(f"{CH}.falls_back_s", 60))),
    (dt.MECHANISM_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{HAND_BACK}.confirmed_by",
                                                   "entity_read_back")),
    # T6: only a read-back confirms a hand-back — a command's return proves nothing.
    (dt.CONFIRMATION_NEEDS_READ_BACK, ENTITY, _set(f"{HAND_BACK}.confirmed_by", "none")),
    (dt.CONFIRMATION_NEEDS_READ_BACK, EXPIRING_ENTITY, _set(f"{HAND_BACK}.confirmed_by", "none")),
    (dt.CONFIRMATION_NEEDS_READ_BACK, GATEWAY, _set(f"{HAND_BACK}.confirmed_by", "none")),
    (dt.CONFIRMATION_NEEDS_READ_BACK, RELAY, _set(f"{HAND_BACK}.confirmed_by", "none")),
    # T5: a tick the user must confirm is asked on the writable entity's form, and only there.
    (dt.MECHANISM_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{BEHAVIOUR}.safety",
                                                   {"must_confirm": ["esphome_safe_start"]})),
    (dt.MECHANISM_NOT_FOR_TRANSPORT, RELAY, _set(f"{BEHAVIOUR}.safety",
                                                 {"must_confirm": ["esphome_safe_start"]})),
    # The topologies a writer can control with (P-44).
    (dt.TOPOLOGY_NOT_FOR_TRANSPORT, ENTITY, _set(f"{BEHAVIOUR}.topologies", [])),
    (dt.TOPOLOGY_NOT_FOR_TRANSPORT, RELAY, _set(f"{BEHAVIOUR}.topologies", ["virtual"])),
    # A writer's commands given, and only its own.
    (dt.TRANSPORT_INCOMPLETE, GATEWAY, _set(f"{ROUTE}.transport.ch_command", None)),
    (dt.TRANSPORT_INCOMPLETE, GATEWAY, _set(f"{MQTT}.transport.payloads", None)),
    (dt.TRANSPORT_INCOMPLETE, ENTITY, _set(f"{ROUTE}.transport.domain", "number")),
    # T7: a gateway's own write types — CS lapses, CH= is held — and CH= goes out again with
    # every CS repeat, so a gateway reset loses "off" for one repeat at most.
    (dt.GATEWAY_WRITE_TYPES, GATEWAY, _set(f"{SETPOINT}.write_type", "held")),
    (dt.GATEWAY_WRITE_TYPES, GATEWAY, _set(CH, {"write_type": "expiring", "expires_after_s": 60,
                                                "repeat_every_s": 30,
                                                "off_method": "gateway_flag"})),
    (dt.GATEWAY_WRITE_TYPES, GATEWAY, _set(f"{CH}.repeat_every_s", 60)),
    (dt.GATEWAY_WRITE_TYPES, GATEWAY, _set(f"{CH}.repeat_every_s", None)),
    (dt.GATEWAY_WRITE_TYPES, GATEWAY, _set(f"{BEHAVIOUR}.ch", None)),
    # T7: a gateway's writes count only while its read-back is there — its commands return
    # proving nothing.
    (dt.MECHANISM_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{ROUTE}.transport.reachable_by", "none")),
    (dt.MECHANISM_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{MQTT}.transport.reachable_by", None)),
    # T7: a gateway's writer has the setup fields it writes with: the gateway's ID for a
    # service, the top topic and the node for MQTT.
    (dt.WRITER_NEEDS_SETUP_FIELDS, GATEWAY, _set(f"{ROUTE}.setup_fields", [])),
    (dt.WRITER_NEEDS_SETUP_FIELDS, GATEWAY, _set(f"{ROUTE}.setup_fields", ["mqtt_top"])),
    (dt.WRITER_NEEDS_SETUP_FIELDS, GATEWAY, _set(f"{MQTT}.setup_fields", ["mqtt_top"])),
    # T7: the payloads write every setpoint the guard allows, to a tenth of a kelvin, and tell
    # heating on from off.
    (dt.PAYLOADS_CANNOT_WRITE, GATEWAY, _set(f"{MQTT}.transport.payloads.setpoint_decimals", 0)),
    (dt.PAYLOADS_CANNOT_WRITE, GATEWAY, _set(f"{MQTT}.transport.payloads.ch_off", "1")),
    # A topic names the route's own setup fields, and nothing else.
    (dt.TOPIC_FIELD_UNKNOWN, GATEWAY, _set(f"{MQTT}.transport.command_topic",
                                           "{mqtt_top}/set/{node}/{command}")),
    (dt.TOPIC_FIELD_UNKNOWN, GATEWAY, _set(f"{MQTT}.transport.command_topic",
                                           "{mqtt_top}/set/{mqtt_node}")),
    (dt.TOPIC_FIELD_UNKNOWN, GATEWAY, _set(f"{MQTT}.transport.command_topic",
                                           "{mqtt_top!r}/{command}")),
    (dt.TOPIC_FIELD_UNKNOWN, GATEWAY, _set(f"{MQTT}.transport.command_topic",
                                           "{mqtt_top/{command}")),
    # T7: a command topic names only the fields the MQTT writer fills in, and the command.
    (dt.TOPIC_FIELD_UNKNOWN, GATEWAY, _both(
        _set(f"{MQTT}.setup_fields", ["mqtt_top", "mqtt_node", "gateway_id"]),
        _set(f"{MQTT}.transport.command_topic", "{gateway_id}/{mqtt_node}/{command}"))),
    (dt.TOPIC_FIELD_UNKNOWN, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.listen_prefix", "{base}")),
    # What a route listens to: under a prefix, by signal, or every signal at once.
    (dt.LISTEN_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.listen_prefix", None)),
    (dt.LISTEN_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.listen", None)),
    (dt.LISTEN_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.listen", {"*": "data"})),
    (dt.LISTEN_INVALID, GATEWAY, _set(f"{MQTT}.readings.listen.flowing", "Tflow")),
    # Suggestions by a finder the code has, from what it can read.
    (dt.SUGGEST_INVALID, GATEWAY, _set(f"{MQTT}.suggest.keys", {"dhw_setpoint_control": "flame"})),
    (dt.SUGGEST_INVALID, GATEWAY, _set(f"{ROUTE}.suggest.keys", {})),
    (dt.SUGGEST_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.suggest", {"by": "mqtt_topic"})),
    (dt.SUGGEST_INVALID, ENTITY, _set(f"{ROUTE}.suggest", {"keys": {"flame": "flame"}})),
    (dt.SUGGEST_INVALID, ENTITY, _set(f"{ROUTE}.suggest", {"by": "guess"})),
    # T8: the gateway's own entities told only on a gateway's route, the way its writer reads
    # them — the integration's by their platform, the firmware's MQTT ones by their device.
    (dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{ROUTE}.gateway_source", "same_device")),
    (dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{ROUTE}.gateway_source", None)),
    (dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{MQTT}.gateway_source", "platform")),
    (dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT, GATEWAY, _set(f"{MQTT}.gateway_source", "none")),
    (dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT, ENTITY, _set(f"{ROUTE}.gateway_source", "same_device")),
    (dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT, READ_ONLY, _set(f"{ROUTE}.gateway_source", "platform")),
    # T8: theirs, and only theirs, read 0 as unknown — the gateway's after a reset.
    (dt.ZERO_RULE_NOT_FOR_SOURCE, GATEWAY, _set(f"{MQTT}.readings.zero_rule", "none")),
    (dt.ZERO_RULE_NOT_FOR_SOURCE, GATEWAY, _set(f"{ROUTE}.readings.zero_rule", None)),
    (dt.ZERO_RULE_NOT_FOR_SOURCE, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.zero_rule",
                                                        "gateway")),
    # T8: their fault flags count only with the fault indication on; nobody else's wait for it.
    (dt.FAULT_GATE_NOT_FOR_SOURCE, GATEWAY, _set(f"{BEHAVIOUR}.fault_details",
                                                 {"needs_indication": False})),
    (dt.FAULT_GATE_NOT_FOR_SOURCE, GATEWAY, _set(f"{BEHAVIOUR}.fault_details", None)),
    (dt.FAULT_GATE_NOT_FOR_SOURCE, ENTITY, _set(f"{BEHAVIOUR}.fault_details",
                                                {"needs_indication": True})),
    # T8: report times heard through Home Assistant's MQTT, one topic each, for every signal
    # the route suggests.
    (dt.LISTEN_NOT_MQTT, EXPIRING_ENTITY, _set(f"{ROUTE}.integration", "esphome")),
    (dt.LISTEN_NOT_MQTT, EXPIRING_ENTITY, _set(f"{ROUTE}.integration", None)),
    (dt.LISTEN_WILDCARD, GATEWAY, _set(f"{MQTT}.readings.listen.flow", "#")),
    (dt.LISTEN_WILDCARD, GATEWAY, _set(f"{MQTT}.readings.listen_prefix",
                                       "{mqtt_top}/+/{mqtt_node}")),
    (dt.LISTEN_WILDCARD, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.listen", {"*": ["data/#"]})),
    (dt.LISTEN_MISSES_SUGGESTED, GATEWAY, _set(f"{MQTT}.suggest.keys", {"flame": "flow"})),
    (dt.LISTEN_MISSES_SUGGESTED, GATEWAY, _set(f"{MQTT}.suggest", {
        "by": "registry_unique_id",
        "keys": {"flame": {"domain": "binary_sensor", "key": "flame_on"}}})),
    # I19.4: on a JSON topic, a signal suggested is heard only where its field is given.
    (dt.LISTEN_MISSES_SUGGESTED, EXPIRING_ENTITY, _set(f"{ROUTE}.suggest", {
        "by": "registry_unique_id",
        "keys": {"pressure": {"domain": "sensor", "key": "pressure"}}})),
    # I19.4: a JSON topic's signals each have their field in its messages: the fields given,
    # each a signal's, each a name, one signal's each; and only JSON topics on that route.
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields", None)),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields", {})),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields", ["flowtemp"])),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields.flowing",
                                                     "flowtemp")),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields.flow", "")),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields.flow", "  ")),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields.flow", 40)),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.fields.flow", "burner")),
    (dt.LISTEN_FIELDS_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.listen.flow", "flow")),
    # I19.4: a topic with one value per signal reads no field — a plain-topic route gives none.
    (dt.FIELDS_NEED_JSON_TOPIC, GATEWAY, _set(f"{MQTT}.readings.fields", {"flow": "Tflow"})),
    (dt.FIELDS_NEED_JSON_TOPIC, GATEWAY, _set(f"{ROUTE}.readings.fields", {"flow": "flow"})),
    # T8: a listen prefix names only the topics an entry stores.
    (dt.TOPIC_FIELD_UNKNOWN, GATEWAY, _both(
        _set(f"{MQTT}.setup_fields", ["mqtt_top", "mqtt_node", "gateway_id"]),
        _set(f"{MQTT}.readings.listen_prefix", "{gateway_id}/value/{mqtt_node}"))),
    # T8: a rhythm freshness can judge: a period where the device reports periodically, a
    # heartbeat where it reports changes, each at most half the freshness cap.
    (dt.REPORT_RHYTHM_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.report_every_s", 901)),
    (dt.REPORT_RHYTHM_INVALID, GATEWAY, _set(f"{MQTT}.readings.heartbeat_s", 3600)),
    (dt.REPORT_RHYTHM_INVALID, EXPIRING_ENTITY, _set(f"{ROUTE}.readings.heartbeat_s", 60)),
    (dt.REPORT_RHYTHM_INVALID, GATEWAY, _set(f"{MQTT}.readings.report_every_s", 10)),
    # T8: the "never repeats" warning for its route's own platform, one the plugin has the text
    # for, and never sooner than that text says.
    (dt.REPEAT_WARNING_INVALID, ENTITY, _set(f"{ROUTE}.readings.repeat_warning",
                                             {"platform": "esphome", "after_s": 21600})),
    (dt.REPEAT_WARNING_INVALID, ENTITY, _both(
        _set(f"{ROUTE}.integration", "esphome"),
        _set(f"{ROUTE}.readings.repeat_warning", {"platform": "esphome", "after_s": 3600}))),
    (dt.REPEAT_WARNING_INVALID, ENTITY, _both(
        _set(f"{ROUTE}.integration", "zha"),
        _set(f"{ROUTE}.readings.repeat_warning", {"platform": "zha", "after_s": 21600}))),
]  # fmt: skip


@pytest.mark.parametrize(("rule", "base", "change"), REFUSED)
def test_each_rule_refuses_a_file(
    rule: str, base: dict[str, Any], change: Callable[[dict[str, Any]], None]
) -> None:
    assert rule in _rules(base, change)


def test_every_rule_has_a_refused_file() -> None:
    assert set(dt.RULES) == {rule for rule, _base, _change in REFUSED}
    assert len(set(dt.RULES)) == len(dt.RULES)


def test_a_problem_says_where() -> None:
    data = copy.deepcopy(GATEWAY)
    data["behaviour"]["setpoint"]["write_type"] = "persistent"
    assert "write_type_not_allowed: behaviour.setpoint.write_type" in dt.problems(data)


def test_the_cloud_route_of_a_known_device_may_monitor() -> None:
    """A route through a cloud is kept, for monitoring: no writer, monitoring only."""
    data = copy.deepcopy(GATEWAY)
    data["access"].append(
        {
            "id": "by_cloud",
            "link": "cloud",
            "verified": "none",
            "boiler_class": "flow_setpoint",
            "control_modes": ["monitor"],
            "transport": {"type": "none"},
            "readings": {"report_mode": "unknown"},
        }
    )
    assert dt.problems(data) == []


def test_a_tick_is_asked_where_the_route_writes_through_an_entity() -> None:
    """T5: the writable entity's form asks each tick; a route that only monitors asks none, so
    its ticks hold nothing up."""
    data = copy.deepcopy(ENTITY)
    data["behaviour"]["safety"] = {"must_confirm": sorted(dt.CONFIRMATIONS)}
    assert dt.problems(data) == []
    data = copy.deepcopy(READ_ONLY)
    data["behaviour"]["safety"] = {"must_confirm": sorted(dt.CONFIRMATIONS)}
    assert dt.problems(data) == []
    assert dt.CONFIRMATIONS == {"esphome_safe_start"}


@pytest.mark.parametrize("min_c", [5, 8, LOWEST_WATER_FLOOR])
def test_a_lowest_lapsing_setpoint_up_to_the_lowest_water_passes(min_c: float) -> None:
    """T6: a file gives the device's lowest lapsing setpoint up to the lowest water temperature
    control may hold; below the gateway writers' own floor it changes nothing there (the floor
    is the code's, ``transport.writers``)."""
    data = copy.deepcopy(GATEWAY)
    data["behaviour"]["setpoint"]["min_c"] = min_c
    assert dt.problems(data) == []


@pytest.mark.parametrize(("off_c", "falls_back_s"), [(0, 60), (5, 30), (9.5, 60)])
def test_an_off_setpoint_below_the_lowest_water_falling_back_in_time_passes(
    off_c: float, falls_back_s: float
) -> None:
    """T6: "off" as the device's own setpoint below 10 °C, left by itself no later than the
    setpoint lapses."""
    data = copy.deepcopy(EXPIRING_ENTITY)
    data["behaviour"]["ch"].update(off_setpoint_c=off_c, falls_back_s=falls_back_s)
    assert dt.problems(data) == []


def test_a_route_that_only_monitors_needs_no_confirmation() -> None:
    """T6: nothing is handed back where nothing is written."""
    data = copy.deepcopy(ENTITY)
    data["behaviour"]["hand_back"]["confirmed_by"] = "none"
    data["access"][0]["control_modes"] = ["monitor"]
    assert dt.problems(data) == []


def test_a_writer_within_the_codes_limits_passes() -> None:
    """T7: a faster ``CH=`` than ``CS``, a held refresh up to the code's, two decimals in a
    payload, any on and off words that differ, a gateway route that only monitors — with the
    gateway's own mechanisms (I19.8)."""
    data = copy.deepcopy(GATEWAY)
    data["behaviour"]["ch"]["repeat_every_s"] = 20
    data["access"][1]["transport"]["payloads"] = {
        "setpoint_decimals": 2,
        "ch_on": "on",
        "ch_off": "off",
    }
    data["access"][0]["control_modes"] = ["monitor"]
    assert dt.problems(data) == []
    data = copy.deepcopy(ENTITY)
    data["behaviour"]["setpoint"] = {"write_type": "held", "repeat_every_s": 300}
    assert dt.problems(data) == []
    assert dt.SETPOINT_DECIMALS == 1
    assert dt.WRITER_SETUP_FIELDS == {
        "service": {"gateway_id"},
        "mqtt": {"mqtt_top", "mqtt_node"},
    }
    assert dt.COMMAND_TOPIC_FIELDS == dt.WRITER_SETUP_FIELDS["mqtt"]


MONITORING_RELAY_ROUTE: dict[str, Any] = {
    "id": "by_relay",
    "verified": "none",
    "boiler_class": "on_off",
    "control_modes": ["monitor"],
    "transport": {"type": "relay"},
    "readings": {"report_mode": "unknown"},
}
ENTITY_HAND_BACK = {"method": "value", "confirmed_by": "entity_read_back"}
RELAY_HAND_BACK = {"method": "relay_rest", "confirmed_by": "relay_state"}
MONITOR_ONLY = ["monitor"]


def _mixed(data: dict[str, Any]) -> None:
    """The entity's route controls; a relay's route beside it only monitors."""
    data["access"].append(copy.deepcopy(MONITORING_RELAY_ROUTE))


@pytest.mark.parametrize(
    ("base", "change", "where"),
    [
        # A gateway's routes that only monitor, with an entity's hand-back or its read-back.
        (GATEWAY, _both(_set(f"{ROUTE}.control_modes", MONITOR_ONLY),
                        _set(f"{MQTT}.control_modes", MONITOR_ONLY),
                        _set(f"{CH}.off_method", "switch"),
                        _set(HAND_BACK, ENTITY_HAND_BACK)), ["access[0]", "access[1]"]),
        (GATEWAY, _both(_set(f"{ROUTE}.control_modes", MONITOR_ONLY),
                        _set(f"{MQTT}.control_modes", MONITOR_ONLY),
                        _set(f"{HAND_BACK}.confirmed_by", "entity_read_back")),
         ["access[0]", "access[1]"]),
        # A relay's route that only monitors, beside an entity's that controls.
        (ENTITY, _mixed, ["access[1]"]),
        # A relay's route that only monitors, with an entity's way to stop and hand back.
        (RELAY, _both(_set(f"{ROUTE}.control_modes", MONITOR_ONLY),
                      _set(f"{CH}.off_method", "switch"),
                      _set(HAND_BACK, {"confirmed_by": "entity_read_back"})), ["access[0]"]),
        # An entity's route that only monitors, with a relay's or a gateway's mechanisms.
        (ENTITY, _both(_set(f"{ROUTE}.control_modes", MONITOR_ONLY),
                       _set(f"{CH}.off_method", "relay"),
                       _set(HAND_BACK, RELAY_HAND_BACK)), ["access[0]"]),
        (ENTITY, _both(_set(f"{ROUTE}.control_modes", MONITOR_ONLY),
                       _set(f"{HAND_BACK}.confirmed_by", "separate_read_back")), ["access[0]"]),
    ],
)  # fmt: skip
def test_a_route_that_writes_keeps_to_its_writers_mechanisms_while_it_only_monitors(
    base: dict[str, Any], change: Callable[[dict[str, Any]], None], where: list[str]
) -> None:
    """I19.8: a route whose transport writes is held to its writer's mechanisms even where it
    only monitors — a hand-back owed goes out, and is judged, through its write path by the
    file's safety layer (``control_config.safety_for``). A gateway's route only with the
    gateway's flag, release and read-back, a relay's only with the relay's, an entity's with
    neither: another device's hand-back is refused, and so is the file."""
    data = copy.deepcopy(base)
    change(data)
    assert dt.problems(data) == [f"{dt.MECHANISM_NOT_FOR_TRANSPORT}: {each}" for each in where]


@pytest.mark.parametrize(
    ("base", "change"),
    [
        # A route that writes nothing hands nothing back: its mechanisms are not checked.
        (READ_ONLY, _both(_set(f"{BEHAVIOUR}.ch", {"off_method": "relay"}),
                          _set(HAND_BACK, RELAY_HAND_BACK))),
        (READ_ONLY, _set(HAND_BACK, {"confirmed_by": "separate_read_back"})),
        # Routes that only monitor, each with its own writer's mechanisms.
        (GATEWAY, _both(_set(f"{ROUTE}.control_modes", MONITOR_ONLY),
                        _set(f"{MQTT}.control_modes", MONITOR_ONLY))),
        (RELAY, _set(f"{ROUTE}.control_modes", MONITOR_ONLY)),
        (ENTITY, _set(f"{ROUTE}.control_modes", MONITOR_ONLY)),
    ],
)  # fmt: skip
def test_a_route_that_only_monitors_with_its_own_mechanisms_passes(
    base: dict[str, Any], change: Callable[[dict[str, Any]], None]
) -> None:
    """I19.8, the negative: the check reaches no further than the routes that write."""
    data = copy.deepcopy(base)
    change(data)
    assert dt.problems(data) == []


def test_the_mechanisms_the_code_has() -> None:
    """T6: the words of the safety layer the code acts on, each one the format has."""
    assert {dt.SWITCH_OFF, dt.GATEWAY_FLAG, dt.OFF_BY_SETPOINT, dt.RELAY_OFF} == dt.OFF_METHODS
    assert {dt.GATEWAY_RELEASE, dt.RELAY_REST} <= dt.HAND_BACK_METHODS
    assert {dt.SEPARATE_READ_BACK, dt.ENTITY_READ_BACK, dt.RELAY_STATE, dt.NOT_CONFIRMED} == (
        dt.CONFIRMED_BY
    )


def test_the_template_is_read_only() -> None:
    template = dt.template_from(GATEWAY)
    assert template.id == "gateway"
    assert template.protocol == "opentherm"
    assert template.route_ids == ("by_service", "by_mqtt")
    route = template.route("by_mqtt")
    assert route is not None
    assert route["transport"]["payloads"]["ch_on"] == "1"
    assert template.route("nowhere") is None
    assert template.behaviour["topologies"] == ("gateway_standalone", "gateway_with_thermostat")
    with pytest.raises(TypeError):
        template.behaviour["setpoint"]["min_c"] = 0  # type: ignore[index]
    assert dt.template_from(READ_ONLY).behaviour["dhw"]["write"] == "none"
    bare = {key: value for key, value in READ_ONLY.items() if key != "behaviour"}
    assert dt.template_from(bare).behaviour == {}


def test_the_texts_a_template_names() -> None:
    assert dt.text_keys(dt.template_from(GATEWAY)) == (
        "selector.device_template.options.gateway",
        "selector.signal_hint.options.by_service",
    )


def test_the_known_limits_are_texts_too() -> None:
    """Each known limit is a text the forms show, in the file's order (the owner's choice of
    2026-12-05)."""
    data = copy.deepcopy(GATEWAY)
    data["behaviour"]["safety"] = {"known_limits": ["read_back_is_echo", "slow_reset"]}
    assert dt.text_keys(dt.template_from(data))[-2:] == (
        f"{dt.LIMIT_TEXTS}.read_back_is_echo",
        f"{dt.LIMIT_TEXTS}.slow_reset",
    )
    assert dt.LIMIT_TEXTS == "selector.known_limit.options"


@pytest.mark.parametrize(
    ("stored", "is_route"),
    [
        ("opentherm_gw", True),
        ("esphome", True),
        ("a_route_no_file_gives", True),  # a later version's, or one whose file went
        ("route2", True),
        ("", False),
        ("Relay", False),
        ("2nd_route", False),
        ("_route", False),
        ("other-entity", False),
        ("a route", False),
        ("relay\n", False),
        (42, False),
        (None, False),
        (["relay"], False),
    ],
)
def test_a_stored_connection_is_a_routes_id_where_it_could_be_one(
    stored: object, is_route: bool
) -> None:
    """T10: what a stored connection can be — a route's id, as a file's must be, whether or not
    a checked file gives it; anything else is no route at all."""
    assert dt.is_route_id(stored) is is_route


@pytest.mark.parametrize(
    ("kind", "stored", "matches"),
    [
        ("service", "opentherm_gw", True),
        ("mqtt", "otgw_mqtt", True),
        ("entity", "entity", True),
        ("relay", "relay", True),
        ("entity", "opentherm_gw", False),
        ("service", "entity", False),
        ("none", "entity", False),
        ("relay", None, True),
        ("none", "", True),
    ],
)
def test_a_stored_write_path_matches_the_route(kind: str, stored: object, matches: bool) -> None:
    """One that does not leaves the entry at monitoring."""
    assert dt.stored_path_matches({"transport": {"type": kind}}, stored) is matches


def test_the_topics_a_route_listens_to() -> None:
    by_signal = GATEWAY["access"][1]
    setup = {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
    assert dt.listen_topics(by_signal, setup, ["flow", "flame"]) == {
        "OTGW/value/otgw-1/Tflow": frozenset({"flow"})
    }
    every = EXPIRING_ENTITY["access"][0]
    assert dt.listen_topics(every, {"ems_esp_base": "ems-esp"}, ["flow", "flame", "return"]) == {
        "ems-esp/data": frozenset({"flow", "flame"}),
        "ems-esp/data_dhw": frozenset({"flow", "flame"}),
    }  # I19.4: on a JSON topic, only the signals with a field — none for the return
    assert dt.listen_topics(every, {"ems_esp_base": "ems-esp"}, ["return"]) == {}
    assert dt.listen_topics(every, {"ems_esp_base": "ems-esp"}, []) == {}
    assert dt.listen_topics(by_signal, {"mqtt_top": "OTGW"}, ["flow"]) == {}  # no node
    assert dt.listen_topics(GATEWAY["access"][0], setup, ["flow"]) == {}  # no prefix


def test_the_topics_heard_from_pairs() -> None:
    """T8: the readings keep the topics as pairs in the file's order; the same topics heard."""
    pairs = dt.listen_pairs(EXPIRING_ENTITY["access"][0]["readings"]["listen"])
    assert pairs == (("*", "data"), ("*", "data_dhw"))
    assert dt.listen_pairs(GATEWAY["access"][1]["readings"]["listen"]) == (
        ("flow", "Tflow"),
        ("dhw_setpoint", "Tdhwset"),
    )
    assert dt.listen_pairs(None) == ()
    fields = {"flow": "flowtemp"}
    assert dt.heard_on("{ems_esp_base}", pairs, {"ems_esp_base": "e"}, ["flow"], fields) == {
        "e/data": frozenset({"flow"}),
        "e/data_dhw": frozenset({"flow"}),
    }
    # I19.4: a JSON topic without fields reports nothing — no message could show a signal's own.
    assert dt.heard_on("{ems_esp_base}", pairs, {"ems_esp_base": "e"}, ["flow"]) == {}
    assert dt.heard_on("{ems_esp_base}", pairs, {"ems_esp_base": "e"}, ["flow"], {}) == {}
    assert dt.listen_fields(None) == {}
    assert dt.listen_fields({"flow": "flowtemp", "flame": 1}) == {"flow": "flowtemp"}
    assert dt.heard_on(None, pairs, {"ems_esp_base": "e"}, ["flow"]) == {}
    assert dt.heard_on("{x}", pairs, {}, ["flow"]) == {}
    assert dt.heard_on("{x!r", pairs, {"x": "e"}, ["flow"]) == {}


def test_readings_a_file_may_give() -> None:
    """T8: a rhythm up to half the freshness cap; a route listening to every signal at once
    with suggestions by unique ID; the "never repeats" warning later than its text says."""
    assert dt.REPORT_GAP_MAX_S == 900.0
    data = copy.deepcopy(EXPIRING_ENTITY)
    data["access"][0]["readings"]["report_every_s"] = 900
    data["access"][0]["suggest"] = {
        "by": "registry_unique_id",
        "keys": {"flow": {"domain": "sensor", "key": "flow"}},
    }
    assert dt.problems(data) == []
    data = copy.deepcopy(GATEWAY)
    data["access"][1]["readings"]["heartbeat_s"] = 900
    data["access"][1]["readings"].pop("listen_prefix")
    data["access"][1]["readings"].pop("listen")
    data["access"][1]["suggest"] = {"by": "none"}
    assert dt.problems(data) == []  # the firmware's route need not listen
    data = copy.deepcopy(ENTITY)
    data["access"][0]["integration"] = "esphome"
    data["access"][0]["readings"]["repeat_warning"] = {"platform": "esphome", "after_s": 86400}
    assert dt.problems(data) == []
    assert dt.REPEAT_WARNING_AFTER_S == {"esphome": 6 * 3600.0}
    assert dt.TRANSPORT_GATEWAY_SOURCE == {"service": "platform", "mqtt": "same_device"}
    assert dt.GATEWAY_SOURCES == {dt.BY_PLATFORM, dt.SAME_DEVICE, dt.NO_GATEWAY_SOURCE}


def test_the_labels_a_route_suggests_from() -> None:
    assert dt.suggested_labels(GATEWAY["access"][1]) == {
        "flow": "Tflow",
        "dhw_setpoint": "Tdhwset",
        "dhw_setpoint_control": "Tdhwset",
    }
    assert dt.suggested_labels(GATEWAY["access"][0]) == {}


def test_the_keys_a_route_suggests_by() -> None:
    assert dt.suggested_keys(GATEWAY["access"][0]) == {"flame": ("binary_sensor", "flame_on")}
    assert dt.suggested_keys(GATEWAY["access"][1]) == {}
    assert dt.SUGGEST_BY == {dt.BY_UNIQUE_ID, dt.BY_TOPIC, dt.NO_SUGGESTION}


@pytest.mark.parametrize(
    ("topic", "fields"),
    [
        ("{a}/set/{b}/{command}", frozenset({"a", "b", "command"})),
        ("plain", frozenset()),
        ("{a.b}", None),
        ("{a[0]}", None),
        ("{}", None),
        ("{a:>5}", None),
        ("{a!s}", None),
        ("{a", None),
    ],
)
def test_the_fields_a_topic_names(topic: str, fields: frozenset[str] | None) -> None:
    assert dt.topic_fields(topic) == fields


def test_a_number_is_never_a_boolean() -> None:
    data = copy.deepcopy(EXPIRING_ENTITY)
    data["behaviour"]["hand_back"]["timeout_s"] = True
    assert dt.TIMEOUT_OUT_OF_BOUNDS in _rules(data, lambda _d: None)
