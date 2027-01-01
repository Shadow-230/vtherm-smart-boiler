"""Every setting changed from the page (the owner, 2026-12-26): the settings page of the VTherm
Dashboard sends a changed field, answers what the save asks as a user does — a field revealed, a
warning kept, a confirmation — and the setting read back holds the change. A highest water above
55 °C could never be saved there: the page's command did not know its warning as one to keep."""

# ruff: noqa: F811

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant

from custom_components.vtherm_smart_boiler.settings_ws import WARNINGS

from .harness import FakeZones
from .test_config_flow import (
    RELAY,
    RELAY_ANSWERS,
    entities,  # noqa: F401
    loaded_gateway,
)
from .test_config_flow_mixing import MIXED, TARGET, _devices
from .test_settings_ws import (
    answers,
    controlled_entry,
    item_of,
    nothing_open,
    read,
    save,
    settings_client,
)
from .test_websocket import Client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

GATEWAY = "living_room_gw"
UNITS = {"temperature": "°C", "pressure": "bar", "power": "kW"}
# What a value needs beside it, by the field the refusal asks it on: the user fills it in.
COMPANIONS: dict[str, Any] = {
    "fixed_temperature": 45,
    "max_flow": 45,
    "water_temperature": 35,
    "floor_temperature": 35,
    "control_mode": "monitor",
    "unmixed_underfloor": "no",
    "mixing_temperature": 35,
    "relay_off_timer_min": 60,
    "water_choice": "own_curve",
}
NEEDED = {
    "mixing_temperature_missing",
    "relay_off_timer_min_missing",
    "water_choice_missing",
    "fixed_temperature_missing",
    "max_flow_needed_for_underfloor",
    "max_flow_needed_for_mixing",
    "water_temperature_missing",
    "underfloor_answer_missing",
    "invalid_value",
}
# True errors, which must stay refused by the field they are about: item, field, value, code.
VALVE_UNSET = {
    (item, "control", "mixing_valve", "mixing_sensor_needed")
    for item in ("circuit_1", "add_circuit")
}
SECOND_UNSET = {("circuit_2", "control", "mixing_valve", "mixing_sensor_needed")}
CONTRADICTED = VALVE_UNSET | {
    ("control", "write_path", "entity", "invalid_value"),
    ("control_curve", "hard_min", 75.0, "hard_min_not_below_design_flow"),
    ("interface", "topology", "gateway_standalone", "thermostat_kind_contradicts_topology"),
}
ROOM_TWICE = {
    (item, "zones", room, "zone_in_another_circuit")
    for item, room in (
        ("add_circuit", "climate.fake_bedroom"),
        ("add_circuit", "climate.fake_living"),
        ("circuit_1", "climate.fake_bedroom"),
        ("circuit_2", "climate.fake_living"),
    )
}
# The same by a room's own valve: one of a room the circuit has whole, or another circuit has.
VALVE_TWICE = {
    (item, "devices", f"number.fake_{room}_valve_0", code)
    for item, room, code in (
        ("add_circuit", "bedroom", "zone_in_another_circuit"),
        ("add_circuit", "living", "zone_in_another_circuit"),
        ("circuit_1", "bedroom", "zone_in_another_circuit"),
        ("circuit_2", "living", "zone_in_another_circuit"),
        ("circuit_1", "living", "zone_whole_and_devices"),
        ("circuit_2", "bedroom", "zone_whole_and_devices"),
    )
}
REFUSED: dict[str, set[tuple[str, str, Any, str]]] = {
    "one circuit": CONTRADICTED,
    "a floor sharing it": CONTRADICTED
    | {
        ("circuit_1", "convectors", "climate.fake_living", "emitter_twice"),
        ("faults", "circuit_1_alarm", 20.0, "max_flow_alarm_not_above_max"),
    },
    "two circuits": CONTRADICTED | ROOM_TWICE | VALVE_TWICE | SECOND_UNSET,
    "a mixing valve": CONTRADICTED
    | ROOM_TWICE
    | VALVE_TWICE
    | {
        ("circuit_2", "mixing_drive", "position", "mixing_entity_needed"),
        ("faults", "circuit_2_alarm", 20.0, "max_flow_alarm_not_above_max"),
    },
    "a need on a floor": CONTRADICTED
    | ROOM_TWICE
    | VALVE_TWICE
    | SECOND_UNSET
    | {("circuit_2", "convectors", "climate.fake_bedroom", "emitter_twice")},
    "a relay": VALVE_UNSET,
}
# No setting that holds what it is given: a button, a shortcut that fills in the rooms, a list
# without a fixed choice, and VT's own number entities, which this test has not got.
NOT_SWEPT = {
    "restore_defaults",
    "remove_circuit",
    "area",
    "gateway_id",
    "vt_device_threshold_entity",
    "vt_power_threshold_entity",
}
OWN_FLOOR = {
    "unmixed_underfloor": "yes",
    "max_flow": 70,
    "max_flow_confirmed": 70,
    "floor_choice": "own_curve",
    "floor_slope": 0.5,
}


def circuits(house: str, entities: dict[str, str]) -> list[dict[str, Any]]:
    living, bedroom = entities["living"], entities["bedroom"]
    straight = {"control": "unmixed_shared", "unmixed_underfloor": "no"}
    if house == "one circuit":
        return [{"id": "main", **straight}]
    if house == "a floor sharing it":
        return [{"id": "main", **straight, **OWN_FLOOR, "underfloor": [living]}]
    if house == "a mixing valve":
        valve = {"control": "mixing_valve", "max_flow": 40, "flow_entity": MIXED}
        valve |= {"mixing_target": "curve", "mixing_drive": "target", "mixing_slope": 0.5}
        valve |= {"mixing_target_entity": TARGET, "zones": [bedroom]}
        return [{"id": "main", **straight, "zones": [living]}, {"id": "second", **valve}]
    if house == "a need on a floor":
        need = {"control": "separate", "request_entity": "input_boolean.asks"}
        need |= {"needed_temperature": 40, "zones": [bedroom], "underfloor": [bedroom]}
        return [{"id": "main", **straight, "zones": [living]}, {"id": "second", **need}]
    if house == "a relay":
        return [{"id": "main", **straight}]
    other = {"control": "separate", "has_mixer": "yes", "water_choice": "own_curve"}
    return [
        {"id": "main", **straight, "zones": [living]},
        {"id": "second", **other, "water_slope": 0.5, "zones": [bedroom]},
    ]


def stand_in(hass: HomeAssistant, name: str, rule: dict[str, Any]) -> str:
    """An entity of the kind the field asks for."""
    domain, kind = rule["domain"][0], (rule.get("device_class") or [None])[0]
    attributes = {} if kind is None else {"device_class": kind, "unit_of_measurement": UNITS[kind]}
    entity_id = f"{domain}.page_{name}"
    state = {"sensor": "20", "number": "20", "weather": "cloudy"}.get(domain, "off")
    hass.states.async_set(entity_id, state, attributes)
    return entity_id


def other_values(hass: HomeAssistant, field: dict[str, Any], now: Any) -> list[Any]:
    """Values the field offers that differ from the one it holds: every choice, a number's step
    up, its lowest and its highest."""
    [(kind, config)] = field["selector"].items()
    if kind == "boolean":
        return [not now]
    if kind == "number":
        near = config["min"] if now is None else now + (config.get("step") or 1)
        return [v for v in dict.fromkeys((near, config["min"], config["max"])) if v != now]
    if kind == "select":
        found = [o["value"] if isinstance(o, dict) else o for o in config["options"]]
        return [v for v in found if v != now]
    assert kind == "entity", (field["name"], kind)
    if "include_entities" in config:
        return [[v] for v in config["include_entities"] if [v] != now]
    return [stand_in(hass, field["name"], config["filter"][0])]


async def page_saves(
    client: Client, item: str, forms: list[dict[str, Any]], step: str, change: dict[str, Any]
) -> tuple[str, int, dict[str, str]]:
    """The page's save, its user answering what it asks: how it ended, how many times a warning
    had to be kept, and the errors it stopped on."""
    sections = {item: {form["step_id"]: answers(form) for form in forms}}
    sections[item][step] |= change
    seen = {item: {form["step_id"]: [f["name"] for f in form["fields"]] for form in forms}}
    confirm: dict[str, Any] = {}
    kept = 0
    for _ in range(8):
        reply = await save(client, language="en", sections=sections, seen=seen, confirm=confirm)
        if reply["saved"]:
            return "saved", kept, {}
        stop = reply["stop"]
        shown = stop["form"]
        if stop["kind"] == "warning":
            kept += 1
            confirm |= {one["form"]["token"]: {} for one in (stop, *stop.get("also", []))}
        elif stop["kind"] == "confirm":
            confirm[shown["token"]] = {f["name"]: True for f in shown["fields"]}
        elif stop["kind"] == "more":
            owner = item if shown["step_id"] in sections[item] else shown["step_id"]
            sections.setdefault(owner, {})[shown["step_id"]] = answers(shown)
            names = seen.setdefault(owner, {}).setdefault(shown["step_id"], [])
            names += [f["name"] for f in shown["fields"]]
        elif stop["kind"] == "errors" and all(
            name in COMPANIONS and code in NEEDED for name, code in shown["errors"].items()
        ):
            owner = item if shown["step_id"] in sections[item] else shown["step_id"]
            for name in shown["errors"]:
                sections[owner][shown["step_id"]][name] = COMPANIONS[name]
        else:
            return stop["kind"], kept, (shown or {}).get("errors") or {}
    return "never", kept, {}


@pytest.mark.parametrize("house", sorted(REFUSED))
async def test_every_field_changed_on_the_page_is_saved(
    hass: HomeAssistant,
    hass_ws_client: Any,
    entities: dict[str, str],
    zones: FakeZones,
    house: str,
) -> None:
    # W61: the guard's switch is refused where no room can tell its opening, so the rooms tell
    # theirs: the sweep then switches the guard on and off like any other setting, the fields
    # it reveals answered as a user does.
    zones.give_valves("living", 100)
    zones.give_valves("bedroom", 100)
    loaded_gateway(hass, GATEWAY)
    _devices(hass)  # the mixing valve's
    hass.states.async_set(RELAY, "off")
    hass.states.async_set("switch.page_relay_entity", "off")
    entry = controlled_entry(hass, entities)
    options = dict(entry.options) | {
        "level": "advanced",
        "circuits": circuits(house, entities),
        "boiler": {**entry.options["boiler"], "heat_source": "gas"},
    }

    if house == "a relay":
        options["boiler"] |= {"class": "on_off"}
        helper = options["control"]["vt_boiler_helper"]
        options["control"] = {"write_path": "relay", "vt_boiler_helper": helper} | RELAY_ANSWERS

    def as_before() -> None:
        hass.config_entries.async_update_entry(entry, options=copy.deepcopy(options))

    as_before()
    client = await settings_client(hass, hass_ws_client)
    wrong: list[Any] = []
    refused: set[tuple[str, str, Any, str]] = set()
    swept = 0
    for item in (await read(client, language="en"))["items"]:
        for form, field in [(one, field) for one in item["forms"] for field in one["fields"]]:
            name = field["name"]
            if name in NOT_SWEPT:
                continue
            for value in other_values(hass, field, form["values"].get(name)):
                as_before()
                ended, kept, errors = await page_saves(
                    client, item["item"], item["forms"], form["step_id"], {name: value}
                )
                swept += 1
                if ended == "errors":
                    assert dict(entry.options) == options
                    shown = value[0] if isinstance(value, list) else value
                    refused |= {(item["item"], name, shown, code) for code in errors.values()}
                    continue
                if ended != "saved" or kept > 1:
                    wrong.append((item["item"], name, value, ended, kept, errors))
                    continue
                about = ("circuit", "add_", "faults", "connection", "level")
                if not item["item"].startswith(about):
                    assert entry.options["circuits"] == options["circuits"], name
                # A circuit added is read back as the one it became.
                added = f"circuit_{len(options['circuits']) + 1}"
                where = added if item["item"] == "add_circuit" else item["item"]
                level = {} if name == "level" else {"level": "advanced"}
                again = item_of(await read(client, language="en", **level), where)
                held = next(
                    (
                        f["values"].get(name)
                        for f in again["forms"]
                        if f["step_id"] == form["step_id"]
                    ),
                    None,
                )
                if held != value:
                    wrong.append((item["item"], name, value, "held", held))
    assert wrong == []
    assert refused == REFUSED[house]
    assert swept > 80
    assert nothing_open(hass)


async def test_a_shared_floors_curve_and_70_degrees_are_saved_with_one_confirmation(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """The owner's save of 2026-12-26: both warnings on one form, each at its field; kept once,
    both are saved; another value is warned of anew, though the page still holds the first
    confirmation."""
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    form = item_of(await read(client, language="en"), "circuit_1")["forms"][0]
    names = [f["name"] for f in form["fields"]]
    edit = answers(form, underfloor=[entities["living"]], max_flow=70)
    seen = {"circuit_1": {"circuit": [*names, "floor_choice"]}}

    async def ask(confirm: dict[str, Any], **changes: Any) -> dict[str, Any]:
        sections = {"circuit_1": {"circuit": edit | {"floor_choice": "own_curve"} | changes}}
        return await save(client, language="en", sections=sections, seen=seen, confirm=confirm)

    stop = (await ask({}))["stop"]
    assert stop["kind"] == "warning"
    both = {"floor_choice": "floor_own_water", "max_flow": "max_flow_hot_floor"}
    assert stop["form"]["errors"] == both
    assert set(stop["form"]["error_texts"]) == set(both)
    assert dict(entry.options) == before
    kept = {stop["form"]["token"]: {}}
    hotter = (await ask(kept, max_flow=80))["stop"]
    assert (hotter["kind"], hotter["form"]["errors"]) == ("warning", both)
    assert dict(entry.options) == before
    assert await ask(kept) == {"saved": True}
    await hass.async_block_till_done()
    stored = entry.options["circuits"][0]
    assert (stored["max_flow"], stored["floor_choice"]) == (70, "own_curve")


async def test_a_floor_that_keeps_a_steep_slope_is_warned_of_on_the_page_and_then_saved(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """The page's save meets ``floor_slope_kept`` together with another warning: it stops once,
    nothing saved, the one confirmation keeps both; the slope stays what it was."""
    assert "floor_slope_kept" in WARNINGS
    _devices(hass)
    entry = controlled_entry(hass, entities)
    valve = {"id": "main", "control": "mixing_valve", "max_flow": 40, "flow_entity": MIXED}
    valve |= {"mixing_target_entity": TARGET, "mixing_slope": 1.2}
    hass.config_entries.async_update_entry(
        entry, options=dict(entry.options) | {"level": "advanced", "circuits": [valve]}
    )
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    form = item_of(await read(client, language="en"), "circuit_1")["forms"][0]
    names = [f["name"] for f in form["fields"]]
    rooms = [entities["living"], entities["bedroom"]]
    edit = answers(form, underfloor=rooms, floor_limiter=True, max_flow=60)
    seen = {"circuit_1": {"circuit": [*names, "floor_limiter"]}}

    async def ask(confirm: dict[str, Any]) -> dict[str, Any]:
        sections = {"circuit_1": {"circuit": edit}}
        return await save(client, language="en", sections=sections, seen=seen, confirm=confirm)

    stop = (await ask({}))["stop"]
    assert stop["kind"] == "warning"
    both = {"underfloor": "floor_slope_kept", "max_flow": "max_flow_hot_floor"}
    assert stop["form"]["errors"] == both
    assert "1.2" in stop["form"]["error_texts"]["underfloor"]
    assert dict(entry.options) == before
    assert await ask({stop["form"]["token"]: {}}) == {"saved": True}
    await hass.async_block_till_done()
    stored = entry.options["circuits"][0]
    assert (stored["mixing_slope"], stored["max_flow"], stored["underfloor"]) == (1.2, 60, rooms)


async def test_the_warnings_of_two_circuits_are_kept_at_once(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    entry = controlled_entry(hass, entities)
    straight = {"control": "unmixed_shared", "unmixed_underfloor": "yes", "max_flow": 45}
    straight |= {"water_choice": "own_curve", "water_slope": 0.5}
    two = [
        {"id": "a", **straight, "zones": [entities["living"]]},
        {"id": "b", **straight, "zones": [entities["bedroom"]]},
    ]
    hass.config_entries.async_update_entry(
        entry, options=dict(entry.options) | {"level": "advanced", "circuits": two}
    )
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    view = await read(client, language="en")
    forms = {item: item_of(view, item)["forms"][0] for item in ("circuit_1", "circuit_2")}
    sections = {
        "circuit_1": {"circuit": answers(forms["circuit_1"], max_flow=70)},
        "circuit_2": {"circuit": answers(forms["circuit_2"], max_flow=60)},
    }
    stop = (await save(client, language="en", sections=sections))["stop"]
    told = [stop, *stop["also"]]
    assert [one["item"] for one in told] == ["circuit_1", "circuit_2"]
    assert [one["form"]["errors"] for one in told] == [{"max_flow": "max_flow_hot_floor"}] * 2
    tokens = [one["form"]["token"] for one in told]
    assert len(set(tokens)) == 2  # one kept is not the other kept
    left = await save(client, language="en", sections=sections, confirm={tokens[0]: {}})
    assert left["stop"]["item"] == "circuit_2"
    assert dict(entry.options) == before
    done = await save(client, language="en", sections=sections, confirm={one: {} for one in tokens})
    assert done == {"saved": True}
    await hass.async_block_till_done()
    assert [c["max_flow"] for c in entry.options["circuits"]] == [70, 60]


def test_every_warning_that_can_be_kept_is_one_to_the_page() -> None:
    """A text that says the same answers can be sent again names a warning: one the page's save
    does not know could never be saved there (the highest water above 55 °C, 2026-12-26)."""
    texts = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations/en.json"
    errors = json.loads(texts.read_text(encoding="utf-8"))["options"]["error"]
    again = {k for k, text in errors.items() if "submit again" in text.lower()}
    assert again
    assert again <= set(WARNINGS) <= set(errors)


async def test_a_kept_contact_of_one_relay_is_not_kept_for_another(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """PB-45: the tick is about the relay beside it — a third relay is warned of anew."""
    for relay in (RELAY, "switch.second", "switch.third"):
        hass.states.async_set(relay, "off")
    entry = controlled_entry(hass, entities)
    helper = entry.options["control"]["vt_boiler_helper"]
    control = {"write_path": "relay", "vt_boiler_helper": helper} | RELAY_ANSWERS
    boiler = {**entry.options["boiler"], "class": "on_off", "heat_source": "gas"}
    hass.config_entries.async_update_entry(
        entry, options=dict(entry.options) | {"control": control, "boiler": boiler}
    )
    client = await settings_client(hass, hass_ws_client)
    items = (await read(client, language="en"))["items"]
    forms = item_of({"items": items}, "control")["forms"]
    assert [form["step_id"] for form in forms] == ["control", "control_relay"]

    async def ask(relay: str, confirm: dict[str, Any]) -> dict[str, Any]:
        sections = {"control": {form["step_id"]: answers(form) for form in forms}}
        sections["control"]["control_relay"]["relay_entity"] = relay
        return await save(client, language="en", sections=sections, confirm=confirm)

    stop = (await ask("switch.second", {}))["stop"]
    assert stop["form"]["errors"] == {"relay_is_separate_contact": "relay_contact_confirm_again"}
    kept = {stop["form"]["token"]: {}}
    assert (await ask("switch.third", kept))["stop"]["kind"] == "warning"
    assert entry.options["control"]["relay_entity"] == RELAY
    assert await ask("switch.second", kept) == {"saved": True}
    await hass.async_block_till_done()
    assert entry.options["control"]["relay_entity"] == "switch.second"
