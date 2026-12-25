"""W32 (Q2): what the user, the page's data, the diagnostics and the assistants are told of a probe
and of the boiler's own lowest water — Control state's attributes, the repairs' texts, the
diagnostics, the assistants' answer — in the user's unit, with nothing there while none runs.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.sensor import ControlStateSensor

from .probe_support import FLOOR, start_ems_esp, until
from .test_control import (
    Rig,
    issue,
    rig,  # noqa: F401
    start,
)
from .test_control_probe import attributes, boiler
from .test_llm import answer, expose, exposure

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

COMPONENT = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler"
NEW = ("setpoint_probe", "setpoint_probe_value", "boiler_lowest_water")


def texts(language: str) -> dict[str, Any]:
    return json.loads((COMPONENT / "translations" / f"{language}.json").read_text("utf-8"))


def fahrenheit(celsius: float) -> float:
    return celsius * 1.8 + 32.0


async def exposed(rig: Rig) -> None:
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))


# --- Control state --------------------------------------------------------------------------------


def test_the_new_attributes_are_not_recorded() -> None:
    """They show a moment — a probe running, the boiler's lowest water now —, as the mixing
    circuits do: the recorder keeps none of them."""
    assert set(NEW) <= set(ControlStateSensor._unrecorded_attributes)


async def test_control_state_has_none_of_them_while_no_probe_runs_and_no_lowest_water_is_held(
    rig: Rig,
) -> None:
    await start(rig)
    await rig.switch(True)
    await rig.advance(120)
    state = attributes(rig)
    assert not set(NEW) & set(state)


async def test_control_state_tells_a_probe_and_the_lowest_water_in_the_users_unit(rig: Rig) -> None:
    """Fahrenheit: the probe's value and the boiler's own lowest water are told in the user's
    unit; the plugin still asks the boiler in its own."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "raised")
    asked = attributes(rig)["setpoint_probe_value"]
    assert asked == pytest.approx(fahrenheit(max(number.attempts)), abs=0.1)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    assert attributes(rig)["boiler_lowest_water"] == pytest.approx(fahrenheit(FLOOR), abs=0.1)
    assert number.attempts[-1] < 45.0  # the boiler was asked in °C, whatever the user sees


async def test_the_names_of_the_new_attributes_are_translated(rig: Rig) -> None:
    for language in ("en", "pl"):
        attrs = texts(language)["entity"]["sensor"]["control_state"]["state_attributes"]
        for name in NEW:
            assert attrs[name]["name"], (language, name)
        assert set(attrs["setpoint_probe"]["state"]) == {"raised", "returning"}


# --- the repairs' texts ---------------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_lowest_water_repair_and_the_probes_hand_back_have_their_texts(language: str) -> None:
    """Both texts exist in both languages with the placeholders the plugin fills, and the hand-back
    after a probe names every cause of Q2 point 6 — not only another controller."""
    issues = texts(language)["issues"]
    lowest = issues["boiler_lowest_water"]
    assert "{value}" in lowest["description"]
    assert lowest["title"]
    latched = issues["control_latched_probe"]
    text = latched["fix_flow"]["step"]["confirm"]["description"]  # W32: fixable, no description
    assert "description" not in latched
    assert "{target}" in text
    assert "{value}" in text
    assert latched["title"]


def test_the_probes_hand_back_names_each_cause_in_english() -> None:
    """The message names every cause (the owner, 2026-12-24): another controller; the boiler's own
    heating curve; a boiler that takes no setpoint from outside."""
    issue = texts("en")["issues"]["control_latched_probe"]
    description = issue["fix_flow"]["step"]["confirm"]["description"].lower()
    assert "another controller" in description
    assert "heating curve" in description
    assert "from outside" in description


def test_the_lowest_water_repair_says_what_to_do_in_english() -> None:
    """Raise "Lowest water temperature" to it, or lower the boiler's own curve."""
    description = texts("en")["issues"]["boiler_lowest_water"]["description"]
    assert "Lowest water temperature" in description
    assert "heating curve" in description


async def test_the_lowest_water_repair_names_its_value_in_the_users_unit(rig: Rig) -> None:
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    raised = issue(rig, "boiler_lowest_water")
    assert raised is not None
    assert "°F" in raised.translation_placeholders["value"]
    assert "109.9" in raised.translation_placeholders["value"]


# --- the assistants' answer, the diagnostics -----------------------------------------------------


async def test_the_assistants_are_told_of_a_probe_and_of_the_lowest_water(rig: Rig) -> None:
    number = boiler(rig)
    await start_ems_esp(rig, number)
    await exposed(rig)
    none = (await answer(rig.hass, "boiler_status"))["control"]
    assert none["setpoint_probe"] is None
    assert none["boiler_lowest_water"] is None
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "raised")
    running = (await answer(rig.hass, "boiler_status"))["control"]
    assert running["setpoint_probe"]["state"] == "raised"
    assert running["setpoint_probe"]["text"]
    assert running["setpoint_probe"]["value"] == pytest.approx(max(number.attempts), abs=0.05)
    assert running["boiler_lowest_water"] is None
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    done = (await answer(rig.hass, "boiler_status"))["control"]
    assert done["setpoint_probe"] is None
    assert done["boiler_lowest_water"] == pytest.approx(FLOOR, abs=0.05)


async def test_the_assistants_are_told_in_fahrenheit_too(rig: Rig) -> None:
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    number = boiler(rig)
    await start_ems_esp(rig, number)
    await exposed(rig)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    done = (await answer(rig.hass, "boiler_status"))["control"]
    assert done["boiler_lowest_water"] == pytest.approx(fahrenheit(FLOOR), abs=0.1)


async def test_the_diagnostics_say_whether_this_connection_may_probe(rig: Rig) -> None:
    """Said for every control section; a gateway may not, EMS-ESP may. No entity ID comes with
    it, and the day's probes and a probe's value held are among what is stored."""
    gateway = rig  # the gateway's rig
    await start(gateway)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert result["control"]["setpoint_probe_allowed"] is False


async def test_the_diagnostics_of_ems_esp_show_a_probe_and_its_stored_value(rig: Rig) -> None:
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "raised")
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    control = result["control"]
    assert control["setpoint_probe_allowed"] is True
    assert control["stored"]["probe_held"] == pytest.approx(max(number.attempts), abs=0.05)
    assert control["stored"]["probes"] == []
    assert number.entity_id not in json.dumps(result)
