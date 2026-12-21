"""T8 of the device templates (``docs/en/development/plans/plan-t-device-templates-2.md``): the
readings are taken as the connection's device file says. A changed file's topics are the ones
heard for report times; its gateway source, zero rule and fault gate decide which entities are
the gateway's and how they read; its "never repeats" warning waits as long as it says. A
connection no checked file gives keeps the code's own readings, so the monitor's freshness and
alarms do not go blind. The OpenTherm Gateway integration's own entities count as the gateway's
on every connection, whatever a file says. T2's record and the freshness and alarm tests keep
every reading as it was with the shipped files."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import (
    CONNECTION_READINGS,
    Connection,
    ConnectionReadings,
    connection_abilities,
    offered_connections,
    use_device_files,
)
from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.core.freshness import Rhythm
from custom_components.vtherm_smart_boiler.core.signals import Signal
from tests.test_device_templates import use_changed_file

OTGW = {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
SIX_HOURS = 6 * 3600.0


def _coordinator(hass: HomeAssistant, boiler: dict[str, Any], signals: dict[str, str]) -> Any:
    """The coordinator an entry with these answers makes (not set up), monitoring only."""
    options = {"boiler": boiler | {"control_mode": "monitor"}, "signals": signals}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    return SmartBoilerCoordinator(hass, entry, EntryConfig.from_options(options))


def _registered(
    hass: HomeAssistant, entity_id: str, platform: str, device_id: str | None = None
) -> str:
    domain, object_id = entity_id.split(".", 1)
    return (
        er.async_get(hass)
        .async_get_or_create(
            domain, platform, f"uid-{object_id}", suggested_object_id=object_id, device_id=device_id
        )
        .entity_id
    )


def _mqtt_device(hass: HomeAssistant, name: str) -> str:
    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mqtt", name)}
    )
    return device.id


def _use_readings(**readings: ConnectionReadings) -> None:
    """The shipped files, with these routes' readings replaced — as no checked file gives
    them: the check would refuse a gateway route without its source, zero rule or gate."""
    abilities = {}
    for connection in offered_connections():
        found = connection_abilities(connection)
        assert found is not None
        given = readings.get(connection)
        abilities[connection] = found if given is None else replace(found, readings=given)
    use_device_files(abilities)


def _readings(route: int, **given: Any) -> Callable[[dict[str, Any]], None]:
    """A change to a device file: the readings of its ``route`` updated."""

    def change(data: dict[str, Any]) -> None:
        data["access"][route]["readings"].update(given)

    return change


def _flame(hass: HomeAssistant) -> dict[str, str]:
    return {"flame": _registered(hass, "binary_sensor.boiler_flame", "mqtt")}


async def test_the_topics_heard_follow_the_file(hass: HomeAssistant) -> None:
    """The OTGW firmware's topics and EMS-ESP's boiler data, as each file lists them."""
    signals = _flame(hass)
    otgw = {"connection": "otgw_mqtt", **OTGW}
    ems = {"connection": "ems_esp", "ems_esp_base": "ems-esp"}
    flame = frozenset({Signal.FLAME})
    assert _coordinator(hass, otgw, signals)._report_topics() == {"OTGW/value/otgw-1/flame": flame}
    assert _coordinator(hass, ems, signals)._report_topics() == {
        "ems-esp/boiler_data": flame,
        "ems-esp/boiler_data_dhw": flame,
    }

    def otgw_file(data: dict[str, Any]) -> None:
        readings = data["access"][1]["readings"]
        readings["listen_prefix"] = "{mqtt_top}/state/{mqtt_node}"
        readings["listen"]["flame"] = "burner"

    use_changed_file("otgw.yaml", otgw_file)  # one changed file at a time
    assert _coordinator(hass, otgw, signals)._report_topics() == {"OTGW/state/otgw-1/burner": flame}
    use_changed_file("ems_esp.yaml", _readings(0, listen={"*": ["boiler"]}))
    assert _coordinator(hass, ems, signals)._report_topics() == {"ems-esp/boiler": flame}


async def test_a_connection_no_checked_file_gives_keeps_the_codes_readings(
    hass: HomeAssistant,
) -> None:
    """A file that failed takes no reading away: the same topics, the gateway's entities told
    by their device, ESPHome's warning — the code's own, as before the files."""
    signals = _flame(hass)
    otgw = {"connection": "otgw_mqtt", **OTGW}
    shipped = _coordinator(hass, otgw, signals)
    use_device_files({})
    stood_in = _coordinator(hass, otgw, signals)
    assert stood_in.readings == CONNECTION_READINGS[Connection.OTGW_MQTT]
    assert stood_in._report_topics() == shipped._report_topics()
    assert stood_in.transport.gateway == shipped.transport.gateway == {Signal.FLAME}
    esphome = _coordinator(hass, {"connection": "esphome"}, {})
    assert esphome.readings == CONNECTION_READINGS[Connection.ESPHOME]
    assert _coordinator(hass, {"connection": "relay"}, {}).readings == ConnectionReadings()


def _otgw_firmware(hass: HomeAssistant) -> dict[str, str]:
    """The OTGW firmware's MQTT entities, on its Home Assistant device: the setpoint it sends,
    the water pressure (0 bar: the gateway's after a reset) and its low-pressure flag (on)."""
    device = _mqtt_device(hass, "otgw-1")
    signals = {
        "ch_setpoint": _registered(hass, "sensor.otgw_tset", "mqtt", device),
        "pressure": _registered(hass, "sensor.otgw_pressure", "mqtt", device),
        "low_pressure_fault": _registered(hass, "binary_sensor.otgw_low_water", "mqtt", device),
    }
    hass.states.async_set(signals["ch_setpoint"], "45.0", {"unit_of_measurement": "°C"})
    hass.states.async_set(signals["pressure"], "0.0", {"unit_of_measurement": "bar"})
    hass.states.async_set(signals["low_pressure_fault"], "on")
    return signals


def _read(coordinator: Any) -> tuple[float | None, bool]:
    """The pressure as read, and whether the low-pressure flag counts as a fault."""
    snapshot = coordinator.transport.snapshot(1e10)
    flags = coordinator.fault_flags(snapshot)
    return snapshot.number(Signal.PRESSURE), flags[Signal.LOW_PRESSURE_FAULT]


async def test_the_gateways_entities_follow_the_files_source_zero_rule_and_gate(
    hass: HomeAssistant,
) -> None:
    """On the OTGW firmware over MQTT the file tells the gateway's entities by their device:
    its 0 bar is unknown (the zero rule), its stale fault flag waits for the fault indication
    (the gate). Without the zero rule the 0 is a reading; without the gate the flag counts;
    without the source neither rule has an entity to apply to."""
    signals = _otgw_firmware(hass)
    otgw = {"connection": "otgw_mqtt", **OTGW}
    told = {Signal.CH_SETPOINT, Signal.PRESSURE, Signal.LOW_PRESSURE_FAULT}
    shipped = _coordinator(hass, otgw, signals)
    assert shipped.transport.gateway == shipped.transport.gated == told
    assert _read(shipped) == (None, False)
    readings = CONNECTION_READINGS[Connection.OTGW_MQTT]
    _use_readings(otgw_mqtt=replace(readings, zero_rule=False))
    no_zero_rule = _coordinator(hass, otgw, signals)
    assert no_zero_rule.transport.gateway == frozenset()
    assert no_zero_rule.transport.gated == told
    assert _read(no_zero_rule) == (0.0, False)
    _use_readings(otgw_mqtt=replace(readings, fault_gate=False))
    no_gate = _coordinator(hass, otgw, signals)
    assert (no_gate.transport.gateway, no_gate.transport.gated) == (told, frozenset())
    assert _read(no_gate) == (None, True)
    _use_readings(otgw_mqtt=replace(readings, gateway_source="none"))
    no_source = _coordinator(hass, otgw, signals)
    assert no_source.transport.gateway == no_source.transport.gated == frozenset()
    assert _read(no_source) == (0.0, True)


async def test_the_gateway_integrations_entities_are_the_gateways_on_every_connection(
    hass: HomeAssistant,
) -> None:
    """The choice of T8: an ``opentherm_gw`` entity is the gateway's on any connection, with
    the zero rule and the gate, whatever a file says — a file can only say it per route, and
    saying it there would read a gateway's 0 bar mapped on another connection as a reading."""
    signals = {
        "pressure": _registered(hass, "sensor.gw_pressure", "opentherm_gw"),
        "low_pressure_fault": _registered(hass, "binary_sensor.gw_low_water", "opentherm_gw"),
    }
    hass.states.async_set(signals["pressure"], "0.0", {"unit_of_measurement": "bar"})
    hass.states.async_set(signals["low_pressure_fault"], "on")
    told = {Signal.PRESSURE, Signal.LOW_PRESSURE_FAULT}
    for connection in ("opentherm_gw", "other_entity", "read_only"):
        found = _coordinator(hass, {"connection": connection}, signals)
        assert found.transport.gateway == found.transport.gated == told
        assert _read(found) == (None, False)
    readings = CONNECTION_READINGS[Connection.OPENTHERM_GW]
    _use_readings(
        opentherm_gw=replace(readings, gateway_source="none", zero_rule=False, fault_gate=False)
    )
    found = _coordinator(hass, {"connection": "opentherm_gw"}, signals)
    assert found.transport.gateway == found.transport.gated == told


def _esphome(hass: HomeAssistant) -> Any:
    """An ESPHome flow sensor that reported once and never repeated, its run started at 0."""
    flow = _registered(hass, "sensor.esp_flow", "esphome")
    hass.states.async_set(flow, "40.0", {"unit_of_measurement": "°C"})
    coordinator = _coordinator(hass, {"connection": "esphome"}, {"flow": flow})
    coordinator._started_at = 0.0
    coordinator._rhythms[Signal.FLOW.value] = Rhythm(1.0, 40.0)
    return coordinator


def _warned(hass: HomeAssistant, coordinator: Any) -> bool:
    """One issue per sensor (review of I24, finding 1): any of the entry's."""
    prefix = f"esphome_no_repeats_{coordinator.config_entry.entry_id}_"
    return any(
        domain == DOMAIN and issue_id.startswith(prefix)
        for domain, issue_id in ir.async_get(hass).issues
    )


async def test_the_repeat_warning_waits_as_its_file_says(hass: HomeAssistant) -> None:
    """Six hours with the shipped file; eight with a file that says eight."""
    shipped = _esphome(hass)
    shipped._check_repeats(SIX_HOURS + 1)
    assert _warned(hass, shipped)
    use_changed_file(
        "esphome_opentherm.yaml",
        _readings(0, repeat_warning={"platform": "esphome", "after_s": 8 * 3600}),
    )
    later = _esphome(hass)
    later._check_repeats(SIX_HOURS + 1)
    assert not _warned(hass, later)
    later._check_repeats(8 * 3600.0 + 1)
    assert _warned(hass, later)
    _use_readings(esphome=ConnectionReadings())
    none = _esphome(hass)
    none._check_repeats(7 * SIX_HOURS)
    assert not _warned(hass, none)
