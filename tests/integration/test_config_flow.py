"""Config flow and options flow: simple and advanced paths, errors, level switch."""

from __future__ import annotations

import copy
from functools import partial
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from pytest_homeassistant.common import (
    MockConfigEntry,
    MockModule,
    mock_integration,
)

from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from . import control_chain
from .harness import VT_HELPER, WEATHER_ENTITY, FakeBoiler, FakeZones

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture(autouse=True)
async def _mocked_integrations_stop_unloaded(hass: HomeAssistant):
    """The MQTT and OpenTherm Gateway entries a test marks as running are only marks: they are
    not running when Home Assistant stops, so it does not try to unload them. First, the reload
    a saved options flow starts is let finish: one still running when Home Assistant's own
    teardown unloads the entries would set the entry up again behind it, and its control clock
    would outlive the test — how fast the machine is would decide (Z1)."""
    yield
    await hass.async_block_till_done()
    for entry in hass.config_entries.async_entries():
        if entry.domain in ("mqtt", "opentherm_gw") and entry.state is ConfigEntryState.LOADED:
            entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
def entities(hass: HomeAssistant, zones: FakeZones) -> dict[str, str]:
    boiler = FakeBoiler(hass)
    boiler.set_many(
        {
            Signal.FLAME: False,
            Signal.FLOW: 30.0,
            Signal.RETURN: 28.0,
            Signal.PRESSURE: 1.5,
            Signal.FLUE_GAS: 30.0,
            Signal.MODULATION: 0.0,
        }
    )
    hass.states.async_set(WEATHER_ENTITY, "cloudy", {"temperature": 5.0})
    hass.states.async_set("switch.fireplace", "off")
    hass.states.async_set(
        "sensor.heater_power", "0", {"device_class": "power", "unit_of_measurement": "W"}
    )
    hass.states.async_set("sensor.humidity", "50", {"device_class": "humidity"})
    # The MQTT integration set up and running: the OTGW firmware's path needs it (P-69).
    MockConfigEntry(domain="mqtt", state=ConfigEntryState.LOADED).add_to_hass(hass)
    return {
        "living": zones.add("living"),
        "bedroom": zones.add("bedroom"),
        "flame": boiler.entity(Signal.FLAME),
        "flow": boiler.entity(Signal.FLOW),
        "return": boiler.entity(Signal.RETURN),
        "pressure": boiler.entity(Signal.PRESSURE),
        "flue_gas": boiler.entity(Signal.FLUE_GAS),
        "modulation": boiler.entity(Signal.MODULATION),
    }


async def step(hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    """One answer in the setup. I7: where it returns the menu, the walk goes on as the wizard
    went before the menu — "Configuration incomplete" opens the first section left, in the
    wizard's order, and "Create" makes the entry."""
    answered = str(result.get("step_id", ""))
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], control_chain.answer(result, curve_answer(result, data))
    )
    result = await control_chain.again(hass.config_entries.flow, result, answered)
    return await through_menu(hass, result)


def curve_answer(result: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    """I8.7a (decision F2): the curve step no longer asks the highest water temperature — it is
    the circuit's; I8.7b (F1): a circuit's form no longer offers the next one — each is a menu
    item. An answer written before keeps the rest."""
    if result.get("step_id") == "control_curve":
        return {k: v for k, v in data.items() if k != "hard_max"}
    if result.get("step_id") == "circuit" and data.get("add_another") is False:
        return {k: v for k, v in data.items() if k != "add_another"}
    return data


async def through_menu(hass: HomeAssistant, result: dict[str, Any]) -> dict[str, Any]:
    """The menu passed as the wizard went; the "Boiler interface" item (I8, decision D2), which
    the steps before it did not have, answered on the way (``answer_interface``)."""
    flow = hass.config_entries.flow
    while result["type"] is FlowResultType.MENU:
        # I14.4: "Create" may come before every section is confirmed; the walk goes on through
        # them all, as the wizard went, while "Configuration incomplete" is offered.
        if "finish" in result["menu_options"] and "incomplete" not in result["menu_options"]:
            result = await control_chain.leftovers(flow, result)  # I8 (H): moved answers
            if result["type"] is not FlowResultType.MENU:
                break
        menu = list(result["menu_options"])
        choice = "incomplete" if "incomplete" in menu else "finish"
        result = await flow.async_configure(result["flow_id"], {"next_step_id": choice})
        if control_chain.is_control_form(result) and control_chain.no_step_of_its_own(
            result, menu, flow
        ):
            # I8 (H): a control item the chain had no step for, answered as the chain did.
            result = await control_chain.answer_shown(flow, result)
            continue
        if result.get("step_id") != "interface" or result.get("errors"):
            break
        result = await answer_interface(flow, result)
    return result


async def answer_interface(flow: Any, result: dict[str, Any]) -> dict[str, Any]:
    """The "Boiler interface" answered as the tests before it had the control step's: virtual
    where the connection allows it, else a gateway with an OpenTherm thermostat; the first
    gateway offered; the firmware's node ``n1``."""
    schema = {str(marker): validator for marker, validator in result["data_schema"].schema.items()}
    answer: dict[str, Any] = {}
    if "topology" in schema:
        offered = schema["topology"].config["options"]
        answer["topology"] = "virtual" if "virtual" in offered else "gateway_with_thermostat"
    if "gateway_id" in schema:
        options = getattr(schema["gateway_id"], "config", {}).get("options") or ["gw"]
        answer["gateway_id"] = options[0]
    if "mqtt_node" in schema:
        answer["mqtt_node"] = "n1"
    result = await flow.async_configure(result["flow_id"], answer)
    if result.get("step_id") == "interface" and not result.get("errors"):
        result = await flow.async_configure(
            result["flow_id"], answer | {"thermostat_kind": "opentherm"}
        )
    return result


# I15.4: "Boiler signals" and "Boiler" became the boiler's panels, each one form.
PANEL_STEPS = ("heating", "hot_water", "faults", "gas_power", "wired_thermostat")


def panel_set(
    options: dict[str, Any], *panels: str, answers: dict[str, Any] | None = None
) -> set[str]:
    """I15.4: what the given panels ask, together — the boiler step's fields are Heating's,
    Faults and safety's and Gas and power's now."""
    from custom_components.vtherm_smart_boiler.config_flow import panel_fields

    return {key for panel in panels for key in panel_fields(options, panel, answers)}


def signal_fields(options: dict[str, Any], answers: dict[str, Any] | None = None) -> set[str]:
    """I15.4: every signal the boiler's panels ask — the signals step asked them in one form —,
    and the weather beside them."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        PANELS,
        SIGNAL_FIELDS,
        panel_fields,
    )

    asked = {key for panel in PANELS for key in panel_fields(options, panel, answers)}
    return {key for key in asked if key in SIGNAL_FIELDS or key == "weather"}


async def walk_panels(
    hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any], *, options: bool = False
) -> dict[str, Any]:
    """I15.4: every panel the walk reaches answered from one flat set of answers — what the
    signals and the boiler steps were given —, each with the fields it asks (an empty field is
    left empty, as a user leaves it), shown again with the fields an answer reveals; on until a
    form that is no panel, or one that refuses its answer. In the options, ``result`` is a
    panel's form, and the walk ends at the menu."""
    manager = hass.config_entries.options if options else hass.config_entries.flow
    showings = 0
    while result.get("type") is FlowResultType.FORM and result.get("step_id") in PANEL_STEPS:
        showings += 1
        assert showings < 12, result
        shown = {str(m) for m in result["data_schema"].schema}
        answer = {k: v for k, v in data.items() if k in shown}
        answered = result["step_id"]
        result = await manager.async_configure(result["flow_id"], answer)
        if result.get("errors"):
            return result
        if result.get("step_id") == answered:
            continue  # shown again with the fields the answer revealed (A2)
        if not options:
            result = await through_menu(hass, result)
            if result.get("errors"):  # a problem the setup's check found, on its step
                return result
    return result


async def options_panels(
    hass: HomeAssistant, entry_id: str, data: dict[str, Any], *, save: bool = True
) -> dict[str, Any]:
    """I15.4: the options' panels that ask any of ``data``'s keys opened in the menu's order,
    each answered with what it shows and those keys, then — with ``save`` — "Save and finish".
    Returns the flow's last answer: a refusing form with its errors, or the menu unsaved."""
    manager = hass.config_entries.options
    menu = await manager.async_init(entry_id)
    for panel in PANEL_STEPS:
        if panel not in menu["menu_options"] or not set(data) & panel_keys(panel):
            continue
        form = await manager.async_configure(menu["flow_id"], {"next_step_id": panel})
        answer = control_chain.form_values(form) | data
        for _ in range(4):  # shown again with the fields an answer reveals (A2)
            shown = {str(m) for m in form["data_schema"].schema}
            form = await manager.async_configure(
                form["flow_id"], {k: v for k, v in answer.items() if k in shown and v is not None}
            )
            if form["type"] is not FlowResultType.FORM or form.get("errors"):
                break
        if form["type"] is not FlowResultType.MENU:
            return form
        menu = form
    if not save:
        return menu
    result = await manager.async_configure(menu["flow_id"], {"next_step_id": "save"})
    await hass.async_block_till_done()
    return result


def panel_keys(panel: str) -> set[str]:
    """Every field a panel may ask, as its texts name them."""
    import json
    from pathlib import Path

    from custom_components.vtherm_smart_boiler import config_flow

    path = Path(config_flow.__file__).parent / "translations" / "en.json"
    return set(json.loads(path.read_text(encoding="utf-8"))["options"]["step"][panel]["data"])


# The setup's first panels (I6.1) answered for an installation as the tests before them had it.
PANEL_FOR_CLASS = {
    "flow_setpoint": ("other_entity", "full"),
    "on_off": ("relay", "on_off"),
    "read_only": ("read_only", "monitor"),
    # Never derived by the panels: an entry made before them may still have it.
    "curve_only": ("read_only", "monitor"),
}
PANEL_KEYS = ("connection", "control_mode", "heat_source", "type", "dhw_priority")


async def start_setup(
    hass: HomeAssistant,
    connection: str = "read_only",
    mode: str = "monitor",
    *,
    source: str = "gas",
    kind: str = "single",
    technology: str = "condensing",
) -> dict[str, Any]:
    """A setup started, its first panels answered (I6.1): the name and level come next. I15.4:
    the technology is the connection's."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "connection"
    answer = {"connection": connection, "heat_source": source, "type": kind}
    result = await step(hass, result, answer | {"technology": technology})
    assert result["step_id"] == "mode"
    answered = {"control_mode": mode}
    result = await step(hass, result, answered)
    # W33: a control mode picked shows "Control mode" again with the outdoor cut-off.
    result = await control_chain.cutoff_round(partial(step, hass), result, answered)
    assert result["step_id"] == "name"
    return result


@pytest.mark.parametrize(
    ("language", "name"), [("en", "Boiler"), ("pl", "Kocioł"), ("xx", "Boiler")]
)
async def test_the_default_name_is_in_home_assistants_language(
    hass: HomeAssistant, language: str, name: str
) -> None:
    """PB-83: the device's default name comes from a translated text, so Polish entity names and
    IDs do not start with the English "Boiler". Negative: a language without a translation
    falls back to English."""
    hass.config.language = language
    result = await start_setup(hass)
    assert form_default(result, "name") == name
    # 2026-12-05: the Boiler page in the sidebar, beside the level of detail; on by default.
    assert form_default(result, "sidebar_page") is True


async def test_simple_flow_creates_an_entry(hass: HomeAssistant, entities: dict[str, str]) -> None:
    result = await start_setup(hass, kind="single_tank")
    assert result["type"] is FlowResultType.FORM
    answers = {"name": "My boiler", "level": "simple", "sidebar_page": False}
    result = await step(hass, result, answers)
    assert result["step_id"] == "heating"  # I15.4: the first of the boiler's panels
    result = await step(
        hass,
        result,
        {
            "flame": entities["flame"],
            "flow": entities["flow"],
            "return": entities["return"],
            "modulation": entities["modulation"],
            "weather": WEATHER_ENTITY,
        },
    )
    assert result["step_id"] == "hot_water"  # a tank: hot water
    result = await step(hass, result, {})
    assert result["step_id"] == "faults"
    assert "flue_gas" not in result["data_schema"].schema  # advanced only
    result = await step(hass, result, {})
    assert result["step_id"] == "gas_power"
    # The maximum power is asked with the modulation (E1).
    assert "boiler_max_power" in result["data_schema"].schema
    result = await step(hass, result, {"boiler_min_power": 4.0, "boiler_max_power": 24.0})
    assert result["step_id"] == "circuit"
    # I12.11: the only circuit takes every room VT hands over — no room field; its emitter
    # lists offer every room (none listed: radiators).
    fields = set(map(str, result["data_schema"].schema))
    assert {"underfloor", "convectors"} <= fields
    assert not {"zones", "area", "devices"} & fields
    living = [entities["living"]]
    both = {"control": "unmixed_shared", "underfloor": living, "convectors": living}
    result = await step(hass, result, both)
    assert result["errors"] == {"underfloor": "emitter_twice"}
    result = await step(hass, result, both | {"convectors": []})
    # No building section at any level (I14.11): it is measured.
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "My boiler"
    options = result["options"]
    assert options["level"] == "simple"
    assert options["sidebar_page"] is False  # the Boiler page left out of the sidebar
    assert options["signals"] == {
        "flame": entities["flame"],
        "flow": entities["flow"],
        "return": entities["return"],
        "modulation": entities["modulation"],
    }
    assert options["weather"] == WEATHER_ENTITY
    # I14.11: no design outdoor temperature — the building is measured only.
    assert options["parameters"] == {"boiler_min_power": 4.0, "boiler_max_power": 24.0}
    assert options["circuits"] == [
        {"id": "main", "control": "unmixed_shared", "underfloor": [entities["living"]]}
    ]
    assert "zones" not in options  # no zone list of the plugin's (I12.11)
    assert "building" not in options
    assert "monitor" not in options
    # I6.1: the panels' answers, the class and the hot-water kind following from them.
    assert options["boiler"] == {
        "connection": "read_only",
        "heat_source": "gas",
        "type": "single_tank",
        "dhw": "storage",
        "control_mode": "monitor",
        "technology": "condensing",
        "condensing": True,
        "dhw_priority": True,
        "class": "read_only",
    }
    await hass.async_block_till_done()


def test_signals_that_cannot_work_are_not_asked() -> None:
    """I14.6 (N5): the wired thermostat's setpoint and room temperature are not asked where the
    gateway's terminals hold nothing (stand-alone, or nothing on them); the boiler's electric
    power only for a relay — it proves a relay-driven boiler heats."""

    def asked(boiler: dict[str, Any], control: dict[str, Any]) -> set[str]:
        options = {"level": "advanced", "boiler": boiler, "control": control}
        return set(signal_fields(options))

    otgw = {"connection": "otgw_mqtt", "control_mode": "full"}
    with_thermostat = {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    assert {"room_setpoint", "room_temperature"} <= asked(otgw, with_thermostat)
    for control in ({"topology": "gateway_standalone"}, {"thermostat_kind": "none"}):
        assert not {"room_setpoint", "room_temperature"} & asked(otgw, control)
    assert "boiler_power" not in asked(otgw, with_thermostat)
    relay = {"connection": "relay", "control_mode": "on_off", "relay_reads_boiler": False}
    assert "boiler_power" in asked(relay, {})


def firmware_entities(hass: HomeAssistant, top: object, node: object) -> dict[str, str]:
    """The entities the OTGW firmware's MQTT topics feed under the topic and node answered, as
    its device file suggests them (T5)."""
    from custom_components.vtherm_smart_boiler.config_flow import mqtt_entities
    from custom_components.vtherm_smart_boiler.control_config import Connection, connection_form

    form = connection_form(Connection.OTGW_MQTT)
    assert form is not None
    return mqtt_entities(hass, form.suggest, {"mqtt_top": top, "mqtt_node": node})


async def test_the_firmwares_entities_are_suggested_from_its_topics(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.6 (N4): over the OTGW firmware's MQTT, the entities its value topics feed — under the
    topic and node already answered — are filled in, one per field; a topic two entities share
    suggests nothing. Read from MQTT's debug data: where it is not there, nothing is suggested,
    and the form opens as ever."""
    from types import SimpleNamespace

    base = "OTGW/value/otgw-1/"
    debug = {
        "sensor.boiler_water": {"subscriptions": {f"{base}Tboiler": 1}},
        "binary_sensor.flame": {"subscriptions": {f"{base}flame": 1}},
        "sensor.a": {"subscriptions": {f"{base}Tret": 1}},
        "sensor.b": {"subscriptions": {f"{base}Tret": 1}},
        "sensor.elsewhere": {"subscriptions": {"other/value/x/Toutside": 1}},
    }
    hass.data["mqtt"] = SimpleNamespace(debug_info_entities=debug)
    assert firmware_entities(hass, "OTGW/", "otgw-1") == {
        "flow": "sensor.boiler_water",
        "flame": "binary_sensor.flame",
    }
    assert firmware_entities(hass, "OTGW", None) == {}  # no node answered yet
    hass.data["mqtt"] = SimpleNamespace()  # another version's shape
    assert firmware_entities(hass, "OTGW", "otgw-1") == {}
    del hass.data["mqtt"]
    assert firmware_entities(hass, "OTGW", "otgw-1") == {}


async def test_the_firmwares_hot_water_entities_are_suggested_past_its_climates(
    hass: HomeAssistant,
) -> None:
    """I14.20: the firmware's hot water — Tdhw, TdhwSet, dhw_enable — suggested by the field's
    own domains: the firmware's "DHW Control" climate reads the same topics and is no candidate,
    so "hot water active" is suggested beside it too; a number of the user's whose state is
    TdhwSet is the setpoint's control."""
    from types import SimpleNamespace

    base = "OTGW/value/otgw-1/"
    climate = {f"{base}{label}": 1 for label in ("Tdhw", "TdhwSet", "domestichotwater")}
    debug = {
        "climate.dhw_control": {"subscriptions": climate | {f"{base}dhw_enable": 1}},
        "sensor.tdhw": {"subscriptions": {f"{base}Tdhw": 1}},
        "sensor.tdhwset": {"subscriptions": {f"{base}TdhwSet": 1}},
        "number.dhw_setpoint": {"subscriptions": {f"{base}TdhwSet": 1}},
        "binary_sensor.dhw_enable": {"subscriptions": {f"{base}dhw_enable": 1}},
        "binary_sensor.dhw": {"subscriptions": {f"{base}domestichotwater": 1}},
    }
    hass.data["mqtt"] = SimpleNamespace(debug_info_entities=debug)
    assert firmware_entities(hass, "OTGW", "otgw-1") == {
        "dhw_active": "binary_sensor.dhw",
        "dhw_temperature": "sensor.tdhw",
        "dhw_setpoint": "sensor.tdhwset",
        "dhw_setpoint_control": "number.dhw_setpoint",
        "dhw_enabled": "binary_sensor.dhw_enable",
    }
    # Without a writable entity of the user's that reads TdhwSet: the firmware's own climate.
    del debug["number.dhw_setpoint"]
    assert (
        firmware_entities(hass, "OTGW", "otgw-1")["dhw_setpoint_control"] == "climate.dhw_control"
    )


async def test_the_firmwares_flue_gas_is_suggested_too(hass: HomeAssistant) -> None:
    """The flue gas (ID 33, ``Texhaust``), once only in the report times' table, is suggested as
    every other signal the firmware publishes: the form's labels are the reports' own."""
    from types import SimpleNamespace

    debug = {"sensor.exhaust": {"subscriptions": {"OTGW/value/otgw-1/Texhaust": 1}}}
    hass.data["mqtt"] = SimpleNamespace(debug_info_entities=debug)
    assert firmware_entities(hass, "OTGW", "otgw-1") == {"flue_gas": "sensor.exhaust"}


# The OTGW firmware 1.7.5's labels, as its sources spell them (research/diy/otgw-firmware/v1.7.5:
# OTGW-Core.h the IDs' names, OTGW-Core.ino the status bits).
FIRMWARE_LABELS = {
    Signal.FLAME: "flame",
    Signal.FLOW: "Tboiler",
    Signal.RETURN: "Tret",
    Signal.MODULATION: "RelModLevel",
    Signal.PRESSURE: "CHPressure",
    Signal.DHW_ACTIVE: "domestichotwater",
    Signal.CH_ACTIVE: "centralheating",
    Signal.FAULT_INDICATION: "fault",
    Signal.OUTDOOR: "Toutside",
    Signal.FLUE_GAS: "Texhaust",
    Signal.CH_SETPOINT: "TSet",
    Signal.FAILED_IGNITIONS: "BurnerUnsuccessfulStarts",
    Signal.FLAME_LOSSES: "FlameSignalTooLow",
    Signal.DHW_TEMPERATURE: "Tdhw",
    Signal.DHW_SETPOINT: "TdhwSet",
    Signal.DHW_ENABLED: "dhw_enable",
}


async def test_the_firmwares_labels_are_one_table(hass: HomeAssistant) -> None:
    """The OTGW firmware's value labels are the firmware's own, and the report times and the
    signals form's suggestions read the same label for every signal — both the device file's
    list (T5, T8), the code's own list (``control_config.OTGW_TOPICS``) standing in for the
    report times where no checked file gives the connection, the hot-water setpoint's control
    taking the setpoint's — and no other module of the plugin spells a label, so a second table
    cannot come back and drift from the first."""
    import ast
    from pathlib import Path

    from custom_components.vtherm_smart_boiler import control_config
    from custom_components.vtherm_smart_boiler.const import DHW_SETPOINT_CONTROL
    from custom_components.vtherm_smart_boiler.control_config import (
        CONNECTION_READINGS,
        OTGW_TOPICS,
        Connection,
        connection_abilities,
        connection_form,
    )
    from custom_components.vtherm_smart_boiler.transport.mqtt_reports import report_topics

    form = connection_form(Connection.OTGW_MQTT)
    abilities = connection_abilities(Connection.OTGW_MQTT)
    assert form is not None
    assert abilities is not None
    suggested = dict(form.suggest.labels)
    assert dict(OTGW_TOPICS) == FIRMWARE_LABELS
    setup = {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
    heard = report_topics(abilities.readings, setup, list(Signal))
    assert heard == report_topics(CONNECTION_READINGS[Connection.OTGW_MQTT], setup, list(Signal))
    assert len(heard) == len(OTGW_TOPICS)  # one topic per signal: no label shared
    assert set(suggested) == {s.value for s in OTGW_TOPICS} | {DHW_SETPOINT_CONTROL}
    for signal, label in OTGW_TOPICS.items():
        assert heard[f"OTGW/value/otgw-1/{label}"] == {signal}
        assert suggested[signal.value] == label
    assert suggested[DHW_SETPOINT_CONTROL] == OTGW_TOPICS[Signal.DHW_SETPOINT]
    # No label spelled anywhere else in the plugin (the flame's is its signal's name as well). The
    # one word left out: "fault" is also the plugin's own name for a value of Control state and of
    # its stores — why the circuit the boiler mixes was given back (W32) —, no firmware's label.
    package = Path(control_config.__file__).parent
    labels = set(OTGW_TOPICS.values()) - {signal.value for signal in Signal} - {"fault"}
    found = [
        (path.relative_to(package).as_posix(), node.value)
        for path in sorted(package.rglob("*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in labels
    ]
    assert sorted(found) == sorted(("control_config.py", label) for label in labels)


async def test_a_hot_water_control_is_never_an_entity_control_sets_nor_vts(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.20: the page would change a value the plugin sets — refused; so is any of VT's
    entities, its thermostats first: hot water has no VT thermostat (the owner, 2026-11-30). The
    user's own entity is taken — a climate of another integration too —, and nothing of the
    plugin's reads it as a signal or gives it an age limit."""
    from homeassistant.helpers import entity_registry as er

    from custom_components.vtherm_smart_boiler.config_flow import (
        SIGNAL_FIELDS,
        hot_water_control_error,
    )

    registry = er.async_get(hass)
    room = registry.async_get_or_create("climate", "versatile_thermostat", "room").entity_id
    tank = registry.async_get_or_create("climate", "mqtt", "otgw-1-dhw_control").entity_id
    options = {"control": {"setpoint_entity": "number.ch_setpoint"}}
    used = {"dhw_setpoint_control": "number.ch_setpoint"}
    assert hot_water_control_error(hass, options, used) == {
        "dhw_setpoint_control": "dhw_control_used_by_control"
    }
    assert hot_water_control_error(hass, options, {"dhw_setpoint_control": room}) == {
        "dhw_setpoint_control": "dhw_control_of_vt"
    }
    assert hot_water_control_error(hass, options, {"dhw_enable_control": room}) == {
        "dhw_enable_control": "dhw_control_of_vt"
    }
    assert hot_water_control_error(hass, options, {"dhw_setpoint_control": tank}) == {}
    assert hot_water_control_error(hass, options, {"dhw_setpoint_control": "number.dhw"}) == {}
    assert "climate" in SIGNAL_FIELDS["dhw_setpoint_control"][0]["domain"]
    stored = {"signals": {"dhw_temperature": "sensor.tank", "dhw_heat_now": "script.heat"}}
    assert set(EntryConfig.from_options(stored).signals) == {Signal.DHW_TEMPERATURE}


# --- I19.2: an entity control writes or reads is none of the hot-water controls, both ways ---

DHW_NUMBER = "number.dhw_setpoint"
DHW_SWITCH = "switch.dhw_on"
READ_BACK = "sensor.boiler_setpoint_read_back"
# The writable entity's own answers: a setpoint, a heating switch, an external-control switch.
ENTITY_DETAILS = {
    "setpoint_entity": "number.boiler_flow",
    "write_type": "held",
    "ch_entity": "switch.boiler_ch",
    "ch_write_type": "held",
    "hand_back": "switch",
    "hand_back_entity": "switch.external_control",
    "hand_back_entity_write_type": "held",
}
# Each of the step's entities, with the hot-water control of its kind.
HOT_WATER_OF_KIND = {
    "setpoint_entity": ("dhw_setpoint_control", DHW_NUMBER),
    "ch_entity": ("dhw_enable_control", DHW_SWITCH),
    "hand_back_entity": ("dhw_enable_control", DHW_SWITCH),
}
CLASH = "dhw_control_used_by_control"


def both_kinds_of_entities(hass: HomeAssistant) -> None:
    """The control's own entities and the user's hot-water ones, each as Home Assistant has it."""
    hass.states.async_set(DHW_NUMBER, "50", {"unit_of_measurement": "°C"})
    hass.states.async_set(DHW_SWITCH, "on")
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    hass.states.async_set("switch.boiler_ch", "on")
    hass.states.async_set("switch.external_control", "off")
    hass.states.async_set(READ_BACK, "45", {"unit_of_measurement": "°C"})


async def to_entity_step(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """The entity path, virtual, its read-back an entity of its own, up to the writable entity."""
    result = await open_control(hass, entry_id)
    answer = {"write_path": "entity", "topology": "virtual", "confirmed_entity": READ_BACK}
    result = await options_step(hass, result, answer)
    assert result["step_id"] == "control_entity"
    return result


async def as_combi(hass: HomeAssistant, entry_id: str) -> None:
    """The boiler a combi, so the options ask hot water (I14.20) — the connection's answers in
    the tests' walks make it a boiler for heating only."""
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    boiler = dict(entry.options["boiler"]) | {"type": "combi", "dhw": "combi"}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
    await hass.async_block_till_done()


async def control_saved(hass: HomeAssistant, result: dict[str, Any]) -> None:
    """The control items after the writable entity answered at their defaults, and saved."""
    for _ in range(5):
        if result["type"] is not FlowResultType.FORM:
            break
        result = await options_step(hass, result, {"hard_min": 25, "write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()


@pytest.mark.parametrize("field", list(HOT_WATER_OF_KIND))
async def test_the_control_step_refuses_a_hot_water_control_picked_before(
    hass: HomeAssistant, entities: dict[str, str], field: str
) -> None:
    """I19.2 (mixed up): hot water answered first, then the writable entity — the heating
    target, the heating switch or the external-control switch picked as one of the hot-water
    controls is refused on its field, with the hot-water panel's own error: control would write
    heating water into hot water's setpoint, or switch hot water off. Nothing is saved.
    Negative: entities of their own pass."""
    both_kinds_of_entities(hass)
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    await answer_panels(hass, entry_id, "other_entity")
    await as_combi(hass, entry_id)
    key, picked = HOT_WATER_OF_KIND[field]
    result = await options_panels(hass, entry_id, {key: picked})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await to_entity_step(hass, entry_id)
    result = await options_step(hass, result, ENTITY_DETAILS | {field: picked})
    assert (result["step_id"], result["errors"]) == ("control_entity", {field: CLASH})
    assert picked not in hass.config_entries.async_get_entry(entry_id).options["control"].values()
    result = await options_step(hass, result, ENTITY_DETAILS)
    assert result["step_id"] == "control_curve"


@pytest.mark.parametrize("field", list(HOT_WATER_OF_KIND))
async def test_the_hot_water_panel_refuses_a_control_entity_picked_before(
    hass: HomeAssistant, entities: dict[str, str], field: str
) -> None:
    """I19.2: the other order — the writable entity saved first, then hot water: each of the
    control's entities picked as the hot-water control of its kind is refused there. Negative:
    the user's own hot-water entity is taken, and control's are kept."""
    both_kinds_of_entities(hass)
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_entity_step(hass, entry_id)
    result = await options_step(hass, result, ENTITY_DETAILS)
    await control_saved(hass, result)
    await as_combi(hass, entry_id)
    key, own = HOT_WATER_OF_KIND[field]
    result = await options_panels(hass, entry_id, {key: ENTITY_DETAILS[field]})
    assert (result["step_id"], result["errors"]) == ("hot_water", {key: CLASH})
    result = await options_panels(hass, entry_id, {key: own})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    options = hass.config_entries.async_get_entry(entry_id).options
    assert options["signals"][key] == own
    assert options["control"][field] == ENTITY_DETAILS[field]


async def test_the_setup_refuses_a_hot_water_control_as_the_heating_target(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I19.2, in the setup: hot water's setpoint entity picked, then the same entity as the
    heating target — refused, as in the options. Negative: the boiler's own setpoint passes."""
    both_kinds_of_entities(hass)
    flow = hass.config_entries.flow
    result = await start_setup(hass, "other_entity", "full", kind="combi")
    result = await flow.async_configure(result["flow_id"], {"name": "Boiler", "level": "simple"})
    for item, answer in (
        ("interface", {"topology": "virtual"}),
        (
            "heating",
            {"flame": entities["flame"], "flow": entities["flow"], "ch_setpoint": READ_BACK},
        ),
        ("hot_water", {"dhw_setpoint_control": DHW_NUMBER}),
    ):
        assert result["type"] is FlowResultType.MENU, result
        result = await flow.async_configure(result["flow_id"], {"next_step_id": item})
        result = await flow.async_configure(result["flow_id"], answer)
        assert not result.get("errors"), result
    result = await flow.async_configure(result["flow_id"], {"next_step_id": "control"})
    assert result["step_id"] == "control_entity"
    details = {"setpoint_entity": DHW_NUMBER, "write_type": "expiring", "hand_back": "timeout"}
    result = await flow.async_configure(result["flow_id"], details)
    assert result["errors"] == {"setpoint_entity": CLASH}
    details["setpoint_entity"] = "number.boiler_flow"
    result = await flow.async_configure(result["flow_id"], details)
    assert not result.get("errors"), result


async def test_the_interface_refuses_a_hot_water_control_as_the_thermostats_setpoint(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I19.2: the "Boiler interface" item's entities too — the thermostat's own setpoint picked
    as hot water's setpoint entity is refused; the hot-water panel refuses the other order.
    Negative: the thermostat's own entity passes."""
    hass.states.async_set(DHW_NUMBER, "50", {"device_class": "temperature"})
    hass.states.async_set("number.thermostat_setpoint", "40", {"device_class": "temperature"})
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await options_panels(hass, entry_id, {"dhw_setpoint_control": DHW_NUMBER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await open_control(hass, entry_id)
    control = MQTT_CONTROL | {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    result = await options_step(hass, result, control)
    await control_saved(hass, result)
    await as_combi(hass, entry_id)
    result = await open_interface(hass, entry_id)
    interface = {
        "mqtt_top": "OTGW",
        "mqtt_node": "otgw-1",
        "topology": "gateway_with_thermostat",
        "thermostat_kind": "opentherm",
    }
    result = await options_step(
        hass, result, interface | {"thermostat_setpoint_entity": DHW_NUMBER}
    )
    assert result["errors"] == {"thermostat_setpoint_entity": CLASH}
    own = {"thermostat_setpoint_entity": "number.thermostat_setpoint"}
    result = await options_step(hass, result, interface | own)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await options_panels(
        hass, entry_id, {"dhw_setpoint_control": own["thermostat_setpoint_entity"]}
    )
    assert result["errors"] == {"dhw_setpoint_control": CLASH}


@pytest.mark.parametrize(
    ("read_back", "control"),
    [("ch_setpoint", "dhw_setpoint_control"), ("ch_enabled", "dhw_enable_control")],
)
def test_a_read_back_is_never_a_hot_water_control(read_back: str, control: str) -> None:
    """I19.2: the read-backs are boiler signals (I8.5b), picked in Heating, beside hot water's
    controls in the same section: one entity for both is refused in either panel, whichever is
    answered first, as one entity for two signals (X5.2). Negative: entities of their own."""
    from custom_components.vtherm_smart_boiler.config_flow import shared_signal_error

    entity = "number.both"
    # Control reads its writes back: asked; hot water's on/off, at the advanced level.
    writes = {"level": "advanced", "control": {"write_path": "entity"}}
    hot_water_first = writes | {"signals": {control: entity}}
    assert shared_signal_error(hot_water_first, {read_back: entity}, "heating") == {
        read_back: "entity_for_two_signals"
    }
    heating_first = writes | {"signals": {read_back: entity}}
    assert shared_signal_error(heating_first, {control: entity}, "hot_water") == {
        control: "entity_for_two_signals"
    }
    own = writes | {"signals": {control: "number.own"}}
    assert shared_signal_error(own, {read_back: entity}, "heating") == {}


def test_stored_options_with_a_hot_water_control_in_control_block_it() -> None:
    """I19.2 (mixed up): stored options — a hand edit, or saved before the form checked both
    ways — where the read-back the heating panel holds is hot water's setpoint entity: the
    blocker of its own, which the save's check and "Control on" both see. Negative: hot water's
    own entity, or none, blocks nothing."""
    from custom_components.vtherm_smart_boiler.config_flow import options_blockers

    options: dict[str, Any] = {
        "signals": {
            "flame": "binary_sensor.flame",
            "flow": "sensor.flow",
            "ch_setpoint": "sensor.gw_control_setpoint",
            "dhw_setpoint_control": "sensor.gw_control_setpoint",
        },
        "boiler": {"class": "flow_setpoint"},
        "circuits": [{"id": "main", "unmixed_underfloor": "no"}],  # I14.1
        "control": {
            "write_path": "opentherm_gw",
            "gateway_id": "gw",
            "topology": "gateway_standalone",
            "thermostat_kind": "none",
            "curve": {"slope": 1.0},
            "vt_boiler_helper": VT_HELPER,  # I12
        },
    }
    assert options_blockers(options) == ["control_entity_is_hot_water_control"]
    for own in ({"dhw_setpoint_control": "number.dhw"}, {}):
        signals = {k: v for k, v in options["signals"].items() if k != "dhw_setpoint_control"}
        assert options_blockers(options | {"signals": signals | own}) == []
    # A boiler type with hot water, or one not known: compared. Without hot water the panel is
    # hidden and its stored controls are used by nothing: not compared.
    for kind, blocked in (("combi", True), ("single_tank", True), ("single", False)):
        typed = options | {"boiler": {"class": "flow_setpoint", "type": kind}}
        assert (options_blockers(typed) == ["control_entity_is_hot_water_control"]) is blocked


async def test_a_hidden_hot_water_control_refuses_nothing_until_hot_water_returns(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I19.2: a boiler type without hot water hides the hot-water panel, and a hot-water control
    stored from before is used by nothing — no "heat now", no hot-water writes. It is not
    compared: the same entity as the heating target passes, and blocks nothing — the user could
    not clear it. The type switched back to one with hot water: the blocker returns."""
    from custom_components.vtherm_smart_boiler.config_flow import options_blockers

    both_kinds_of_entities(hass)
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    await answer_panels(hass, entry_id, "other_entity")  # a boiler for heating only
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["boiler"]["type"] == "single"
    signals = dict(entry.options["signals"]) | {"dhw_setpoint_control": DHW_NUMBER}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "signals": signals})
    await hass.async_block_till_done()
    result = await to_entity_step(hass, entry_id)
    result = await options_step(hass, result, ENTITY_DETAILS | {"setpoint_entity": DHW_NUMBER})
    assert (result["step_id"], result["errors"]) == ("control_curve", {})
    await control_saved(hass, result)
    options = dict(hass.config_entries.async_get_entry(entry_id).options)
    assert options["control"]["setpoint_entity"] == DHW_NUMBER
    assert "control_entity_is_hot_water_control" not in (options_blockers(options) or [])
    await as_combi(hass, entry_id)
    options = dict(hass.config_entries.async_get_entry(entry_id).options)
    assert "control_entity_is_hot_water_control" in (options_blockers(options) or [])


# --- I19.6: a read-back is no entity the options name in another role, both ways ---------------

READ_BACK_CLASH = "read_back_in_another_role"
# Control on the entity path, reading its writes back, with every other role a read-back could
# be mixed up with: a circuit run by other automation — its flow, request and need entities —,
# the weather, the heating target and switch, the external-control switch, the restart
# indicator, VT's helper and thresholds.
NAMED_ROLES: dict[str, Any] = {
    "level": "advanced",
    "weather": "weather.home",
    "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
    "boiler": {"class": "flow_setpoint"},
    "circuits": [
        {"id": "main", "control": "separate", "flow_entity": "sensor.circuit_flow",
         "request_entity": "binary_sensor.circuit_wants", "needed_entity": "sensor.circuit_need"},
    ],
    "control": {
        "write_path": "entity", "topology": "virtual", "setpoint_entity": "number.boiler_flow",
        "ch_entity": "switch.boiler_ch", "hand_back": "switch",
        "hand_back_entity": "switch.external", "restart_entity": "sensor.restarts",
        "vt_boiler_helper": "input_boolean.vt", "vt_device_threshold_entity": "number.vt_devices",
        "vt_power_threshold_entity": "number.vt_power", "curve": {"slope": 1.0},
    },
}  # fmt: skip
# The read-backs the Heating panel holds: the setpoint the boiler received, heating on/off.
STORED_READ_BACKS = NAMED_ROLES | {
    "signals": NAMED_ROLES["signals"]
    | {"ch_setpoint": "sensor.read_back", "ch_enabled": "binary_sensor.ch_echo"}
}


@pytest.mark.parametrize(
    ("signal", "entity"),
    [
        ("ch_setpoint", "sensor.circuit_flow"),
        ("ch_setpoint", "sensor.circuit_need"),
        ("ch_setpoint", "weather.home"),
        ("ch_setpoint", "sensor.restarts"),
        ("ch_setpoint", "number.vt_devices"),
        ("ch_setpoint", "switch.boiler_ch"),
        ("ch_enabled", "binary_sensor.circuit_wants"),
        ("ch_enabled", "switch.external"),
        ("ch_enabled", "input_boolean.vt"),
        ("ch_enabled", "number.vt_power"),
        ("ch_enabled", "number.boiler_flow"),
    ],
)
def test_heating_refuses_a_read_back_the_options_name_elsewhere(signal: str, entity: str) -> None:
    """I19.6 (mixed up): a read-back picked in Heating that the options already name in another
    role — a circuit's flow, request or need entity, the weather, the restart indicator, VT's
    helper or thresholds, a target of the other read-back's — is refused on its field: control
    would judge its writes, and a hand-back's release, by that entity's value."""
    from custom_components.vtherm_smart_boiler.config_flow import read_back_role_error

    # The panel's whole answer, as the form sends it: the weather it shows stays picked.
    answer = {"weather": NAMED_ROLES["weather"], signal: entity}
    assert read_back_role_error(NAMED_ROLES, answer, "heating") == {signal: READ_BACK_CLASH}


def test_heating_takes_a_read_back_of_its_own_or_its_own_target() -> None:
    """I19.6, negative: an entity of its own, the setpoint entity read back itself (it shows
    what it holds: unverified), the heating switch its own state, no read-back answered — none
    refused. Without control reading its writes back the CH setpoint is a signal like the others;
    options that cannot be read are the other checks' to name; another panel holds no read-back."""
    from custom_components.vtherm_smart_boiler.config_flow import read_back_role_error

    for answer in (
        {"ch_setpoint": "sensor.own", "ch_enabled": "binary_sensor.own"},
        {"ch_setpoint": "number.boiler_flow"},
        {"ch_enabled": "switch.boiler_ch"},
        {"ch_setpoint": None, "ch_enabled": ""},
        {},
    ):
        assert read_back_role_error(NAMED_ROLES, answer, "heating") == {}, answer
    clash = {"ch_setpoint": "sensor.circuit_flow"}
    monitor = NAMED_ROLES | {"control": {"write_path": "none"}}
    assert read_back_role_error(monitor, clash, "heating") == {}
    broken = NAMED_ROLES | {"circuits": [{"id": "main", "control": "teleport"}]}
    assert read_back_role_error(broken, clash, "heating") == {}
    assert read_back_role_error(NAMED_ROLES, {"pressure": "sensor.restarts"}, "faults") == {}


def test_heating_names_a_stored_clash_on_the_read_back_it_holds() -> None:
    """I19.6: a clash the options hold already — a read-back of the control section's own (a
    hand edit, taken first) that is a circuit's flow entity, or heating on/off's that is its
    request — is named on the read-back's field, which Heating shows wherever control reads it.
    Negative: the relay reads no read-back, so nothing is named on its path."""
    from custom_components.vtherm_smart_boiler.config_flow import read_back_role_error

    answer = {"weather": NAMED_ROLES["weather"], "flame": "binary_sensor.flame"}
    for key, entity, field in (
        ("confirmed_entity", "sensor.circuit_flow", "ch_setpoint"),
        ("ch_confirmed_entity", "binary_sensor.circuit_wants", "ch_enabled"),
    ):
        edited = NAMED_ROLES | {"control": NAMED_ROLES["control"] | {key: entity}}
        assert read_back_role_error(edited, answer, "heating") == {field: READ_BACK_CLASH}
        relay = edited | {"control": edited["control"] | {"write_path": "relay"}}
        assert read_back_role_error(relay, answer, "heating") == {}


@pytest.mark.parametrize(
    ("field", "entity"),
    [
        ("flow_entity", "sensor.read_back"),
        ("needed_entity", "sensor.read_back"),
        ("request_entity", "binary_sensor.ch_echo"),
        ("devices", ["switch.radiator", "binary_sensor.ch_echo"]),
        ("hand_back_entity", "binary_sensor.ch_echo"),
        ("restart_entity", "sensor.read_back"),
        ("thermostat_setpoint_entity", "binary_sensor.ch_echo"),
        ("vt_boiler_helper", "binary_sensor.ch_echo"),
        ("vt_device_threshold_entity", "sensor.read_back"),
        ("vt_power_threshold_entity", "binary_sensor.ch_echo"),
        ("setpoint_entity", "binary_sensor.ch_echo"),
        ("ch_entity", "sensor.read_back"),
    ],
)
def test_a_form_refuses_a_stored_read_back_in_another_role(field: str, entity: Any) -> None:
    """I19.6, the other order: a circuit's entities, the external-control switch, the interface's
    entities, VT's helper and thresholds, a target of the other read-back's — picked as one of
    the read-backs Heating holds: refused on its field."""
    from custom_components.vtherm_smart_boiler.config_flow import read_back_used_error

    assert read_back_used_error(STORED_READ_BACKS, {field: entity}, (field,)) == {
        field: READ_BACK_CLASH
    }


def test_a_form_takes_an_entity_that_is_no_read_back_or_its_own_target() -> None:
    """I19.6, negative: the setpoint entity read back itself and the heating switch its own
    state stay allowed; an entity of its own, an empty answer, a field not asked, or read-backs
    control does not read (monitoring only) refuse nothing. A read-back of the control section's
    own (a hand edit) counts as the signal's does."""
    from custom_components.vtherm_smart_boiler.config_flow import read_back_used_error

    fields = ("setpoint_entity", "ch_entity", "flow_entity", "devices")
    for answer in (
        {"setpoint_entity": "sensor.read_back", "ch_entity": "binary_sensor.ch_echo"},
        {"flow_entity": "sensor.own", "devices": ["switch.radiator"]},
        {"flow_entity": None, "devices": []},
    ):
        assert read_back_used_error(STORED_READ_BACKS, answer, fields) == {}, answer
    clash = {"restart_entity": "sensor.read_back"}
    assert read_back_used_error(STORED_READ_BACKS, clash, fields) == {}
    monitor = STORED_READ_BACKS | {"control": {"write_path": "none"}}
    assert read_back_used_error(monitor, clash, ("restart_entity",)) == {}
    edited = NAMED_ROLES | {
        "control": NAMED_ROLES["control"] | {"ch_confirmed_entity": "switch.echo"}
    }
    assert read_back_used_error(
        edited, {"hand_back_entity": "switch.echo"}, ("hand_back_entity",)
    ) == {"hand_back_entity": READ_BACK_CLASH}


def a_temperature(hass: HomeAssistant, *entities: str) -> None:
    for entity in entities:
        hass.states.async_set(
            entity, "45", {"device_class": "temperature", "unit_of_measurement": "°C"}
        )


async def test_a_read_back_and_a_circuits_flow_sensor_are_refused_both_ways(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I19.6 (mixed up), in the options: the read-back Heating holds picked as a circuit's own
    flow sensor is refused on the circuit's form; the circuit's flow sensor picked as the
    read-back is refused in Heating. Nothing is saved. Negative: entities of their own pass."""
    both_kinds_of_entities(hass)
    a_temperature(hass, READ_BACK, "sensor.mixed_flow")
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_entity_step(hass, entry_id)
    result = await options_step(hass, result, ENTITY_DETAILS)
    await control_saved(hass, result)
    result = await open_circuit(hass, entry_id)
    answer = {"control": "separate", "add_another": False}
    result = await options_step(hass, result, answer)  # the type reveals the sensor (I8, A2)
    result = await options_step(hass, result, answer | {"flow_entity": READ_BACK})
    assert (result["step_id"], result["errors"]) == ("circuit", {"flow_entity": READ_BACK_CLASH})
    assert "flow_entity" not in circuits_of(hass, entry_id)[0]
    result = await options_step(hass, result, answer | {"flow_entity": "sensor.mixed_flow"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    result = await options_panels(hass, entry_id, {"ch_setpoint": "sensor.mixed_flow"})
    assert (result["step_id"], result["errors"]) == ("heating", {"ch_setpoint": READ_BACK_CLASH})
    options = hass.config_entries.async_get_entry(entry_id).options
    assert options["signals"]["ch_setpoint"] == READ_BACK
    assert circuits_of(hass, entry_id)[0]["flow_entity"] == "sensor.mixed_flow"


async def test_heating_on_off_and_the_external_control_switch_are_refused_both_ways(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I19.6: heating on/off's read-back picked as the external-control switch is refused in
    Heating; the external-control switch picked as that read-back is refused on the writable
    entity's form. Negative: the heating switch read back as its own state passes."""
    both_kinds_of_entities(hass)
    hass.states.async_set("switch.ch_echo", "on")
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_entity_step(hass, entry_id)
    result = await options_step(hass, result, ENTITY_DETAILS)
    await control_saved(hass, result)
    result = await options_panels(hass, entry_id, {"ch_enabled": "switch.external_control"})
    assert (result["step_id"], result["errors"]) == ("heating", {"ch_enabled": READ_BACK_CLASH})
    result = await options_panels(hass, entry_id, {"ch_enabled": "switch.boiler_ch"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    result = await options_panels(hass, entry_id, {"ch_enabled": "switch.ch_echo"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    result = await to_entity_step(hass, entry_id)
    result = await options_step(
        hass, result, ENTITY_DETAILS | {"hand_back_entity": "switch.ch_echo"}
    )
    assert (result["step_id"], result["errors"]) == (
        "control_entity",
        {"hand_back_entity": READ_BACK_CLASH},
    )
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["hand_back_entity"] == "switch.external_control"


async def test_vts_helper_and_heating_on_off_are_refused_both_ways(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I19.6: VT's helper — VT's decision whether the boiler heats — picked as heating on/off's
    read-back is refused in Heating; the read-back picked as VT's helper is refused under "Link
    with Versatile Thermostat". Negative: a helper of its own passes."""
    hass.states.async_set("input_boolean.ch_echo", "on")
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_control_behaviour(hass, entry_id)
    await control_saved(hass, result)
    assert hass.config_entries.async_get_entry(entry_id).options["control"]["vt_boiler_helper"]
    result = await options_panels(hass, entry_id, {"ch_enabled": VT_HELPER})
    assert (result["step_id"], result["errors"]) == ("heating", {"ch_enabled": READ_BACK_CLASH})
    result = await options_panels(hass, entry_id, {"ch_enabled": "input_boolean.ch_echo"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    result = await to_control_behaviour(hass, entry_id)
    result = await options_step(hass, result, {"vt_boiler_helper": "input_boolean.ch_echo"})
    assert (result["step_id"], result["errors"]) == (
        "control_behaviour",
        {"vt_boiler_helper": READ_BACK_CLASH},
    )
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["type"] is FlowResultType.CREATE_ENTRY  # nothing more to ask stand-alone


async def test_the_setup_refuses_the_read_back_as_a_circuits_flow_sensor(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I19.6, in the setup: the read-back picked in Heating, then the same entity as a mixed
    circuit's own flow sensor — refused, as in the options. Negative: a sensor of its own
    passes."""
    a_temperature(hass, READ_BACK, "sensor.mixed_flow")
    flow = hass.config_entries.flow
    result = await start_setup(hass, "other_entity", "full")
    result = await flow.async_configure(result["flow_id"], {"name": "Boiler", "level": "advanced"})
    for item, answer in (
        ("interface", {"topology": "virtual"}),
        (
            "heating",
            {"flame": entities["flame"], "flow": entities["flow"], "ch_setpoint": READ_BACK},
        ),
    ):
        assert result["type"] is FlowResultType.MENU, result
        result = await flow.async_configure(result["flow_id"], {"next_step_id": item})
        result = await flow.async_configure(result["flow_id"], answer)
        assert not result.get("errors"), result
    result = await flow.async_configure(result["flow_id"], {"next_step_id": "circuit_1"})
    answer = {"control": "separate"}
    result = await flow.async_configure(result["flow_id"], answer)  # reveals the sensor (A2)
    assert "flow_entity" in {str(m) for m in result["data_schema"].schema}
    result = await flow.async_configure(result["flow_id"], answer | {"flow_entity": READ_BACK})
    assert result["errors"] == {"flow_entity": READ_BACK_CLASH}
    answer |= {"flow_entity": "sensor.mixed_flow"}
    result = await flow.async_configure(result["flow_id"], answer)
    assert not result.get("errors"), result


async def test_an_entity_feeding_two_signals_names_the_other_field(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.6 (N21): the error stands on the later field and names the other one, by its label,
    so it is not taken for a mistake in the field above it."""
    result = await start_setup(hass, "other_entity", "monitor", kind="combi")
    result = await step(hass, result, {"name": "Boiler", "level": "advanced"})
    answer = {"flame": entities["flame"], "flow": entities["flow"], "return": entities["flow"]}
    result = await step(hass, result, answer)
    assert result["errors"] == {"return": "entity_for_two_signals"}
    assert result["description_placeholders"]["other_signal"] == "Flow temperature"


async def test_in_fahrenheit_a_temperature_signal_without_a_unit_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.2: with Home Assistant in °F, a temperature entity that states no unit could hold a
    device's own °C or a template's °F: the signals step refuses it, naming the field; with
    its unit it is taken. In °C no unit is °C, as before (the other tests)."""
    from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

    hass.config.units = US_CUSTOMARY_SYSTEM
    hass.states.async_set("sensor.flow_no_unit", "50", {"device_class": "temperature"})
    result = await start_setup(hass, "other_entity", "monitor", kind="combi")
    result = await step(hass, result, {"name": "Boiler", "level": "advanced"})
    answer = {"flame": entities["flame"], "flow": "sensor.flow_no_unit"}
    result = await step(hass, result, answer)
    assert result["step_id"] == "heating"
    assert result["errors"] == {"flow": "temperature_without_unit"}
    hass.states.async_set(
        "sensor.flow_no_unit", "122", {"device_class": "temperature", "unit_of_measurement": "°F"}
    )
    result = await step(hass, result, answer)
    assert result["step_id"] != "heating"


async def test_a_circuits_form_marks_and_undoes_the_thermostats_outside_the_boiler(
    hass: HomeAssistant, entities: dict[str, str], zones: FakeZones
) -> None:
    """I14.8 (N28): a circuit's form offers VT's thermostats its central boiler leaves out —
    not a parent over other VT thermostats, nor one another circuit marks — as outside the
    boiler on purpose, with those it marks already; taking one off undoes it. Without any to
    offer, there is no field and the stored ones are kept."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        circuit_schema,
        outside_offered,
    )

    stairs = zones.add("stairs")
    garage = zones.add("garage")
    for zone_id in ("stairs", "garage"):
        zones.configure(zone_id, used_by_controls_central_boiler=False)
    kitchen = zones.add("kitchen")
    zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[entities["living"]],
    )
    circuits = [
        {"id": "main", "outside_boiler": [stairs]},
        {"id": "loft", "control": "separate", "outside_boiler": [garage]},
    ]
    offered = outside_offered(hass, circuits, 0, circuits[0])
    assert stairs in offered
    assert kitchen not in offered  # a parent
    assert garage not in offered  # another circuit's
    schema = circuit_schema({}, circuits[0], outside=offered)
    assert "outside_boiler" in schema.schema
    assert "outside_boiler" not in circuit_schema({}, circuits[0]).schema
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    one = {"id": "main", "unmixed_underfloor": "no", "outside_boiler": [stairs]}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": signals, "circuits": [one]}
    )
    entry.add_to_hass(hass)
    flow = hass.config_entries.options
    menu = await flow.async_init(entry.entry_id)
    result = await flow.async_configure(menu["flow_id"], {"next_step_id": "circuit_1"})
    assert form_default(result, "outside_boiler") == [stairs]
    answer = {"control": "unmixed_shared", "unmixed_underfloor": "no", "outside_boiler": []}
    result = await flow.async_configure(result["flow_id"], answer)
    if result["type"] is not FlowResultType.MENU:  # a revealed field: shown again
        result = await flow.async_configure(result["flow_id"], answer)
    result = await flow.async_configure(result["flow_id"], {"next_step_id": "save"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "outside_boiler" not in entry.options["circuits"][0]  # undone


async def test_a_straight_circuit_says_whether_it_feeds_underfloor_without_a_mixer(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.1: the circuit form asks a circuit straight from the boiler whether it feeds
    underfloor loops without their own mixer, right after its type and before the rooms — VT
    may not have handed any over yet — with the highest water temperature beside it (N11).
    "Yes" without the maximum is refused; another circuit type is not asked."""
    result = await start_setup(hass, "other_entity", "monitor", kind="combi")
    result = await step(hass, result, {"name": "Boiler", "level": "advanced"})
    answer = {"flame": entities["flame"], "flow": entities["flow"]}
    result = await walk_panels(hass, result, answer)
    assert result["step_id"] == "circuit"
    fields = [str(key) for key in result["data_schema"].schema]
    at = fields.index("control")
    assert fields[at + 1 : at + 3] == ["unmixed_underfloor", "max_flow"]
    answer = {"control": "unmixed_shared", "unmixed_underfloor": "yes"}
    result = await step(hass, result, answer)
    assert result["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    result = await step(hass, result, {"control": "passive_fixed"})
    assert "unmixed_underfloor" not in result["data_schema"].schema
    result = await step(hass, result, {"control": "unmixed_shared"})  # asked again
    assert "unmixed_underfloor" in result["data_schema"].schema
    result = await step(hass, result, answer | {"max_flow": 45})
    assert result.get("step_id") != "circuit"


async def test_advanced_flow_with_two_circuits(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    result = await start_setup(hass, "other_entity", "monitor", kind="combi")
    result = await step(hass, result, {"name": "Boiler", "level": "advanced"})
    assert result["step_id"] == "heating"
    answers = {
        "flame": entities["flame"],
        "flow": entities["flow"],
        "flue_gas": entities["flue_gas"],
        "modulation": entities["modulation"],  # the maximum and its meaning with it (E1)
        "modulation_scale": "capacity",
        # I14.14: the flue-gas limits are all the monitor asked; I15.4: in Faults and safety,
        # with the flue gas.
        "flue_gas_warning": 80,
        "flue_gas_alarm": 95,
    }
    result = await walk_panels(
        hass, result, answers | {"boiler_min_power": 30.0, "boiler_max_power": 20.0}
    )
    assert result["step_id"] == "gas_power"
    assert result["errors"] == {"base": "min_power_not_below_max"}
    result = await walk_panels(hass, result, answers)
    assert result["step_id"] == "circuit"
    result = await step(hass, result, {"control": "passive_fixed", "add_another": False})
    assert "fixed_temperature" in result["data_schema"].schema  # revealed: shown again (I8)
    assert not result["errors"]
    result = await step(hass, result, {"control": "passive_fixed", "add_another": False})
    assert result["errors"] == {"fixed_temperature": "fixed_temperature_missing"}
    # The only circuit yet: every room is its, no room field (I12.11).
    direct = {"control": "unmixed_shared", "max_flow": 45, "name": "Radiators"}
    assert "zones" not in result["data_schema"].schema
    result = await step(hass, result, direct)
    # Fed straight from the boiler: whether it feeds unmixed underfloor revealed — shown again
    # (I8, I14.1); its too-hot alarm is Faults and safety's (I15.4).
    assert "unmixed_underfloor" in result["data_schema"].schema
    assert "max_flow_alarm" not in result["data_schema"].schema
    assert "underfloor" in result["data_schema"].schema
    # Saved, back at the menu: each circuit an item, "Add circuit" after them (I8, F1).
    result = await hass.config_entries.flow.async_configure(result["flow_id"], direct)
    assert result["type"] is FlowResultType.MENU
    assert {"circuit_1", "add_circuit"} <= set(result["menu_options"])
    assert result["description_placeholders"]["circuit_1"] == "Radiators"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "add_circuit"}
    )
    assert result["step_id"] == "circuit"
    assert result["description_placeholders"]["name"] == "2"
    assert "zones" in result["data_schema"].schema  # a second circuit maps its rooms
    mixed = {"control": "separate"}
    result = await step(hass, result, mixed)  # a mixed circuit: its own flow sensor revealed
    assert "flow_entity" in result["data_schema"].schema
    mixed |= {"flow_entity": entities["return"], "zones": [entities["bedroom"]]}
    result = await step(hass, result, mixed)  # read: its emitters revealed
    assert "max_flow_alarm" not in result["data_schema"].schema  # I15.4: Faults and safety's
    result = await step(hass, result, mixed | {"underfloor": [entities["bedroom"]]})
    # No building section (I14.11): it is measured; I15.4: no monitor step.
    assert result["type"] is FlowResultType.CREATE_ENTRY  # monitoring only: no control steps
    options = result["options"]
    assert [c["id"] for c in options["circuits"]] == ["main", "circuit_2"]
    # I12.11: the first circuit, which took every room, keeps those the second does not take.
    assert options["circuits"][0]["zones"] == [entities["living"]]
    assert options["circuits"][1]["flow_entity"] == entities["return"]
    assert options["circuits"][1]["zones"] == [entities["bedroom"]]
    assert options["circuits"][1]["underfloor"] == [entities["bedroom"]]
    assert options["monitor"] == {"flue_gas_warning": 80, "flue_gas_alarm": 95}
    await hass.async_block_till_done()


def shown_only(result: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    """An answer without the fields its form does not show (I8, decision A3: a field shows only
    where it can work) — a relay's signals, the boiler's and the monitor's by what is mapped."""
    if result.get("type") is not FlowResultType.FORM:
        return data
    shown = {str(marker) for marker in result["data_schema"].schema}
    return {key: value for key, value in data.items() if key in shown}


async def create_entry(
    hass: HomeAssistant,
    entities: dict[str, str],
    level: str,
    zones: tuple[str, ...] = (),
    boiler_class: str = "flow_setpoint",
    *,
    panels: bool = False,
) -> str:
    """An entry made through the config flow; its boiler class decides which control paths the
    options offer (X8): the setpoint paths for a flow-setpoint boiler, the relay for on/off.
    ``panels``: keep the first panels' answers (I6.1); without, they are taken out afterwards,
    so the entry is one made before them — its control step offering the paths by class."""
    connection, _mode = PANEL_FOR_CLASS[boiler_class]
    # Monitoring only in the setup: with full control or on/off the setup sets control up in
    # full (I6 decision 11; I8 B7: "no control" is the mode now); the options do it here.
    result = await start_setup(hass, connection, "monitor")
    assert all(entities[zone] for zone in zones)
    result = await step(hass, result, {"name": "Boiler", "level": level})
    # I8 (decision E1): the modulation's meaning is asked with a modulation signal; I15.4: in
    # Heating, beside it.
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    if level == "advanced":
        signals |= {"modulation": entities["modulation"], "modulation_scale": "capacity"}
    result = await walk_panels(hass, result, signals)
    # I12.11: the only circuit takes every room VT hands over — no room field; ``zones`` are
    # the rooms the test expects VT to hand over (the harness's, all of them).
    result = await step(hass, result, shown_only(result, {"control": "unmixed_shared"}))
    # I14.14: the monitor's step asks only the flue-gas limits, with a flue-gas sensor — none here,
    # so the advanced setup has no monitor step either.
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    if not panels:
        boiler = {k: v for k, v in entry.options["boiler"].items() if k not in PANEL_KEYS}
        boiler["class"] = boiler_class
        hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
        await hass.async_block_till_done()
    return entry.entry_id


async def test_options_flow_edits_one_section(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I7: the section returns the menu, which names it as unsaved; "Save and finish" saves."""
    entry_id = await create_entry(hass, entities, "simple")
    result = await hass.config_entries.options.async_init(entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"][0] == "level"  # I15.4: "General" first
    assert result["menu_options"][-1] == "save"
    assert result["description_placeholders"]["changes"] == "No unsaved changes."
    # I15.5: the menu links the user guide's settings, in Home Assistant's language.
    assert result["description_placeholders"]["guide"].endswith(
        "/docs/en/user-guide/user-guide.md#12-options-and-risks"
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "faults"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"pressure": entities["pressure"]}
    )
    if result["type"] is FlowResultType.FORM:  # the pressure revealed its limits (I7)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"pressure": entities["pressure"]}
        )
    assert result["type"] is FlowResultType.MENU
    assert result["description_placeholders"]["changes"] == "Unsaved changes: Faults and safety."
    entry = hass.config_entries.async_get_entry(entry_id)
    assert "pressure" not in entry.options["signals"]  # nothing saved yet
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "save"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry.options["signals"]["pressure"] == entities["pressure"]


async def test_switching_to_simple_can_restore_advanced_defaults(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry_id = await create_entry(hass, entities, "advanced")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry.options["boiler"]["modulation_scale"] == "capacity"

    async def switch(restore: bool) -> None:
        result = await hass.config_entries.options.async_init(entry_id)
        next_step = "level_hidden" if "level_hidden" in result["menu_options"] else "level"
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": next_step}
        )
        result = await options_step(hass, result, {"level": "simple", "restore_defaults": restore})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()

    await switch(restore=False)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry.options["level"] == "simple"
    assert entry.options["boiler"]["modulation_scale"] == "capacity"  # kept, still active
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "level_hidden" in menu["menu_options"]
    await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "level_hidden"}
    )
    await switch(restore=True)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry.options["boiler"]["modulation_scale"] == "capacity"  # a fact: kept
    # Tuning back to its defaults; the monitor keeps only facts about the boiler, none here
    # (I14.14: the monitoring period has no field).
    assert "monitor" not in entry.options
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "level_hidden" in menu["menu_options"]  # the fact is still active, and hidden


def control_switch(hass: HomeAssistant, entry_id: str) -> str | None:
    """Control's state (I11.3: a binary sensor, the switch's place)."""
    from homeassistant.helpers import entity_registry as er

    return er.async_get(hass).async_get_entity_id("binary_sensor", DOMAIN, f"{entry_id}_control")


# I8 (decision D2): what the control step's answer held before the "Boiler interface" item, and
# the steps after it that asked the gateway and the firmware's topics.
INTERFACE_ANSWER_KEYS = (
    "topology",
    "thermostat_kind",
    "thermostat_setpoint_entity",
    "restart_entity",
)
LATER_INTERFACE_KEYS = {"gateway_id", "mqtt_top", "mqtt_node"}
# I8.5b (decision D3): the control step's read-backs are boiler signals now.
READ_BACK_ANSWERS = {"confirmed_entity": "ch_setpoint", "ch_confirmed_entity": "ch_enabled"}
CONNECTION_FOR_PATH = {
    "opentherm_gw": "opentherm_gw",
    "otgw_mqtt": "otgw_mqtt",
    "entity": "other_entity",
    "relay": "relay",
}


async def options_step(hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any]):
    """One answer in the options. I7: an answer that ends a section returns the menu, where
    "Save and finish" is chosen at once — each test edits one section, as each section was saved
    before the menu. A menu choice (``next_step_id``) goes as given.

    I8 (decision D2): a control-step answer written before the "Boiler interface" item — with
    its topology, thermostat answers or restart indicator — has them answered in that item and
    saved first (``interface_first``), then goes on in a new flow without them; the gateway's
    or the firmware's topics' answer of the step that followed is the interface's now, and
    passes. I8.5b (decision D3): its read-backs are answered as boiler signals first, too; the
    control step then asks nothing where the connection decides the path, and its answer
    passes."""
    if _control_answer(result, data) and (
        any(key in data for key in (*INTERFACE_ANSWER_KEYS, *READ_BACK_ANSWERS))
        or _path_differs(hass, result, data["write_path"])
    ):
        result = await interface_first(hass, result, data)
        data = {
            k: v
            for k, v in data.items()
            if k not in INTERFACE_ANSWER_KEYS and k not in READ_BACK_ANSWERS
        }
    if result.get("step_id") == "control" and "write_path" in data and not _asks_path(result):
        # I8 (decision B7): the connection decides the path; only an entry made before the
        # question picks it.
        data = {k: v for k, v in data.items() if k != "write_path"}
    elif (
        result.get("step_id") not in ("control", "interface")
        and data
        and set(data) <= {"write_path", *LATER_INTERFACE_KEYS}
    ):
        return result
    answered = str(result.get("step_id", ""))
    manager = hass.config_entries.options
    result = await manager.async_configure(
        result["flow_id"], control_chain.answer(result, curve_answer(result, data))
    )
    if "next_step_id" not in data:
        result = await control_chain.again(manager, result, answered)
        result = await control_chain.after(manager, result, answered)
    if "next_step_id" in data or result["type"] is not FlowResultType.MENU:
        return result
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "save"}
    )


def _control_answer(result: dict[str, Any], data: dict[str, Any]) -> bool:
    """An answer written for the first control step: on it, or — where that step now asks
    nothing and went on at once (I8.5b) — on the step after it, with only its keys."""
    if data.get("write_path") in (None, "none"):
        return False
    keys = {"write_path", *INTERFACE_ANSWER_KEYS, *READ_BACK_ANSWERS, *LATER_INTERFACE_KEYS}
    return result.get("step_id") == "control" or set(data) <= keys


def _asks_path(result: dict[str, Any]) -> bool:
    return "write_path" in {str(m) for m in result["data_schema"].schema}


def _path_differs(hass: HomeAssistant, result: dict[str, Any], path: str) -> bool:
    """A path other than the one the stored connection decides (I8, decision B7)."""
    from custom_components.vtherm_smart_boiler.config_flow import connection_path

    entry = hass.config_entries.async_get_entry(result["handler"])
    fixed = connection_path(dict(entry.options)) if entry is not None else None
    return fixed is not None and fixed != path


async def interface_first(
    hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any]
) -> dict[str, Any]:
    """The control-step answer's interface part answered in the "Boiler interface" item and
    saved — the connection the path stands for first, where the entry was made before the
    question (full control, or on/off for the relay); the one gateway set up, or the first; the
    firmware's topics ``OTGW``/``otgw-1``. Its read-backs then answered as boiler signals
    (I8.5b). The control step opened again in a new flow."""
    entry_id = result["handler"]
    hass.config_entries.options.async_abort(result["flow_id"])
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    from custom_components.vtherm_smart_boiler.control_config import connection_write_path

    path = data["write_path"]
    stored = entry.options.get("boiler", {}).get("connection")
    if stored is None or connection_write_path(stored) != path:
        # Made before the question, or another path picked: the connection that writes it.
        await answer_panels(
            hass,
            entry_id,
            CONNECTION_FOR_PATH[path],
            "on_off" if path == "relay" else "full",
            confirm=True,
        )
    configure = hass.config_entries.options.async_configure
    menu = await hass.config_entries.options.async_init(entry_id)
    asked = (
        any(key in data for key in INTERFACE_ANSWER_KEYS) or stored != (CONNECTION_FOR_PATH[path])
    )
    if "interface" in menu["menu_options"] and asked:
        form = await configure(menu["flow_id"], {"next_step_id": "interface"})
        answers = {k: data[k] for k in INTERFACE_ANSWER_KEYS if k in data}
        answers |= {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
        if answers.get("topology") == "gateway_standalone":
            answers.pop("thermostat_kind", None)  # I14.5: stand-alone's terminals hold nothing
        for _ in range(3):  # shown again with the fields an answer reveals (A2)
            if form["type"] is not FlowResultType.FORM or form.get("errors"):
                break
            shown = {str(m): v for m, v in form["data_schema"].schema.items()}
            given = {k: v for k, v in answers.items() if k in shown}
            if "gateway_id" in shown:
                given["gateway_id"] = (shown["gateway_id"].config.get("options") or ["gw"])[0]
            form = await configure(form["flow_id"], given)
        assert form["type"] is FlowResultType.MENU, form
        saved = await configure(form["flow_id"], {"next_step_id": "save"})
        assert saved["type"] is FlowResultType.CREATE_ENTRY, saved
        await hass.async_block_till_done()
    else:
        hass.config_entries.options.async_abort(menu["flow_id"])
    if any(key in data for key in READ_BACK_ANSWERS):
        await answer_read_backs(hass, entry_id, data)
    return await open_control(hass, entry_id)


async def answer_read_backs(hass: HomeAssistant, entry_id: str, data: dict[str, Any]) -> None:
    """The read-backs a control-step answer gives, answered as boiler signals and saved (I8.5b,
    decision D3) — an emptied one unmapped; every other signal as stored."""
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    configure = hass.config_entries.options.async_configure
    menu = await hass.config_entries.options.async_init(entry_id)
    form = await configure(menu["flow_id"], {"next_step_id": "heating"})  # I15.4
    shown = {str(m) for m in form["data_schema"].schema}
    stored = {**entry.options.get("signals", {}), "weather": entry.options.get("weather")}
    answers = {k: v for k, v in stored.items() if k in shown and v}
    # I15.4: Heating asks the boiler's facts beside its signals — as it shows them.
    shows = control_chain.form_values(form)
    answers |= {k: v for k, v in shows.items() if k not in stored and v is not None}
    for key, signal in READ_BACK_ANSWERS.items():
        if key in data:
            assert signal in shown, (signal, shown)
            answers.pop(signal, None)
            if data[key]:
                answers[signal] = data[key]
    form = await configure(form["flow_id"], answers)
    assert form["type"] is FlowResultType.MENU, form
    saved = await configure(form["flow_id"], {"next_step_id": "save"})
    assert saved["type"] is FlowResultType.CREATE_ENTRY, saved
    await hass.async_block_till_done()


async def open_control(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """Control's first form (I8, decision H): the "Control device" item where it asks
    something, else the first control item shown — as the old first step went on to the
    curve where the connection decides the path."""
    from custom_components.vtherm_smart_boiler.config_flow import CONTROL_ITEMS

    menu = await hass.config_entries.options.async_init(entry_id)
    first = next(item for item in menu["menu_options"] if item in CONTROL_ITEMS)
    return await options_step(hass, menu, {"next_step_id": first})


async def page_save(hass: HomeAssistant, entry_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    """I14.12: the Boiler page's save as its command makes it — the page's own form, which no
    menu shows, answered with what it shows and the changes, then "Save and finish". Returns
    the flow's last answer; a refusing form comes back with its errors."""
    from custom_components.vtherm_smart_boiler.config_flow import PAGE_START, PAGE_STEP

    manager = hass.config_entries.options
    form = await manager.async_init(entry_id, data=PAGE_START)
    assert form["step_id"] == PAGE_STEP, form
    result = await manager.async_configure(
        form["flow_id"], control_chain.form_values(form) | changes
    )
    if result["type"] is FlowResultType.MENU:
        result = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    else:
        manager.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    return result


async def test_control_through_the_gateway_at_the_simple_level(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    loaded_gateway(hass, "living_room_gw")
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    hass.states.async_set("binary_sensor.gw_central_heating", "on")
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    assert result["step_id"] == "control"
    result = await options_step(
        hass,
        result,
        {
            "write_path": "opentherm_gw",
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "confirmed_entity": "sensor.gw_control_setpoint",
            "ch_confirmed_entity": "binary_sensor.gw_central_heating",
        },
    )
    assert result["step_id"] == "control_curve"  # the gateway is the interface's (I8, D2)
    result = await options_step(hass, result, {"gateway_id": "living_room_gw"})
    assert result["step_id"] == "control_curve"
    # I14.12: the slope and shift are the Boiler page's — no room, bend or design point either.
    assert not {"slope", "shift", "exponent", "room", "design_flow", "design_outdoor"} & {
        str(marker) for marker in result["data_schema"].schema
    }
    result = await options_step(hass, result, {"hard_min": 25, "hard_max": 65})
    # Y1 (decision 7): with a thermostat to take over, the reaction to an ignored write is
    # offered at the simple level too — alone: the return by itself is advanced.
    assert result["step_id"] == "control_alarms"
    assert {str(marker) for marker in result["data_schema"].schema} == {"write_ignored"}
    assert result["data_schema"]({})["write_ignored"] == "info"  # information by default
    result = await options_step(hass, result, {"write_ignored": "hand_back"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await page_save(hass, entry_id, {"slope": 0.9})  # I14.12: entered on the page
    assert result["type"] is FlowResultType.CREATE_ENTRY
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control == {
        "write_path": "opentherm_gw",
        "topology": "gateway_with_thermostat",
        "thermostat_kind": "opentherm",
        "gateway_id": "living_room_gw",
        "curve": {"slope": 0.9, "shift": 0.0},
        "hard_min": 25,  # I8 (F2): the highest water temperature is the circuit's
        "hard_min_for": "condensing",  # the technology it was entered for (2026-11-30)
        "vt_boiler_helper": VT_HELPER,  # I12: the helper VT's central boiler switches
        # I22 (the owner's decision of 2026-12-08): the comfort correction is not offered in
        # this version — the curve step asks neither it nor its limit, and stores neither.
        "alarm_reactions": {"write_ignored": "hand_back"},
    }
    # I8.5b (decision D3): the read-backs are boiler signals.
    signals = hass.config_entries.async_get_entry(entry_id).options["signals"]
    assert signals["ch_setpoint"] == "sensor.gw_control_setpoint"
    assert signals["ch_enabled"] == "binary_sensor.gw_central_heating"
    # I14.11: no design outdoor temperature stored — the curve needs none.
    parameters = hass.config_entries.async_get_entry(entry_id).options.get("parameters", {})
    assert "design_outdoor" not in parameters
    switch = control_switch(hass, entry_id)
    assert switch is not None
    assert hass.states.get(switch).state == "off"  # off by default


async def test_control_with_an_entity_checks_the_hand_back(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    hass.states.async_set("switch.heating", "on")  # I19.10: an entity Home Assistant has
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    assert result["step_id"] == "control_entity"
    for write_type in ("unknown", "persistent"):  # nothing goes to the boiler's memory
        result = await options_step(
            hass,
            result,
            {"setpoint_entity": "number.boiler_flow", "write_type": write_type}
            | {"hand_back": "value", "hand_back_value": 0},
        )
        assert result["errors"] == {"write_type": "write_type_not_supported"}
    details = {"setpoint_entity": "number.boiler_flow", "write_type": "held"}
    switched = details | {"hand_back": "value", "hand_back_value": 0, "ch_entity": "switch.heating"}
    result = await options_step(hass, result, switched)
    # I8 (decision H1): the heating switch reveals its write type — shown first, then judged.
    assert (result["step_id"], result["errors"]) == ("control_entity", {})
    assert "ch_write_type" in {str(marker) for marker in result["data_schema"].schema}
    result = await options_step(hass, result, switched)
    assert result["errors"] == {"ch_write_type": "ch_write_type_not_supported"}
    result = await options_step(hass, result, details | {"hand_back": "value"})
    assert result["errors"] == {"hand_back_value": "hand_back_value_missing"}
    result = await options_step(
        hass, result, details | {"hand_back": "value", "hand_back_value": 0}
    )  # 0 means different things on different devices: its effect is declared
    assert result["errors"] == {"hand_back_value_effect": "hand_back_value_effect_missing"}
    result = await options_step(hass, result, details | {"hand_back": "switch"})
    # The switch method reveals its own fields (H1): shown first, then judged.
    assert "hand_back_entity" in {str(marker) for marker in result["data_schema"].schema}
    result = await options_step(hass, result, details | {"hand_back": "switch"})
    assert result["errors"] == {"hand_back_entity": "hand_back_entity_missing"}
    result = await options_step(
        hass,
        result,
        details
        | {"hand_back": "value", "hand_back_value": 0, "hand_back_value_effect": "own_control"},
    )
    assert result["step_id"] == "control_curve"
    result = await options_step(hass, result, {"hard_min": 25})
    assert result["step_id"] == "control_alarms"  # a value declared "own control" (Y1)
    result = await options_step(hass, result, {"write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["hand_back"] == "value"
    assert control["hand_back_value"] == 0
    assert control["hand_back_value_effect"] == "own_control"
    assert control["write_type"] == "held"


async def test_control_at_the_advanced_level_and_back(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {
            "write_path": "otgw_mqtt",
            "topology": "gateway_standalone",
            "thermostat_kind": "none",
            "confirmed_entity": "sensor.fake_boiler_ch_setpoint",
        },
    )
    assert result["step_id"] == "control_curve"  # the topics are the interface's (I8, D2)
    result = await options_step(hass, result, {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"})
    assert result["step_id"] == "control_curve"
    result = await options_step(hass, result, {"hard_min": 25, "hard_max": 70})
    assert result["step_id"] == "control_behaviour"
    shown = {str(marker) for marker in result["data_schema"].schema}
    assert not {"count_threshold", "count_by", "power_threshold_kw"} & shown  # VT's (I12)
    # I14.12: the ramp and the decision interval are the Boiler page's, even at this level.
    assert not {"ramp_k_per_min", "decision_interval_min"} & shown
    result = await options_step(hass, result, {"off_setpoint": 12})
    # Another controller always makes the plugin step aside: no reaction to choose (S-11); and
    # stand-alone an ignored write only informs (decision 7). W32 (R1): the return by itself is
    # gone, so the alarm step has nothing to ask — it is not offered, and the flow saves.
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    page = {"slope": 1.0, "shift": 1.0, "ramp_k_per_min": 0.5}
    assert (await page_save(hass, entry_id, page))["type"] is FlowResultType.CREATE_ENTRY
    entry = hass.config_entries.async_get_entry(entry_id)
    control = entry.options["control"]
    assert control["curve"] == {"slope": 1.0, "shift": 1.0}  # I14.11: no room, bend or point
    assert control["ramp_k_per_min"] == 0.5
    # The gateway switches heating off: "off" is never a setpoint, and not asked (I8, H3).
    assert "off_setpoint" not in control
    assert "daily_cap" not in control  # nothing is written to the boiler's memory
    assert not control.get("alarm_reactions")
    assert entry.runtime_data.config.control.loop.control.ramp_k_per_min == 0.5

    # Back to simple with defaults restored: only the simple control fields remain.
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {"level": "simple", "restore_defaults": True})
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert "min_burn_min" not in control
    assert "alarm_reactions" not in control
    assert control["curve"] == {"slope": 1.0, "shift": 1.0}  # both asked at both levels

    # Monitoring only is "no control" (I8, decision B7): the control item goes from the menu,
    # its section kept, unused — the control switch says why.
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "mode"})
    result = await options_step(hass, result, {"control_mode": "monitor"})
    if result.get("step_id") == "confirm_blocking":
        result = await options_step(hass, result, {"save_anyway": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.config_entries.async_get_entry(entry_id).options["control"]["write_path"]
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "control" not in menu["menu_options"]
    hass.config_entries.options.async_abort(menu["flow_id"])


async def test_the_form_no_longer_offers_a_reaction_to_outside_changes(
    hass: HomeAssistant,
) -> None:
    """S-11, S-30, S-62 (decision 7): another controller writing to the boiler always makes the
    plugin step aside, and every monitor alarm only informs. The alarm step offers no choice for
    them, even where an earlier version stored one, and its description says so; saving the
    step drops them. Where a thermostat takes over, the ignored write's reaction is offered."""
    import json
    from pathlib import Path

    from custom_components.vtherm_smart_boiler import config_flow as flow

    options: dict[str, Any] = {
        "level": "advanced",
        "control": {
            "write_path": "opentherm_gw",
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "alarm_reactions": {
                "outside_change": "info",
                "pressure_low": "hand_back",
                "write_ignored": "hand_back",
            },
        },
    }
    schema = flow.control_alarms_schema(options)
    shown_fields = {str(marker) for marker in schema.schema}
    assert shown_fields == {"write_ignored"}  # W32 (R1): no return by itself to offer
    shown = schema({})
    assert shown["write_ignored"] == "hand_back"  # the user's choice, shown
    flow.apply_control_alarms(options, shown)
    assert options["control"]["alarm_reactions"] == {"write_ignored": "hand_back"}
    translations = Path(flow.__file__).parent / "translations"
    for language, sentences in (
        (
            "en",
            (
                "Control never fights another controller but steps aside",
                "other alarms only inform, and only the boiler's own fault stops heating.",
            ),
        ),
        (
            "pl",
            (
                "Sterowanie nigdy nie walczy z innym sterownikiem, tylko ustępuje",
                "pozostałe alarmy tylko informują, a grzanie zatrzymuje wyłącznie usterka "
                "samego kotła.",
            ),
        ),
    ):
        texts = json.loads((translations / f"{language}.json").read_text(encoding="utf-8"))
        step = texts["options"]["step"]["control_alarms"]
        assert set(step["data"]) == {"write_ignored"}  # W32 (R1): the return fields are gone
        assert set(step["data_description"]) == set(step["data"])
        for sentence in sentences:
            assert sentence in step["description"]


MQTT_CONTROL = {
    "write_path": "otgw_mqtt",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "confirmed_entity": "sensor.fake_boiler_ch_setpoint",
}
# I14.12: the curve's slope and shift are the Boiler page's (``page_save``), not this form's.
ADVANCED_CURVE = {"hard_min": 25, "hard_max": 70}


async def to_control_behaviour(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    result = await open_control(hass, entry_id)
    result = await options_step(hass, result, MQTT_CONTROL)
    result = await options_step(hass, result, {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"})
    result = await options_step(hass, result, ADVANCED_CURVE)
    assert result["step_id"] == "control_behaviour"
    return result


async def test_off_must_be_at_least_1k_below_the_hard_minimum(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-43: "off" sent as a low setpoint — on the entity path without a heating switch —
    within a kelvin of the lowest water temperature would not be seen as a change — refused:
    24.5 against 25; 24 is allowed. A gateway switches heating with CH: no check there (PB-69).
    I15.4: "off" is the control mode's."""
    from custom_components.vtherm_smart_boiler.config_flow import off_setpoint_shown

    gateway = {"level": "advanced", "boiler": {"connection": "otgw_mqtt", "control_mode": "full"}}
    assert not off_setpoint_shown(gateway)  # the gateway's CH: "off" is no setpoint
    entry_id = await entity_path_entry(hass, entities)
    result = await open_item(hass, entry_id, "mode")
    result = await options_step(hass, result, {"control_mode": "full", "off_setpoint": 24.5})
    assert result["errors"] == {"off_setpoint": "off_setpoint_not_below_hard_min"}
    result = await options_step(hass, result, {"control_mode": "full", "off_setpoint": 24})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_a_mode_that_controls_shows_the_off_setpoint_again(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I15.4 (A2): "monitoring only" asks no "off" setpoint; a mode that controls, chosen in the
    same form, shows the form again with it, as stored, before anything is saved."""
    entry_id = await entity_path_entry(hass, entities)
    result = await open_item(hass, entry_id, "mode")
    await saved_after(hass, await options_step(hass, result, {"control_mode": "monitor"}))
    result = await open_item(hass, entry_id, "mode")
    assert "off_setpoint" not in {str(m) for m in result["data_schema"].schema}
    result = await options_step(hass, result, {"control_mode": "full"})
    assert result["step_id"] == "mode"
    assert result["errors"] == {}
    assert form_default(result, "off_setpoint") == 24
    assert hass.config_entries.async_get_entry(entry_id).options["boiler"]["control_mode"] == (
        "monitor"
    )
    result = await options_step(hass, result, {"control_mode": "full", "off_setpoint": 20})
    await saved_after(hass, result)  # the control items follow, as they stand
    options = hass.config_entries.async_get_entry(entry_id).options
    assert options["boiler"]["control_mode"] == "full"
    assert options["control"]["off_setpoint"] == 20


async def entity_path_entry(hass: HomeAssistant, entities: dict[str, str]) -> str:
    """An advanced entry that controls through a setpoint entity with no heating switch, "off"
    stored at 24 °C below a lowest water temperature of 25 °C."""
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    result = await options_step(
        hass,
        result,
        {
            "setpoint_entity": "number.boiler_flow",
            "write_type": "expiring",
            "hand_back": "value",
            "hand_back_value_effect": "own_control",
            "hand_back_value": 40,
        },
    )
    result = await options_step(hass, result, ADVANCED_CURVE)
    assert result["step_id"] == "control_behaviour"
    await saved_after(hass, result)
    result = await open_item(hass, entry_id, "mode")
    result = await options_step(hass, result, {"control_mode": "full", "off_setpoint": 24})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return entry_id


async def saved_after(hass: HomeAssistant, result: dict[str, Any]) -> None:
    """The control items from ``result`` on answered with what they show, then saved."""
    for _ in range(4):
        if result["type"] is not FlowResultType.FORM:
            break
        confirm = {"save_anyway": True} if result["step_id"] == "confirm_blocking" else {}
        result = await options_step(hass, result, confirm)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()


async def open_item(hass: HomeAssistant, entry_id: str, item: str) -> dict[str, Any]:
    """A menu item's first form, in a new options flow."""
    menu = await hass.config_entries.options.async_init(entry_id)
    return await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": item}
    )


async def test_the_return_by_itself_and_its_confirmation_are_gone_from_the_flow(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """W32 (R1): the return by itself after another controller, with its second confirmation, is
    gone. At the advanced level, stand-alone — where an ignored write only informs — the alarm
    step has nothing to ask and is not offered: the flow goes from the link with VT straight to
    saving, the menu holds no such item, and nothing of the return is stored."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    assert not hasattr(flow, "control_return_confirm_schema")
    assert not hasattr(flow._ControlSteps, "async_step_control_return_confirm")
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_control_behaviour(hass, entry_id)
    result = await options_step(hass, result, {"off_setpoint": 10})
    assert result["type"] is FlowResultType.CREATE_ENTRY  # no alarm step, no confirmation
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert not {"return_after_outside_change", "return_after_switch_hand_back"} & set(control)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "control_alarms" not in menu["menu_options"]
    hass.config_entries.options.async_abort(menu["flow_id"])


async def to_switch_alarms(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """The advanced control flow through an entity with the external-control switch's
    hand-back, up to the link with VT (its last step)."""
    result = await to_control_entity(hass, entry_id)
    hass.states.async_set("switch.external_control", "off")
    details = {
        "setpoint_entity": BOILER_FLOW,
        "write_type": "held",
        "hand_back": "switch",
        "hand_back_entity": "switch.external_control",
        "hand_back_entity_write_type": "held",
    }
    result = await options_step(hass, result, details)
    assert result["step_id"] == "control_curve"
    result = await options_step(hass, result, ADVANCED_CURVE)
    assert result["step_id"] == "control_behaviour"
    return result


async def test_the_switch_hand_back_offers_no_return_option_either(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """W32 (R1; replaces SB-36's own opt-in): with the external-control switch's hand-back the
    flow no longer offers a return by itself after it, nor asks a confirmation: the link with VT
    is the last step, the switch's hand-back is stored, and neither return key is."""
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_switch_alarms(hass, entry_id)
    result = await options_step(hass, result, {"off_setpoint": 10})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["hand_back"] == "switch"
    assert not {"return_after_outside_change", "return_after_switch_hand_back"} & set(control)


async def test_the_thermostats_own_setpoint_is_not_the_read_back(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The optional field for an OpenTherm thermostat's own request, in the "Boiler interface"
    item (I8, decision D2), is refused where it is the setpoint read-back — and the read-back
    where it is the thermostat's request; the optional restart indicator is kept (Q3.7)."""
    hass.states.async_set("sensor.thermostat_ch_setpoint", "40", {"device_class": "temperature"})
    hass.states.async_set("sensor.gateway_reboot_count", "3")
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    control = MQTT_CONTROL | {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    result = await options_step(hass, result, control)  # the interface answered first
    result = await options_step(hass, result, {"slope": 1.0, "hard_min": 25, "hard_max": 70})
    if result.get("step_id") == "control_alarms":
        result = await options_step(hass, result, {"write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await open_interface(hass, entry_id)
    interface = {
        "mqtt_top": "OTGW",
        "mqtt_node": "otgw-1",
        "topology": "gateway_with_thermostat",
        "thermostat_kind": "opentherm",
    }
    stored = hass.config_entries.async_get_entry(entry_id).options["signals"]
    result = await options_step(
        hass, result, interface | {"thermostat_setpoint_entity": stored["ch_setpoint"]}
    )
    assert result["errors"] == {
        "thermostat_setpoint_entity": "thermostat_setpoint_same_as_read_back"
    }
    result = await options_step(
        hass,
        result,
        interface
        | {
            "thermostat_setpoint_entity": "sensor.thermostat_ch_setpoint",
            "restart_entity": "sensor.gateway_reboot_count",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    options = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert options["thermostat_setpoint_entity"] == "sensor.thermostat_ch_setpoint"
    assert options["restart_entity"] == "sensor.gateway_reboot_count"
    # I8.5b: the read-back is a boiler signal, refused there where it is the thermostat's.
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    answers = {
        k: v for k, v in stored.items() if k in {str(m) for m in result["data_schema"].schema}
    }
    result = await options_step(
        hass, result, answers | {"ch_setpoint": "sensor.thermostat_ch_setpoint"}
    )
    assert result["errors"] == {"ch_setpoint": "thermostat_setpoint_same_as_read_back"}


@pytest.mark.parametrize(
    ("attributes", "refused"),
    [
        ({"unit_of_measurement": "°C", "step": 5, "min": 20, "max": 80}, True),
        ({"unit_of_measurement": "°C", "step": 1, "min": 20, "max": 80}, False),
        ({"unit_of_measurement": "°F", "step": 2, "min": 50, "max": 190}, True),  # 1.1 K
        ({"unit_of_measurement": "°F", "step": 1, "min": 50, "max": 190}, False),  # 0.56 K
    ],
)
async def test_setpoint_step_over_1k_is_refused_in_the_form(
    hass: HomeAssistant, entities: dict[str, str], attributes: dict[str, Any], refused: bool
) -> None:
    """T-55 (P-15): a setpoint entity whose step is above 1 K (in its own unit: above 1.8 °F)
    is refused — a value rounded to it could read back beyond the tolerance, as ignored."""
    hass.states.async_set("number.boiler_flow", "40", attributes)
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    result = await options_step(
        hass,
        result,
        {
            "setpoint_entity": "number.boiler_flow",
            "write_type": "held",
            "ch_write_type": "unknown",
            "hand_back": "value",
            "hand_back_value": 30,
            "hand_back_value_effect": "own_control",
        },
    )
    if refused:
        assert result["errors"] == {"setpoint_entity": "setpoint_step_too_coarse"}
    else:
        assert result["step_id"] == "control_curve"


async def test_control_limits_must_suit_the_setpoint_entity(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(
        "number.boiler_flow", "45", {"unit_of_measurement": "°C", "min": 20, "max": 60}
    )
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    set_circuit_max(hass, entry_id, 60)  # the highest water temperature, within the entity's
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    details = {
        "setpoint_entity": "number.boiler_flow",
        "write_type": "expiring",
        "hand_back": "value",
        "hand_back_value_effect": "own_control",
    }
    result = await options_step(hass, result, details | {"hand_back_value": 5})
    assert result["errors"] == {"hand_back_value": "hand_back_value_out_of_range"}
    result = await options_step(hass, result, details | {"hand_back_value": 30})
    curve = {"slope": 0.85, "shift": 0}
    result = await options_step(hass, result, curve | {"hard_min": 25})
    assert result["step_id"] == "control_behaviour"
    await saved_after(hass, result)
    result = await open_item(hass, entry_id, "mode")  # I15.4: "off" is the control mode's
    result = await options_step(hass, result, {"control_mode": "full", "off_setpoint": 10})
    assert result["errors"] == {"off_setpoint": "off_setpoint_outside_entity_range"}
    result = await options_step(hass, result, {"control_mode": "full", "off_setpoint": 20})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("maximum", "lowest", "errors"),
    [
        (30, 25, {}),  # 35 °C at −15 °C: the circuit's 30 °C holds it (I14.11)
        (None, 25, {"base": "highest_outside_entity_range"}),  # the default, 70 °C, above 60
        (60, 25, {}),
    ],
    ids=["cut_off_by_the_highest", "highest_outside_entity", "fits"],
)
async def test_the_curve_checks_the_circuits_highest_water_temperature(
    hass: HomeAssistant,
    entities: dict[str, str],
    maximum: float | None,
    lowest: float,
    errors: dict[str, str],
) -> None:
    """I8 (decision F2): the highest water temperature is the circuit's — the curve step checks
    it within what the setpoint entity takes, saying where to change it. I14.11: a curve above
    it is no problem — the limit holds the water, as a boiler's own limit holds its curve."""
    hass.states.async_set(
        "number.boiler_flow", "45", {"unit_of_measurement": "°C", "min": 20, "max": 60}
    )
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    if maximum is not None:
        set_circuit_max(hass, entry_id, maximum)
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    details = {
        "setpoint_entity": "number.boiler_flow",
        "write_type": "expiring",
        "hand_back": "value",
        "hand_back_value": 30,
        "hand_back_value_effect": "own_control",
    }
    result = await options_step(hass, result, details)
    assert result["step_id"] == "control_curve"
    assert "hard_max" not in {str(m) for m in result["data_schema"].schema}
    curve = {"slope": 0.43, "hard_min": lowest}
    result = await options_step(hass, result, curve)
    if errors:
        assert result["errors"] == errors
    else:
        assert result["step_id"] == "control_behaviour"


async def test_the_lowest_above_the_boilers_maximum_is_refused_at_the_curve(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """PB-26 with I8 (decision F2): the boiler's maximum heating setpoint below the lowest water
    temperature — the curve checks the circuit's highest, which passes — is refused on the
    lowest: the hand-back would send it first, and control could never give it."""
    hass.states.async_set(
        "number.boiler_flow", "45", {"unit_of_measurement": "°C", "min": 20, "max": 60}
    )
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    set_circuit_max(hass, entry_id, 60)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    params = {**entry.options["parameters"], "max_ch_setpoint": 40}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "parameters": params})
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    details = {
        "setpoint_entity": "number.boiler_flow",
        "write_type": "expiring",
        "hand_back": "value",
        "hand_back_value": 30,
        "hand_back_value_effect": "own_control",
    }
    result = await options_step(hass, result, details)
    result = await options_step(hass, result, {"slope": 1.0, "hard_min": 45})
    assert result["errors"] == {"hard_min": "hard_min_above_max"}


def test_the_highest_water_temperature_a_section_still_holds_comes_first() -> None:
    """I8 (decision F2): a highest water temperature the control section still holds (a hand
    edit) is taken first, as the parser takes it; else, as control caps the water (the user's
    answer of 2026-10-12), the lowest of the circuits fed straight from the boiler — each 70 °C
    where empty —, a circuit behind a mixer or a fixed valve not counted; else 70 °C."""
    from custom_components.vtherm_smart_boiler.config_flow import highest_water_of

    circuits = {"circuits": [{"id": "main", "max_flow": 50}]}
    assert highest_water_of(circuits | {"control": {"hard_max": 60}}) == 60.0
    assert highest_water_of(circuits) == 50.0
    assert highest_water_of({"circuits": ["garbage"]}) == 70.0
    assert highest_water_of({"circuits": [{"id": "main", "max_flow": True}]}) == 70.0
    floor_first = [
        {"id": "floor", "control": "separate", "max_flow": 40},
        {"id": "rads", "control": "unmixed_shared", "max_flow": 65},
        {"id": "hall", "control": "passive_fixed", "fixed_temperature": 35, "max_flow": 45},
    ]
    assert highest_water_of({"circuits": floor_first}) == 65.0
    assert highest_water_of({"circuits": floor_first[:1]}) == 70.0  # none straight
    assert highest_water_of({"circuits": [{"id": "main"}, *floor_first[1:2]]}) == 65.0


async def test_off_is_not_checked_as_a_setpoint_with_a_heating_switch(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """PB-69: with a heating switch, "off" is never written as a setpoint, so the advanced
    behaviour step does not require it inside the entity's range or 1 K below the lowest water
    temperature — before, an entity whose minimum is the lowest (20 °C) left no "off" that
    passed, and control could not be saved at the advanced level. Negative: without the
    switch both checks stay (``test_control_limits_must_suit_the_setpoint_entity``)."""
    hass.states.async_set(
        "number.boiler_flow", "45", {"unit_of_measurement": "°C", "min": 20, "max": 60}
    )
    hass.states.async_set(CH_SWITCH, "on")
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    set_circuit_max(hass, entry_id, 60)  # the highest water temperature, within the entity's
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    details = {
        "setpoint_entity": "number.boiler_flow",
        "write_type": "expiring",
        "ch_entity": CH_SWITCH,
        "ch_write_type": "held",
        "hand_back": "value",
        "hand_back_value_effect": "own_control",
        "hand_back_value": 30,
    }
    result = await options_step(hass, result, details)
    curve = {"slope": 0.85, "shift": 0}
    result = await options_step(hass, result, curve | {"hard_min": 20, "hard_max": 60})
    assert result["step_id"] == "control_behaviour"
    result = await options_step(hass, result, {"off_setpoint": 20})
    assert result["step_id"] == "control_alarms"


async def test_no_freshness_limits_nor_sidebar_settings_are_asked(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I15.4 (the owner's decisions 4 and 7 of 2026-11-30): the plugin decides the freshness
    limits — the automatic ones its sources earn — and the Boiler page is no setting: the menu
    has neither item, and a save keeps nothing of either."""
    entry_id = await create_entry(hass, entities, "simple")
    menu = await hass.config_entries.options.async_init(entry_id)
    assert not {"freshness", "sidebar", "signals", "boiler", "monitor"} & set(menu["menu_options"])
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {"level": "advanced"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert not {"freshness", "sidebar"} & set(entry.options)


async def test_a_setpoint_entity_must_be_in_a_temperature_unit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set("number.boiler_flow", "40", {"unit_of_measurement": "%"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    assert result["step_id"] == "control_entity"
    result = await options_step(
        hass,
        result,
        {
            "setpoint_entity": "number.boiler_flow",
            "write_type": "held",
            "ch_write_type": "unknown",
            "hand_back": "timeout",
        },
    )
    assert result["errors"] == {"setpoint_entity": "setpoint_unit_not_supported"}


async def test_one_entry_per_home_assistant(hass: HomeAssistant, entities: dict[str, str]) -> None:
    """P36: two entries could control one boiler; the plugin serves one boiler per Home
    Assistant."""
    await create_entry(hass, entities, "simple")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_a_problem_found_at_the_end_is_shown_on_its_step(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P37: a problem the last check finds keeps the wizard's answers: its step is shown again
    with the error, instead of an abort — here flue-gas limits out of order, which "Faults and
    safety" leaves to that check (the Building section, which gave the case before, went in
    I14.11)."""
    result = await start_setup(hass)
    result = await step(hass, result, {"name": "Boiler", "level": "advanced"})
    answers = {k: entities[k] for k in ("flame", "flow", "modulation", "flue_gas")}
    answers |= {"modulation_scale": "range"}
    out_of_order = {"flue_gas_warning": 90.0, "flue_gas_alarm": 80.0}  # the alarm below
    result = await walk_panels(hass, result, answers | out_of_order)
    # The first part answered, the check finds the problem before the rest is asked.
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "faults"
    assert result["errors"] == {"base": "alarm_limits_out_of_order"}
    in_order = {"flue_gas_warning": 85.0, "flue_gas_alarm": 100.0}
    result = await walk_panels(hass, result, answers | in_order)
    assert result["step_id"] == "circuit"
    result = await step(hass, result, {"control": "unmixed_shared"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


def _rich_options(entities: dict[str, str]) -> dict[str, Any]:
    """An installation set up at the advanced level, now shown at the simple one."""
    return {
        "level": "simple",
        "signals": {"flame": entities["flame"], "flow": entities["flow"]},
        "boiler": {
            "class": "read_only", "dhw": "none", "condensing": True, "modulation_scale": "capacity"
        },
        "circuits": [
            {"id": "main", "control": "unmixed_shared", "flow_entity": entities["return"]},
            {"id": "circuit_2", "control": "unmixed_shared"},
        ],
        "zones": [
            {"entity_id": entities["living"], "emitter": "radiator", "circuit": "main"},
            {"entity_id": entities["bedroom"], "emitter": "radiator", "circuit": "circuit_2"},
        ],
    }  # fmt: skip


async def _entry(hass: HomeAssistant, options: dict[str, Any]) -> str:
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.entry_id


async def _section(hass: HomeAssistant, entry_id: str, section: str, *answers: dict):
    result = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, result, {"next_step_id": section})
    for answer in answers:
        result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    return hass.config_entries.async_get_entry(entry_id).options


async def test_the_simple_level_keeps_what_it_does_not_show(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P38: at the simple level an edit changes only what its form shows — the second circuit
    stays; I30: a circuit's flow sensor is asked at every level now, and answered as the form
    suggests it, stays."""
    entry_id = await _entry(hass, _rich_options(entities))
    options = await _section(
        hass,
        entry_id,
        "circuit_1",
        {"control": "unmixed_shared", "flow_entity": entities["return"]},
    )
    assert [c["id"] for c in options["circuits"]] == ["main", "circuit_2"]
    assert options["circuits"][0]["flow_entity"] == entities["return"]
    # I8 (F4), I12.11: with several circuits each keeps the rooms it lists — the mapping; no
    # zones' section of the plugin's.
    assert [c["zones"] for c in options["circuits"]] == [
        [entities["living"]],
        [entities["bedroom"]],
    ]
    assert "zones" not in options


async def test_restoring_defaults_keeps_the_installation(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P38: "restore defaults" resets tuning, never facts about the installation."""
    options = _rich_options(entities) | {"level": "advanced"}
    entry_id = await _entry(hass, options)
    options = await _section(hass, entry_id, "level", {"level": "simple", "restore_defaults": True})
    assert options["boiler"]["modulation_scale"] == "capacity"
    assert [c["id"] for c in options["circuits"]] == ["main", "circuit_2"]
    assert options["circuits"][0]["flow_entity"] == entities["return"]
    assert options["circuits"][0]["zones"] == [entities["living"]]  # the circuits' (I8, F4)
    assert "monitor" not in options  # I14.14: the period has no field; no pressure limits here


async def test_hidden_settings_are_those_that_differ_from_defaults(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P74: a stored value equal to its default is nothing hidden."""
    options = _rich_options(entities)
    options["circuits"] = [{"id": "main", "control": "unmixed_shared"}]
    options["zones"] = [{"entity_id": entities["living"], "emitter": "radiator", "circuit": "main"}]
    options["boiler"]["modulation_scale"] = "range"
    entry_id = await _entry(hass, options)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "level" in menu["menu_options"]
    assert "level_hidden" not in menu["menu_options"]


async def test_control_needs_a_read_back_and_a_topology_that_suits_the_path(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P74, P85: an incomplete control configuration is refused where it is entered — the
    read-back on the control step; the topology in the "Boiler interface" item, which offers
    only those the path can control through (I8, decision D2) — and the control step says when
    the interface is not answered for its path."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        control_error,
        interface_answers_problem,
    )
    from custom_components.vtherm_smart_boiler.control_config import Connection, WritePath

    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    await answer_panels(hass, entry_id, "opentherm_gw")
    # I8.5b: the control step asks nothing; the read-back is a boiler signal, asked there.
    result = await open_control(hass, entry_id)
    assert result["step_id"] == "heating"
    assert result["errors"] == {"base": "confirmed_entity_missing"}
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    read_back = {"ch_setpoint": "sensor.gw_control_setpoint"}
    result = await options_step(hass, result, signals | read_back)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await open_control(hass, entry_id)
    assert result["step_id"] == "interface"
    assert result["errors"] == {"base": "interface_not_answered"}
    result = await open_interface(hass, entry_id)
    assert select_options(result, "topology") == ["gateway_standalone", "gateway_with_thermostat"]
    gateway, entity = WritePath.OPENTHERM_GW, WritePath.ENTITY
    assert interface_answers_problem({}, gateway, None) == "topology_missing"
    assert interface_answers_problem({"topology": "virtual"}, gateway, None) == (
        "topology_not_for_path"
    )
    # A gateway's monitor mode is the control mode monitoring only (B7): no topology.
    assert interface_answers_problem({"topology": "monitor_mode"}, entity, None) == (
        "topology_missing"
    )
    # A read-back an older caller gives, the thermostat's own request: refused (PB-70).
    thermostat = {
        "boiler": {"class": "flow_setpoint"},
        "control": {
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "thermostat_setpoint_entity": "sensor.thermostat",
        },
    }
    given = {"write_path": "opentherm_gw", "confirmed_entity": "sensor.thermostat"}
    assert control_error(given, thermostat) == {"base": "thermostat_setpoint_same_as_read_back"}
    standalone = {"topology": "gateway_standalone", "thermostat_kind": "none"}
    assert interface_answers_problem(standalone, entity, Connection.ESPHOME) == (
        "topology_not_for_connection"
    )
    assert interface_answers_problem({"topology": "gateway_standalone"}, gateway, None) == (
        "thermostat_kind_missing"
    )
    contradicting = {"topology": "gateway_standalone", "thermostat_kind": "opentherm"}
    assert interface_answers_problem(contradicting, gateway, None) == (
        "thermostat_kind_contradicts_topology"
    )
    assert interface_answers_problem(standalone, gateway, None) is None


async def test_the_gateway_and_the_mqtt_topics_are_checked(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P79, in the "Boiler interface" item (I8, decision D2): a gateway ID no OpenTherm Gateway
    has, or an MQTT topic with wildcards or spaces, would make every write fail. With two
    gateways set up the field offers them and takes no other value (P-106); spaces around a
    valid topic are dropped, not published to (H10), and the topics are stored once, with the
    connection."""
    from homeassistant.data_entry_flow import InvalidData

    loaded_gateway(hass, "living_room_gw")
    loaded_gateway(hass, "other_gw")
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    await answer_panels(hass, entry_id, "opentherm_gw")
    result = await open_interface(hass, entry_id)
    with pytest.raises(InvalidData):
        await options_step(
            hass, result, {"gateway_id": "no_such_gateway", "topology": "gateway_standalone"}
        )
    await answer_panels(hass, entry_id, "otgw_mqtt")
    result = await open_interface(hass, entry_id)
    standalone = {"topology": "gateway_standalone"}  # I14.5: its terminals need no answer
    for answer, error in (
        ({"mqtt_top": "OTGW/#", "mqtt_node": "otgw-1"}, {"mqtt_top": "mqtt_topic_invalid"}),
        ({"mqtt_top": "OTGW", "mqtt_node": "otgw 1"}, {"mqtt_node": "mqtt_topic_invalid"}),
        ({"mqtt_top": "OTGW", "mqtt_node": " "}, {"mqtt_node": "mqtt_topic_invalid"}),
    ):
        result = await options_step(hass, result, answer | standalone)
        assert result["errors"] == error, answer
    answer = {"mqtt_top": " OTGW ", "mqtt_node": "otgw-1 "} | standalone
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)  # the reload it causes
    options = hass.config_entries.async_get_entry(entry_id).options
    assert (options["boiler"]["mqtt_top"], options["boiler"]["mqtt_node"]) == ("OTGW", "otgw-1")
    assert "mqtt_top" not in options.get("control", {})


async def open_interface(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """I8 (decision D2): the "Boiler interface" item opened in the options."""
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "interface" in menu["menu_options"]
    return await options_step(hass, menu, {"next_step_id": "interface"})


def test_each_circuit_is_a_menu_item_up_to_four() -> None:
    """I8 (decision F1): each circuit its own menu item, named by its name or its number, then
    "Add circuit" below four; one circuit, no list, at the simple level (the others kept); the
    one the options imply where none is stored. A circuit added takes the first free ID."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    two = {"level": "advanced", "circuits": [{"id": "main", "name": "Floor"}, {"id": "second"}]}
    assert flow.circuit_items(two) == ["circuit_1", "circuit_2", "add_circuit"]
    names = flow.circuit_placeholders(two)
    assert names == {"circuit_1": "Floor", "circuit_2": "2", "circuit_3": "3", "circuit_4": "4"}
    assert flow.circuit_items(two | {"level": "simple"}) == ["circuit_1"]
    assert flow.circuit_items({"level": "advanced"}) == ["circuit_1", "add_circuit"]
    four = {"level": "advanced", "circuits": [{"id": f"c{n}"} for n in range(5)]}
    assert flow.circuit_items(four) == ["circuit_1", "circuit_2", "circuit_3", "circuit_4"]
    assert flow.circuit_label("garbage", 0) == "1"
    assert flow._new_circuit_id([]) == "main"
    assert flow._new_circuit_id([{"id": "main"}, {"id": "circuit_3"}]) == "circuit_4"


async def test_the_fourth_circuit_has_its_item_and_no_more_is_offered(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8 (decision F1): four circuits, four items — the fourth opens its own form — and no
    "Add circuit"."""
    circuits = [{"id": "main", "control": "unmixed_shared"}] + [
        {"id": f"circuit_{n}", "control": "separate"} for n in (2, 3, 4)
    ]
    options = _rich_options(entities) | {"level": "advanced", "circuits": circuits}
    entry_id = await _entry(hass, options)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "add_circuit" not in menu["menu_options"]
    result = await options_step(hass, menu, {"next_step_id": "circuit_4"})
    assert result["step_id"] == "circuit"
    assert result["description_placeholders"]["name"] == "4"
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "circuit_3"})
    assert result["description_placeholders"]["name"] == "3"


async def test_a_circuits_zones_are_checked_and_an_area_adds_its_own(
    hass: HomeAssistant, entities: dict[str, str], zones: FakeZones
) -> None:
    """I8 (decisions F2, F4): a zone another circuit lists is refused, naming it; a zone both
    underfloor and convectors is refused; an area adds its VT zones to the list at the save."""
    from homeassistant.helpers import area_registry as ar
    from homeassistant.helpers import entity_registry as er

    options = _rich_options(entities) | {"level": "advanced"}
    entry_id = await _entry(hass, options)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "circuit_2"})
    answer = {"control": "unmixed_shared", "zones": [entities["bedroom"], entities["living"]]}
    result = await options_step(hass, result, answer)
    assert result["errors"] == {"zones": "zone_in_another_circuit"}
    assert result["description_placeholders"]["zone"] == "fake living"
    both = [entities["bedroom"]]
    answer = {"control": "unmixed_shared", "zones": both, "underfloor": both, "convectors": both}
    result = await options_step(hass, result, answer)
    assert result["errors"] == {"underfloor": "emitter_twice"}
    attic = zones.add("attic")
    area = ar.async_get(hass).async_create("Attic")
    for zone in (attic, entities["bedroom"]):  # the bedroom listed already: not twice
        er.async_get(hass).async_update_entity(zone, area_id=area.id)
    answer = {"control": "unmixed_shared", "zones": both, "area": area.id, "convectors": []}
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[1]["zones"] == [entities["bedroom"], attic]


async def test_a_circuit_takes_only_vts_rooms_and_keeps_those_it_lists(
    hass: HomeAssistant, entities: dict[str, str], zones: FakeZones
) -> None:
    """I12.11: with several circuits the room field offers VT's rooms — the thermostats VT
    hands over and counts — and those the circuit lists already: one VT has not handed over
    (yet) stays at a save. Anything else — another integration's climate, one VT does not
    count — is refused, named, where no list limits the field (VT has handed nothing over)."""
    from homeassistant.helpers import entity_registry as er

    other = (
        er.async_get(hass)
        .async_get_or_create("climate", "generic_thermostat", "hall", suggested_object_id="hall")
        .entity_id
    )
    garage = zones.add("garage")
    zones.configure("garage", used_by_controls_central_boiler=False)
    entry_id = await _entry(hass, _rich_options(entities) | {"level": "advanced"})
    result = await open_circuit(hass, entry_id)
    offered = {str(marker): field for marker, field in result["data_schema"].schema.items()}[
        "zones"
    ].config["include_entities"]
    assert sorted(offered) == sorted([entities["living"], entities["bedroom"]])
    with pytest.raises(InvalidData):  # the field itself takes nothing else
        await options_step(hass, result, {"control": "unmixed_shared", "zones": [other]})
    zones.withdraw()  # VT reloads: nothing handed over now
    result = await open_circuit(hass, entry_id)
    offered = {str(marker): field for marker, field in result["data_schema"].schema.items()}[
        "zones"
    ].config["include_entities"]
    assert offered == [entities["living"]]  # kept, though VT does not hand it over now
    result = await options_step(hass, result, {"control": "unmixed_shared"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0]["zones"] == [entities["living"]]
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "add_circuit"})
    answer = {"control": "separate", "zones": [other]}  # no list limits the field now
    result = await options_step(hass, result, answer)
    assert result["errors"] == {"zones": "zone_not_room"}
    assert result["description_placeholders"]["zone"] == other
    result = await options_step(hass, result, answer | {"zones": [garage]})
    assert result["errors"] == {"zones": "zone_not_room"}


def built_on(hass: HomeAssistant, zone: str, *underlying: str) -> None:
    """The VT zone drives these devices, as its thermostat's ``entry_infos`` says (I12.7)."""
    from custom_components.vtherm_smart_boiler.vtherm_link import vt_thermostat

    vt_thermostat(hass, zone).settings["underlying_entity_ids"] = [*underlying]


async def test_a_zones_own_devices_put_it_in_two_circuits(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8.8c (decision F2): at the advanced level a circuit's form offers the VT zones' own
    devices; a device picked puts its zone in the circuit by that device — the living room's
    radiator on the first circuit, its floor loop on the second. Refused: a zone both whole and
    by a device, a device another circuit lists, a device of a zone another circuit holds
    whole. Reopened, the form shows the zone by its device."""
    living, bedroom = entities["living"], entities["bedroom"]
    built_on(hass, living, "switch.living_radiator", "switch.living_loop")
    built_on(hass, bedroom, "switch.bedroom_radiator")
    entry_id = await _entry(hass, _rich_options(entities) | {"level": "advanced"})
    result = await open_circuit(hass, entry_id)
    assert result["data_schema"]({"control": "unmixed_shared"})["devices"] == []
    radiator = {"control": "unmixed_shared", "zones": [], "devices": ["switch.living_radiator"]}
    for answer, error in (
        (radiator | {"zones": [living]}, "zone_whole_and_devices"),
        (radiator | {"devices": ["switch.bedroom_radiator"]}, "zone_in_another_circuit"),
    ):
        result = await options_step(hass, result, answer)
        assert result["errors"] == {"devices": error}
    assert result["description_placeholders"]["zone"] == "fake bedroom"
    result = await options_step(hass, result, radiator)
    assert not result["errors"]  # shown again: the living room among the emitter lists
    assert result["data_schema"]({"control": "unmixed_shared"})["underfloor"] == []
    result = await options_step(hass, result, radiator)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    main = circuits_of(hass, entry_id)[0]
    assert (main["zones"], main["devices"]) == ([living], {living: ["switch.living_radiator"]})
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "circuit_2"})
    loop = {"control": "separate", "zones": [bedroom], "devices": ["switch.living_radiator"]}
    result = await options_step(hass, result, loop)
    assert result["errors"] == {"devices": "device_in_another_circuit"}
    loop["devices"] = ["switch.living_loop"]
    result = await options_step(hass, result, loop | {"underfloor": [living]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    second = circuits_of(hass, entry_id)[1]
    assert second["zones"] == [bedroom, living]
    assert (second["devices"], second["underfloor"]) == ({living: ["switch.living_loop"]}, [living])
    result = await open_circuit(hass, entry_id)
    shown = result["data_schema"]({"control": "unmixed_shared"})
    assert (shown["zones"], shown["devices"]) == ([], ["switch.living_radiator"])


async def test_without_devices_to_offer_or_at_the_simple_level_a_zones_devices_are_kept(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8.8c: no field for devices where no VT zone's devices can be read, nor at the simple
    level; a circuit's devices stored are kept as they are, their zones with them — a zone
    picked whole as well is refused on the zones' field, the one shown."""
    living = entities["living"]
    circuits = [
        {"id": "main", "zones": [living], "devices": {living: ["switch.living_radiator"]}},
        {"id": "circuit_2", "zones": [entities["bedroom"]]},
    ]
    entry_id = await _entry(hass, _rich_options(entities) | {"circuits": circuits, "zones": []})
    result = await open_circuit(hass, entry_id)
    assert "devices" not in result["data_schema"].schema
    assert result["data_schema"]({"control": "unmixed_shared"})["zones"] == []
    result = await options_step(hass, result, {"control": "unmixed_shared", "zones": [living]})
    assert result["errors"] == {"zones": "zone_whole_and_devices"}
    result = await options_step(hass, result, {"control": "unmixed_shared", "zones": []})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    main = circuits_of(hass, entry_id)[0]
    assert (main["zones"], main["devices"]) == ([living], {living: ["switch.living_radiator"]})


async def test_a_stored_device_vt_no_longer_drives_is_refused_at_the_save(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8.8c: a device the circuit stored that VT no longer lists for any zone — offered, so the
    form can show it, and refused at the save, named, until it is taken out."""
    living = entities["living"]
    built_on(hass, living, "switch.living_radiator")
    circuits = [
        {"id": "main", "zones": [living], "devices": {living: ["switch.old_valve"]}},
        {"id": "circuit_2", "zones": [entities["bedroom"]]},
    ]
    options = _rich_options(entities) | {"level": "advanced", "circuits": circuits, "zones": []}
    entry_id = await _entry(hass, options)
    result = await open_circuit(hass, entry_id)
    kept = result["data_schema"]({"control": "unmixed_shared"})
    result = await options_step(hass, result, kept)
    assert result["errors"] == {"devices": "device_not_in_zone"}
    assert result["description_placeholders"]["zone"] == "switch.old_valve"
    result = await options_step(hass, result, kept | {"zones": [living], "devices": []})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert "devices" not in circuits_of(hass, entry_id)[0]


def _filters(schema: Any, key: str) -> list[dict[str, Any]]:
    for marker, field in schema.schema.items():
        if str(marker) == key:
            return field.config["filter"]
    raise KeyError(key)


def test_signal_fields_follow_the_d2_table() -> None:
    """P99: modulation is checked for its unit on submit. I8.5b: the CH setpoint is the
    setpoint the boiler received — control's read-back, taken as that was (no device class
    asked: a migrated read-back stays valid)."""
    from custom_components.vtherm_smart_boiler.config_flow import HEATING, panel_schema

    schema = panel_schema({"level": "advanced"}, HEATING)
    assert _filters(schema, "ch_setpoint") == [{"domain": ["sensor", "number", "input_number"]}]


async def test_modulation_must_be_in_percent(hass: HomeAssistant, entities: dict[str, str]) -> None:
    hass.states.async_set("sensor.boiler_power", "12", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.boiler_modulation", "40", {"unit_of_measurement": "%"})
    result = await start_setup(hass)
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    result = await step(hass, result, signals | {"modulation": "sensor.boiler_power"})
    assert result["errors"] == {"modulation": "modulation_not_percent"}
    result = await step(hass, result, signals | {"modulation": "sensor.boiler_modulation"})
    assert result["step_id"] == "faults"  # I15.4: Heating done, the next panel


# --- X3: control needs a zone (S-04); criteria a zone must feed (P-14); the own room controller -


async def test_control_asks_no_room_of_the_options(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I12.11: the rooms are VT's, known at run time — the control form no longer refuses for
    want of a room (S-04's refusal went); "no control" stays possible (I8, decision B7: for an
    entry made before the connection question — otherwise the mode monitoring only)."""
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_control(hass, entry_id)
    answer = {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.flow"}
    result = await options_step(hass, result, answer)
    assert "no_zones" not in (result.get("errors") or {}).values()
    entry = hass.config_entries.async_get_entry(entry_id)
    boiler = {k: v for k, v in entry.options["boiler"].items() if k not in PANEL_KEYS}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
    hass.config_entries.options.async_abort(result["flow_id"])
    result = await open_control(hass, entry_id)  # made before the question: the path asked
    result = await options_step(hass, result, {"write_path": "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("mode", ["monitor", "full"])
async def test_the_mode_of_an_entry_made_before_the_connection_question_is_saved(
    hass: HomeAssistant, entities: dict[str, str], mode: str
) -> None:
    """The mode item of an entry made before the connection question, which stores no
    connection: saving it works — monitoring only, or full control — and the boiler keeps the
    class it has, which no connection decides; no connection is made up. Before, the form
    failed: the class was read off a connection the entry does not have."""
    entry_id = await create_entry(hass, entities, "simple")
    entry = hass.config_entries.async_get_entry(entry_id)
    boiler = {k: v for k, v in entry.options["boiler"].items() if k not in PANEL_KEYS}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
    await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "mode" in menu["menu_options"]
    result = await options_step(hass, menu, {"next_step_id": "mode"})
    result = await options_step(hass, result, {"control_mode": mode})
    # W33: a control mode picked shows the form again with the outdoor cut-off.
    result = await control_chain.cutoff_round(
        partial(options_step, hass), result, {"control_mode": mode}
    )
    if result.get("step_id") == "confirm_blocking":
        result = await options_step(hass, result, {"save_anyway": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    saved = hass.config_entries.async_get_entry(entry_id).options["boiler"]
    assert saved["control_mode"] == mode
    assert saved["class"] == boiler["class"]
    assert "connection" not in saved


async def test_the_own_room_controller_tick_is_offered_on_the_entity_and_relay_paths_only(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Answers F and M: shown on the entity path with the virtual topology (X8 adds the relay
    path); not on either gateway path, nor on the entity path with a gateway topology."""
    loaded_gateway(hass, "gw")
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))

    async def fields(answer: dict[str, Any]) -> set[str]:
        result = await open_control(hass, entry_id)
        result = await options_step(hass, result, answer)
        return {str(marker) for marker in result["data_schema"].schema}

    read_back = {"confirmed_entity": "number.boiler_flow"}
    entity = await fields({"write_path": "entity", "topology": "virtual"} | read_back)
    assert "own_room_controller" in entity
    from custom_components.vtherm_smart_boiler.config_flow import control_entity_schema

    for control in ({}, {"write_path": "entity"}, {"write_path": "relay?", "topology": "virtual"}):
        schema = control_entity_schema({"control": control})
        assert "own_room_controller" not in {str(marker) for marker in schema.schema}
    for topology, kind in (
        ("gateway_standalone", "none"),
        ("gateway_with_thermostat", "opentherm"),
    ):
        answer = {"topology": topology, "thermostat_kind": kind} | read_back
        shown = await fields({"write_path": "entity"} | answer)
        assert "setpoint_entity" in shown  # the writable-entity step, reached
        assert "own_room_controller" not in shown
        for path in ("opentherm_gw", "otgw_mqtt"):
            shown = await fields({"write_path": path} | answer)
            assert "own_room_controller" not in shown


async def test_the_tick_is_refused_with_a_hand_back_value_that_stops_heating(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A hand-back value that stops heating leaves nothing for the boiler's own room controller
    to take over. Accepted with a hand-back that does not; left out, it is not ticked."""
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    details = {"setpoint_entity": "number.boiler_flow", "write_type": "held"}
    stops = {"hand_back": "value", "hand_back_value": 0, "hand_back_value_effect": "heating_stops"}
    result = await options_step(hass, result, details | stops | {"own_room_controller": True})
    assert result["errors"] == {"own_room_controller": "own_room_controller_but_heating_stops"}
    own = stops | {"hand_back_value_effect": "own_control"}
    result = await options_step(hass, result, details | own | {"own_room_controller": True})
    assert result["step_id"] == "control_curve"
    result = await options_step(hass, result, {"slope": 0.85, "hard_min": 25, "hard_max": 60})
    assert result["step_id"] == "control_alarms"  # the boiler's own control takes over (Y1)
    result = await options_step(hass, result, {"write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["own_room_controller"] is True
    # Another topology: the step no longer shows it, and saving it drops the tick.
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {
            "write_path": "entity",
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "confirmed_entity": "number.boiler_flow",
        },
    )
    result = await options_step(hass, result, details | own)
    assert result["step_id"] == "control_curve"
    result = await options_step(hass, result, {"slope": 0.85, "hard_min": 25, "hard_max": 60})
    assert result["step_id"] == "control_alarms"  # a value declared "own control" (Y1)
    result = await options_step(hass, result, {"write_ignored": "info"})
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert "own_room_controller" not in control


# --- X4: VT's activation delay (decision 5), the circuit alarm (decision 10), a zone's
# "closes when off" kept (decision 4) ------------------------------------------------------------


def form_default(result: dict[str, Any], key: str) -> Any:
    """What a form offers for a field: its default, else its suggested value."""
    for marker in result["data_schema"].schema:
        if str(marker) == key:
            if callable(marker.default):
                return marker.default()
            return (marker.description or {}).get("suggested_value")
    raise AssertionError(f"{key} is not in the form")


async def to_control_curve(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """The gateway path up to its curve step — stand-alone, so no alarm step follows at the
    simple level (Y1: the reaction to an ignored write is offered only where a thermostat or
    the boiler's own control takes over)."""
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {
            "write_path": "opentherm_gw",
            "topology": "gateway_standalone",
            "thermostat_kind": "none",
            "confirmed_entity": "sensor.gw_control_setpoint",
        },
    )
    result = await options_step(hass, result, {"gateway_id": "living_room_gw"})
    assert result["step_id"] == "control_curve"
    return result


async def to_gateway_item(
    hass: HomeAssistant, entry_id: str, item: str = "control_behaviour"
) -> dict[str, Any]:
    """A control item after the curve (I8, decision H) — the behaviour, VT's activation delay
    its own, by default: the gateway path up to its curve, the curve answered, then the item
    picked from the menu."""
    result = await to_control_curve(hass, entry_id)
    flow = hass.config_entries.options
    menu = await flow.async_configure(result["flow_id"], curve_answer(result, CURVE_ANSWERS))
    assert menu["type"] is FlowResultType.MENU
    result = await flow.async_configure(menu["flow_id"], {"next_step_id": item})
    assert result["step_id"] == item
    return result


def loaded_gateway(hass: HomeAssistant, gateway_id: str) -> MockConfigEntry:
    """An OpenTherm Gateway set up and running in Home Assistant."""
    entry = MockConfigEntry(
        domain="opentherm_gw", data={"id": gateway_id}, state=ConfigEntryState.LOADED
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def gateway(hass: HomeAssistant) -> None:
    loaded_gateway(hass, "living_room_gw")
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})


CURVE_ANSWERS = {"hard_min": 25, "hard_max": 70}


@pytest.mark.usefixtures("gateway")
async def test_the_helper_is_asked_at_the_simple_level_and_checked(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I12: the behaviour item — shown at the simple level, VT's central boiler's helper its one
    required field there, VT's two thresholds beside it (I14.12) — has no default: the user
    picks it. One that does not exist, or that is no input_boolean, is refused; the one picked
    is stored, and offered afterwards."""
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await to_gateway_item(hass, entry_id)
    assert {str(marker) for marker in result["data_schema"].schema} == {
        "vt_boiler_helper", "vt_device_threshold_entity", "vt_power_threshold_entity",
    }  # fmt: skip
    assert form_default(result, "vt_boiler_helper") is None
    result = await options_step(hass, result, {"vt_boiler_helper": "input_boolean.not_there"})
    assert result["errors"] == {"vt_boiler_helper": "vt_helper_missing"}
    result = await options_step(hass, result, {"vt_boiler_helper": "switch.fireplace"})
    assert result["errors"] == {"vt_boiler_helper": "vt_helper_not_input_boolean"}
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["vt_boiler_helper"] == VT_HELPER
    for gone in ("activation_delay_s", "count_threshold", "count_by"):
        assert gone not in control
    result = await to_gateway_item(hass, entry_id)
    assert form_default(result, "vt_boiler_helper") == VT_HELPER


@pytest.mark.parametrize(
    ("connection", "level", "items"),
    [
        ("opentherm_gw", "simple", ["control_curve", "control_behaviour"]),
        # W32 (R1): with no reaction to offer, the alarm step is not offered at the advanced level.
        ("opentherm_gw", "advanced", ["control_curve", "control_behaviour"]),
        ("other_entity", "simple", ["control", "control_curve", "control_behaviour"]),
        ("relay", "advanced", ["control", "control_behaviour"]),
        (None, "advanced", ["control"]),
    ],
    ids=["gateway_simple", "gateway_advanced", "entity", "relay", "before_the_question"],
)
def test_the_control_items_follow_the_path_and_the_level(
    connection: str | None, level: str, items: list[str]
) -> None:
    """I8 (decision H): the device where it asks something — the writable entity, the relay,
    the path an entry made before the connection question picks —, the curve with full
    control, the behaviour always, the alarm reactions where any applies (never for a relay,
    Y1); before a path is picked, the device alone. No frost protection item (I12.10: VT's)."""
    from custom_components.vtherm_smart_boiler.config_flow import CONTROL_ITEMS, section_shown

    mode = "on_off" if connection == "relay" else "full"
    boiler = {} if connection is None else {"connection": connection, "control_mode": mode}
    options = {"level": level, "boiler": boiler}
    assert [item for item in CONTROL_ITEMS if section_shown(options, item)] == items


@pytest.mark.parametrize("level", ["simple", "advanced"])
@pytest.mark.parametrize(
    ("control", "offered"),
    [
        ({"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}, True),
        ({"topology": "gateway_standalone", "thermostat_kind": "none"}, False),
        (
            {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm", "hand_back": 7},
            False,
        ),
        ("garbage", False),
        (None, False),
    ],
    ids=["thermostat", "stand_alone", "unreadable_hand_back", "not_a_section", "no_section"],
)
def test_the_alarm_item_is_on_the_menu_only_where_a_reaction_is_offered(
    level: str, control: Any, offered: bool
) -> None:
    """W32 (R1): "Alarm reactions" is on the menu — at both levels alike — only where the
    ignored-write reaction is offered; a stored section that cannot be read, or none, offers
    nothing, and the menu does not crash."""
    from custom_components.vtherm_smart_boiler.config_flow import alarm_step_offered, section_shown

    stored = {"write_path": "opentherm_gw"} | control if isinstance(control, dict) else control
    options: dict[str, Any] = {
        "level": level,
        "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
    }
    if control is not None:
        options["control"] = stored
    assert alarm_step_offered(options) is offered
    assert section_shown(options, "control_alarms") is offered


@pytest.mark.usefixtures("gateway")
async def test_each_control_item_checks_the_write_path_first(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8 (decision H): each control item opens with the write path's own checks, as the
    chain's first step made them — here the setpoint's read-back gone from the signals: every
    item sends the user to the signals with the reason, before anything else is asked."""
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_control_curve(hass, entry_id)
    result = await options_step(hass, result, CURVE_ANSWERS)
    while result["type"] is FlowResultType.FORM:
        result = await options_step(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    signals = {k: v for k, v in entry.options["signals"].items() if k != "ch_setpoint"}
    control = {k: v for k, v in entry.options["control"].items() if k != "confirmed_entity"}
    # With a thermostat, where the alarm item is offered too (R1 of the restore button, W32).
    control |= {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "signals": signals, "control": control}
    )
    await hass.async_block_till_done()
    for item in ("control_curve", "control_behaviour", "control_alarms"):
        menu = await hass.config_entries.options.async_init(entry_id)
        assert item in menu["menu_options"]
        shown = await hass.config_entries.options.async_configure(
            menu["flow_id"], {"next_step_id": item}
        )
        expected = ("heating", {"base": "confirmed_entity_missing"})
        assert (shown["step_id"], shown["errors"]) == expected, item
        hass.config_entries.options.async_abort(shown["flow_id"])


@pytest.mark.usefixtures("gateway")
async def test_restoring_defaults_keeps_the_helper(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Not an advanced setting: "restore defaults" keeps VT's central boiler's helper (I12)."""
    other = "input_boolean.another_helper"
    hass.states.async_set(other, "off")
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_control_curve(hass, entry_id)
    result = await options_step(hass, result, CURVE_ANSWERS)
    assert result["step_id"] == "control_behaviour"
    result = await options_step(hass, result, {"vt_boiler_helper": other})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    await options_step(hass, result, {"level": "simple", "restore_defaults": True})
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["vt_boiler_helper"] == other


async def open_circuit(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    menu = await hass.config_entries.options.async_init(entry_id)
    return await options_step(hass, menu, {"next_step_id": "circuit_1"})


def set_circuit_max(hass: HomeAssistant, entry_id: str, maximum: float) -> None:
    """The first circuit's highest water temperature, as its form stores it (I8, F2)."""
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    circuits = [dict(c) for c in entry.options["circuits"]]
    circuits[0]["max_flow"] = maximum
    hass.config_entries.async_update_entry(entry, options={**entry.options, "circuits": circuits})


def circuits_of(hass: HomeAssistant, entry_id: str) -> list[dict[str, Any]]:
    return hass.config_entries.async_get_entry(entry_id).options["circuits"]


async def test_the_circuit_alarm_is_pre_filled_and_must_be_above_the_maximum(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 10, advanced level: the alarm temperature and time are pre-filled when the
    maximum is first entered — the maximum + 5 K and 10 min — never empty, and not changed by
    themselves later; the alarm must be above the maximum. I15.4 (the owner's decision 3): the
    alarm is asked in "Faults and safety", named by its circuit."""
    entry_id = await create_entry(hass, entities, "advanced")
    result = await open_circuit(hass, entry_id)
    assert "max_flow_alarm" not in result["data_schema"].schema
    answer = {"control": "unmixed_shared", "add_another": False}
    await options_step(hass, result, answer | {"max_flow": 40})
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0] | {} == {
        "id": "main",
        "control": "unmixed_shared",
        "max_flow": 40,
        "max_flow_alarm": 45,
        "max_flow_alarm_min": 10,
    }  # the only circuit lists no room: every room is its (I12.11)
    result = await open_item(hass, entry_id, "faults")
    assert result["description_placeholders"]["circuit_1"] == "1"
    assert form_default(result, "circuit_1_alarm") == 45
    assert form_default(result, "circuit_1_alarm_min") == 10
    result = await options_step(hass, result, {"circuit_1_alarm": 40})
    assert result["errors"] == {"circuit_1_alarm": "max_flow_alarm_not_above_max"}
    result = await options_step(hass, result, {"circuit_1_alarm": 48, "circuit_1_alarm_min": 20})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    circuit = circuits_of(hass, entry_id)[0]
    assert (circuit["max_flow_alarm"], circuit["max_flow_alarm_min"]) == (48, 20)
    # A new maximum leaves the alarm as the user set it; one not above it is refused, on the
    # maximum — the circuit's form does not show the alarm.
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, answer | {"max_flow": 48})
    assert result["errors"] == {"max_flow": "max_flow_alarm_not_above_max"}
    result = await options_step(hass, result, answer | {"max_flow": 42})
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0]["max_flow_alarm"] == 48
    # Without a maximum there is no alarm.
    result = await open_circuit(hass, entry_id)
    await options_step(hass, result, answer)
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0] == {"id": "main", "control": "unmixed_shared"}


# --- I22.18: the highest water of an unmixed floor -------------------------------------------

UNMIXED_FLOOR = {"control": "unmixed_shared", "unmixed_underfloor": "yes"}
HOT_FLOOR = {"max_flow": "max_flow_hot_floor"}


async def test_an_unmixed_floor_above_55_is_confirmed_naming_the_risk_and_then_kept(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I22.18 (the owner, 2026-12-08): on floor loops without their own mixer, a highest water
    above 55 °C is asked to be confirmed, the risk named; the same answer again confirms it, and
    it is kept with the value confirmed — a later save of it is not asked again; a new value
    above 55 °C is. The field's text says what to enter, its degrees in Home Assistant's unit."""
    entry_id = await create_entry(hass, entities, "advanced")
    result = await open_circuit(hass, entry_id)
    placeholders = result["description_placeholders"]
    assert (placeholders["hot_floor"], placeholders["floor_supply"]) == ("55 °C", "54 °C")
    assert placeholders["floor_surface"] == "29 °C"

    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 60})
    assert result["errors"] == HOT_FLOOR
    assert "max_flow_confirmed" not in circuits_of(hass, entry_id)[0]  # nothing saved yet
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 60})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    circuit = circuits_of(hass, entry_id)[0]
    assert (circuit["max_flow"], circuit["max_flow_confirmed"]) == (60, 60)

    # Saved again as it is: kept, not asked; a new value above 55 °C is asked again.
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 60})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 62})
    assert result["errors"] == HOT_FLOOR
    # At 55 °C or below nothing is asked, and the confirmation goes with the value.
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 55})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert "max_flow_confirmed" not in circuits_of(hass, entry_id)[0]


async def test_a_hot_floor_not_confirmed_is_not_saved(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The confirmation not given — another value sent instead, or the form left: nothing is
    saved, and a value changed after the question is asked about afresh."""
    entry_id = await create_entry(hass, entities, "advanced")
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 60})
    assert result["errors"] == HOT_FLOOR
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 65})
    assert result["errors"] == HOT_FLOOR  # another value: asked again, not taken
    hass.config_entries.options.async_abort(result["flow_id"])  # the form left
    assert "max_flow" not in circuits_of(hass, entry_id)[0]
    # A new form asks again: the question asked in a flow left behind confirms nothing.
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 65})
    assert result["errors"] == HOT_FLOOR


async def test_the_highest_water_empty_out_of_range_or_not_a_number(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The field empty on an unmixed floor is refused as before; out of its range or not a
    number, the form refuses it before anything is judged — nothing is saved either way."""
    entry_id = await create_entry(hass, entities, "advanced")
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, UNMIXED_FLOOR)
    assert result["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    for wrong in (200, -5, "warm"):
        with pytest.raises(InvalidData):
            await hass.config_entries.options.async_configure(
                result["flow_id"], UNMIXED_FLOOR | {"max_flow": wrong}
            )
    assert "max_flow" not in circuits_of(hass, entry_id)[0]


async def test_an_older_entry_holding_a_hot_floor_is_asked_once_when_its_circuit_is_saved(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """An entry stored before I22.18 with 65 °C on an unmixed floor: nothing changes by
    itself and another section saves as before; the circuit's own save asks once, and keeps the
    value once confirmed."""
    entry_id = await create_entry(hass, entities, "advanced")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    circuits = [{**circuits_of(hass, entry_id)[0], **UNMIXED_FLOOR, "max_flow": 65}]
    hass.config_entries.async_update_entry(entry, options={**entry.options, "circuits": circuits})
    await hass.async_block_till_done()
    result = await open_item(hass, entry_id, "faults")
    result = await options_step(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0]["max_flow"] == 65

    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 65})
    assert result["errors"] == HOT_FLOOR
    result = await options_step(hass, result, UNMIXED_FLOOR | {"max_flow": 65})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0]["max_flow_confirmed"] == 65


def test_which_circuits_ask_for_the_confirmation() -> None:
    """Only a circuit fed straight from the boiler with unmixed floor loops — the user's "yes",
    or a room on it marked underfloor (the cautious reading) — above 55 °C; never radiators, a
    mixed circuit, or a value that is no number. A confirmation for another value counts for
    nothing; one stored for a floor no longer hot goes."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        hot_floor,
        hot_floor_to_confirm,
        with_hot_floor_confirmed,
    )

    floor = {"id": "main", **UNMIXED_FLOOR, "max_flow": 60}
    assert hot_floor_to_confirm(floor)
    assert not hot_floor_to_confirm(floor | {"max_flow_confirmed": 60.0})
    assert hot_floor_to_confirm(floor | {"max_flow_confirmed": 58})
    assert hot_floor_to_confirm(
        {"control": "unmixed_shared", "unmixed_underfloor": "dont_know", "max_flow": 60,
         "underfloor": ["climate.bathroom"]}
    )  # fmt: skip
    for cool in (
        floor | {"max_flow": 55},
        floor | {"unmixed_underfloor": "no"},
        floor | {"control": "mixed"},
        floor | {"max_flow": "60"},
        floor | {"max_flow": True},
        floor | {"max_flow": float("nan")},
        {"id": "main", "unmixed_underfloor": "yes", "max_flow": 60},  # no type: not straight
    ):
        assert not hot_floor(cool), cool
        assert not hot_floor_to_confirm(cool), cool
    stored = floor | {"max_flow_confirmed": 60}
    assert with_hot_floor_confirmed(floor, stored)["max_flow_confirmed"] == 60
    assert "max_flow_confirmed" not in with_hot_floor_confirmed(floor | {"max_flow": 61}, stored)
    assert "max_flow_confirmed" not in with_hot_floor_confirmed(floor | {"max_flow": 50}, stored)
    assert "max_flow_confirmed" not in with_hot_floor_confirmed(
        floor, {"max_flow_confirmed": "sixty"}
    )


def test_the_too_hot_alarm_is_asked_only_of_a_circuit_whose_water_is_read() -> None:
    """I15.4 (the owner's decision 3): "Faults and safety" asks a circuit's too-hot alarm at the
    advanced level only where its water is read — its own sensor, or the boiler's flow for a
    circuit fed straight from it; a stored circuit this version cannot read asks nothing."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        FAULTS,
        circuit_alarms_shown,
        panel_schema,
    )

    advanced: dict[str, Any] = {"level": "advanced", "signals": {}}
    direct = {"control": "unmixed_shared", "max_flow": 40}
    mixed = {"control": "separate", "max_flow": 40}
    read = mixed | {"flow_entity": "sensor.mixed"}
    assert circuit_alarms_shown(advanced | {"circuits": [direct, mixed]}) == []  # nothing read
    assert circuit_alarms_shown(advanced | {"circuits": [direct, read]}) == [1]
    flow = advanced | {"signals": {"flow": "sensor.flow"}}
    assert circuit_alarms_shown(flow | {"circuits": [direct, mixed]}) == [0]
    broken = advanced | {"circuits": ["broken", read]}
    assert circuit_alarms_shown(broken) == [1]
    fields = {str(marker) for marker in panel_schema(broken, FAULTS).schema}
    assert {"circuit_2_alarm", "circuit_2_alarm_min"} <= fields
    assert "circuit_1_alarm" not in fields


async def test_the_simple_level_pre_fills_the_circuit_alarm_it_does_not_show(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """At the simple level the alarm's fields are hidden: the pre-fill is stored with the
    maximum, kept as it is, and a maximum that reaches the hidden alarm temperature is refused
    on the maximum's field; the level shows hidden settings only once they differ from it."""
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    assert "max_flow_alarm" not in result["data_schema"].schema
    await options_step(hass, result, {"control": "unmixed_shared", "max_flow": 40})
    await hass.async_block_till_done()
    circuit = circuits_of(hass, entry_id)[0]
    assert (circuit["max_flow_alarm"], circuit["max_flow_alarm_min"]) == (45, 10)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "level" in menu["menu_options"]  # the pre-fill is no hidden setting
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, {"control": "unmixed_shared", "max_flow": 44})
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0]["max_flow_alarm"] == 45  # not changed by itself
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, {"control": "unmixed_shared", "max_flow": 45})
    assert result["errors"] == {"max_flow": "max_flow_alarm_not_above_max"}


# --- X5: configuration refused in the form --------------------------------------------------------

BOILER_FLOW = "number.boiler_flow"
CH_SWITCH = "switch.boiler_ch"


async def to_control_entity(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """The entity path, with the virtual topology, up to its writable-entity step."""
    hass.states.async_set(BOILER_FLOW, "45", {"unit_of_measurement": "°C"})
    hass.states.async_set(CH_SWITCH, "on")
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": BOILER_FLOW},
    )
    assert result["step_id"] == "control_entity"
    return result


async def test_same_switch_for_heating_and_external_control_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """T-38 (P-03): the heating switch picked again as the external-control switch would be
    switched on and off by every hand-back for ever — refused on the later field. Negative: the
    external switch left empty is "missing", as before."""
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await to_control_entity(hass, entry_id)
    details = {
        "setpoint_entity": BOILER_FLOW,
        "write_type": "held",
        "ch_entity": CH_SWITCH,
        "ch_write_type": "held",
        "hand_back": "switch",
        "hand_back_entity_write_type": "held",
    }
    result = await options_step(hass, result, details | {"hand_back_entity": CH_SWITCH})
    assert result["errors"] == {"hand_back_entity": "hand_back_switch_is_heating_switch"}
    result = await options_step(hass, result, details)
    assert result["errors"] == {"hand_back_entity": "hand_back_entity_missing"}
    hass.states.async_set("switch.external_control", "off")
    result = await options_step(
        hass, result, details | {"hand_back_entity": "switch.external_control"}
    )
    assert result["step_id"] == "control_curve"


@pytest.mark.parametrize("field", ["ch_entity", "hand_back_entity"])
async def test_a_switch_a_vt_zone_drives_is_refused_on_the_entity_path(
    hass: HomeAssistant, entities: dict[str, str], field: str
) -> None:
    """PB-54: on the entity path the heating switch and the external-control switch are checked
    against the switches VT thermostats drive, as the relay is — VT's toggles would read as
    another controller. Negative: a switch no zone drives is accepted."""

    entry_id = await create_entry(hass, entities, "simple", ("living",))
    built_on(hass, entities["bedroom"], "switch.room_heater")
    hass.states.async_set("switch.room_heater", "off")
    hass.states.async_set("switch.external_control", "off")
    result = await to_control_entity(hass, entry_id)
    details = {
        "setpoint_entity": BOILER_FLOW,
        "write_type": "held",
        "ch_entity": CH_SWITCH,
        "ch_write_type": "held",
        "hand_back": "switch",
        "hand_back_entity": "switch.external_control",
        "hand_back_entity_write_type": "held",
    }
    result = await options_step(hass, result, details | {field: "switch.room_heater"})
    assert result["errors"] == {field: "entity_used_by_zone"}
    result = await options_step(hass, result, details)
    assert result["step_id"] == "control_curve"


@pytest.mark.parametrize("field", ["setpoint_entity", "ch_entity", "hand_back_entity"])
async def test_a_write_target_through_a_cloud_is_refused_on_the_entity_path(
    hass: HomeAssistant, entities: dict[str, str], field: str
) -> None:
    """The form says it at once: a setpoint, heating switch or external-control switch of an
    integration that works through a cloud. Negative: the local ones are accepted."""
    from homeassistant.helpers import entity_registry as er

    mock_integration(hass, MockModule("maker", partial_manifest={"iot_class": "cloud_polling"}))
    domain = "number" if field == "setpoint_entity" else "switch"
    cloud = er.async_get(hass).async_get_or_create(domain, "maker", "target").entity_id
    hass.states.async_set(cloud, "40" if domain == "number" else "off")
    hass.states.async_set("switch.external_control", "off")
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await to_control_entity(hass, entry_id)
    details = {
        "setpoint_entity": BOILER_FLOW,
        "write_type": "held",
        "ch_entity": CH_SWITCH,
        "ch_write_type": "held",
        "hand_back": "switch",
        "hand_back_entity": "switch.external_control",
        "hand_back_entity_write_type": "held",
    }
    result = await options_step(hass, result, details | {field: cloud})
    assert result["errors"] == {field: "write_through_cloud"}
    result = await options_step(hass, result, details)
    assert result["step_id"] == "control_curve"


@pytest.mark.parametrize("field", ["setpoint_entity", "ch_entity", "hand_back_entity"])
async def test_a_write_target_home_assistant_does_not_have_is_refused_at_the_form(
    hass: HomeAssistant, entities: dict[str, str], field: str
) -> None:
    """I19.10 (the testing session's list, §3 item 5): a setpoint entity, heating switch or
    external-control switch typed in as an ID Home Assistant has neither in its states nor in its
    entity registry is refused on its field — its domain alone no longer passes it; nothing is
    saved. Negative: one in the registry that has not loaded yet (Home Assistant starting, its
    integration reloading) is taken."""
    from homeassistant.helpers import entity_registry as er

    domain = "number" if field == "setpoint_entity" else "switch"
    hass.states.async_set("switch.external_control", "off")
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await to_control_entity(hass, entry_id)
    stored = copy.deepcopy(dict(hass.config_entries.async_get_entry(entry_id).options))
    details = {
        "setpoint_entity": BOILER_FLOW,
        "write_type": "held",
        "ch_entity": CH_SWITCH,
        "ch_write_type": "held",
        "hand_back": "switch",
        "hand_back_entity": "switch.external_control",
        "hand_back_entity_write_type": "held",
    }
    result = await options_step(hass, result, details | {field: f"{domain}.not_there"})
    assert (result["step_id"], result["errors"]) == (
        "control_entity",
        {field: "entity_not_in_home_assistant"},
    )
    assert dict(hass.config_entries.async_get_entry(entry_id).options) == stored
    loading = er.async_get(hass).async_get_or_create(domain, "maker", "loading").entity_id
    assert hass.states.get(loading) is None  # in the registry, not loaded yet
    result = await options_step(hass, result, details | {field: loading})
    assert result["step_id"] == "control_curve"


async def test_a_relay_through_a_cloud_is_refused(hass: HomeAssistant) -> None:
    from homeassistant.helpers import entity_registry as er

    from custom_components.vtherm_smart_boiler.config_flow import relay_entity_error

    mock_integration(hass, MockModule("maker", partial_manifest={"iot_class": "cloud_push"}))
    relay = er.async_get(hass).async_get_or_create("switch", "maker", "relay").entity_id
    assert relay_entity_error(hass, {}, relay) == "write_through_cloud"


async def test_one_entity_for_two_signals_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """T-32 (P-16): one entity for two signals is refused on the later field in the form's
    order; at the simple level, a clash with a stored advanced signal shows on the field that
    is shown. Negative: the optional fields left empty are accepted."""
    result = await start_setup(hass)
    result = await step(hass, result, {"name": "Boiler", "level": "advanced"})
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    clash = signals | {"ch_active": entities["flame"]}
    result = await step(hass, result, clash)
    if not result["errors"]:  # heating active revealed the bypass (I8, E1): shown again
        result = await step(hass, result, clash)
    assert result["errors"] == {"ch_active": "entity_for_two_signals"}
    result = await step(hass, result, signals | {"return": entities["flow"]})
    assert result["errors"] == {"return": "entity_for_two_signals"}
    result = await step(hass, result, signals)
    assert result["step_id"] == "faults"  # I15.4: Heating done, the next panel
    # A signal the simple level does not show keeps what is stored.
    hass.states.async_set("binary_sensor.boiler_ch", "off")
    options = _rich_options(entities) | {
        "signals": signals | {"ch_active": "binary_sensor.boiler_ch"}
    }
    entry_id = await _entry(hass, options)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    result = await options_step(hass, result, signals | {"flame": "binary_sensor.boiler_ch"})
    assert result["errors"] == {"flame": "entity_for_two_signals"}


async def test_options_save_problem_returns_to_its_step(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """T-12: a problem only the whole check finds — flue-gas limits out of order — is found at
    "Save and finish" (I7): its step shows again with it, nothing saved; corrected, it saves."""
    options = _rich_options(entities)
    signals = options["signals"] | {"flue_gas": entities["flue_gas"]}
    entry_id = await _entry(hass, options | {"level": "advanced", "signals": signals})
    configure = hass.config_entries.options.async_configure
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await configure(menu["flow_id"], {"next_step_id": "faults"})  # I15.4
    flue_gas = {"flue_gas": entities["flue_gas"]}
    result = await configure(
        result["flow_id"], flue_gas | {"flue_gas_warning": 90.0, "flue_gas_alarm": 80.0}
    )
    assert result["type"] is FlowResultType.MENU
    result = await configure(result["flow_id"], {"next_step_id": "save"})
    assert result["step_id"] == "faults"
    assert result["errors"]
    stored = hass.config_entries.async_get_entry(entry_id).options.get("monitor", {})
    assert "flue_gas_alarm" not in stored
    result = await configure(
        result["flow_id"], flue_gas | {"flue_gas_warning": 85.0, "flue_gas_alarm": 100.0}
    )
    result = await configure(result["flow_id"], {"next_step_id": "save"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    saved = hass.config_entries.async_get_entry(entry_id).options
    assert saved["monitor"]["flue_gas_alarm"] == 100.0


async def test_off_must_stay_below_the_lowest_water_temperature_at_every_level(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-25: without a heating switch "off" is a low setpoint, at least 1 K below the lowest
    water temperature — checked on the curve step at the simple level, against the default
    "off" and a stored one, and on the level form after "restore defaults". Negative: with a
    heating switch "off" is no setpoint, and nothing is checked."""
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    details = {
        "setpoint_entity": BOILER_FLOW,
        "write_type": "held",
        "hand_back": "value",
        "hand_back_value": 30,
        "hand_back_value_effect": "own_control",
    }
    curve = {"slope": 0.85, "hard_max": 60}
    result = await to_control_entity(hass, entry_id)
    result = await options_step(hass, result, details)
    result = await options_step(hass, result, curve | {"hard_min": 10.5})  # "off": 10 °C
    assert result["errors"] == {"hard_min": "off_setpoint_not_below_hard_min"}
    result = await options_step(hass, result, curve | {"hard_min": 11})
    assert result["step_id"] == "control_alarms"  # the boiler's own control takes over (Y1)
    result = await options_step(hass, result, {"write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    control = dict(entry.options["control"]) | {"off_setpoint": 12}  # stored at advanced
    hass.config_entries.async_update_entry(
        entry, options=dict(entry.options) | {"control": control}
    )
    await hass.async_block_till_done()
    result = await to_control_entity(hass, entry_id)
    result = await options_step(hass, result, details)
    result = await options_step(hass, result, curve | {"hard_min": 12.5})
    assert result["errors"] == {"hard_min": "off_setpoint_not_below_hard_min"}
    # After "restore defaults": "off" back at 10 °C next to a lowest water temperature of 10.5.
    control = dict(entry.options["control"]) | {"off_setpoint": 5, "hard_min": 10.5}
    options = dict(entry.options) | {"level": "advanced", "control": control}
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {"level": "simple", "restore_defaults": True})
    assert result["step_id"] == "level"
    assert result["errors"] == {"base": "off_setpoint_not_below_hard_min"}
    assert hass.config_entries.async_get_entry(entry_id).options["control"]["off_setpoint"] == 5
    # Negative: with a heating switch nothing is checked, at either place.
    switched = details | {"ch_entity": CH_SWITCH, "ch_write_type": "held"}
    result = await to_control_entity(hass, entry_id)
    result = await options_step(hass, result, switched)
    result = await options_step(
        hass,
        result,
        ADVANCED_CURVE | curve | {"hard_min": 10.5},
    )
    assert result["step_id"] == "control_behaviour"
    result = await options_step(hass, result, {"off_setpoint": 5})
    result = await options_step(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {"level": "simple", "restore_defaults": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_a_disabled_gateway_is_not_offered_and_mqtt_must_be_set_up(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-69, in the "Boiler interface" item (I8, decision D2): a disabled ``opentherm_gw`` entry
    is not offered, and its ID typed gives ``gateway_unknown``; one not running gives
    ``gateway_not_set_up``; the MQTT path needs the MQTT integration running — checked on the
    control step, which writes through it."""
    from homeassistant.config_entries import ConfigEntryDisabler

    MockConfigEntry(
        domain="opentherm_gw", data={"id": "disabled_gw"}, disabled_by=ConfigEntryDisabler.USER
    ).add_to_hass(hass)
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    await answer_panels(hass, entry_id, "opentherm_gw")
    gateway = {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    result = await open_interface(hass, entry_id)
    offered = next(v for m, v in result["data_schema"].schema.items() if str(m) == "gateway_id")
    assert offered is str  # nothing offered: the disabled gateway is not
    topology = {"topology": "gateway_with_thermostat"}
    result = await options_step(hass, result, {"gateway_id": "disabled_gw"} | topology)
    assert result["step_id"] == "interface"  # shown again with the terminals' question
    result = await options_step(hass, result, {"gateway_id": "disabled_gw"} | gateway)
    assert result["errors"] == {"gateway_id": "gateway_unknown"}
    idle = MockConfigEntry(domain="opentherm_gw", data={"id": "idle_gw"})  # not loaded
    idle.add_to_hass(hass)
    loaded_gateway(hass, "other_gw")  # two: the field is asked
    result = await open_interface(hass, entry_id)
    offered = next(v for m, v in result["data_schema"].schema.items() if str(m) == "gateway_id")
    assert offered.config["options"] == ["idle_gw", "other_gw"]
    result = await options_step(hass, result, {"gateway_id": "idle_gw"} | topology)
    result = await options_step(hass, result, {"gateway_id": "idle_gw"} | gateway)
    assert result["errors"] == {"gateway_id": "gateway_not_set_up"}
    idle.mock_state(hass, ConfigEntryState.LOADED)
    result = await options_step(hass, result, {"gateway_id": "idle_gw"} | gateway)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    mqtt = hass.config_entries.async_entries("mqtt")[0]
    mqtt.mock_state(hass, ConfigEntryState.NOT_LOADED)
    result = await open_control(hass, entry_id)
    answer = {"write_path": "otgw_mqtt", "confirmed_entity": "sensor.gw_control_setpoint"}
    result = await options_step(hass, result, answer | gateway)
    assert result["errors"] == {"base": "mqtt_not_set_up"}
    mqtt.mock_state(hass, ConfigEntryState.LOADED)
    result = await options_step(hass, result, answer)
    assert result["step_id"] == "control_curve"


@pytest.mark.parametrize("section", ["level", "gas_power", "heating"])
async def test_an_unknown_stored_value_is_a_form_error(
    hass: HomeAssistant, entities: dict[str, str], section: str
) -> None:
    """P-70: options holding a boiler class this version does not know; saving any section
    shows the first panel with ``invalid_boiler`` — no exception — where the connection is
    chosen again, which decides the class (I6.1; not passed off as a known one); then the options
    save."""
    options = {
        "level": "simple",
        "signals": {"flame": entities["flame"], "flow": entities["flow"]},
        "boiler": {"class": "steam", "dhw": "none", "condensing": True},
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    answers = {
        "level": {},
        "gas_power": {},
        "heating": {"flame": entities["flame"], "flow": entities["flow"]},
    }
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": section})
    result = await options_step(hass, result, answers[section])
    assert result["step_id"] == "connection"
    assert result["errors"] == {"base": "invalid_boiler"}
    assert form_default(result, "connection") is None
    result = await options_step(
        hass, result, {"connection": "read_only", "heat_source": "gas", "type": "single"}
    )
    assert result["step_id"] == "mode"
    result = await options_step(hass, result, {"control_mode": "monitor"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["boiler"]["class"] == "read_only"


async def test_options_that_cannot_be_read_are_a_form_error(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-70, PB-06: a section of another shape entirely is named (``invalid_signals``) on its
    step, never an exception; the signals step shows and saves."""
    options = {"level": "simple", "signals": "flame and flow"}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {})
    assert result["step_id"] == "heating"  # I15.4: the first of the boiler's panels
    assert result["errors"] == {"base": "invalid_signals"}
    result = await options_step(
        hass, result, {"flame": entities["flame"], "flow": entities["flow"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("level", "section", "value", "step", "code"),
    [
        ("advanced", "monitor", [], "faults", "invalid_monitor"),  # I15.4
        ("simple", "control", ["opentherm_gw"], "control", "invalid_control"),
        ("simple", "circuits", {"id": "main", "max_flow": 40}, "circuit", "invalid_circuit"),
    ],
)
async def test_a_section_of_another_shape_is_shown_from_empty_first(
    hass: HomeAssistant,
    entities: dict[str, str],
    level: str,
    section: str,
    value: object,
    step: str,
    code: str,
) -> None:
    """PB-06: a section stored in another shape (``monitor: []``, a list as the control section)
    neither breaks the menu nor its step: the save first shows that step, from empty, with its
    reason — the section is never dropped unseen; the next save goes through."""
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    options = {"level": level, "signals": signals, section: value}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert menu["type"] is FlowResultType.MENU
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {})
    assert result["step_id"] == step
    assert result["errors"] == {"base": code}
    if section == "monitor":
        result = await options_step(hass, result, {})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert isinstance(entry.options.get("monitor", {}), dict)  # nothing set: none kept


async def test_a_value_of_another_shape_inside_a_section_is_a_form_error(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-70: a value of another shape inside a section that no section check names — a list as
    a parameter — is ``unreadable_options`` on the signals step, never an exception at a save."""
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    options = {"level": "simple", "signals": signals, "parameters": {"water_volume": [1]}}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {})
    assert result["step_id"] == "heating"
    assert result["errors"] == {"base": "unreadable_options"}


@pytest.mark.parametrize("code", ["duplicate_circuit", "duplicate_device"])
async def test_stored_circuits_the_forms_cannot_make_are_a_form_error(
    hass: HomeAssistant, entities: dict[str, str], code: str
) -> None:
    """P-70: stored circuits the forms never make — two of one internal ID, one device in two
    circuits (a hand edit of the store) — are named on the circuit step at the save, and
    nothing is saved; removing the circuit shown lets the next save through. The forms keep
    them apart themselves: a circuit added takes a free ID, one edited keeps its own, and a
    device another circuit lists is refused (``device_in_another_circuit``)."""
    living, bedroom = entities["living"], entities["bedroom"]
    radiator = {living: ["switch.living_radiator"]}
    circuits = {
        "duplicate_circuit": [
            {"id": "main", "zones": [living]},
            {"id": "main", "zones": [bedroom]},
        ],
        "duplicate_device": [
            {"id": "main", "zones": [bedroom, living], "devices": radiator},
            {"id": "circuit_2", "zones": [living], "devices": radiator},
        ],
    }[code]
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    options = {"level": "advanced", "signals": signals, "circuits": circuits}
    stored = copy.deepcopy(options)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {})
    assert result["step_id"] == "circuit"
    assert result["errors"] == {"base": code}
    assert dict(entry.options) == stored  # nothing saved
    answer = {"control": "unmixed_shared", "remove_circuit": True}
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(entry.options["circuits"]) == 1


async def test_entities_are_checked_on_the_server(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-79: what the selectors filter in the browser is checked again on submit — a sensor as
    the flame, a climate of another integration as a zone.
    Negative: an entity of the right domain that has not reported yet is accepted."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    other = registry.async_get_or_create(
        "climate", "generic_thermostat", "hall", suggested_object_id="hall"
    ).entity_id
    hass.states.async_set(other, "heat")
    result = await start_setup(hass)
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    result = await step(hass, result, {"flame": entities["flow"], "flow": entities["flow"]})
    assert result["errors"] == {"flame": "entity_not_suitable"}
    result = await step(hass, result, {"flame": entities["flame"], "flow": "sensor.humidity"})
    assert result["errors"] == {"flow": "entity_not_suitable"}  # reported, not a temperature
    result = await step(
        hass, result, {"flame": entities["flame"], "flow": "sensor.not_reported_yet"}
    )
    assert result["step_id"] == "faults"  # no state yet: its domain suffices
    result = await walk_panels(hass, result, {})
    assert result["step_id"] == "circuit"  # the only circuit: every room is its (I12.11)
    result = await step(hass, result, {"control": "unmixed_shared"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"]["signals"]["flow"] == "sensor.not_reported_yet"


@pytest.mark.parametrize(
    ("page", "errors"),
    [
        # 20 + 0.4 · 35 = 34 °C at −15 °C, the shift −5: 29 °C — the lowest 30 never counts.
        ({"slope": 0.4, "shift": -5}, {"hard_min": "hard_min_not_below_design_flow"}),
        ({"slope": 0.4, "shift": -3.5}, None),  # 30.5 °C: above it, passes
        ({"slope": 3.0}, None),  # 125 °C at −15 °C: the circuit's 70 °C holds it
        ({"slope": 1.0}, None),  # the defaults with a slope of 1 pass
    ],
    ids=["min_at_curve", "min_below_curve", "steep", "defaults"],
)  # fmt: skip
@pytest.mark.usefixtures("gateway")
async def test_curve_cross_field_checks(
    hass: HomeAssistant,
    entities: dict[str, str],
    page: dict[str, Any],
    errors: dict[str, str] | None,
) -> None:
    """P-68 (provisional, K4), for the curve by slope and shift (I14.11): the lowest water
    temperature below the curve at its design point, or the curve would never count; a curve
    above the highest water temperature is held by it, no problem. I14.12: the slope and shift
    come from the Boiler page, checked there against the lowest water temperature stored — and
    the lowest, in its own form, against the curve stored."""
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_control_curve(hass, entry_id)
    result = await options_step(hass, result, ADVANCED_CURVE | {"hard_min": 30})
    assert result["step_id"] == "control_behaviour"  # no curve entered yet: nothing to check
    result = await options_step(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY  # W32: no alarm step stand-alone
    await hass.async_block_till_done()
    result = await page_save(hass, entry_id, page)
    if errors is not None:
        assert result["errors"] == errors
        return
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # The lowest raised past the stored curve's water at the hardest frost is refused in its
    # own form: 50 °C is above 30.5 °C, not above 55 °C.
    result = await to_control_curve(hass, entry_id)
    result = await options_step(hass, result, {"hard_min": 50})
    refused = page["slope"] < 1.0
    expected = {"hard_min": "hard_min_not_below_design_flow"} if refused else {}
    assert (result["step_id"], result["errors"]) == (
        "control_curve" if refused else "control_behaviour",
        expected,
    )
    hass.config_entries.options.async_abort(result["flow_id"])


@pytest.mark.parametrize(
    ("boiler", "control", "fields"),
    [
        # Monitoring only: the topics, which the plugin listens to, and nothing else.
        ({"connection": "otgw_mqtt", "control_mode": "monitor"}, {}, ["mqtt_top", "mqtt_node"]),
        ({"connection": "opentherm_gw", "control_mode": "monitor"}, {}, []),
        ({"connection": "read_only", "control_mode": "monitor"}, {}, []),
        # Control wanted: the topology where the connection does not decide it, the terminals
        # beside it until it says stand-alone (I14.5), what a thermostat reveals; the restart
        # indicator.
        (
            {"connection": "opentherm_gw", "control_mode": "full"},
            {},
            ["topology", "thermostat_kind", "restart_entity"],
        ),
        (
            {"connection": "otgw_mqtt", "control_mode": "full"},
            {"topology": "gateway_with_thermostat"},
            ["mqtt_top", "mqtt_node", "topology", "thermostat_kind",
             "thermostat_setpoint_entity", "restart_entity"],
        ),
        (
            {"connection": "other_entity", "control_mode": "full"},
            {"topology": "gateway_standalone"},
            ["topology", "restart_entity"],
        ),
        ({"connection": "esphome", "control_mode": "full"}, {}, ["restart_entity"]),
        ({"connection": "ems_esp", "control_mode": "full"}, {}, ["ems_esp_base", "restart_entity"]),
        ({"connection": "relay", "control_mode": "on_off"}, {}, ["restart_entity"]),
        # An entry made before the question: its write path stands for the connection.
        ({}, {"write_path": "entity"}, ["topology", "thermostat_kind", "restart_entity"]),
        ({}, {}, []),
    ],
)  # fmt: skip
def test_the_interface_asks_what_the_connection_and_mode_use(
    boiler: dict[str, Any], control: dict[str, Any], fields: list[str]
) -> None:
    """I8 (decision D2, A3): the "Boiler interface" item asks only what can work for the
    connection and the control mode; with nothing to ask it is not on the menu."""
    from custom_components.vtherm_smart_boiler.config_flow import interface_fields, section_shown

    options = {"boiler": boiler, "control": control}
    assert interface_fields(options) == fields
    assert section_shown(options, "interface") is bool(fields)


def test_the_interface_answers_at_their_edges() -> None:
    """I8 (decision D2): the one gateway set up but not running is named on the item; nothing to
    store for an entry with neither connection nor control; topics not answered stay; an entry
    whose boiler section holds nothing keeps none; a topology this version cannot read is no
    answer."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_interface,
        interface_answers_problem,
        interface_error,
    )
    from custom_components.vtherm_smart_boiler.control_config import WritePath

    gateway = {"boiler": {"connection": "opentherm_gw", "control_mode": "full"}}
    answer = {"topology": "gateway_standalone", "thermostat_kind": "none"}
    assert interface_error(gateway, answer, ["gw"], set()) == {"base": "gateway_not_set_up"}
    assert interface_error(gateway, answer, ["gw"], {"gw"}) == {}
    nothing: dict[str, Any] = {}
    apply_interface(nothing, {"restart_entity": "sensor.x"}, [])
    assert nothing == {}
    mqtt: dict[str, Any] = {"boiler": {"connection": "otgw_mqtt", "mqtt_top": "GW"}}
    apply_interface(mqtt, {}, [])
    assert mqtt["boiler"] == {"connection": "otgw_mqtt", "mqtt_top": "GW"}
    before: dict[str, Any] = {"control": {"write_path": "entity"}}
    apply_interface(before, {"topology": "virtual"}, [])
    assert "boiler" not in before
    assert before["control"]["topology"] == "virtual"
    unknown = {"topology": "a newer one"}
    assert interface_answers_problem(unknown, WritePath.ENTITY, None) == "topology_missing"


def test_the_relay_keeps_no_gateway_answers_and_no_control_keeps_the_interfaces() -> None:
    """I8 (decisions D2, B7): the relay has no topology, terminals or thermostat request — left
    from another connection, they go at the interface's save; "No control" (an entry made
    before the connection question) keeps the interface's answers, and with none takes the
    section out."""
    from custom_components.vtherm_smart_boiler.config_flow import apply_control, apply_interface

    relay: dict[str, Any] = {
        "boiler": {"connection": "relay", "control_mode": "on_off"},
        "control": {
            "write_path": "relay",
            "topology": "gateway_standalone",
            "thermostat_kind": "none",
        },
    }
    apply_interface(relay, {"restart_entity": "sensor.relay_uptime"}, [])
    assert relay["control"] == {"write_path": "relay", "restart_entity": "sensor.relay_uptime"}
    fresh: dict[str, Any] = {"boiler": {"connection": "relay", "control_mode": "on_off"}}
    apply_interface(fresh, {}, [])
    assert "control" not in fresh  # nothing answered: no section made
    bare: dict[str, Any] = {"control": {"write_path": "entity"}}
    apply_control(bare, {"write_path": "none"})
    assert "control" not in bare
    kept: dict[str, Any] = {"control": {"write_path": "entity", "topology": "virtual"}}
    apply_control(kept, {"write_path": "none"})
    assert kept["control"] == {"topology": "virtual"}


def test_the_gateway_field_takes_no_custom_value() -> None:
    """P-106: a gateway the integration does not know was always refused: none can be typed —
    in the "Boiler interface" item, which asks only where not exactly one is set up (I8, D2)."""
    from custom_components.vtherm_smart_boiler.config_flow import interface_schema

    options = {"boiler": {"connection": "opentherm_gw", "control_mode": "full"}}
    schema = interface_schema(options, None, ["gw", "gw2"])
    field = next(v for m, v in schema.schema.items() if str(m) == "gateway_id")
    assert field.config["custom_value"] is False
    assert field.config["options"] == ["gw", "gw2"]
    one = {str(m) for m in interface_schema(options, None, ["gw"]).schema}
    assert "gateway_id" not in one


async def test_a_circuit_is_removed_by_its_tick_with_its_zones(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8 (decisions F1, F4): a circuit's form removes it by a tick, and its rooms with it —
    on no circuit now; a circuit added, named, and removed again; one circuit left takes every
    room (I12.11): its own list goes."""
    options = _rich_options(entities) | {"level": "advanced"}
    entry_id = await _entry(hass, options)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert {"circuit_1", "circuit_2", "add_circuit"} <= set(menu["menu_options"])
    result = await options_step(hass, menu, {"next_step_id": "add_circuit"})
    assert "remove_circuit" not in result["data_schema"].schema  # a new one
    result = await options_step(hass, result, {"control": "unmixed_shared", "name": "Garage"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    added = circuits_of(hass, entry_id)[2]
    assert (added["id"], added["name"]) == ("circuit_3", "Garage")
    menu = await hass.config_entries.options.async_init(entry_id)
    assert menu["description_placeholders"]["circuit_3"] == "Garage"
    result = await options_step(hass, menu, {"next_step_id": "circuit_2"})
    assert "remove_circuit" in result["data_schema"].schema
    assert result["description_placeholders"]["name"] == "2"
    answer = {"control": "unmixed_shared", "remove_circuit": True}
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert [c["id"] for c in circuits_of(hass, entry_id)] == ["main", "circuit_3"]
    options = hass.config_entries.async_get_entry(entry_id).options
    assert entities["bedroom"] not in EntryConfig.from_options(options).installation.zone_ids
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "circuit_2"})
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id) == [
        {"id": "main", "control": "unmixed_shared", "flow_entity": entities["return"]}
    ]


async def test_a_circuit_run_by_other_automation_asks_its_request_and_need(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8 (decision F3): a circuit run by other automation — its type revealing them — asks
    whether it wants heat (an on/off entity) and the water it needs (a value, an entity), at
    both levels; an entity of the wrong kind is refused; another type keeps them hidden."""
    hass.states.async_set("input_boolean.mixer_wants", "off")
    hass.states.async_set("sensor.mixer_target", "35", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    assert "request_entity" not in result["data_schema"].schema
    result = await options_step(hass, result, {"control": "separate"})
    shown = {str(marker) for marker in result["data_schema"].schema}
    assert {"request_entity", "needed_temperature", "needed_entity"} <= shown
    answer = {"control": "separate", "request_entity": entities["flow"]}
    result = await options_step(hass, result, answer)
    assert result["errors"] == {"request_entity": "entity_not_suitable"}
    answer = {
        "control": "separate",
        "request_entity": "input_boolean.mixer_wants",
        "needed_temperature": 35,
        "needed_entity": "sensor.mixer_target",
    }
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    circuit = circuits_of(hass, entry_id)[0]
    assert circuit["request_entity"] == "input_boolean.mixer_wants"
    assert (circuit["needed_temperature"], circuit["needed_entity"]) == (35, "sensor.mixer_target")


async def test_a_need_on_a_circuit_with_underfloor_zones_is_warned_of_once(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The user's decision of 2026-10-14: a circuit run by other automation with a water need and
    underfloor zones is warned of once — at every call of those zones the boiler goes to that
    need, while a floor behind a mixer needs none; the same answer again is saved. Without
    underfloor zones nothing is said (the test above)."""
    entry_id = await create_entry(hass, entities, "simple", ("bedroom",))
    result = await open_circuit(hass, entry_id)
    zones = [entities["bedroom"]]
    answer = {"control": "separate"}  # the only circuit: every room is its (I12.11)
    result = await options_step(hass, result, answer)  # the type's fields revealed
    answer |= {"needed_temperature": 45, "underfloor": zones[:1]}
    result = await options_step(hass, result, answer)
    assert result["errors"] == {"needed_temperature": "need_on_underfloor"}  # by its field
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    circuit = circuits_of(hass, entry_id)[0]
    assert (circuit["needed_temperature"], circuit["underfloor"]) == (45, zones[:1])
    # Kept, it is not said again until the need changes.
    result = await options_step(hass, await open_circuit(hass, entry_id), answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    warmer = answer | {"needed_temperature": 50}
    result = await options_step(hass, await open_circuit(hass, entry_id), warmer)
    assert result["errors"] == {"needed_temperature": "need_on_underfloor"}


async def test_the_only_circuit_has_no_tick_to_remove_it(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8 (decision F1): the only circuit is never removed — its form has no tick."""
    entry_id = await create_entry(hass, entities, "advanced")
    result = await open_circuit(hass, entry_id)
    assert "remove_circuit" not in result["data_schema"].schema


async def test_restoring_defaults_keeps_the_pressure_limits(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-65, I14.14: "restore defaults" resets the monitor's thresholds — the flue-gas limits —
    but keeps the pressure limits, facts about the boiler; the periods have no field."""
    monitor = {"pressure_high_warning": 2.5, "pressure_high_alarm": 2.8, "flue_gas_warning": 70}
    options = _rich_options(entities) | {"level": "advanced", "monitor": monitor}
    entry_id = await _entry(hass, options)
    options = await _section(hass, entry_id, "level", {"level": "simple", "restore_defaults": True})
    assert options["monitor"] == {"pressure_high_warning": 2.5, "pressure_high_alarm": 2.8}
    config = EntryConfig.from_options(options).monitor
    assert (config.monitoring_days, config.monitor.diagnosis_window_days) == (0.0, 28)
    assert config.monitor.short_burn_s == 600.0


def controlled_options(entities: dict[str, str]) -> dict[str, Any]:
    """Options with control configured, and nothing in them blocking it."""
    return {
        "level": "simple",
        "signals": {"flame": entities["flame"], "flow": entities["flow"]},
        "boiler": {"class": "flow_setpoint", "dhw": "none", "condensing": True},
        "circuits": [{"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"}],
        "control": {
            "write_path": "opentherm_gw",
            "gateway_id": "living_room_gw",
            "confirmed_entity": "sensor.gw_control_setpoint",
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "curve": {"slope": 1.0},
            "vt_boiler_helper": VT_HELPER,  # I12
        },
    }


async def test_an_edit_that_would_block_control_is_confirmed_first(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Open after R6 #3: control configured and allowed; the first panels answered "another
    integration, read only" (I6.1: the class and the mode follow) asks first, with the blocker's
    text. Not confirmed: back to the menu, nothing saved — the answers kept there, named as
    unsaved (I7); confirmed: saved. Negative: an edit that adds no blocker saves at once."""
    from custom_components.vtherm_smart_boiler.config_flow import options_blockers

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=controlled_options(entities)
    )
    entry.add_to_hass(hass)
    assert options_blockers(entry.options) == []
    read_only = {"connection": "read_only", "heat_source": "gas", "type": "single"}
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "connection"})
    assert form_default(result, "connection") == "opentherm_gw"  # its write path names it
    result = await options_step(hass, result, read_only)
    assert result["step_id"] == "mode"
    result = await options_step(hass, result, {"control_mode": "monitor"})
    assert result["step_id"] == "confirm_blocking"
    shown = result["description_placeholders"]
    assert shown["first"] == (
        "“Monitoring only” is chosen, so the plugin writes nothing to the boiler: choose a "
        "control mode under “Control mode”."
    )
    assert shown["more"] == "0"
    assert form_default(result, "save_anyway") is False
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"save_anyway": False}
    )
    assert result["type"] is FlowResultType.MENU
    assert entry.options["boiler"]["class"] == "flow_setpoint"  # nothing saved
    assert "connection" not in entry.options["boiler"]
    assert result["description_placeholders"]["changes"] == (
        "Unsaved changes: Connection and boiler type, Control mode."
    )
    result = await options_step(hass, result, {"next_step_id": "connection"})
    assert form_default(result, "connection") == "read_only"  # I7: the edit stayed
    # The mode kept is one the connection can do: the menu, then the save (I8, D1).
    result = await options_step(hass, result, read_only)
    assert result["step_id"] == "confirm_blocking"  # asked again at the next save
    result = await options_step(hass, result, {"save_anyway": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["boiler"]["class"] == "read_only"
    assert entry.options["boiler"]["control_mode"] == "monitor"
    # Negative: control already blocked by the mode; an edit of the boiler's output adds
    # nothing.
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "gas_power"})
    result = await options_step(hass, result, {"boiler_min_power": 4.0})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_confirming_names_the_new_blocker_and_asks_nothing_without_control(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The first new blocker's text, for two circuit edits; with no control section in the
    stored options nothing is asked (adding or taking out control stops nothing)."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=controlled_options(entities)
    )
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    # A room of the only circuit's listed as underfloor, the circuit without its maximum.
    no_zones = {"control": "unmixed_shared", "underfloor": [entities["living"]]}
    result = await options_step(hass, menu, {"next_step_id": "circuit_1"})
    result = await options_step(hass, result, no_zones)
    # W32: a room marked underfloor beside the others on the only circuit asks, first, the
    # floor's own water (layout 1); it may stay unanswered, and the same answer goes on.
    assert result["step_id"] == "circuit"
    assert "floor_choice" in {str(marker) for marker in result["data_schema"].schema}
    result = await options_step(hass, result, no_zones)
    assert result["step_id"] == "confirm_blocking"
    assert result["description_placeholders"]["more"] == "0"
    assert result["description_placeholders"]["first"].startswith(
        "Underfloor heating that gets the boiler's water unmixed"
    )
    assert "(1)" in result["description_placeholders"]["first"]  # the circuit, by its number
    hass.config_entries.options.async_abort(result["flow_id"])  # the window closed: nothing kept
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "circuit_1"})
    # I8 (F6), W32 step 10: a circuit the boiler mixes (CH2) is not set through the gateway.
    result = await options_step(hass, result, {"control": "through_boiler"})
    assert result["step_id"] == "confirm_blocking"
    assert result["description_placeholders"]["first"].startswith(
        "Through an OpenTherm Gateway the plugin cannot set the water of a circuit the boiler mixes"
    )
    assert "(1)" in result["description_placeholders"]["first"]
    options = {k: v for k, v in controlled_options(entities).items() if k != "control"}
    hass.config_entries.async_update_entry(entry, options=options)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "circuit_1"})
    result = await options_step(hass, result, no_zones)
    result = await options_step(hass, result, no_zones)  # W32: the floor's water, asked first
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_the_confirmation_text_is_the_blockers_own(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The blocker's text as the control switch gives it, in Home Assistant's language, without
    its sentence naming the other reasons (the form counts them); a blocker without a text shows
    its key. W32: a text that names the circuits it concerns names them, as the user knows them
    — here by the options of the entry the flow edits."""
    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerOptionsFlow

    options = controlled_options(entities)
    options["circuits"] = [
        {
            "id": "main",
            "name": "Ground floor",
            "control": "unmixed_shared",
            "unmixed_underfloor": "yes",
            "underfloor": [entities["living"]],
        }
    ]
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    flow = SmartBoilerOptionsFlow()
    flow.hass = hass
    flow.handler = entry.entry_id
    text = await flow._async_blocker_text("underfloor_without_max_flow")
    assert text == (
        "Underfloor heating that gets the boiler's water unmixed needs its highest water "
        "temperature (Ground floor): enter it in the circuit's settings."
    )
    assert await flow._async_blocker_text("not_a_blocker") == "not_a_blocker"
    assert await flow._async_blocker_text("no_zones") == "no_zones"  # gone with I12.11
    hass.config.language = "pl"
    text = await flow._async_blocker_text("underfloor_without_max_flow")
    assert text == PL_UNDERFLOOR


PL_UNDERFLOOR = (
    "Podłogówka, która dostaje wodę z kotła bez mieszania, potrzebuje swojej najwyższej "
    "temperatury wody (Ground floor): wpisz ją w ustawieniach obiegu."
)
RELOAD_SENTENCE = {
    "en": (
        "Where control heats through a setpoint that lapses by itself within a minute (an "
        "OpenTherm Gateway, EMS-ESP, or an entity declared so) and the save keeps control on the "
        "same connection, control keeps the boiler through the save; otherwise, while control "
        "holds the boiler, it is handed back and taken again (a relay goes to its rest state and "
        "back)."
    ),
    "pl": (
        "Gdy sterowanie grzeje przez nastawę, która sama wygasa w ciągu minuty (OpenTherm "
        "Gateway, EMS-ESP albo encja tak opisana), a zapis zostawia sterowanie włączone na tym "
        "samym połączeniu, sterowanie trzyma kocioł przez zapis, bez oddania; w pozostałych "
        "przypadkach, gdy "
        "sterowanie trzyma kocioł, zostaje on oddany i przejęty ponownie (przekaźnik przechodzi "
        "w stan spoczynkowy i z powrotem)."
    ),
}
# The two halves of that sentence: where a save keeps control, and where it still hands back.
RELOAD_KEEPS = {
    "en": "Where control heats through a setpoint that lapses by itself",
    "pl": "Gdy sterowanie grzeje przez nastawę, która sama wygasa",
}
RELOAD_HANDS_BACK = {
    "en": "otherwise, while control holds the boiler, it is handed back and taken again",
    "pl": "w pozostałych przypadkach, gdy sterowanie trzyma kocioł, zostaje on oddany i przejęty "
    "ponownie",
}
# The rule before I23.5, every save hands back: no longer said anywhere in the menu.
RELOAD_OLD_SENTENCE = {
    "en": "Saving reloads the integration: while control holds the boiler",
    "pl": "Zapisanie przeładowuje integrację: gdy sterowanie trzyma kocioł",
}


@pytest.mark.parametrize("language", ["en", "pl"])
def test_every_options_section_says_where_saving_keeps_control(language: str) -> None:
    """P-67 (review question 10, provisional, K4), as I23.5.5 changes it: a save reloads the
    integration and hands the boiler back while control holds it, except where control heats
    through a setpoint that lapses by itself and the save keeps the connection (the carry). I7:
    one save, at "Save and finish" — the menu says so, with both cases in one sentence, pinned
    word for word; no section repeats either half; the old sentence (every save hands back) is
    gone; the level step says its own case (a reload only with the defaults restored), the
    confirmation step what its save does."""
    import json
    from pathlib import Path

    from custom_components.vtherm_smart_boiler import config_flow as flow

    path = Path(flow.__file__).parent / "translations" / f"{language}.json"
    steps = json.loads(path.read_text(encoding="utf-8"))["options"]["step"]
    sentence = RELOAD_SENTENCE[language]
    assert sentence.startswith(RELOAD_KEEPS[language])
    assert RELOAD_HANDS_BACK[language] in sentence
    init_text = steps["init"]["description"]
    assert sentence in init_text
    assert RELOAD_OLD_SENTENCE[language] not in init_text
    for step_id, texts in steps.items():
        if step_id in ("init", "level", "confirm_blocking"):
            continue
        assert RELOAD_KEEPS[language] not in texts["description"], step_id
        assert RELOAD_HANDS_BACK[language] not in texts["description"], step_id
        assert RELOAD_OLD_SENTENCE[language] not in texts["description"], step_id
    assert "save_anyway" in steps["confirm_blocking"]["data"]


async def test_a_zone_built_on_the_boilers_thermostat_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """X5.19: a VT zone whose entry lists the gateway's own thermostat climate — registered by
    ``opentherm_gw``, or on the same device as a mapped boiler signal (the firmware's MQTT
    climate) — would ask for heat whenever the flame burns: refused, named. Negative: a zone
    whose VT entry cannot be read, or that lists no such climate, is accepted."""
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    gateway = registry.async_get_or_create(
        "climate", "opentherm_gw", "gw-thermostat", suggested_object_id="gateway_thermostat"
    ).entity_id
    mqtt = hass.config_entries.async_entries("mqtt")[0]
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mqtt.entry_id, identifiers={("mqtt", "otgw-boiler")}
    )
    flame = registry.async_get_or_create(
        "binary_sensor", "mqtt", "otgw-flame", suggested_object_id="otgw_flame", device_id=device.id
    ).entity_id
    hass.states.async_set(flame, "off")
    firmware = registry.async_get_or_create(
        "climate", "mqtt", "otgw-thermostat", suggested_object_id="otgw", device_id=device.id
    ).entity_id

    def on(zone: str, *underlying: str) -> None:
        built_on(hass, zone, *underlying)

    on(entities["living"], "switch.living_valve", gateway)
    # I8 (F4), I12.11: with several circuits the rooms are picked in each circuit's form (the
    # only circuit takes every room: control's own blocker judges them at every step).
    options = _rich_options(entities) | {"signals": {"flame": flame, "flow": entities["flow"]}}
    options["zones"] = []
    entry_id = await _entry(hass, options)
    result = await open_circuit(hass, entry_id)
    both = {"control": "unmixed_shared", "zones": [entities["living"], entities["bedroom"]]}
    result = await options_step(hass, result, both)
    assert result["errors"] == {"zones": "zone_on_boiler_thermostat"}
    assert result["description_placeholders"]["zone"] == "fake living"
    on(entities["living"], firmware)  # the firmware's climate, on the flame's device
    result = await options_step(hass, result, both | {"zones": [entities["living"]]})
    assert result["errors"] == {"zones": "zone_on_boiler_thermostat"}
    on(entities["living"], "switch.living_valve")
    result = await options_step(hass, result, both)
    assert not result.get("errors")  # on no boiler's thermostat now: accepted


async def test_there_is_no_zones_form(hass: HomeAssistant, entities: dict[str, str]) -> None:
    """I12.11: the rooms are VT's — no "VT zones" form nor menu item, whatever the circuits list;
    "valves close when off" went with the plugin's frost protection (I12.10)."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    for gone in ("zones_schema", "apply_zones", "watched_zones", "CLOSES_WHEN_OFF"):
        assert not hasattr(flow, gone), gone
    entry_id = await _entry(hass, _rich_options(entities) | {"level": "advanced"})
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "zones" not in menu["menu_options"]
    assert not hasattr(flow.SmartBoilerOptionsFlow, "async_step_zones")
    assert "zones" not in flow.SmartBoilerConfigFlow.SECTIONS


def test_the_form_helpers_read_missing_parts_as_nothing() -> None:
    """Negatives for the helpers: a zone naming no circuit takes the one there is (P-64);
    "restore defaults" without stored periods leaves no monitor section (P-65); options that
    cannot be read, or hold no control section, give no blockers to confirm (Open after
    R6 #3)."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    # I12.11: a second circuit added — the first keeps the rooms it took, but those the new one
    # takes; of its emitter lists, those it keeps.
    first = {
        "id": "main",
        "zones": ["c.stale"],
        "devices": {"c.stale": ["s.x"]},
        "underfloor": ["c.a", "c.b"],
        "convectors": ["c.b"],
    }
    kept = flow._first_takes_the_rest(first, {"id": "floor", "zones": ["c.b"]}, ["c.a", "c.d"])
    assert kept == {"id": "main", "zones": ["c.a", "c.d"], "underfloor": ["c.a"]}
    assert flow.control_of({"circuits": "unreadable"}) is None
    options: dict[str, Any] = {"monitor": {"flue_gas_warning": 70.0}}
    flow.restore_advanced_defaults(options)
    assert "monitor" not in options
    options = {}
    flow.restore_advanced_defaults(options)
    assert options == {}
    assert flow.options_blockers({"signals": "unreadable"}) is None
    assert flow.options_blockers({"signals": {"flame": "b.f", "flow": "s.f"}}) is None
    assert flow.boiler_side_entities({"signals": "unreadable", "control": None}) == []
    assert not flow.off_too_close_in({"control": {"write_path": "entity", "off_setpoint": "x"}})
    assert not flow.off_too_close_in({"control": None})


async def test_an_entity_is_checked_as_its_selector_filters_it(hass: HomeAssistant) -> None:
    """P-79's one helper: the domain from the entity ID, the integration from the registry, the
    device class only once the entity has reported. Negative: no entity ID at all."""
    from homeassistant.helpers import entity_registry as er

    from custom_components.vtherm_smart_boiler.config_flow import entity_suitable

    registry = er.async_get(hass)
    vt = registry.async_get_or_create("climate", "versatile_thermostat", "room").entity_id
    other = registry.async_get_or_create("climate", "generic_thermostat", "hall").entity_id
    zone = {"domain": "climate", "integration": "versatile_thermostat"}
    assert entity_suitable(hass, vt, zone)
    assert not entity_suitable(hass, other, zone)
    assert not entity_suitable(hass, "climate.unregistered", zone)
    temperature = {"domain": "sensor", "device_class": "temperature"}
    assert entity_suitable(hass, "sensor.not_reported", temperature)
    hass.states.async_set("sensor.away", "unavailable")
    assert entity_suitable(hass, "sensor.away", temperature)  # has not reported a class yet
    hass.states.async_set("sensor.power", "5", {"device_class": "power"})
    assert not entity_suitable(hass, "sensor.power", temperature)
    assert entity_suitable(hass, "sensor.power", [temperature, {"domain": "sensor"}])
    for bad in (None, 7, "", "no_domain"):
        assert not entity_suitable(hass, bad, {"domain": "sensor"})


async def test_a_problem_in_the_setup_shows_on_its_panel(hass: HomeAssistant) -> None:
    """I15.4: the setup has every panel a problem shows on — a flue-gas limit on "Faults and
    safety"."""
    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow

    flow = SmartBoilerConfigFlow()
    flow.hass = hass
    flow.context = {"source": SOURCE_USER}
    result = await flow._back_to_problem("invalid_monitor", "flue_gas_warning")
    assert result["step_id"] == "faults"
    assert result["errors"] == {"base": "invalid_monitor"}


async def test_a_circuits_flow_sensor_is_checked_on_the_server(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-79 on the circuit step: a mixed circuit's flow sensor must be a temperature."""
    entry_id = await create_entry(hass, entities, "advanced")
    result = await open_circuit(hass, entry_id)
    answer = {"control": "separate", "add_another": False}
    result = await options_step(hass, result, answer)  # the type reveals the sensor (I8, A2)
    assert "flow_entity" in result["data_schema"].schema
    result = await options_step(hass, result, answer | {"flow_entity": "sensor.humidity"})
    assert result["errors"] == {"flow_entity": "entity_not_suitable"}
    result = await options_step(hass, result, answer | {"flow_entity": entities["return"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY


# --- X6: what is wired to the gateway's thermostat terminals (decision 1) ------------------------


@pytest.mark.parametrize("connection", ["opentherm_gw", "otgw_mqtt", "other_entity"])
async def test_the_thermostat_kind_is_asked_for_a_gateway(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    """Decision 1, in the "Boiler interface" item (I8, decision D2), I14.5 (N3): what is wired
    to the gateway's thermostat terminals is asked beside the topology at once, and only where a
    thermostat is on them — stand-alone needs no answer, and is stored with nothing on the
    terminals. With a thermostat no answer is a form error; stand-alone with a thermostat named
    is refused as a contradiction. An on/off contact and "I don't know" are taken: control is
    then blocked, the monitor runs."""
    loaded_gateway(hass, "gw")  # the one gateway: taken without asking
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    await answer_panels(hass, entry_id, connection)
    topics = {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"} if connection == "otgw_mqtt" else {}
    result = await open_interface(hass, entry_id)
    shown = [str(key) for key in result["data_schema"].schema]
    assert shown.index("thermostat_kind") == shown.index("topology") + 1  # at once, beside it
    offered = result["data_schema"].schema
    kind_field = next(v for k, v in offered.items() if str(k) == "thermostat_kind")
    assert "none" not in kind_field.config["options"]
    for answer, error in (
        (
            {"topology": "gateway_with_thermostat"},
            {"thermostat_kind": "thermostat_kind_missing"},
        ),
        (
            {"topology": "gateway_standalone", "thermostat_kind": "opentherm"},
            {"thermostat_kind": "thermostat_kind_contradicts_topology"},
        ),
    ):
        result = await open_interface(hass, entry_id)
        configure = hass.config_entries.options.async_configure
        result = await configure(result["flow_id"], topics | answer)
        if not result.get("errors"):  # a thermostat's own setpoint revealed: shown again
            result = await configure(result["flow_id"], topics | answer)
        assert result["errors"] == error, answer
        hass.config_entries.options.async_abort(result["flow_id"])
    for answer, kind in (
        ({"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}, "opentherm"),
        ({"topology": "gateway_standalone"}, "none"),
        ({"topology": "gateway_with_thermostat", "thermostat_kind": "on_off"}, "on_off"),
        ({"topology": "gateway_with_thermostat", "thermostat_kind": "unknown"}, "unknown"),
    ):
        result = await open_interface(hass, entry_id)
        shown = {str(key) for key in result["data_schema"].schema}
        # From stand-alone the terminals' question is hidden: the topology reveals it.
        result = await options_step(
            hass, result, {k: v for k, v in (topics | answer).items() if k in shown}
        )
        if result.get("step_id") == "interface":  # revealed fields: shown again
            result = await options_step(hass, result, topics | answer)
        assert result["type"] is FlowResultType.CREATE_ENTRY, answer
        await hass.async_block_till_done()
        stored = hass.config_entries.async_get_entry(entry_id).options["control"]
        assert stored["thermostat_kind"] == kind


@pytest.mark.usefixtures("gateway")
async def test_the_thermostat_kind_is_stored_with_a_gateway_and_offered_again(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The answer is stored in the control section and offered again as it was, in the "Boiler
    interface" item (I8, decision D2); one this version cannot read is not offered (it must be
    answered again)."""
    from custom_components.vtherm_smart_boiler.config_flow import interface_schema

    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    first = {
        "write_path": "opentherm_gw",
        "topology": "gateway_with_thermostat",
        "thermostat_kind": "opentherm",
        "confirmed_entity": "sensor.gw_control_setpoint",
    }
    result = await options_step(hass, result, first)
    result = await options_step(hass, result, CURVE_ANSWERS)
    assert result["step_id"] == "control_alarms"  # Y1: offered with a thermostat, at both levels
    result = await options_step(hass, result, {"write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["control"]["thermostat_kind"] == "opentherm"
    result = await open_interface(hass, entry_id)
    assert form_default(result, "thermostat_kind") == "opentherm"
    garbled = {**entry.options, "control": {**entry.options["control"], "thermostat_kind": "new"}}
    marker = next(
        m for m in interface_schema(garbled, None, ["gw"]).schema if str(m) == "thermostat_kind"
    )
    assert not (marker.description or {}).get("suggested_value")


@pytest.mark.parametrize(
    ("topology", "kept"),
    [
        ("gateway_with_thermostat", True),
        ("gateway_standalone", True),
        ("virtual", False),
        ("monitor_mode", False),
        (None, False),  # left empty: no topology, no terminals
        ("a topology this version does not know", False),
    ],
)
def test_a_topology_without_thermostat_terminals_drops_the_kind(
    topology: str | None, kept: bool
) -> None:
    """The virtual topology (and X8's relay path) has no thermostat terminals: an answer left
    from a gateway topology is dropped when the "Boiler interface" item is saved (I8, D2)."""
    from custom_components.vtherm_smart_boiler.config_flow import apply_interface

    options: dict[str, Any] = {
        "boiler": {"connection": "other_entity", "control_mode": "full"},
        "control": {
            "write_path": "entity",
            "topology": "gateway_standalone",
            "thermostat_kind": "none",
        },
    }
    answer = {"thermostat_kind": "none"} | ({"topology": topology} if topology else {})
    apply_interface(options, answer, [])
    assert ("thermostat_kind" in options["control"]) is kept


# --- X8: the relay path ------------------------------------------------------------------------

RELAY = "switch.boiler_relay"
RELAY_ANSWERS = {
    "relay_entity": RELAY,
    "relay_is_separate_contact": True,
    "relay_reports_state": "yes",
    "relay_power_on_state": "off",
    "relay_off_timer": "none",
    "relay_rest_state": "off",
    "own_room_controller": False,
}


async def to_relay_step(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    hass.states.async_set(RELAY, "off")
    result = await open_control(hass, entry_id)
    return await options_step(hass, result, {"write_path": "relay"})


def path_options(result: dict[str, Any]) -> list[str]:
    for marker, validator in result["data_schema"].schema.items():
        if str(marker) == "write_path":
            return list(validator.config["options"])
    raise AssertionError("no write path in the form")


@pytest.mark.parametrize(
    ("boiler_class", "offered"),
    [
        ("on_off", ["none", "relay"]),
        ("flow_setpoint", ["none", "entity", "opentherm_gw", "otgw_mqtt"]),
        ("curve_only", ["none"]),
        ("read_only", ["none"]),
    ],
)
async def test_the_relay_path_is_offered_only_for_on_off_boilers(
    hass: HomeAssistant, entities: dict[str, str], boiler_class: str, offered: list[str]
) -> None:
    """R1: the path select offers what the boiler class suits; a path it does not suit is
    refused on submit."""
    entry_id = await create_entry(hass, entities, "simple", ("living",), boiler_class)
    result = await open_control(hass, entry_id)
    assert path_options(result) == offered
    wrong = "entity" if boiler_class == "on_off" else "relay"
    with pytest.raises(InvalidData):  # the select does not offer it
        await options_step(hass, result, {"write_path": wrong})


async def test_a_path_the_class_does_not_suit_is_refused_by_the_first_step() -> None:
    from custom_components.vtherm_smart_boiler.config_flow import control_error

    on_off = {"boiler": {"class": "on_off"}}
    assert control_error({"write_path": "entity"}, on_off) == {
        "write_path": "path_not_for_boiler_class"
    }
    assert control_error({"write_path": "relay"}, on_off) == {}  # no read-back or topology
    flow = {"boiler": {"class": "flow_setpoint"}}
    assert control_error({"write_path": "relay"}, flow) == {
        "write_path": "path_not_for_boiler_class"
    }


async def test_the_relay_step_asks_the_relays_own_settings(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R3: the relay's own settings, each with its cautious default — its state report,
    after a power cut and timer "I don't know", the rest state "off" — and the separate-contact
    tick, off by default and never pre-filled (answer G). The relay path needs no read-back,
    topology or thermostat kind; the answers go to the options as given."""
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    assert result["step_id"] == "control_relay"
    assert form_default(result, "relay_is_separate_contact") is False
    assert form_default(result, "relay_reports_state") == "unknown"
    assert form_default(result, "relay_power_on_state") == "unknown"
    assert form_default(result, "relay_off_timer") == "unknown"
    assert form_default(result, "relay_rest_state") == "off"
    assert form_default(result, "own_room_controller") is False
    assert form_default(result, "relay_repeat_s") is None
    assert "boiler_heats_above_w" not in result["data_schema"].schema  # advanced only
    result = await options_step(hass, result, RELAY_ANSWERS)
    assert result["step_id"] == "control_behaviour"
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control == {"write_path": "relay", "vt_boiler_helper": VT_HELPER} | RELAY_ANSWERS
    config = EntryConfig.from_options(hass.config_entries.async_get_entry(entry_id).options)
    assert config.control.relay.separate_contact


async def test_a_new_relay_asks_the_separate_contact_tick_again(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """PB-45: the separate-contact declaration was about one entity; when the relay changes,
    the step asks for the tick again before it saves, so the declaration does not carry over."""
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS)
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    hass.states.async_set("switch.other_relay", "off")
    other = RELAY_ANSWERS | {"relay_entity": "switch.other_relay"}
    result = await to_relay_step(hass, entry_id)
    assert form_default(result, "relay_is_separate_contact") is True  # the same relay's tick
    result = await options_step(hass, result, other)
    assert result["errors"] == {"relay_is_separate_contact": "relay_contact_confirm_again"}
    result = await options_step(hass, result, other)  # confirmed for the new relay
    assert result["step_id"] == "control_behaviour"
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["relay_entity"] == "switch.other_relay"
    assert control["relay_is_separate_contact"] is True
    # Unticked for a new relay: saved as given, no second question (control will not start).
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS | {"relay_is_separate_contact": False})
    assert result["step_id"] == "control_behaviour"
    # The same relay, ticked again: no question.
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, other)
    assert result["step_id"] == "control_behaviour"


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_relay_path_asks_the_helper(
    hass: HomeAssistant, entities: dict[str, str], level: str
) -> None:
    """I12 on the relay path: its behaviour step asks VT's central boiler's helper alone, at the
    simple level and the advanced one (I12.9: no learning pauses; I12.10: no frost
    protection)."""
    entry_id = await create_entry(hass, entities, level, ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS)
    assert result["step_id"] == "control_behaviour"
    fields = {str(marker) for marker in result["data_schema"].schema}
    # I14.12: VT's two thresholds beside it, for the Boiler page.
    assert fields == {"vt_boiler_helper", "vt_device_threshold_entity", "vt_power_threshold_entity"}
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["type"] is FlowResultType.CREATE_ENTRY  # no alarm step for relays (Y1)


async def test_the_relay_path_offers_no_return_by_itself(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 6: the return by itself after another controller is not offered for relays; nor
    a reaction to an ignored write (decision 7: never on the relay path) — nor any other, after
    the allow-list (Y1): the relay path has no alarm step at all, and a reaction stored earlier
    only informs."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    entry_id = await create_entry(hass, entities, "advanced", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS)
    result = await options_step(
        hass,
        result,
        {"vt_boiler_helper": VT_HELPER},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    options = {
        "level": "advanced",
        "control": {"write_path": "relay", "alarm_reactions": {"write_ignored": "hand_back"}},
    }
    assert flow.control_alarms_schema(options).schema == {}
    assert not flow.alarm_step_offered(options)


@pytest.mark.parametrize("rest", ["off", "on"])
async def test_the_relay_path_offers_the_own_room_controller_tick(
    hass: HomeAssistant, entities: dict[str, str], rest: str
) -> None:
    """Answer M: the tick is on the relay step; saved with the rest state "off" it is kept, and
    does not count as a working thermostat."""
    from custom_components.vtherm_smart_boiler.control_config import working_thermostat

    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    assert "own_room_controller" in {str(m) for m in result["data_schema"].schema}
    answers = RELAY_ANSWERS | {"own_room_controller": True, "relay_rest_state": rest}
    result = await options_step(hass, result, answers)
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    options = hass.config_entries.async_get_entry(entry_id).options
    assert options["control"]["own_room_controller"] is True
    assert working_thermostat(EntryConfig.from_options(options).control) is (rest == "on")


@pytest.mark.parametrize(
    ("answers", "level", "power", "revealed"),
    [
        ({}, "simple", False, {"relay_repeat_s"}),  # "I don't know": blind repeats
        ({"relay_reports_state": "yes", "relay_off_timer": "none"}, "simple", False, set()),
        ({"relay_reports_state": "yes", "relay_off_timer": "unknown"}, "simple", False,
         {"relay_repeat_s"}),
        ({"relay_reports_state": "yes", "relay_off_timer": "minutes"}, "simple", False,
         {"relay_repeat_s", "relay_off_timer_min"}),
        ({"relay_reports_state": "no", "relay_off_timer": "none"}, "simple", False,
         {"relay_repeat_s"}),
        ({"relay_reports_state": "yes", "relay_off_timer": "none"}, "advanced", False, set()),
        ({"relay_reports_state": "yes", "relay_off_timer": "none"}, "advanced", True,
         {"boiler_heats_above_w"}),
        ({"relay_reports_state": "yes", "relay_off_timer": "none"}, "simple", True, set()),
    ],
    ids=["unknown", "reports_no_timer", "timer_unknown", "timer_minutes", "no_reports",
         "advanced_without_power", "advanced_with_power", "simple_with_power"],
)  # fmt: skip
def test_the_relays_form_shows_what_its_answers_need(
    answers: dict[str, str], level: str, power: bool, revealed: set[str]
) -> None:
    """I8 (decision H1): the timer's length only with a declared timer; the repeat interval
    only where something is repeated — without state reports, or with a timer that may lapse;
    "boiler heats above" at the advanced level with the boiler's power mapped. The rest
    always."""
    from custom_components.vtherm_smart_boiler.config_flow import relay_form_fields

    signals = {"boiler_power": "sensor.power"} if power else {}
    options = {"level": level, "signals": signals, "control": {"write_path": "relay"}}
    always = {
        "relay_entity", "relay_is_separate_contact", "relay_reports_state",
        "relay_power_on_state", "relay_off_timer", "relay_rest_state", "own_room_controller",
    }  # fmt: skip
    assert relay_form_fields(options, answers) == always | revealed


async def test_a_declared_timer_needs_its_length(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    assert "relay_off_timer_min" not in {str(m) for m in result["data_schema"].schema}
    result = await options_step(hass, result, RELAY_ANSWERS | {"relay_off_timer": "minutes"})
    # I8 (decision H1): a declared timer reveals its length — shown first, then required.
    assert "relay_off_timer_min" in {str(m) for m in result["data_schema"].schema}
    result = await options_step(hass, result, RELAY_ANSWERS | {"relay_off_timer": "minutes"})
    assert result["errors"] == {"relay_off_timer_min": "relay_off_timer_min_missing"}
    answers = RELAY_ANSWERS | {"relay_off_timer": "minutes", "relay_off_timer_min": 15}
    result = await options_step(hass, result, answers)
    assert result["step_id"] == "control_behaviour"


@pytest.mark.parametrize("length", [5, 9, 9.5, 1])
async def test_a_declared_timer_shorter_than_ten_minutes_is_refused(
    hass: HomeAssistant, entities: dict[str, str], length: float
) -> None:
    """K4.2 (decided by the user 2026-10-03): the shortest switch-off timer the plugin takes for
    the relay's own is 10 min — a shorter one would start the boiler again at every lapse. The
    form refuses a declared length below it with its own translated error, and takes 10."""
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    answers = RELAY_ANSWERS | {"relay_off_timer": "minutes", "relay_off_timer_min": length}
    result = await options_step(hass, result, answers)
    assert result["step_id"] == "control_relay"
    assert result["errors"] == {"relay_off_timer_min": "relay_off_timer_min_short"}
    result = await options_step(hass, result, answers | {"relay_off_timer_min": 10})
    assert result["step_id"] == "control_behaviour"


async def test_a_relay_used_by_a_vt_zone_or_the_gateway_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R2: a switch a VT thermostat drives for a room, an entity of the boiler's gateway
    integration or of VT, a boiler thermostat entity without both heat and off, and one the
    options already use in another role."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    built_on(hass, entities["bedroom"], "switch.room_heater")
    hass.states.async_set("switch.room_heater", "off")
    gateway = registry.async_get_or_create("switch", "opentherm_gw", "gw-ch-override").entity_id
    hass.states.async_set(gateway, "off")
    hass.states.async_set("climate.boiler", "heat", {"hvac_modes": ["heat", "auto"]})
    cases = [
        ("switch.room_heater", "relay_used_by_zone"),
        (gateway, "relay_of_boiler_interface"),
        ("climate.boiler", "relay_climate_modes"),
    ]
    for relay, error in cases:
        result = await to_relay_step(hass, entry_id)
        result = await options_step(hass, result, RELAY_ANSWERS | {"relay_entity": relay})
        assert result["errors"] == {"relay_entity": error}, relay
    hass.states.async_set("climate.boiler", "heat", {"hvac_modes": ["heat", "off"]})
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS | {"relay_entity": "climate.boiler"})
    assert result["step_id"] == "control_behaviour"


async def test_a_relay_in_another_role_is_refused(hass: HomeAssistant) -> None:
    from custom_components.vtherm_smart_boiler.config_flow import relay_entity_error

    options = {
        "signals": {"flame": "switch.stove"},
        "control": {"write_path": "relay", "relay_entity": "switch.stove"},
    }
    assert relay_entity_error(hass, options, "switch.stove") == "relay_in_another_role"
    assert relay_entity_error(hass, options, "switch.other") is None
    alone = {"control": {"write_path": "relay", "relay_entity": "switch.other"}}
    assert relay_entity_error(hass, alone, "switch.other") is None  # its own field
    assert relay_entity_error(hass, alone, None) == "entity_not_suitable"


@pytest.mark.parametrize("relay", ["input_boolean.boiler", "light.boiler"])
async def test_an_input_boolean_relay_is_refused(
    hass: HomeAssistant, entities: dict[str, str], relay: str
) -> None:
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    hass.states.async_set(relay, "off")
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS | {"relay_entity": relay})
    assert result["errors"] == {"relay_entity": "relay_domain_not_supported"}


async def test_the_relay_step_offers_no_moving_over_from_vts_central_boiler(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I12: VT's central boiler stays — it decides, switching the helper — so the relay step
    pre-fills nothing from it, and the own room controller's tick is offered there too."""
    from custom_components.vtherm_smart_boiler.config_flow import _offers_own_room_controller

    entry_id = await create_entry(hass, entities, "advanced", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    assert result["step_id"] == "control_relay"
    assert form_default(result, "relay_entity") is None
    assert not result.get("errors")
    assert _offers_own_room_controller({"write_path": "relay"})


async def test_the_signals_step_accepts_no_signals(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4: nothing is required on the signals step — a home with only a relay."""
    result = await start_setup(hass)
    result = await step(hass, result, {"name": "Relay only", "level": "simple"})
    assert result["step_id"] == "heating"
    assert all(type(marker).__name__ == "Optional" for marker in result["data_schema"].schema)
    result = await step(hass, result, {})
    assert result["step_id"] == "faults"


async def test_unmapping_the_flame_under_water_control_is_confirmed_first(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4: flame and flow are optional for the entry, but water-temperature control needs both:
    an edit that unmaps the flame asks first, naming the blocker."""
    from custom_components.vtherm_smart_boiler.config_flow import options_blockers

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=controlled_options(entities)
    )
    entry.add_to_hass(hass)
    assert options_blockers(entry.options) == []
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    result = await options_step(hass, result, {"flow": entities["flow"]})
    assert result["step_id"] == "confirm_blocking"
    assert result["description_placeholders"]["first"] == (
        "Water-temperature control needs the flame signal: pick it under “Heating”."
    )


async def test_the_relay_cannot_change_while_control_holds_it(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-12 for the relay: what the hand-back goes through — the relay and its rest state — does
    not change while control holds the relay; switch control off first."""
    hass.states.async_set(RELAY, "off")
    options = {
        "signals": {"flame": entities["flame"], "flow": entities["flow"]},
        "boiler": {"class": "on_off", "dhw": "none"},
        "zones": [{"entity_id": entities["living"]}],
        "control": {"write_path": "relay", "vt_boiler_helper": VT_HELPER} | RELAY_ANSWERS,
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await entry.runtime_data.control.async_set_enabled(True)
    assert entry.runtime_data.control.holding
    result = await to_relay_step(hass, entry.entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS | {"relay_rest_state": "on"})
    assert result["errors"] == {"base": "control_holds_boiler"}
    await entry.runtime_data.control.async_set_enabled(False)
    await hass.async_block_till_done()


# --- Y1: the fault signals, the "add water" threshold, the one reaction decision 7 offers -----


async def with_pressure(hass: HomeAssistant, entry_id: str, entities: dict[str, str]) -> None:
    """The pressure sensor mapped: "Faults and safety" asks the pressure limits with it (I7,
    I15.4)."""
    entry = hass.config_entries.async_get_entry(entry_id)
    signals = {**entry.options["signals"], "pressure": entities["pressure"]}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "signals": signals})
    await hass.async_block_till_done()


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_boiler_step_offers_add_water_and_not_the_old_low_pressure_limits(
    hass: HomeAssistant, entities: dict[str, str], level: str
) -> None:
    """The boiler step offers the optional "add water" threshold at both levels (I6: a fact from
    the boiler's manual), empty by default, within 0.1–2.0 bar, and no longer 0.2.1's two
    low-pressure limits; the monitor step no longer asks it. Stored in the monitor section."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    pressure = {"signals": {"pressure": entities["pressure"]}}
    fields = {str(marker) for marker in flow.panel_schema(pressure, flow.FAULTS).schema}
    assert "add_water_below" in fields
    assert not {"pressure_low_warning", "pressure_low_alarm"} & fields
    entry_id = await create_entry(hass, entities, level)
    await with_pressure(hass, entry_id, entities)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "faults"})
    assert form_default(result, "add_water_below") is None  # optional, no value offered
    mapped = {"pressure": entities["pressure"]}
    for bad in (0.05, 2.5):
        with pytest.raises(InvalidData):
            await options_step(hass, result, mapped | {"add_water_below": bad})
    result = await options_step(hass, result, mapped | {"add_water_below": 0.8})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    options = hass.config_entries.async_get_entry(entry_id).options
    assert options["monitor"]["add_water_below"] == 0.8
    assert EntryConfig.from_options(options).monitor.alarms.add_water_below == 0.8


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_boiler_step_offers_no_high_pressure_limits(
    hass: HomeAssistant, entities: dict[str, str], level: str
) -> None:
    """Decision 13 (SB-18): the high-pressure warning and alarm are optional and offered empty —
    no default fits every safety valve — in the boiler step at both levels (I6). Left empty,
    none is stored and there is no such alarm; one alone is kept; both must be in order — the
    step says so on the alarm — and are kept."""
    entry_id = await create_entry(hass, entities, level)
    await with_pressure(hass, entry_id, entities)
    for limits, expected in (
        ({}, None),
        ({"pressure_high_alarm": 2.0}, (None, 2.0)),
        ({"pressure_high_warning": 2.2, "pressure_high_alarm": 2.0}, "alarm_limits_out_of_order"),
        ({"pressure_high_warning": 2.0, "pressure_high_alarm": 2.0}, "alarm_limits_out_of_order"),
        ({"pressure_high_warning": 1.8, "pressure_high_alarm": 2.0}, (1.8, 2.0)),
    ):
        menu = await hass.config_entries.options.async_init(entry_id)
        result = await options_step(hass, menu, {"next_step_id": "faults"})
        if not limits:
            assert form_default(result, "pressure_high_warning") is None
            assert form_default(result, "pressure_high_alarm") is None
        result = await options_step(hass, result, {"pressure": entities["pressure"]} | limits)
        if isinstance(expected, str):
            assert (result["step_id"], result["errors"]) == (
                "faults",
                {"pressure_high_alarm": expected},
            )
            continue
        assert result["type"] is FlowResultType.CREATE_ENTRY, limits
        await hass.async_block_till_done()
        options = hass.config_entries.async_get_entry(entry_id).options
        band = EntryConfig.from_options(options).monitor.alarms.pressure_high
        assert (None if band is None else (band.warning, band.alarm)) == expected


async def test_the_pressure_limits_stay_as_facts_about_the_boiler(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I6: the pressure limits are facts about the boiler, asked with the pressure — in "Faults
    and safety" since I15.4; at the simple level they are no hidden advanced setting, and
    "restore defaults" keeps them, as it keeps the other facts; emptied there, they go."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    limits = {"add_water_below": 0.8, "pressure_high_warning": 2.5, "pressure_high_alarm": 2.8}
    mapped = {"pressure": entities["pressure"]}
    entry_id = await create_entry(hass, entities, "advanced")
    await with_pressure(hass, entry_id, entities)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "faults"})
    await options_step(hass, result, mapped | limits)
    await hass.async_block_till_done()
    assert (
        limits.items() <= hass.config_entries.async_get_entry(entry_id).options["monitor"].items()
    )
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    await options_step(hass, result, {"level": "simple", "restore_defaults": True})
    await hass.async_block_till_done()
    options = dict(hass.config_entries.async_get_entry(entry_id).options)
    assert limits.items() <= options["monitor"].items()
    # The pressure limits are not advanced (I6).
    simple = {"level": "simple", "monitor": limits}
    assert not flow.has_hidden_advanced(simple)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "faults"})
    await options_step(hass, result, mapped)
    await hass.async_block_till_done()
    monitor = hass.config_entries.async_get_entry(entry_id).options.get("monitor", {})
    assert not set(limits) & set(monitor)


@pytest.mark.parametrize(
    ("code", "subject", "step"),
    [
        ("alarm_limits_out_of_order", "pressure_high", "faults"),
        ("invalid_monitor", "add_water_below", "faults"),
        ("invalid_monitor", "pressure_high_alarm", "faults"),
        ("alarm_limits_out_of_order", "flue_gas", "faults"),
        ("invalid_monitor", "flue_gas_warning", "faults"),
    ],
)
def test_a_pressure_problem_is_fixed_in_the_faults_panel(
    code: str, subject: str, step: str
) -> None:
    """I6, I15.4: a stored limit the save refuses (a hand edit) is shown on "Faults and safety",
    which asks every limit of the monitor's — the pressure's and the flue gas's."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    assert flow.problem_step(code, subject) == step


def _form_optional(result: dict[str, Any], key: str) -> bool:
    return any(str(marker) == key for marker in result["data_schema"].schema)


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_signals_step_offers_the_boiler_fault_signals(
    hass: HomeAssistant, entities: dict[str, str], level: str
) -> None:
    """Boiler protection's optional signals: the low-water-pressure fault and the fault
    indication at every level, the lockout at the advanced one — binary sensors only; one
    entity for two of them is refused."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    assert flow.SIGNAL_FIELDS["low_pressure_fault"] == ({"domain": "binary_sensor"}, True)
    assert flow.SIGNAL_FIELDS["boiler_lockout"] == ({"domain": "binary_sensor"}, False)
    assert flow.SIGNAL_FIELDS["fault_indication"] == ({"domain": "binary_sensor"}, True)
    keys = list(flow.SIGNAL_FIELDS)
    assert keys.index("low_pressure_fault") < keys.index("boiler_lockout")
    hass.states.async_set("binary_sensor.boiler_low_water", "off")
    hass.states.async_set("binary_sensor.boiler_lockout", "off")
    hass.states.async_set("sensor.not_a_fault", "1")
    entry_id = await create_entry(hass, entities, level)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "faults"})  # I15.4
    assert _form_optional(result, "low_pressure_fault")
    assert _form_optional(result, "fault_indication")
    assert _form_optional(result, "boiler_lockout") is (level == "advanced")
    base: dict[str, Any] = {}
    result = await options_step(hass, result, base | {"low_pressure_fault": "sensor.not_a_fault"})
    assert result["errors"] == {"low_pressure_fault": "entity_not_suitable"}
    if level == "advanced":
        both = {
            "low_pressure_fault": "binary_sensor.boiler_low_water",
            "boiler_lockout": "binary_sensor.boiler_low_water",
        }
        result = await options_step(hass, result, base | both)
        assert result["errors"] == {"boiler_lockout": "entity_for_two_signals"}
    answer = base | {"low_pressure_fault": "binary_sensor.boiler_low_water"}
    if level == "advanced":
        answer["boiler_lockout"] = "binary_sensor.boiler_lockout"
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    signals = hass.config_entries.async_get_entry(entry_id).options["signals"]
    assert signals["low_pressure_fault"] == "binary_sensor.boiler_low_water"


def test_stored_fault_signals_on_one_entity_block_control() -> None:
    """In stored options one entity for both fault signals keeps the first; the later is
    dropped, named, and control gets its blocker (X5's rule)."""
    from custom_components.vtherm_smart_boiler.control_config import config_blockers

    options = {
        "signals": {
            "flame": "binary_sensor.flame",
            "flow": "sensor.flow",
            "low_pressure_fault": "binary_sensor.fault",
            "boiler_lockout": "binary_sensor.fault",
        },
        "zones": [{"entity_id": "climate.living"}],
        "boiler": {"class": "flow_setpoint"},
        "circuits": [{"id": "main", "unmixed_underfloor": "no"}],  # I14.1
        "control": {
            "write_path": "opentherm_gw",
            "gateway_id": "gw",
            "confirmed_entity": "sensor.gw_control_setpoint",
            "topology": "gateway_standalone",
            "thermostat_kind": "none",
            "curve": {"slope": 1.0},
            "vt_boiler_helper": VT_HELPER,  # I12
        },
    }
    config = EntryConfig.from_options(options)
    assert config.signals[Signal.LOW_PRESSURE_FAULT] == "binary_sensor.fault"
    assert Signal.BOILER_LOCKOUT not in config.signals
    assert config.shared_signals == {Signal.BOILER_LOCKOUT: Signal.LOW_PRESSURE_FAULT}
    found = config_blockers(config.control, config.installation, config.shared_signals)
    assert found == ["entity_for_two_signals"]


@pytest.mark.parametrize(
    ("control", "offered"),
    [
        ({"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}, True),
        ({"topology": "gateway_standalone", "thermostat_kind": "none"}, False),
    ],
    ids=["thermostat", "stand_alone"],
)
@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_reaction_is_offered_only_where_allowed_at_both_levels(
    hass: HomeAssistant,
    entities: dict[str, str],
    level: str,
    control: dict[str, str],
    offered: bool,
) -> None:
    """Decision 7: the reaction to an ignored write — the one left to choose — is offered where
    a thermostat takes over, at both levels (a reaction stored earlier is never hidden); stand-
    alone it is not. W32 (R1): the return by itself is gone, so where the reaction is not offered
    the alarm step is not offered at either level — the flow saves."""
    loaded_gateway(hass, "living_room_gw")
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, level, ("living",))
    result = await open_control(hass, entry_id)
    answer = {"write_path": "opentherm_gw", "confirmed_entity": "sensor.gw_control_setpoint"}
    result = await options_step(hass, result, answer | control)
    result = await options_step(hass, result, {"gateway_id": "living_room_gw"})
    curve = CURVE_ANSWERS if level == "simple" else ADVANCED_CURVE
    result = await options_step(hass, result, curve)
    if level == "advanced":
        result = await options_step(hass, result, {"off_setpoint": 10})
    if not offered:
        assert result["type"] is FlowResultType.CREATE_ENTRY  # nothing to ask, at either level
        return
    assert result["step_id"] == "control_alarms"
    fields = {str(marker) for marker in result["data_schema"].schema}
    assert fields == {"write_ignored"}  # nothing else, the return by itself least of all


async def test_restoring_defaults_resets_the_reaction(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """ "Restore defaults" on the way to the simple level resets the ignored write's reaction
    to information; afterwards the simple level shows it again, at its default."""
    loaded_gateway(hass, "living_room_gw")
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await open_control(hass, entry_id)
    answer = {
        "write_path": "opentherm_gw",
        "confirmed_entity": "sensor.gw_control_setpoint",
        "topology": "gateway_with_thermostat",
        "thermostat_kind": "opentherm",
    }
    result = await options_step(hass, result, answer)
    result = await options_step(hass, result, {"gateway_id": "living_room_gw"})
    result = await options_step(hass, result, ADVANCED_CURVE)
    result = await options_step(hass, result, {"off_setpoint": 10})
    result = await options_step(hass, result, {"write_ignored": "hand_back"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["alarm_reactions"] == {"write_ignored": "hand_back"}
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "level" in menu["menu_options"]  # shown at both levels: nothing hidden
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {"level": "simple", "restore_defaults": True})
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert "alarm_reactions" not in control
    result = await open_control(hass, entry_id)
    result = await options_step(hass, result, answer)
    result = await options_step(hass, result, {"gateway_id": "living_room_gw"})
    result = await options_step(hass, result, CURVE_ANSWERS)
    assert result["step_id"] == "control_alarms"
    assert form_default(result, "write_ignored") == "info"


def test_a_reaction_stored_at_the_simple_level_is_not_hidden() -> None:
    """The finding of the checks: a hand-back reaction stored earlier stayed active at the
    simple level, hidden. Now the one reaction left is shown at the simple level, and any other
    stored one only informs — the menu does not count it as a hidden setting."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    options = {
        "level": "simple",
        "control": {
            "write_path": "opentherm_gw",
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "alarm_reactions": {"write_ignored": "hand_back", "pressure_low": "hand_back"},
        },
    }
    assert "write_ignored" in {str(m) for m in flow.control_alarms_schema(options).schema}
    print("DEBUG", options)
    assert not flow.has_hidden_advanced(options)


def test_the_relays_power_threshold_is_a_hidden_setting_kept_by_restore_defaults() -> None:
    """PB-71: the power above which the boiler counts as heating (advanced) stays active at the
    simple level, so the menu flags it as a hidden setting; it is a fact about the boiler, so
    "restore defaults" keeps it. Negative: without it nothing is hidden."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    control = {"write_path": "relay", "relay_entity": "switch.relay"}
    options: dict[str, Any] = {"level": "simple", "control": dict(control)}
    print("DEBUG", options)
    assert not flow.has_hidden_advanced(options)
    options["control"]["boiler_heats_above_w"] = 300
    assert flow.has_hidden_advanced(options)
    flow.restore_advanced_defaults(options)
    assert options["control"]["boiler_heats_above_w"] == 300


# --- Z1: the config and options flows at 100 % with branches (P-34, Appendix D) -----------------


def test_the_form_helpers_refuse_what_they_cannot_read() -> None:
    """Negatives for the helpers: a topic that is not a text is no topic; a missing value is
    inside any range (the form fills every field it shows, so only a hand edit lacks one); a
    control section that cannot be read names no entity of its own; the steps' base has no
    next step of its own."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    assert not flow.mqtt_topic_valid(None)
    assert not flow.mqtt_topic_valid(7)
    assert flow.mqtt_topic_valid(" OTGW/ ")
    assert not flow._outside(None, (20.0, 60.0))
    assert not flow._outside("", (20.0, 60.0))
    assert flow._outside(10.0, (20.0, 60.0))
    signals = {"signals": {"flame": "binary_sensor.flame"}}
    assert flow.boiler_side_entities(signals | {"control": "garbled"}) == ["binary_sensor.flame"]
    assert flow.boiler_side_entities(signals | {"control": {"confirmed_entity": "sensor.x"}}) == [
        "binary_sensor.flame",
        "sensor.x",
    ]
    with pytest.raises(NotImplementedError):
        flow._Steps._next_after(flow.SmartBoilerConfigFlow(), "zones")


async def test_a_timeout_hand_back_needs_expiring_writes(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Appendix D (``hand_back_timeout_not_expiring``): only a value that lapses goes back on
    its own — a held one would stay for good; declared expiring, the step passes."""
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    details = {"setpoint_entity": "number.boiler_flow", "hand_back": "timeout"}
    result = await options_step(hass, result, details | {"write_type": "held"})
    assert result["errors"] == {}  # the method reveals the device's timeout first (I8, H1)
    result = await options_step(hass, result, details | {"write_type": "held"})
    assert (result["step_id"], result["errors"]) == (
        "control_entity",
        {"hand_back": "hand_back_timeout_not_expiring"},
    )
    result = await options_step(hass, result, details | {"write_type": "expiring"})
    assert result["step_id"] == "control_curve"


async def test_the_timeout_method_asks_the_devices_own_timeout(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 5 (SB-04): the writable-entity step asks the device's own timeout, in minutes,
    offered at its cautious default of 1 and refused outside 1 to 60; kept with the timeout
    method, dropped with any other — and a stored one offered again."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_control_details,
        control_entity_schema,
    )

    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    assert result["step_id"] == "control_entity"
    details = {"setpoint_entity": "number.boiler_flow", "write_type": "expiring"}
    # I8 (decision H1): the method picked reveals its field, offered at its default.
    result = await options_step(hass, result, details | {"hand_back": "timeout"})
    assert form_default(result, "hand_back_timeout_min") == 1
    for minutes in (0, 61):
        with pytest.raises(InvalidData):
            await options_step(
                hass, result, details | {"hand_back": "timeout", "hand_back_timeout_min": minutes}
            )
    result = await options_step(
        hass, result, details | {"hand_back": "timeout", "hand_back_timeout_min": 5}
    )
    assert result["step_id"] == "control_curve"
    options: dict[str, Any] = {"control": {"write_path": "entity"}}
    apply_control_details(options, details | {"hand_back": "timeout", "hand_back_timeout_min": 5})
    assert options["control"]["hand_back_timeout_min"] == 5
    stored = {"result": None, "data_schema": control_entity_schema(options)}
    assert form_default(stored, "hand_back_timeout_min") == 5  # the stored method's own field
    apply_control_details(
        options,
        details
        | {"hand_back": "value", "hand_back_value": 30, "hand_back_timeout_min": 5}
        | {"hand_back_value_effect": "own_control"},
    )
    assert "hand_back_timeout_min" not in options["control"]


async def test_the_entity_steps_targets_are_checked_on_the_server(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """P-79 on the entity path: a setpoint target outside the field's filter — here the boiler's
    flow sensor, which takes no value — is refused before anything about it is judged."""
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    answer = {
        "write_type": "expiring",
        "hand_back": "value",
        "hand_back_value": 30,
        "hand_back_value_effect": "own_control",
    }
    result = await options_step(hass, result, answer | {"setpoint_entity": entities["flow"]})
    assert (result["step_id"], result["errors"]) == (
        "control_entity",
        {"setpoint_entity": "entity_not_suitable"},
    )
    result = await options_step(hass, result, answer | {"setpoint_entity": "number.boiler_flow"})
    assert result["step_id"] == "control_curve"


async def test_a_blocker_text_without_a_count_is_given_whole(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The confirmation takes a blocker's text as the switch gives it; one with no sentence
    counting the other reasons — a language whose text lacks it — is given whole."""
    from custom_components.vtherm_smart_boiler import config_flow as flow_module

    texts = {f"component.{DOMAIN}.exceptions.blocked_no_gateway.message": "No gateway at all."}

    async def translations(*_args: Any, **_kwargs: Any) -> dict[str, str]:
        return texts

    monkeypatch.setattr(flow_module, "async_get_translations", translations)
    flow = flow_module.SmartBoilerOptionsFlow()
    flow.hass = hass
    assert await flow._async_blocker_text("no_gateway") == "No gateway at all."


async def test_the_relay_path_follows_the_allow_list_to_the_alarm_step(
    hass: HomeAssistant, entities: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The relay's behaviour step goes where the allow-list says: straight to the save today
    (decision 7 offers a relay no reaction), and to the alarm step should it ever offer one —
    the routing reads the allow-list, not the path."""
    from custom_components.vtherm_smart_boiler import config_flow as flow_module

    monkeypatch.setattr(flow_module, "alarm_step_offered", lambda _options: True)
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off")
    result = await to_relay_step(hass, entry_id)
    result = await options_step(hass, result, RELAY_ANSWERS)
    assert result["step_id"] == "control_behaviour"
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["step_id"] == "control_alarms"


async def test_the_lowest_water_temperature_must_suit_the_setpoint_entity(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Appendix D (``limits_outside_entity_range``, the lowest): below what the setpoint entity
    accepts, refused on the curve step; within it, it passes."""
    hass.states.async_set(
        "number.boiler_flow", "45", {"unit_of_measurement": "°C", "min": 30, "max": 80}
    )
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    result = await options_step(
        hass,
        result,
        {
            "setpoint_entity": "number.boiler_flow",
            "write_type": "expiring",
            "hand_back": "value",
            "hand_back_value": 30,
            "hand_back_value_effect": "own_control",
        },
    )
    curve = {"slope": 1.0, "hard_max": 70}
    result = await options_step(hass, result, curve | {"hard_min": 25})
    assert (result["step_id"], result["errors"]) == (
        "control_curve",
        {"hard_min": "limits_outside_entity_range"},
    )
    result = await options_step(hass, result, curve | {"hard_min": 30})
    assert result["step_id"] == "control_alarms"  # a value declared "own control" (Y1)


@pytest.mark.usefixtures("gateway")
async def test_the_behaviour_step_follows_the_allow_list_to_the_save(
    hass: HomeAssistant, entities: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The behaviour step (advanced level) goes where the alarm step's content says: stand-alone
    nothing is offered there (W32, R1: the return by itself is gone), so straight to the save;
    to the alarm step should the allow-list offer something — the routing reads the allow-list,
    not the level."""
    from custom_components.vtherm_smart_boiler import config_flow as flow_module

    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await to_control_curve(hass, entry_id)
    result = await options_step(hass, result, ADVANCED_CURVE)
    assert result["step_id"] == "control_behaviour"
    behaviour = {"vt_boiler_helper": VT_HELPER}  # I14.12: the ramp is the Boiler page's
    result = await options_step(hass, result, behaviour)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert (control["topology"], control["vt_boiler_helper"]) == ("gateway_standalone", VT_HELPER)
    monkeypatch.setattr(flow_module, "alarm_step_offered", lambda _options: True)
    result = await to_control_curve(hass, entry_id)
    result = await options_step(hass, result, ADVANCED_CURVE)
    shown = await options_step(hass, result, behaviour)
    assert shown["step_id"] == "control_alarms"
    hass.config_entries.options.async_abort(shown["flow_id"])


# --- I6.1: the setup opens with how the boiler is connected -----------------------------------


def select_options(result: dict[str, Any], key: str) -> list[str]:
    for marker, validator in result["data_schema"].schema.items():
        if str(marker) == key:
            return list(validator.config["options"])
    raise AssertionError(f"no {key} in the form")


async def test_the_setup_opens_with_the_connection_and_asks_it_on_purpose(
    hass: HomeAssistant,
) -> None:
    """Decisions 1, 7, 8: the first panel asks how the boiler is connected, the heat source and
    the boiler type — every answer offered, none chosen for the user."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "connection"
    # T11: one route for an entity the user picks — the boiler module's is not offered.
    assert select_options(result, "connection") == [
        "opentherm_gw", "otgw_mqtt", "esphome", "ems_esp", "relay", "other_entity", "read_only",
    ]  # fmt: skip
    assert select_options(result, "heat_source") == ["gas", "lpg", "oil", "electric", "other"]
    assert select_options(result, "type") == ["single", "single_tank", "combi", "combi_tank"]
    for key in ("connection", "heat_source", "type"):
        assert form_default(result, key) is None, key


@pytest.mark.parametrize(
    ("connection", "modes"),
    [
        ("relay", ["on_off", "monitor"]),
        ("read_only", ["monitor"]),
        ("esphome", ["full", "monitor"]),  # I8 (C2): room temperature only waits for 0.3
        ("opentherm_gw", ["full", "monitor"]),
    ],
)
async def test_the_second_panel_offers_the_modes_the_connection_can_do(
    hass: HomeAssistant, connection: str, modes: list[str]
) -> None:
    """Decision 6: only the modes the connection can do, none chosen for the user."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await step(
        hass, result, {"connection": connection, "heat_source": "gas", "type": "single"}
    )
    assert result["step_id"] == "mode"
    assert select_options(result, "control_mode") == modes
    assert form_default(result, "control_mode") is None
    with pytest.raises(InvalidData):  # a mode the connection cannot do is not taken
        await step(hass, result, {"control_mode": "telepathy"})


@pytest.mark.parametrize(
    ("source", "kind", "shown", "stored"),
    [
        # A boiler that burns fuel is asked its technology (condensing by default); one that
        # heats hot water whether hot water has priority (on by default).
        (
            "gas",
            "combi",
            {"technology", "dhw_priority"},
            {"technology": "condensing", "condensing": True, "dhw_priority": True},
        ),
        ("oil", "single", {"technology"}, {"technology": "condensing", "condensing": True}),
        # Electric: it burns nothing — not condensing, not asked.
        ("electric", "single_tank", {"dhw_priority"}, {"condensing": False, "dhw_priority": True}),
        ("electric", "single", set(), {"condensing": False}),
    ],
)
async def test_condensing_and_the_hot_water_priority_are_asked_where_they_apply(
    hass: HomeAssistant, source: str, kind: str, shown: set[str], stored: dict[str, Any]
) -> None:
    """Decisions 7, 8: the technology is asked for a boiler that burns fuel (the owner's
    decision of 2026-11-30: condensing, low-temperature or standard, "condensing" stored beside
    it) and the hot-water priority for one that heats hot water, each with its default; what is
    not asked is stored as it must be — an electric boiler does not condense and has no
    technology, one without hot water keeps no priority. I15.4: the technology beside the boiler
    type on the connection's form, the priority in "Hot water"."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        HOT_WATER,
        connection_schema,
        panel_shown,
    )

    answers = {"connection": "other_entity", "heat_source": source, "type": kind}
    asked = {str(marker) for marker in connection_schema({}, answers).schema} - set(answers)
    if panel_shown({"boiler": answers}, HOT_WATER):
        asked.add("dhw_priority")
    assert asked == shown
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await step(hass, result, answers)  # the technology at its default where asked
    result = await step(hass, result, {"control_mode": "monitor"})
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    result = await walk_panels(hass, result, {})
    # No zone: no zones' question (I8, F5).
    result = await step(hass, result, {"control": "unmixed_shared"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    boiler = result["options"]["boiler"]
    assert {key: boiler[key] for key in stored} == stored
    if "dhw_priority" not in stored:
        assert "dhw_priority" not in boiler
    if "technology" not in stored:
        assert "technology" not in boiler
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("connection", "mode", "expected"),
    [
        # T11: the one route for an entity the user picks keeps its class with either mode; a
        # stored boiler module keeps its own (test_a_stored_boiler_module_*).
        ("other_entity", "full", "flow_setpoint"),
        ("other_entity", "monitor", "flow_setpoint"),
        ("relay", "on_off", "on_off"),
        ("opentherm_gw", "monitor", "flow_setpoint"),  # what it can do, not what is wanted
    ],
)
async def test_the_class_follows_the_connection(
    hass: HomeAssistant, entities: dict[str, str], connection: str, mode: str, expected: str
) -> None:
    """Decision 2: the boiler class is no longer asked; the options' panels set it."""
    entry_id = await create_entry(hass, entities, "simple", panels=True)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert menu["menu_options"][:2] == ["level", "connection"]  # I15.4: "General" first
    result = await options_step(hass, menu, {"next_step_id": "connection"})
    answers = {"connection": connection, "heat_source": "gas", "type": "single"}
    result = await options_step(hass, result, answers)
    result = await answer_mode(hass, entry_id, result, mode)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["boiler"]["class"] == expected
    assert "class" not in {str(m) for m in boiler_form(hass, entry)}
    await hass.async_block_till_done()


async def test_a_connection_no_checked_file_gives_offers_monitoring_only(
    hass: HomeAssistant,
    entities: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """T4: the relay's device file missing from the run's files — the relay is still offered,
    but its mode panel offers monitoring only, and the class stored stays; the interface asks
    nothing of it. The other connections are as their files say."""
    from custom_components.vtherm_smart_boiler import device_template_loader as loader
    from custom_components.vtherm_smart_boiler.config_flow import (
        NO_CONTROL,
        connection_path,
        interface_fields,
        interface_topologies,
        modes_offered,
        offered_topologies,
        paths_for_class,
    )

    folder = tmp_path / "device_templates"
    folder.mkdir()
    for path in loader.FOLDER.glob("*.yaml"):
        if path.name != "relay.yaml":
            (folder / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    read = loader.load_templates
    monkeypatch.setattr(loader, "load_templates", lambda: read(folder))
    entry_id = await create_entry(hass, entities, "simple", panels=True)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "relay" in select_options(
        await options_step(hass, menu, {"next_step_id": "connection"}), "connection"
    )
    hass.config_entries.options.async_abort(menu["flow_id"])
    await answer_panels(hass, entry_id, "relay", "monitor")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    boiler = entry.options["boiler"]
    assert (boiler["connection"], boiler["control_mode"]) == ("relay", "monitor")
    assert boiler["class"] == "flow_setpoint"  # the class stored stays: no file says otherwise
    result = await open_item(hass, entry_id, "mode")
    assert select_options(result, "control_mode") == ["monitor"]
    # A mode that controls, stored with the relay, waits for its file beside monitoring only
    # (``test_a_mode_waits_for_the_device_file_of_its_connection``).
    relay = {"boiler": {"connection": "relay", "control_mode": "on_off"}}
    assert modes_offered(relay) == ["on_off", "monitor"]
    assert connection_path(relay) is None
    assert paths_for_class(relay) == [NO_CONTROL]
    assert interface_topologies(relay) == offered_topologies(relay) == []
    assert interface_fields(relay) == ["restart_entity"]
    gateway = {"boiler": {"connection": "opentherm_gw", "control_mode": "full"}}
    assert modes_offered(gateway) == ["full", "monitor"]
    assert offered_topologies(gateway) == ["gateway_standalone", "gateway_with_thermostat"]
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("stored", "offered", "waiting"),
    [
        # A mode that controls waits for the file, beside monitoring only, and is the default.
        ("on_off", ["on_off", "monitor"], "on_off"),
        ("full", ["full", "monitor"], "full"),
        # Monitoring only, no mode, or one no version knows: monitoring only, as before.
        ("monitor", ["monitor"], None),
        (None, ["monitor"], None),
        ("telepathy", ["monitor"], None),
    ],
)
def test_a_mode_waits_for_the_device_file_of_its_connection(
    stored: str | None, offered: list[str], waiting: str | None
) -> None:
    """T4 (found building J4's X1): no checked file gives the stored connection — its file broke
    in an update. The mode stored with it is kept beside monitoring only: the mode panel shows
    it as its default, so a save that does not change it keeps it, and the connection's panel
    does not ask it again. The blocker keeps control off until the file is checked again."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        mode_due,
        mode_schema,
        mode_waiting,
        modes_offered,
    )

    _form_changed("relay", gone=True)
    boiler = {"connection": "relay"} | ({} if stored is None else {"control_mode": stored})
    options = {"boiler": boiler}
    assert modes_offered(options) == offered
    assert mode_waiting(options) == waiting
    assert mode_due(options) is (stored not in offered)
    shown = form_default({"data_schema": mode_schema(options)}, "control_mode")
    assert shown == (stored if stored in offered else None)


@pytest.mark.parametrize(
    ("connection", "stored", "offered"),
    [
        ("relay", "full", ["on_off", "monitor"]),
        ("opentherm_gw", "on_off", ["full", "monitor"]),
    ],
)
def test_a_checked_connection_offers_only_its_own_modes(
    connection: str, stored: str, offered: list[str]
) -> None:
    """The negative: a connection whose checked file cannot do the stored mode offers only its
    own modes, with no default — the mode is asked again, as before."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        mode_due,
        mode_schema,
        mode_waiting,
        modes_offered,
    )

    options = {"boiler": {"connection": connection, "control_mode": stored}}
    assert modes_offered(options) == offered
    assert mode_waiting(options) is None
    assert mode_due(options)
    assert form_default({"data_schema": mode_schema(options)}, "control_mode") is None


@pytest.mark.parametrize(
    ("before", "mode", "chosen", "kept"),
    [
        # The same connection, its file broken: the mode stays — it waits for the file.
        ("relay", "on_off", "relay", True),
        # Another connection that no checked file gives: a mode that controls is asked again.
        ("opentherm_gw", "full", "relay", False),
        ("otgw_mqtt", "full", "relay", False),
        # Monitoring only stays: the connection can do it.
        ("opentherm_gw", "monitor", "relay", True),
        # Another connection whose checked file can do the mode: kept, as before.
        ("otgw_mqtt", "full", "opentherm_gw", True),
    ],
)
def test_a_mode_waits_only_for_the_connection_it_was_stored_with(
    before: str, mode: str, chosen: str, kept: bool
) -> None:
    """T4: a mode is never kept for a connection it was not chosen for. Changed to one that no
    checked file gives, a mode that controls is dropped and asked again at once, monitoring
    only offered."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_connection,
        mode_due,
        modes_offered,
    )

    _form_changed("relay", gone=True)
    options: dict[str, Any] = {"boiler": {"connection": before, "control_mode": mode}}
    apply_connection(options, {"connection": chosen, **_PANELS})
    assert options["boiler"].get("control_mode") == (mode if kept else None)
    assert mode_due(options) is not kept
    if not kept:
        assert modes_offered(options) == ["monitor"]


# --- T5: what the forms ask comes from the device files ------------------------------------


async def _device_files(
    hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: Any
) -> None:
    """The run's device files: the shipped ones, as YAML reads them, ``change`` editing them by
    file name; each passes its check. The setup and the forms read them as a run does."""
    import yaml

    from custom_components.vtherm_smart_boiler import device_template_loader as loader

    files = {
        path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
        for path in loader.FOLDER.glob("*.yaml")
    }
    change(files)
    folder = tmp_path / "device_templates"
    folder.mkdir()
    for name, data in files.items():
        (folder / name).write_text(yaml.safe_dump(data), encoding="utf-8")
    read = loader.load_templates
    assert (await hass.async_add_executor_job(read, folder)).broken == ()
    monkeypatch.setattr(loader, "load_templates", lambda: read(folder))


def _other_entity_as_esphome(files: dict[str, Any]) -> None:
    """Another writable entity's file given what the forms take from ESPHome's — a held
    setpoint the device fixes, a hand-back value, the safe-start tick, ESPHome's hint — and
    EMS-ESP's base topic as its setup field."""
    other = files["other_entity.yaml"]
    other["behaviour"]["setpoint"] = {"write_type": "held", "fixed": True}
    other["behaviour"]["hand_back"] = {"method": "value", "confirmed_by": "entity_read_back"}
    other["behaviour"]["safety"] = {"must_confirm": ["esphome_safe_start"]}
    route = other["access"][0]
    route["setup_fields"] = ["ems_esp_base"]
    route["texts"] = {"hint": "selector.signal_hint.options.esphome"}


async def test_the_forms_follow_the_device_file(
    hass: HomeAssistant,
    entities: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """T5: the interface's own fields, the writable entity's fixed write type, its hand-back
    default and its ticks, and the signals step's hint are what the connection's device file
    says — a file changed, the forms follow it."""
    import json

    from custom_components.vtherm_smart_boiler.config_flow import fixed_write_types

    await _device_files(hass, tmp_path, monkeypatch, _other_entity_as_esphome)
    hass.states.async_set("sensor.read_back", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",), panels=True)
    await answer_panels(hass, entry_id, "other_entity")
    result = await open_item(hass, entry_id, "interface")
    assert form_default(result, "ems_esp_base") == "ems-esp"
    hass.config_entries.options.async_abort(result["flow_id"])
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "sensor.read_back"},
    )
    assert result["step_id"] == "control_entity"
    fields = [str(marker) for marker in result["data_schema"].schema]
    assert "write_type" not in fields  # the file fixes it
    assert form_default(result, "hand_back") == "value"
    assert fields[-1] == "esphome_safe_start"
    assert form_default(result, "esphome_safe_start") is False  # never ticked for the user
    hass.config_entries.options.async_abort(result["flow_id"])
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["boiler"]["ems_esp_base"] == "ems-esp"
    assert fixed_write_types(dict(entry.options)) == {"write_type": "held"}
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    path = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations/en.json"
    texts = json.loads(path.read_text(encoding="utf-8"))
    hint = texts["selector"]["signal_hint"]["options"]["esphome"]
    assert result["description_placeholders"]["hint"] == hint
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()


def _form_changed(connection: str, **changes: Any) -> None:
    """The run's files, a connection's forms changed as its file would change them; ``None``:
    no checked file gives the connection (each test starts again from the shipped files)."""
    from dataclasses import replace

    from custom_components.vtherm_smart_boiler.control_config import (
        connection_abilities,
        offered_connections,
        use_device_files,
    )

    kept = {c: a for c in offered_connections() if (a := connection_abilities(c)) is not None}
    if changes.pop("gone", False):
        del kept[connection]
    else:
        kept[connection] = replace(kept[connection], form=replace(kept[connection].form, **changes))
    use_device_files(kept)


_PANELS = {"heat_source": "gas", "type": "single", "technology": "standard"}


@pytest.mark.parametrize(
    ("change", "asked", "kept"),
    [
        # The file no longer names the base topic: not asked, and dropped as another's topic.
        ({"setup_fields": ()}, [], []),
        # No checked file gives the connection: nothing asked; its topics stay, unused, until a
        # plugin update brings the file back.
        ({"gone": True}, [], ["ems_esp_base", "mqtt_top"]),
        # As shipped.
        ({}, ["ems_esp_base"], ["ems_esp_base"]),
    ],
)
def test_the_interface_asks_the_setup_fields_of_the_device_file(
    change: dict[str, Any], asked: list[str], kept: list[str]
) -> None:
    """T5: EMS-ESP's base topic is asked where its file names it, with or without control."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_connection,
        interface_fields,
    )

    _form_changed("ems_esp", **change)
    ems = {"boiler": {"connection": "ems_esp", "control_mode": "monitor"}}
    assert interface_fields(ems) == asked
    options: dict[str, Any] = {"boiler": {"ems_esp_base": "ems-esp", "mqtt_top": "OTGW"}}
    apply_connection(options, {"connection": "ems_esp", **_PANELS})
    assert sorted(k for k in ("ems_esp_base", "mqtt_top") if k in options["boiler"]) == kept


def test_an_entry_from_before_the_connection_question_asks_as_before() -> None:
    """T5: no device file describes an entry made before the connection question: its write
    path's own fields are asked, whatever the files — the gateway, the firmware's topics."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_interface,
        interface_fields,
        setup_fields,
    )
    from custom_components.vtherm_smart_boiler.control_config import use_device_files

    use_device_files({})  # no file read at all
    firmware = {"control": {"write_path": "otgw_mqtt"}}
    assert setup_fields(firmware) == ("mqtt_top", "mqtt_node")
    assert interface_fields(firmware)[:2] == ["mqtt_top", "mqtt_node"]
    gateway: dict[str, Any] = {"control": {"write_path": "opentherm_gw"}}
    assert "gateway_id" in interface_fields(gateway, gateways=2)
    apply_interface(gateway, {"topology": "gateway_standalone"}, ["gw1"])
    assert gateway["control"]["gateway_id"] == "gw1"  # the one set up, taken without asking
    assert setup_fields({"control": {"write_path": "entity"}}) == ()


@pytest.mark.parametrize(
    ("connection", "change", "timeout", "tick"),
    [
        # The device's own timeout, in whole minutes rounded down: told rather too early.
        ("ems_esp", {"hand_back_timeout_s": 150.0}, 2.0, False),
        ("ems_esp", {}, 1.0, False),
        # The safe-start tick only where the file asks it.
        ("esphome", {"must_confirm": (), "hand_back": None}, None, False),
        ("ems_esp", {"must_confirm": ("esphome_safe_start",)}, 1.0, True),
        # No checked file: nothing known, the user declares it.
        ("esphome", {"gone": True}, None, False),
    ],
)
def test_the_writable_entity_form_starts_from_the_device_file(
    connection: str, change: dict[str, Any], timeout: float | None, tick: bool
) -> None:
    """T5: the writable entity's form, as its connection's file gives it."""
    from custom_components.vtherm_smart_boiler.config_flow import control_entity_schema

    _form_changed(connection, **change)
    options = {"boiler": {"connection": connection}, "control": {"write_path": "entity"}}
    result = {"data_schema": control_entity_schema(options)}
    fields = {str(marker) for marker in result["data_schema"].schema}
    if timeout is None:
        assert "hand_back_timeout_min" not in fields
    else:
        assert form_default(result, "hand_back_timeout_min") == timeout
    assert ("esphome_safe_start" in fields) is tick
    if "gone" in change:
        assert {"write_type", "ch_write_type"} - fields == {"ch_write_type"}  # no switch yet
        assert form_default(result, "write_type") == "unknown"
        assert form_default(result, "hand_back") is None


@pytest.mark.parametrize(("change", "found"), [({"hint": None}, False), ({}, True)])
async def test_the_signals_hint_is_the_device_files(
    hass: HomeAssistant, entities: dict[str, str], change: dict[str, Any], found: bool
) -> None:
    """T5: the connection's hint where its file names one; none otherwise."""
    entry_id = await create_entry(hass, entities, "simple", panels=True)
    await answer_panels(hass, entry_id, "other_entity", "monitor")
    _form_changed("other_entity", **change)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    hint = result["description_placeholders"]["hint"]
    assert hint.startswith("Pick what the device shows") is found
    assert bool(hint) is found
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()


def _gateway_suggests_otherwise(files: dict[str, Any]) -> None:
    """The gateway's file suggests the flame by another key, and the flow water by none."""
    keys = files["otgw.yaml"]["access"][0]["suggest"]["keys"]
    keys["flame"] = {"domain": "binary_sensor", "key": "burner_on"}
    del keys["flow"]


async def test_the_suggestions_follow_the_device_file(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """T5: the signals' panels suggest the entities the connection's device file names — a key
    changed, or a field left out, the suggestions follow; a connection no checked file gives
    suggests nothing."""
    await _device_files(hass, tmp_path, monkeypatch, _gateway_suggests_otherwise)
    loaded_gateway(hass, "gw")
    gateway_entity(hass, "gw", "binary_sensor", "slave_flame_on")
    flame = gateway_entity(hass, "gw", "binary_sensor", "burner_on")
    gateway_entity(hass, "gw", "sensor", "ch_water_temp")
    returned = gateway_entity(hass, "gw", "sensor", "return_water_temp")
    result = await start_setup(hass, "opentherm_gw", "full")
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    assert result["step_id"] == "heating"
    assert suggested(result, "flame") == flame
    assert suggested(result, "flow") is None
    assert suggested(result, "return") == returned
    hass.config_entries.flow.async_abort(result["flow_id"])
    _form_changed("opentherm_gw", gone=True)
    result = await start_setup(hass, "opentherm_gw")
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    assert result["step_id"] == "heating"
    assert suggested(result, "flame") is suggested(result, "return") is None
    hass.config_entries.flow.async_abort(result["flow_id"])


def _firmware_suggests_otherwise(files: dict[str, Any]) -> None:
    """The firmware's file listens to the flow water on another topic, and puts no domain
    last."""
    route = files["otgw.yaml"]["access"][1]
    route["readings"]["listen"]["flow"] = "Tflow"
    del route["suggest"]["last_domains"]


async def test_the_topic_suggestions_follow_the_device_file(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """T5, decision 4 of 2026-11-30: the firmware's entities are suggested by the topics its
    device file listens to — one changed there, the suggestion follows —, and the domains it
    puts last are the file's: none put last, two entities reading the hot-water setpoint
    suggest nothing."""
    from types import SimpleNamespace

    from custom_components.vtherm_smart_boiler.device_template_loader import (
        async_read_device_files,
    )

    await _device_files(hass, tmp_path, monkeypatch, _firmware_suggests_otherwise)
    await async_read_device_files(hass)
    base = "OTGW/value/otgw-1/"
    debug = {
        "sensor.old": {"subscriptions": {f"{base}Tboiler": 1}},
        "sensor.new": {"subscriptions": {f"{base}Tflow": 1}},
        "climate.dhw_control": {"subscriptions": {f"{base}TdhwSet": 1}},
        "number.dhw_setpoint": {"subscriptions": {f"{base}TdhwSet": 1}},
    }
    hass.data["mqtt"] = SimpleNamespace(debug_info_entities=debug)
    assert firmware_entities(hass, "OTGW", "otgw-1") == {"flow": "sensor.new"}


async def test_a_topic_suggestion_takes_only_the_forms_fields(hass: HomeAssistant) -> None:
    """T5: the finder by MQTT topic is the file's, whatever the device: a fixed prefix needs no
    answer; a field the signals' form does not have is never suggested; a prefix that names
    anything but fields, or a field not answered, suggests nothing."""
    from dataclasses import replace
    from types import SimpleNamespace

    from custom_components.vtherm_smart_boiler.config_flow import mqtt_entities
    from custom_components.vtherm_smart_boiler.control_config import Suggestions

    debug = {"sensor.water": {"subscriptions": {"device/one/Tw": 1}}}
    hass.data["mqtt"] = SimpleNamespace(debug_info_entities=debug)
    labels = (("flow", "Tw"), ("no_such_field", "Tw"))
    suggest = Suggestions("mqtt_topic", prefix="device/{node}", labels=labels)
    assert mqtt_entities(hass, suggest, {"node": "one"}) == {"flow": "sensor.water"}
    fixed = replace(suggest, prefix="device/one")
    assert mqtt_entities(hass, fixed, {}) == {"flow": "sensor.water"}
    assert mqtt_entities(hass, suggest, {"node": ""}) == {}
    assert mqtt_entities(hass, replace(suggest, prefix="device/{node!r}"), {"node": "one"}) == {}


@pytest.mark.parametrize(
    ("answers", "mode_asked", "expected_class"),
    [
        # The mode kept is one the connection can do: the menu; the class follows at once.
        ({"connection": "relay", "heat_source": "gas", "type": "single"}, False, "on_off"),
        # I15.4: the heat source or the type changed — the mode panel asks neither by them.
        ({"connection": "other_entity", "heat_source": "electric", "type": "single"}, False,
         "flow_setpoint"),
        ({"connection": "other_entity", "heat_source": "gas", "type": "combi"}, False,
         "flow_setpoint"),
    ],
    ids=["relay_keeps_monitor", "heat_source", "boiler_type"],
)  # fmt: skip
async def test_the_mode_is_asked_at_once_only_where_it_must_be(
    hass: HomeAssistant,
    entities: dict[str, str],
    answers: dict[str, str],
    mode_asked: bool,
    expected_class: str,
) -> None:
    """I8 (decision D1): the connection and the mode are items of their own. A connection that
    keeps the stored mode one it can do returns to the menu, the class following the connection
    at once — I15.4: whatever the heat source or the boiler type, which the mode panel no longer
    asks by. (A mode the connection cannot do: the mode at once, in
    ``test_an_edit_that_would_block_control_is_confirmed_first``.)"""
    from custom_components.vtherm_smart_boiler.config_flow import problem_step

    entry_id = await create_entry(hass, entities, "simple", panels=True)
    await answer_panels(hass, entry_id, "other_entity", "monitor")
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "connection"}
    )
    result = await hass.config_entries.options.async_configure(result["flow_id"], answers)
    if mode_asked:
        assert result["step_id"] == "mode"
        assert form_default(result, "control_mode") == "monitor"
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"control_mode": "monitor"}
        )
    assert result["type"] is FlowResultType.MENU
    result = await options_step(hass, result, {"next_step_id": "save"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    boiler = hass.config_entries.async_get_entry(entry_id).options["boiler"]
    assert boiler["class"] == expected_class
    assert boiler["control_mode"] == "monitor"
    if answers["heat_source"] == "electric":
        assert boiler["condensing"] is False  # not asked: it burns nothing
    assert problem_step("invalid_connection", "control_mode") == "mode"
    for subject in ("condensing", "technology"):  # I15.4: beside the boiler type
        assert problem_step("invalid_connection", subject) == "connection"
        assert problem_step("invalid_boiler", subject) == "connection"
    assert problem_step("invalid_connection", "dhw_priority") == "hot_water"
    assert problem_step("invalid_boiler", "class") == "connection"


def boiler_form(hass: HomeAssistant, entry: Any) -> Any:
    """I15.4: every field the boiler's panels ask."""
    from custom_components.vtherm_smart_boiler.config_flow import PANELS, panel_schema

    options = dict(entry.options)
    return {m: f for panel in PANELS for m, f in panel_schema(options, panel).schema.items()}


async def test_an_entry_from_before_the_panels_is_offered_its_answers(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 12: an entry made before the panels keeps working as it was; its panels offer
    what its stored options say — the relay its write path names, a combi from its hot water,
    on/off from its relay — and nothing they do not (the heat source)."""
    options = {
        "level": "simple",
        "signals": {"flame": entities["flame"], "flow": entities["flow"]},
        "boiler": {"class": "on_off", "dhw": "combi", "condensing": True},
        "control": {"write_path": "relay", "relay_entity": "switch.boiler_relay"},
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "connection"})
    assert form_default(result, "connection") == "relay"
    assert form_default(result, "type") == "combi"
    assert form_default(result, "heat_source") is None
    result = await options_step(
        hass, result, {"connection": "relay", "heat_source": "gas", "type": "combi"}
    )
    assert form_default(result, "control_mode") == "on_off"
    # An entity path names no connection; a stored storage tank suggests the commoner type.
    options["boiler"] = {"class": "flow_setpoint", "dhw": "storage"}
    options["control"] = {"write_path": "entity"}
    other = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    other.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(other.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "connection"})
    assert form_default(result, "connection") is None
    assert form_default(result, "type") == "single_tank"
    result = await options_step(
        hass, result, {"connection": "other_entity", "heat_source": "gas", "type": "single"}
    )
    assert form_default(result, "control_mode") == "full"


async def test_monitoring_only_offers_no_control(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 6: with monitoring only the control step offers "no control" alone; a path
    given anyway is refused with the reason."""
    from custom_components.vtherm_smart_boiler.config_flow import control_error

    entry_id = await create_entry(hass, entities, "simple", ("living",), panels=True)
    for mode in ("monitor",):
        menu = await hass.config_entries.options.async_init(entry_id)
        result = await options_step(hass, menu, {"next_step_id": "connection"})
        answers = {"connection": "opentherm_gw", "heat_source": "gas", "type": "single"}
        result = await options_step(hass, result, answers)
        result = await answer_mode(hass, entry_id, result, mode)
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        # I7: no control section on the menu — none was set up.
        menu = await hass.config_entries.options.async_init(entry_id)
        assert "control" not in menu["menu_options"]
        hass.config_entries.options.async_abort(menu["flow_id"])
        entry = hass.config_entries.async_get_entry(entry_id)
        assert entry is not None
        assert control_error({"write_path": "opentherm_gw"}, dict(entry.options)) == {
            "write_path": "path_not_for_control_mode"
        }
        # A path still set (control chosen before the mode changed): kept, unused and not
        # shown — monitoring only is "no control" (I8, decision B7).
        control = {"write_path": "opentherm_gw"}
        hass.config_entries.async_update_entry(entry, options={**entry.options, "control": control})
        await hass.async_block_till_done()
        menu = await hass.config_entries.options.async_init(entry_id)
        assert "control" not in menu["menu_options"]
        hass.config_entries.options.async_abort(menu["flow_id"])


async def test_an_answer_this_version_cannot_read_is_shown_on_the_first_panel(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 12 (P-70): a stored answer this version does not know — from a later version,
    say — is shown on the first panel at the next save, never as an exception; answered, the
    options save."""
    options = {
        "level": "simple",
        "signals": {"flame": entities["flame"], "flow": entities["flow"]},
        # T10: no route can have it (a route's id no checked file gives reads, monitoring only).
        "boiler": {"class": "read_only", "dhw": "none", "connection": "Carrier pigeon"},
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    result = await options_step(hass, menu, {"next_step_id": "level"})
    result = await options_step(hass, result, {})
    assert result["step_id"] == "connection"
    assert result["errors"] == {"base": "invalid_connection"}
    assert form_default(result, "connection") is None  # not passed off as a known one
    answer = {"connection": "read_only", "heat_source": "other", "type": "single"}
    result = await options_step(hass, result, answer | {"technology": "standard"})
    result = await options_step(hass, result, {"control_mode": "monitor"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["boiler"]["connection"] == "read_only"


async def test_a_heat_source_that_burns_fuel_shows_the_connection_again_with_the_technology(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I15.4 (A2, the owner's decision 2): an electric boiler is asked no technology; a heat
    source that burns fuel, chosen in the same form, shows it again with the technology before
    anything is stored."""
    options = {
        "level": "simple",
        "signals": {"flame": entities["flame"], "flow": entities["flow"]},
        "boiler": {
            "class": "read_only",
            "dhw": "none",
            "connection": "read_only",
            "heat_source": "electric",
            "type": "single",
            "control_mode": "monitor",
        },
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    result = await open_item(hass, entry.entry_id, "connection")
    assert "technology" not in {str(m) for m in result["data_schema"].schema}
    answer = {"connection": "read_only", "heat_source": "gas", "type": "single"}
    result = await options_step(hass, result, answer)
    assert result["step_id"] == "connection"
    assert result["errors"] == {}
    assert "technology" in {str(m) for m in result["data_schema"].schema}
    assert entry.options["boiler"]["heat_source"] == "electric"  # nothing stored yet
    result = await options_step(hass, result, answer | {"technology": "low_temperature"})
    if result["type"] is FlowResultType.MENU:
        result = await options_step(hass, result, {"next_step_id": "save"})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    assert entry.options["boiler"]["technology"] == "low_temperature"
    assert entry.options["boiler"]["condensing"] is False


def test_a_stored_answer_this_version_cannot_read_offers_everything_and_blocks_nothing() -> None:
    """Decision 12, negative: an unknown connection offers every mode (the panel asks it again
    first); an unknown mode does not keep the control step to "no control" — the save names the
    problem on the first panel instead; unknown heat source and type ask both questions."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        connection_schema,
        control_mode_off,
        hot_water_fields,
        modes_offered,
    )

    assert modes_offered({"boiler": {"connection": "Carrier pigeon"}}) == [
        "full", "on_off", "monitor",
    ]  # fmt: skip
    # T10: a route's id no checked file gives is a route all the same — monitoring only.
    assert modes_offered({"boiler": {"connection": "carrier_pigeon"}}) == ["monitor"]
    assert not control_mode_off({"boiler": {"control_mode": "telepathy"}})
    unknown = {"boiler": {"heat_source": "peat", "type": "triple"}}
    assert "technology" in {str(marker) for marker in connection_schema(unknown).schema}
    assert "dhw_priority" in hot_water_fields(unknown)


# --- I6.2: what the connection sets in the control steps (decisions 2, 3, 4) -------------------


def gateway_entity(hass: HomeAssistant, gateway: str, domain: str, key: str, **kw: Any) -> str:
    """An entity registered by the OpenTherm Gateway integration under its own unique ID."""
    from homeassistant.helpers import entity_registry as er

    return (
        er.async_get(hass)
        .async_get_or_create(domain, "opentherm_gw", f"{gateway}-boiler-{key}", **kw)
        .entity_id
    )


async def answer_mode(
    hass: HomeAssistant, entry_id: str, result: dict[str, Any], mode: str
) -> dict[str, Any]:
    """I8 (decision D1): the mode — asked at once after a connection that needs it, else its
    own menu item, opened in a new options flow once the connection is saved."""
    if not (result["type"] is FlowResultType.FORM and result["step_id"] == "mode"):
        await hass.async_block_till_done()
        menu = await hass.config_entries.options.async_init(entry_id)
        result = await options_step(hass, menu, {"next_step_id": "mode"})
    answered = {"control_mode": mode}
    result = await options_step(hass, result, answered)
    # W33: a control mode picked shows the form again with the outdoor cut-off.
    return await control_chain.cutoff_round(partial(options_step, hass), result, answered)


async def answer_panels(
    hass: HomeAssistant,
    entry_id: str,
    connection: str,
    mode: str = "full",
    *,
    confirm: bool = False,
) -> None:
    """The connection and the mode answered in the options; ``confirm``: an edit that would
    keep the stored control from running is saved anyway (the other path picked next)."""
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "connection"})
    answers = {"connection": connection, "heat_source": "gas", "type": "single"}
    result = await options_step(hass, result, answers)
    if confirm and result.get("step_id") == "confirm_blocking":
        result = await options_step(hass, result, {"save_anyway": True})
    result = await answer_mode(hass, entry_id, result, mode)
    if confirm and result.get("step_id") == "confirm_blocking":
        result = await options_step(hass, result, {"save_anyway": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("connection", "offered"),
    [
        ("opentherm_gw", ["none", "opentherm_gw"]),
        ("otgw_mqtt", ["none", "otgw_mqtt"]),
        ("esphome", ["none", "entity"]),
        ("ems_esp", ["none", "entity"]),
        ("other_entity", ["none", "entity"]),
    ],
)
async def test_the_control_step_offers_the_connections_path(
    hass: HomeAssistant, entities: dict[str, str], connection: str, offered: list[str]
) -> None:
    """Decision 2, I8 (decision B7): where the connection is answered, it decides the path —
    the control step no longer asks it, and "no control" is the mode monitoring only."""
    from custom_components.vtherm_smart_boiler.config_flow import connection_path

    entry_id = await create_entry(hass, entities, "simple", ("living",), panels=True)
    await answer_panels(hass, entry_id, connection)
    result = await open_control(hass, entry_id)
    assert "write_path" not in {str(m) for m in result["data_schema"].schema}
    entry = hass.config_entries.async_get_entry(entry_id)
    assert connection_path(dict(entry.options)) == offered[1]


async def test_the_relay_asks_nothing_on_the_first_control_step(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I8 (decision B7): the relay connection's path is the relay, its own read-back — the
    control item opens on the relay's own step."""
    entry_id = await create_entry(hass, entities, "simple", ("living",), "on_off", panels=True)
    await answer_panels(hass, entry_id, "relay", "on_off")
    result = await open_control(hass, entry_id)
    assert result["step_id"] == "control_relay"


async def test_a_path_the_connection_does_not_take_is_refused() -> None:
    """Decision 2 (P-79): checked again on submit, with the reason."""
    from custom_components.vtherm_smart_boiler.config_flow import control_error, paths_for_class

    esphome = {"boiler": {"class": "flow_setpoint", "connection": "esphome"}}
    assert control_error({"write_path": "opentherm_gw"}, esphome) == {
        "write_path": "path_not_for_connection"
    }
    read_only = {"boiler": {"class": "read_only", "connection": "read_only"}}
    assert paths_for_class(read_only) == ["none"]


@pytest.mark.parametrize("connection", ["esphome", "ems_esp"])
async def test_esphome_and_ems_esp_take_the_virtual_topology(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    """Decision 2, in the "Boiler interface" item (I8, decision D2): a controller on Home
    Assistant's side is virtual — the item does not ask it, and its save stores it; a gateway
    topology left from before is refused on the control step until the item is saved."""
    hass.states.async_set("sensor.read_back", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",), panels=True)
    await answer_panels(hass, entry_id, connection)
    entry = hass.config_entries.async_get_entry(entry_id)
    left = {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "control": left})
    await hass.async_block_till_done()
    # I8.5b: the read-back is a boiler signal; the control step asks nothing, and says where
    # the problem is fixed.
    await answer_read_backs(hass, entry_id, {"confirmed_entity": "sensor.read_back"})
    refused = await open_control(hass, entry_id)
    assert refused["step_id"] == "interface"
    assert refused["errors"] == {"base": "interface_not_answered"}
    hass.config_entries.options.async_abort(refused["flow_id"])
    result = await open_interface(hass, entry_id)
    assert "topology" not in {str(m) for m in result["data_schema"].schema}
    result = await options_step(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control == {"topology": "virtual"}  # no terminals: the old answer dropped
    result = await open_control(hass, entry_id)
    assert result["step_id"] == "control_entity"


def suggested(result: dict[str, Any], key: str) -> Any:
    for marker in result["data_schema"].schema:
        if str(marker) == key:
            return (marker.description or {}).get("suggested_value")
    raise AssertionError(f"no {key} in the form")


@pytest.mark.parametrize(
    ("connection", "asked", "hand_back", "tick"),
    [
        # ESPHome holds both: neither write type asked; no own control: a hand-back value.
        ("esphome", {}, "value", True),
        # EMS-ESP's setpoint lapses within about a minute: not asked; the device's timeout.
        ("ems_esp", {"ch_write_type": "unknown"}, "timeout", False),
        # Another device: nothing assumed, both asked.
        ("other_entity", {"write_type": "unknown", "ch_write_type": "unknown"}, None, False),
    ],
)
async def test_the_writable_entity_step_offers_what_the_connection_does(
    hass: HomeAssistant,
    entities: dict[str, str],
    connection: str,
    asked: dict[str, str],
    hand_back: str | None,
    tick: bool,
) -> None:
    """Decisions 2, 3 with I8 (decision H1): a write type the connection fixes is not asked —
    the heating switch's only once a switch is picked —, the hand-back the connection is known
    for offered for the user to confirm; ESPHome's safe-start tick, never ticked for the user.
    Saved, a fixed write type takes the connection's value."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_control_details,
        control_entity_schema,
    )

    hass.states.async_set("sensor.read_back", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "simple", ("living",), panels=True)
    await answer_panels(hass, entry_id, connection)
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "sensor.read_back"},
    )
    assert result["step_id"] == "control_entity"
    fields = {str(marker) for marker in result["data_schema"].schema}
    assert ("write_type" in fields) is ("write_type" in asked)
    if "write_type" in asked:
        assert form_default(result, "write_type") == asked["write_type"]
    assert "ch_write_type" not in fields  # no heating switch picked yet
    assert form_default(result, "hand_back") == hand_back
    assert ("esphome_safe_start" in fields) is tick
    if tick:
        assert form_default(result, "esphome_safe_start") is False
    options = dict(hass.config_entries.async_get_entry(entry_id).options)
    switched = control_entity_schema(options, {"ch_entity": "switch.heat"})
    revealed = {str(marker) for marker in switched.schema}
    assert ("ch_write_type" in revealed) is ("ch_write_type" in asked)
    candidate = copy.deepcopy(options) | {"control": {"write_path": "entity"}}
    apply_control_details(candidate, {"setpoint_entity": "number.flow", "hand_back": "timeout"})
    fixed = {"write_type", "ch_write_type"} - set(asked)
    stored = {k: candidate["control"][k] for k in fixed}
    assert set(stored) == fixed  # each fixed one stored: the connection's value


async def test_a_switch_to_ems_esp_runs_and_saves_its_fixed_write_type(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The bug found writing J4's N9 (T9): set up as "another entity" with a held setpoint, then
    switched to EMS-ESP, whose file fixes its setpoint as expiring — the form does not ask it.
    Control runs it as expiring at once, before any save; the form takes the timeout hand-back
    and the save stores the file's type. A type the file does not fix — the heating switch's —
    stays as stored."""
    from custom_components.vtherm_smart_boiler.config_flow import apply_control_details
    from custom_components.vtherm_smart_boiler.core.guards import WriteType

    hass.states.async_set("sensor.read_back", "40", {"unit_of_measurement": "°C"})
    hass.states.async_set("number.flow", "40", {"unit_of_measurement": "°C", "min": 0, "max": 90})
    entry_id = await create_entry(hass, entities, "simple", ("living",), panels=True)
    await answer_panels(hass, entry_id, "other_entity")
    path = {"write_path": "entity", "topology": "virtual", "confirmed_entity": "sensor.read_back"}
    held = {
        "setpoint_entity": "number.flow",
        "write_type": "held",
        "hand_back": "value",
        "hand_back_value": 30,  # far from EMS-ESP's "off", its setpoint 0
        "hand_back_value_effect": "own_control",
    }
    curve, alarms = {"hard_min": 20}, {"write_ignored": "info"}
    result = await open_control(hass, entry_id)
    for answer in (path, held, curve, alarms):
        result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["control"]["write_type"] == "held"
    await answer_panels(hass, entry_id, "ems_esp", confirm=True)
    assert entry.options["control"]["write_type"] == "held"  # not asked: still stored
    guard = EntryConfig.from_options(dict(entry.options)).control.loop.setpoint_guard
    assert (guard.write_type, guard.keepalive_s) == (WriteType.EXPIRING, 30.0)
    result = await open_control(hass, entry_id)
    timeout = {"setpoint_entity": "number.flow", "hand_back": "timeout"}
    for answer in (path, timeout, curve, alarms):
        result = await options_step(hass, result, answer)
        assert not result.get("errors"), result["errors"]
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    assert entry.options["control"]["write_type"] == "expiring"
    assert entry.options["control"]["hand_back"] == "timeout"
    options = copy.deepcopy(dict(entry.options))
    options["control"] |= {"write_type": "held", "ch_write_type": "held"}
    apply_control_details(options, {"setpoint_entity": "number.flow", "hand_back": "timeout"})
    stored = {k: options["control"][k] for k in ("write_type", "ch_write_type")}
    assert stored == {"write_type": "expiring", "ch_write_type": "held"}


async def test_ems_esp_without_a_heating_switch_does_not_ask_for_off(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 4: on EMS-ESP without a heating switch, "off" is its own setpoint 0 — the
    behaviour step does not ask it, nor checks it against the lowest water temperature; with a
    heating switch it is asked as anywhere else."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        control_behaviour_schema,
        fixed_off,
        off_too_close_in,
    )

    control = {"write_path": "entity", "hard_min": 10.0, "off_setpoint": 10.0}
    ems = {"boiler": {"connection": "ems_esp"}, "control": control}
    assert fixed_off(ems)
    advanced = {"level": "advanced"}  # the behaviour's fields but the delay (I8, decision H3)
    assert "off_setpoint" not in {str(m) for m in control_behaviour_schema(ems | advanced).schema}
    assert not off_too_close_in(ems)  # 10 next to 10 would be refused elsewhere
    other = {"boiler": {"connection": "other_entity"}, "control": control}
    assert not fixed_off(other)
    assert off_too_close_in(other)
    switched = {
        "boiler": {"connection": "ems_esp"},
        "control": control | {"ch_entity": "switch.heat", "ch_write_type": "held"},
    }
    assert not fixed_off(switched)
    # With a heating switch "off" is no setpoint at all, so not asked (I8, decision H3).
    assert "off_setpoint" not in {
        str(m) for m in control_behaviour_schema(switched | advanced).schema
    }
    unknown_switch = control | {"ch_entity": "switch.heat", "ch_write_type": "unknown"}
    unswitched = {"boiler": {"connection": "ems_esp"}, "control": unknown_switch}
    assert "off_setpoint" not in {  # nor on EMS-ESP while its switch is not usable: its own 0
        str(m) for m in control_behaviour_schema(unswitched | advanced).schema
    }
    assert not fixed_off({"boiler": {"connection": "ems_esp"}})  # no control set up


async def test_the_behaviour_step_does_not_check_a_fixed_off(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 4: with "off" EMS-ESP's own 0, the advanced behaviour step saves without it,
    whatever the lowest water temperature."""
    hass.states.async_set("sensor.read_back", "40", {"unit_of_measurement": "°C"})
    hass.states.async_set(
        "number.ems_selflowtemp", "40", {"unit_of_measurement": "°C", "min": 0, "max": 90}
    )
    entry_id = await create_entry(hass, entities, "advanced", ("living",), panels=True)
    await answer_panels(hass, entry_id, "ems_esp")
    result = await open_control(hass, entry_id)
    for answer in (
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "sensor.read_back"},
        {
            "setpoint_entity": "number.ems_selflowtemp",
            "write_type": "expiring",
            "ch_write_type": "unknown",
            "hand_back": "timeout",
            "hand_back_entity_write_type": "unknown",
        },
        {"slope": 1.0, "hard_min": 10, "hard_max": 70, "shift": 0},
    ):  # fmt: skip
        result = await options_step(hass, result, answer)
    assert result["step_id"] == "control_behaviour", result.get("errors")
    assert "off_setpoint" not in {str(m) for m in result["data_schema"].schema}
    result = await options_step(
        hass,
        result,
        {
            "ramp_k_per_min": 1.0,
            "decision_interval_min": 5,
            "comfort_correction": False,
        },
    )
    assert not result.get("errors"), result.get("errors")


async def test_the_gateways_own_entities_are_suggested(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 2: on the OpenTherm Gateway integration, with one gateway set up, its boiler
    device's entities are offered on the signals step — where nothing is mapped yet — its
    read-backs among them (I8.5b), by the integration's own unique IDs; a disabled one is not.
    The hint for the connection is in the step's text."""
    loaded_gateway(hass, "gw")
    flame = gateway_entity(hass, "gw", "binary_sensor", "slave_flame_on")
    flow = gateway_entity(hass, "gw", "sensor", "ch_water_temp")
    gateway_entity(hass, "gw", "sensor", "return_water_temp", disabled_by=er_disabled_by_user())
    read_back = gateway_entity(hass, "gw", "sensor", "control_setpoint")
    echo = gateway_entity(hass, "gw", "binary_sensor", "master_ch_enabled")
    result = await start_setup(hass, "opentherm_gw", "full")
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    assert result["step_id"] == "heating"
    assert suggested(result, "flame") == flame
    assert suggested(result, "flow") == flow
    assert suggested(result, "return") is None  # disabled: not offered
    assert suggested(result, "ch_setpoint") == read_back
    assert suggested(result, "ch_enabled") == echo
    hint = result["description_placeholders"]["hint"]
    assert hint.startswith("OpenTherm Gateway:")
    heating = {"flame": flame, "flow": flow, "ch_setpoint": read_back, "ch_enabled": echo}
    result = await walk_panels(hass, result, heating)
    # I12.11: the only circuit takes every room VT hands over — no room field.
    result = await step(hass, result, {"control": "unmixed_shared"})
    # I6.6: full control is set up in the setup; its first step asks nothing now (I8.5b).
    assert result["step_id"] == "control_curve"
    curve = {"slope": 1.0, "hard_min": 25, "hard_max": 70}
    result = await step(hass, result, curve)
    if result.get("step_id") == "control_alarms":
        result = await step(hass, result, {"write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry_id = result["result"].entry_id
    options = hass.config_entries.async_get_entry(entry_id).options
    assert options["signals"] | {"ch_setpoint": read_back, "ch_enabled": echo} == options["signals"]
    assert "confirmed_entity" not in options["control"]
    # The signals already mapped: nothing offered again.
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    assert suggested(result, "return") is None


def er_disabled_by_user() -> Any:
    from homeassistant.helpers import entity_registry as er

    return er.RegistryEntryDisabler.USER


async def test_nothing_is_suggested_without_exactly_one_gateway(hass: HomeAssistant) -> None:
    """Decision 2, negatives: no gateway, or two, suggest nothing; an entry from before the
    panels has no hint."""
    from custom_components.vtherm_smart_boiler.config_flow import gateway_entities
    from custom_components.vtherm_smart_boiler.control_config import Connection, connection_form

    form = connection_form(Connection.OPENTHERM_GW)
    assert form is not None
    keys = dict(form.suggest.keys)  # as the gateway's device file names them (T5)
    assert gateway_entities(hass, keys) == {}
    loaded_gateway(hass, "a")
    gateway_entity(hass, "a", "binary_sensor", "slave_flame_on")
    assert set(gateway_entities(hass, keys)) == {"flame"}
    loaded_gateway(hass, "b")
    assert gateway_entities(hass, keys) == {}


async def test_an_entry_from_before_the_panels_has_no_signal_hint(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 12: no connection, no hint — the step's text as before."""
    entry_id = await create_entry(hass, entities, "simple")
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    placeholders = result["description_placeholders"]
    assert {k: placeholders[k] for k in ("hint", "other_signal")} == {
        "hint": "",
        "other_signal": "",
    }
    assert placeholders["known_limits"] == ""  # no connection, no device file


def _limit_texts(language: str = "en") -> dict[str, str]:
    """The known limits' texts in ``language``, by name."""
    import json

    folder = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations"
    selectors = json.loads((folder / f"{language}.json").read_text(encoding="utf-8"))["selector"]
    texts: dict[str, str] = selectors["known_limit"]["options"]
    return texts


def _limit_list(names: tuple[str, ...], language: str = "en") -> str:
    """The list under Heating's hint: each limit's text a line, after an empty line."""
    texts = _limit_texts(language)
    return "\n\n" + "\n".join(f"- {texts[name]}" for name in names)


@pytest.mark.parametrize(
    ("connection", "mode", "limits"),
    [
        ("opentherm_gw", "monitor", ("read_back_is_gateway_echo",)),
        ("otgw_mqtt", "full", ("read_back_is_gateway_echo",)),
        ("esphome", "full", ("low_setpoint_leaves_ch_enabled",)),
        (
            "ems_esp",
            "full",
            # W32 (R6.5): the warning to check a boiler that may keep a setpoint or ignore "off"
            ("setpoint_only_below_panel_setting", "may_keep_setpoint_or_ignore_off"),
        ),
        ("other_entity", "full", ()),
        ("other_entity", "monitor", ()),
        ("relay", "monitor", ()),
        ("read_only", "monitor", ()),
    ],
)
async def test_heating_lists_the_devices_known_limits(
    hass: HomeAssistant,
    entities: dict[str, str],
    connection: str,
    mode: str,
    limits: tuple[str, ...],
) -> None:
    """The owner's choice of 2026-12-05: under Heating's hint, the known limits the connection's
    device file names, each a line of a list; nothing for a file that names none. The other
    panels do not list them."""
    entry_id = await create_entry(hass, entities, "simple", panels=True)
    await answer_panels(hass, entry_id, connection, mode)
    result = await open_item(hass, entry_id, "heating")
    assert result["step_id"] == "heating"
    shown = result["description_placeholders"]["known_limits"]
    assert shown == (_limit_list(limits) if limits else "")
    hass.config_entries.options.async_abort(result["flow_id"])
    result = await open_item(hass, entry_id, "gas_power")
    assert "known_limits" not in result["description_placeholders"]
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()


# --- T11: the boiler module's route, kept for the entries that chose it --------------------

# The class an entry that chose the boiler module stored with each mode, before T11.
MODULE_CLASS = {"full": "flow_setpoint", "monitor": "read_only"}


async def stored_boiler_module(hass: HomeAssistant, entities: dict[str, str], mode: str) -> str:
    """An entry that chose the boiler's module before T11, with ``mode``: its panels as the
    options stored them, the route and its class as it had them."""
    entry_id = await create_entry(hass, entities, "simple", panels=True)
    await answer_panels(hass, entry_id, "other_entity", mode)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    boiler = {**entry.options["boiler"], "connection": "boiler_module", "class": MODULE_CLASS[mode]}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
    await hass.async_block_till_done()
    return entry_id


async def _first_panel_again(hass: HomeAssistant, entry_id: str, connection: str) -> None:
    """The first panel opened and answered with ``connection``, the rest as stored; saved — the
    mode kept, one the route can do, asks nothing more."""
    result = await open_item(hass, entry_id, "connection")
    answers = {"connection": connection, "heat_source": "gas", "type": "single"}
    result = await options_step(hass, result, answers)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()


@pytest.mark.parametrize("mode", ["full", "monitor"])
async def test_a_stored_boiler_module_reopens_as_another_writable_entity(
    hass: HomeAssistant, entities: dict[str, str], mode: str
) -> None:
    """T11: the form offers one route for an entity the user picks. An entry that chose the
    boiler's module before is shown as that route, and chosen again it keeps its own: the same
    stored options — its class by mode among them —, write path, hint and known limits."""
    import json

    from custom_components.vtherm_smart_boiler.config_flow import connection_path

    entry_id = await stored_boiler_module(hass, entities, mode)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    before = copy.deepcopy(dict(entry.options))
    result = await open_item(hass, entry_id, "connection")
    assert "boiler_module" not in select_options(result, "connection")
    assert form_default(result, "connection") == "other_entity"
    hass.config_entries.options.async_abort(result["flow_id"])
    await _first_panel_again(hass, entry_id, "other_entity")
    options = dict(entry.options)
    assert options["boiler"] == before["boiler"]
    assert options["boiler"]["class"] == MODULE_CLASS[mode]
    assert connection_path(options) == "entity"
    result = await open_item(hass, entry_id, "heating")
    path = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations/en.json"
    texts = json.loads(path.read_text(encoding="utf-8"))["selector"]["signal_hint"]["options"]
    assert result["description_placeholders"]["hint"] == texts["boiler_module"]
    assert result["description_placeholders"]["known_limits"] == ""
    hass.config_entries.options.async_abort(result["flow_id"])
    result = await open_item(hass, entry_id, "mode")
    assert select_options(result, "control_mode") == ["full", "monitor"]
    assert form_default(result, "control_mode") == mode
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()


async def test_a_stored_boiler_module_moves_to_the_route_chosen(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """T11: another route chosen on the first panel is stored, with its own class."""
    entry_id = await stored_boiler_module(hass, entities, "monitor")
    await _first_panel_again(hass, entry_id, "esphome")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["boiler"]["connection"] == "esphome"
    assert entry.options["boiler"]["class"] == "flow_setpoint"


async def test_a_stored_boiler_module_without_its_file_is_chosen_again(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """T10 holds for it: where no checked file gives it, the first panel does not pass it off
    as another writable entity — it is chosen again; another writable entity chosen is stored
    as itself, with its own class."""
    from custom_components.vtherm_smart_boiler.control_config import (
        connection_abilities,
        offered_connections,
        use_device_files,
    )

    entry_id = await stored_boiler_module(hass, entities, "monitor")
    kept = {c: connection_abilities(c) for c in offered_connections()}
    use_device_files({c: a for c, a in kept.items() if a is not None})  # the module's file gone
    result = await open_item(hass, entry_id, "connection")
    assert form_default(result, "connection") is None
    hass.config_entries.options.async_abort(result["flow_id"])
    await _first_panel_again(hass, entry_id, "other_entity")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["boiler"]["connection"] == "other_entity"
    assert entry.options["boiler"]["class"] == "flow_setpoint"


@pytest.mark.parametrize(
    ("change", "found"),
    [
        # Two limits: two lines, in the file's order.
        (
            {"known_limits": ("setpoint_only_below_panel_setting", "read_back_is_gateway_echo")},
            ("setpoint_only_below_panel_setting", "read_back_is_gateway_echo"),
        ),
        # A limit without a text (the check refuses such a file): no line, no empty list.
        ({"known_limits": ("no_such_limit",)}, ()),
        ({"known_limits": ("no_such_limit", "read_back_is_gateway_echo")},
         ("read_back_is_gateway_echo",)),
        # No checked file gives the connection: nothing.
        ({"gone": True}, ()),
    ],
)  # fmt: skip
async def test_the_known_limits_follow_the_device_file(
    hass: HomeAssistant,
    entities: dict[str, str],
    change: dict[str, Any],
    found: tuple[str, ...],
) -> None:
    entry_id = await create_entry(hass, entities, "simple", panels=True)
    await answer_panels(hass, entry_id, "other_entity", "monitor")
    _form_changed("other_entity", **change)
    result = await open_item(hass, entry_id, "heating")
    shown = result["description_placeholders"]["known_limits"]
    assert shown == (_limit_list(found) if found else "")
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_the_setups_heating_lists_them_in_home_assistants_language(
    hass: HomeAssistant, language: str
) -> None:
    """At the setup, the panel the user confirms before the entry exists — and so before
    control can be switched on — lists them, in Home Assistant's language."""
    hass.config.language = language
    result = await start_setup(hass, "esphome", "full")
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    assert result["step_id"] == "heating"
    shown = result["description_placeholders"]["known_limits"]
    assert shown == _limit_list(("low_setpoint_leaves_ch_enabled",), language)
    hass.config_entries.flow.async_abort(result["flow_id"])


# --- I6.3: the heat source decides which fields apply (decision 7) -----------------------------


@pytest.mark.parametrize(
    ("source", "hidden"),
    [
        ("electric", {"flue_gas"}),
        ("oil", {"gas_meter"}),
        ("gas", set()),
        ("lpg", set()),  # LPG has a meter and gas rates as natural gas has
        ("other", set()),
        (None, set()),  # an entry from before the panels: every field, as before
    ],
)
def test_the_signals_step_shows_what_the_heat_source_has(
    source: str | None, hidden: set[str]
) -> None:
    """Decision 7: an electric boiler has no flue gas, an oil boiler no gas meter; every other
    signal is offered as before, at its level — but the gas meter, asked with gas use (I14.7).
    I15.4: in the boiler's panels."""
    from custom_components.vtherm_smart_boiler.config_flow import SIGNAL_FIELDS

    boiler = {} if source is None else {"heat_source": source}
    shown = signal_fields({"level": "advanced", "boiler": boiler})
    # Without control no read-back (I8.5b); the gas meter is the boiler step's (I14.7).
    assert set(SIGNAL_FIELDS) - shown == hidden | {"ch_enabled", "gas_meter"}


# --- I8.5a: the relay's question, the limits with their signals (decisions D4, D7) ------------


async def test_a_relay_asks_whether_the_boiler_is_read_through_another_integration(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision D4: a relay asks first whether the boiler is read through another integration
    too — No by default: only what a relay reads is offered. Yes shows the form again with every
    boiler signal (A2). No again removes the other signals at the save. I15.4: asked first in
    Heating; its answer decides every panel's signals."""
    entry_id = await create_entry(hass, entities, "simple", boiler_class="on_off", panels=True)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["boiler"]["relay_reads_boiler"] is False  # the default, saved
    signals = {"flame": entities["flame"], "flow": entities["flow"]}

    menu = await hass.config_entries.options.async_init(entry_id)
    assert "faults" not in menu["menu_options"]  # a relay reads no fault
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    fields = [str(m) for m in result["data_schema"].schema]
    assert fields[0] == "relay_reads_boiler"
    assert set(fields) == {"relay_reads_boiler", "flame", "flow", "return", "outdoor", "weather"}
    result = await options_step(hass, result, signals | {"relay_reads_boiler": True})
    assert result["step_id"] == "heating"  # shown again, with what Yes reveals
    assert {str(m) for m in result["data_schema"].schema} == {
        "relay_reads_boiler", "flame", "flow", "return", "modulation", "outdoor", "weather",
    }  # fmt: skip
    result = await options_step(hass, result, signals | {"relay_reads_boiler": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["boiler"]["relay_reads_boiler"] is True
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "faults"})
    result = await options_step(hass, result, {"pressure": entities["pressure"]})
    if result["type"] is FlowResultType.FORM:  # the pressure revealed its limits (I7)
        result = await options_step(hass, result, {"pressure": entities["pressure"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["signals"] == signals | {"pressure": entities["pressure"]}

    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "heating"})
    result = await options_step(hass, result, signals | {"relay_reads_boiler": False})
    assert result["type"] is FlowResultType.CREATE_ENTRY  # nothing revealed: saved at once
    await hass.async_block_till_done()
    assert entry.options["boiler"]["relay_reads_boiler"] is False
    assert entry.options["signals"] == signals  # Faults and safety's pressure gone too


def test_the_relay_answer_without_a_stored_one_follows_the_signals() -> None:
    """Decision D4: Yes by default where a boiler signal beyond a relay's own is mapped — an
    entry edited by hand; a connection other than the relay is never asked."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        HEATING,
        apply_panel,
        panel_schema,
        relay_reads_boiler,
    )

    relay = {"boiler": {"connection": "relay"}, "signals": {"pressure": "sensor.p"}}
    assert relay_reads_boiler(relay)
    assert relay_reads_boiler(relay, {"flame": "binary_sensor.f"})  # no answer in the form
    assert not relay_reads_boiler(relay, {"relay_reads_boiler": False})
    assert not relay_reads_boiler({"boiler": {"connection": "relay"}})
    gateway = {"boiler": {"connection": "opentherm_gw"}, "signals": {"pressure": "sensor.p"}}
    assert "relay_reads_boiler" not in {str(m) for m in panel_schema(gateway, HEATING).schema}
    apply_panel(gateway, HEATING, {"flame": "binary_sensor.f"})
    assert "relay_reads_boiler" not in gateway["boiler"]
    # I15.4: the pressure is "Faults and safety"'s, kept.
    assert gateway["signals"] == {"pressure": "sensor.p", "flame": "binary_sensor.f"}


def test_a_signal_the_heat_source_hides_keeps_what_is_stored() -> None:
    """Decision 7: a signal not shown is not cleared by the save — as at the simple level."""
    from custom_components.vtherm_smart_boiler.config_flow import FAULTS, HEATING, apply_panel

    options = {
        "level": "advanced",
        "boiler": {"heat_source": "electric"},
        "signals": {"flue_gas": "sensor.flue", "flame": "binary_sensor.flame"},
    }
    apply_panel(options, FAULTS, {})  # the flue gas not shown there for an electric boiler
    apply_panel(options, HEATING, {"flame": "binary_sensor.elements"})
    assert options["signals"] == {"flue_gas": "sensor.flue", "flame": "binary_sensor.elements"}


@pytest.mark.parametrize(
    ("source", "signals", "rates"),
    [
        ("gas", ("modulation",), True),
        ("lpg", ("modulation",), True),
        ("other", ("modulation",), True),
        (None, ("modulation",), True),
        ("oil", ("modulation",), False),
        ("electric", ("modulation",), False),
        ("gas", (), False),  # I8 (E1): nothing to scale them
        ("gas", ("modulation", "gas_meter"), False),  # the meter measures the gas
    ],
)
def test_the_gas_rates_are_asked_for_a_gas_boiler_only(
    source: str | None, signals: tuple[str, ...], rates: bool
) -> None:
    """Decision 7: gas per hour at minimum and maximum power — a gas boiler's, or one whose fuel
    is not said; I8 (decision E1): with the modulation they scale, and without a gas meter, in
    m³/h. I15.4: in "Gas and power"; the highest heating setpoint in Heating."""
    from custom_components.vtherm_smart_boiler.config_flow import GAS_POWER, HEATING, panel_schema

    boiler = {"gas_use": True} | ({} if source is None else {"heat_source": source})
    options = {"level": "advanced", "boiler": boiler, "signals": dict.fromkeys(signals, "x")}
    schema = panel_schema(options, GAS_POWER).schema
    shown = {str(m) for m in schema}
    assert ({"gas_at_min_power", "gas_at_max_power"} <= shown) is rates
    assert "max_ch_setpoint" in panel_set(options, HEATING)
    if rates:
        rate = next(v for m, v in schema.items() if str(m) == "gas_at_min_power")
        assert rate.config["unit_of_measurement"] == "m³/h"


@pytest.mark.parametrize(
    ("source", "level", "offered", "rates"),
    [
        ("gas", "advanced", True, True),
        ("lpg", "advanced", True, True),
        ("other", "advanced", True, True),
        (None, "advanced", True, True),  # an entry from before the panels: as a gas boiler
        ("electric", "advanced", True, False),  # its meter an energy meter, no gas rates
        ("oil", "advanced", False, False),
        ("gas", "simple", False, False),
    ],
)
def test_gas_use_is_switched_on_in_the_boiler_step(
    source: str | None, level: str, offered: bool, rates: bool
) -> None:
    """I14.7 (N6): one switch, "Gas use estimates", at the advanced level where its meter can
    apply — off for a new entry. Off: no gas question; on: the gas meter and, for a gas boiler
    with the modulation and no meter, the gas rates, all in the boiler step — the signals step
    asks no gas meter. I15.4: in "Gas and power"."""
    from custom_components.vtherm_smart_boiler.config_flow import GAS_POWER, panel_schema

    def boiler_schema(options: dict[str, Any], answers: dict[str, Any] | None = None) -> Any:
        return panel_schema(options, GAS_POWER, None, answers)

    boiler = {} if source is None else {"heat_source": source}
    options = {"level": level, "boiler": boiler, "signals": {"modulation": "sensor.m"}}
    schema = boiler_schema(options).schema
    fields = {str(m) for m in schema}
    assert ("gas_use" in fields) is offered
    assert not {"gas_meter", "gas_at_min_power", "gas_at_max_power"} & fields
    if not offered:
        return
    switch = next(m for m in schema if str(m) == "gas_use")
    assert switch.default() is False
    on = {str(m) for m in boiler_schema(options, {"gas_use": True}).schema}
    assert "gas_meter" in on
    assert ({"gas_at_min_power", "gas_at_max_power"} <= on) is rates
    metered = {str(m) for m in boiler_schema(options, {"gas_use": True, "gas_meter": "s.g"}).schema}
    assert "gas_meter" in metered
    assert not {"gas_at_min_power", "gas_at_max_power"} & metered  # the meter measures the gas


def test_gas_use_answers_are_stored_and_kept_hidden_when_off() -> None:
    """I14.7: on, the meter is stored as the gas meter signal and the rates as parameters; off,
    their fields go and what was stored is kept (I8 A3), so switching on again brings it back.
    A meter that already feeds another signal is refused."""
    from custom_components.vtherm_smart_boiler.config_flow import GAS_POWER, apply_panel, gas_error

    def apply_boiler(options: dict[str, Any], answer: dict[str, Any]) -> None:
        apply_panel(options, GAS_POWER, answer)

    options: dict[str, Any] = {
        "level": "advanced",
        "boiler": {"heat_source": "gas"},
        "signals": {"flame": "binary_sensor.f", "modulation": "sensor.m"},
    }
    answer = {"gas_use": True, "gas_meter": "sensor.gas"}
    assert gas_error(options, answer | {"gas_meter": "sensor.m"}) == {
        "gas_meter": "gas_meter_in_another_role"
    }
    assert gas_error(options, answer) == {}
    assert gas_error(options, {"gas_use": False, "gas_meter": "sensor.m"}) == {}
    apply_boiler(options, answer | {"gas_at_min_power": 0.4, "gas_at_max_power": 2.5})
    assert options["boiler"]["gas_use"] is True
    assert options["signals"]["gas_meter"] == "sensor.gas"
    assert "gas_at_min_power" not in options.get("parameters", {})  # hidden with a meter
    apply_boiler(options, {"gas_use": False})
    assert options["boiler"]["gas_use"] is False
    assert options["signals"]["gas_meter"] == "sensor.gas"  # kept, hidden
    apply_boiler(options, {"gas_use": True})  # on again, the meter field emptied
    assert "gas_meter" not in options["signals"]


async def test_the_gas_switch_reveals_its_fields_in_the_form(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.7: in the options, ticking "Gas use estimates" shows the boiler step again with the
    gas meter; saved, the meter is the gas meter signal."""
    entry_id = await create_entry(hass, entities, "advanced")
    gas = {"device_class": "gas", "unit_of_measurement": "m³"}
    hass.states.async_set("sensor.gas", "1000", gas)
    flow = hass.config_entries.options
    menu = await flow.async_init(entry_id)
    result = await flow.async_configure(menu["flow_id"], {"next_step_id": "gas_power"})
    assert "gas_meter" not in {str(m) for m in result["data_schema"].schema}
    result = await flow.async_configure(result["flow_id"], {"gas_use": True})
    assert result["step_id"] == "gas_power"  # shown again with its fields
    assert "gas_meter" in {str(m) for m in result["data_schema"].schema}
    result = await flow.async_configure(
        result["flow_id"], {"gas_use": True, "gas_meter": "sensor.gas"}
    )
    assert result["type"] is FlowResultType.MENU
    result = await flow.async_configure(result["flow_id"], {"next_step_id": "save"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    options = hass.config_entries.async_get_entry(entry_id).options
    assert options["signals"]["gas_meter"] == "sensor.gas"
    assert options["boiler"]["gas_use"] is True


# --- I8.6: the boiler's and the monitor's fields where they can work (decisions E1, E4) -------


@pytest.mark.parametrize(
    ("options", "shown", "hidden"),
    [
        ({}, {"boiler_min_power"}, {"boiler_max_power", "modulation_scale", "bypass"}),
        (
            {"signals": {"modulation": "s.m"}},
            {"boiler_max_power", "modulation_scale", "max_ch_setpoint"},
            {"bypass"},
        ),
        ({"signals": {"pump_running": "b.p"}}, {"bypass"}, {"boiler_max_power"}),
        ({"signals": {"ch_active": "b.c"}}, {"bypass"}, set()),
        ({"boiler": {"connection": "relay"}}, set(), {"max_ch_setpoint"}),
        ({"control": {"write_path": "relay"}}, set(), {"max_ch_setpoint"}),  # before the question
    ],
    ids=["nothing", "modulation", "pump", "heating_active", "relay", "relay_path"],
)
def test_the_boiler_step_shows_a_field_where_it_can_work(
    options: dict[str, Any], shown: set[str], hidden: set[str]
) -> None:
    """Decision E1: the minimum power always; the maximum and the modulation's meaning with a
    modulation signal; the highest heating setpoint but for a relay; the bypass with a pump or
    heating-active signal, which the low-flow warning reads. I15.4: in Heating and in "Gas and
    power"."""
    from custom_components.vtherm_smart_boiler.config_flow import GAS_POWER, HEATING

    fields = panel_set({"level": "advanced"} | options, HEATING, GAS_POWER)
    assert "boiler_min_power" in fields
    assert shown <= fields
    assert not hidden & fields


@pytest.mark.parametrize(
    ("options", "shown"),
    [
        ({"level": "simple", "signals": {"flame": "b.f", "failed_ignitions": "s.u"}}, set()),
        ({"signals": {}}, set()),
        ({"signals": {"flame": "b.f"}}, {"anti_cycling_min"}),
        ({"signals": {"flame": "b.f"}, "boiler": {"heat_source": "electric"}}, set()),
        ({"signals": {"failed_ignitions": "s.u"}}, {"ignition_tries"}),
        ({"signals": {"flame_losses": "s.l"}}, {"ignition_tries"}),
    ],
    ids=["simple", "nothing", "flame", "electric", "failed_starts", "flame_losses"],
)
def test_the_boilers_facts_show_where_their_alarm_works(
    options: dict[str, Any], shown: set[str]
) -> None:
    """The owner's decision of 2026-11-30, at the advanced level: the anti-cycling time with the
    flame mapped on a boiler that burns fuel — the starts alarm counts its starts; the ignition
    tries with one of the boiler's own ignition counters, which the alarm judges by. I15.4: in
    "Faults and safety"."""
    from custom_components.vtherm_smart_boiler.config_flow import FAULTS

    fields = panel_set({"level": "advanced"} | options, FAULTS)
    assert {"anti_cycling_min", "ignition_tries"} & fields == shown


def test_the_boilers_facts_are_set_dropped_kept_hidden_and_shown_when_unreadable() -> None:
    """A fact shown is set, or dropped where emptied; one hidden — its signal gone — is kept
    (A3); a stored one the options cannot take is shown to be fixed, in "Faults and safety"
    (I15.4). They are facts: "restore defaults" keeps them, and at the simple level they count as
    a hidden advanced setting."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    options: dict[str, Any] = {
        "level": "advanced",
        "signals": {"flame": "b.f", "failed_ignitions": "s.u"},
    }
    counter = {"failed_ignitions": "s.u"}
    flow.apply_panel(
        options, flow.FAULTS, counter | {"anti_cycling_min": 7.0, "ignition_tries": 5.0}
    )
    assert options["boiler"] == {"anti_cycling_min": 7.0, "ignition_tries": 5.0}
    assert EntryConfig.from_options(options).monitor.alarms.ignition_tries == 5
    flow.apply_panel(options, flow.FAULTS, counter | {"anti_cycling_min": 7.0})  # tries emptied
    assert options["boiler"] == {"anti_cycling_min": 7.0}
    options["signals"] = {}
    flow.apply_panel(options, flow.FAULTS, {})  # hidden now: kept
    assert options["boiler"] == {"anti_cycling_min": 7.0}
    simple = options | {"level": "simple"}
    assert flow.has_hidden_advanced(simple)
    flow.restore_advanced_defaults(simple)
    assert simple["boiler"] == {"anti_cycling_min": 7.0}
    broken = {"level": "simple", "boiler": {"ignition_tries": 2.5}}
    assert "ignition_tries" in panel_set(broken, flow.FAULTS)
    assert flow.validate_problem(broken) == ("invalid_boiler", "ignition_tries")
    assert flow.problem_step("invalid_boiler", "ignition_tries") == "faults"


def test_a_hidden_boiler_value_is_kept_and_an_unreadable_one_shown() -> None:
    """Decision A3: a value whose field is hidden is kept at the save — the maximum power and
    the gas rates without a modulation signal; an emptied shown field goes. A stored value the
    options cannot take is shown, hidden or not, to be fixed — the gas rates as a pair. I15.4:
    each kept by the panel that does not ask it — the highest setpoint is Heating's."""
    from custom_components.vtherm_smart_boiler.config_flow import GAS_POWER, HEATING, apply_panel

    params = {
        "boiler_min_power": 4.0,
        "boiler_max_power": 24.0,
        "gas_at_min_power": 0.4,
        "gas_at_max_power": 2.5,
        "max_ch_setpoint": 80,
    }
    options: dict[str, Any] = {
        "level": "advanced",
        "boiler": {"modulation_scale": "capacity"},
        "parameters": dict(params),
    }
    apply_panel(options, GAS_POWER, {"boiler_min_power": 5.0})
    assert options["parameters"] == params | {"boiler_min_power": 5.0}  # Heating's kept
    apply_panel(options, HEATING, {})  # the highest setpoint shown, emptied
    kept = {k: v for k, v in params.items() if k != "max_ch_setpoint"}
    assert options["parameters"] == kept | {"boiler_min_power": 5.0}
    assert options["boiler"] == {"modulation_scale": "capacity"}
    broken = {"level": "simple", "parameters": {"gas_at_max_power": 9999.0}}
    fields = panel_set(broken, GAS_POWER)
    assert {"gas_at_min_power", "gas_at_max_power"} <= fields
    assert "boiler_max_power" not in fields


@pytest.mark.parametrize(
    ("options", "shown"),
    [
        ({}, set()),
        ({"signals": {"flame": "b.f", "return": "s.r"}}, set()),
        ({"signals": {"flue_gas": "s.fg"}}, {"flue_gas_warning", "flue_gas_alarm"}),
        ({"signals": {"flue_gas": "s.fg"}, "boiler": {"condensing": False}}, set()),
    ],
    ids=["nothing", "flame_and_return", "flue_gas", "not_condensing"],
)
def test_the_faults_panel_asks_the_flue_gas_limits_where_they_work(
    options: dict[str, Any], shown: set[str]
) -> None:
    """I14.14 (the owner's decision of 2026-11-29): the monitor's judgements have their values in
    the code — the condensing return, the short burn, the days of data, the diagnosis's window, the
    start and ignition limits; only the flue-gas limits, which depend on the boiler, are asked,
    for a condensing boiler with a flue-gas sensor — in "Faults and safety" since I15.4."""
    from custom_components.vtherm_smart_boiler.config_flow import FAULTS, MONITOR_KEYS

    fields = panel_set(options | {"level": "advanced"}, FAULTS) & set(MONITOR_KEYS)
    assert fields == shown


def test_the_flue_gas_limits_are_asked_for_a_condensing_boiler_only() -> None:
    """Decision 7: the flue-gas alarm judges a condensing boiler only — its limits are not asked
    for any other, and a stored one is kept for when it is condensing again. I7: and only with
    a flue-gas sensor mapped. I15.4: in "Faults and safety"."""
    from custom_components.vtherm_smart_boiler.config_flow import FAULTS, apply_panel

    limits = {"flue_gas_warning", "flue_gas_alarm"}
    sensor = {"level": "advanced", "signals": {"flue_gas": "sensor.flue"}}
    assert limits <= panel_set(sensor | {"boiler": {"condensing": True}}, FAULTS)
    assert limits <= panel_set(sensor, FAULTS)
    assert not limits & panel_set({"level": "advanced", "boiler": {"condensing": True}}, FAULTS)
    other = sensor | {"boiler": {"condensing": False}, "monitor": {"flue_gas_warning": 70}}
    assert not limits & panel_set(other, FAULTS)
    apply_panel(other, FAULTS, {"flue_gas": "sensor.flue"})
    assert other["monitor"] == {"flue_gas_warning": 70}


async def test_the_signals_hint_adds_the_heat_sources(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 7: an electric boiler's hint says to map its heating elements as the flame,
    after the connection's own."""
    result = await start_setup(hass, "other_entity", "full", source="electric")
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    hint = result["description_placeholders"]["hint"]
    assert hint.startswith("Pick what the device shows")
    assert "Electric boiler: map the heating elements" in hint


async def test_an_electric_boiler_gets_no_unstable_ignition_alarm(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 7: an electric boiler's elements have no ignition — its unstable-ignition
    feature is inactive, naming why, and its alarm is not created; a gas boiler keeps it."""
    from custom_components.vtherm_smart_boiler.core.signal_check import (
        FUEL_BURNER,
        Feature,
        FeatureStatus,
    )

    for source, inactive in (("electric", True), ("gas", False)):
        options = {
            "signals": {"flame": entities["flame"], "flow": entities["flow"]},
            "boiler": {
                "connection": "read_only",
                "control_mode": "monitor",
                "heat_source": source,
                "type": "single",
                "condensing": source != "electric",
            },
        }
        entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        state = entry.runtime_data.configured_features()[Feature.UNSTABLE_IGNITION]
        assert (state.status is FeatureStatus.INACTIVE) is inactive, source
        if inactive:
            assert state.missing == (FUEL_BURNER,)
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


# --- I6.5: the MQTT topics, and freshness 0 (decision 9) ---------------------------------------


@pytest.mark.parametrize(
    ("connection", "answers", "stored"),
    [
        (
            "otgw_mqtt",
            {"mqtt_top": " OTGW ", "mqtt_node": "otgw-1"},
            {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"},
        ),
        ("ems_esp", {"ems_esp_base": "ems-esp"}, {"ems_esp_base": "ems-esp"}),
    ],
)
async def test_an_mqtt_connection_asks_its_topics(
    hass: HomeAssistant, connection: str, answers: dict[str, str], stored: dict[str, str]
) -> None:
    """Decision 9, in the "Boiler interface" item of the setup (I8, decision D2): with the OTGW
    firmware over MQTT or EMS-ESP, the topics it publishes under — EMS-ESP's base "ems-esp"
    unless given — asked with monitoring only too; one with a wildcard is refused; spaces
    around a level go. Stored once, with the connection."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    answer = {"connection": connection, "heat_source": "gas", "type": "single"}
    result = await step(hass, result, answer)
    assert result["step_id"] == "mode"
    result = await step(hass, result, {"control_mode": "monitor"})
    result = await configure(hass, result, {"name": "Boiler", "level": "simple"})
    assert "interface" in result["menu_options"]
    result = await configure(hass, result, {"next_step_id": "interface"})
    if connection == "ems_esp":
        assert form_default(result, "ems_esp_base") == "ems-esp"
    else:
        assert form_default(result, "mqtt_top") == "OTGW"
        assert form_default(result, "mqtt_node") is None
    assert "topology" not in {str(m) for m in result["data_schema"].schema}  # monitoring only
    key = next(iter(answers))
    refused = await configure(hass, result, answers | {key: "OTGW/#"})
    assert refused["errors"] == {key: "mqtt_topic_invalid"}
    result = await configure(hass, refused, answers)
    assert result["type"] is FlowResultType.MENU
    result = await walk_panels(hass, await through_menu(hass, result), {})
    result = await step(hass, result, {"control": "unmixed_shared"})  # no zone: no question
    assert result["type"] is FlowResultType.CREATE_ENTRY
    boiler = result["options"]["boiler"]
    assert {k: boiler[k] for k in stored} == stored
    await hass.async_block_till_done()


def test_the_topics_of_a_connection_no_longer_chosen_go() -> None:
    """A connection changed away from MQTT keeps no topics of it; the interface offers the
    topics the writes use — a control section's own (a hand edit) first, then the
    connection's — and its save leaves one copy, with the connection (I8.4b)."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_connection,
        apply_interface,
        interface_schema,
    )

    options: dict[str, Any] = {
        "boiler": {"connection": "otgw_mqtt", "mqtt_top": "GW", "mqtt_node": "n1"},
        "control": {"write_path": "otgw_mqtt", "mqtt_node": "from-control"},
    }
    shown = {
        str(m): m.default()
        for m in interface_schema(options).schema
        if str(m) in ("mqtt_top", "mqtt_node")
    }
    assert shown == {"mqtt_top": "GW", "mqtt_node": "from-control"}  # what the writes use
    apply_interface(
        options, {"mqtt_top": "GW", "mqtt_node": "n2", "topology": "gateway_standalone"}, []
    )
    assert options["boiler"]["mqtt_node"] == "n2"
    assert "mqtt_node" not in options["control"]
    apply_connection(options, {"connection": "esphome", "heat_source": "gas", "type": "single"})
    assert "mqtt_top" not in options["boiler"]
    assert "mqtt_node" not in options["boiler"]


# --- I6.6a: control set up in the setup (decision 11) -----------------------------------------


async def test_full_control_is_set_up_in_the_setup_and_starts_off(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Decision 11: with full control chosen, the setup goes through the "Boiler interface"
    item and the control steps; the entry is made with its control section, the control switch
    off, and its first start writes nothing and raises no "state cannot be read" notice."""
    from homeassistant.helpers import issue_registry as ir

    loaded_gateway(hass, "living_room_gw")
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    called: list[str] = []
    for service in ("set_control_setpoint", "set_central_heating_ovrd"):
        hass.services.async_register(
            "opentherm_gw", service, lambda call, name=service: called.append(name)
        )
    result = await start_setup(hass, "opentherm_gw", "full")
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    result = await walk_panels(hass, result, {"flame": entities["flame"], "flow": entities["flow"]})
    # I12.11: the only circuit takes every room VT hands over — no room field.
    result = await step(hass, result, {"control": "unmixed_shared"})
    # The topology and the terminals: the "Boiler interface" item, answered on the way
    # (``through_menu``); the one gateway taken without asking (I8, decision D2); the path the
    # connection's (B7). I8.5b: the control step asks nothing — the read-back is a boiler
    # signal, and its absence is said where it is asked: Heating (I15.4).
    assert result["step_id"] == "heating"
    assert result["errors"] == {"base": "confirmed_entity_missing"}
    signals = {"flame": entities["flame"], "flow": entities["flow"]}
    for data in (
        signals | {"ch_setpoint": "sensor.gw_control_setpoint"},
        {"hard_min": 25, "hard_max": 65},
        {"write_ignored": "info"},
    ):
        result = await step(hass, result, data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.options["control"]["write_path"] == "opentherm_gw"
    assert entry.options["control"]["gateway_id"] == "living_room_gw"
    assert entry.options["control"]["topology"] == "gateway_with_thermostat"
    # I14.12 (the owner's decision of 2026-11-30): the curve's default, stored at the entry's
    # making — radiators here: 1.2; the Boiler page changes it.
    assert entry.options["control"]["curve"] == {"slope": 1.2, "shift": 0.0}
    assert "design_outdoor" not in entry.options.get("parameters", {})  # I14.11: none asked
    switch = control_switch(hass, entry.entry_id)
    assert switch is not None
    assert hass.states.get(switch).state == "off"
    assert called == []  # nothing held, nothing handed back
    issue_id = f"control_state_unreadable_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_monitoring_only_skips_the_control_steps(hass: HomeAssistant) -> None:
    """Decision 11's negative: monitoring only (or room values until 0.3) goes from the last
    section to the entry, with no control section."""
    result = await start_setup(hass, "opentherm_gw", "monitor")
    result = await step(hass, result, {"name": "Boiler", "level": "simple"})
    result = await walk_panels(hass, result, {})
    result = await step(hass, result, {"control": "unmixed_shared"})  # no zone: no question
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "control" not in result["options"]
    await hass.async_block_till_done()


# --- I14.11: the curve by slope and shift; the curve step names the other water limits ---------


async def control_entry(
    hass: HomeAssistant, entities: dict[str, str], level: str, **curve: float
) -> str:
    """An entry with the gateway's control set up through the options, its curve entered on
    the Boiler page (I14.12)."""
    loaded_gateway(hass, "living_room_gw")
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, level, ("living",))
    result = await to_control_curve(hass, entry_id)
    result = await options_step(hass, result, {"hard_min": 25, "hard_max": 65})
    while result["type"] is not FlowResultType.CREATE_ENTRY:  # the advanced level's steps
        result = await options_step(hass, result, {})
    await hass.async_block_till_done()
    result = await page_save(hass, entry_id, {"slope": 0.9, **curve})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    return entry_id


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_curve_is_its_slope_and_shift(
    hass: HomeAssistant, entities: dict[str, str], level: str
) -> None:
    """I14.11 (the owner's notes 14, 16, 17): the curve is its slope and shift, at both levels —
    no design point, room temperature, bend or fallback setpoint; the slope has no default, the
    shift none but 0; stored as asked, and what control's curve is: the water at 20 °C outdoors
    is 20 °C plus the shift, rising by the slope per degree colder on average down to −15 °C,
    gently bent (``CURVE_BEND``). I14.12: the Boiler page's form asks them — the settings'
    "Heating curve" item no longer does."""
    from custom_components.vtherm_smart_boiler.core.curve import curve_of

    entry_id = await control_entry(hass, entities, level, shift=-2.5)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry.options["control"]["curve"] == {"slope": 0.9, "shift": -2.5}
    assert "design_outdoor" not in entry.options.get("parameters", {})
    config = EntryConfig.from_options(entry.options)
    curve = config.control.loop.control.curve
    assert curve == curve_of(0.9, -2.5)
    assert curve.flow(20.0) == pytest.approx(17.5)
    # 20 − 2.5 + 0.9 · 35 · (20/35)^(1/1.2): the fixed mild bend, above the straight 35.5 °C
    assert curve.flow(0.0) == pytest.approx(37.26, abs=0.01)
    result = await to_control_curve(hass, entry_id)
    fields = {str(m) for m in result["data_schema"].schema}
    assert "hard_min" in fields
    assert not {"comfort_correction", "comfort_correction_max_k"} & fields  # I22: not offered
    gone = {"design_outdoor", "design_flow", "room", "room_mode", "room_excluded", "exponent"}
    assert not (gone | {"offset", "fallback_setpoint", "slope", "shift"}) & fields
    hass.config_entries.options.async_abort(result["flow_id"])
    from custom_components.vtherm_smart_boiler import config_flow as flow

    page = flow.page_schema(entry.options)
    assert {"slope", "shift"} <= {str(m) for m in page.schema}
    assert control_chain.form_values({"data_schema": page}) | {} == {
        "slope": 0.9, "shift": -2.5,  # as stored
        **({"ramp_k_per_min": 1.0, "decision_interval_min": 5.0} if level == "advanced" else {}),
    }  # fmt: skip
    empty = flow.page_schema({**entry.options, "control": {"write_path": "opentherm_gw"}})
    assert flow._schema_defaults(empty)["shift"] == 0  # the slope: the one a save stored


async def test_there_is_no_building_section(hass: HomeAssistant, entities: dict[str, str]) -> None:
    """I14.11 (the owner's note 8): the Building section is gone at both levels — its design
    load, design outdoor temperature and heating threshold are measured, or not asked."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    entry_id = await create_entry(hass, entities, "advanced", ("living",), "read_only")
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "building" not in menu["menu_options"]
    hass.config_entries.options.async_abort(menu["flow_id"])
    assert "building" not in flow.SmartBoilerConfigFlow.SECTIONS
    assert not hasattr(flow, "building_parameter_keys")
    assert not hasattr(flow, "has_curve")


@pytest.mark.parametrize(
    ("parameters", "circuit", "shown"),
    [
        ({}, {}, ("—", "—")),
        ({"max_ch_setpoint": 75.0}, {"max_flow": 45.0}, ("75 °C", "45 °C")),
        ({"max_ch_setpoint": 80.5}, {"max_flow": "hot"}, ("80.5 °C", "—")),
    ],
)
async def test_the_curve_step_names_the_other_water_limits(
    hass: HomeAssistant,
    entities: dict[str, str],
    parameters: dict[str, Any],
    circuit: dict[str, Any],
    shown: tuple[str, str],
) -> None:
    """Decision 10 of I6: the curve step says what else caps the water — the boiler's maximum
    heating setpoint and the highest water temperature of the circuits fed straight from the
    boiler (the lowest entered; I8.8), as entered, "—" where not."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    options = {"parameters": parameters, "circuits": [{"id": "main", **circuit}]}
    assert flow.water_limits(options) == {"boiler_max": shown[0], "circuit_max": shown[1]}
    assert flow.water_limits({}) == {"boiler_max": "—", "circuit_max": "—"}
    floor = {"id": "floor", "control": "separate", "max_flow": 40}
    mixed_first = [floor, {"id": "main", **circuit}]
    assert flow.water_limits({"circuits": mixed_first})["circuit_max"] == shown[1]
    loaded_gateway(hass, "living_room_gw")
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await to_control_curve(hass, entry_id)
    placeholders = result["description_placeholders"]
    assert {k: placeholders[k] for k in ("boiler_max", "circuit_max")} == {
        "boiler_max": "—",
        "circuit_max": "—",
    }


def test_the_curve_section_holds_its_slope_and_shift_only() -> None:
    """I14.11: the curve's answers store its slope and shift, nothing else — no room, Auto or
    Manual, nor the rooms Auto left out (G11 D, gone); none of them is a hidden advanced
    setting, the same at both levels. I14.12: the Boiler page's form stores them; the
    "Heating curve" item keeps the stored curve as it is."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    options: dict[str, Any] = {
        "level": "advanced",
        "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
        "control": {"write_path": "opentherm_gw", "curve": {"room_mode": "auto"}},
    }
    flow.apply_page(options, {"slope": 1.2, "shift": 0.5, "room": 21})
    assert options["control"]["curve"] == {"slope": 1.2, "shift": 0.5}
    flow.apply_control_curve(options, {"slope": 2.0, "hard_min": 25})
    assert options["control"]["curve"] == {"slope": 1.2, "shift": 0.5}
    assert options["control"]["hard_min"] == 25
    stored = {"level": "simple", "control": {"write_path": "opentherm_gw", **options["control"]}}
    assert not flow.has_hidden_advanced(stored)
    simple = {str(m) for m in flow.control_curve_schema({}).schema}
    advanced = {str(m) for m in flow.control_curve_schema({"level": "advanced"}).schema}
    assert simple == advanced


# --- I7: a menu of sections, saved once, as in Versatile Thermostat ---------------------------


async def configure(hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any]):
    """One answer in the setup, the menu returned as it comes."""
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


async def test_the_setup_menu_shows_what_applies_and_creates_once_all_is_confirmed(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I7, decisions 1 and 2: after the first panels, the name and the level, the menu — the
    sections that apply, in the wizard's order, then "Configuration incomplete" naming what the
    entry needs, which opens the first of it; I14.4: "Create" once those are confirmed — the
    boiler interface, its signals, the boiler — beside "Configuration incomplete", which goes on
    to the sections that may wait; once every section shown has been confirmed, "Create"
    alone."""
    result = await start_setup(hass)  # read only, monitoring only: no control section
    result = await configure(hass, result, {"name": "My boiler", "level": "simple"})
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "menu"
    # I12.11: no zones' question — the rooms are VT's. I15.4: "General" first, the boiler's
    # panels that apply — no hot water, no wired thermostat at this level —, the mode with
    # control.
    assert result["menu_options"] == [
        "name", "connection", "heating", "faults", "gas_power", "circuit_1", "mode", "incomplete",
    ]  # fmt: skip
    assert result["description_placeholders"]["state"] == (
        "Still to confirm: Heating, Faults and safety, Gas and power."
    )
    assert result["description_placeholders"]["guide"].endswith("#12-options-and-risks")  # I15.5
    result = await configure(hass, result, {"next_step_id": "circuit_1"})  # in any order
    result = await configure(hass, result, {"control": "unmixed_shared"})
    assert result["type"] is FlowResultType.MENU
    assert "zones" not in result["menu_options"]
    result = await configure(hass, result, {"next_step_id": "incomplete"})
    assert result["step_id"] == "heating"  # the first left
    result = await configure(hass, result, {"flame": entities["flame"], "flow": entities["flow"]})
    for panel in ("faults", "gas_power"):
        result = await configure(hass, result, {"next_step_id": panel})
        result = await configure(hass, result, {})
    assert result["menu_options"][-1] == "finish"
    assert result["description_placeholders"]["state"] == (
        "Every section is confirmed: choose “Create”."
    )
    result = await configure(hass, result, {"next_step_id": "finish"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "My boiler"
    assert result["options"]["signals"] == {"flame": entities["flame"], "flow": entities["flow"]}
    await hass.async_block_till_done()


async def test_the_setup_says_to_reload_vt_once_where_it_has_handed_nothing_over(
    hass: HomeAssistant, entities: dict[str, str], zones: FakeZones
) -> None:
    """I12.11 (gap 18), I14.4: VT hands its thermostats over only when it starts them — at a
    first installation while VT runs, none has come. The dialog after "Create" says to reload
    VT once then, and only then: Home Assistant's registry lists VT climates and none was
    handed over in this run."""
    from homeassistant.helpers import entity_registry as er

    from custom_components.vtherm_smart_boiler.vtherm_link import HANDED_OVER_KEY

    async def created() -> dict[str, Any]:
        result = await start_setup(hass)
        result = await configure(hass, result, {"name": "Boiler", "level": "simple"})
        for section, answer in (
            ("heating", {"flame": entities["flame"], "flow": entities["flow"]}),
            ("faults", {}),
            ("gas_power", {}),
        ):
            result = await configure(hass, result, {"next_step_id": section})
            result = await configure(hass, result, answer)
        assert result["menu_options"][-1] == "finish"
        result = await configure(hass, result, {"next_step_id": "finish"})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.config_entries.async_remove(result["result"].entry_id)
        await hass.async_block_till_done()
        return result

    assert (await created())["description"] is None  # VT handed its thermostats over
    zones.withdraw()
    hass.data.pop(HANDED_OVER_KEY)
    assert (await created())["description"] == "reload_vt"
    for entity_id in zones.entities.values():  # VT without thermostats: nothing to reload
        er.async_get(hass).async_remove(entity_id)
    assert (await created())["description"] is None


async def test_the_setup_may_leave_sections_for_later_and_a_repair_leads_to_them(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.4: "Create" once the interface, the signals and the boiler are confirmed; the
    sections left — here the circuit — are kept in the options, a repair says the setup is not
    finished, and the options' menu names them. Confirmed there and saved, they are no longer
    left, and the repair goes."""
    from homeassistant.helpers import issue_registry as ir

    result = await start_setup(hass)
    result = await configure(hass, result, {"name": "Boiler", "level": "simple"})
    for section, answer in (
        ("heating", {"flame": entities["flame"], "flow": entities["flow"]}),
        ("faults", {}),
        ("gas_power", {}),
    ):
        result = await configure(hass, result, {"next_step_id": section})
        result = await configure(hass, result, answer)
    assert result["menu_options"][-2:] == ["incomplete", "finish"]
    assert result["description_placeholders"]["state"].endswith("Heating circuits.")
    result = await configure(hass, result, {"next_step_id": "finish"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.options["setup_left"] == ["circuit"]
    await hass.async_block_till_done()
    registry = ir.async_get(hass)
    issue_id = f"setup_unfinished_{entry.entry_id}"
    assert registry.async_get_issue(DOMAIN, issue_id) is not None
    flow = hass.config_entries.options
    menu = await flow.async_init(entry.entry_id)
    assert "Heating circuits" in menu["description_placeholders"]["changes"]
    result = await flow.async_configure(menu["flow_id"], {"next_step_id": "save"})
    await hass.async_block_till_done()
    assert entry.options["setup_left"] == ["circuit"]  # saved, not confirmed: still left
    assert registry.async_get_issue(DOMAIN, issue_id) is not None
    menu = await flow.async_init(entry.entry_id)
    result = await flow.async_configure(menu["flow_id"], {"next_step_id": "circuit_1"})
    answer = {"control": "unmixed_shared", "unmixed_underfloor": "no"}
    result = await flow.async_configure(result["flow_id"], answer)
    if result["type"] is not FlowResultType.MENU:  # a revealed field: shown again
        result = await flow.async_configure(result["flow_id"], answer)
    assert result["type"] is FlowResultType.MENU
    result = await flow.async_configure(result["flow_id"], {"next_step_id": "save"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert "setup_left" not in entry.options
    assert registry.async_get_issue(DOMAIN, issue_id) is None


async def test_the_setup_menu_follows_the_mode_and_keeps_the_answers(
    hass: HomeAssistant,
) -> None:
    """I7: the connection and the name, opened again from the menu, show their answers; the
    connection returns to the menu — the mode it keeps is one it can do (I8, decision D1). Full
    control chosen in the mode's own item adds the control section at once, left to confirm;
    the advanced level adds the monitor's."""
    result = await start_setup(hass, "other_entity", "monitor")
    result = await configure(hass, result, {"name": "My boiler", "level": "simple"})
    assert "control" not in result["menu_options"]
    result = await configure(hass, result, {"next_step_id": "connection"})
    assert form_default(result, "connection") == "other_entity"
    answers = {"connection": "other_entity", "heat_source": "gas", "type": "single"}
    result = await configure(hass, result, answers)
    assert result["step_id"] == "menu"
    result = await configure(hass, result, {"next_step_id": "mode"})
    assert form_default(result, "control_mode") == "monitor"
    result = await configure(hass, result, {"control_mode": "full"})
    # W33: a control mode picked shows the form again with the outdoor cut-off.
    result = await control_chain.cutoff_round(
        partial(configure, hass), result, {"control_mode": "full"}
    )
    assert result["type"] is FlowResultType.MENU
    # I8 (decision H): control's items — the device, the curve, the behaviour at this level;
    # I15.4: the mode among them.
    items = ["control", "mode", "control_curve", "control_behaviour"]
    assert result["menu_options"][-5:] == [*items, "incomplete"]
    result = await configure(hass, result, {"next_step_id": "name"})
    assert form_default(result, "name") == "My boiler"
    assert form_default(result, "level") == "simple"
    result = await configure(hass, result, {"name": "My boiler", "level": "advanced"})
    # No building (I14.11); W32 (R1): no alarm item either, with no reaction to offer.
    assert result["menu_options"][-5:] == [*items, "incomplete"]
    assert "control_alarms" not in result["menu_options"]
    # I14.4: the entry needs its interface first; the sections that may wait come after.
    assert result["description_placeholders"]["state"] == (
        "Still to confirm: Boiler interface, Heating, Faults and safety, Gas and power, "
        "Wired thermostat."
    )


async def test_the_setup_menu_names_a_problem_to_fix(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I7: every section confirmed and a problem the check finds — the menu names its section,
    "Configuration incomplete" opens it with the error; fixed, "Create"."""
    result = await start_setup(hass)
    result = await configure(hass, result, {"name": "Boiler", "level": "advanced"})
    flue_gas = {"flue_gas": entities["flue_gas"]}
    for section, answer in (
        ("heating", {"flame": entities["flame"]}),
        # The flue gas reveals its limits (I7): shown again with them, then out of order.
        ("faults", flue_gas),
        ("gas_power", {}),  # no modulation: nothing more it asks (I8, E1)
        ("wired_thermostat", {}),
        ("circuit_1", {"control": "unmixed_shared"}),  # no zone: no zones' question (I8, F5)
    ):
        result = await configure(hass, result, {"next_step_id": section})
        result = await configure(hass, result, answer)
        if section == "faults":
            out_of_order = {"flue_gas_warning": 90.0, "flue_gas_alarm": 80.0}
            result = await configure(hass, result, flue_gas | out_of_order)
    assert result["menu_options"][-1] == "incomplete"
    assert result["description_placeholders"]["state"] == (
        "To fix before creating: Faults and safety."
    )
    result = await configure(hass, result, {"next_step_id": "incomplete"})
    assert result["step_id"] == "faults"
    assert result["errors"]
    result = await configure(
        hass, result, flue_gas | {"flue_gas_warning": 85.0, "flue_gas_alarm": 100.0}
    )
    assert result["menu_options"][-1] == "finish"
    result = await configure(hass, result, {"next_step_id": "finish"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_the_menu_speaks_home_assistants_language(hass: HomeAssistant) -> None:
    """I7: the menu names the sections left in Home Assistant's language; I15.5: it links the
    user guide in that language."""
    hass.config.language = "pl"
    result = await start_setup(hass)
    result = await configure(hass, result, {"name": "Kocioł", "level": "simple"})
    assert result["description_placeholders"]["state"] == (
        "Do zatwierdzenia: Ogrzewanie, Usterki i bezpieczeństwo, Gaz i moc."
    )
    assert result["description_placeholders"]["guide"].endswith(
        "/docs/pl/user-guide/user-guide.md#12-opcje-i-ryzyko"
    )


async def test_the_options_menu_shows_what_applies_and_closing_keeps_nothing(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I7, decisions 2 and 3: an entry from before the control mode offers control as before;
    monitoring only chosen, no control set up — no control; the advanced level, every circuit's
    item (no building since I14.11). I15.4: "General" — the level — first, the boiler's panels
    that apply, the mode among control's items, "Save and finish" last; no freshness, no Boiler
    page in the sidebar. The connection and the mode are items of their own; a connection whose
    entry stored no mode asks it at once (I8, D1). The menu names what changed; closing the
    window saves nothing."""
    entry_id = await _entry(hass, _rich_options(entities))
    before = copy.deepcopy(dict(hass.config_entries.async_get_entry(entry_id).options))
    menu = await hass.config_entries.options.async_init(entry_id)
    assert menu["menu_options"] == [
        "level_hidden", "connection", "heating", "hot_water", "faults", "gas_power",
        "circuit_1", "control", "mode", "save",
    ]  # fmt: skip
    configure = hass.config_entries.options.async_configure
    result = await configure(menu["flow_id"], {"next_step_id": "connection"})
    answers = {"connection": "read_only", "heat_source": "gas", "type": "single"}
    result = await configure(result["flow_id"], answers)
    result = await configure(result["flow_id"], {"control_mode": "monitor"})
    assert "control" not in result["menu_options"]
    result = await configure(result["flow_id"], {"next_step_id": "level_hidden"})
    result = await configure(result["flow_id"], {"level": "advanced"})
    assert result["menu_options"][0] == "level"
    assert result["menu_options"][-3:] == ["add_circuit", "mode", "save"]
    assert not {"building", "sidebar", "freshness"} & set(result["menu_options"])
    assert result["description_placeholders"]["changes"] == (
        "Unsaved changes: Connection and boiler type, Control mode, General."
    )
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    assert dict(hass.config_entries.async_get_entry(entry_id).options) == before


async def test_a_change_undone_is_no_change(hass: HomeAssistant, entities: dict[str, str]) -> None:
    """I7: a section changed and set back as it was — the menu says nothing is unsaved."""
    entry_id = await _entry(hass, _rich_options(entities) | {"weather": None})  # as the step has it
    configure = hass.config_entries.options.async_configure
    menu = await hass.config_entries.options.async_init(entry_id)
    pressure = {"pressure": entities["pressure"]}
    result = await configure(menu["flow_id"], {"next_step_id": "faults"})
    result = await configure(result["flow_id"], pressure)
    result = await configure(result["flow_id"], pressure)  # its limits revealed (I7), empty
    assert result["description_placeholders"]["changes"] == ("Unsaved changes: Faults and safety.")
    result = await configure(result["flow_id"], {"next_step_id": "faults"})
    result = await configure(result["flow_id"], {})
    assert result["description_placeholders"]["changes"] == "No unsaved changes."


async def test_the_options_save_once_with_one_reload(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I7, decision 1: two sections changed, then "Save and finish" — both saved together, the
    integration reloaded once."""
    options = _rich_options(entities)
    with_flue = options["signals"] | {"flue_gas": entities["flue_gas"]}
    entry_id = await _entry(hass, options | {"level": "advanced", "signals": with_flue})
    configure = hass.config_entries.options.async_configure
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await configure(menu["flow_id"], {"next_step_id": "faults"})
    faults = {"flue_gas": entities["flue_gas"], "pressure": entities["pressure"]}
    faults |= {"flue_gas_warning": 80.0, "flue_gas_alarm": 100.0}
    result = await configure(result["flow_id"], faults)
    result = await configure(result["flow_id"], faults)  # the pressure's limits revealed (I7)
    result = await configure(result["flow_id"], {"next_step_id": "gas_power"})
    result = await configure(result["flow_id"], {"boiler_min_power": 4.0})
    assert result["description_placeholders"]["changes"] == (
        "Unsaved changes: Faults and safety, Gas and power."
    )
    reload = hass.config_entries.async_reload
    with patch.object(hass.config_entries, "async_reload", wraps=reload) as reloaded:
        result = await configure(result["flow_id"], {"next_step_id": "save"})
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert reloaded.call_count == 1
    saved = hass.config_entries.async_get_entry(entry_id).options
    assert saved["monitor"]["flue_gas_warning"] == 80.0
    assert saved["signals"]["pressure"] == entities["pressure"]


async def test_the_limits_come_with_their_sensor_in_the_same_session(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I7, decision 4: without a pressure sensor no pressure limit is asked, and without a
    flue-gas sensor no flue-gas limit; I15.4: in "Faults and safety", beside their sensors —
    mapping one shows its limits in the same form. Unmapped later, the limits stored are kept —
    hidden, judging nothing."""
    entry_id = await create_entry(hass, entities, "advanced")
    configure = hass.config_entries.options.async_configure
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await configure(menu["flow_id"], {"next_step_id": "faults"})
    fields = {str(m) for m in result["data_schema"].schema}
    assert not {"add_water_below", "flue_gas_warning"} & fields
    sensors = {"pressure": entities["pressure"], "flue_gas": entities["flue_gas"]}
    result = await configure(result["flow_id"], sensors)
    assert result["step_id"] == "faults"  # shown again with their limits (A2)
    assert form_default(result, "add_water_below") is None  # now asked, empty
    assert form_default(result, "flue_gas_warning") == 90  # the owner's decision of 2026-11-30
    limits = {"add_water_below": 0.8, "flue_gas_warning": 80, "flue_gas_alarm": 95}
    result = await configure(result["flow_id"], sensors | limits)
    result = await configure(result["flow_id"], {"next_step_id": "save"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    monitor = hass.config_entries.async_get_entry(entry_id).options["monitor"]
    assert (monitor["add_water_below"], monitor["flue_gas_warning"]) == (0.8, 80)
    # The sensors unmapped: the limits hidden, and kept.
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "faults"})
    result = await options_step(hass, result, {})
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "faults"})
    fields = {str(m) for m in result["data_schema"].schema}
    assert not {"add_water_below", "flue_gas_warning"} & fields
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    monitor = hass.config_entries.async_get_entry(entry_id).options["monitor"]
    assert (monitor["add_water_below"], monitor["flue_gas_warning"]) == (0.8, 80)


# --- I13.7: the modulation cap ------------------------------------------------------------------


def test_the_modulation_cap_is_not_offered_for_a_relay_nor_at_the_simple_level() -> None:
    from custom_components.vtherm_smart_boiler.config_flow import control_behaviour_schema

    relay = {"level": "advanced", "control": {"write_path": "relay"}}
    simple = {"level": "simple", "control": {"write_path": "opentherm_gw"}}
    nothing = {"level": "advanced", "control": {}}
    for options in (relay, simple, nothing):
        fields = {str(m) for m in control_behaviour_schema(options).schema}
        assert not fields & {"modulation_cap", "modulation_cap_pct", "modulation_cap_entity"}


def test_hidden_cap_answers_stay_as_stored() -> None:
    """At the simple level the cap's fields are not shown: what is stored stays (I8, A3)."""
    from custom_components.vtherm_smart_boiler.config_flow import apply_control_behaviour

    stored = {"write_path": "opentherm_gw", "modulation_cap": True, "modulation_cap_pct": 40}
    options = {"level": "simple", "control": dict(stored)}
    apply_control_behaviour(options, {"vt_boiler_helper": "input_boolean.vt"})
    assert options["control"] == stored | {"vt_boiler_helper": "input_boolean.vt"}


def test_an_implausible_stored_parameter_is_fixed_on_the_boiler_step() -> None:
    """I14.11: the boiler's are the only parameters entered — a stored one the last check finds
    implausible (a hand edit) is shown where it is asked (I15.4): the highest heating setpoint
    in Heating, any other in "Gas and power"."""
    from custom_components.vtherm_smart_boiler.config_flow import problem_step

    for subject in ("boiler_min_power", "gas_at_max_power", None):
        assert problem_step("implausible_parameter", subject) == "gas_power"
        assert problem_step("invalid_parameters", subject) == "gas_power"
    assert problem_step("implausible_parameter", "max_ch_setpoint") == "heating"


# --- I14.12: the settings' numbers on the Boiler page; VT's thresholds --------------------------


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_pages_numbers_are_in_no_settings_form(
    hass: HomeAssistant, entities: dict[str, str], level: str
) -> None:
    """I14.12 (the owner's decision 1): the curve's slope and shift, the ramp and the decision
    interval are in no settings form and on no menu. The page's own form, opened only by the
    page's save, asks the slope and the shift at both levels, and the ramp and the interval at
    the advanced one — as "Control behaviour" asked them."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    entry_id = await control_entry(hass, entities, level)
    options = hass.config_entries.options
    for item in ("control_curve", "control_behaviour"):
        menu = await options.async_init(entry_id)
        assert flow.PAGE_STEP not in menu["menu_options"]
        form = await options.async_configure(menu["flow_id"], {"next_step_id": item})
        assert not set(flow.PAGE_KEYS) & {str(m) for m in form["data_schema"].schema}, item
        options.async_abort(form["flow_id"])
    menu = await options.async_init(entry_id)
    with pytest.raises(InvalidData):  # no menu leads to the page's form
        await options.async_configure(menu["flow_id"], {"next_step_id": flow.PAGE_STEP})
    options.async_abort(menu["flow_id"])
    form = await options.async_init(entry_id, data=flow.PAGE_START)
    pace = {"ramp_k_per_min", "decision_interval_min"} if level == "advanced" else set()
    assert {str(m) for m in form["data_schema"].schema} == {"slope", "shift"} | pace
    options.async_abort(form["flow_id"])


async def test_the_page_saves_the_pace_with_the_settings_checks(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.12: the ramp and the decision interval saved from the page, and control runs them;
    the curve kept as it was. The settings' checks refuse what they refused in the forms: a
    value outside the form's bounds, a curve whose water at the hardest frost is not above the
    lowest water temperature, the lowest above a circuit's maximum (a hand edit). Back to the
    simple level with the defaults, the ramp and the interval are the defaults again."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    entry_id = await control_entry(hass, entities, "advanced")
    result = await page_save(hass, entry_id, {"ramp_k_per_min": 0.5, "decision_interval_min": 10})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = hass.config_entries.async_get_entry(entry_id)
    control = entry.options["control"]
    assert (control["ramp_k_per_min"], control["decision_interval_min"]) == (0.5, 10)
    assert control["curve"] == {"slope": 0.9, "shift": 0.0}
    loop = entry.runtime_data.config.control.loop.control
    assert (loop.ramp_k_per_min, loop.decision_interval_s) == (0.5, 600.0)
    assert flow.has_hidden_advanced({**entry.options, "level": "simple"})

    options = hass.config_entries.options
    form = await options.async_init(entry_id, data=flow.PAGE_START)
    with pytest.raises(InvalidData):  # the form's own bounds, 0.1 to 10 K/min
        await options.async_configure(
            form["flow_id"], control_chain.form_values(form) | {"ramp_k_per_min": 20}
        )
    options.async_abort(form["flow_id"])
    # 20 + 0.2 · 35 − 5 = 22 °C at −15 °C: not above the lowest 25 °C.
    result = await page_save(hass, entry_id, {"slope": 0.2, "shift": -5})
    assert result["errors"] == {"hard_min": "hard_min_not_below_design_flow"}
    circuits = [{**entry.options["circuits"][0], "max_flow": 40}]
    edited = {"control": {**entry.options["control"], "hard_min": 45}, "circuits": circuits}
    hass.config_entries.async_update_entry(entry, options={**entry.options, **edited})
    await hass.async_block_till_done()
    result = await page_save(hass, entry_id, {"shift": 1.0})
    assert result["errors"] == {"hard_min": "hard_min_above_max"}
    assert hass.config_entries.async_get_entry(entry_id).options["control"]["curve"]["shift"] == 0
    assert options.async_progress() == []

    restored = {**entry.options, "level": "simple", "control": dict(entry.options["control"])}
    flow.restore_advanced_defaults(restored)
    assert not {"ramp_k_per_min", "decision_interval_min"} & set(restored["control"])


def test_a_stored_curve_is_its_slope_and_shift() -> None:
    """I14.12: the curve the forms check against is the one stored — none before a slope is
    entered, nor where the stored values make no curve (a hand edit: the save's own check
    names it). Nothing the page may change on the relay path: its answers change nothing."""
    from custom_components.vtherm_smart_boiler import config_flow as flow
    from custom_components.vtherm_smart_boiler.core.curve import curve_of

    assert flow.stored_curve({}) is None
    assert flow.stored_curve({"control": {"curve": {"shift": 2.0}}}) is None
    assert flow.stored_curve({"control": {"curve": {"slope": "steep"}}}) is None
    assert flow.stored_curve({"control": {"curve": {"slope": 1.0}}}) == curve_of(1.0, 0.0)
    relay = {"boiler": {"connection": "relay", "control_mode": "on_off"}}
    options = relay | {"control": {"write_path": "relay", "curve": {"slope": 1.0}}}
    assert flow.page_fields(options) == []
    flow.apply_page(options, {"slope": 2.0, "ramp_k_per_min": 3.0})
    assert options["control"] == {"write_path": "relay", "curve": {"slope": 1.0}}


async def test_vt_thresholds_are_suggested_from_the_registry(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """I14.12 (N30): VT's two threshold entities, in "Control behaviour" at every level, are
    suggested from Home Assistant's entity registry — VT's own unique IDs; empty where it holds
    none. The user keeps them or picks others; one that is not VT's ``number`` is refused, and
    one left out is not stored."""
    from homeassistant.helpers import entity_registry as er

    from custom_components.vtherm_smart_boiler.vtherm_link import VT_THRESHOLD_IDS

    entry_id = await control_entry(hass, entities, "simple")
    result = await to_gateway_item(hass, entry_id)
    assert form_default(result, "vt_device_threshold_entity") is None
    assert form_default(result, "vt_power_threshold_entity") is None
    hass.config_entries.options.async_abort(result["flow_id"])

    registry = er.async_get(hass)
    found = {
        name: registry.async_get_or_create("number", "versatile_thermostat", unique_id).entity_id
        for name, unique_id in VT_THRESHOLD_IDS.items()
    }
    result = await to_gateway_item(hass, entry_id)
    assert form_default(result, "vt_device_threshold_entity") == found["devices"]
    assert form_default(result, "vt_power_threshold_entity") == found["power"]
    hass.states.async_set("number.not_vts", "1")
    picked = {"vt_boiler_helper": VT_HELPER, "vt_device_threshold_entity": "number.not_vts"}
    result = await options_step(hass, result, picked)
    assert result["errors"] == {"vt_device_threshold_entity": "entity_not_suitable"}
    picked = {
        "vt_boiler_helper": VT_HELPER,
        "vt_device_threshold_entity": found["devices"],
        "vt_power_threshold_entity": found["power"],
    }
    result = await options_step(hass, result, picked)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert control["vt_device_threshold_entity"] == found["devices"]
    assert control["vt_power_threshold_entity"] == found["power"]
    result = await to_gateway_item(hass, entry_id)
    result = await options_step(hass, result, {"vt_boiler_helper": VT_HELPER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert not {"vt_device_threshold_entity", "vt_power_threshold_entity"} & set(control)


# --- The lowest water temperature by the boiler's technology (the owner's decision of
# 2026-11-30, "we update according to the publications") ----------------------------------------


@pytest.mark.parametrize(
    ("boiler", "offered"),
    [
        ({}, "condensing"),  # a new entry: condensing, as the earlier tick's default
        ({"condensing": True}, "condensing"),  # an entry from before that condenses
        ({"condensing": False}, None),  # one that does not: low-temperature or standard?
        ({"technology": "standard", "condensing": False}, "standard"),
        ({"technology": "steam"}, None),  # one this version cannot read: chosen again
    ],
)
def test_the_connection_offers_the_technology_from_what_is_stored(
    boiler: dict[str, Any], offered: str | None
) -> None:
    """The technology replaces the "condensing" tick: an entry from before is offered what its
    tick said — condensing, or nothing to pick from where it did not condense, since the tick
    never told a low-temperature boiler from a standard one. I15.4: beside the boiler type."""
    from custom_components.vtherm_smart_boiler.config_flow import connection_schema

    schema = connection_schema({"boiler": boiler})
    marker = next(m for m in schema.schema if str(m) == "technology")
    assert (marker.default() if callable(marker.default) else None) == offered


@pytest.mark.parametrize(
    ("technology", "condensing"),
    [("condensing", True), ("low_temperature", False), ("standard", False)],
)
def test_the_technology_is_stored_with_condensing_beside_it(
    technology: str, condensing: bool
) -> None:
    """The monitor, the diagnosis and a version without the question read "condensing": it is
    stored with the technology (I15.4: by the connection's form)."""
    from custom_components.vtherm_smart_boiler.config_flow import apply_connection

    options: dict[str, Any] = {"boiler": {"heat_source": "gas"}}
    answer = {"connection": "read_only", "heat_source": "gas", "type": "combi"}
    apply_connection(options, answer | {"technology": technology})
    assert options["boiler"]["technology"] == technology
    assert options["boiler"]["condensing"] is condensing
    options["boiler"]["dhw_priority"] = False
    electric = answer | {"heat_source": "electric", "type": "single"}
    apply_connection(options, electric | {"technology": technology})  # asked no more: dropped
    assert "technology" not in options["boiler"]
    assert options["boiler"]["condensing"] is False
    assert "dhw_priority" not in options["boiler"]  # no hot water: no priority


@pytest.mark.parametrize(
    ("boiler", "control", "offered"),
    [
        ({"technology": "condensing"}, {}, 20.0),
        ({"technology": "low_temperature"}, {}, 40.0),
        ({"technology": "standard"}, {}, None),  # no default: the manual's value
        ({"condensing": False}, {}, None),  # from before, not said which: no default either
        ({"condensing": False}, {"hard_min": 25}, 25),  # what it stored stands, as before
        ({"technology": "standard"}, {"hard_min": 62, "hard_min_for": "standard"}, 62),
        # Kept from a condensing answer: asked again — a standard boiler with no default, a
        # low-temperature one offered its default, never below what was stored.
        ({"technology": "standard"}, {"hard_min": 20, "hard_min_for": "condensing"}, None),
        ({"technology": "low_temperature"}, {"hard_min": 20}, 40.0),
        ({"technology": "low_temperature"}, {"hard_min": 45, "hard_min_for": "condensing"}, 45.0),
        ({"technology": "low_temperature"}, {"hard_min": "x"}, 40.0),  # a hand edit
        ({"heat_source": "electric", "condensing": False}, {}, 20.0),
    ],
)
def test_the_curve_item_offers_the_lowest_water_by_the_technology(
    boiler: dict[str, Any], control: dict[str, Any], offered: float | None
) -> None:
    """The "Heating curve" item: the lowest water temperature's default follows the boiler's
    technology — condensing 20 °C, low-temperature 40 °C (EU Directive 92/42), standard none —
    and a stored value stands where it was entered for that technology."""
    from custom_components.vtherm_smart_boiler.config_flow import control_curve_schema

    schema = control_curve_schema({"boiler": boiler, "control": control})
    marker = next(m for m in schema.schema if str(m) == "hard_min")
    assert (marker.default() if callable(marker.default) else None) == offered


def test_the_curve_item_stores_the_technology_the_lowest_was_entered_for() -> None:
    """Saved with the technology it was entered for, so a low-temperature or standard boiler
    runs on it; none where no technology is known (an entry from before that does not condense)
    or no value is stored."""
    from custom_components.vtherm_smart_boiler.config_flow import apply_control_curve

    answers = {"hard_min": 62, "comfort_correction": False, "comfort_correction_max_k": 3.0}
    options: dict[str, Any] = {"boiler": {"technology": "standard"}, "control": {}}
    apply_control_curve(options, answers)
    assert options["control"]["hard_min_for"] == "standard"
    before = {"boiler": {"condensing": False}, "control": {"hard_min_for": "standard"}}
    apply_control_curve(before, answers)
    assert "hard_min_for" not in before["control"]
    emptied = {"boiler": {"technology": "standard"}, "control": {"hard_min_for": "standard"}}
    apply_control_curve(
        emptied, {key: value for key, value in answers.items() if key != "hard_min"}
    )
    assert "hard_min_for" not in emptied["control"]


def test_the_curve_item_leaves_the_stored_correction_while_it_is_not_offered() -> None:
    """I22 (the owner's decision of 2026-12-08): the curve item asks neither the comfort
    correction nor its limit, so a save leaves what is stored for them as it is — the limit kept
    for a later re-enable; a stored "on" is read as off (and stored off by the migration)."""
    from custom_components.vtherm_smart_boiler.config_flow import (
        apply_control_curve,
        control_curve_schema,
    )

    stored = {"comfort_correction": True, "comfort_correction_max_k": 6.0, "hard_min": 30.0}
    options: dict[str, Any] = {"control": dict(stored)}
    for level in ("simple", "advanced"):
        fields = {str(m) for m in control_curve_schema(options | {"level": level}).schema}
        assert fields == {"hard_min"}, level
    apply_control_curve(options, {"hard_min": 25.0})
    assert options["control"] == stored | {"hard_min": 25.0, "hard_min_for": "condensing"}
    off: dict[str, Any] = {"control": {"comfort_correction": False}}
    apply_control_curve(off, {"hard_min": 25.0, "comfort_correction": True})  # a forged answer
    assert off["control"]["comfort_correction"] is False
    assert "comfort_correction_max_k" not in off["control"]


@pytest.mark.usefixtures("gateway")
async def test_a_standard_boiler_is_asked_its_manuals_lowest_water(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The options' curve item for a standard boiler: no default — the form refuses to go on
    without the manual's value; entered, it is stored for the standard boiler."""
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    boiler = {**entry.options["boiler"], "technology": "standard", "condensing": False}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
    result = await to_control_curve(hass, entry_id)
    assert form_default(result, "hard_min") is None
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(result["flow_id"], {})
    result = await options_step(hass, result, {"hard_min": 62.0})
    while result["type"] is FlowResultType.FORM:
        result = await options_step(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]
    assert (control["hard_min"], control["hard_min_for"]) == (62.0, "standard")


CONTROL_TEXTS = {
    "en": {
        "menu": "Control device",
        "title": "Control",
        "control_on": (
            "On: the plugin controls the boiler; off: it hands the boiler back at once. "
            "Applied at “Save and finish”; if something blocks control, the control state "
            "says why."
        ),
    },
    "pl": {
        "menu": "Urządzenie sterujące",
        "title": "Sterowanie",
        "control_on": (
            "Włączone: wtyczka steruje kotłem; wyłączone: od razu oddaje kocioł. Działa po "
            "„Zapisz i zakończ”; gdy coś blokuje sterowanie, stan sterowania mówi dlaczego."
        ),
    },
}


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_settings_say_control_without_the_word_experimental(language: str) -> None:
    """Item 3 of 0.2.5: the settings' texts, word for word — the menu's "Control device" in the
    setup and in the options, the control step's title in both, and "Control on"'s description,
    which says what it does without the word. Control itself is as before: the same field."""
    import json

    from custom_components.vtherm_smart_boiler import config_flow as flow

    path = Path(flow.__file__).parent / "translations" / f"{language}.json"
    texts = json.loads(path.read_text(encoding="utf-8"))
    expected = CONTROL_TEXTS[language]
    assert texts["config"]["step"]["menu"]["menu_options"]["control"] == expected["menu"]
    assert texts["options"]["step"]["init"]["menu_options"]["control"] == expected["menu"]
    assert texts["config"]["step"]["control"]["title"] == expected["title"]
    assert texts["options"]["step"]["control"]["title"] == expected["title"]
    mode = texts["options"]["step"]["mode"]
    assert mode["data_description"]["control_on"] == expected["control_on"]
    assert "control_on" in mode["data"]  # the field is still asked, under its own label


@pytest.mark.parametrize("language", ["en", "pl"])
def test_no_text_of_the_flows_says_experimental(language: str) -> None:
    """Negative, over the setup's and the options' own steps: every title, label, description
    and menu entry, none with "experimental" or "eksperyment" in any case."""
    import json
    import re

    from custom_components.vtherm_smart_boiler import config_flow as flow

    path = Path(flow.__file__).parent / "translations" / f"{language}.json"
    texts = json.loads(path.read_text(encoding="utf-8"))

    def walk(node: Any) -> list[str]:
        if isinstance(node, dict):
            return [text for value in node.values() for text in walk(value)]
        return [str(node)]

    word = re.compile(r"experimental|eksperyment", re.IGNORECASE)
    for flow_name in ("config", "options"):
        found = [text for text in walk(texts[flow_name]) if word.search(text)]
        assert found == [], (language, flow_name)


# --- W29.3: the form refuses a sensor that cannot show a restart --------------------------------
#
# The plan: plan-w29-gateway-health.md, W29.3. The "Boiler interface" item's restart indicator is
# judged only where it is another sensor than the stored one and has a value now; a stored one is
# kept and works as before. The error is on the field, and it is the form's last check.

NO_RESTART = "restart_entity_no_restart"
INTERFACE_ANSWER = {
    "mqtt_top": "OTGW",
    "mqtt_node": "otgw-1",
    "topology": "gateway_with_thermostat",
    "thermostat_kind": "opentherm",
}
PICKED = "sensor.picked_restart_indicator"
STORED = "sensor.stored_restart_indicator"
REBOOT_COUNT = "sensor.gateway_reboot_count"


async def interface_entry(
    hass: HomeAssistant, entities: dict[str, str], stored: str | None = None
) -> str:
    """An entry with control through the OTGW firmware, the "Boiler interface" answered once;
    ``stored``: a restart indicator written into its options as an earlier version, or a hand
    edit, left it (the form would not take it now)."""
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await open_control(hass, entry_id)
    control = MQTT_CONTROL | {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    result = await options_step(hass, result, control)
    result = await options_step(hass, result, {"slope": 1.0, "hard_min": 25, "hard_max": 70})
    if result.get("step_id") == "control_alarms":
        result = await options_step(hass, result, {"write_ignored": "info"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    if stored is not None:
        entry = hass.config_entries.async_get_entry(entry_id)
        assert entry is not None
        section = {**entry.options["control"], "restart_entity": stored}
        hass.config_entries.async_update_entry(entry, options={**entry.options, "control": section})
        await hass.async_block_till_done(wait_background_tasks=True)
    return entry_id


async def interface_answered(
    hass: HomeAssistant, entry_id: str, restart: str | None, **more: Any
) -> dict[str, Any]:
    """The interface item opened and answered, with the restart indicator ``restart`` (``None``:
    the field left out)."""
    result = await open_interface(hass, entry_id)
    answer = INTERFACE_ANSWER | more | ({} if restart is None else {"restart_entity": restart})
    return await options_step(hass, result, answer)


def saved_restart(hass: HomeAssistant, entry_id: str) -> object:
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    return entry.options["control"].get("restart_entity")


TEMPERATURE = {"device_class": "temperature", "unit_of_measurement": "°C"}

# The rows of the plan's table, as (state, attributes) the form takes or refuses.
TAKEN = [
    pytest.param("2026-12-27T10:00:00+00:00", {"device_class": "timestamp"}, id="timestamp"),
    pytest.param("not a date", {"device_class": "timestamp"}, id="timestamp, its value a text"),
    pytest.param("86400", {"device_class": "duration", "unit_of_measurement": "s"}, id="duration"),
    pytest.param("86400", {"device_class": "duration"}, id="duration without a unit"),
    pytest.param(
        "7", {"device_class": "duration", "unit_of_measurement": "°C"}, id="duration, odd unit"
    ),
    pytest.param("5000", {"unit_of_measurement": "ms"}, id="uptime in ms"),
    pytest.param("5000", {"unit_of_measurement": "s"}, id="uptime in s"),
    pytest.param("90", {"unit_of_measurement": "min"}, id="uptime in min"),
    pytest.param("12.5", {"unit_of_measurement": "h"}, id="uptime in h"),
    pytest.param("3", {"unit_of_measurement": "d"}, id="uptime in d"),
    pytest.param("2", {"unit_of_measurement": "w"}, id="uptime in w"),
    pytest.param("3", {}, id="a counter: no unit, no state class"),
    pytest.param("3", {"state_class": "total_increasing"}, id="a counter: total_increasing"),
    pytest.param("3", {"state_class": "total"}, id="a counter: total"),
    pytest.param("3", {"unit_of_measurement": ""}, id="an empty unit is no unit"),
    pytest.param("3", {"unit_of_measurement": None}, id="a unit that is None"),
    pytest.param("unavailable", TEMPERATURE, id="unavailable: no value to judge"),
    pytest.param("unknown", TEMPERATURE, id="unknown: no value to judge"),
]
REFUSED = [
    pytest.param("21", TEMPERATURE, id="a temperature"),
    pytest.param("21", {"device_class": "power", "unit_of_measurement": "W"}, id="any other class"),
    pytest.param("on", {"device_class": "enum"}, id="an enum"),
    pytest.param("3", {"device_class": "temperature"}, id="a class, no unit"),
    pytest.param("Uptime 3 days", {}, id="a text (EMS-ESP's Uptime)"),
    pytest.param("3 days 4 hours", {"unit_of_measurement": "s"}, id="a text in a unit of time"),
    pytest.param("nan", {"unit_of_measurement": "s"}, id="NaN"),
    pytest.param("inf", {}, id="infinity"),
    pytest.param("", {}, id="an empty state"),
    pytest.param("21", {"unit_of_measurement": "°C"}, id="a unit, °C"),
    pytest.param("55", {"unit_of_measurement": "%"}, id="a unit, %"),
    pytest.param("3", {"unit_of_measurement": "days"}, id="a unit, days"),
    pytest.param("3", {"unit_of_measurement": "hours"}, id="a unit, hours"),
    pytest.param("3", {"unit_of_measurement": "S"}, id="a unit of time in another case"),
    pytest.param("3", {"unit_of_measurement": 5}, id="a unit that is a number"),
    pytest.param("3", {"state_class": "measurement"}, id="no unit, a measurement"),
    pytest.param(
        "3", {"unit_of_measurement": "", "state_class": "measurement"}, id="empty unit, measurement"
    ),
]


@pytest.mark.parametrize(("state", "attributes"), TAKEN)
async def test_the_form_takes_a_sensor_that_can_show_a_restart(
    hass: HomeAssistant, entities: dict[str, str], state: str, attributes: dict[str, Any]
) -> None:
    """The rows of the plan's table that are taken: a time or a duration by its class; a number
    in a unit of time the plugin knows; a counter — no unit, a state class that is no
    measurement; a sensor with no value now (unavailable, unknown) is taken."""
    hass.states.async_set(PICKED, state, attributes)
    entry_id = await interface_entry(hass, entities)
    result = await interface_answered(hass, entry_id, PICKED)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")
    await hass.async_block_till_done()
    assert saved_restart(hass, entry_id) == PICKED


@pytest.mark.parametrize(("state", "attributes"), REFUSED)
async def test_the_form_refuses_a_sensor_that_cannot_show_a_restart(
    hass: HomeAssistant, entities: dict[str, str], state: str, attributes: dict[str, Any]
) -> None:
    """The rows that are refused, with the error on the field and nothing saved: control would
    take every change of such a sensor for a restart — a trace of an outage."""
    hass.states.async_set(PICKED, state, attributes)
    entry_id = await interface_entry(hass, entities)
    result = await interface_answered(hass, entry_id, PICKED)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"restart_entity": NO_RESTART}
    assert saved_restart(hass, entry_id) is None  # nothing saved
    # The same form takes a sensor that can show one: the refusal is only of that answer.
    hass.states.async_set(REBOOT_COUNT, "3")
    result = await options_step(hass, result, INTERFACE_ANSWER | {"restart_entity": REBOOT_COUNT})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_the_form_takes_a_sensor_the_states_do_not_hold(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Missing from the states (Home Assistant starting, its integration still loading): there
    is no value to judge, so this check takes it."""
    hass.states.async_set(REBOOT_COUNT, "3")
    entry_id = await interface_entry(hass, entities)
    hass.states.async_remove(REBOOT_COUNT)
    result = await interface_answered(hass, entry_id, REBOOT_COUNT)
    assert (result.get("errors") or {}).get("restart_entity") != NO_RESTART


async def test_an_indicator_already_stored_is_not_refused_when_it_is_saved_unchanged(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """D4: a stored one stays, works as before and is not judged: a temperature picked by mistake
    in an earlier version is saved unchanged with the form's other answers. Changed to another
    temperature, it is refused; to a counter, taken; the old one again is then another one."""
    hass.states.async_set(STORED, "21", TEMPERATURE)
    hass.states.async_set(PICKED, "22", TEMPERATURE)
    hass.states.async_set(REBOOT_COUNT, "3")
    entry_id = await interface_entry(hass, entities, stored=STORED)
    result = await interface_answered(hass, entry_id, STORED)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")
    await hass.async_block_till_done()
    assert saved_restart(hass, entry_id) == STORED
    result = await interface_answered(hass, entry_id, PICKED)  # another temperature
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"restart_entity": NO_RESTART}
    result = await options_step(hass, result, INTERFACE_ANSWER | {"restart_entity": REBOOT_COUNT})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert saved_restart(hass, entry_id) == REBOOT_COUNT
    result = await interface_answered(hass, entry_id, STORED)  # the old one again: another now
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"restart_entity": NO_RESTART}


async def test_an_empty_restart_field_stays_empty_with_a_reboot_count_in_home_assistant(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The plugin never fills the indicator in (W29-D3): left empty with the interface's reboot
    count present, it stays empty, with no error."""
    hass.states.async_set(REBOOT_COUNT, "3")
    entry_id = await interface_entry(hass, entities)
    result = await interface_answered(hass, entry_id, None)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")
    await hass.async_block_till_done()
    assert saved_restart(hass, entry_id) is None


async def test_a_stored_temperature_left_out_is_dropped_with_no_error(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(STORED, "21", TEMPERATURE)
    entry_id = await interface_entry(hass, entities, stored=STORED)
    result = await interface_answered(hass, entry_id, None)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")
    await hass.async_block_till_done()
    assert saved_restart(hass, entry_id) is None


async def test_this_check_is_the_last_of_the_form(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Another refusal of the same answer comes first, and the restart indicator's error shows
    only once it is put right: the thermostat's own setpoint that is the setpoint read-back; an
    entity of the wrong domain (the field's own check)."""
    hass.states.async_set("sensor.thermostat_ch_setpoint", "40", {"device_class": "temperature"})
    hass.states.async_set(PICKED, "21", TEMPERATURE)
    hass.states.async_set("binary_sensor.not_a_sensor", "on")
    entry_id = await interface_entry(hass, entities)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    read_back = entry.options["signals"]["ch_setpoint"]
    result = await interface_answered(hass, entry_id, PICKED, thermostat_setpoint_entity=read_back)
    assert result["errors"] == {
        "thermostat_setpoint_entity": "thermostat_setpoint_same_as_read_back"
    }
    result = await options_step(
        hass,
        result,
        INTERFACE_ANSWER
        | {"thermostat_setpoint_entity": "sensor.thermostat_ch_setpoint", "restart_entity": PICKED},
    )
    assert result["errors"] == {"restart_entity": NO_RESTART}
    result = await options_step(
        hass, result, INTERFACE_ANSWER | {"restart_entity": "binary_sensor.not_a_sensor"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"restart_entity": "entity_not_suitable"}  # not this one's


async def test_a_refused_indicator_changes_nothing_in_the_options(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Negative: a refused answer saves nothing — the options are what they were."""
    hass.states.async_set(PICKED, "21", TEMPERATURE)
    entry_id = await interface_entry(hass, entities)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    before = copy.deepcopy(dict(entry.options))
    result = await interface_answered(hass, entry_id, PICKED)
    assert result["errors"] == {"restart_entity": NO_RESTART}
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    assert dict(entry.options) == before


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_refusal_and_the_field_have_texts_in_both_languages(language: str) -> None:
    """The error says, in the language, that the sensor cannot show a restart and what to pick;
    the field's description names the sensor of each interface (the plan's 12.3)."""
    import json

    from custom_components.vtherm_smart_boiler import config_flow as flow

    folder = Path(flow.__file__).parent / "translations"
    texts = json.loads((folder / f"{language}.json").read_text(encoding="utf-8"))
    english = json.loads((folder / "en.json").read_text(encoding="utf-8"))
    error = texts["options"]["error"][NO_RESTART]
    assert isinstance(error, str)
    assert len(error) > 20
    description = texts["options"]["step"]["interface"]["data_description"]["restart_entity"]
    assert "Uptime (sec)" in description  # EMS-ESP's, as its entity is named
    if language == "en":
        assert "restart" in error.lower()
        assert "reboot count" in description.lower()
    else:
        assert error != english["options"]["error"][NO_RESTART]
        english_description = english["options"]["step"]["interface"]["data_description"]
        assert description != english_description["restart_entity"]
