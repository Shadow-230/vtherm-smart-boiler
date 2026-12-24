"""The browser tests' answers of the ``zone`` command for a house with water of its own (W32 step 11,
``research`` contract "Step 11", E): the VTherm Dashboard's harness (``frontend/e2e/harness/
dashboard-host.js``) answers the thermostat widget's ``zone`` command from the fixtures of
``frontend/e2e/fixtures/`` named ``zone-waters_<case>-<thermostat>.json`` where a browser test runs
the house with water of its own (``?waters=<case>``). Like the others (``test_e2e_fixtures.py``)
they are what the real command answers for a running plugin, and this test asks the command again
and fails when an answer drifts from its fixture; ``UPDATE_E2E_FIXTURES=1`` writes them anew.

The house is generic — the test harness's fake boiler, gateway and two rooms: the bedroom on the
radiators (the main curve), the living room on a hall of its own, on a curve of its own. Three
cases: a call sets the hall's water; the call is over and the water is held for the hall; the hall
calls while VT gives nothing for the bedroom.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_e2e_fixtures import THERMOSTATS, kept, vt_entry
from .test_websocket import connect
from .test_zone_command import ask

pytestmark = pytest.mark.usefixtures("disable_translations_once", "enable_custom_integrations")

CASES = ("calling", "held", "silent")


def house(rig: Rig) -> dict[str, Any]:
    bedroom, living = rig.zones.entities["bedroom"], rig.zones.entities["living"]
    found = options(rig.zones)
    found["circuits"] = [
        {
            "id": "radiators",
            "name": "Radiators",
            "control": "unmixed_shared",
            "unmixed_underfloor": "no",
            "water_choice": "main_curve",
            "zones": [bedroom],
        },
        {
            "id": "hall",
            "name": "Hall",
            "control": "unmixed_shared",
            "unmixed_underfloor": "no",
            "max_flow": 60,
            "water_choice": "own_curve",
            "water_slope": 0.8,
            "water_shift": 0.0,
            "zones": [living],
        },
    ]
    return found


def call(rig: Rig, zone: str, on: bool) -> None:
    if on:
        rig.zones.set(zone, hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    else:
        rig.zones.set(zone, hvac_action="idle", valve_open_percent=0, on_percent=0.0)


def basis(rig: Rig) -> tuple[str, list[str], list[str]]:
    attributes = rig.state("sensor", "control_state").attributes
    return (
        attributes["water_basis"],
        sorted(attributes["water_groups"]),
        sorted(attributes["water_unknown_rooms"]),
    )


@pytest.mark.parametrize("case", CASES)
async def test_the_zone_answers_of_the_house_with_water_of_its_own_are_the_commands_own(
    rig: Rig, hass_ws_client: Any, case: str
) -> None:
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    for entry_id, zone in THERMOSTATS.items():
        vt_entry(rig, entry_id, zone)
    bedroom = rig.zones.entities["bedroom"]
    rig.outdoor = 5.0
    rig.live()
    await set_up(rig, add_entry(rig, house(rig)))
    call(rig, "living", True)
    await rig.switch(True)
    await rig.advance(60)
    if case == "held":
        call(rig, "living", False)
        await rig.advance(10 * 60, step=30)
        assert basis(rig) == ("held", ["hall"], [])
    elif case == "silent":
        rig.zones.set("bedroom", "unavailable", current_temperature=None)
        await rig.advance(10 * 60, step=30)
        assert basis(rig) == ("calling", ["hall"], [bedroom])
    else:
        assert basis(rig) == ("calling", ["hall"], [])
    client = await connect(rig.hass, hass_ws_client)

    for entry_id in THERMOSTATS:
        answer = await ask(client, entry_id)
        assert answer["role"] == "room"
        assert [item["group"] for item in answer["room_waters"]] == [
            "main" if entry_id == "vt_bedroom" else "hall"
        ]
        kept(
            f"zone-waters_{case}-{entry_id}",
            {"type": f"{DOMAIN}/zone", "vt_entry_id": entry_id},
            answer,
        )
