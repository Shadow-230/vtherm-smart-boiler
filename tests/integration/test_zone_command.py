"""The thermostat widget's command (``docs/en/development/plans/plan-vd-vtherm-dashboard.md``, VD5):
one of VT's thermostats by its config entry — the ``thermostatId`` the VTherm Dashboard gives —,
answered from what the plugin already knows: whether it is one of the plugin's rooms, whether it
calls for heat, its circuit, whether it lacks most there, its shortfall and its window."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import VT_DOMAIN
from custom_components.vtherm_smart_boiler.vtherm_link import (
    ThermostatRole,
    thermostat_of_entry,
)
from custom_components.vtherm_smart_boiler.websocket_api import async_setup_websocket

from .test_control import (  # the rig fixture comes with them
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_websocket import Client, connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def vt_entry(hass: HomeAssistant, entity_id: str | None, title: str = "thermostat") -> str:
    """One of VT's config entries, as VT sets one up for a thermostat — its climate entity
    belongs to it in Home Assistant's registry — or, with no entity, VT's central
    configuration, which has no climate."""
    entry = MockConfigEntry(domain=VT_DOMAIN, title=title, data={})
    entry.add_to_hass(hass)
    if entity_id is not None:
        er.async_get(hass).async_update_entity(entity_id, config_entry_id=entry.entry_id)
    return entry.entry_id


async def ask(client: Client, vt_entry_id: str) -> dict[str, Any]:
    reply = await client.ask("zone", vt_entry_id=vt_entry_id)
    assert reply["success"] is True, reply
    return reply["result"]


async def running(rig: Rig, entry_options: dict[str, Any] | None = None) -> None:
    await set_up(rig, add_entry(rig, entry_options or options(rig.zones)))
    await rig.advance(60)


async def test_without_the_plugin_running_it_answers_not_running(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    async_setup_websocket(hass)
    client = await connect(hass, hass_ws_client)
    reply = await client.ask("zone", vt_entry_id="anything")
    assert reply["success"] is False
    assert reply["error"]["code"] == "not_running"


async def test_a_message_without_the_entry_is_refused_not_crashed(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    async_setup_websocket(hass)
    client = await connect(hass, hass_ws_client)
    reply = await client.ask("zone")
    assert reply["success"] is False
    assert reply["error"]["code"] == "invalid_format"


async def test_a_room_that_calls_and_lacks_most(rig: Rig, hass_ws_client: Any) -> None:
    """The rig's living room: its valve 60 % open, its action heating, 1 K under its setpoint —
    the only room of the one circuit, so the one that lacks most there."""
    living = rig.zones.entities["living"]
    thermostat = vt_entry(rig.hass, living, "living")
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, thermostat)
    assert view == {
        "role": ThermostatRole.ROOM.value,
        "entity_id": living,
        "calling": True,
        "held_open": False,  # W9: no valve of it is held open for the boiler's pump
        "circuits": [
            {
                "id": "main",
                "name": view["circuits"][0]["name"],
                # How its water is made, so a circuit without a name is told by what it is (U2).
                "control": "unmixed_shared",
                "critical": True,
            }
        ],
        "critical": True,
        "deficit": 1.0,
        "window": "closed",
        "on_purpose": False,
        "children": [],
    }
    assert view["circuits"][0]["name"]  # the circuit's name as the settings give it


async def test_the_room_that_lacks_most_is_named_in_each_room(
    rig: Rig, hass_ws_client: Any
) -> None:
    """Two rooms on the circuit: the living room's valve 60 % open, the bedroom's closed — the
    living room lacks most; the bedroom does not, and does not call."""
    bedroom = rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living = rig.zones.entities["living"]
    ids = {"living": vt_entry(rig.hass, living), "bedroom": vt_entry(rig.hass, bedroom)}
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)

    lacking = await ask(client, ids["living"])
    other = await ask(client, ids["bedroom"])
    assert (lacking["critical"], lacking["calling"]) == (True, True)
    assert (other["role"], other["critical"], other["calling"]) == ("room", False, False)
    assert other["circuits"][0]["critical"] is False


async def test_an_open_window_is_told_and_keeps_the_room_from_lacking_most(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The window rule (I12.10): no room lacks most while its window is open, nor while it warms
    back after it closed."""
    bedroom = rig.zones.add("bedroom", hvac_action="heating", valve_open_percent=30)
    living = rig.zones.entities["living"]
    ids = {"living": vt_entry(rig.hass, living), "bedroom": vt_entry(rig.hass, bedroom)}
    window = rig.zones.thermostats["living"].window_sensor
    rig.hass.states.async_set(window, "on")
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, ids["living"])
    assert (view["window"], view["critical"]) == ("open", False)
    assert (await ask(client, ids["bedroom"]))["critical"] is True

    rig.hass.states.async_set(window, "off")
    await rig.advance(60)
    view = await ask(client, ids["living"])
    assert (view["window"], view["critical"]) == ("warming_back", False)


async def test_a_thermostat_outside_the_central_boiler(rig: Rig, hass_ws_client: Any) -> None:
    """VT's central boiler does not count the garage: no room of the plugin's, nothing of a
    room's told — whether the user left it out on purpose in the plugin's settings is."""
    garage = rig.zones.add("garage")
    rig.zones.configure("garage", used_by_controls_central_boiler=False)
    thermostat = vt_entry(rig.hass, garage)
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, thermostat)
    assert view == {
        "role": ThermostatRole.OUTSIDE.value,
        "entity_id": garage,
        "calling": None,
        "held_open": False,
        "circuits": [],
        "critical": None,
        "deficit": None,
        "window": None,
        "on_purpose": False,
        "children": [],
    }


async def test_a_thermostat_left_outside_on_purpose(rig: Rig, hass_ws_client: Any) -> None:
    garage = rig.zones.add("garage")
    rig.zones.configure("garage", used_by_controls_central_boiler=False)
    thermostat = vt_entry(rig.hass, garage)
    entry_options = options(rig.zones) | {
        "circuits": [STRAIGHT_CIRCUIT | {"outside_boiler": [garage]}]
    }
    await running(rig, entry_options)
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, thermostat)
    assert (view["role"], view["on_purpose"]) == ("outside", True)


async def test_a_parent_names_the_thermostats_that_call_for_it(
    rig: Rig, hass_ws_client: Any
) -> None:
    """I14.8: a parent over other VT thermostats is no room — VT's central boiler counts its
    children —, so it is never told to call the boiler itself."""
    living = rig.zones.entities["living"]
    kitchen = rig.zones.add("kitchen")
    rig.zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living],
    )
    thermostat = vt_entry(rig.hass, kitchen)
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, thermostat)
    assert (view["role"], view["children"]) == ("parent", ["fake living"])
    assert view["calling"] is None


async def test_an_entry_the_plugin_cannot_match_is_unknown(rig: Rig, hass_ws_client: Any) -> None:
    """No entry by that ID, VT's central configuration (no climate), another integration's
    entry, and a thermostat VT has not handed over (started before the plugin registered):
    nothing the plugin can tell of."""
    central = vt_entry(rig.hass, None, "central")
    late = rig.zones.add("late", handed_over=False)
    not_handed = vt_entry(rig.hass, late)
    other = rig.hass.config_entries.async_entries("opentherm_gw")[0].entry_id
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)

    for vt_entry_id in ("no such entry", central, other, not_handed):
        view = await ask(client, vt_entry_id)
        assert view["role"] == ThermostatRole.UNKNOWN.value, vt_entry_id
        assert view["calling"] is None
    assert (await ask(client, central))["entity_id"] is None
    assert thermostat_of_entry(rig.hass, not_handed) == late  # VT's, just not handed over
