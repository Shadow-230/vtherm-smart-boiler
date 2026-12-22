"""I23.5.6 (b), negative: the stop — a save that changes the route. The options flow refuses such
a save while control holds the boiler (``control_holds_boiler``), but a repair, the rename
follower or a hand edit can write one with ``async_update_entry``: the old run hands back through
the route the boiler was taken with, whole, before anything goes to the new route; the new run
takes control afresh. Written from ``plan-i23-5-settings-save.md`` ("Negative: the stop"), not from
the code.
"""

# The control tests' fixtures are imported by name.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.core.journal import Kind

from .carry_helpers import bring_up, lowered, owed_issue, save
from .test_carry_refused import (
    _no_wait_for_a_late_report,  # noqa: F401
    assert_handed_back_not_kept,
)
from .test_control import (
    LOWEST,
    FakeNumber,
    Rig,
    low_setpoint_off,  # noqa: F401
    mqtt_gateway,
    rig,  # noqa: F401
)

pytestmark = [
    pytest.mark.usefixtures("enable_custom_integrations"),
    pytest.mark.usefixtures("low_setpoint_off"),
]

WRITE_SERVICES = {"opentherm_gw", "mqtt", "input_number"}


def written(rig: Rig, since: int) -> list[tuple[str, str, dict[str, Any]]]:
    """The device-bound service calls the plugin made since the log had ``since`` calls."""
    return [call for call in rig.services[since:] if call[0] in WRITE_SERVICES]


def goes_to(call: tuple[str, str, dict[str, Any]]) -> str:
    """Where a write goes: the gateway's id, the firmware's topic prefix or the entity."""
    _domain, _service, data = call
    if "gateway_id" in data:
        return str(data["gateway_id"])
    if "topic" in data:
        return (
            str(data["topic"]).split("/set/")[0]
            + "/"
            + str(data["topic"]).split("/set/")[1].split("/")[0]
        )
    return str(data.get("entity_id"))


def assert_old_route_first(
    calls: list[tuple[str, str, dict[str, Any]]], old: str, new: str
) -> None:
    """Every write goes to the old route until the first one to the new: nothing reaches the new
    route before the old one is handed back — and the new route is written to afterwards (the
    new run takes control afresh)."""
    targets = [goes_to(call) for call in calls]
    assert new in targets, targets
    first_new = targets.index(new)
    assert first_new > 0, targets
    assert set(targets[:first_new]) == {old}, targets
    # No write to the old route once the new run has taken over.
    assert old not in targets[first_new:], targets


def hand_back_values(calls: list[tuple[str, str, dict[str, Any]]]) -> list[Any]:
    """The values of the hand-back's writes: ``CS`` and ``CH`` of a gateway, the entity's value."""
    values: list[Any] = []
    for _domain, service, data in calls:
        if "temperature" in data:
            values.append(("setpoint", float(data["temperature"])))
        elif "ch_override" in data:
            values.append(("ch", data["ch_override"]))
        elif "payload" in data:
            kind = "setpoint" if str(data["topic"]).endswith("ctrlsetpt") else "ch"
            values.append((kind, float(data["payload"])))
        elif "value" in data:
            values.append(("setpoint", float(data["value"])))
        else:
            values.append((service, None))
    return values


# --- the gateway, the topics, the write path ------------------------------------------------


async def test_another_gateway_hands_back_through_the_old_one(rig: Rig) -> None:
    """The save names another gateway: the whole hand-back goes to the old one — nothing to the
    new before it — and the new run takes control through the new one afresh."""
    MockConfigEntry(domain="opentherm_gw", data={"id": "gw2"}).add_to_hass(rig.hass)
    up = await bring_up(rig, "gateway_thermostat")
    count = len(rig.services)

    def other(saved: dict[str, Any]) -> None:
        saved["control"]["gateway_id"] = "gw2"

    await save(up, other)
    await rig.advance(10)
    calls = written(rig, count)
    assert_old_route_first(calls, "gw", "gw2")
    old = [c for c in calls if goes_to(c) == "gw"]
    assert hand_back_values(old)[-3:] == [("setpoint", LOWEST), ("ch", True), ("setpoint", 0.0)]
    assert_handed_back_not_kept(up)
    assert owed_issue(rig) is None


@pytest.mark.parametrize("part", ["top", "node"])
async def test_other_firmware_topics_hand_back_through_the_old_ones(rig: Rig, part: str) -> None:
    """The firmware's top topic or node changed by the save: the hand-back goes out on the
    old topics, whole, before the first command on the new ones."""
    up = await bring_up(rig, "mqtt_firmware")
    count = len(rig.services)
    key = "mqtt_top" if part == "top" else "mqtt_node"

    def other(saved: dict[str, Any]) -> None:
        saved["boiler"][key] = saved["boiler"][key] + "2"

    await save(up, other)
    await rig.advance(10)
    calls = written(rig, count)
    old_prefix = "OTGW/otgw-1"
    new_prefix = "OTGW2/otgw-1" if part == "top" else "OTGW/otgw-12"
    assert_old_route_first(calls, old_prefix, new_prefix)
    old = [c for c in calls if goes_to(c) == old_prefix]
    assert hand_back_values(old)[-3:] == [("setpoint", LOWEST), ("ch", 1.0), ("setpoint", 0.0)]
    assert_handed_back_not_kept(up)


async def test_another_write_path_hands_back_through_the_old_one(rig: Rig) -> None:
    """The gateway's service path changed to the firmware's MQTT by the save: the hand-back goes
    through ``opentherm_gw``, whole, before the first publish."""
    mqtt_gateway(rig)
    up = await bring_up(rig, "gateway_thermostat")
    count = len(rig.services)

    def other(saved: dict[str, Any]) -> None:
        control = saved["control"]
        control.pop("gateway_id", None)
        control |= {"write_path": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"}

    await save(up, other)
    await rig.advance(10)
    calls = written(rig, count)
    domains = [domain for domain, _service, _data in calls]
    assert "mqtt" in domains
    first_mqtt = domains.index("mqtt")
    assert set(domains[:first_mqtt]) == {"opentherm_gw"}
    assert hand_back_values(calls[:first_mqtt])[-3:] == [
        ("setpoint", LOWEST),
        ("ch", True),
        ("setpoint", 0.0),
    ]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


# --- the entities: the setpoint, the read-back ----------------------------------------------


async def test_another_setpoint_entity_hands_back_through_the_old_one(rig: Rig) -> None:
    """The save picks another setpoint entity: the lowest water temperature goes to the old one
    first; the new entity gets nothing until then."""
    other = FakeNumber(rig.hass, entity_id="input_number.other_flow", value=45.0)
    other.publish(other.value)  # its state only: the service is the first entity's
    up = await bring_up(rig, "ems_esp_one_minute")
    assert up.number is not None
    count = len(rig.services)

    def change(saved: dict[str, Any]) -> None:
        saved["control"]["setpoint_entity"] = other.entity_id
        saved["signals"]["ch_setpoint"] = other.entity_id

    await save(up, change)
    old_id = up.number.entity_id
    up.number.publish(45.0)  # the old device's own timeout has run: it shows its own value
    await rig.advance(130)
    calls = written(rig, count)
    assert_old_route_first(calls, old_id, other.entity_id)
    old = [c for c in calls if goes_to(c) == old_id]
    assert hand_back_values(old)[-1] == ("setpoint", LOWEST)
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


async def test_another_read_back_hands_back_through_the_old_route(rig: Rig) -> None:
    """The save names another read-back (the route's, ``hand_back_route``): the hand-back
    is made and judged through the route the boiler was taken with."""
    rig.hass.states.async_set("sensor.other_read_back", "40.0", {"unit_of_measurement": "°C"})
    up = await bring_up(rig, "gateway_thermostat")
    count = len(rig.services)

    def change(saved: dict[str, Any]) -> None:
        saved["signals"]["ch_setpoint"] = "sensor.other_read_back"

    await save(up, change)
    await rig.advance(10)
    calls = written(rig, count)
    assert hand_back_values(calls)[:3] == [("setpoint", LOWEST), ("ch", True), ("setpoint", 0.0)]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


# --- the connection, the write type, the device's timeout -----------------------------------


def _connection_removed(saved: dict[str, Any]) -> None:
    saved["boiler"].pop("connection", None)


def _timeout_two(saved: dict[str, Any]) -> None:
    saved["control"]["hand_back_timeout_min"] = 2


def _write_type_held(saved: dict[str, Any]) -> None:
    saved["control"]["write_type"] = "held"


def _by_value(saved: dict[str, Any]) -> None:
    saved["control"] |= {
        "hand_back": "value",
        "hand_back_value": 50,
        "hand_back_value_effect": "own_control",
    }


CHANGES: list[Any] = [
    pytest.param("ems_esp_one_minute", _connection_removed, id="connection_taken_out"),
    pytest.param("ems_esp_one_minute", _timeout_two, id="device_timeout_two_minutes"),
    pytest.param("picked_entity", _timeout_two, id="picked_entity_timeout_two_minutes"),
    pytest.param("picked_entity", _write_type_held, id="setpoint_write_type_held"),
    pytest.param("picked_entity", _by_value, id="hand_back_by_value"),
]


@pytest.mark.parametrize(("route", "change"), CHANGES)
async def test_a_changed_connection_write_type_or_timeout_hands_back(
    rig: Rig, route: str, change: Callable[[dict[str, Any]], None]
) -> None:
    """EMS-ESP's options saved with the connection taken out, or either entity route saved with
    another device timeout, the setpoint's write type held or the hand-back by value: the route
    differs (a held setpoint or a value hand-back would not lapse either), so the old run
    hands back — the lowest water temperature on its timeout route, the value on the
    other — and never journals a carry."""
    up = await bring_up(rig, route)
    assert up.number is not None
    before = len(up.number.writes)
    await save(up, change)
    assert up.number.writes[before:], "nothing written at the save"
    assert LOWEST in up.number.writes[before : before + 2], up.number.writes[before:]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert Kind.SETTINGS in up.journal_kinds()


# --- the topology and the answer on the thermostat's terminals -----------------------------


@pytest.mark.parametrize(
    ("topology", "kind"),
    [
        ("gateway_standalone", "none"),  # the other topology, a fitting answer
        ("gateway_with_thermostat", "on_off"),  # the answer changed: an on/off contact
        ("gateway_with_thermostat", "unknown"),  # "I don't know"
    ],
)
async def test_a_changed_topology_or_thermostat_answer_hands_back(
    rig: Rig, topology: str, kind: str
) -> None:
    """The flow allows these saves while control holds the boiler: the topology and the answer
    on the thermostat's terminals decide what a lapse leaves (a thermostat's own request, or
    nothing), so the save hands back whole — as before — and control starts afresh."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)

    def change(saved: dict[str, Any]) -> None:
        saved["control"] |= {"topology": topology, "thermostat_kind": kind}

    await save(up, change)
    since = rig.gateway.calls[before:]
    assert since[:3] == [("setpoint", LOWEST), ("ch", True), ("setpoint", 0.0)], since
    assert_handed_back_not_kept(up)
    assert lowered(since) != []


# --- a write target renamed in the registry --------------------------------------------------


async def test_a_renamed_setpoint_entity_hands_back_through_the_new_id(rig: Rig) -> None:
    """The user renames the setpoint entity: the rename follower moves the kept names and writes
    the options. That save changes the route's ID, so it is never a carry: no final keep-alive,
    never ``kept_at_save``, the unload's hand-back made or owed and journaled (the running
    unit's own writer still names the old ID, which the rename left missing, so today the
    unload's attempt fails and the debt is carried to the next run through the renamed kept
    options)."""
    registry = er.async_get(rig.hass)
    registry.async_get_or_create(
        "input_number", "fake_boiler", "flow", suggested_object_id="fake_boiler_flow"
    )
    up = await bring_up(rig, "ems_esp_one_minute")
    assert up.number is not None
    new = "input_number.renamed_flow"
    old_id = up.number.entity_id
    registry.async_update_entity(old_id, new_entity_id=new)
    rig.hass.states.async_remove(old_id)
    up.number.entity_id = new
    up.number.publish(up.number.value)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(10)
    assert up.entry.options["control"]["setpoint_entity"] == new
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    after = up.journal_kinds()
    assert Kind.HANDED_BACK in after or Kind.HAND_BACK_UNCONFIRMED in after
    assert rig.state("binary_sensor", "control").state == "on"  # control resumes on the new ID


async def test_a_renamed_read_back_hands_back_through_the_new_id(rig: Rig) -> None:
    """The gateway's read-back renamed: the options follow it, the route's read-back changes —
    never a carry; the whole hand-back goes to the gateway, as before."""
    registry = er.async_get(rig.hass)
    read_back = "sensor.fake_gateway_control_setpoint"
    rig.hass.states.async_remove(read_back)  # its ID is free to register
    registry.async_get_or_create(
        "sensor",
        "fake_gateway",
        "control_setpoint",
        suggested_object_id="fake_gateway_control_setpoint",
    )
    rig.gateway.publish()
    up = await bring_up(rig, "gateway_thermostat")
    count = len(rig.gateway.calls)
    new = "sensor.renamed_control_setpoint"
    registry.async_update_entity(read_back, new_entity_id=new)
    state = rig.hass.states.get(read_back)
    assert state is not None
    rig.hass.states.async_set(new, state.state, dict(state.attributes))
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(10)
    assert up.entry.options["signals"]["ch_setpoint"] == new
    since = rig.gateway.calls[count:]
    assert since[:3] == [("setpoint", LOWEST), ("ch", True), ("setpoint", 0.0)], since
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    after = up.journal_kinds()
    assert Kind.HANDED_BACK in after or Kind.HAND_BACK_UNCONFIRMED in after
