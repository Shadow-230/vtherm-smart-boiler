"""The browser tests' answers from the plugin's own commands (``docs/en/development/plans/
plan-u-dashboard-ui.md``, T2): the VTherm Dashboard's harness (``frontend/e2e/harness/
dashboard-host.js``) answers ``settings``, ``alarms`` and ``zone`` with what the real commands
answer for a running plugin, kept in ``frontend/e2e/fixtures/``: the settings' texts filled from
the options flow's placeholders, only the items and fields the options flow shows, an alarm the
plugin itself raised. This test asks the commands again and fails when an answer drifts from its
fixture; ``UPDATE_E2E_FIXTURES=1`` writes them anew (then the browser tests show the change).

The installation is generic — the test harness's fake boiler, gateway and rooms, two circuits
named as the page's sample names them — no real one. ``installation`` itself is not kept: the
page's sample answers it, as its history is drawn on the sample's own entities."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN, VT_DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import BOILER_ENTITIES, FakeBoiler
from .test_alarms import LOW_WATER, set_pressure
from .test_control import (  # the rig fixture comes with them
    SIGNALS,
    STRAIGHT_CIRCUIT,
    Rig,
    options,
    ran_before,
    rig,  # noqa: F401
    set_up,
)
from .test_websocket import Client, connect

# The texts read afresh, not from the test session's shared cache of translations: a test before
# this one may have added to it (a new device file's name), and the fixtures would hold that. First,
# before Home Assistant starts and takes the shared cache.
pytestmark = pytest.mark.usefixtures("disable_translations_once", "enable_custom_integrations")

FIXTURES = Path(__file__).resolve().parents[2] / "frontend" / "e2e" / "fixtures"
UPDATE = os.environ.get("UPDATE_E2E_FIXTURES") == "1"

# The entry as the page's sample names it (frontend/preview/index.html).
ENTRY_ID = "sample"
# VT's thermostats by their config entries, as the harness names them (dashboard-host.js,
# THERMOSTATS), each one of the rig's rooms: the living room heating, the bedroom idle.
THERMOSTATS = {"vt_living_room": "living", "vt_bedroom": "bedroom"}
# VT's central configuration, which has no climate (dashboard-host.js, CENTRAL).
CENTRAL = "vt_central"
LANGUAGES = ("en", "pl")
LEVELS = ("simple", "advanced")


def fixture_path(name: str) -> Path:
    return FIXTURES / f"{name}.json"


def first_difference(kept: Any, now: Any, path: str = "") -> str | None:
    """Where an answer first differs from its fixture, and how — for the failure's message."""
    if isinstance(kept, dict) and isinstance(now, dict):
        for key in dict.fromkeys([*kept, *now]):
            if key not in kept or key not in now:
                return f"{path}.{key}: only in the {'fixture' if key in kept else 'answer'}"
            found = first_difference(kept[key], now[key], f"{path}.{key}")
            if found:
                return found
        return None
    if isinstance(kept, list) and isinstance(now, list):
        for index, (one, other) in enumerate(zip(kept, now, strict=False)):
            found = first_difference(one, other, f"{path}[{index}]")
            if found:
                return found
        return None if len(kept) == len(now) else f"{path}: {len(kept)} kept, {len(now)} now"
    return None if kept == now else f"{path}: {kept!r} kept, {now!r} now"


def kept(name: str, command: dict[str, Any], answer: Any) -> None:
    """The fixture ``name``: the command asked, when (the rig's clock, in seconds — the harness
    moves the answer's times by as much as its own clock is past it) and its answer, as the
    harness reads it. Written under ``UPDATE_E2E_FIXTURES=1``; otherwise it must be the one
    kept."""
    path = fixture_path(name)
    content = {"command": command, "asked_at": dt_util.utcnow().timestamp(), "answer": answer}
    if UPDATE:
        FIXTURES.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    assert path.is_file(), f"{path.name} is missing: run with UPDATE_E2E_FIXTURES=1"
    stored = json.loads(path.read_text(encoding="utf-8"))
    difference = first_difference(stored, json.loads(json.dumps(content)))
    assert difference is None, (
        f"{path.name} drifted from the command's answer ({difference}): run with "
        "UPDATE_E2E_FIXTURES=1 and look at the browser tests' screenshots"
    )


async def asked(client: Client, command: str, **fields: Any) -> Any:
    reply = await client.ask(command, **fields)
    assert reply["success"] is True, reply
    return reply["result"]


def vt_entry(rig: Rig, entry_id: str, zone: str | None) -> None:
    """VT's config entry of one of the rig's rooms, with the harness's identifier: its climate
    belongs to it in Home Assistant's registry, as VT sets a thermostat up; without a room, VT's
    central configuration, which has no climate."""
    title = zone or "Central configuration"
    MockConfigEntry(domain=VT_DOMAIN, entry_id=entry_id, title=title, data={}).add_to_hass(rig.hass)
    if zone is not None:
        er.async_get(rig.hass).async_update_entity(
            rig.zones.entities[zone], config_entry_id=entry_id
        )


async def test_the_harness_answers_are_the_commands_own(rig: Rig, hass_ws_client: Any) -> None:
    """A running plugin with control on, two circuits — radiators straight from the boiler,
    underfloor behind a thermostatic mixing valve — the water pressure and the boiler's own
    low-pressure fault mapped; the pressure under "add water" for five minutes, so the plugin
    raises its alarm itself. Its settings at both levels in both languages, its alarms, each
    thermostat's room, and VT's central configuration, which is none."""
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    for entry_id, zone in {**THERMOSTATS, CENTRAL: None}.items():
        vt_entry(rig, entry_id, zone)
    rig.boiler = FakeBoiler(rig.hass, (*SIGNALS, Signal.PRESSURE))
    set_pressure(rig, 1.5)
    rig.hass.states.async_set(LOW_WATER, "off")
    rig.live()
    entry_options = options(rig.zones)
    # Two circuits are the advanced level's (I8): the level stored, its settings all shown.
    entry_options["level"] = "advanced"
    entry_options["boiler"] = entry_options["boiler"] | {"heat_source": "gas"}
    entry_options["signals"][Signal.PRESSURE.value] = BOILER_ENTITIES[Signal.PRESSURE]
    entry_options["signals"][Signal.LOW_PRESSURE_FAULT.value] = LOW_WATER
    entry_options["monitor"] = {"add_water_below": 0.8}
    entry_options["circuits"] = [
        STRAIGHT_CIRCUIT | {"id": "radiators", "name": "Radiators", "zones": [bedroom]},
        {
            "id": "floor",
            "name": "Underfloor",
            "control": "passive_fixed",
            "fixed_temperature": 35,
            "max_flow": 45,
            "zones": [living],
            "underfloor": [living],
        },
    ]
    entry = MockConfigEntry(
        domain=DOMAIN, entry_id=ENTRY_ID, title="Boiler", data={}, options=entry_options
    )
    entry.add_to_hass(rig.hass)
    ran_before(rig, entry)
    await set_up(rig, entry)
    await rig.switch(True)
    set_pressure(rig, 0.5)
    rig.hass.states.async_set(LOW_WATER, "on")
    await rig.advance(400)
    client = await connect(rig.hass, hass_ws_client)

    for language in LANGUAGES:
        for level in LEVELS:
            command = {"type": f"{DOMAIN}/settings", "language": language, "level": level}
            answer = await asked(client, "settings", language=language, level=level)
            kept(f"settings-{language}-{level}", command, answer)
            # Asked without a level — as the settings open —, the stored level's answer: the
            # harness answers that from the stored level's fixture.
            if level == answer["stored_level"]:
                assert await asked(client, "settings", language=language) == answer
    answer = await asked(client, "alarms")
    assert "alarm_pressure_low" in [alarm["key"] for alarm in answer["alarms"]]
    kept("alarms", {"type": f"{DOMAIN}/alarms"}, answer)
    for entry_id in (*THERMOSTATS, CENTRAL):
        answer = await asked(client, "zone", vt_entry_id=entry_id)
        assert answer["role"] == ("room" if entry_id in THERMOSTATS else "unknown"), entry_id
        kept(f"zone-{entry_id}", {"type": f"{DOMAIN}/zone", "vt_entry_id": entry_id}, answer)


def test_no_fixture_says_experimental() -> None:
    """Item 3 of 0.2.5 (X.3): after the fixtures are written anew, no file under
    ``frontend/e2e/fixtures/`` holds "experimental" or "eksperyment", in any case — the four
    settings' answers (the menu's label, the control step's title, the description of "Control
    on") included. Negative, over the files on disk: a fixture left as it was fails."""
    word = re.compile(r"experimental|eksperyment", re.IGNORECASE)
    files = sorted(path for path in FIXTURES.rglob("*") if path.is_file())
    settings = {f"settings-{language}-{level}.json" for language in LANGUAGES for level in LEVELS}
    assert settings <= {path.name for path in files}, "a settings fixture is missing"
    assert {"alarms.json", "zone-vt_central.json"} <= {path.name for path in files}
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert text.strip(), f"{path.name} is empty"
        assert word.findall(text) == [], f"{path.name} still says the word"


@pytest.mark.parametrize(
    ("language", "menu"), [("en", "Control device"), ("pl", "Urządzenie sterujące")]
)
@pytest.mark.parametrize("level", LEVELS)
def test_the_settings_fixtures_name_control_without_the_word(
    language: str, menu: str, level: str
) -> None:
    """The settings' answers the page's browser tests show carry the plugin's new texts: the
    menu's "Control device" as the plugin gives it, whole, with nothing after it."""
    text = (FIXTURES / f"settings-{language}-{level}.json").read_text(encoding="utf-8")
    assert f'"{menu}"' in text
    assert f"{menu} (" not in text
