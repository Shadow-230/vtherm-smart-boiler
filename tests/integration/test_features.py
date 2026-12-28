"""The missing-data rule through Home Assistant (Y4): every feature whose input is missing is
shown inactive by the "Features" sensor, naming what it lacks in a translated text, and its
entities are not created — or are unavailable where its input goes while it runs."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import SIGNAL_SPECS, Signal, SignalKind
from custom_components.vtherm_smart_boiler.entity import FEATURE_ENTITIES
from custom_components.vtherm_smart_boiler.journal import observed

from .harness import (
    BOILER_ENTITIES,
    WEATHER_ENTITY,
    FakeForecasts,
    FakeZones,
    left_control_store,
)
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TRANSLATIONS = (
    Path(__file__).resolve().parents[2] / "custom_components/vtherm_smart_boiler/translations"
)
TEXTS = {
    language: json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))
    for language in ("en", "pl")
}
ENTITIES: dict[Signal, str] = BOILER_ENTITIES | {
    Signal.BOILER_POWER: "sensor.fake_boiler_power",
    Signal.LOW_PRESSURE_FAULT: "binary_sensor.fake_boiler_low_pressure",
    Signal.BOILER_LOCKOUT: "binary_sensor.fake_boiler_lockout",
    Signal.FAULT_INDICATION: "binary_sensor.fake_boiler_fault",
}
VALUES: dict[Signal, tuple[str, dict[str, Any]]] = {
    Signal.FLOW: ("45", {"unit_of_measurement": "°C"}),
    Signal.RETURN: ("35", {"unit_of_measurement": "°C"}),
    Signal.MODULATION: ("20", {"unit_of_measurement": "%"}),
    Signal.CH_SETPOINT: ("50", {"unit_of_measurement": "°C"}),
    Signal.PRESSURE: ("1.5", {"unit_of_measurement": "bar"}),
    Signal.FLUE_GAS: ("50", {"unit_of_measurement": "°C"}),
    Signal.OUTDOOR: ("5", {"unit_of_measurement": "°C"}),
    Signal.ROOM_SETPOINT: ("20", {"unit_of_measurement": "°C"}),
    Signal.ROOM_TEMPERATURE: ("20", {"unit_of_measurement": "°C"}),
    Signal.GAS_METER: ("1000", {"unit_of_measurement": "m³", "state_class": "total_increasing"}),
    Signal.BOILER_POWER: ("100", {"unit_of_measurement": "W", "device_class": "power"}),
}
SETPOINT_READ_BACK = "sensor.fake_gateway_control_setpoint"
RELAY = "switch.fake_boiler_relay"


def set_signals(hass: HomeAssistant) -> None:
    """Every signal known: binary ones off, the others a plausible reading."""
    for signal, entity in ENTITIES.items():
        if SIGNAL_SPECS[signal].kind is SignalKind.BINARY:
            hass.states.async_set(entity, "off")
        else:
            state, attributes = VALUES[signal]
            hass.states.async_set(entity, state, attributes)
    hass.states.async_set(SETPOINT_READ_BACK, "40", {"unit_of_measurement": "°C"})
    hass.states.async_set(RELAY, "off")


def water_options(zone: str) -> dict[str, Any]:
    """Everything an installation can give, on a water-temperature path: every signal, the
    weather, a condensing combi with gas rates, a circuit with its maximum, a zone, the "add
    water" threshold, control through a gateway with an OpenTherm wall thermostat."""
    return {
        "signals": {signal.value: entity for signal, entity in ENTITIES.items()},
        "weather": WEATHER_ENTITY,
        "boiler": {"class": "flow_setpoint", "dhw": "combi", "condensing": True},
        "parameters": {"gas_at_min_power": 0.4, "gas_at_max_power": 2.5},
        "circuits": [{"id": "main", "max_flow": 60}],
        "monitor": {"add_water_below": 1.0},
        "control": {
            "write_path": "opentherm_gw",
            "gateway_id": "gw",
            "confirmed_entity": SETPOINT_READ_BACK,
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "curve": {"design_outdoor": -15, "design_flow": 55},
            "comfort_correction": True,  # every option on: off by default since K4.1
        },
    }


def relay_options(zone: str) -> dict[str, Any]:
    """The same installation with an on/off boiler controlled through a relay whose proof the
    boiler's power gives, above its threshold."""
    options = water_options(zone)
    options["boiler"] = {"class": "on_off", "dhw": "combi", "condensing": True}
    options["control"] = {
        "write_path": "relay",
        "relay_entity": RELAY,
        "relay_is_separate_contact": True,
        "relay_reports_state": "yes",
        "relay_power_on_state": "off",
        "relay_off_timer": "none",
        "boiler_heats_above_w": 50,
    }
    return options


type Change = Callable[[dict[str, Any]], None]


def without(*signals: Signal) -> Change:
    def change(options: dict[str, Any]) -> None:
        for signal in signals:
            options["signals"].pop(signal.value, None)

    return change


def without_read_back(options: dict[str, Any]) -> None:
    """The control section's setpoint read-back taken away: the CH setpoint signal it becomes
    (I8.5b, decision D3)."""
    options["control"].pop("confirmed_entity", None)


def setting(*path: str, value: Any) -> Change:
    def change(options: dict[str, Any]) -> None:
        target = options
        for key in path[:-1]:
            target = target[key]
        if value is None:
            target.pop(path[-1], None)
        else:
            target[path[-1]] = value

    return change


def both(*changes: Change) -> Change:
    def change(options: dict[str, Any]) -> None:
        for each in changes:
            each(options)

    return change


def no_control(options: dict[str, Any]) -> None:
    del options["control"]


def no_zones(options: dict[str, Any]) -> None:
    """No room (I12.11): VT's central boiler counts no thermostat — ``_setup`` unticks it."""
    options[NO_ROOMS] = True


# The rooms are VT's, known only at run time (I12.11): what only they tell never keeps an
# entity from being created.
NO_ROOMS = "_no_rooms"
RUN_TIME_CODES = frozenset({"zone_data", "valve_openings"})


# (feature, the base, what is taken away, the status then, the code it names). Every input of
# the feature table (plan-0.2.2-details, Y4 rule 21), each alone.
CASES: list[tuple[str, str, Change, str, str]] = [
    ("cycles", "water", without(Signal.FLAME), "inactive", "flame"),
    ("condensing", "water", without(Signal.FLAME), "inactive", "flame"),
    ("condensing", "water", without(Signal.RETURN), "inactive", "return"),
    (
        "dhw_detection",
        "water",
        without(Signal.DHW_ACTIVE, Signal.CH_ACTIVE, Signal.FLOW),
        "inactive",
        "dhw_active",
    ),
    (
        "gas",
        "water",
        # I14.7: gas use switched on, neither its meter nor the rates given.
        both(
            without(Signal.GAS_METER),
            setting("parameters", value={}),
            setting("boiler", "gas_use", value=True),
        ),
        "inactive",
        "gas_meter",
    ),
    # I14.7: gas use switched off — the meter given, no gas figure.
    ("gas", "water", setting("boiler", "gas_use", value=False), "inactive", "turned_off"),
    (
        "degree_days",
        "water",
        both(without(Signal.OUTDOOR), setting("weather", value=None)),
        "inactive",
        "outdoor",
    ),
    (
        "degree_days",
        "water",
        both(without(Signal.OUTDOOR), setting("weather", value=None)),
        "inactive",
        "weather_entity",
    ),
    ("heat_available", "water", without(Signal.FLOW), "inactive", "flow"),
    ("flue_gas_warning", "water", without(Signal.FLUE_GAS), "inactive", "flue_gas"),
    (
        "flue_gas_warning",
        "water",
        setting("boiler", "condensing", value=False),
        "inactive",
        "condensing_boiler",
    ),
    ("flue_gas_warning", "water", without(Signal.RETURN), "degraded", "return"),
    ("pressure_warning", "water", without(Signal.PRESSURE), "inactive", "pressure"),
    ("add_water", "water", without(Signal.PRESSURE), "inactive", "pressure"),
    (
        "add_water",
        "water",
        setting("monitor", "add_water_below", value=None),
        "inactive",
        "add_water_threshold",
    ),
    *(
        ("pressure_trend", "water", without(signal), "inactive", signal.value)
        for signal in (Signal.PRESSURE, Signal.FLAME, Signal.FLOW)
    ),
    *(
        ("hysteresis_drift", "water", without(signal), "inactive", signal.value)
        for signal in (Signal.FLOW, Signal.FLAME)
    ),
    ("hysteresis_drift", "water", no_zones, "inactive", "zone_data"),
    ("unstable_ignition", "water", without(Signal.FLAME), "inactive", "flame"),
    (  # I8.5b: the control's read-back is the CH setpoint signal — taken away with it
        "unstable_ignition",
        "water",
        both(without(Signal.CH_SETPOINT), without_read_back),
        "degraded",
        "ch_setpoint",
    ),
    (
        "low_flow",
        "water",
        without(Signal.PUMP_RUNNING, Signal.CH_ACTIVE),
        "inactive",
        "pump_running",
    ),
    ("low_flow", "water", no_zones, "inactive", "valve_openings"),
    ("low_flow", "water", setting("boiler", "bypass", value=True), "inactive", "no_bypass"),
    ("low_flow", "water", without(Signal.DHW_ACTIVE), "inactive", "dhw_active"),
    ("outdoor_check", "water", without(Signal.OUTDOOR), "inactive", "outdoor"),
    ("outdoor_check", "water", setting("weather", value=None), "inactive", "weather_entity"),
    (
        "boiler_fault_stop",
        "water",
        without(Signal.LOW_PRESSURE_FAULT, Signal.BOILER_LOCKOUT),
        "inactive",
        "low_pressure_fault",
    ),
    ("boiler_fault_stop", "water", no_control, "inactive", "control"),
    ("verdict", "water", without(Signal.FLAME), "inactive", "flame"),
    ("comfort_correction", "water", no_control, "inactive", "control"),
    ("comfort_correction", "relay", lambda options: None, "inactive", "water_control"),
    ("comfort_correction", "water", no_zones, "inactive", "zone_data"),
    (
        "comfort_correction",
        "water",
        setting("control", "comfort_correction", value=False),
        "inactive",
        "turned_off",
    ),
    ("activation_delay", "water", no_control, "inactive", "control"),
    ("circuit_overshoot_alarm", "water", without(Signal.FLOW), "inactive", "flow"),
    (
        "circuit_overshoot_alarm",
        "water",
        setting("circuits", value=[{"id": "main"}]),
        "inactive",
        "circuit_maximum",
    ),
    ("lowest_water_suggestion", "water", without(Signal.FLAME), "inactive", "flame"),
    ("lowest_water_suggestion", "water", without(Signal.FLOW), "inactive", "flow"),
    (
        "lowest_water_suggestion",
        "water",
        both(without(Signal.CH_SETPOINT), no_control),
        "inactive",
        "ch_setpoint",
    ),
    ("wall_thermostat_fallback", "water", no_control, "inactive", "wall_thermostat"),
    (
        "wall_thermostat_fallback",
        "water",
        without(Signal.ROOM_SETPOINT),
        "inactive",
        "room_setpoint",
    ),
    # Decision 2 of 0.2.3 (SB-01): on the water paths, the flame or the flow.
    ("relay_proof", "water", without(Signal.FLAME, Signal.FLOW), "inactive", "flame"),
    ("relay_proof", "water", no_control, "inactive", "control"),
    (
        "relay_proof",
        "relay",
        without(Signal.FLAME, Signal.FLOW, Signal.GAS_METER, Signal.BOILER_POWER),
        "inactive",
        "flame",
    ),
    ("forecasts", "water", setting("weather", value=None), "inactive", "weather_entity"),
]


async def _setup(
    hass: HomeAssistant, zones: FakeZones, base: str, change: Change, *, store: bool = True
) -> MockConfigEntry:
    MockConfigEntry(domain="opentherm_gw", data={"id": "gw"}).add_to_hass(hass)
    zone = zones.add("living", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    # W62: a room that can tell the way of its water — a valve VT drives, its own opening read —
    # so the low-flow warning is judged here; a zone added plainly cannot (``valve_openings``).
    zones.give_valves("living", 60)
    set_signals(hass)
    options = copy.deepcopy(water_options(zone) if base == "water" else relay_options(zone))
    change(options)
    if options.pop(NO_ROOMS, False):
        zones.configure("living", used_by_controls_central_boiler=False)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    if store:
        await left_control_store(hass, entry)
    else:  # its store lost: an entry that ran, older than a first start's half hour (I6)
        entry.created_at = dt_util.utcnow() - timedelta(hours=1)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def features_state(hass: HomeAssistant, entry: MockConfigEntry) -> State:
    registry = er.async_get(hass)
    entity = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_features")
    assert entity is not None
    state = hass.states.get(entity)
    assert state is not None
    return state


def created(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    """The keys of the entry's entities in the registry (a zone's without its zone)."""
    registry = er.async_get(hass)
    prefix = f"{entry.entry_id}_"
    return {
        e.unique_id.removeprefix(prefix)
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }


def missing_text(code: str, language: str) -> str:
    missing = TEXTS[language]["entity"]["sensor"]["features"]["state_attributes"]["missing"]
    return missing["state"][code]


@pytest.mark.parametrize(
    ("feature", "base", "change", "status", "code"),
    CASES,
    ids=[f"{case[0]}-{case[4]}-{index}" for index, case in enumerate(CASES)],
)
async def test_every_feature_names_its_missing_input(
    hass: HomeAssistant,
    zones: FakeZones,
    forecasts: FakeForecasts,
    request: pytest.FixtureRequest,
    feature: str,
    base: str,
    change: Change,
    status: str,
    code: str,
) -> None:
    """For each feature and each input it needs, taken away: the "Features" sensor shows the
    feature inactive (degraded where it works from less), names the input by its code and with
    its text in English — Home Assistant's language here — and Polish; the feature's entities
    are not created. Everything else given, the feature is available (the base). I22: the
    comfort correction's inputs are told where it is offered (a later re-enable); in this
    version it is not (``test_the_comfort_correction_is_not_offered``)."""
    if feature == "comfort_correction":
        request.getfixturevalue("comfort_correction_offered")
    entry = await _setup(hass, zones, base, change)
    attributes = features_state(hass, entry).attributes
    assert attributes[feature] == status
    assert code in attributes[f"{feature}_missing"]
    assert missing_text(code, "en") in attributes[f"{feature}_missing_text"]
    assert missing_text(code, "pl")
    if status == "inactive" and feature != "verdict" and code not in RUN_TIME_CODES:
        # The diagnosis (code "verdict") says it itself (S-43); the rooms are known at run time
        # only (I12.11).
        keys = created(hass, entry)
        for key in FEATURE_ENTITIES.get(_feature(feature), ()):
            assert not any(k == key or k.startswith(f"{key}_") for k in keys), key


def _feature(value: str) -> Any:
    from custom_components.vtherm_smart_boiler.core.signal_check import Feature

    return Feature(value)


@pytest.mark.parametrize("stored", [True, False, "yes", None])
async def test_the_comfort_correction_is_not_offered(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts, stored: object
) -> None:
    """I22 (the owner's decision of 2026-12-08): every input given and the correction stored
    on — or off, of the wrong type, not stored —, the "Features" sensor does not name it at all
    — no state, no missing input, not counted — and "not offered" is in none of its lists; its
    button and its alarm are not created. Control's state carries no correction."""

    def stores(options: dict[str, Any]) -> None:
        if stored is None:
            options["control"].pop("comfort_correction", None)
        else:
            options["control"]["comfort_correction"] = stored

    entry = await _setup(hass, zones, "water", stores)
    state = features_state(hass, entry)
    assert not [key for key in state.attributes if key.startswith("comfort_correction")]
    assert "not_offered" not in state.attributes["missing"]
    assert state.state == "0"  # every other feature available on the water path
    keys = created(hass, entry)
    assert not {"reset_comfort_correction", "alarm_correction_at_limit"} & keys
    control = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_control_state"
    )
    assert control is not None
    shown = hass.states.get(control)
    assert shown is not None
    assert "comfort_correction" not in shown.attributes


@pytest.mark.parametrize("base", ["water", "relay"])
async def test_the_features_read_the_same_with_a_hand_back_owed(
    hass: HomeAssistant,
    zones: FakeZones,
    forecasts: FakeForecasts,
    base: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """PB-100: the "Features" sensor is the same whether the entry's control store is there,
    owing nothing, or lost — a hand-back owed: what the plugin can do does not depend on it.
    Negative: the store's loss is seen — a hand-back owed at setup."""
    lost = "The stored control state cannot be read"
    entry = await _setup(hass, zones, base, lambda options: None, store=False)
    assert lost in caplog.text
    owed = dict(features_state(hass, entry).attributes)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    caplog.clear()
    await left_control_store(hass, entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert lost not in caplog.text
    assert dict(features_state(hass, entry).attributes) == owed


@pytest.mark.parametrize("base", ["water", "relay"])
async def test_with_every_input_every_feature_of_the_path_is_available(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts, base: str
) -> None:
    """The base of the table: everything given, each feature is available — except those of
    the other path (a gateway's wall thermostat on the relay path; the proof that the boiler
    heats is on both since decision 2 of 0.2.3) — and none is counted inactive but those. The
    comfort correction, not offered in this version (I22), is not named."""
    entry = await _setup(hass, zones, base, lambda options: None)
    state = features_state(hass, entry)
    other = set() if base == "water" else {"wall_thermostat_fallback"}
    from custom_components.vtherm_smart_boiler.core.signal_check import Feature

    for feature in Feature:
        if feature is Feature.COMFORT_CORRECTION:
            assert feature.value not in state.attributes
            continue
        expected = "inactive" if feature.value in other else "available"
        assert state.attributes[feature.value] == expected, feature
    assert state.state == str(len(other))


async def test_a_signal_whose_entity_feeds_an_earlier_one_is_named_so(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts
) -> None:
    """X5: the return mapped to the flow's entity is dropped; the features that need it name it
    with ``entity_for_two_signals``, and the text names the flow as the signal that kept it."""
    entry = await _setup(
        hass,
        zones,
        "water",
        setting("signals", "return", value=ENTITIES[Signal.FLOW]),
    )
    attributes = features_state(hass, entry).attributes
    assert attributes["condensing"] == "inactive"
    assert attributes["condensing_missing"] == ["entity_for_two_signals"]
    labels = TEXTS["en"]["options"]["step"]["heating"]["data"]
    text = attributes["condensing_missing_text"]
    assert labels["return"] in text
    assert labels["flow"] in text
    phrase = missing_text("entity_for_two_signals", "en")
    assert text == f"{labels['return']}: {phrase} {labels['flow']}"
    assert "condensing_share" not in created(hass, entry)


async def test_an_input_unavailable_now_shows_its_feature_inactive(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts
) -> None:
    """SCOPE §7: an input that is unavailable while the plugin runs makes its feature inactive
    on the "Features" sensor, named as unavailable now; its entities stay, showing unknown with
    their own reason — they come back with it. The weather entity unavailable: no forecast
    count."""
    entry = await _setup(hass, zones, "water", lambda options: None)
    registry = er.async_get(hass)
    snapshots = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_forecast_snapshots"
    )
    assert snapshots is not None  # created: a weather entity is configured
    registry.async_update_entity(snapshots, disabled_by=None)  # hidden by default
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    counted = hass.states.get(snapshots)
    assert counted is not None
    assert counted.state not in ("unknown", "unavailable")
    coordinator = entry.runtime_data
    hass.states.async_set(ENTITIES[Signal.FLOW], "unavailable")
    hass.states.async_set(WEATHER_ENTITY, "unavailable")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    state = features_state(hass, entry)
    attributes = state.attributes
    assert attributes["heat_available"] == "inactive"
    assert attributes["heat_available_missing"] == ["flow"]
    flow = TEXTS["en"]["options"]["step"]["heating"]["data"]["flow"]
    now = missing_text("unavailable_now", "en")
    assert attributes["heat_available_missing_text"] == f"{flow} ({now})"
    assert attributes["forecasts"] == "inactive"
    assert int(state.state) >= 2
    unknown = hass.states.get(snapshots)
    assert unknown is not None
    assert unknown.state == "unknown"  # the weather unavailable: no count shown
    hass.states.async_set(ENTITIES[Signal.FLOW], "45", {"unit_of_measurement": "°C"})
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert features_state(hass, entry).attributes["heat_available"] == "available"


async def test_the_texts_follow_home_assistants_language(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts
) -> None:
    """The texts are the instance's language, loaded at setup: Polish here; a language without
    a translation gets the English text."""
    hass.config.language = "pl"
    entry = await _setup(hass, zones, "water", without(Signal.FLAME))
    attributes = features_state(hass, entry).attributes
    assert attributes["cycles_missing_text"] == missing_text("flame", "pl")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    hass.config.language = "de"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    attributes = features_state(hass, entry).attributes
    assert attributes["cycles_missing_text"] == missing_text("flame", "en")


async def test_a_zone_that_cannot_tell_its_way_makes_the_low_flow_alarm_unavailable(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts
) -> None:
    """While it runs: a zone whose kind can tell no opening — a plain thermostat head, which VT
    gives no valve or relay of its own — makes the low-flow warning inactive: its entity,
    created while the rooms could tell, unavailable; the room back on a valve, it is available
    again. (W62: before, any zone VT told no share of did; now it is the zone's kind, never the
    reading of the moment — ``test_a_valve_lost_for_a_while_leaves_the_low_flow_alarm_available``.)"""
    entry = await _setup(hass, zones, "water", lambda options: None)
    registry = er.async_get(hass)
    alarm = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_alarm_low_flow"
    )
    assert alarm is not None
    state = hass.states.get(alarm)
    assert state is not None
    assert state.state != "unavailable"
    zones.configure(
        "living",
        thermostat_type="thermostat_over_climate",
        auto_regulation_mode=None,
        underlying_entity_ids=["climate.fake_living_trv"],
    )
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert features_state(hass, entry).attributes["low_flow_missing"] == ["valve_openings"]
    state = hass.states.get(alarm)
    assert state is not None
    assert state.state == "unavailable"
    zones.give_valves("living", 60)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get(alarm)
    assert state is not None
    assert state.state != "unavailable"
    assert features_state(hass, entry).attributes["low_flow"] == "available"


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "abc", None])
async def test_a_valve_lost_for_a_while_leaves_the_low_flow_alarm_available(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts, reading: str | None
) -> None:
    """W62: a valve (or relay) that reads nothing for a while no longer makes the warning
    inactive — the zone still tells by its kind, so the feature stays available and its entity
    is not unavailable: the alarm itself is held, then unknown (``settle``)."""
    entry = await _setup(hass, zones, "water", lambda options: None)
    registry = er.async_get(hass)
    alarm = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_alarm_low_flow"
    )
    assert alarm is not None
    zones.set_valve("living", reading)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    attributes = features_state(hass, entry).attributes
    assert attributes["low_flow"] == "available"
    assert not attributes.get("low_flow_missing")
    state = hass.states.get(alarm)
    assert state is not None
    assert state.state != "unavailable"


@pytest.mark.parametrize(("marked", "widest"), [(True, 0.6), (False, 0.0)])
async def test_a_zone_outside_the_boiler_on_purpose_is_a_path_for_the_water(
    hass: HomeAssistant,
    zones: FakeZones,
    forecasts: FakeForecasts,
    marked: bool,
    widest: float,
) -> None:
    """I14.8 (N28): a zone VT's central boiler leaves out on purpose — a radiator left open as
    the circuit's bypass, its thermostat not ticked in VT — is marked on its circuit; its open
    valve then counts as a path for the water in the low-flow warning, as a room's does. Not
    marked, it is no room and is not read: only the closed room counts."""
    from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind

    stairs = zones.add("stairs", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    zones.configure("stairs", used_by_controls_central_boiler=False)
    zones.give_valves("stairs", 60)  # W62: its valve as it stands, a way of 0.6

    def outside(options: dict[str, Any]) -> None:
        if marked:
            options["circuits"][0]["outside_boiler"] = [stairs]

    entry = await _setup(hass, zones, "water", outside)
    zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    zones.set_valve("living", 0)  # the room's valve stands closed, what VT's share says too
    hass.states.async_set(ENTITIES[Signal.PUMP_RUNNING], "on")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    alarm = entry.runtime_data.data.alarms[AlarmKind.LOW_FLOW]
    assert alarm.value == pytest.approx(widest)


async def test_a_zone_reporting_late_does_not_keep_an_entity_from_being_created(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts, hass_ws_client: Any
) -> None:
    """Negative: at setup the zone tells no valve opening (W62: its kind, as VT's settings name
    it, gives none — a thermostat VT has given no valve or relay yet). What only the running
    zones tell never keeps an entity from being created — nor removes it from the registry: the
    low-flow alarm is there, unavailable, and available once the zone is a valve VT drives.
    Inactive so, it is no alarm that "cannot be judged now" on the dashboard's Overview (F37,
    seen on 2026-12-11: an installation whose rooms report no valve): its feature is off."""
    MockConfigEntry(domain="opentherm_gw", data={"id": "gw"}).add_to_hass(hass)
    zone = zones.add("living", hvac_action="heating", on_percent=0.6)  # no valve told yet
    set_signals(hass)
    hass.states.async_set(ENTITIES[Signal.PUMP_RUNNING], "on")  # a pump known off settles it
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=water_options(zone))
    entry.add_to_hass(hass)
    await left_control_store(hass, entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert features_state(hass, entry).attributes["low_flow"] == "inactive"
    registry = er.async_get(hass)
    alarm = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_alarm_low_flow"
    )
    assert alarm is not None
    state = hass.states.get(alarm)
    assert state is not None
    assert state.state == "unavailable"
    assert observed(entry.runtime_data).alarms["alarm_low_flow"] is None  # not judged
    client = await connect(hass, hass_ws_client)
    reply = await client.ask("alarms")
    assert reply["success"] is True, reply
    assert "alarm_low_flow" not in reply["result"]["unknown"]
    zones.give_valves("living", 60)  # W62: VT drives it by a valve whose opening is read
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get(alarm)
    assert state is not None
    assert state.state != "unavailable"
    assert features_state(hass, entry).attributes["low_flow"] == "available"


# Attributes Home Assistant itself writes, which the integration does not name.
HA_ATTRIBUTES = frozenset(
    {
        "friendly_name",
        "icon",
        "device_class",
        "unit_of_measurement",
        "state_class",
        "options",
        "restored",
        "supported_features",
        "assumed_state",
        "attribution",
        "entity_picture",
        "last_reset",
    }
)


@pytest.mark.parametrize("base", ["water", "relay"])
async def test_every_attribute_has_a_translated_name(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts, base: str
) -> None:
    """TB-36 (PB-76, PB-77): on the water and relay installations, once every entity has been
    written, every attribute outside Home Assistant's own has a translated name, and every
    state shown a text, in English and Polish."""
    entry = await _setup(hass, zones, base, lambda options: None)
    registry = er.async_get(hass)
    # A zone is shown by its own name, which needs no text (the critical zone, the reference).
    coordinator = entry.runtime_data
    names: set[object] = {coordinator.link.zone_name(room) for room in coordinator.link.rooms()}
    missing: set[str] = set()
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        if registered.disabled_by is not None:
            continue  # disabled by default: written only once the user enables it
        state = hass.states.get(registered.entity_id)
        assert state is not None, registered.entity_id
        key = registered.translation_key
        for attribute in set(state.attributes) - HA_ATTRIBUTES:
            for language in TEXTS:
                entity = TEXTS[language]["entity"][registered.domain].get(key, {})
                named = entity.get("state_attributes", {}).get(attribute, {}).get("name")
                if not named:
                    missing.add(f"{language} {registered.domain}.{key}.{attribute}")
        for language in TEXTS:
            if not _state_has_text(registered, state.state, language, names):
                missing.add(f"{language} {registered.domain}.{key} state {state.state}")
    assert not missing, "\n".join(sorted(missing))


def _state_has_text(
    registered: er.RegistryEntry, shown: str, language: str, names: set[object]
) -> bool:
    """TB-36: a state shown has a text — Home Assistant's own for a number, a time, unknown and
    unavailable, and for on/off of a device class whose words fit (a problem, a connection); the
    entity's own for a coded state and for on/off of a heat sensor, whose "Hot"/"Normal" would
    mislead (PB-76)."""
    if shown in ("unknown", "unavailable") or shown in names:
        return True
    states = TEXTS[language]["entity"][registered.domain].get(registered.translation_key, {})
    own = states.get("state", {})
    if registered.domain == "binary_sensor":
        if registered.original_device_class == BinarySensorDeviceClass.HEAT:
            return {"on", "off"} <= set(own)
        return shown in ("on", "off")
    if registered.domain == "switch":
        return shown in ("on", "off")
    try:
        float(shown)
    except ValueError:
        pass
    else:
        return True
    if dt_util.parse_datetime(shown) is not None:
        return True
    return shown in own


@pytest.mark.parametrize("with_return", [True, False])
async def test_the_flue_gas_trend_needs_the_return(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts, with_return: bool
) -> None:
    """TB-21 (P-85): a condensing boiler with its flue gas mapped has the flue gas alarm; the
    rising-flue-gas early warning, computed over the return, only with the return mapped."""
    change = (lambda options: None) if with_return else without(Signal.RETURN)
    entry = await _setup(hass, zones, "water", change)
    keys = created(hass, entry)
    assert "alarm_flue_gas_high" in keys
    assert ("alarm_flue_gas_rising" in keys) is with_return
