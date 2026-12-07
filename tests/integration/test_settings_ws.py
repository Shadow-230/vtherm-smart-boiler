"""The plugin's settings in the VTherm Dashboard (``docs/en/development/plans/
plan-vtherm-dashboard.md``, VD6): the options flow's own forms, read and driven by two commands
for an administrator. The options flow stays the only source of truth: the forms are those its
menu offers, at the level it shows; a save goes through its steps, its checks and its own save;
a confirmation it asks is asked of the user, never given for them; nothing changes on a refused
save."""

# The config flow tests' ``entities`` fixture is imported by name: each test's parameter of that
# name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.websocket_api import async_setup_websocket

from .test_config_flow import (  # the entities fixture comes with them
    controlled_options,
    entities,  # noqa: F401
    open_item,
)
from .test_websocket import Client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def settings_client(hass: HomeAssistant, hass_ws_client: Any, token: str | None = None):
    async_setup_websocket(hass)
    assert await async_setup_component(hass, "websocket_api", {})
    ws = await (hass_ws_client(hass) if token is None else hass_ws_client(hass, token))
    return Client(ws)


def controlled_entry(hass: HomeAssistant, entities: dict[str, str]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=controlled_options(entities)
    )
    entry.add_to_hass(hass)
    return entry


def item_of(view: dict[str, Any], name: str) -> dict[str, Any]:
    return next(item for item in view["items"] if item["item"] == name)


def answers(form: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """What the page sends for a form: every field it shows, with its value or the change."""
    values = {field["name"]: form["values"].get(field["name"]) for field in form["fields"]}
    return {**values, **changes}


async def read(client: Client, **fields: Any) -> dict[str, Any]:
    reply = await client.ask("settings", **fields)
    assert reply["success"] is True, reply
    return reply["result"]


async def save(client: Client, **fields: Any) -> dict[str, Any]:
    reply = await client.ask("settings/save", **fields)
    assert reply["success"] is True, reply
    return reply["result"]


def nothing_open(hass: HomeAssistant) -> bool:
    return hass.config_entries.options.async_progress() == []


async def test_the_settings_are_the_items_and_forms_the_options_flow_shows(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)

    view = await read(client, language="en")
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    hass.config_entries.options.async_abort(menu["flow_id"])
    offered = [item for item in menu["menu_options"] if item != "save"]
    assert [item["item"] for item in view["items"]] == offered
    # "Add circuit" is the advanced level's: not offered here, nor shown.
    assert "add_circuit" not in offered
    assert view["entry_id"] == entry.entry_id
    assert (view["level"], view["stored_level"]) == ("simple", "simple")
    for item in view["items"]:
        result = await open_item(hass, entry.entry_id, item["item"])
        hass.config_entries.options.async_abort(result["flow_id"])
        if result["type"] is not FlowResultType.FORM:
            assert item["forms"] == [], item["item"]
            continue
        form = item["forms"][0]
        assert form["step_id"] == result["step_id"]
        names = [str(marker) for marker in result["data_schema"].schema]
        assert [field["name"] for field in form["fields"]] == names, item["item"]
    assert dict(entry.options) == before
    assert nothing_open(hass)


async def test_each_field_has_the_options_flows_own_texts(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    controlled_entry(hass, entities)
    client = await settings_client(hass, hass_ws_client)

    general = item_of(await read(client, language="en"), "level")
    assert general["label"] == "General"
    form = general["forms"][0]
    assert form["title"] == "General"
    level = next(field for field in form["fields"] if field["name"] == "level")
    assert level["label"] == "Level of detail"
    assert level["helper"] == "Simple shows the main settings, advanced all of them."
    assert level["selector"]["select"]["translation_key"] == "level"
    assert form["values"]["level"] == "simple"
    view = await read(client, language="en")
    assert view["selectors"]["level.options.advanced"] == "Advanced"
    polish = item_of(await read(client, language="pl"), "level")
    assert polish["label"] == "Ogólne"
    assert polish["forms"][0]["fields"][0]["label"] != "Level of detail"


async def test_the_advanced_level_shows_more_and_stores_nothing(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """The level of detail decides what the forms show, as in the options flow after "General"
    is answered so; reading them at the other level stores nothing."""
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)

    simple = await read(client, language="en")
    advanced = await read(client, language="en", level="advanced")
    assert (advanced["level"], advanced["stored_level"]) == ("advanced", "simple")

    def fields(view: dict[str, Any]) -> dict[str, set[str]]:
        return {
            item["item"]: {field["name"] for form in item["forms"] for field in form["fields"]}
            for item in view["items"]
        }

    shown, more = fields(simple), fields(advanced)
    assert any(more.get(item, set()) > names for item, names in shown.items())
    assert dict(entry.options) == before
    assert nothing_open(hass)


async def test_a_save_goes_through_the_options_flow(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """Two sections changed, one save: each form answered as the page shows it, then the
    options flow's own "Save and finish"."""
    entry = controlled_entry(hass, entities)
    client = await settings_client(hass, hass_ws_client)
    view = await read(client, language="en")
    gas = item_of(view, "gas_power")["forms"][0]
    general = item_of(view, "level")["forms"][0]

    result = await save(
        client,
        language="en",
        sections={
            "gas_power": {"gas_power": answers(gas, boiler_min_power=4.0)},
            "level": {"level": answers(general, sidebar_page=False)},
        },
    )
    assert result == {"saved": True}
    await hass.async_block_till_done()
    assert entry.options["parameters"]["boiler_min_power"] == 4.0
    assert entry.options["sidebar_page"] is False
    assert entry.options["control"] == controlled_options(entities)["control"]
    assert nothing_open(hass)


async def test_a_refused_save_names_the_flows_errors_and_changes_nothing(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    heating = item_of(await read(client, language="en"), "heating")["forms"][0]

    # The flow's own check: a flow temperature that is no temperature (P-79).
    edit = {"heating": {"heating": answers(heating, flow="sensor.humidity")}}
    result = await save(client, language="en", sections=edit)
    assert result["saved"] is False
    stop = result["stop"]
    assert (stop["kind"], stop["item"]) == ("errors", "heating")
    assert set(stop["form"]["errors"]) == {"flow"}
    assert stop["form"]["error_texts"]["flow"] != stop["form"]["errors"]["flow"]  # its text
    assert stop["form"]["values"]["flow"] == "sensor.humidity"  # the draft, as answered
    assert dict(entry.options) == before
    assert nothing_open(hass)


async def test_a_confirmation_is_asked_and_saved_only_once_given(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """Open after R6 #3: an edit that would stop control is confirmed first — with the
    confirmation's own text, never confirmed for the user; confirmed, it is saved."""
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    circuit = item_of(await read(client, language="en"), "circuit_1")["forms"][0]
    edit = {
        "circuit_1": {
            "circuit": answers(circuit, control="unmixed_shared", underfloor=[entities["living"]])
        }
    }

    result = await save(client, language="en", sections=edit)
    assert result["saved"] is False
    stop = result["stop"]
    assert stop["kind"] == "confirm"
    form = stop["form"]
    assert form["step_id"] == "confirm_blocking"
    assert form["title"] == "This change stops control"
    assert "Underfloor heating fed" in form["description"]
    assert form["values"]["save_anyway"] is False
    assert dict(entry.options) == before
    assert nothing_open(hass)

    # Another confirmation's token confirms nothing; the confirmation unticked saves nothing.
    result = await save(
        client, language="en", sections=edit, confirm={"0" * 16: {"save_anyway": True}}
    )
    assert result["stop"]["kind"] == "confirm"
    result = await save(
        client, language="en", sections=edit, confirm={form["token"]: {"save_anyway": False}}
    )
    assert result == {"saved": False, "stop": {"kind": "not_saved", "item": None, "form": None}}
    assert dict(entry.options) == before

    result = await save(
        client, language="en", sections=edit, confirm={form["token"]: {"save_anyway": True}}
    )
    assert result == {"saved": True}
    await hass.async_block_till_done()
    assert entry.options["circuits"][0]["underfloor"] == [entities["living"]]
    assert nothing_open(hass)


async def test_a_form_the_flow_leads_to_is_shown_then_answered_as_the_user_answered_it(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """The connection answered "another integration, read only" leads to the control mode
    (I8, D1): shown first, nothing saved. Answered, the save asks its confirmation — control
    would stop —, then saves."""
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    connection = item_of(await read(client, language="en"), "connection")["forms"][0]
    read_only = {"connection": "read_only", "heat_source": "gas", "type": "single"}
    edit: dict[str, Any] = {"connection": {"connection": answers(connection, **read_only)}}

    result = await save(client, language="en", sections=edit)
    stop = result["stop"]
    assert (stop["kind"], stop["item"], stop["form"]["step_id"]) == ("more", "connection", "mode")
    assert dict(entry.options) == before
    edit["mode"] = {"mode": answers(stop["form"], control_mode="monitor")}

    result = await save(client, language="en", sections=edit)
    stop = result["stop"]
    assert (stop["kind"], stop["form"]["step_id"]) == ("confirm", "confirm_blocking")
    assert dict(entry.options) == before
    confirm = {stop["form"]["token"]: {"save_anyway": True}}
    result = await save(client, language="en", sections=edit, confirm=confirm)
    assert result == {"saved": True}
    await hass.async_block_till_done()
    assert entry.options["boiler"]["class"] == "read_only"
    assert entry.options["boiler"]["control_mode"] == "monitor"
    assert nothing_open(hass)


async def test_each_item_says_what_is_missing(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """An item's state: a required field without a value is missing; control's mode is off
    with monitoring only."""
    entry = controlled_entry(hass, entities)
    client = await settings_client(hass, hass_ws_client)
    view = await read(client, language="en")
    connection = item_of(view, "connection")
    assert (connection["state"], connection["missing"]) == ("missing", 1)  # its heat source
    assert item_of(view, "level")["state"] == "ok"
    assert item_of(view, "mode")["state"] == "ok"
    options = copy.deepcopy(dict(entry.options))
    options["boiler"] = {**options["boiler"], "control_mode": "monitor"}
    hass.config_entries.async_update_entry(entry, options=options)
    assert item_of(await read(client, language="en"), "mode")["state"] == "off"


async def test_a_field_the_page_has_not_shown_is_shown_first(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """A form whose fields the page did not show — another section's change revealed them, or
    the answer itself — is never answered for the user: it comes back to be shown."""
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    gas = item_of(await read(client, language="en"), "gas_power")["forms"][0]
    shown = answers(gas, boiler_min_power=4.0)
    hidden = next(iter(shown))
    del shown[hidden]

    result = await save(client, language="en", sections={"gas_power": {"gas_power": shown}})
    assert result["saved"] is False
    assert (result["stop"]["kind"], result["stop"]["item"]) == ("more", "gas_power")
    assert hidden in {field["name"] for field in result["stop"]["form"]["fields"]}
    assert dict(entry.options) == before
    assert nothing_open(hass)


async def test_an_answer_no_form_shows_is_not_dropped_unseen(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """An answer to a field the form does not show — the boiler's highest output, an advanced
    setting, at the simple level — is neither saved nor dropped without a word: the form comes
    back as it is."""
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    gas = item_of(await read(client, language="en"), "gas_power")["forms"][0]
    assert "boiler_max_power" not in gas["values"]

    edit = answers(gas, boiler_min_power=4.0, boiler_max_power=20.0)
    result = await save(client, language="en", sections={"gas_power": {"gas_power": edit}})
    assert result["saved"] is False
    assert (result["stop"]["kind"], result["stop"]["item"]) == ("more", "gas_power")
    assert {field["name"] for field in result["stop"]["form"]["fields"]} == set(gas["values"]) | {
        "boiler_min_power"
    }
    assert dict(entry.options) == before
    assert nothing_open(hass)


async def test_a_section_the_menu_does_not_offer_is_not_saved(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    gas = item_of(await read(client, language="en"), "gas_power")["forms"][0]

    result = await save(
        client,
        language="en",
        sections={
            "gas_power": {"gas_power": answers(gas, boiler_min_power=4.0)},
            "add_circuit": {"circuit": {"control": "unmixed_shared"}},
        },
    )
    assert result == {
        "saved": False, "stop": {"kind": "not_offered", "item": "add_circuit", "form": None},
    }  # fmt: skip
    assert dict(entry.options) == before
    assert nothing_open(hass)


async def test_only_an_administrator_reads_or_saves_the_settings(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    entities: dict[str, str],
) -> None:
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client, hass_read_only_access_token)
    for command, fields in (
        ("settings", {}),
        ("settings/save", {"sections": {"level": {"level": {"level": "advanced"}}}}),
    ):
        reply = await client.ask(command, **fields)
        assert reply["success"] is False, command
        assert reply["error"]["code"] == "unauthorized"
    assert dict(entry.options) == before
    assert nothing_open(hass)


async def test_without_an_entry_there_is_nothing_to_set(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    client = await settings_client(hass, hass_ws_client)
    for command, fields in (("settings", {}), ("settings/save", {"sections": {}})):
        reply = await client.ask(command, **fields)
        assert reply["success"] is False, command
        assert reply["error"]["code"] == "not_configured"


async def test_the_advanced_level_is_saved_with_what_it_shows(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """The switch of the advanced settings is the level of detail: the forms read at the
    advanced level, "General" answered so and a field only that level shows, saved together."""
    entry = controlled_entry(hass, entities)
    client = await settings_client(hass, hass_ws_client)
    view = await read(client, language="en", level="advanced")
    general = item_of(view, "level")["forms"][0]
    gas = item_of(view, "gas_power")["forms"][0]
    assert "boiler_power" in {field["name"] for field in gas["fields"]}  # the advanced level's

    power = "sensor.heater_power"
    sections = {
        "level": {"level": answers(general, level="advanced")},
        "gas_power": {"gas_power": answers(gas, boiler_min_power=4.0, boiler_power=power)},
    }
    assert await save(client, language="en", sections=sections) == {"saved": True}
    await hass.async_block_till_done()
    assert entry.options["level"] == "advanced"
    assert entry.options["parameters"]["boiler_min_power"] == 4.0
    assert power in str(entry.options)
    assert nothing_open(hass)


async def test_a_warning_is_kept_only_as_the_user_keeps_it(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    """The user's decision of 2026-10-14: a circuit run by other automation with a water need
    and underfloor rooms is warned of once — the same answer given again is saved. The warning
    is given again by the user, never for them. On the way, the type reveals fields (A2): shown
    first, then answered — the field the new type hides, shown before, as the form shows it."""
    entry = controlled_entry(hass, entities)
    client = await settings_client(hass, hass_ws_client)
    circuit = item_of(await read(client, language="en"), "circuit_1")["forms"][0]
    shown = [field["name"] for field in circuit["fields"]]
    edit = answers(circuit, control="separate", underfloor=[entities["living"]])

    def ask(answer: dict[str, Any], **more: Any) -> Any:
        return save(
            client,
            language="en",
            sections={"circuit_1": {"circuit": answer}},
            seen={"circuit_1": {"circuit": shown}},
            **more,
        )

    result = await ask(edit)
    stop = result["stop"]
    assert (stop["kind"], stop["item"]) == ("more", "circuit_1")  # the type's own fields
    revealed = {field["name"] for field in stop["form"]["fields"]}
    assert "needed_temperature" in revealed
    assert "unmixed_underfloor" not in revealed  # the new type hides it
    shown = sorted(set(shown) | revealed)
    edit = answers(stop["form"], needed_temperature=40)

    result = await ask(edit)
    stop = result["stop"]
    assert (stop["kind"], stop["item"]) == ("warning", "circuit_1")
    assert stop["form"]["errors"] == {"base": "need_on_underfloor"}
    before = copy.deepcopy(dict(entry.options))
    assert (await ask(edit))["stop"]["kind"] == "warning"  # not kept: warned again
    assert dict(entry.options) == before

    keep = {stop["form"]["token"]: {}}
    result = await ask(edit, confirm=keep)
    assert result == {"saved": True}
    await hass.async_block_till_done()
    assert entry.options["circuits"][0]["control"] == "separate"
    assert entry.options["circuits"][0]["needed_temperature"] == 40
    assert nothing_open(hass)
