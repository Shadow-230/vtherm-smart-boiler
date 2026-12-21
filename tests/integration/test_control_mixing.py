"""I28.3–I28.5 through ``control.py``: a mixing valve the plugin runs beside the straight circuit —
the boiler's water by the circuits' claims, each drive written (A a controller's target, B a
valve's position), the safety closes and their alarms, the second stage's cap, the hand-backs,
Control state's attributes, the store and the settings check."""

# ruff: noqa: F811

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control import (
    MIXING_ALARMS,
    MIXING_MARGIN_ISSUE,
    ControlAlarm,
    control_alarms_for,
)
from custom_components.vtherm_smart_boiler.core.curve import DEFAULT_SLOPE
from custom_components.vtherm_smart_boiler.core.mixing import (
    MIXING_MARGIN_K,
    OVERHEAT_S,
    STUCK_S,
)
from custom_components.vtherm_smart_boiler.websocket_api import installation_view

from .test_control import (  # the rig fixture comes with them
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

MIXED = "sensor.floor_mixed"
VALVE = "valve.floor_mixer"
TARGET = "number.floor_target"
FLOOR_MAX = 40.0
FLOOR_TARGET = 30.0


def mixing_options(rig: Rig, drive: str = "position", **circuit: Any) -> dict[str, Any]:
    """The rig's options with two circuits: the straight one with the living room, the floor
    behind a mixing valve with the bath — fixed at 30 °C, at most 40 °C."""
    found = options(rig.zones)
    entity = {
        "position": ("mixing_valve_entity", VALVE),
        "target": ("mixing_target_entity", TARGET),
    }
    key, value = entity[drive]
    found["circuits"] = [
        {**STRAIGHT_CIRCUIT, "zones": [rig.zones.entities["living"]]},
        {
            "id": "floor",
            "control": "mixing_valve",
            "max_flow": FLOOR_MAX,
            "flow_entity": MIXED,
            "mixing_target": "fixed",
            "mixing_temperature": FLOOR_TARGET,
            "mixing_drive": drive,
            key: value,
            "zones": [rig.zones.entities["bath"]],
        }
        | circuit,
    ]
    return found


def devices(hass: HomeAssistant, mixed: str = "29.0") -> list[tuple[str, Any]]:
    """The mixed water's sensor, the valve and the controller's target, with services that take
    their writes as a device would; the writes, in order."""
    writes: list[tuple[str, Any]] = []
    hass.states.async_set(
        MIXED, mixed, {"unit_of_measurement": "°C", "device_class": "temperature"}
    )
    hass.states.async_set(VALVE, "closed", {"current_position": 0, "supported_features": 15})
    hass.states.async_set(
        TARGET, "35.0", {"unit_of_measurement": "°C", "min": 10, "max": 60, "step": 0.5}
    )

    async def set_position(call: ServiceCall) -> None:
        entity = call.data["entity_id"]
        writes.append((entity, call.data["position"]))
        state = hass.states.get(entity)
        assert state is not None
        hass.states.async_set(
            entity, "open", {**state.attributes, "current_position": call.data["position"]}
        )

    async def set_value(call: ServiceCall) -> None:
        entity = call.data["entity_id"]
        writes.append((entity, call.data["value"]))
        state = hass.states.get(entity)
        assert state is not None
        hass.states.async_set(entity, str(call.data["value"]), state.attributes)

    hass.services.async_register("valve", "set_valve_position", set_position)
    hass.services.async_register("number", "set_value", set_value)
    return writes


async def start_mixing(rig: Rig, drive: str = "position", **circuit: Any) -> list:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    await set_up(rig, add_entry(rig, mixing_options(rig, drive, **circuit)))
    return writes


def mixing_state(rig: Rig) -> dict[str, Any]:
    [circuit] = rig.state("sensor", "control_state").attributes["mixing_circuits"]
    return circuit


def mixed(rig: Rig, value: str) -> None:
    rig.hass.states.async_set(
        MIXED, value, {"unit_of_measurement": "°C", "device_class": "temperature"}
    )


async def test_the_valve_regulates_and_the_boiler_gives_the_highest_need(rig: Rig) -> None:
    writes = await start_mixing(rig)
    mixed(rig, "20.0")  # 10 K short: the loop wants 25 %, and opens by 5 % at a time
    await rig.switch(True)
    await rig.advance(120)
    positions = [value for entity, value in writes if entity == VALVE]
    assert positions[0] == 5  # from closed, one bounded step
    assert all(b - a <= 5 for a, b in pairwise(positions))
    state = mixing_state(rig)
    assert state["circuit"] == "floor"
    assert state["drive"] == "position"
    assert state["target"] == FLOOR_TARGET
    assert state["mixed_water"] == 20.0
    assert state["state"] == "regulating"
    assert state["safety"] is None
    assert state["drive_failed"] is False
    # both circuits call: the radiators' curve or the floor's need, the higher
    setpoint = rig.gateway.setpoints()[-1]
    assert setpoint >= FLOOR_TARGET + MIXING_MARGIN_K - 0.05
    services = rig.entry.runtime_data.control.allowed_services
    assert ("valve", "set_valve_position") in services
    assert rig.plugin_calls() <= services | {("weather", "get_forecasts")}


async def test_only_the_floor_calling_runs_the_boiler_at_its_target_plus_the_margin(
    rig: Rig,
) -> None:
    await start_mixing(rig)
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.switch(True)
    await rig.advance(60)
    assert rig.gateway.setpoints()[-1] == FLOOR_TARGET + MIXING_MARGIN_K
    assert "mixing_only" in rig.state("sensor", "control_state").attributes["reasons"]


async def test_the_sensor_lost_closes_the_valve_at_once_and_raises_its_alarm(rig: Rig) -> None:
    writes = await start_mixing(rig)
    await rig.switch(True)
    await rig.advance(90)
    assert [v for e, v in writes if e == VALVE][-1] > 0
    mixed(rig, "unavailable")
    await rig.advance(10)
    assert [v for e, v in writes if e == VALVE][-1] == 0
    assert mixing_state(rig)["safety"] == "sensor_lost"
    assert rig.state("binary_sensor", "alarm_mixed_sensor_lost").state == "on"
    mixed(rig, "29.0")
    await rig.advance(20)
    assert rig.state("binary_sensor", "alarm_mixed_sensor_lost").state == "off"


@pytest.mark.parametrize("reading", ["nan", "unknown", "120", "warm"])
async def test_a_reading_that_is_no_water_temperature_is_lost(rig: Rig, reading: str) -> None:
    """NaN, unknown, out of the plausible range, text: each closes the valve at once."""
    await start_mixing(rig)
    await rig.switch(True)
    await rig.advance(30)
    mixed(rig, reading)
    await rig.advance(10)
    assert mixing_state(rig)["safety"] == "sensor_lost"


async def test_a_reading_in_fahrenheit_is_read_in_celsius(rig: Rig) -> None:
    await start_mixing(rig)
    rig.hass.states.async_set(
        MIXED, "86", {"unit_of_measurement": "°F", "device_class": "temperature"}
    )
    await rig.switch(True)
    await rig.advance(20)
    assert mixing_state(rig)["mixed_water"] == 30.0
    assert mixing_state(rig)["safety"] is None


async def test_too_hot_closes_then_a_valve_that_does_not_close_caps_the_boiler(rig: Rig) -> None:
    writes = await start_mixing(rig)
    rig.outdoor = -10.0  # the radiators' curve above the floor's maximum
    await rig.switch(True)
    await rig.advance(900)  # the curve decided anew, and ramped up to it
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    mixed(rig, str(FLOOR_MAX + 3.0))
    await rig.advance(OVERHEAT_S + 10)
    assert [v for e, v in writes if e == VALVE][-1] == 0
    assert mixing_state(rig)["safety"] == "too_hot"
    assert rig.state("binary_sensor", "alarm_mixed_water_too_hot").state == "on"
    assert rig.state("binary_sensor", "alarm_mixing_valve_not_closing").state == "off"
    await rig.advance(STUCK_S + 20)
    assert rig.state("binary_sensor", "alarm_mixing_valve_not_closing").state == "on"
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert mixing_state(rig)["valve_not_closing"] is True
    mixed(rig, str(FLOOR_MAX - 1.0))
    await rig.advance(60)
    assert rig.state("binary_sensor", "alarm_mixing_valve_not_closing").state == "off"
    assert rig.state("binary_sensor", "alarm_mixed_water_too_hot").state == "off"
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX


async def test_switching_off_leaves_the_valve_closed(rig: Rig) -> None:
    writes = await start_mixing(rig)
    await rig.switch(True)
    await rig.advance(90)
    assert [v for e, v in writes if e == VALVE][-1] > 0
    await rig.switch(False)
    await rig.advance(10)
    assert [v for e, v in writes if e == VALVE][-1] == 0
    count = len(writes)
    await rig.advance(60)
    assert len(writes) == count  # nothing more once handed back
    assert mixing_state(rig)["state"] == "off"


async def test_drive_a_writes_the_target_and_puts_back_what_it_found(rig: Rig) -> None:
    writes = await start_mixing(rig, "target")
    await rig.switch(True)
    await rig.advance(30)
    assert writes[0] == (TARGET, FLOOR_TARGET)
    stored = rig.entry.runtime_data.control.stored()
    assert stored["mixing"]["floor"]["found"] == 35.0
    state = mixing_state(rig)
    assert (state["command"], state["read_back"]) == (FLOOR_TARGET, FLOOR_TARGET)
    await rig.switch(False)
    await rig.advance(10)
    assert writes[-1] == (TARGET, 35.0)  # the target found before control
    assert "mixing" not in rig.entry.runtime_data.control.stored()


async def test_drive_a_closes_to_the_entity_s_lowest_for_safety(rig: Rig) -> None:
    writes = await start_mixing(rig, "target")
    await rig.switch(True)
    await rig.advance(30)
    mixed(rig, "unavailable")
    await rig.advance(10)
    assert writes[-1] == (TARGET, 10.0)  # the entity's own lowest, at once


async def test_a_write_that_fails_is_shown_and_tried_again(rig: Rig) -> None:
    writes = await start_mixing(rig)
    rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
    await rig.switch(True)
    await rig.advance(30)
    assert writes == []
    assert mixing_state(rig)["drive_failed"] is True
    rig.hass.states.async_set(VALVE, "closed", {"current_position": 0, "supported_features": 15})
    await rig.advance(30)
    assert writes
    assert mixing_state(rig)["drive_failed"] is False


async def test_a_restart_hands_back_what_the_last_run_held(rig: Rig) -> None:
    """The store keeps a held drive: the next run, control off, puts A's target found back."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    key = f"{DOMAIN}.{entry.entry_id}.control"
    rig.storage[key]["data"] |= {
        "mixing": {"floor": {"entity": TARGET, "drive": "target", "found": 42.0, "written": 30.0}}
    }
    await set_up(rig, entry)
    await rig.advance(30)
    assert writes[-1] == (TARGET, FLOOR_MAX)  # the target found, never above the maximum


@pytest.mark.parametrize(
    ("kept", "told"),
    [
        ("not a mapping", {}),
        ({"floor": "not a mapping"}, {}),
        # W42: a record that names an entity is now told (and cleared), not left unread.
        ({"other": {"entity": TARGET, "drive": "target"}}, {TARGET: "mixing_left_target_unknown"}),
        (
            {"floor": {"entity": "number.other", "drive": "target", "found": 42.0}},
            {"number.other": "mixing_left_target"},
        ),
        (
            {"floor": {"entity": TARGET, "drive": "position", "found": 42.0}},
            {TARGET: "mixing_left_valve"},
        ),
    ],
)
async def test_a_stored_drive_of_another_shape_is_left(
    rig: Rig, kept: Any, told: dict[str, str]
) -> None:
    """W42: still nothing written to any entity; the records that name an entity are told, one
    issue each, and cleared from the control state; the others are dropped without one."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    rig.storage[f"{DOMAIN}.{entry.entry_id}.control"]["data"] |= {"mixing": kept}
    await set_up(rig, entry)
    await rig.advance(30)
    assert writes == []
    registry = ir.async_get(rig.hass)
    found = {
        issue.issue_id.removeprefix("mixing_left_"): issue.translation_key
        for (domain, _id), issue in registry.issues.items()
        if domain == DOMAIN and issue.issue_id.startswith("mixing_left_")
    }
    assert found == told
    if told:
        assert "mixing" not in rig.entry.runtime_data.control.stored()
        assert "mixing" not in rig.storage[f"{DOMAIN}.{entry.entry_id}.control"]["data"]


async def test_a_restarted_valve_is_held_again_and_closed_at_the_hand_back(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig))
    rig.storage[f"{DOMAIN}.{entry.entry_id}.control"]["data"] |= {
        "mixing": {"floor": {"entity": VALVE, "drive": "position", "written": 40.0}}
    }
    await set_up(rig, entry)
    await rig.advance(30)
    assert writes == [(VALVE, 0)]


async def test_the_margin_check_warns_where_the_boiler_cannot_give_the_floor_its_water(
    rig: Rig,
) -> None:
    """Wolf's rule: the straight circuit at 42 °C holds the boiler under the floor's 40 °C plus
    the 5 K margin — a warning issue, not a blocker."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry_options = mixing_options(rig)
    entry_options["circuits"][0] |= {"max_flow": 42.0}
    await set_up(rig, add_entry(rig, entry_options))
    issue_id = f"{MIXING_MARGIN_ISSUE}_{rig.entry.entry_id}_floor"
    issue = ir.async_get(rig.hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {
        "circuit": "2",
        "maximum": "40 °C",
        "needed": "45 °C",
        "highest": "42 °C",
    }
    assert rig.state("binary_sensor", "control").attributes["blockers"] == []
    await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, issue_id) is None


async def test_the_mixing_alarms_exist_only_with_a_mixing_valve(rig: Rig) -> None:
    plain = rig.entry is None
    assert plain
    await start_mixing(rig)
    control = rig.entry.runtime_data.control
    assert MIXING_ALARMS <= set(control_alarms_for(control.options))
    assert rig.state("binary_sensor", "alarm_mixed_water_too_hot").state == "off"
    assert ControlAlarm.MIXED_SENSOR_LOST in MIXING_ALARMS


async def test_without_a_mixing_valve_its_alarms_are_left_out(rig: Rig) -> None:
    await set_up(rig, add_entry(rig, options(rig.zones)))
    control = rig.entry.runtime_data.control
    assert not MIXING_ALARMS & set(control_alarms_for(control.options))
    assert "mixing_circuits" not in rig.state("sensor", "control_state").attributes


async def test_the_ai_tools_and_the_diagnostics_tell_each_mixing_circuit(rig: Rig) -> None:
    """I28.5: the boiler's status names each mixing valve now — its target, the mixed water,
    what the valve was told —, the curve tool its own water and the margin; the diagnostics its
    settings and the status its state."""
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    from .test_llm import answer, expose, exposure

    await start_mixing(rig, mixing_target="curve", mixing_slope=0.4, mixing_shift=1.0)
    await rig.switch(True)
    await rig.advance(60)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    status = await answer(rig.hass, "boiler_status")
    [now] = status["control"]["mixing_circuits"]
    assert now["circuit"] == "2"
    assert now["drive"] == "position"
    assert now["command_unit"] == "%"
    assert now["mixed_water"] == 29.0
    assert now["safety_closed"] is None
    curve = await answer(rig.hass, "heating_curve")
    [floor] = curve["mixing_circuits"]
    assert (floor["follows"], floor["slope"], floor["shift"]) == ("curve", 0.4, 1.0)
    assert floor["highest_water"] == FLOOR_MAX
    assert floor["margin"] == MIXING_MARGIN_K
    assert floor["fixed_water"] is None
    assert rig.entry is not None
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    [mixing] = found["control"]["mixing"]
    assert mixing | {"sensor": None, "entity": None} == {
        "circuit": "floor",
        "drive": "position",
        "sensor": None,
        "entity": None,
        "complete": True,
        "limiter_missing": False,
        "maximum": FLOOR_MAX,
        "target_mode": "curve",
        "fixed": None,
        "slope": 0.4,
        "shift": 1.0,
        "margin_k": MIXING_MARGIN_K,
    }
    assert mixing["sensor"].startswith("entity_")  # redacted
    assert found["control"]["status"]["mixing"][0]["circuit"] == "floor"


async def test_drive_a_is_told_in_the_entity_s_temperature(rig: Rig) -> None:
    from .test_llm import answer, expose, exposure

    await start_mixing(rig, "target")
    await rig.switch(True)
    await rig.advance(30)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    status = await answer(rig.hass, "boiler_status")
    [now] = status["control"]["mixing_circuits"]
    assert (now["command"], now["command_unit"]) == (FLOOR_TARGET, "°C")
    curve = await answer(rig.hass, "heating_curve")
    assert curve["mixing_circuits"][0]["fixed_water"] == FLOOR_TARGET
    assert curve["mixing_circuits"][0]["slope"] is None


async def test_control_state_shows_a_target_drive_in_fahrenheit(rig: Rig) -> None:
    from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

    await start_mixing(rig, "target")
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await rig.switch(True)
    await rig.advance(30)
    state = mixing_state(rig)
    assert state["target"] == 86.0
    assert state["command"] == 86.0
    assert state["mixed_water"] == pytest.approx(84.2)


async def test_the_page_gets_each_mixing_circuits_target_and_drive(rig: Rig) -> None:
    """I28.5: the installation the page reads carries the mixing circuit's target, its fixed
    water, the curve's slope and shift as control uses them, and its drive."""
    await start_mixing(rig)
    view = installation_view(rig.hass, rig.entry.runtime_data)
    floor = next(c for c in view["circuits"] if c["id"] == "floor")
    assert floor["control"] == "mixing_valve"
    assert floor["mixing_target"] == "fixed"
    assert floor["mixing_temperature"] == FLOOR_TARGET
    # None stored: control's default from its rooms — the bath is no floor, so the radiators'.
    assert floor["mixing_slope"] == DEFAULT_SLOPE
    assert floor["mixing_shift"] == 0.0
    assert floor["mixing_drive"] == "position"
    straight = next(c for c in view["circuits"] if c["id"] != "floor")
    assert straight["mixing_target"] is None
    assert straight["mixing_drive"] is None


# --- I29.1–I29.2: the circuit's setpoint recorded, and the page told its entities ----------------


async def test_the_setpoint_sensor_follows_the_drive_and_its_state(rig: Rig) -> None:
    """I29.1: the setpoint control gives the valve, in °C, with the drive's state and a safety
    close's cause as recorded attributes; unknown while control drives nothing."""
    await start_mixing(rig)
    sensor = rig.state("sensor", "mixing_setpoint_floor")
    assert sensor.attributes["unit_of_measurement"] == "°C"
    assert sensor.attributes["device_class"] == "temperature"
    assert sensor.attributes["state_class"] == "measurement"
    assert "Mixed water setpoint, circuit 2" in sensor.attributes["friendly_name"]
    await rig.switch(True)
    await rig.advance(60)
    sensor = rig.state("sensor", "mixing_setpoint_floor")
    assert float(sensor.state) == FLOOR_TARGET
    assert sensor.attributes["drive_state"] == mixing_state(rig)["state"]
    assert sensor.attributes["safety"] is None
    mixed(rig, "unavailable")
    await rig.advance(10)
    sensor = rig.state("sensor", "mixing_setpoint_floor")
    assert sensor.attributes["drive_state"] == "safety"
    assert sensor.attributes["safety"] == "sensor_lost"


async def test_the_setpoint_sensor_is_recorded_with_its_attributes(rig: Rig) -> None:
    """I29.1: nothing of it is kept out of the recorder — the page draws its day from it."""
    from custom_components.vtherm_smart_boiler.sensor import MixingSetpointSensor

    assert not getattr(MixingSetpointSensor, "_unrecorded_attributes", frozenset())
    await start_mixing(rig)
    assert rig.state("sensor", "mixing_setpoint_floor").state == "unknown"  # control off


async def test_the_setpoint_sensor_is_in_fahrenheit_where_home_assistant_is(rig: Rig) -> None:
    from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

    await start_mixing(rig, "target")
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await rig.switch(True)
    await rig.advance(30)
    sensor = rig.state("sensor", "mixing_setpoint_floor")
    assert float(sensor.state) == pytest.approx(86.0)
    assert sensor.attributes["unit_of_measurement"] == "°F"


async def test_no_setpoint_sensor_without_a_mixing_valve(rig: Rig) -> None:
    await set_up(rig, add_entry(rig, options(rig.zones)))
    registry = er.async_get(rig.hass)
    assert not [
        e
        for e in er.async_entries_for_config_entry(registry, rig.entry.entry_id)
        if "mixing_setpoint" in e.unique_id
    ]


@pytest.mark.parametrize(
    ("item", "value", "state", "safety"),
    [
        ({"circuit": "floor", "target": float("nan"), "state": "odd"}, None, None, None),
        ({"circuit": "floor", "target": "30", "state": 3, "safety": "cold"}, None, None, None),
        ({"circuit": "floor", "target": True, "state": None, "safety": None}, None, None, None),
        ({"circuit": "other", "target": 30.0, "state": "regulating"}, None, None, None),
        ({"circuit": "floor", "target": 31.26, "state": "held"}, 31.3, "held", None),
        (
            {"circuit": "floor", "target": 25, "state": "safety", "safety": "too_hot"},
            25.0,
            "safety",
            "too_hot",
        ),
    ],
)
async def test_the_setpoint_sensor_shows_nothing_wrong(
    rig: Rig, item: dict[str, Any], value: float | None, state: str | None, safety: str | None
) -> None:
    """I29.8: a target that is no temperature, a state or cause it does not know, another
    circuit's item — nothing wrong shown, no crash."""
    from custom_components.vtherm_smart_boiler.sensor import MixingSetpointSensor

    await start_mixing(rig)
    control = rig.entry.runtime_data.control
    control._status = replace(control.status, mixing=(item,))  # what the drive told, as is
    sensor = MixingSetpointSensor(rig.entry.runtime_data, "floor")
    assert sensor.native_value == value
    assert sensor.extra_state_attributes == {"drive_state": state, "safety": safety}


async def test_the_page_gets_each_mixing_circuits_sensor_and_setpoint(rig: Rig) -> None:
    """I29.2: the mixed water's sensor and the setpoint's sensor, for the chart's history; none
    for the straight circuit."""
    await start_mixing(rig)
    view = installation_view(rig.hass, rig.entry.runtime_data)
    floor = next(c for c in view["circuits"] if c["id"] == "floor")
    assert floor["mixing_sensor"] == MIXED
    assert floor["mixing_setpoint"] == rig.entity("sensor", "mixing_setpoint_floor")
    straight = next(c for c in view["circuits"] if c["id"] != "floor")
    assert straight["mixing_sensor"] is None
    assert straight["mixing_setpoint"] is None


async def test_the_page_gets_every_circuit_s_supply_and_return(rig: Rig) -> None:
    """I30: the straight circuit's supply and return are the boiler's signals; the floor's its
    own sensors — its return where one is picked, else none."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    await start_mixing(rig, return_entity="sensor.floor_return")
    coordinator = rig.entry.runtime_data
    view = installation_view(rig.hass, coordinator)
    floor = next(c for c in view["circuits"] if c["id"] == "floor")
    assert (floor["supply_sensor"], floor["return_sensor"]) == (MIXED, "sensor.floor_return")
    assert floor["own_water"] is True
    straight = next(c for c in view["circuits"] if c["id"] != "floor")
    signals = coordinator.config.signals
    assert straight["supply_sensor"] == signals.get(Signal.FLOW)
    assert straight["return_sensor"] == signals.get(Signal.RETURN)
    # Shown only: control does not follow it.
    assert "sensor.floor_return" not in coordinator.config.watched_entities


async def test_a_straight_circuit_with_sensors_of_its_own_shows_them(rig: Rig) -> None:
    """A circuit fed straight from the boiler behind a buffer: its own return picked is its,
    ``own_water`` set, its flow still the boiler's; without one, the boiler's, ``own_water``
    false."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    await set_up(rig, add_entry(rig, options(rig.zones)))
    coordinator = rig.entry.runtime_data
    view = installation_view(rig.hass, coordinator)
    assert all(c["own_water"] is False for c in view["circuits"])
    signals = coordinator.config.signals
    assert view["circuits"][0]["return_sensor"] == signals.get(Signal.RETURN)
    entry = rig.entry
    circuits = [
        dict(c) | {"return_entity": "sensor.after_buffer"} for c in entry.options["circuits"]
    ]
    rig.hass.config_entries.async_update_entry(
        entry, options={**entry.options, "circuits": circuits}
    )
    await rig.hass.async_block_till_done()
    coordinator = rig.entry.runtime_data
    view = installation_view(rig.hass, coordinator)
    first = view["circuits"][0]
    assert first["return_sensor"] == "sensor.after_buffer"
    assert first["supply_sensor"] == coordinator.config.signals.get(Signal.FLOW)
    assert first["own_water"] is True
