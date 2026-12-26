"""W32 (VT issue 2322, ``research/2026-12-25-w32-vt2322-spec.md``): a room whose thermostat is an
over_climate with valve auto-regulation counts as calling where VT's action says "heating", also
where the head reports idle and VT's ``is_device_active`` is false.

Shown only: the sensor **Calling for heat**, the reason in **Boiler called**, **Gives no heat**
and the page's view of a room. Whether the boiler heats stays VT's helper's alone; the water, the
other thermostats' kinds and the requests of circuits run by other automation are not changed.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.boiler_call import NoHeat, NoHeatReason
from custom_components.vtherm_smart_boiler.websocket_api import thermostat_view

from .test_control import (
    Rig,
    add_entry,
    heating_on,
    rig,  # noqa: F401
    set_up,
    start,
    with_circuit,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

OVER_CLIMATE = "thermostat_over_climate"
BY_VALVE = "auto_regulation_valve"
FLOOR_ASKS = "input_boolean.floor_asks"


def regulate(rig: Rig, zone: str = "living", **settings: Any) -> None:
    """The room's thermostat as VT's entry describes a valve-regulated over_climate."""
    rig.zones.configure(
        zone, **({"thermostat_type": OVER_CLIMATE, "auto_regulation_mode": BY_VALVE} | settings)
    )


def idle_head(rig: Rig, state: str = "heat", zone: str = "living", **attributes: Any) -> None:
    """VT's action says "heating", the valve stands open, its device is not active."""
    values: dict[str, Any] = {
        "hvac_action": "heating",
        "valve_open_percent": 60,
        "on_percent": 0.6,
        "specific_states": {"is_device_active": False},
    }
    rig.zones.set(zone, state, **(values | attributes))


def count(rig: Rig) -> Any:
    return rig.state("sensor", "demand_count")


def reasons(rig: Rig) -> list[str]:
    return rig.state("sensor", "control_state").attributes["reasons"]


def view(rig: Rig, zone: str = "living") -> dict[str, Any]:
    assert rig.entry is not None
    return thermostat_view(rig.entry.runtime_data, rig.zones.entities[zone])


async def run(rig: Rig, seconds: float = 30) -> None:
    await start(rig)
    await rig.switch(True)
    await rig.advance(seconds)


# --- What the change promises ------------------------------------------------------------------


async def test_an_idle_head_with_an_open_valve_is_counted_and_named(rig: Rig) -> None:
    """The room is counted with its zone, circuit and emitter kind; VT's central boiler does not
    call, so "Boiler called" says why not — ``below_threshold`` — and "Gives no heat" is on with
    ``vt_not_calling``."""
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig)
    shown = count(rig)
    assert shown.state == "1"
    assert shown.attributes["calling_zones"] == [rig.zones.entities["living"]]
    assert shown.attributes["calling_circuits"] == ["main"]
    assert shown.attributes["calling_emitters"] == {"main": ["radiator"]}
    called = rig.state("binary_sensor", "boiler_called")
    assert (called.state, called.attributes["call_reason"]) == ("off", "below_threshold")
    assert called.attributes["demand_count"] == 1
    state = rig.state("binary_sensor", "no_heat")
    assert (state.state, state.attributes["reason"]) == ("on", "vt_not_calling")
    assert rig.entry.runtime_data.control.status.no_heat == NoHeat(
        True, NoHeatReason.VT_NOT_CALLING
    )
    # Control's own reason is VT's: the room is shown, the heating decision is not changed.
    assert "no_demand" in reasons(rig)


async def test_the_helper_alone_decides_whether_the_boiler_heats(rig: Rig) -> None:
    """The room counts as calling, VT's helper is off: nothing starts the boiler — no "heating
    on" and no setpoint written; the helper on, the boiler heats and "Gives no heat" goes off."""
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig, 120)
    assert count(rig).state == "1"
    assert heating_on(rig) is False
    assert ("ch", True) not in rig.gateway.calls
    assert rig.state("sensor", "control_state").state != "heating"
    rig.zones.set_helper("on")
    await rig.advance(30)
    assert count(rig).state == "1"
    assert heating_on(rig) is True
    assert ("ch", True) in rig.gateway.calls
    assert rig.state("binary_sensor", "no_heat").state == "off"
    assert rig.entry.runtime_data.control.status.no_heat == NoHeat(False)
    called = rig.state("binary_sensor", "boiler_called")
    assert (called.state, called.attributes["call_reason"]) == ("on", None)


async def test_counting_the_room_writes_what_a_plain_room_writes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same house, the room first valve-regulated, then a plain over_climate: the commands
    written to the boiler are the same — counting the room changes nothing written."""
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig, 300)
    regulated = list(rig.gateway.calls)
    assert rig.state("sensor", "demand_count").state == "1"
    await rig.switch(False)
    rig.gateway.calls.clear()
    regulate(rig, auto_regulation_mode="auto_regulation_none")
    idle_head(rig)
    await rig.switch(True)
    await rig.advance(300)
    assert rig.state("sensor", "demand_count").state == "0"
    assert [c for c in rig.gateway.calls if c[0] == "ch"] == [c for c in regulated if c[0] == "ch"]


async def test_the_page_shows_the_room_as_calling(rig: Rig) -> None:
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig)
    assert view(rig)["calling"] is True
    idle_head(rig, hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(30)
    assert view(rig)["calling"] is False
    assert count(rig).state == "0"


async def test_the_circuits_form_counts_the_rooms_as_the_sensor_does(rig: Rig) -> None:
    """Its first line: the open valve counts, and a room switched off does not, whatever its
    action says."""
    from custom_components.vtherm_smart_boiler import settings_state

    async def line() -> str:
        assert rig.entry is not None
        return await settings_state.async_state_line(rig.hass, rig.entry.runtime_data, "circuit", 0)

    regulate(rig)
    idle_head(rig)
    await run(rig)
    assert "rooms calling for heat 1 of 1" in await line()
    idle_head(rig, "off")
    await rig.advance(30)
    assert count(rig).state == "0"
    assert "rooms calling for heat 0 of 1" in await line()


async def test_the_preheating_action_calls_too(rig: Rig) -> None:
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig, hvac_action="preheating")
    await run(rig)
    assert count(rig).state == "1"
    assert view(rig)["calling"] is True


async def test_an_automatic_mode_calls_by_the_action_alone(rig: Rig) -> None:
    """ "auto" and heat_cool: the action decides; the device's own view does not."""
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig, "heat_cool")
    await run(rig)
    assert count(rig).state == "1"
    assert view(rig)["calling"] is True
    idle_head(rig, "heat_cool", hvac_action="idle", specific_states={"is_device_active": True})
    await rig.advance(30)
    assert count(rig).state == "0"
    assert view(rig)["calling"] is False


# --- The same room, where it must not be counted -----------------------------------------------


async def test_the_same_room_as_a_plain_over_climate_is_not_counted(rig: Rig) -> None:
    """No valve regulation: as before — nothing counted, ``no_demand``, no heat withheld."""
    regulate(rig, auto_regulation_mode="auto_regulation_none")
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig)
    assert count(rig).state == "0"
    assert count(rig).attributes["calling_zones"] == []
    assert "no_demand" in reasons(rig)
    called = rig.state("binary_sensor", "boiler_called")
    assert (called.state, called.attributes["call_reason"]) == ("off", "no_demand")
    assert rig.state("binary_sensor", "no_heat").state == "off"
    assert view(rig)["calling"] is False


@pytest.mark.parametrize(
    "settings",
    [
        {"thermostat_type": "thermostat_over_switch"},
        {"thermostat_type": "thermostat_over_valve"},
        {"auto_regulation_mode": None},
        {"auto_regulation_mode": "auto_regulation_slow"},
        {"auto_regulation_mode": True},  # not a text
        {"thermostat_type": None},  # the kind not given
        {"thermostat_type": 3},  # of the wrong type
    ],
)
async def test_another_thermostat_kind_is_not_taken_for_a_valve_regulated_one(
    rig: Rig, settings: dict[str, Any]
) -> None:
    regulate(rig, **settings)
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig)
    assert count(rig).state == "0"
    assert "no_demand" in reasons(rig)
    assert rig.state("binary_sensor", "no_heat").state == "off"
    assert view(rig)["calling"] is False


@pytest.mark.parametrize("action", ["idle", "off", "cooling", "fan", None, "unknown_action", ["x"]])
async def test_the_head_lost_does_not_call_whatever_opening_was_last_applied(
    rig: Rig, action: Any
) -> None:
    """The action does not say "heating" (or is not read): the opening and the duty VT applied
    last stay above 0 and are never taken for a call."""
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig, hvac_action=action, valve_open_percent=60, on_percent=0.6)
    await run(rig)
    assert count(rig).state == "0"
    assert count(rig).attributes["calling_zones"] == []
    assert "no_demand" in reasons(rig)
    assert rig.state("binary_sensor", "no_heat").state == "off"
    assert view(rig)["calling"] is False
    assert ("ch", True) not in rig.gateway.calls


@pytest.mark.parametrize("state", ["off", "cool", "dry", "fan_only", "sleep"])
async def test_a_mode_that_does_not_heat_does_not_call_also_with_the_action_heating(
    rig: Rig, state: str
) -> None:
    """Off or cooling, the action "heating" a mixed-up report: the room does not call."""
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig, state)
    await run(rig)
    assert count(rig).state == "0"
    assert view(rig)["calling"] is False
    assert rig.state("binary_sensor", "no_heat").state == "off"
    assert ("ch", True) not in rig.gateway.calls


async def test_a_mode_not_known_does_not_call_and_the_room_is_not_counted(rig: Rig) -> None:
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig, "mystery")
    await run(rig)
    assert count(rig).state != "1"
    assert count(rig).attributes.get("calling_zones", []) == []
    assert view(rig)["calling"] is not True
    assert ("ch", True) not in rig.gateway.calls


@pytest.mark.parametrize("state", ["unavailable", "unknown"])
async def test_a_room_vt_gives_nothing_for_is_not_counted(rig: Rig, state: str) -> None:
    regulate(rig)
    rig.zones.set_helper("off")
    rig.zones.set("living", state, hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await run(rig)
    assert count(rig).state != "1"
    assert count(rig).attributes.get("calling_zones", []) == []
    assert view(rig)["calling"] is not True
    assert ("ch", True) not in rig.gateway.calls


async def test_a_room_vt_has_not_started_is_not_counted(rig: Rig) -> None:
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig, is_ready=False)
    await run(rig)
    assert count(rig).state != "1"
    assert view(rig)["calling"] is not True
    assert ("ch", True) not in rig.gateway.calls


async def test_a_room_that_stops_answering_keeps_its_last_known_state_in_the_count(
    rig: Rig,
) -> None:
    """The grace period: the room's last known state counts while it is not read."""
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig)
    assert count(rig).state == "1"
    rig.zones.set("living", "unavailable")
    await rig.advance(30)
    assert count(rig).state == "1"  # the number only: the spec names no more
    assert ("ch", True) not in rig.gateway.calls


async def test_a_second_room_is_counted_with_its_own_rule(rig: Rig) -> None:
    """One regulated idle head and one plain room calling: two; each named once."""
    rig.zones.add("bedroom", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    regulate(rig)
    rig.zones.set_helper("off")
    idle_head(rig)
    await run(rig)
    shown = count(rig)
    assert shown.state == "2"
    assert sorted(shown.attributes["calling_zones"]) == sorted(rig.zones.entities.values())


# --- A circuit run by other automation asks as before ------------------------------------------


def floor_options(rig: Rig) -> dict[str, Any]:
    """The living room alone on a circuit run by other automation, a second room on the main one."""
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    entry_options = with_circuit(rig, {}) | {
        "zones": [
            {"entity_id": living, "circuit": "floor"},
            {"entity_id": bedroom, "circuit": "main"},
        ]
    }
    entry_options["circuits"].append(
        {
            "id": "floor",
            "control": "separate",
            "max_flow": 45,
            "request_entity": FLOOR_ASKS,
            "needed_temperature": 60,
        }
    )
    return entry_options


async def test_a_circuit_run_by_other_automation_does_not_ask_for_an_idle_head(rig: Rig) -> None:
    """The room is shown as calling, but the circuit's request follows the boiler's own rule
    for it: nothing asks, VT's helper stays off, nothing starts the boiler."""
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    regulate(rig)
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    rig.zones.set_helper("off")
    idle_head(rig)
    await set_up(rig, add_entry(rig, floor_options(rig)))
    await rig.switch(True)
    await rig.advance(60)
    assert count(rig).state == "1"
    assert "circuit_asks" not in reasons(rig)
    assert heating_on(rig) is False
    assert ("ch", True) not in rig.gateway.calls


async def test_a_circuit_run_by_other_automation_still_asks_for_a_room_wanting_heat(
    rig: Rig,
) -> None:
    """The contrast: the same circuit with a plain room whose device is active asks as before."""
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    rig.zones.set_helper("off")
    rig.zones.set(
        "living",
        hvac_action="heating",
        valve_open_percent=60,
        on_percent=0.6,
        specific_states={"is_device_active": True},
    )
    await set_up(rig, add_entry(rig, floor_options(rig)))
    await rig.switch(True)
    await rig.advance(60)
    assert "circuit_asks" in reasons(rig)
    assert heating_on(rig) is True


async def test_the_circuits_own_request_entity_still_asks_beside_an_idle_head(rig: Rig) -> None:
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    regulate(rig)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    rig.zones.set_helper("off")
    idle_head(rig)
    await set_up(rig, add_entry(rig, floor_options(rig)))
    await rig.switch(True)
    await rig.advance(60)
    assert "circuit_asks" in reasons(rig)
    assert heating_on(rig) is True
