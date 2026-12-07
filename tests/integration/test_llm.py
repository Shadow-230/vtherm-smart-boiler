"""The boiler's data for AI assistants (``docs/en/development/plans/plan-mcp.md``, M1, M2).

The plugin adds seven read-only tools to Home Assistant's "Assist" set of AI tools through an
``llm.py`` platform — the set Home Assistant's MCP server and a voice assistant with a language
model use. They are offered only while one of the plugin's own entities is exposed to the
assistant, as Home Assistant decides exposure for Assist; the rooms' tool tells only the rooms
whose VT thermostat is exposed. Each answers from what the plugin already computes for its page,
with codes beside their texts in Home Assistant's language and temperatures in its unit; while the
plugin does not run, each answers a clear error, never an exception. A Home Assistant without the
pieces gets no tools, never an error."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
import sys
from dataclasses import replace
from typing import Any

import probatio
import pytest
from homeassistant.components.homeassistant import exposed_entities
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm
from homeassistant.setup import async_setup_component
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import llm as plugin_llm
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.alarms import Alarm, AlarmKind, Level
from custom_components.vtherm_smart_boiler.core.journal import Entry, Kind
from custom_components.vtherm_smart_boiler.core.why import Fact, Row, Unit, Why
from custom_components.vtherm_smart_boiler.panel import page_texts
from custom_components.vtherm_smart_boiler.websocket_api import own_entities

from .test_control import (  # the rig fixture comes with them
    OUTDOOR,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    start,
)
from .test_websocket import monitoring

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ASSISTANT = "conversation"  # Assist's, as Home Assistant's MCP server names it
NAMES = [
    f"{DOMAIN}__{name}"
    for name in (
        "boiler_status",
        "alarms",
        "journal",
        "burner",
        "heating_curve",
        "rooms",
        "hot_water",
    )
]


def context(assistant: str = ASSISTANT) -> llm.LLMContext:
    return llm.LLMContext(
        platform="test", context=None, language="en", assistant=assistant, device_id=None
    )


async def exposure(hass: HomeAssistant, *, expose_new: bool = False) -> None:
    """Home Assistant's exposed entities, set up as Home Assistant sets them up; new entities
    not exposed unless asked — a test exposes what it needs."""
    if "homeassistant" not in hass.config.components:
        assert await async_setup_component(hass, "homeassistant", {})
    hass.data[exposed_entities.DATA_EXPOSED_ENTITIES].async_set_expose_new_entities(
        ASSISTANT, expose_new
    )


def expose(hass: HomeAssistant, entity_id: str, on: bool = True) -> None:
    exposed_entities.async_expose_entity(hass, ASSISTANT, entity_id, on)


async def exposed_rig(rig: Rig) -> None:
    """The rig's entry running a minute, control off, its "Control state" exposed to Assist."""
    await start(rig)
    await rig.advance(60)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))


def tools(hass: HomeAssistant) -> dict[str, llm.Tool]:
    found = plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST)
    assert found is not None
    return {tool.name: tool for tool in found.tools}


async def call(hass: HomeAssistant, name: str, **args: Any) -> llm.ToolResult:
    tool = tools(hass)[f"{DOMAIN}__{name}"]
    result = await tool.async_call(
        hass, llm.ToolInput(tool_name=tool.name, tool_args=args), context()
    )
    assert isinstance(result, llm.ToolResult)
    return result


async def answer(hass: HomeAssistant, name: str, **args: Any) -> dict[str, Any]:
    result = await call(hass, name, **args)
    assert result.error is False, result.data
    return dict(result.data)


# --- M1: the platform ---------------------------------------------------------------------


async def test_tools_for_assist_only_and_only_once_an_entity_is_exposed(rig: Rig) -> None:
    """Decision 1: nothing until one of the plugin's own entities is exposed to the assistant
    asking; then the seven tools and the prompt — for Assist only, never for another set."""
    await start(rig)
    await exposure(rig.hass)
    hass = rig.hass
    assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is None

    expose(hass, rig.entity("binary_sensor", "boiler_called"))
    found = plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST)
    assert found is not None
    assert [tool.name for tool in found.tools] == NAMES
    assert found.prompt is not None
    assert "only read" in found.prompt
    assert plugin_llm.async_get_tools(hass, context(), "homeassistant") is None
    assert plugin_llm.async_get_tools(hass, context(), "another_set") is None
    # Exposed to Assist, not to another assistant.
    assert plugin_llm.async_get_tools(hass, context("cloud.alexa"), llm.LLM_API_ASSIST) is None
    assert plugin_llm.async_get_tools(hass, context(""), llm.LLM_API_ASSIST) is None

    expose(hass, rig.entity("binary_sensor", "boiler_called"), on=False)
    assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is None


async def test_an_entity_disabled_or_of_another_integration_does_not_count(rig: Rig) -> None:
    await start(rig)
    await exposure(rig.hass)
    hass = rig.hass
    expose(hass, rig.zones.entities["living"])  # VT's climate: not one of the plugin's
    assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is None
    entity_id = rig.entity("sensor", "control_state")
    expose(hass, entity_id)
    er.async_get(hass).async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    await hass.async_block_till_done()
    assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is None


async def test_home_assistants_defaults_expose_the_temperature_sensors(rig: Rig) -> None:
    """With "expose new entities" on — Home Assistant's default for Assist — Home Assistant
    exposes a temperature sensor of the plugin's by itself, so the tools are offered at once;
    the user turns them off by exposing none of the plugin's entities (the user guide says so)."""
    await start(rig)
    await exposure(rig.hass, expose_new=True)
    found = plugin_llm.async_get_tools(rig.hass, context(), llm.LLM_API_ASSIST)
    assert found is not None
    assert len(found.tools) == len(NAMES)


async def test_a_home_assistant_without_the_pieces_gets_no_tools(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Capability detection: no LLM tools platform, no read-only annotations or results, no
    exposure check, or Home Assistant's exposed entities not set up — no tools, no error."""
    await start(rig)
    hass = rig.hass
    # Home Assistant's exposed entities not set up: nothing counts as exposed.
    assert "homeassistant" not in hass.config.components
    assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is None
    await exposure(hass)
    expose(hass, rig.entity("sensor", "control_state"))
    assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is not None

    for name, value in (("_LLM_TOOLS", None), ("_SHOULD_EXPOSE", None)):
        with monkeypatch.context() as patch:
            patch.setattr(plugin_llm, name, value)
            assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is None
    for missing in ("ToolAnnotations", "ToolResult"):
        with monkeypatch.context() as patch:
            patch.delattr(llm, missing)
            assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is None


def test_the_pieces_are_looked_up_where_home_assistant_may_lack_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert plugin_llm._llm_tools() is not None
    assert plugin_llm._should_expose() is not None
    monkeypatch.setitem(sys.modules, "homeassistant.components.llm", None)
    monkeypatch.setitem(
        sys.modules, "homeassistant.components.homeassistant.exposed_entities", None
    )
    assert plugin_llm._llm_tools() is None
    assert plugin_llm._should_expose() is None


async def test_home_assistants_own_gathering_finds_them(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """Home Assistant's ``llm`` integration gathers the platform lazily — no dependency in the
    manifest — for the Assist set its MCP server and voice assistants use; no tool is reported
    as unprefixed or untagged, and each is called through Home Assistant's own instance."""
    await exposed_rig(rig)
    hass = rig.hass
    assert await async_setup_component(hass, "llm", {})
    from homeassistant.components.llm import async_get_tools

    caplog.set_level(logging.WARNING)
    gathered = await async_get_tools(hass, context(), llm.LLM_API_ASSIST)
    assert [tool.name for tool in gathered.tools if tool.name.startswith(DOMAIN)] == NAMES
    assert gathered.prompt is not None
    assert plugin_llm.PROMPT in gathered.prompt
    assert "prefixed" not in caplog.text
    assert "without an integration" not in caplog.text

    instance = await llm.async_get_api(hass, llm.LLM_API_ASSIST, context())
    served = {tool.name: tool for tool in instance.tools}
    assert set(served) >= set(NAMES)
    tool = served[f"{DOMAIN}__boiler_status"]
    result = await tool.async_call(hass, llm.ToolInput(tool.name, {}), instance.llm_context)
    assert isinstance(result, llm.ToolResult)
    assert result.error is False
    assert result.data["control"]["state"] == "disabled"


async def test_every_tool_is_named_tagged_described_and_read_only(rig: Rig) -> None:
    """Every name ``vtherm_smart_boiler__…``, ``integration`` set, read-only, not destructive,
    idempotent, not open-world; a title and a description for the model; parameters Home
    Assistant's MCP server can turn into a JSON schema — only the journal takes any."""
    await exposed_rig(rig)
    found = tools(rig.hass)
    assert list(found) == NAMES
    for tool in found.values():
        assert tool.name.startswith(f"{DOMAIN}__")
        assert tool.integration == DOMAIN
        assert tool.annotations == llm.ToolAnnotations(
            read_only=True, destructive=False, idempotent=True, open_world=False
        )
        assert tool.title
        assert tool.description is not None
        assert len(tool.description) > 80
        schema = probatio.to_openapi(
            tool.parameters, custom_serializer=llm.selector_serializer, openapi_version="3.1.0"
        )
        expected = {"hours", "limit"} if tool.name.endswith("journal") else set()
        assert set(schema["properties"]) == expected
        assert not schema.get("required")


# --- M2: the tools --------------------------------------------------------------------------


async def test_while_the_plugin_does_not_run_each_tool_answers_a_clear_error(rig: Rig) -> None:
    await exposed_rig(rig)
    hass = rig.hass
    found = tools(hass)
    assert rig.entry is not None
    assert await hass.config_entries.async_unload(rig.entry.entry_id)
    await hass.async_block_till_done()
    for tool in found.values():
        result = await tool.async_call(
            hass, llm.ToolInput(tool_name=tool.name, tool_args={}), context()
        )
        assert result.error is True
        assert result.data["error"] == "not_running"
        assert "not running" in result.data["message"]
    # Its entity still exposed, the tools are still offered: they say the plugin is not running.
    assert plugin_llm.async_get_tools(hass, context(), llm.LLM_API_ASSIST) is not None


async def test_wrong_arguments_answer_an_error_never_an_exception(rig: Rig) -> None:
    """Negative input: an argument a tool does not take, a value of the wrong type, out of
    range, not a number, true or false — an error result naming the problem."""
    await exposed_rig(rig)
    hass = rig.hass
    for name in ("boiler_status", "alarms", "burner", "heating_curve", "rooms", "hot_water"):
        result = await call(hass, name, anything=1)
        assert result.error is True
        assert result.data["error"] == "invalid_arguments"
    wrong: list[dict[str, Any]] = [
        {"hours": 0},
        {"hours": 168.5},
        {"hours": -24},
        {"hours": float("nan")},
        {"hours": float("inf")},
        {"hours": True},
        {"hours": "a day"},
        {"hours": None},
        {"hours": [24]},
        {"limit": 0},
        {"limit": 201},
        {"limit": False},
        {"limit": "ten"},
        {"hours": 24, "limit": 10, "since": 0},
    ]
    for args in wrong:
        result = await call(hass, "journal", **args)
        assert result.error is True, args
        assert result.data["error"] == "invalid_arguments", args
        assert result.data["message"], args
    tool = tools(hass)[f"{DOMAIN}__journal"]
    result = await tool.async_call(
        hass,
        llm.ToolInput(tool_name=tool.name, tool_args=[]),
        context(),  # type: ignore[arg-type]
    )
    assert (result.error, result.data["error"]) == (True, "invalid_arguments")


async def test_a_tool_that_fails_answers_an_error_and_logs_it(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await exposed_rig(rig)

    def broken(*_args: Any) -> Any:
        raise RuntimeError("broken")

    monkeypatch.setattr(plugin_llm, "alarms_view", broken)
    result = await call(rig.hass, "alarms")
    assert (result.error, result.data["error"]) == (True, "failed")
    assert "vtherm_smart_boiler__alarms" in caplog.text


async def test_boiler_status_from_the_running_entry(rig: Rig) -> None:
    await exposed_rig(rig)
    status = await answer(rig.hass, "boiler_status")
    assert status["temperature_unit"] == "°C"
    assert status["boiler_seen"] is True
    assert status["boiler_link_ok"] is True
    assert (status["burner_on"], status["hot_water_now"]) == (False, False)
    assert (status["flow"], status["outdoor"]) == (35.0, OUTDOOR)
    # Not mapped in the rig: unknown, never a guess.
    assert status["return"] is None
    assert status["pressure_bar"] is None
    control = status["control"]
    assert (control["on"], control["state"], control["state_text"]) == (False, "disabled", "Off")
    assert control["curve_water_now"] == float(rig.state("sensor", "curve_water_now").state)

    await rig.switch(True)
    await rig.advance(60)
    control = (await answer(rig.hass, "boiler_status"))["control"]
    assert (control["on"], control["state"]) == (True, "heating")
    assert control["heat_call"] is True
    assert control["water_asked"] is not None
    assert isinstance(control["reasons"], list)
    assert len(control["reasons_text"]) == len(control["reasons"])


async def test_boiler_status_in_fahrenheit(rig: Rig) -> None:
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await exposed_rig(rig)
    status = await answer(rig.hass, "boiler_status")
    assert status["temperature_unit"] == "°F"
    assert status["flow"] == 95.0  # 35 °C
    assert status["outdoor"] == 41.0  # 5 °C


async def test_boiler_status_without_control_and_before_the_first_look(
    hass: HomeAssistant,
) -> None:
    _boiler, entry = await monitoring(hass)
    await exposure(hass)
    coordinator = entry.runtime_data
    expose(hass, next(iter(own_entities(hass, coordinator).values())))
    status = await answer(hass, "boiler_status")
    assert status["control"] is None
    assert status["flow"] == 30.0
    curve = await answer(hass, "heating_curve")
    assert curve["set"] is False
    coordinator.data = None  # before the monitor's first look
    status = await answer(hass, "boiler_status")
    assert (status["boiler_seen"], status["flow"], status["burner_on"]) == (False, None, None)
    burner = await answer(hass, "burner")
    assert burner["metrics"] is None
    assert burner["verdict"] is None


async def test_alarms_with_names_reasons_and_check_points(rig: Rig) -> None:
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    coordinator.data = replace(
        coordinator.data,
        alarms={
            AlarmKind.FLUE_GAS_HIGH: Alarm(
                AlarmKind.FLUE_GAS_HIGH, True, Level.WARNING, value=92.0, limit=90.0
            ),
            AlarmKind.PRESSURE_FALLING: Alarm(AlarmKind.PRESSURE_FALLING, None, reason="held"),
        },
    )
    coordinator.whys["alarm_flue_gas_high"] = Why(
        facts=(Fact("flow", 42.0, Unit.TEMPERATURE), Fact("finding", "water_too_hot", Unit.CODE)),
        rows=(
            Row("climate.fake_living", "Living", (Fact("deficit", 1.5, Unit.DIFFERENCE),)),
            Row("climate.fake_bedroom", "Bedroom", ()),
        ),
    )
    expose(rig.hass, "climate.fake_living")  # the bedroom's thermostat is not exposed
    found = await answer(rig.hass, "alarms")
    (flue,) = found["alarms"]
    assert flue["key"] == "alarm_flue_gas_high"
    assert flue["name"] == "Flue gas too hot"
    assert (flue["level"], flue["level_text"]) == ("warning", "warning")
    assert flue["about"].startswith("The flue gas is hotter")
    assert (flue["limit"], flue["limit_unit"]) == (90.0, "°C")
    why = flue["why"]
    assert why["facts"][0] == {"key": "flow", "text": "Flow", "value": 42.0, "unit": "°C"}
    assert why["facts"][1]["value_text"] == "Water too hot"
    assert why["rooms"] == [
        {
            "room": "Living",
            "facts": [{"key": "deficit", "text": "Short by", "value": 1.5, "unit": "°C"}],
        }
    ]
    assert why["rooms_not_exposed"] == 1
    assert "Bedroom" not in str(found)
    # Judged now or not set up here — the pressure is not mapped: no entity, so not listed.
    assert "alarm_pressure_falling" not in [found["key"] for found in found["cannot_be_judged"]]
    assert all(unknown["name"] for unknown in found["cannot_be_judged"])
    checks = {check["key"]: check for check in found["checks"]}
    assert list(checks) == ["link", "signals", "boiler_fault", "pressure", "control", "verdict"]
    assert checks["link"]["name"] == "Boiler link"
    assert (checks["control"]["state"], checks["control"]["state_text"]) == ("off", "off")
    assert checks["control"]["codes_text"] == ["Off"]


async def test_the_journal_newest_first_within_its_window_and_limit(rig: Rig) -> None:
    await exposed_rig(rig)
    hass = rig.hass
    await rig.switch(True)
    await rig.advance(120)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    assert coordinator.journal is not None
    found = await answer(hass, "journal")
    entries = found["entries"]
    assert found["window"]["hours"] == 24
    assert found["kept_days"] == 14
    assert entries, found
    times = [entry["time"] for entry in entries]
    assert times == sorted(times, reverse=True)
    assert entries[-1]["kind"] == "started"
    assert entries[-1]["text"] == "The plugin started"
    assert all(entry["text"] for entry in entries)

    limited = await answer(hass, "journal", limit=1)
    assert len(limited["entries"]) == 1
    assert limited["left_out"] == len(entries) - 1
    assert limited["entries"][0] == entries[0]

    # A water entry and an alarm, each with its texts and the water in Home Assistant's unit.
    now = coordinator.data.now
    coordinator.journal._entries.extend(
        [
            Entry(now, Kind.WATER, value=45.0, previous=40.0, reasons=("control_off",)),
            Entry(
                now,
                Kind.ALARM_ON,
                subject="long_burn",
                level="warning",
                reasons=("water_too_cool",),
                why=Why(starts=(Row(str(int(now)), "", (Fact("trigger", "call", Unit.CODE),)),)),
            ),
            Entry(now, Kind.CALL_OFF, reasons=("no_demand",)),
            Entry(now, Kind.SETTINGS, subject="page", reasons=("curve",)),
            Entry(now, Kind.STOPPED, cause="reload"),
            Entry(now, Kind.ALARM_OFF, subject="long_burn", cause="cleared", duration=600.0),
        ]
    )
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    newest = (await answer(hass, "journal", hours=1, limit=6))["entries"]
    by_kind = {entry["kind"]: entry for entry in newest}
    water = by_kind["water"]
    assert (water["value"], water["previous"]) == (113.0, 104.0)
    assert water["text"] == "Water 113 °F (was 104 °F)"
    alarm = by_kind["alarm_on"]
    assert (alarm["subject_name"], alarm["text"]) == ("Long burn without warming", "Warning raised")
    assert alarm["reasons_text"] == ["Water too cool for the rooms"]
    assert alarm["why"]["starts"][0]["facts"][0]["value_text"] == "VT called"
    assert by_kind["call_off"]["reasons_text"][0] != "no_demand"
    assert by_kind["settings"]["reasons_text"] == ["Heating curve"]
    assert by_kind["stopped"]["cause_text"] == "A reload"
    assert (by_kind["alarm_off"]["cause_text"], by_kind["alarm_off"]["duration_s"]) == (
        "Cleared",
        600,
    )

    # Two hours on, the last hour holds none of those entries; seven days hold them all.
    await rig.advance(7200, step=600)
    recent = await answer(hass, "journal", hours=1, limit=200)
    assert not {"settings", "stopped", "alarm_on", "alarm_off"} & {
        entry["kind"] for entry in recent["entries"]
    }
    week = await answer(hass, "journal", hours=168, limit=200)
    assert week["window"]["hours"] == 168
    assert len(week["entries"]) >= len(entries) + 6


async def test_burner_answers_as_its_sensors_show(rig: Rig) -> None:
    await exposed_rig(rig)
    burner = await answer(rig.hass, "burner")
    verdict = burner["verdict"]
    state = rig.state("sensor", "verdict")
    assert verdict["state"] == (None if state.state == "unknown" else state.state)
    assert [reason["code"] for reason in verdict["reasons"]] == [
        reason["code"] for reason in state.attributes["reasons"]
    ]
    assert all(reason["text"] for reason in verdict["reasons"])
    metrics = burner["metrics"]
    assert burner["analysed_at"] is not None  # the setup's first analysis
    assert metrics is not None
    assert list(metrics) == [
        "starts_per_hour",
        "median_burn",
        "short_burn_share",
        "burner_hours",
        "condensing_share",
    ]
    assert rig.entry is not None
    compared = 0
    for key, metric in metrics.items():
        entity_id = er.async_get(rig.hass).async_get_entity_id(
            "sensor", DOMAIN, f"{rig.entry.entry_id}_{key}"
        )
        if entity_id is None:  # its feature not set up here: no sensor
            continue
        state = rig.hass.states.get(entity_id)
        assert state is not None
        shown = None if state.state == "unknown" else float(state.state)
        assert metric["value"] == shown, key
        compared += 1
    assert compared >= 3
    assert metrics["starts_per_hour"]["name"] == "Heating starts per hour"
    assert metrics["starts_per_hour"]["unit"] == "/h"


async def test_heating_curve_with_control_and_its_suggestion(rig: Rig) -> None:
    await exposed_rig(rig)
    curve = await answer(rig.hass, "heating_curve")
    water = rig.state("sensor", "curve_water_now")
    assert curve["set"] is True
    assert (curve["slope"], curve["shift"]) == (1.0, 0.0)
    assert curve["water_now"] == float(water.state)
    assert curve["lowest_water"] == water.attributes["lowest_water"]
    assert curve["highest_water"] == water.attributes["highest_water"]
    assert curve["drives_boiler"] is False
    assert curve["outdoor_source_text"]
    suggestion = curve["mild_days_lowest_water"]
    assert suggestion is not None
    assert "state" in suggestion

    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    fahrenheit = await answer(rig.hass, "heating_curve")
    assert fahrenheit["temperature_unit"] == "°F"
    assert fahrenheit["water_now"] == round(curve["water_now"] * 9 / 5 + 32, 1)


async def test_rooms_only_those_whose_thermostat_is_exposed(rig: Rig) -> None:
    """The rooms' tool tells a VT thermostat only while its climate is exposed to the assistant
    — none otherwise, and nothing of the others."""
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    rig.zones.thermostats["bedroom"].name = "Bedroom"
    await exposed_rig(rig)
    await rig.advance(60)
    hass = rig.hass
    assert (await answer(hass, "rooms"))["rooms"] == []
    living = rig.zones.entities["living"]
    expose(hass, living)
    found = await answer(hass, "rooms")
    (room,) = found["rooms"]
    assert room["entity_id"] == living
    assert (room["role"], room["calling"], room["needs_heat_most"]) == ("room", True, True)
    assert room["shortfall"] == 1.0
    assert (room["window"], room["window_text"]) == ("closed", "Closed")
    assert [circuit["needs_heat_most"] for circuit in room["circuits"]] == [True]
    assert "bedroom" not in str(found).lower()


async def test_hot_water_its_charges_and_heat_now(rig: Rig) -> None:
    await exposed_rig(rig)
    rig.dhw = True
    await rig.advance(300)
    rig.dhw = False
    await rig.advance(60)
    found = await answer(rig.hass, "hot_water")
    assert found["signal_linked"] is True
    assert found["tank"] is False
    assert found["heating_hot_water_now"] is False
    last = found["last"]
    assert last is not None
    assert last["minutes"] >= 4.0
    assert found["today"]["charges"] >= 1
    heat_now = found["heat_now"]
    assert heat_now is not None
    assert heat_now["available"] is False  # a combi: no tank to heat


async def test_hot_water_without_its_signal(hass: HomeAssistant) -> None:
    _boiler, entry = await monitoring(hass)
    await exposure(hass)
    expose(hass, next(iter(own_entities(hass, entry.runtime_data).values())))
    found = await answer(hass, "hot_water")
    assert (found["signal_linked"], found["last"], found["running"]) == (False, None, None)


async def test_a_second_entry_set_up_after_the_first_unloads(rig: Rig) -> None:
    """The tools answer from the entry that runs now, found at each call."""
    await exposed_rig(rig)
    assert rig.entry is not None
    found = tools(rig.hass)
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await set_up(rig, add_entry(rig, options(rig.zones)))
    tool = found[f"{DOMAIN}__boiler_status"]
    result = await tool.async_call(
        rig.hass, llm.ToolInput(tool_name=tool.name, tool_args={}), context()
    )
    assert result.error is False


async def test_evidence_and_entries_are_told_field_by_field(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every kind of fact an event's evidence keeps, and every field a journal entry carries,
    told with its words and in Home Assistant's unit; codes without a text stay codes."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°F", ASSISTANT)
    expose(rig.hass, "climate.a")
    expose(rig.hass, "climate.b")
    assert plugin_llm._why(ask, None) is None
    assert ask.state_text("sensor", "verdict", None) is None
    assert ask.text("sensor", "verdict", "reasons", None) is None
    told = plugin_llm._why(
        ask,
        {
            "facts": [
                ["run_start", 1_768_204_800, "moment"],
                ["run_length", 5400, "duration"],
                ["modulation_mean", 80.0, "percent"],
                ["min_power", 4000, "power"],
                ["short_calls", 3, "count"],
                ["paused_by", ["climate.a", "climate.b", "climate.hidden"], "rows"],
                ["deficit", 2.0, "difference"],
                ["outdoor", None, "temperature"],
                ["unknown_code", "nothing", "code"],
            ],
            "rows": [
                {"key": "climate.a", "label": "Living", "facts": []},
                {"key": "climate.b"},
                {"key": "climate.hidden", "label": "Hidden", "facts": []},
            ],
            "cut": 2,
            "starts": [{"key": "not a moment", "facts": []}],
            "starts_cut": 5,
        },
    )
    assert told is not None
    facts = {fact["key"]: fact for fact in told["facts"]}
    assert facts["run_start"]["value"].startswith("2026-01-1")
    assert (facts["run_length"]["value"], facts["run_length"]["unit"]) == (5400, "s")
    assert facts["modulation_mean"]["unit"] == "%"
    assert facts["min_power"]["unit"] == "W"
    assert "unit" not in facts["short_calls"]
    assert facts["paused_by"]["value"] == ["Living", "climate.b"]
    assert facts["paused_by"]["not_exposed"] == 1
    assert told["rooms_not_exposed"] == 1
    assert "Hidden" not in str(told)
    assert (facts["deficit"]["value"], facts["deficit"]["unit"]) == (3.6, "°F")
    assert facts["outdoor"]["value"] is None
    assert (facts["unknown_code"]["text"], facts["unknown_code"]["value_text"]) == (
        "unknown_code",
        "nothing",
    )
    assert (told["rooms_not_shown"], told["starts_not_shown"]) == (2, 5)
    assert told["starts"] == [{"time": "not a moment", "facts": []}]

    entry = plugin_llm._entry(
        ask,
        {
            "at": 1_768_204_800.0,
            "kind": "alarm_changed",
            "subject": "outdoor_sensor_problem",
            "level": "alarm",
            "was_level": "warning",
            "was_reason": "stuck",
            "reasons": ["deviates"],
            "since": 1_768_200_000.0,
            "cause": "still_on",
        },
    )
    assert entry["text"] == "Changed"
    assert entry["reasons_text"] == [
        ask.text("binary_sensor", "outdoor_sensor_problem", "status", "deviates")
    ]
    assert entry["was_level"] == "warning"
    assert entry["was_reason_text"] == ask.text(
        "binary_sensor", "outdoor_sensor_problem", "status", "stuck"
    )
    assert entry["since"].startswith("2026-01-1")
    assert entry["cause_text"] == "Still on after the restart"
    water = plugin_llm._entry(ask, {"at": 1.0, "kind": "water", "value": 40.0})
    assert water["text"] == "Water set to 104 °F"
    raised = plugin_llm._entry(ask, {"at": 1.0, "kind": "alarm_on", "subject": "x"})
    assert raised["text"] == "Alarm raised"
    unknown = plugin_llm._entry(ask, {"at": 1.0, "kind": "something_new"})
    assert unknown["text"] == "something_new"

    def reasons(*_args: Any) -> dict[str, Any]:
        return {
            "reasons": [
                {"code": "frequent_starts", "cause": "vt_calls"},
                {"code": "monitored_days", "detail": "estimate_only"},
            ],
            "provisional": True,
            "heating_days": 3,
            "days_under_control": 0,
            "monitoring_since": None,
            "sizing": None,
        }

    monkeypatch.setattr(plugin_llm, "verdict_attributes", reasons)
    verdict = plugin_llm._verdict(ask)
    first, second = verdict["reasons"]
    assert first["cause_text"] == ask.text("sensor", "verdict", "cause", "vt_calls")
    assert second["detail_text"] == ask.text("sensor", "verdict", "detail", "estimate_only")

    with pytest.raises(NotImplementedError):
        plugin_llm.ReadTool(None).answer(ask, {})


async def test_without_a_journal_or_heat_now_yet(rig: Rig) -> None:
    """An entry running before its journal or its "heat now" are set up: the journal says the
    plugin is not running, hot water tells no "heat now"."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    journal, runner = coordinator.journal, coordinator.heat_now
    coordinator.journal, coordinator.heat_now = None, None
    try:
        result = await call(rig.hass, "journal")
        assert (result.error, result.data["error"]) == (True, "not_running")
        assert (await answer(rig.hass, "hot_water"))["heat_now"] is None
    finally:
        coordinator.journal, coordinator.heat_now = journal, runner
