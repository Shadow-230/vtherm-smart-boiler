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

from .test_config_flow import (
    entities,  # noqa: F401
    loaded_gateway,
)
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
}
NEEDED = {
    "fixed_temperature_missing",
    "max_flow_needed_for_underfloor",
    "max_flow_needed_for_mixing",
    "water_temperature_missing",
    "underfloor_answer_missing",
    "invalid_value",
}
# True errors, which must stay refused and say so by their field: a contradiction, a room in two
# places, a device the choice needs.
REFUSED = {
    "thermostat_kind_contradicts_topology",
    "hard_min_not_below_design_flow",
    "max_flow_alarm_not_above_max",
    "emitter_twice",
    "zone_in_another_circuit",
    "mixing_sensor_needed",
    "invalid_value",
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
    client: Client, item: str, form: dict[str, Any], change: dict[str, Any]
) -> tuple[str, int, dict[str, str]]:
    """The page's save, its user answering what it asks: how it ended, how many times a warning
    had to be kept, and the errors it stopped on."""
    step = form["step_id"]
    sections = {item: {step: answers(form, **change)}}
    seen = {item: {step: [f["name"] for f in form["fields"]]}}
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
            owner = stop["item"] if shown["step_id"] == step else shown["step_id"]
            sections.setdefault(owner, {})[shown["step_id"]] = answers(shown)
            names = seen.setdefault(owner, {}).setdefault(shown["step_id"], [])
            names += [f["name"] for f in shown["fields"]]
        elif stop["kind"] == "errors" and all(
            name in COMPANIONS and code in NEEDED for name, code in shown["errors"].items()
        ):
            owner = item if shown["step_id"] == step else shown["step_id"]
            for name in shown["errors"]:
                sections[owner][shown["step_id"]][name] = COMPANIONS[name]
        else:
            return stop["kind"], kept, (shown or {}).get("errors") or {}
    return "never", kept, {}


@pytest.mark.parametrize("house", ["one circuit", "a floor sharing it", "two circuits"])
async def test_every_field_changed_on_the_page_is_saved(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str], house: str
) -> None:
    loaded_gateway(hass, GATEWAY)
    entry = controlled_entry(hass, entities)
    options = dict(entry.options) | {
        "level": "advanced",
        "circuits": circuits(house, entities),
        "boiler": {**entry.options["boiler"], "heat_source": "gas"},
    }

    def as_before() -> None:
        hass.config_entries.async_update_entry(entry, options=copy.deepcopy(options))

    as_before()
    client = await settings_client(hass, hass_ws_client)
    wrong: list[Any] = []
    refused: set[str] = set()
    swept = 0
    for item in (await read(client, language="en"))["items"]:
        for form, field in [(one, field) for one in item["forms"] for field in one["fields"]]:
            name = field["name"]
            if name in NOT_SWEPT:
                continue
            for value in other_values(hass, field, form["values"].get(name)):
                as_before()
                ended, kept, errors = await page_saves(client, item["item"], form, {name: value})
                swept += 1
                if ended == "errors" and errors and set(errors.values()) <= REFUSED:
                    assert dict(entry.options) == options
                    refused.add(name)
                    continue
                if ended != "saved" or kept > 1:
                    wrong.append((item["item"], name, value, ended, kept, errors))
                    continue
                # A circuit added is read back as the one it became.
                added = f"circuit_{len(options['circuits']) + 1}"
                where = added if item["item"] == "add_circuit" else item["item"]
                level = {} if name == "level" else {"level": "advanced"}
                again = item_of(await read(client, language="en", **level), where)
                held = again["forms"][0]["values"].get(name)
                if held != value:
                    wrong.append((item["item"], name, value, "held", held))
    assert wrong == []
    allowed = {"topology", "control", "write_path", "hard_min", "circuit_1_alarm"}
    assert refused <= allowed | {"convectors", "zones"}  # never a field with a warning alone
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
