"""I6.5 (decision 9): freshness limits a source earns, and the device's own MQTT repeats."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry, async_fire_mqtt_message

from custom_components.vtherm_smart_boiler.advice import room_key
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.advice import advice_issue_id
from custom_components.vtherm_smart_boiler.core.signal_check import SignalStatus
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler, restart_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SIGNALS = (Signal.FLAME, Signal.FLOW)


async def set_up(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def boiler_options(fake: FakeBoiler, **extra: Any) -> dict[str, Any]:
    return {"signals": fake.mapping()} | extra


async def look(hass: HomeAssistant, entry: MockConfigEntry, freezer, seconds: float) -> None:
    """Time passes, and the coordinator takes one look at every source."""
    freezer.tick(seconds)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_a_source_that_repeats_unchanged_values_earns_its_limit(
    hass: HomeAssistant, freezer
) -> None:
    """A flow the source writes again unchanged every minute earns five times that, raised to
    the 10-minute floor, once it has repeated four times (I13.2); a flame that only changes earns
    nothing — availability only."""
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    entry = await set_up(hass, boiler_options(boiler))
    coordinator = entry.runtime_data
    assert coordinator.max_age(Signal.FLOW) is None
    for flame in (True, False, True):
        boiler.set_many({Signal.FLAME: flame, Signal.FLOW: 40.0})  # the same flow again
        await look(hass, entry, freezer, 60)
    assert coordinator.max_age(Signal.FLOW) is None  # two heartbeats: not yet (I13.2)
    for flame in (False, True):
        boiler.set_many({Signal.FLAME: flame, Signal.FLOW: 40.0})
        await look(hass, entry, freezer, 60)
    assert coordinator.max_age(Signal.FLOW) == 600.0
    assert coordinator.max_age(Signal.FLAME) is None
    assert coordinator.freshness_limits() == {Signal.FLAME: None, Signal.FLOW: 600.0}


@pytest.mark.parametrize("stored", [0, 300])
async def test_a_stored_limit_judges_nothing(hass: HomeAssistant, freezer, stored: int) -> None:
    """I15.4 (the owner's decision 4 of 2026-11-30): the plugin decides the limits — a limit the
    user set before (the migration drops it; a hand edit here) judges nothing: the automatic one
    runs, none until the source has repeated a value four times."""
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    options = boiler_options(boiler, freshness={"flow": stored, "weather": stored})
    entry = await set_up(hass, options | {"weather": "weather.home"})
    for _ in range(3):
        boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
        await look(hass, entry, freezer, 60)
    assert entry.runtime_data.max_age(Signal.FLOW) is None
    assert entry.runtime_data.weather_max_age() is None


async def test_the_weather_earns_its_own_longer_limit(hass: HomeAssistant, freezer) -> None:
    """A weather entity written again unchanged earns at least three hours — never the boiler's
    ten minutes."""
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    hass.states.async_set("weather.home", "cloudy", {"temperature": 5.0})
    entry = await set_up(hass, boiler_options(boiler, weather="weather.home"))
    assert entry.runtime_data.weather_max_age() is None
    for _ in range(5):  # four heartbeats after the first look (I13.2)
        hass.states.async_set("weather.home", "cloudy", {"temperature": 5.0})
        await look(hass, entry, freezer, 600)
    assert entry.runtime_data.weather_max_age() == 3 * 3600.0


async def test_a_count_polled_hourly_is_no_signal_problem_between_its_polls(
    hass: HomeAssistant, freezer
) -> None:
    """The owner's decision of 2026-12-06: the boiler's failed-ignition count, which an
    automation reads once an hour, earns five hours — at half past it is no signal problem, as it
    was from hh:31 to hh:01 under the 30-min cap; past its five hours it is stale. The flame,
    written as rarely, keeps the 30-min cap: control hands back on a stale flame."""
    count = "sensor.boiler_failed_ignitions"
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    hass.states.async_set(count, "3")
    options = boiler_options(boiler)
    options["signals"]["failed_ignitions"] = count
    entry = await set_up(hass, options)
    coordinator = entry.runtime_data
    for _ in range(5):  # four heartbeats after the first look (I13.2)
        await look(hass, entry, freezer, 3600)
        boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
        hass.states.async_set(count, "3")  # the hourly read: written again, unchanged
    await look(hass, entry, freezer, 1)
    assert coordinator.max_age(Signal.FAILED_IGNITIONS) == 5 * 3600.0
    assert coordinator.max_age(Signal.FLAME) == 30 * 60.0
    await look(hass, entry, freezer, 31 * 60)
    health = coordinator.data.health
    assert health[Signal.FAILED_IGNITIONS].status is SignalStatus.OK
    assert health[Signal.FLAME].status is SignalStatus.STALE
    await look(hass, entry, freezer, 5 * 3600 - 31 * 60)
    assert coordinator.data.health[Signal.FAILED_IGNITIONS].status is SignalStatus.STALE


async def mqtt_flame(hass: HomeAssistant, topic: str, unique_id: str) -> str:
    """A flame entity made by Home Assistant's MQTT discovery, as the interface's would be."""
    config = {"name": "Flame", "state_topic": topic, "unique_id": unique_id}
    async_fire_mqtt_message(
        hass, f"homeassistant/binary_sensor/{unique_id}/config", json.dumps(config)
    )
    await hass.async_block_till_done()
    entity = er.async_get(hass).async_get_entity_id("binary_sensor", "mqtt", unique_id)
    assert entity is not None
    return entity


@pytest.mark.usefixtures("mock_hass_config")
@pytest.mark.parametrize(
    ("boiler", "topic"),
    [
        (
            {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"},
            "OTGW/value/otgw-1/flame",
        ),
        ({"connection": "ems_esp", "ems_esp_base": "ems-esp"}, "ems-esp/boiler_data"),
    ],
)
async def test_the_interfaces_own_mqtt_repeats_count_as_reports(
    hass: HomeAssistant,
    freezer,
    mqtt_mock_entry: Callable[[], Any],
    boiler: dict[str, Any],
    topic: str,
) -> None:
    """Home Assistant writes an MQTT entity only when its value changes; the plugin hears the
    interface repeat it on its own topic — the OTGW firmware's per signal, EMS-ESP's boiler
    data — and takes that as the signal's report: unchanged repeats earn the limit. A signal of
    another integration on the same entry is not this device's."""
    await mqtt_mock_entry()
    flame = await mqtt_flame(hass, "OTGW/value/otgw-1/flame", "flame-1")
    async_fire_mqtt_message(hass, "OTGW/value/otgw-1/flame", "OFF")
    hass.states.async_set("sensor.boiler_flow", "40.0", {"unit_of_measurement": "°C"})
    options = {
        "signals": {"flame": flame, "flow": "sensor.boiler_flow"},
        "boiler": boiler | {"control_mode": "monitor", "heat_source": "gas", "type": "single"},
    }
    entry = await set_up(hass, options)
    coordinator = entry.runtime_data
    before = coordinator.transport.reading(Signal.FLAME).reported_at
    for _ in range(4):  # four heartbeats (I13.2); ``burngas``: the flame's field (I19.4)
        freezer.tick(60)
        async_fire_mqtt_message(hass, topic, "OFF" if "flame" in topic else '{"burngas":"off"}')
        await hass.async_block_till_done()
        await coordinator.async_refresh()
    heard = coordinator.reports.heard
    assert set(heard) == {Signal.FLAME}  # the flow is no MQTT entity
    assert coordinator.transport.reading(Signal.FLAME).reported_at == heard[Signal.FLAME]
    assert heard[Signal.FLAME] > before
    assert coordinator.max_age(Signal.FLAME) == 600.0
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    heard_then = dict(heard)
    async_fire_mqtt_message(hass, topic, "OFF")
    await hass.async_block_till_done()
    assert heard == heard_then  # no longer listening


OTGW_PANEL = {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
EMS_ESP_PANEL = {"connection": "ems_esp", "ems_esp_base": "ems-esp"}
FIRMWARE_FLAME = "OTGW/value/otgw-1/flame"
BOILER_DATA = "ems-esp/boiler_data"


@pytest.mark.usefixtures("mock_hass_config")
@pytest.mark.parametrize(
    ("boiler", "topic", "payload"),
    [
        # The firmware's topic of one value: missing — empty, whitespace only; wrong — not UTF-8.
        (OTGW_PANEL, FIRMWARE_FLAME, ""),
        (OTGW_PANEL, FIRMWARE_FLAME, " \n"),
        (OTGW_PANEL, FIRMWARE_FLAME, b"\xff\xfe"),
        # EMS-ESP's boiler data: missing — empty, whitespace, the flame's field absent, or null.
        (EMS_ESP_PANEL, BOILER_DATA, ""),
        (EMS_ESP_PANEL, BOILER_DATA, "   "),
        (EMS_ESP_PANEL, BOILER_DATA, '{"curflowtemp":40.5,"rettemp":30}'),
        (EMS_ESP_PANEL, BOILER_DATA, '{"burngas":null,"curflowtemp":40.5}'),
        (EMS_ESP_PANEL, "ems-esp/boiler_data_dhw", '{"dhw":{"curtemp":50,"burngas":"off"}}'),
        # Wrong: truncated, not an object, not UTF-8.
        (EMS_ESP_PANEL, BOILER_DATA, '{"burngas":"off","curflowtemp":4'),
        (EMS_ESP_PANEL, BOILER_DATA, '[{"burngas":"off"}]'),
        (EMS_ESP_PANEL, BOILER_DATA, "40"),
        (EMS_ESP_PANEL, BOILER_DATA, b'{"burngas":"of\xff"}'),
        # Mixed up: the field twice, contradicting itself.
        (EMS_ESP_PANEL, BOILER_DATA, '{"burngas":"on","burngas":"off"}'),
    ],
)
async def test_a_message_without_the_signals_value_is_no_report(
    hass: HomeAssistant,
    freezer,
    mqtt_mock_entry: Callable[[], Any],
    boiler: dict[str, Any],
    topic: str,
    payload: str | bytes,
) -> None:
    """I19.4: a message reports the flame only where it holds its value — on the firmware's own
    topic, one that is not empty; on EMS-ESP's boiler data, a JSON object holding ``burngas``.
    Any other message leaves the flame's report time where the last good one put it, so its
    age runs on."""
    await mqtt_mock_entry()
    flame = await mqtt_flame(hass, FIRMWARE_FLAME, "flame-1")
    async_fire_mqtt_message(hass, FIRMWARE_FLAME, "OFF")
    options = {
        "signals": {"flame": flame},
        "boiler": boiler | {"control_mode": "monitor", "heat_source": "gas", "type": "single"},
    }
    entry = await set_up(hass, options)
    coordinator = entry.runtime_data
    firmware = topic == FIRMWARE_FLAME
    good = "OFF" if firmware else '{"burngas":"off","curflowtemp":40.5}'
    freezer.tick(60)
    async_fire_mqtt_message(hass, FIRMWARE_FLAME if firmware else BOILER_DATA, good)
    await hass.async_block_till_done()
    heard = coordinator.reports.heard[Signal.FLAME]
    for _ in range(3):
        freezer.tick(60)
        async_fire_mqtt_message(hass, topic, payload)
        await hass.async_block_till_done()
        await coordinator.async_refresh()
    assert coordinator.reports.heard[Signal.FLAME] == heard  # no report since the good one
    assert coordinator.transport.reading(Signal.FLAME).reported_at == heard
    assert coordinator.max_age(Signal.FLAME) is None  # nothing repeated: no limit earned
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("mock_hass_config")
async def test_the_firmwares_hot_water_and_counts_are_heard_too(
    hass: HomeAssistant, freezer, mqtt_mock_entry: Callable[[], Any]
) -> None:
    """Hot water (``Tdhw``, ``TdhwSet``, ``dhw_enable``) and the boiler's two counts, once only in
    the signals form's table, are heard on the firmware's topics too: their steady values earn a
    limit from its repeats, as every other signal it publishes — and go stale once it stops."""
    await mqtt_mock_entry()
    base = "OTGW/value/otgw-1"
    wanted = {
        Signal.DHW_TEMPERATURE: ("sensor", "Tdhw", "48.5"),
        Signal.DHW_SETPOINT: ("sensor", "TdhwSet", "50.0"),
        Signal.DHW_ENABLED: ("binary_sensor", "dhw_enable", "ON"),
        Signal.FAILED_IGNITIONS: ("sensor", "BurnerUnsuccessfulStarts", "3"),
        Signal.FLAME_LOSSES: ("sensor", "FlameSignalTooLow", "0"),
    }
    registry = er.async_get(hass)
    signals: dict[str, str] = {}
    for signal, (domain, label, value) in wanted.items():
        config: dict[str, Any] = {"name": label, "state_topic": f"{base}/{label}"}
        config["unique_id"] = f"otgw-{label}"
        if signal in (Signal.DHW_TEMPERATURE, Signal.DHW_SETPOINT):
            config["unit_of_measurement"] = "°C"
        async_fire_mqtt_message(
            hass, f"homeassistant/{domain}/otgw-{label}/config", json.dumps(config)
        )
        await hass.async_block_till_done()
        entity = registry.async_get_entity_id(domain, "mqtt", f"otgw-{label}")
        assert entity is not None
        signals[signal.value] = entity
        async_fire_mqtt_message(hass, f"{base}/{label}", value)
    panel = {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
    options = {
        "signals": signals,
        "boiler": panel | {"control_mode": "monitor", "heat_source": "gas", "type": "combi"},
    }
    entry = await set_up(hass, options)
    coordinator = entry.runtime_data
    for _ in range(4):  # four heartbeats (I13.2)
        freezer.tick(60)
        for _domain, label, value in wanted.values():
            async_fire_mqtt_message(hass, f"{base}/{label}", value)
        await hass.async_block_till_done()
        await coordinator.async_refresh()
    assert set(coordinator.reports.heard) == set(wanted)
    for signal in wanted:
        assert coordinator.max_age(signal) == 600.0
        assert coordinator.transport.reading(signal).value is not None


async def test_without_mqtt_nothing_is_heard(hass: HomeAssistant) -> None:
    """MQTT not set up: the report times stay Home Assistant's own — availability only."""
    boiler = FakeBoiler(hass, SIGNALS)
    registry = er.async_get(hass)
    for signal in SIGNALS:  # registered as MQTT's before their states exist
        registry.async_get_or_create(
            boiler.entity(signal).split(".")[0],
            "mqtt",
            f"uid-{signal.value}",
            suggested_object_id=boiler.entity(signal).split(".")[1],
        )
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    panel = {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
    options = boiler_options(boiler, boiler=panel | {"control_mode": "monitor"})
    entry = await set_up(hass, options)
    assert entry.runtime_data.reports.heard == {}
    assert entry.runtime_data._report_topics()  # topics there, but nothing to listen with


def esphome_flow(hass: HomeAssistant, name: str = "boiler", value: str = "40.0") -> str:
    entity = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor", "esphome", f"esp-t-{name}", suggested_object_id=f"esp_t_{name}"
        )
        .entity_id
    )
    hass.states.async_set(entity, value, {"unit_of_measurement": "°C"})
    return entity


def repeats_issue_id(hass: HomeAssistant, entry: MockConfigEntry, entity: str) -> str:
    """The issue of one ESPHome sensor that does not repeat — one each (review of I24, finding
    1), its ID ending in the sensor's registry key."""
    return advice_issue_id("esphome_no_repeats", entry.entry_id, room_key(hass, entity))


@pytest.mark.parametrize("repeats", [False, True])
async def test_esphome_sensors_that_never_repeat_are_named(
    hass: HomeAssistant, freezer, repeats: bool
) -> None:
    """On ESPHome, a numeric sensor that reported but never repeated an unchanged value in the
    run's first six hours is named in a warning (its force_update is likely off); one that
    repeats is not. Nothing is said before six hours. I24.1: advice that lasts — kept through a
    restart, judged again after the next run's six hours (repeating now: gone), and taken with
    the entry."""
    flow = esphome_flow(hass)
    hass.states.async_set("binary_sensor.esp_flame", "off")
    options = {
        "signals": {"flame": "binary_sensor.esp_flame", "flow": flow},
        "boiler": {"connection": "esphome", "control_mode": "monitor", "heat_source": "gas"},
    }
    entry = await set_up(hass, options)
    coordinator = entry.runtime_data
    issue_id = repeats_issue_id(hass, entry, flow)
    for _ in range(3):
        hass.states.async_set(flow, "40.0" if repeats else "41.0", {"unit_of_measurement": "°C"})
        if not repeats:
            hass.states.async_set(flow, "40.0", {"unit_of_measurement": "°C"})
        await look(hass, entry, freezer, 60)
    now = coordinator._started_at
    coordinator._check_repeats(now + 3600.0)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None  # too early
    coordinator._check_repeats(now + 6 * 3600.0 + 1)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert (issue is not None) is not repeats
    if issue is not None:
        assert flow in issue.translation_placeholders["entity"]
        assert issue.is_persistent
        await restart_entry(hass, entry)
        coordinator = entry.runtime_data
        assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
        for _ in range(3):  # force_update on now: the same value again and again
            hass.states.async_set(flow, "40.0", {"unit_of_measurement": "°C"})
            await look(hass, entry, freezer, 60)
        coordinator._check_repeats(coordinator._started_at + 3600.0)
        assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None  # not judged yet
        coordinator._check_repeats(coordinator._started_at + 6 * 3600.0 + 1)
        assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None  # gone with the entry


async def test_another_connection_is_never_named(hass: HomeAssistant, freezer) -> None:
    """The warning is ESPHome's only."""
    flow = esphome_flow(hass)
    options = {"signals": {"flow": flow}, "boiler": {"connection": "other_entity"}}
    entry = await set_up(hass, options)
    coordinator = entry.runtime_data
    coordinator._check_repeats(coordinator._started_at + 7 * 3600.0)
    issue_id = repeats_issue_id(hass, entry, flow)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_each_esphome_sensor_has_its_own_issue(hass: HomeAssistant, freezer) -> None:
    """Review of I24, finding 1: one issue per sensor. The flow's, ignored, stays ignored through
    the settings save that maps another ESPHome sensor; that one, silent too, gets an issue of
    its own, shown. The one issue for all an earlier version raised is deleted at the setup."""
    flow = esphome_flow(hass)
    back = esphome_flow(hass, "return", "30.0")
    hass.states.async_set("binary_sensor.esp_flame", "off")
    options = {
        "signals": {"flame": "binary_sensor.esp_flame", "flow": flow},
        "boiler": {"connection": "esphome", "control_mode": "monitor", "heat_source": "gas"},
    }
    entry = await set_up(hass, options)
    coordinator = entry.runtime_data
    await look(hass, entry, freezer, 60)
    coordinator._check_repeats(coordinator._started_at + 6 * 3600.0 + 1)
    registry = ir.async_get(hass)
    first = registry.async_get_issue(DOMAIN, repeats_issue_id(hass, entry, flow))
    assert first is not None
    ir.async_ignore_issue(hass, DOMAIN, first.issue_id, True)
    old = f"esphome_no_repeats_{entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        old,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="esphome_no_repeats",
        translation_placeholders={"entity": flow},
    )
    signals = {**entry.options["signals"], "return": back}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "signals": signals})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert registry.async_get_issue(DOMAIN, old) is None
    coordinator = entry.runtime_data
    await look(hass, entry, freezer, 60)
    coordinator._check_repeats(coordinator._started_at + 6 * 3600.0 + 1)
    second = registry.async_get_issue(DOMAIN, repeats_issue_id(hass, entry, back))
    assert second is not None
    assert second.dismissed_version is None
    still = registry.async_get_issue(DOMAIN, first.issue_id)
    assert still is not None
    assert still.dismissed_version is not None
