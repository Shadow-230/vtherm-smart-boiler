"""The boiler's data for AI assistants (``docs/en/development/plans/plan-m-mcp.md``, M1, M2).

The plugin adds nine read-only tools to Home Assistant's "Assist" set of AI tools through an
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

import json
import logging
import re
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
from custom_components.vtherm_smart_boiler.config_flow import SETTING_GROUPS
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.alarms import Alarm, AlarmKind, Level
from custom_components.vtherm_smart_boiler.core.building import EarlyValue, WaitsFor
from custom_components.vtherm_smart_boiler.core.controller import ControlMode
from custom_components.vtherm_smart_boiler.core.journal import Change, Entry, Kind
from custom_components.vtherm_smart_boiler.core.parameters import ParameterKey
from custom_components.vtherm_smart_boiler.core.why import Fact, Row, Unit, Why
from custom_components.vtherm_smart_boiler.panel import page_texts
from custom_components.vtherm_smart_boiler.websocket_api import own_entities

from .test_alarms_command import found_problems
from .test_control import (  # the rig fixture comes with them
    OUTDOOR,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    start,
)
from .test_vt_safety import (  # the bench fixture comes with them
    DELAY,
    HOUR,
    LIVING_NAME,
    SENSOR,
    Bench,
    attributes,
    bench,  # noqa: F401
    cut_room,
    house,
    is_on,
    jump,
    lose,
    stamp,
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
        "analyses",
        "heating_curve",
        "rooms",
        "hot_water",
        "settings",  # I22.20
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
    asking; then the nine tools and the prompt — for Assist only, never for another set."""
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
    Assistant's MCP server can turn into a JSON schema — only the journal and the settings
    (I22.20: one group) take any."""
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
        expected = {
            f"{DOMAIN}__journal": {"hours", "limit"},
            f"{DOMAIN}__settings": {"group"},
        }.get(tool.name, set())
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
    names = (
        "boiler_status",
        "alarms",
        "burner",
        "analyses",
        "heating_curve",
        "rooms",
        "hot_water",
        "settings",
    )
    for name in names:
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
    assert "outdoor" not in flue  # only the outdoor sensor's alarm tells what it found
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


# --- the outdoor sensor's alarm tells what it found (W21) --------------------------------------

OUTDOOR_ALARM = "alarm_outdoor_silent"
SET_NOT_EXPOSED = "an entity, not exposed"  # how a hidden entity is told, as everywhere


async def outdoor_alarm(rig: Rig, *exposed: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The alarms tool's answer with the plugin's entity and ``exposed`` exposed to Assist: the
    outdoor alarm's item and the whole answer. No other alarm's item has the key ``outdoor``."""
    assert rig.entry is not None
    await exposure(rig.hass)
    expose(rig.hass, next(iter(own_entities(rig.hass, rig.entry.runtime_data).values())))
    for entity in exposed:
        expose(rig.hass, entity)
    found = await answer(rig.hass, "alarms")
    (item,) = [alarm for alarm in found["alarms"] if alarm["key"] == OUTDOOR_ALARM]
    assert not [a for a in found["alarms"] if a["key"] != OUTDOOR_ALARM and "outdoor" in a]
    return item, found


@pytest.mark.parametrize("sensor_exposed", [True, False], ids=["sensor_exposed", "sensor_hidden"])
@pytest.mark.parametrize("room_exposed", [True, False], ids=["room_exposed", "room_hidden"])
async def test_the_outdoor_alarm_tells_its_sensor_since_and_cut_rooms_naming_only_the_exposed(
    rig: Rig, bench: Bench, sensor_exposed: bool, room_exposed: bool
) -> None:
    await cut_room(rig, bench)
    living = rig.zones.entities["living"]
    own = attributes(rig)  # the alarm's own entity: the sensors, since when, the rooms by name
    assert own["rooms_held"] == [LIVING_NAME]
    item, found = await outdoor_alarm(
        rig, *([SENSOR] if sensor_exposed else []), *([living] if room_exposed else [])
    )
    outdoor = item["outdoor"]
    assert outdoor["sensors"] == ([SENSOR] if sensor_exposed else [SET_NOT_EXPOSED])
    assert outdoor["silent_since"] == own["silent_since"]
    assert outdoor["silent_since"] is not None
    assert outdoor["rooms_cut"] == ([LIVING_NAME] if room_exposed else [])
    assert set(outdoor) == {"sensors", "silent_since", "rooms_cut"} | (
        set() if room_exposed else {"rooms_not_exposed"}
    )
    if not room_exposed:
        assert outdoor["rooms_not_exposed"] == 1
    text = json.dumps(found)  # nothing that is not exposed is told, anywhere in the answer
    assert (SENSOR in text) is sensor_exposed
    assert (LIVING_NAME in text) is room_exposed
    assert living not in text  # a room is told by its name, never by its thermostat's ID


async def test_of_two_cut_rooms_only_the_exposed_one_is_named_and_the_other_counted(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.1)
    bench.room("den", duty=0.1, clock=stamp(rig, 0.0))
    await lose(rig, bench)
    bench.start("living")
    bench.start("den")
    await jump(rig, 2 * HOUR)
    assert is_on(rig)
    names = attributes(rig)["rooms_held"]
    assert len(names) == 2
    (den,) = [name for name in names if name != LIVING_NAME]
    item, found = await outdoor_alarm(rig, SENSOR, rig.zones.entities["living"])
    assert item["outdoor"]["rooms_cut"] == [LIVING_NAME]
    assert item["outdoor"]["rooms_not_exposed"] == 1
    text = json.dumps(found)
    assert den not in text
    assert rig.zones.entities["den"] not in text


@pytest.mark.parametrize("exposed", ["child", "parent"])
async def test_a_cut_room_under_a_parent_is_named_by_its_own_thermostat_never_the_parents(
    rig: Rig, bench: Bench, exposed: str
) -> None:
    """A room with two kinds of devices has a thermostat per kind under a parent: the cut one is
    the child, told by its own name where its own thermostat is exposed — an exposed parent does
    not expose it, and an unexposed parent's name is never told."""
    await cut_room(rig, bench)
    living = rig.zones.entities["living"]
    parent = rig.zones.add("parent")
    rig.zones.thermostats["parent"].name = "Parent room"
    rig.zones.configure(
        "parent",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living],
    )
    item, found = await outdoor_alarm(rig, SENSOR, living if exposed == "child" else parent)
    outdoor = item["outdoor"]
    text = json.dumps(found)
    assert "Parent room" not in text
    assert parent not in text
    assert living not in text
    if exposed == "child":
        assert outdoor["rooms_cut"] == [LIVING_NAME]
        assert "rooms_not_exposed" not in outdoor
    else:
        assert outdoor["rooms_cut"] == []
        assert outdoor["rooms_not_exposed"] == 1
        assert LIVING_NAME not in text


async def test_before_any_room_is_cut_the_outdoor_alarm_tells_the_sensor_and_no_room(
    rig: Rig, bench: Bench
) -> None:
    """The early warning: the sensor has been gone for half VT's delay, no room is cut yet."""
    await house(rig, bench)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    assert is_on(rig)
    own = attributes(rig)
    assert own["rooms_held"] == []
    item, _found = await outdoor_alarm(rig, SENSOR, rig.zones.entities["living"])
    assert item["outdoor"] == {
        "sensors": [SENSOR],
        "silent_since": own["silent_since"],
        "rooms_cut": [],  # and no count of rooms not exposed: there are none cut
    }
    assert own["silent_since"] is not None


async def test_with_its_finding_gone_the_outdoor_alarm_tells_nothing_found(
    rig: Rig, bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The alarm held through a look that could not judge: its last finding is gone."""
    await cut_room(rig, bench)
    told = plugin_llm._outdoor_silent

    def its_finding_gone(ask: Any) -> dict[str, Any]:
        # For this read alone: a look of the monitor's under way would find it again.
        found, ask.coordinator.outdoor_finding = ask.coordinator.outdoor_finding, None
        try:
            return told(ask)
        finally:
            ask.coordinator.outdoor_finding = found

    monkeypatch.setattr(plugin_llm, "_outdoor_silent", its_finding_gone)
    item, found = await outdoor_alarm(rig, SENSOR, rig.zones.entities["living"])
    assert item["outdoor"] == {"sensors": [], "silent_since": None, "rooms_cut": []}
    assert SENSOR not in json.dumps(found)


async def test_a_trend_short_of_samples_says_what_it_lacks(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I31.10: an alarm that cannot be judged for too few samples says which window lacks how
    many, as the alarms command does; one that cannot be judged otherwise carries nothing."""
    await exposed_rig(rig)
    short = {"window": "recent", "samples": 7, "needed": 15, "hours": 72.0}
    view = {
        "alarms": [],
        "unknown": ["alarm_pressure_falling", "alarm_frequent_starts"],
        "shortfalls": {"alarm_pressure_falling": short},
        "checks": [],
    }
    monkeypatch.setattr(plugin_llm, "alarms_view", lambda _hass, _coordinator: view)
    found = await answer(rig.hass, "alarms")
    falling, starts = found["cannot_be_judged"]
    assert (falling["key"], falling["short_of"]) == ("alarm_pressure_falling", short)
    assert (falling["reason"], falling["reason_text"]) == (None, None)  # not mapped in the rig
    assert starts["key"] == "alarm_frequent_starts"
    assert "short_of" not in starts


async def test_an_alarm_that_cannot_be_judged_says_why_where_its_entity_does(rig: Rig) -> None:
    """The reason with its own alarm's words; an alarm that gives none, and one the monitor does
    not judge (rooms keep calling), say none."""
    await exposed_rig(rig)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    silent, starts = AlarmKind.OUTDOOR_SILENT, AlarmKind.FREQUENT_STARTS
    coordinator.data = replace(
        coordinator.data,
        alarms={
            silent: Alarm(silent, None, reason="no_zone_data"),
            starts: Alarm(starts, None),
        },
    )
    found = {item["key"]: item for item in (await answer(rig.hass, "alarms"))["cannot_be_judged"]}
    told = found["alarm_outdoor_silent"]
    assert told["reason"] == "no_zone_data"
    assert told["reason_text"].startswith("No room's outdoor clock can be read now")
    for key in ("alarm_frequent_starts", "rooms_keep_calling"):
        assert (found[key]["reason"], found[key]["reason_text"]) == (None, None), key

    coordinator.data = None  # before the monitor's first look
    assert (await answer(rig.hass, "alarms"))["cannot_be_judged"] == []


async def test_what_keeps_control_from_running_is_named_by_both_tools(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A blocker, told with its words by the status — control off too — and by the alarms' check
    point, a problem there; none while control runs."""
    await exposed_rig(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control

    async def told() -> tuple[dict[str, Any], dict[str, Any]]:
        control = (await answer(rig.hass, "boiler_status"))["control"]
        checks = (await answer(rig.hass, "alarms"))["checks"]
        return control, next(check for check in checks if check["key"] == "control")

    await rig.switch(True)
    await rig.advance(60)
    control, point = await told()
    assert (control["blockers"], control["blockers_text"]) == ([], [])
    assert (control["latched_by"], control["latched_by_text"]) == ([], [])
    assert point["state"] == "ok"

    text = "VT's central boiler is not set up or lacks a command"
    monkeypatch.setattr(unit, "_run_blockers", lambda _now: ["vt_central_boiler_not_set"])
    await rig.advance(60)
    control, point = await told()
    assert control["state"] == "not_allowed"
    assert control["blockers"] == ["vt_central_boiler_not_set"]
    assert control["blockers_text"] == [text]
    assert point["state"] == "problem"
    assert point["codes_text"] == ["Not allowed", text]

    await rig.switch(False)
    await rig.advance(60)
    control, point = await told()
    assert (control["state"], control["blockers_text"]) == ("disabled", [text])
    assert (point["state"], point["codes_text"]) == ("off", ["Off"])


async def test_control_given_back_for_good_names_the_alarm_that_did_it(rig: Rig) -> None:
    """Handed back until switched off and on: the status and the check point say after what; a
    code without words of its own is told as it is."""
    await exposed_rig(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    unit._status = replace(
        unit.status,
        enabled=True,
        mode=ControlMode.HANDED_BACK,
        latched_by=("outside_change", "some_new_code"),
    )
    control = (await answer(rig.hass, "boiler_status"))["control"]
    texts = ["Another controller changed a value: the plugin stepped aside", "some_new_code"]
    assert control["latched_by"] == ["outside_change", "some_new_code"]
    assert control["latched_by_text"] == texts
    checks = (await answer(rig.hass, "alarms"))["checks"]
    point = next(check for check in checks if check["key"] == "control")
    assert (point["state"], point["codes_text"]) == ("problem", ["Handed back", *texts])


async def test_the_diagnosis_check_names_its_problems_in_words(rig: Rig) -> None:
    """I31.2: the diagnosis's check point gives its verdict, then each problem it found, in Home
    Assistant's language."""
    await exposed_rig(rig)
    await found_problems(rig)
    found = await answer(rig.hass, "alarms")
    verdict = next(check for check in found["checks"] if check["key"] == "verdict")
    assert verdict["codes"] == ["worth_a_look", "frequent_starts", "start_loss_high"]
    assert verdict["codes_text"] == ["Worth a look", "Frequent starts", "Much fuel lost to starts"]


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
    # I22 (the owner's decision of 2026-12-08): the comfort correction is not offered, and the
    # tool says nothing of it.
    assert not [key for key in curve if "correction" in key]

    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    fahrenheit = await answer(rig.hass, "heating_curve")
    assert fahrenheit["temperature_unit"] == "°F"
    assert fahrenheit["water_now"] == round(curve["water_now"] * 9 / 5 + 32, 1)


async def test_heating_curve_tells_the_burns_that_could_not_be_judged(rig: Rig) -> None:
    """W54: the assistant's answer follows the sensor's attributes: the state ``undecided`` with
    its text, no value, the burns counted and the undecided ones — never a number made up."""
    from homeassistant.util import dt as dt_util

    from .harness import analyse_now
    from .test_minimum_flow_bands import bands_of, day_with

    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry is not None else None
    assert coordinator is not None
    now = dt_util.utcnow().timestamp()
    coordinator.daily = {
        now - 3 * 86400.0: day_with(
            now - 3 * 86400.0, coordinator.settings_key, bands_of((50, 30, 12, 6))
        )
    }
    await analyse_now(coordinator)
    sensor = rig.state("sensor", "lowest_water_suggestion").attributes
    suggestion = (await answer(rig.hass, "heating_curve"))["mild_days_lowest_water"]
    assert suggestion["state"] == "undecided"
    assert suggestion["value"] is None
    assert suggestion["state_text"]
    assert suggestion["state_text"] != "undecided"
    assert suggestion["counted_burns"] == 30
    assert suggestion["undecided_burns"] == sensor["undecided_burns"] == 6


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


@pytest.mark.parametrize(
    ("exposed_children", "parent_exposed"),
    [
        (("living", "floor"), True),
        (("floor",), True),
        ((), True),
        (("living", "floor"), False),
        ((), False),
    ],
    ids=["all_children", "one_of_two", "no_child", "parent_hidden", "nothing_exposed"],
)
async def test_a_parent_drives_only_the_children_exposed_and_counts_the_others(
    rig: Rig, exposed_children: tuple[str, ...], parent_exposed: bool
) -> None:
    """A parent thermostat's ``drives`` names only the driven thermostats exposed to the assistant,
    by their own thermostat's names; the others are counted in ``drives_not_exposed``, a key that
    is present only where the count is above 0. Any other role drives nothing and has no such key.
    No name nor entity ID of a child that is not exposed appears anywhere in the answer; a parent
    that is not exposed has no row and nothing of it is told."""
    names = {"living": "Living floor", "floor": "Bath floor"}
    floor = rig.zones.add("floor", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    parent = rig.zones.add("parent", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living = rig.zones.entities["living"]
    for zone, name in names.items():
        rig.zones.thermostats[zone].name = name
    rig.zones.thermostats["parent"].name = "Parent room"
    rig.zones.configure(
        "parent",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living, floor],
    )
    await exposed_rig(rig)
    await rig.advance(60)
    ids = {"living": living, "floor": floor}
    for zone in exposed_children:
        expose(rig.hass, ids[zone])
    if parent_exposed:
        expose(rig.hass, parent)
    found = await answer(rig.hass, "rooms")
    rows = {row["entity_id"]: row for row in found["rooms"]}
    hidden = [zone for zone in ids if zone not in exposed_children]
    assert set(rows) == {ids[zone] for zone in exposed_children} | (
        {parent} if parent_exposed else set()
    )
    if parent_exposed:
        row = rows[parent]
        assert row["role"] == "parent"
        assert sorted(row["drives"]) == sorted(names[zone] for zone in exposed_children)
        if hidden:
            assert row["drives_not_exposed"] == len(hidden)
        else:
            assert "drives_not_exposed" not in row
    else:
        assert parent not in rows
    for entity_id, row in rows.items():
        if entity_id != parent:  # a thermostat of any other role drives nothing
            assert row["drives"] == []
            assert "drives_not_exposed" not in row
            # A room under a parent is named by the parent's name, and by its own thermostat's
            # name where the parent is not exposed to the assistant asking.
            own = next(names[zone] for zone in ids if ids[zone] == entity_id)
            assert row["name"] == own
            assert row["room"] == ("Parent room" if parent_exposed else own)
    text = json.dumps(found)
    for zone in hidden:
        assert names[zone] not in text
        assert ids[zone] not in text
    if not parent_exposed:
        assert parent not in text
        assert "Parent room" not in text
        assert "drives_not_exposed" not in text


@pytest.mark.parametrize("parent_exposed", [False, True], ids=["parent_hidden", "parent_exposed"])
async def test_a_list_names_two_rooms_under_one_parent_once_as_the_count_counts_them(
    rig: Rig, parent_exposed: bool
) -> None:
    """Two children of one parent, both exposed, both in a list of rooms (the locked ones, the small
    ones, those that lift the limits): the list holds one name, the count beside it is 1. Where the
    parent is not exposed that name is the first child's own thermostat's name — never the
    parent's, nor the second child's —; where it is exposed, the parent's."""
    floor = rig.zones.add("floor", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    parent = rig.zones.add("parent", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living = rig.zones.entities["living"]
    rig.zones.thermostats["living"].name = "Living floor"
    rig.zones.thermostats["floor"].name = "Bath floor"
    rig.zones.thermostats["parent"].name = "Parent room"
    rig.zones.configure(
        "parent",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living, floor],
    )
    await exposed_rig(rig)
    await rig.advance(60)
    expose(rig.hass, living)
    expose(rig.hass, floor)
    if parent_exposed:
        expose(rig.hass, parent)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    for rooms in ([living, floor], [floor, living]):
        told = plugin_llm._rooms_told(ask, rooms)
        first = "Living floor" if rooms[0] == living else "Bath floor"
        assert told == ["Parent room" if parent_exposed else first]
        assert len(coordinator.link.zone_names(rooms)) == len(told) == 1
    # One room alone is told by its own name without a parent, and the list of none is empty.
    assert plugin_llm._rooms_told(ask, [floor]) == [
        "Parent room" if parent_exposed else "Bath floor"
    ]
    assert plugin_llm._rooms_told(ask, []) == []


async def test_hot_water_its_charges_and_the_heat_now_request(rig: Rig) -> None:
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
    # I22.4: the built-in run went; the request is told instead, once it runs (``None`` before).
    assert "heat_now" not in found
    request = found["heat_now_request"]
    assert request is None or request["on"] is False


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
    first = plugin_llm._entry(
        ask, {"at": 1.0, "kind": "mixing_target", "subject": "floor", "value": 30.0}
    )
    # I28.5: no "(was ?)" for the first value; I29.7: the circuit's setpoint, by that name.
    assert first["text"] == "Mixed water setpoint set to 86 °F"
    moved = plugin_llm._entry(
        ask,
        {"at": 1.0, "kind": "mixing_target", "subject": "floor", "value": 30.0, "previous": 25.0},
    )
    assert moved["text"] == "Mixed water setpoint 86 °F (was 77 °F)"
    raised = plugin_llm._entry(ask, {"at": 1.0, "kind": "alarm_on", "subject": "x"})
    assert raised["text"] == "Alarm raised"
    unknown = plugin_llm._entry(ask, {"at": 1.0, "kind": "something_new"})
    assert unknown["text"] == "something_new"
    # The hold of VT's "off" (I26.2): seconds, never a temperature — in °F too (the owner's
    # boiler, 2026-12-13: "held 60 °C"); its rule in the page's words, as the page tells it.
    hold = plugin_llm._entry(
        ask,
        {"at": 1.0, "kind": "vt_off_hold", "value": 60.0, "previous": 90.0, "reasons": ["learned"]},
    )
    assert hold["text"] == 'VT\'s "off" now held 60 s'
    assert (hold["value_s"], hold["previous_s"], hold["previous_text"]) == (60.0, 90.0, "was 90 s")
    assert "value" not in hold
    assert "previous" not in hold
    assert hold["reasons_text"] == ["learned: how soon the rooms called again over the last week"]
    at_once = plugin_llm._entry(ask, {"at": 1.0, "kind": "vt_off_hold", "value": 0.0})
    assert at_once["text"] == 'VT\'s "off" now followed at once'
    # Negative: no value, or one that is no number of seconds, tells only that the hold moved.
    for wrong in (None, "60", float("nan"), True):
        plain = plugin_llm._entry(ask, {"at": 1.0, "kind": "vt_off_hold", "value": wrong})
        assert plain["text"] == 'The hold of VT\'s "off" changed', wrong
        assert "value_s" not in plain

    def reasons(*_args: Any) -> dict[str, Any]:
        return {
            "reasons": [
                {"code": "frequent_starts", "cause": "vt_calls"},
                {"code": "monitored_days", "detail": "house_not_measured"},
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
    assert second["detail_text"] == ask.text("sensor", "verdict", "detail", "house_not_measured")

    # How far the measuring has got, of two values the one with the fewer days, in °F here.
    loss = EarlyValue(None, None, None, 13, 7.4, WaitsFor.DAYS)
    threshold = EarlyValue(None, None, None, 4, 3.0, WaitsFor.DAYS, relative=False)
    both = {ParameterKey.LOSS_COEFFICIENT: loss, ParameterKey.HEATING_THRESHOLD: threshold}

    def measuring(early: dict[ParameterKey, EarlyValue], detail: str) -> dict[str, Any] | None:
        assert coordinator is not None
        monkeypatch.setattr(coordinator, "data", replace(coordinator.data, early=early))
        return plugin_llm._measuring(ask, detail)

    assert measuring(both, "heat_loss_not_measured") == {
        "heating_days": 13,
        "heating_days_needed": 21,
        "outdoor_spread": 13.3,
        "outdoor_spread_needed": 14.4,
        "outdoor_spread_unit": "°F",
        "waits_for": "days",
    }
    for detail in ("house_not_measured", "heating_threshold_not_measured"):
        slowest = measuring(both, detail)
        assert slowest is not None
        assert slowest["heating_days"] == 4, detail
    told = plugin_llm._verdict(ask)["reasons"]
    assert "measuring" not in told[0]
    assert told[1]["measuring"]["heating_days"] == 4
    # Negative: something else is missing first, a code that is not known, or nothing counted yet.
    for detail in ("min_power_missing", "outdoor_missing", "heat_not_known", "estimate_only", ""):
        assert measuring(both, detail) is None, detail
    assert measuring({}, "house_not_measured") is None
    assert "measuring" not in plugin_llm._verdict(ask)["reasons"][1]
    monkeypatch.setattr(coordinator, "data", None)
    assert plugin_llm._measuring(ask, "house_not_measured") is None

    with pytest.raises(NotImplementedError):
        plugin_llm.ReadTool(None).answer(ask, {})


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_every_journal_kind_is_told_with_its_words_and_its_unit(
    rig: Rig, language: str
) -> None:
    """Every kind the journal keeps is told by the AI tools in the page's words, no placeholder
    left; a water value in Home Assistant's unit (°F here), the hold of VT's "off" in seconds. A
    kind whose page text names a value is a water or a seconds kind — so a new kind with another
    unit cannot slip through as a temperature, as the hold did (2026-12-13)."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    texts = page_texts(language)
    ask = plugin_llm.Ask(rig.hass, coordinator, texts, "°F", ASSISTANT)
    water, seconds = plugin_llm.JOURNAL_WATER_KINDS, plugin_llm.JOURNAL_SECONDS_KINDS
    building = plugin_llm._BUILDING_KINDS
    percent = plugin_llm.JOURNAL_PERCENT_KINDS  # W61: sums of openings, never temperatures
    assert not water & seconds
    assert not building & (water | seconds)
    assert not percent & (water | seconds | building)
    for kind in Kind:
        stored: dict[str, Any] = {"at": 1.0, "kind": kind.value, "subject": "long_burn"}
        if kind.value in water:
            stored |= {"value": 40.0, "previous": 35.0}
        elif kind.value in seconds:
            stored |= {"value": 60.0, "previous": 90.0}
        elif kind.value in percent:
            stored |= {"value": 35.0, "threshold": 50.0, "cause": "too_closed", "duration": 400}
        elif kind.value in building:
            # W34: a heat loss, kW per degree — not a temperature, whatever Home Assistant's unit.
            stored |= {"subject": "loss_coefficient", "value": 0.187}
        told = plugin_llm._entry(ask, stored)
        text = told["text"]
        assert text, kind
        assert text != kind.value, kind
        assert "{" not in text, (kind, text)
        named = [
            key
            for key, words in texts.items()
            if key.startswith(f"journal.{kind.value}") and re.search(r"\{(value|previous)\}", words)
        ]
        if named:
            assert kind.value in water | seconds | building | percent, (kind, named)
        if kind.value in building:
            assert told["by"] == "automation", kind  # no user: an automation, never an ID
            assert not {"user", "by_person"} & told.keys(), kind
            if kind.value == "building_reset":
                # kW per degree: per °F the Celsius figure over 1.8 (no offset), to three decimals.
                assert told["value"] == 0.104, kind
            # The text names the value, as the page does; the figure stands in ``value``.
            assert texts["journal.building_of.loss_coefficient"] in text, (kind, text)
            assert not re.search(r"[{}?]|°C|kW", text), (kind, text)
        elif kind.value in water:
            assert told["value"] == 104.0, kind  # 40 °C in Home Assistant's °F
            assert "°F" in text or f"journal.{kind.value}" not in named, (kind, text)
        elif kind.value in seconds:
            assert "60 s" in text, (kind, text)
            assert "°" not in text, (kind, text)
        elif kind.value in percent:
            # Percent of the openings, whatever Home Assistant's unit: never converted.
            assert (told["value"], told["threshold"]) == (35.0, 50.0), kind
            assert not re.search(r"[{}?]|°", text), (kind, text)
            assert "°" not in str(told), (kind, told)


async def test_without_a_journal_or_a_hot_water_request_yet(rig: Rig) -> None:
    """An entry running before its journal or its hot-water request are set up: the journal
    says the plugin is not running, hot water tells no request."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    journal = coordinator.journal
    runner = getattr(coordinator, "hot_water_request", None)
    coordinator.journal = None
    setattr(coordinator, "hot_water_request", None)  # noqa: B010 — agent A's runner
    try:
        result = await call(rig.hass, "journal")
        assert (result.error, result.data["error"]) == (True, "not_running")
        assert (await answer(rig.hass, "hot_water"))["heat_now_request"] is None
    finally:
        coordinator.journal = journal
        setattr(coordinator, "hot_water_request", runner)  # noqa: B010


# --- I22.4: the "heat hot water now" request, as the Hot water tool tells it -------------------


class FakeRequest:
    """The request's runner as agent A builds it (``plan-i22-heat-now.md``, "Shared shapes"): only
    its view is read here."""

    def __init__(self, view: Any, real: Any = None) -> None:
        self.shown = view
        self.asked: list[float] = []
        self.real = real  # the entry's own runner: its stop and the rest still run at the unload

    def __getattr__(self, name: str) -> Any:
        return getattr(self.real, name)

    def view(self, now: float) -> Any:
        self.asked.append(now)
        return self.shown

    async def async_request(self) -> str | None:  # never called by a tool: they only read
        raise AssertionError("a tool made a request")


async def test_hot_water_tells_the_request_and_never_makes_one(rig: Rig) -> None:
    """The request on, with when it was asked and until when; the last one's outcome; why a
    press would be refused — read from the runner's view, in Home Assistant's time, nothing
    started or written."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    asked = 1_768_204_800.0
    fake = FakeRequest(
        real=coordinator.hot_water_request,
        view={
            "available": True,
            "on": True,
            "asked_at": asked,
            "until": asked + 300,
            "limit_s": 300,
            "refusal": "already_on",
            "last": {
                "asked_at": asked - 3600,
                "ended_at": asked - 3540,
                "outcome": "charge_started",
                "charge_at": asked - 3540,
            },
        },
    )
    setattr(coordinator, "hot_water_request", fake)  # noqa: B010 — agent A's runner
    before = list(rig.services)
    request = (await answer(rig.hass, "hot_water"))["heat_now_request"]
    assert fake.asked
    assert (request["available"], request["on"], request["refusal"]) == (True, True, "already_on")
    assert request["asked_at"].startswith("2026-01-1")
    assert request["until"] > request["asked_at"]
    assert request["limit_minutes"] == 5.0
    assert request["last"]["outcome"] == "charge_started"
    assert request["last"]["charge_started_at"] == request["last"]["ended_at"]
    assert rig.services == before  # nothing called: the tool only reads


@pytest.mark.parametrize(
    "view",
    [
        None,
        "on",
        {},
        {"on": "yes", "asked_at": "noon", "until": True, "limit_s": "five", "last": "x"},
        {"on": True, "asked_at": float("nan"), "last": {"outcome": None, "charge_at": []}},
    ],
)
async def test_a_request_view_of_another_shape_is_told_as_unknown(rig: Rig, view: Any) -> None:
    """Negative input from the runner: a view missing, empty, of the wrong types — told as
    unknown or off, never an exception and never "on" unless it says so plainly."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    setattr(  # noqa: B010
        coordinator, "hot_water_request", FakeRequest(view, coordinator.hot_water_request)
    )
    request = (await answer(rig.hass, "hot_water"))["heat_now_request"]
    if not isinstance(view, dict):
        assert request is None
        return
    assert request["on"] is (view.get("on") is True)
    assert request["available"] is False
    assert request["until"] is None
    assert request["limit_minutes"] is None
    last = request["last"]
    assert last is None or last["charge_started_at"] is None


# --- I22.19: what a settings save changed, in the journal tool -------------------------------


async def test_the_journal_tells_what_a_save_changed_naming_only_exposed_entities(
    rig: Rig,
) -> None:
    """Each field before → after with its label, a temperature in Home Assistant's unit; an
    entity named only where it is exposed to the assistant asking (the owner's decision 1a);
    the MQTT top topic and node only as changed (2a)."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    assert coordinator.journal is not None
    expose(rig.hass, "sensor.flow_new")
    expose(rig.hass, "climate.a")
    coordinator.journal._entries.append(
        Entry(
            coordinator.data.now,
            Kind.SETTINGS,
            ("control", "signals"),
            subject="settings",
            changes=(
                Change("control.hard_min", 25.0, 30.0, "°C"),
                Change("signals.flow", "sensor.flow_old", "sensor.flow_new"),
                Change("circuits.1.zones", ("climate.a", "climate.hidden"), ("climate.a",)),
                Change("boiler.mqtt_top", None, None, redacted=True),
                Change("control.curve.shift", 0.0, 1.0, "K"),
                Change("control.gateway_id", "gateway_one", "gateway_two"),
            ),
        )
    )
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    found = await answer(rig.hass, "journal", hours=1, limit=1)
    (saved,) = found["entries"]
    changes = {change["field"]: change for change in saved["changes"]}
    lowest = changes["control.hard_min"]
    assert (lowest["before"], lowest["after"], lowest["unit"]) == (77.0, 86.0, "°F")
    assert lowest["name"] == "Lowest water temperature"
    assert changes["control.curve.shift"]["after"] == 1.8
    flow = changes["signals.flow"]
    assert (flow["before"], flow["after"]) == ("an entity, not exposed", "sensor.flow_new")
    assert changes["circuits.1.zones"]["before"] == ["climate.a", "an entity, not exposed"]
    top = changes["boiler.mqtt_top"]
    assert set(top) == {"field", "name", "redacted", "changed"}  # never a value
    assert (top["redacted"], top["changed"]) == (True, True)
    assert top["name"]  # its label, as the "Boiler interface" form shows it
    # The gateway's identifier, kept in the journal's own store, goes to no AI provider either.
    assert changes["control.gateway_id"]["redacted"] is True
    for hidden in ("sensor.flow_old", "climate.hidden", "gateway_one", "gateway_two"):
        assert hidden not in str(found), hidden


# --- I22.20: the read-only "Settings" tool ---------------------------------------------------


def settings_of(found: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {s["field"]: s | {"group": g["group"]} for g in found["groups"] for s in g["settings"]}


async def test_the_settings_in_force_grouped_with_unit_default_and_source(rig: Rig) -> None:
    """The settings as the menu groups them, each with its label, unit, default, whether it
    differs and its source — yours where stored, default where not; the plugin's and the
    stored options' versions; the values read or worked out, each with where it comes from;
    the building's values with theirs. Read only: nothing is called or written."""
    await exposed_rig(rig)
    entry = rig.entry
    assert entry is not None
    before = list(rig.services)
    found = await answer(rig.hass, "settings")
    assert rig.services == before
    assert found["temperature_unit"] == "°C"
    assert found["options_version"] == f"{entry.version}.{entry.minor_version}"
    assert found["plugin_version"]  # the manifest's
    settings = settings_of(found)
    groups = [g["group"] for g in found["groups"]]
    assert groups == sorted(groups, key=[*SETTING_GROUPS, "other"].index)
    slope = settings["control.curve.slope"]
    assert (slope["value"], slope["source"], slope["group"]) == (1.0, "yours", "control_curve")
    shift = settings["control.curve.shift"]  # not stored: in force at its default
    assert (shift["value"], shift["default"], shift["differs"], shift["source"]) == (
        0.0,
        0.0,
        False,
        "default",
    )
    assert shift["unit"] == "°C"  # a difference, in Home Assistant's degrees
    # Entities: named only where exposed — none of the boiler's signals is, here.
    flame = settings["signals.flame"]
    assert (flame["value"], flame["group"], flame["source"]) == (
        "set, not exposed",
        "heating",
        "yours",
    )
    assert "state" in flame
    assert found["mqtt"] == {
        "top_topic": "empty",
        "node": "empty",
        "signals_under_these_topics": None,
    }
    gateway = settings["control.gateway_id"]
    assert (gateway["value"], gateway["redacted"], gateway["group"]) == ("set", True, "interface")
    # I22: the comfort correction is not offered — neither it nor its limit is told.
    assert not [field for field in settings if "comfort_correction" in field]
    on = settings["control_on"]
    assert (on["value"], on["group"]) == (False, "mode")
    worked = {item["key"]: item for item in found["worked_out"]}
    assert (worked["curve_bend"]["value"], worked["curve_bend"]["from"]) == (1.2, "constant")
    assert worked["setpoint_without_outdoor"]["unit"] == "°C"
    assert worked["outdoor_time_constant"]["value"] in (3.0, 12.0)
    assert worked["vt_device_threshold"]["from"] == "vt"
    # I26.2: the hold of VT's "off" in force, in seconds, with where it comes from.
    hold = worked["vt_off_hold"]
    assert (hold["value"], hold["unit"], hold["from"]) == (120.0, "s", "vt_off_hold_default")
    building = {item["key"]: item for item in found["building"]}
    assert building["design_outdoor"]["default"] == -15.0
    assert building["design_outdoor"]["source"] in ("default", "yours", "measured")

    # Exposed, a signal's entity is named; in °F the temperatures and differences follow.
    expose(rig.hass, entry.options["signals"]["flame"])
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    found = await answer(rig.hass, "settings")
    settings = settings_of(found)
    assert settings["signals.flame"]["value"] == entry.options["signals"]["flame"]
    assert settings["control.curve.shift"]["unit"] == "°F"
    assert {item["key"]: item for item in found["worked_out"]}["setpoint_without_outdoor"][
        "unit"
    ] == "°F"


async def test_the_settings_one_group_and_wrong_arguments(rig: Rig) -> None:
    """``group`` tells one group only; an unknown group, a value of another type, an argument
    the tool does not take — an error naming it, never an exception."""
    await exposed_rig(rig)
    found = await answer(rig.hass, "settings", group="control_curve")
    assert [g["group"] for g in found["groups"]] == ["control_curve"]
    assert "building" not in found
    assert "worked_out" not in found
    only = await answer(rig.hass, "settings", group="building")
    assert (only["groups"], len(only["building"])) == ([], 6)
    for wrong in ("nothing", 5, None, True, ["control_curve"]):
        result = await call(rig.hass, "settings", group=wrong)
        assert (result.error, result.data["error"]) == (True, "invalid_arguments"), wrong


@pytest.mark.parametrize("stored", [True, False, "yes", None])
async def test_the_settings_never_tell_the_comfort_correction(rig: Rig, stored: object) -> None:
    """I22 (the owner's decision of 2026-12-08): the comfort correction is not offered — stored
    on by a hand edit, off, of the wrong type or not stored, neither it nor its limit (even out
    of range) is told; the curve's item still tells the lowest water."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    control = dict(coordinator.config_entry.options["control"])
    control.pop("comfort_correction", None)
    if stored is not None:
        control |= {"comfort_correction": stored, "comfort_correction_max_k": 99.0}
    options = {**coordinator.config_entry.options, "control": control}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    assert not [field for field in told if "comfort_correction" in field]
    assert told["control.hard_min"]["group"] == "control_curve"


_RADIATORS = {"id": "main", "control": "unmixed_shared", "max_flow": 70.0}
_FLOOR = {
    "id": "circuit_2",
    "control": "mixing_valve",
    "max_flow": 45.0,
    "mixing_target": "curve",
    "mixing_temperature": 35.0,  # left by a fixed target before: not in force on its curve
    "mixing_slope": 0.5,
    "mixing_drive": "position",
    "mixing_valve_entity": "valve.floor",
    "mixing_target_entity": "number.left_over",  # drive A's, not this drive's
    "floor_limiter": True,
}
_MIXING = (
    "mixing_target",
    "mixing_temperature",
    "mixing_slope",
    "mixing_shift",
    "mixing_drive",
    "mixing_target_entity",
    "mixing_valve_entity",
    "floor_limiter",
)


@pytest.mark.parametrize(
    ("floor", "shown", "hidden"),
    [
        (
            _FLOOR,
            {
                "mixing_target",
                "mixing_slope",
                "mixing_shift",
                "mixing_drive",
                "mixing_valve_entity",
                "floor_limiter",
            },
            {"mixing_temperature", "mixing_target_entity"},
        ),
        (
            _FLOOR | {"mixing_target": "fixed", "mixing_drive": "target"},
            {
                "mixing_target",
                "mixing_temperature",
                "mixing_drive",
                "mixing_target_entity",
                "floor_limiter",
            },
            {"mixing_slope", "mixing_shift", "mixing_valve_entity"},
        ),
        (
            {k: v for k, v in _FLOOR.items() if k not in ("mixing_target", "mixing_drive")},
            {
                "mixing_target",
                "mixing_slope",
                "mixing_shift",
                "mixing_drive",
                "mixing_target_entity",
                "floor_limiter",
            },
            {"mixing_temperature", "mixing_valve_entity"},
        ),
    ],
    ids=["curve_position", "fixed_target", "defaults"],
)
async def test_the_settings_tell_a_mixing_valve_s_fields_only_where_in_force(
    rig: Rig, floor: dict[str, Any], shown: set[str], hidden: set[str]
) -> None:
    """F35 (J4 on qas bdc1a78): the radiators' circuit tells none of a mixing valve's fields, not
    even their defaults; the floor's tells only those its target and drive use — the fixed water
    for a fixed target, the curve's slope and shift on its curve, its own drive's entity —, a
    stored one not in force left out; each choice's default where none is stored."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    radiators = dict(coordinator.config_entry.options["circuits"][0]) | _RADIATORS
    options = {**coordinator.config_entry.options, "circuits": [radiators, floor]}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    assert not [f for f in told if f.startswith("circuits.1.") and f.split(".")[-1] in _MIXING]
    second = {f.split(".")[-1] for f in told if f.startswith("circuits.2.")}
    assert shown <= second, second
    assert not hidden & second, second
    assert told["circuits.2.max_flow"]["value"] == 45.0


@pytest.mark.parametrize(
    ("floor", "default", "differs"),
    [
        # The only circuit (it lists no room) with a floor marked: whether radiators share the
        # curve is not known, so no default and nothing to differ from.
        ({"underfloor": ["climate.a"]}, None, None),
        ({}, 1.2, False),  # the only circuit with no floor marked
        (
            {"zones": ["climate.a", "climate.b"], "underfloor": ["climate.a", "climate.b"]},
            0.5,
            True,
        ),
        ({"zones": ["climate.a", "climate.b"], "underfloor": ["climate.a"]}, 1.2, False),
        (  # fed by single devices: its rooms are listed, so it has a default like any other
            {
                "zones": ["climate.a"],
                "underfloor": ["climate.a"],
                "devices": {"climate.a": ["switch.loop"]},
            },
            0.5,
            True,
        ),
    ],
    ids=["only_circuit_floor", "only_circuit", "all_floor", "floor_and_radiators", "devices"],
)
async def test_the_settings_tell_a_valve_slope_default_where_the_circuit_lists_its_rooms(
    rig: Rig, floor: dict[str, Any], default: float | None, differs: bool | None
) -> None:
    """The slope told for a stored 1.2: a circuit that lists its rooms — one fed by single
    devices too — gets its rooms' slope as the default; only the only circuit (no room listed)
    with a floor marked has none, and ``differs`` is None."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    circuit = {"id": "main", "control": "mixing_valve", "max_flow": 45.0, "mixing_slope": 1.2}
    options = {**coordinator.config_entry.options, "circuits": [circuit | floor]}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    slope = told["circuits.1.mixing_slope"]
    assert slope["value"] == 1.2
    assert (slope["default"], slope["differs"]) == (default, differs)


@pytest.mark.parametrize("stored", [4.0, "fast", 99.0])
async def test_the_settings_tell_the_fall_rate_where_its_form_asks_it_and_not_where_hidden(
    rig: Rig, stored: object
) -> None:
    """W55: the fall's own rate is told with the curve's item where control has a circuit beside
    the main curve's (here one behind a mixing valve the plugin runs), and never where the form
    hides it — the value stays in the options, unread, whatever it is."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    control = dict(coordinator.config_entry.options["control"]) | {"fall_k_per_min": stored}
    radiators = dict(coordinator.config_entry.options["circuits"][0]) | _RADIATORS
    base = {**coordinator.config_entry.options, "control": control}

    hidden = {**base, "circuits": [radiators]}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, hidden)})
    assert "control.fall_k_per_min" not in told
    assert told["control.hard_min"]["group"] == "control_curve"  # the item itself is told

    shown = {**base, "circuits": [radiators, _FLOOR]}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, shown)})
    rate = told["control.fall_k_per_min"]
    assert (rate["group"], rate["source"], rate["value"]) == ("control_curve", "yours", stored)


async def test_the_settings_tell_each_circuit_s_own_return(rig: Rig) -> None:
    """I30: a circuit's own return sensor is told wherever one is picked — a straight circuit's
    behind a buffer too."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    radiators = dict(coordinator.config_entry.options["circuits"][0]) | _RADIATORS
    radiators["return_entity"] = "sensor.stray"
    floor = _FLOOR | {"return_entity": "sensor.floor_return"}
    options = {**coordinator.config_entry.options, "circuits": [radiators, floor]}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    assert told["circuits.1.return_entity"]["source"] == "yours"
    assert "circuits.2.return_entity" in told


@pytest.mark.usefixtures("comfort_correction_offered")
async def test_the_settings_tell_the_comfort_correction_where_it_is_offered(rig: Rig) -> None:
    """I22: where it is offered again (a later re-enable), its stored fields are told like any
    other setting of the curve's item."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    control = dict(coordinator.config_entry.options["control"])
    control |= {"comfort_correction": True, "comfort_correction_max_k": 5.0}
    options = {**coordinator.config_entry.options, "control": control}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    correction = told["control.comfort_correction"]
    assert (correction["value"], correction["source"]) == (True, "yours")
    assert told["control.comfort_correction_max_k"]["value"] == 5.0


@pytest.mark.parametrize(
    ("connection", "control", "minutes"),
    [
        ("ems_esp", {}, 1.0),  # its device file: the timeout method, 60 s — told in minutes
        ("other_entity", {"hand_back": "timeout"}, 1.0),  # no file timeout: the code's 1 min
        ("other_entity", {"hand_back": "timeout", "hand_back_timeout_min": 12.0}, 12.0),
    ],
    ids=["device_file", "code_default", "stored"],
)
async def test_the_settings_tell_the_hand_back_timeout_on_the_entity_path(
    rig: Rig, connection: str, control: dict[str, Any], minutes: float
) -> None:
    """A writable entity handed back by the device's own timeout: the timeout is told in
    minutes, as the form suggests it — the connection's device file's, else the code's
    cautious default —, or the user's where stored."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    options = {
        "boiler": {"connection": connection},
        "control": {"setpoint_entity": "number.flow_setpoint", **control},
    }
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    found = told["control.hand_back_timeout_min"]
    assert (found["value"], found["unit"], found["group"]) == (minutes, "min", "control")
    assert found["source"] == ("yours" if "hand_back_timeout_min" in control else "default")
    assert found["default"] == 1.0
    assert found["differs"] is (minutes != 1.0)


@pytest.mark.parametrize(
    ("connection", "control", "in_force"),
    [
        ("other_entity", {"hand_back": "value", "hand_back_value": 10.0}, set()),
        ("other_entity", {"hand_back": "switch"}, set()),
        ("esphome", {}, {"control.esphome_safe_start"}),  # its file: the value; its tick asked
        (
            "other_entity",
            {"hand_back": "value", "write_path": "entity", "topology": "virtual"},
            {"control.own_room_controller"},
        ),
    ],
    ids=["by_value", "by_switch", "esphome", "own_room_controller_offered"],
)
async def test_the_settings_tell_in_force_only_what_the_entity_form_shows(
    rig: Rig, connection: str, control: dict[str, Any], in_force: set[str]
) -> None:
    """A field not stored is told in force at its default only where the writable entity's
    form shows it: the timeout only with the timeout hand-back, ESPHome's safe-start tick only
    for ESPHome, the own-room-controller tick only where it is offered — never a timeout told
    for a hand-back by value or by a switch."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    options = {
        "boiler": {"connection": connection},
        "control": {"setpoint_entity": "number.flow_setpoint", **control},
    }
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    ticks_and_timeout = {
        "control.hand_back_timeout_min",
        "control.esphome_safe_start",
        "control.own_room_controller",
    }
    by_default = {name for name in told if told[name].get("source") == "default"}
    assert by_default & ticks_and_timeout == in_force
    assert told["control.setpoint_entity"]["source"] == "yours"


async def test_a_default_rule_that_cannot_read_the_options_tells_no_default(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A field's default worked out from the options by a rule that fails on options it cannot
    read: the field is told without a default, never as differing from one, and the rest is
    told as ever — never an exception. No stored options make today's rules fail, so the rule
    behind the lowest water temperature is made to."""
    from custom_components.vtherm_smart_boiler import config_flow

    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)

    def unreadable(_options: Any) -> Any:
        raise KeyError("a section of a later shape")

    monkeypatch.setattr(config_flow, "lowest_water_rule", unreadable)
    control = {**coordinator.config_entry.options["control"], "hard_min": 30.0}
    options = {**coordinator.config_entry.options, "control": control}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, options)})
    lowest = told["control.hard_min"]
    assert (lowest["value"], lowest["source"]) == (30.0, "yours")
    assert (lowest["default"], lowest["differs"]) == (None, None)
    shift = told["control.curve.shift"]  # another field's default, told as ever
    assert (shift["default"], shift["source"]) == (0.0, "default")
    # Not stored, a field whose default cannot be worked out is not told as in force.
    control.pop("hard_min")
    assert "control.hard_min" not in settings_of(
        {"groups": plugin_llm._setting_groups(ask, options)}
    )


async def test_the_settings_of_wrong_shapes_and_the_mqtt_topics_never_told(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stored options of the wrong shape are told as they are, never an exception; the MQTT
    top topic and node only set or empty — and whether the signals' MQTT entities listen under
    them, read from the MQTT integration's debug data, unknown where that cannot be read."""
    from types import SimpleNamespace

    from homeassistant.helpers import entity_registry as er_helper

    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    flow = (
        er_helper.async_get(rig.hass)
        .async_get_or_create("sensor", "mqtt", "otgw-node-1-flow")
        .entity_id
    )
    options: dict[str, Any] = {
        "boiler": {"connection": "otgw_mqtt", "mqtt_top": "HOME_TOP", "mqtt_node": "node-1"},
        "signals": {"flow": flow, "flame": 5},
        "control": "not a section",
        "circuits": [{"id": "main", "max_flow": "hot"}],
        "monitor": {"add_water_below": float("nan")},
        7: "a key that is no text",
    }
    groups = plugin_llm._setting_groups(ask, options)
    told = settings_of({"groups": groups})
    assert told["boiler.mqtt_top"] == {
        "field": "boiler.mqtt_top",
        "name": None,
        "value": "set",
        "redacted": True,
        "group": "interface",
    }
    hot = told["circuits.1.max_flow"]
    assert (hot["value"], hot["default"], hot["source"]) == ("hot", 70.0, "yours")
    # Its too-hot alarm follows a maximum that is a number: none is claimed for this one.
    assert "circuits.1.max_flow_alarm" not in told
    assert "circuits.1.max_flow_alarm_min" not in told
    assert told["control"]["group"] == "other"
    assert told["monitor.add_water_below"]["value"] == "nan"
    assert "HOME_TOP" not in str(groups)
    assert "node-1" not in str(groups)
    # Circuits of another shape are told as they are, with no default claimed for them.
    mixed = {"circuits": [{"id": "main", "max_flow": 45}, "not a circuit"]}
    told = settings_of({"groups": plugin_llm._setting_groups(ask, mixed)})
    assert told["circuits"]["group"] == "other"
    assert not [name for name in told if name.startswith("circuits.")]

    monkeypatch.setitem(
        rig.hass.data,
        "mqtt",
        SimpleNamespace(
            debug_info_entities={flow: {"subscriptions": {"HOME_TOP/value/node-1/Tboiler": {}}}}
        ),
    )
    mqtt = plugin_llm._mqtt(ask, options)
    assert mqtt == {"top_topic": "set", "node": "set", "signals_under_these_topics": True}
    other = {**options, "boiler": {"mqtt_top": "OTHER", "mqtt_node": "node-1"}}
    assert plugin_llm._mqtt(ask, other)["signals_under_these_topics"] is False
    monkeypatch.setitem(rig.hass.data, "mqtt", SimpleNamespace())  # another version's shape
    assert plugin_llm._mqtt(ask, options)["signals_under_these_topics"] is None
    assert plugin_llm._mqtt(ask, {"boiler": {"mqtt_top": "", "mqtt_node": 3}}) == {
        "top_topic": "empty",
        "node": "empty",
        "signals_under_these_topics": None,
    }
    worked = plugin_llm._worked_out(ask, {"control": {"vt_device_threshold_entity": 4}})
    assert {item["key"] for item in worked} >= {"vt_device_threshold", "curve_bend"}
