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
from custom_components.vtherm_smart_boiler.core.curve import DEFAULT_SLOPE, curve_of
from custom_components.vtherm_smart_boiler.core.mixing import (
    OVERHEAT_S,
    STUCK_S,
)
from custom_components.vtherm_smart_boiler.core.water import EXCESS_DEFAULT_K
from custom_components.vtherm_smart_boiler.websocket_api import installation_view

from .test_control import (  # the rig fixture comes with them
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    heating_on,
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
    assert setpoint >= FLOOR_TARGET + EXCESS_DEFAULT_K - 0.05
    services = rig.entry.runtime_data.control.allowed_services
    assert ("valve", "set_valve_position") in services
    assert rig.plugin_calls() <= services | {("weather", "get_forecasts")}


async def test_only_the_floor_calling_runs_the_boiler_at_its_target_plus_the_excess(
    rig: Rig,
) -> None:
    await start_mixing(rig)
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.switch(True)
    await rig.advance(60)
    assert rig.gateway.setpoints()[-1] == FLOOR_TARGET + EXCESS_DEFAULT_K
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
        # W42: a record that names an entity is told, not left unread.
        ({"other": {"entity": TARGET, "drive": "target"}}, {TARGET: "mixing_left_target_unknown"}),
        (
            {
                "floor": {
                    "entity": "number.other",
                    "drive": "target",
                    "found": 42.0,
                    "maximum": FLOOR_MAX,
                }
            },
            {"number.other": "mixing_left_target"},  # told at the maximum, 40 °C (G1)
        ),
        (
            # A record of an earlier version, with no maximum: the temperature is not known (G1).
            {"floor": {"entity": "number.other", "drive": "target", "found": 42.0}},
            {"number.other": "mixing_left_target_unknown"},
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
    issue each, and stay in the control state until their notice goes (G2); the others are
    dropped without one."""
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
        in_unit = rig.entry.runtime_data.control.stored()["mixing"]
        on_disk = rig.storage[f"{DOMAIN}.{entry.entry_id}.control"]["data"]["mixing"]
        assert {record["entity"] for record in in_unit.values()} == set(told)
        assert {record["entity"] for record in on_disk.values()} == set(told)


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
    what the valve was told —, the curve tool its own water and the excess; the diagnostics its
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
    assert floor["excess"] == EXCESS_DEFAULT_K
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
        "excess_k": EXCESS_DEFAULT_K,
    }
    assert mixing["sensor"].startswith("entity_")  # redacted
    assert found["control"]["status"]["mixing"][0]["circuit"] == "floor"


async def _w58_rule_everywhere(rig: Rig) -> tuple[Any, Any, Any]:
    """The rule of the first mixing circuit as Control state, Boiler status and the diagnostics
    tell it (W58)."""
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    from .test_llm import answer, expose, exposure

    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    status = await answer(rig.hass, "boiler_status")
    assert rig.entry is not None
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    [state] = rig.state("sensor", "control_state").attributes["mixing_circuits"]
    [tool] = status["control"]["mixing_circuits"]
    [diagnosed] = found["control"]["status"]["mixing"]
    return state, tool, diagnosed


async def test_w58_the_rule_is_told_in_control_state_boiler_status_and_the_diagnostics(
    rig: Rig,
) -> None:
    await start_mixing(rig)
    await rig.switch(True)
    await rig.advance(90)
    state, tool, diagnosed = await _w58_rule_everywhere(rig)
    assert (state["rule"], tool["rule"], diagnosed["rule"]) == ("loop", "loop", "loop")
    rig.dhw = True  # hot water: the valve is held back
    rig.flow = 36.0
    await rig.advance(30)
    state, tool, diagnosed = await _w58_rule_everywhere(rig)
    assert (state["rule"], tool["rule"], diagnosed["rule"]) == ("hot_water",) * 3
    assert tool["state"] == state["state"]


async def test_w58_drive_a_has_no_rule_anywhere(rig: Rig) -> None:
    await start_mixing(rig, "target")
    await rig.switch(True)
    await rig.advance(90)
    rig.dhw = True
    await rig.advance(30)
    state, tool, diagnosed = await _w58_rule_everywhere(rig)
    assert "rule" in state
    assert (state["rule"], tool["rule"], diagnosed["rule"]) == (None, None, None)


async def test_w58_a_state_without_a_rule_is_told_as_none_and_breaks_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing: an entry of Control state that has no ``rule`` (a state from before the key): the
    status tool says ``None``, the diagnostics and the state leave the key out, nothing fails."""
    from custom_components.vtherm_smart_boiler.mixing_drive import MixingDrives

    await start_mixing(rig)
    await rig.switch(True)
    await rig.advance(90)
    plain = MixingDrives.status

    def without(self: MixingDrives) -> tuple[dict[str, Any], ...]:
        return tuple({k: v for k, v in item.items() if k != "rule"} for item in plain(self))

    monkeypatch.setattr(MixingDrives, "status", without)
    await rig.advance(30)
    state, tool, diagnosed = await _w58_rule_everywhere(rig)
    assert "rule" not in state
    assert "rule" not in diagnosed
    assert tool["rule"] is None
    assert tool["circuit"]
    assert tool["state"] == "regulating"


async def test_w58_boiler_status_names_every_rule_and_the_setting_to_turn_off(rig: Rig) -> None:
    from .test_llm import exposure, tools

    await start_mixing(rig)
    await exposure(rig.hass)
    from .test_llm import expose

    expose(rig.hass, rig.entity("sensor", "control_state"))
    description = tools(rig.hass)[f"{DOMAIN}__boiler_status"].description
    assert description is not None
    for name in ("step", "hot_water_limit", "hot_water", "proportion", "reopening", "loop"):
        assert name in description
    assert "Hot water has priority" in description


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


# --- W41: a controller that cannot close ---
# A controller whose lowest temperature is above the circuit's maximum (40 °C), or a position
# valve whose close does not go out: the boiler's water is held at the maximum. The number
# service of these tests rejects a value outside the entity's range, as Home Assistant does.

from custom_components.vtherm_smart_boiler.core.mixing import VALVE_CLOSED  # noqa: E402

from .test_mixing_drive import (  # noqa: E402
    _W41_NUMBER_VALVE,
    _w41_break,
    _w41_mend,
    _w41_range,
    _w41_services,
    _w41_show,
    _w41_target,
    _w41_valve,
)

_W41_ISSUE = "mixing_controller_range"
_W41_HOT = "43.0"  # the maximum + 3 K: too hot after a minute
_W41_COLD_DAY = -10.0  # the radiators' curve is above the floor's maximum


def _w41_keep_reporting(rig: Rig) -> None:
    """The mixed water's sensor reports again at every tick, its value as the test last set it
    (a lost one reports its state again too): a sensor that never reports is judged stale by the
    boiler's flow's age limit, which these tests do not mean — they set a lost sensor by its
    state."""
    plain = rig.advance

    async def advance(seconds: float, step: float = 10.0) -> None:
        elapsed = 0.0
        while elapsed < seconds:
            state = rig.hass.states.get(MIXED)
            if state is not None:
                rig.hass.states.async_set(MIXED, state.state, state.attributes)
            await plain(step, step)
            elapsed += step

    rig.advance = advance  # type: ignore[method-assign]


async def _w41_start(
    rig: Rig,
    drive: str = "target",
    *,
    low: float = 45.0,
    high: float = 80.0,
    shown: object = 60.0,
    mixed_water: str = "29.0",
    lowest_water: float | None = None,
    only_floor: bool = False,
    **circuit: Any,
) -> Any:
    """The floor behind a mixing valve, at most 40 °C, its controller's range wrong by default
    (45–80 °C, showing 60); a cold day, so that the radiators' curve is above the floor's maximum.
    Control is not switched on. Returns the devices' log (writes taken, writes rejected)."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass, mixed_water)
    log = _w41_services(rig.hass)  # replaces the plain services: a value out of range raises
    if drive == "target":
        _w41_target(rig.hass, TARGET, low=low, high=high, shown=shown)
    elif circuit.get("mixing_valve_entity", VALVE) != VALVE:
        _w41_valve(rig.hass, circuit["mixing_valve_entity"])
    found = mixing_options(rig, drive, **circuit)
    if lowest_water is not None:
        found["control"]["hard_min"] = lowest_water
    await set_up(rig, add_entry(rig, found))
    _w41_keep_reporting(rig)
    rig.outdoor = _W41_COLD_DAY
    if only_floor:
        rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    return log


def _w41_alarm(rig: Rig, key: str) -> str:
    return rig.state("binary_sensor", f"alarm_{key}").state


def _w41_held(rig: Rig) -> bool:
    """The valve's second stage's alarm, which the hold shares: on while the water is held."""
    return _w41_alarm(rig, "mixing_valve_not_closing") == "on"


def _w41_issue(rig: Rig) -> ir.IssueEntry | None:
    return ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"{_W41_ISSUE}_{rig.entry.entry_id}_floor"
    )


async def _w41_tripped(rig: Rig, log: Any) -> None:
    """Control on, a cold day settled, then the mixed water too hot for a minute and some."""
    await rig.switch(True)
    await rig.advance(900)
    mixed(rig, _W41_HOT)
    await rig.advance(OVERHEAT_S + 20)


@pytest.mark.parametrize("only_floor", [False, True], ids=["radiators_call_too", "floor_alone"])
async def test_w41_a_close_the_controller_cannot_make_holds_the_boiler_at_the_maximum(
    rig: Rig, only_floor: bool
) -> None:
    """Range changed to 45–80 while the controller was held at 30, then too hot: the lowest is
    written, and the next step the boiler's setpoint is 40, never higher until the hold ends —
    also with only the floor calling (the main curve would apply to it then: from the floor's own
    35 it rises to the 40 and no further)."""
    log = await _w41_start(rig, low=10.0, high=60.0, shown=35.0, only_floor=only_floor)
    await rig.switch(True)
    await rig.advance(900)
    assert log.writes[-1] == (TARGET, FLOOR_TARGET)  # held at 30
    assert not _w41_held(rig)
    if only_floor:
        assert rig.gateway.setpoints()[-1] == FLOOR_TARGET + EXCESS_DEFAULT_K
    else:
        assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    _w41_range(rig.hass, TARGET, 45.0, 80.0)  # the controller's range changed
    _w41_show(rig.hass, TARGET, 60.0)
    taken = len(log.writes)
    mixed(rig, _W41_HOT)
    await rig.advance(OVERHEAT_S + 20)
    assert log.writes[taken:] == [(TARGET, 45.0)]  # the lowest, once, at the trip
    assert log.rejected == []
    assert _w41_alarm(rig, "mixed_water_too_hot") == "on"
    assert _w41_held(rig)  # at once, well before 180 s after the trip
    assert mixing_state(rig)["valve_not_closing"] is True
    if not only_floor:
        assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    seen = len(rig.gateway.setpoints())
    await rig.advance(100)  # still short of the old rule's 180 s
    assert all(value <= FLOOR_MAX for value in rig.gateway.setpoints()[seen - 1 :])
    if only_floor:
        await rig.advance(600)  # the ramp's 1 K a minute, the hold still on
        assert all(value <= FLOOR_MAX for value in rig.gateway.setpoints()[seen - 1 :])
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert len(log.writes) == taken + 1
    # control off: handed back once; nothing above the maximum is written, nothing repeated
    await rig.switch(False)
    await rig.advance(60)
    assert log.rejected == []
    assert len(log.writes) == taken + 1  # shown 45 is the lowest already: nothing more
    assert _w41_issue(rig) is None


async def test_w41_the_hold_wins_over_a_boilers_lowest_water_and_gives_it_back(rig: Rig) -> None:
    """A boiler whose lowest water is 50 °C: its water is 40 while held, then back above 50."""
    log = await _w41_start(rig, lowest_water=50.0)
    await _w41_tripped(rig, log)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    mixed(rig, "38.0")
    _w41_show(rig.hass, TARGET, 35.0)
    await rig.advance(60)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    await rig.advance(900)  # back up at the ramp's 1 K a minute, as after any hold
    assert rig.gateway.setpoints()[-1] >= 50.0


async def test_w41_tripped_and_cooled_a_controller_showing_45_keeps_the_hold_until_lowered(
    rig: Rig,
) -> None:
    log = await _w41_start(rig)
    await _w41_tripped(rig, log)
    assert _w41_held(rig)
    mixed(rig, "38.0")  # cooled: the water is back, the controller still shows 45
    await rig.advance(30)
    seen = len(rig.gateway.setpoints())
    await rig.advance(300)
    assert _w41_alarm(rig, "mixed_water_too_hot") == "off"
    assert _w41_held(rig)
    assert all(value <= FLOOR_MAX for value in rig.gateway.setpoints()[seen - 1 :])
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    _w41_show(rig.hass, TARGET, 35.0)  # lowered
    await rig.advance(60)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX  # the radiators back on their curve
    assert log.rejected == []


async def test_w41_tripped_and_cooled_a_controller_showing_35_ends_the_hold(rig: Rig) -> None:
    log = await _w41_start(rig)
    await _w41_tripped(rig, log)
    assert _w41_held(rig)
    mixed(rig, "38.0")
    _w41_show(rig.hass, TARGET, 35.0)
    await rig.advance(60)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert log.rejected == []


async def test_w41_the_range_put_right_ends_the_hold_and_the_issue(rig: Rig) -> None:
    log = await _w41_start(rig)
    await _w41_tripped(rig, log)
    mixed(rig, "38.0")
    await rig.advance(30)
    assert _w41_held(rig)
    assert _w41_issue(rig) is not None
    _w41_range(rig.hass, TARGET, 10.0, 60.0)
    await rig.advance(120)
    assert not _w41_held(rig)
    assert _w41_issue(rig) is None
    assert log.writes[-1] == (TARGET, FLOOR_TARGET)  # the circuit's own target again
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert log.rejected == []


async def test_w41_the_target_lowered_while_the_water_is_still_hot_keeps_the_hold(
    rig: Rig,
) -> None:
    log = await _w41_start(rig)
    await _w41_tripped(rig, log)
    _w41_show(rig.hass, TARGET, 35.0)
    await rig.advance(60)
    assert _w41_held(rig)  # the water is still above the maximum
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    mixed(rig, "38.0")
    await rig.advance(60)
    assert not _w41_held(rig)


# The sensor lost, the range wrong.


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "nan"])
async def test_w41_a_lost_sensor_with_the_controller_showing_45_holds_the_boiler(
    rig: Rig, reading: str
) -> None:
    log = await _w41_start(rig, shown=45.0)
    await rig.switch(True)
    await rig.advance(900)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    mixed(rig, reading)
    await rig.advance(30)
    assert _w41_alarm(rig, "mixed_sensor_lost") == "on"
    assert _w41_held(rig)  # at once, with no hot reading
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert log.writes == []  # it shows the lowest: nothing is written, nothing opens
    assert log.rejected == []
    await rig.advance(300)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    mixed(rig, "29.0")  # a reading back
    await rig.advance(60)
    assert not _w41_held(rig)
    assert _w41_alarm(rig, "mixed_sensor_lost") == "off"
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX


async def test_w41_a_lost_sensor_hold_ends_when_the_controller_is_lowered_to_35(rig: Rig) -> None:
    log = await _w41_start(rig, shown=45.0)
    await rig.switch(True)
    await rig.advance(900)
    mixed(rig, "unavailable")
    await rig.advance(60)
    assert _w41_held(rig)
    _w41_show(rig.hass, TARGET, 35.0)
    await rig.advance(60)
    assert not _w41_held(rig)  # the sensor is still lost: the controller's own loop goes on
    assert _w41_alarm(rig, "mixed_sensor_lost") == "on"
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert log.rejected == []


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "nan"])
async def test_w41_too_hot_water_then_a_lost_sensor_keeps_the_hold_whatever_the_controller_shows(
    rig: Rig, reading: str
) -> None:
    """Added after the code's critique. Maximum 40 °C, the controller's lowest 45, showing 35,
    the mixed water 60 °C: the boiler's water is capped at 40. The sensor lost: still 40, for an
    hour, never the curve (the water ran too hot with that target: the controller was not
    regulating). The sensor back at 38 with the target at 35: the cap goes."""
    log = await _w41_start(rig, shown=35.0)
    await rig.switch(True)
    await rig.advance(900)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX  # the radiators on their curve
    mixed(rig, "60.0")
    await rig.advance(OVERHEAT_S + 20)
    assert _w41_alarm(rig, "mixed_water_too_hot") == "on"
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    mixed(rig, reading)  # the sensor lost
    await rig.advance(30)
    assert _w41_alarm(rig, "mixed_sensor_lost") == "on"
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    seen = len(rig.gateway.setpoints())
    await rig.advance(3600)  # an hour
    assert _w41_held(rig)
    assert all(value <= FLOOR_MAX for value in rig.gateway.setpoints()[seen - 1 :])
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert mixing_state(rig)["valve_not_closing"] is True
    assert log.rejected == []
    assert log.writes == []  # it shows 35, below its lowest: a close writes nothing, nothing opens
    mixed(rig, "38.0")  # the sensor back, the controller still showing 35
    await rig.advance(60)
    assert not _w41_held(rig)
    assert _w41_alarm(rig, "mixed_sensor_lost") == "off"
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX  # the radiators back on their curve
    assert log.rejected == []


async def test_w41_too_hot_then_lost_then_back_with_the_controller_showing_45_keeps_the_hold(
    rig: Rig,
) -> None:
    """The reading back at or below the maximum ends the hold only with a target at or below it."""
    log = await _w41_start(rig, shown=45.0)
    await _w41_tripped(rig, log)
    assert _w41_held(rig)
    mixed(rig, "unavailable")
    await rig.advance(600)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    mixed(rig, "38.0")
    await rig.advance(300)
    assert _w41_held(rig)  # the controller still shows 45
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    _w41_show(rig.hass, TARGET, 35.0)
    await rig.advance(60)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert log.rejected == []


async def test_w41_a_lost_sensor_hold_with_the_reading_back_at_the_maximum_ends(
    rig: Rig,
) -> None:
    """A hold that a lost sensor began (no hot water in it) ends with a reading at or below the
    maximum, as before the critique."""
    log = await _w41_start(rig, shown=45.0)
    await rig.switch(True)
    await rig.advance(900)
    mixed(rig, "unavailable")
    await rig.advance(60)
    assert _w41_held(rig)
    mixed(rig, "40.0")
    await rig.advance(60)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert log.rejected == []


async def test_w41_a_lost_sensor_with_the_controller_showing_35_from_the_start_holds_nothing(
    rig: Rig,
) -> None:
    log = await _w41_start(rig, shown=35.0)
    await rig.switch(True)
    await rig.advance(900)
    mixed(rig, "unavailable")
    await rig.advance(600)
    assert _w41_alarm(rig, "mixed_sensor_lost") == "on"
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX  # the radiators on their curve
    assert log.writes == []
    assert log.rejected == []
    assert _w41_issue(rig) is not None  # the range is told all the same


async def test_w41_a_controller_unavailable_for_an_hour_with_the_sensor_lost_range_right_holds_nothing(  # noqa: E501
    rig: Rig,
) -> None:
    log = await _w41_start(rig, low=10.0, high=60.0, shown=35.0)
    await rig.switch(True)
    await rig.advance(900)
    assert log.writes[-1] == (TARGET, FLOOR_TARGET)
    mixed(rig, "unavailable")
    rig.hass.states.async_set(TARGET, "unavailable")
    await rig.advance(3600)
    assert not _w41_held(rig)
    assert mixing_state(rig)["drive_failed"] is True
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert log.rejected == []


# B: a position valve whose close does not go out, the sensor lost with it.


_W41_B_KINDS = [
    pytest.param(VALVE, "unavailable", id="unavailable"),
    pytest.param(_W41_NUMBER_VALVE, "lowest_rose", id="number_lowest_10"),
    pytest.param(VALVE, "no_position", id="valve_without_position"),
]


@pytest.mark.parametrize(("entity", "kind"), _W41_B_KINDS)
async def test_w41_a_valve_that_cannot_be_closed_with_the_sensor_lost_holds_the_boiler_after_180_s(
    rig: Rig, entity: str, kind: str
) -> None:
    log = await _w41_start(rig, "position", mixed_water="25.0", mixing_valve_entity=entity)
    await rig.switch(True)
    await rig.advance(900)
    assert [v for e, v in log.writes if e == entity][-1] > 0  # the loop has it open
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    _w41_break(rig.hass, entity, kind)
    mixed(rig, "unavailable")  # both on one device
    await rig.advance(150)
    assert not _w41_held(rig)  # short of 180 s from the first close that did not go out
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert mixing_state(rig)["drive_failed"] is True
    await rig.advance(50)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert mixing_state(rig)["valve_not_closing"] is True
    await rig.advance(300)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    # the valve back: its close goes out — 0 % — and the hold goes
    _w41_mend(rig.hass, entity, kind)
    await rig.advance(30)
    assert log.writes[-1] == (entity, VALVE_CLOSED)
    assert not _w41_held(rig)
    assert _w41_alarm(rig, "mixed_sensor_lost") == "on"
    await rig.advance(60)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX


@pytest.mark.parametrize(("entity", "kind"), _W41_B_KINDS)
async def test_w41_the_sensor_back_ends_the_hold_of_a_valve_that_cannot_be_reached(
    rig: Rig, entity: str, kind: str
) -> None:
    log = await _w41_start(rig, "position", mixed_water="25.0", mixing_valve_entity=entity)
    await rig.switch(True)
    await rig.advance(900)
    _w41_break(rig.hass, entity, kind)
    mixed(rig, "unavailable")
    count = len(log.writes)
    await rig.advance(240)
    assert _w41_held(rig)
    assert mixing_state(rig)["drive_failed"] is True  # the close was tried, and did not go out
    assert (entity, VALVE_CLOSED) not in log.writes[count:]
    mixed(rig, "25.0")
    await rig.advance(60)
    assert not _w41_held(rig)


# W60: a safety close of a valve run by position always goes out, and is seen to have worked.


@pytest.mark.parametrize("ends", ["closed", "sensor_back"])
@pytest.mark.parametrize("entity", [VALVE, _W41_NUMBER_VALVE], ids=["valve", "number"])
async def test_w60_a_valve_that_stays_open_with_the_sensor_lost_holds_the_boiler_after_180_s(
    rig: Rig, entity: str, ends: str
) -> None:
    """It takes every write and moves no more: the boiler's water, above the floor's maximum on
    this cold day, comes down to it, and is free again once the valve closes or the sensor is
    back."""
    await _w41_start(rig, "position", mixed_water="25.0", mixing_valve_entity=entity)
    await rig.switch(True)
    await rig.advance(900)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    taken: list[float] = []

    async def takes(call: ServiceCall) -> None:
        taken.append(float(call.data["position" if call.domain == "valve" else "value"]))

    def shows(position: int) -> None:
        state = rig.hass.states.get(entity)
        assert state is not None
        if entity == VALVE:
            rig.hass.states.async_set(
                entity, "open", {**state.attributes, "current_position": position}
            )
        else:
            rig.hass.states.async_set(entity, str(position), state.attributes)

    rig.hass.services.async_register("valve", "set_valve_position", takes)
    rig.hass.services.async_register("number", "set_value", takes)
    shows(60)
    mixed(rig, "unavailable")
    await rig.advance(150)
    assert not _w41_held(rig)  # short of 180 s from the first close
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    await rig.advance(50)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert mixing_state(rig)["valve_not_closing"] is True
    assert mixing_state(rig)["drive_failed"] is False
    count = len(rig.gateway.setpoints())
    await rig.advance(300)
    assert set(rig.gateway.setpoints()[count:]) <= {FLOOR_MAX}
    assert taken == [VALVE_CLOSED] * len(taken)
    assert 8 <= len(taken) <= 9  # each minute of the 500 s
    if ends == "closed":
        shows(0)
    else:
        mixed(rig, "25.0")
    await rig.advance(90)
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX


async def test_w60_too_hot_water_closes_the_idle_valve_somebody_opened(rig: Rig) -> None:
    """The bath calls for nothing and its valve was written closed: opened by hand it is left,
    until the mixed water is too hot — closed then, and again when it is opened again."""
    log = await _w41_start(rig, "position", mixed_water="25.0")
    rig.zones.set("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.switch(True)
    await rig.advance(900)
    before = list(log.writes)
    assert before[-1] == (VALVE, VALVE_CLOSED)

    def opened_by_hand() -> None:
        rig.hass.states.async_set(VALVE, "open", {"current_position": 60, "supported_features": 15})

    def shown() -> float:
        state = rig.hass.states.get(VALVE)
        assert state is not None
        return state.attributes["current_position"]

    opened_by_hand()
    await rig.advance(300)
    assert log.writes == before
    mixed(rig, _W41_HOT)
    await rig.advance(OVERHEAT_S + 20)
    assert mixing_state(rig)["safety"] == "too_hot"
    assert shown() == VALVE_CLOSED
    opened_by_hand()
    await rig.advance(70)
    assert shown() == VALVE_CLOSED
    assert set(log.writes[len(before) :]) == {(VALVE, VALVE_CLOSED)}
    mixed(rig, "25.0")
    await rig.advance(30)
    count = len(log.writes)
    await rig.advance(300)
    assert len(log.writes) == count
    assert _w41_alarm(rig, "mixed_water_too_hot") == "off"


@pytest.mark.parametrize("last_known", [0, 60], ids=["closed", "opened_by_hand"])
async def test_w60_ten_minutes_with_sensor_and_valve_offline_beside_the_radiators(
    rig: Rig, last_known: int
) -> None:
    """The bath calls for nothing, its valve written closed. Last known closed: the radiators'
    water goes on above the floor's maximum. Last known open: held at it after 180 s. Both back:
    the close that failed goes out, once, and the water is free."""
    log = await _w41_start(rig, "position", mixed_water="25.0")
    rig.zones.set("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.switch(True)
    await rig.advance(900)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    there = {"current_position": last_known, "supported_features": 15}
    rig.hass.states.async_set(VALVE, "open" if last_known else "closed", there)
    await rig.advance(20)
    writes, sent = len(log.writes), len(rig.gateway.setpoints())
    mixed(rig, "unavailable")
    rig.hass.states.async_set(VALVE, "unavailable")
    await rig.advance(150)
    assert min(rig.gateway.setpoints()[sent:]) > FLOOR_MAX
    await rig.advance(50)
    sent = len(rig.gateway.setpoints())
    await rig.advance(400)
    found = set(rig.gateway.setpoints()[sent:])
    assert found
    if last_known:
        assert found == {FLOOR_MAX}
        assert _w41_held(rig)
    else:
        assert min(found) > FLOOR_MAX
        assert not _w41_held(rig)
    assert len(log.writes) == writes
    assert mixing_state(rig)["drive_failed"] is True
    mixed(rig, "25.0")
    rig.hass.states.async_set(VALVE, "open" if last_known else "closed", there)
    await rig.advance(600)
    assert log.writes[writes:] == [(VALVE, VALVE_CLOSED)]
    assert mixing_state(rig)["drive_failed"] is False
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX


@pytest.mark.parametrize("valve", ["closes", "stays_open", "offline"])
async def test_w60_the_repeats_of_a_close_leave_the_journal_and_the_store_quiet(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, valve: str
) -> None:
    """Ten minutes of one close: one entry in the journal, and no save of control's state after
    its first minutes; a second close, its own entry."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    log = await _w41_start(rig, "position", mixed_water="25.0")
    await rig.switch(True)
    await rig.advance(900)
    coordinator = rig.entry.runtime_data
    saves: list[str] = []
    for name in ("async_save_control_now", "schedule_control_save"):
        plain = getattr(coordinator, name)

        def counted(*args: Any, _plain: Any = plain, _name: str = name, **kw: Any) -> Any:
            saves.append(_name)
            return _plain(*args, **kw)

        monkeypatch.setattr(coordinator, name, counted)

    def closes() -> list[str | None]:
        entries = coordinator.journal.entries
        return [e.cause for e in entries if e.kind is Kind.MIXING_CLOSED]

    if valve == "stays_open":

        async def takes(call: ServiceCall) -> None:
            log.writes.append((call.data["entity_id"], call.data["position"]))

        rig.hass.services.async_register("valve", "set_valve_position", takes)
        rig.hass.states.async_set(VALVE, "open", {"current_position": 60, "supported_features": 15})
        await rig.advance(20)
    elif valve == "offline":
        rig.hass.states.async_set(VALVE, "unavailable")
    before = len(log.writes)
    mixed(rig, "unavailable")
    await rig.advance(240)  # the close, and the hold where there is one
    assert closes() == ["sensor_lost"]
    entries = len(coordinator.journal.entries)
    saves.clear()
    await rig.advance(600)
    assert closes() == ["sensor_lost"]
    assert len(coordinator.journal.entries) == entries
    assert saves == []
    assert len(log.writes) - before == (0 if valve == "offline" else 14)  # at 10, 70 … 790 s
    mixed(rig, "25.0")
    await rig.advance(60)
    mixed(rig, "unavailable")
    await rig.advance(120)
    assert closes() == ["sensor_lost", "sensor_lost"]


# The wrong range alone: the issue, and nothing else.


async def test_w41_a_wrong_range_alone_is_told_after_a_minute_and_changes_nothing_else(
    rig: Rig,
) -> None:
    log = await _w41_start(rig, shown=60.0)
    assert _w41_issue(rig) is None
    await rig.switch(True)
    await rig.advance(30)
    assert _w41_issue(rig) is None  # not before a minute
    await rig.advance(90)
    issue = _w41_issue(rig)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    assert issue.is_persistent is False
    assert issue.translation_key == _W41_ISSUE
    placeholders = issue.translation_placeholders
    assert placeholders is not None
    assert set(placeholders) == {"circuit", "entity", "lowest", "maximum"}
    assert placeholders["entity"] == TARGET
    assert "45" in placeholders["lowest"]
    assert "40" in placeholders["maximum"]
    # the water is fine: nothing written, no hold; the controller shows 60 with no hot water
    await rig.advance(600)
    assert log.writes == []
    assert log.rejected == []
    assert not _w41_held(rig)
    assert rig.gateway.setpoints()[-1] > FLOOR_MAX
    assert rig.state("binary_sensor", "control").attributes["blockers"] == []  # not refused
    # the range right: the issue is gone
    _w41_range(rig.hass, TARGET, 10.0, 60.0)
    await rig.advance(30)
    assert _w41_issue(rig) is None


async def test_w41_the_issue_is_gone_at_control_off(rig: Rig) -> None:
    await _w41_start(rig)
    await rig.switch(True)
    await rig.advance(120)
    assert _w41_issue(rig) is not None
    await rig.switch(False)
    await rig.advance(10)
    assert _w41_issue(rig) is None  # the range is still wrong
    await rig.advance(120)
    assert _w41_issue(rig) is None


async def test_w41_a_range_wrong_for_less_than_a_minute_is_not_told(rig: Rig) -> None:
    await _w41_start(rig, low=10.0, high=60.0, shown=35.0)
    await rig.switch(True)
    await rig.advance(60)
    assert _w41_issue(rig) is None
    _w41_range(rig.hass, TARGET, 45.0, 80.0)
    await rig.advance(30)
    assert _w41_issue(rig) is None
    _w41_range(rig.hass, TARGET, 10.0, 60.0)  # right again before the minute
    await rig.advance(120)
    assert _w41_issue(rig) is None


async def test_w41_a_right_range_has_no_issue(rig: Rig) -> None:
    await _w41_start(rig, low=10.0, high=60.0, shown=35.0)
    await rig.switch(True)
    await rig.advance(300)
    assert _w41_issue(rig) is None


# Wrong input to the range: no crash, nothing above the maximum written, today's rule.


@pytest.mark.parametrize(
    "attributes",
    [
        {"min": 80.0, "max": 45.0},  # swapped
        {"min": "low", "max": "high"},  # text
        {"min": float("nan"), "max": float("nan")},
        {"min": 45.0, "max": 80.0, "unit_of_measurement": "W"},  # no temperature
    ],
    ids=["swapped", "text", "nan", "not_a_temperature"],
)
async def test_w41_a_range_that_cannot_be_read_is_no_crash_and_keeps_todays_180_s(
    rig: Rig, attributes: dict[str, Any]
) -> None:
    log = await _w41_start(rig)
    state = rig.hass.states.get(TARGET)
    assert state is not None
    rig.hass.states.async_set(TARGET, "60.0", {**state.attributes, **attributes})
    await rig.switch(True)
    await rig.advance(900)
    mixed(rig, _W41_HOT)
    await rig.advance(OVERHEAT_S + 20)
    assert _w41_alarm(rig, "mixed_water_too_hot") == "on"
    assert not _w41_held(rig)  # today's 180 s, not at once
    assert all(value <= FLOOR_MAX for _, value in log.writes)
    await rig.advance(STUCK_S + 20)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert all(value <= FLOOR_MAX for _, value in log.writes)
    assert rig.state("binary_sensor", "control").state == "on"


async def test_w41_a_controller_that_is_gone_is_no_crash_and_keeps_todays_180_s(
    rig: Rig,
) -> None:
    log = await _w41_start(rig, low=10.0, high=60.0, shown=35.0)
    await rig.switch(True)
    await rig.advance(900)
    rig.hass.states.async_remove(TARGET)
    mixed(rig, _W41_HOT)
    await rig.advance(OVERHEAT_S + 20)
    assert _w41_alarm(rig, "mixed_water_too_hot") == "on"
    assert not _w41_held(rig)
    await rig.advance(STUCK_S + 20)
    assert _w41_held(rig)
    assert rig.gateway.setpoints()[-1] == FLOOR_MAX
    assert all(value <= FLOOR_MAX for _, value in log.writes)
    assert rig.state("binary_sensor", "control").state == "on"


# A restart with the range wrong: handed back once, nothing repeated.


@pytest.mark.parametrize(
    ("shown", "expected"),
    [(60.0, [(TARGET, 45.0)]), (45.0, [])],
    ids=["shown_above_the_lowest", "shown_at_the_lowest"],
)
async def test_w41_a_restart_with_the_range_wrong_hands_back_once_into_the_range(
    rig: Rig, shown: float, expected: list[tuple[str, float]]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    log = _w41_services(rig.hass)
    _w41_target(rig.hass, TARGET, low=45.0, high=80.0, shown=shown)
    entry = add_entry(rig, mixing_options(rig, "target"))
    key = f"{DOMAIN}.{entry.entry_id}.control"
    rig.storage[key]["data"] |= {
        "mixing": {"floor": {"entity": TARGET, "drive": "target", "found": 42.0, "written": 45.0}}
    }
    await set_up(rig, entry)
    await rig.advance(30)
    assert log.writes == expected  # the found 42 capped at 40, moved into 45–80
    assert log.rejected == []
    await rig.advance(180)
    assert log.writes == expected  # nothing repeated
    assert log.rejected == []
    assert "mixing" not in rig.entry.runtime_data.control.stored()


# Texts: the two alarms no longer say "valve closed".


def _w41_translations(language: str) -> dict[str, Any]:
    import json
    from pathlib import Path

    import custom_components.vtherm_smart_boiler as plugin

    path = Path(plugin.__file__).parent / "translations" / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _w41_find(tree: Any, key: str) -> Any:
    if isinstance(tree, dict):
        if key in tree:
            return tree[key]
        for value in tree.values():
            found = _w41_find(value, key)
            if found is not None:
                return found
    return None


def test_w41_the_two_alarms_do_not_say_the_valve_is_closed() -> None:
    """Untrue where nothing closed: the names end after the cause."""
    english = _w41_translations("en")
    assert _w41_find(english, "alarm_mixed_water_too_hot")["name"] == (
        "Control: mixed water too hot"
    )
    assert _w41_find(english, "alarm_mixed_sensor_lost")["name"] == (
        "Control: mixed water's sensor lost"
    )
    polish = _w41_translations("pl")
    for key in ("alarm_mixed_water_too_hot", "alarm_mixed_sensor_lost"):
        name = _w41_find(polish, key)["name"]
        assert name.strip()
        assert "zamkni" not in name.lower(), name  # "zawór zamknięty"


@pytest.mark.parametrize("language", ["en", "pl"])
def test_w41_the_repair_issue_has_its_text_and_leaves_no_placeholder_open(language: str) -> None:
    import re

    issue = _w41_translations(language)["issues"][_W41_ISSUE]
    assert issue["title"].strip()
    assert issue["description"].strip()
    found = set(re.findall(r"\{(\w+)\}", issue["description"]))
    assert found <= {"circuit", "entity", "lowest", "maximum"}
    assert {"entity", "lowest", "maximum"} <= found


# --- W32, step 5a: the excess, a field of the circuit, and a room whose own valve regulates it ---


async def _only_the_floor(rig: Rig, drive: str = "position", **circuit: Any) -> list:
    """Only the floor calls, control on for a minute."""
    writes = await start_mixing(rig, drive, **circuit)
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.switch(True)
    await rig.advance(60)
    return writes


@pytest.mark.parametrize("excess", [0, 5, 12.5, 20])
async def test_the_boiler_gives_the_floor_s_water_plus_its_own_excess(
    rig: Rig, excess: float
) -> None:
    await _only_the_floor(rig, water_excess=excess)
    assert rig.gateway.setpoints()[-1] == FLOOR_TARGET + excess
    assert mixing_state(rig)["target"] == FLOOR_TARGET  # the boiler's water only


async def test_the_excess_is_never_written_to_the_controller(rig: Rig) -> None:
    """Drive A gets the water the floor needs, not the boiler's."""
    writes = await _only_the_floor(rig, "target", water_excess=20)
    assert rig.gateway.setpoints()[-1] == FLOOR_TARGET + 20
    assert writes == [(TARGET, FLOOR_TARGET)]


@pytest.mark.parametrize(
    "raw",
    [None, "", "warm", "nan", float("nan"), float("inf"), -1, 20.5, 500, True, [10], {"k": 10}],
    ids=str,
)
async def test_an_excess_missing_or_not_usable_is_5_k_and_control_runs(rig: Rig, raw: Any) -> None:
    """A stored value nobody can read never stops the heating, nor makes the water wrong."""
    await _only_the_floor(rig, water_excess=raw)
    assert rig.gateway.setpoints()[-1] == FLOOR_TARGET + 5.0
    assert rig.state("binary_sensor", "control").attributes["blockers"] == []


async def test_the_excess_is_told_as_it_is_set(rig: Rig) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    from .test_llm import answer, expose, exposure

    await _only_the_floor(rig, water_excess=8.5)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    [floor] = (await answer(rig.hass, "heating_curve"))["mixing_circuits"]
    assert floor["excess"] == 8.5
    assert "margin" not in floor
    [mixing] = (await async_get_config_entry_diagnostics(rig.hass, rig.entry))["control"]["mixing"]
    assert mixing["excess_k"] == 8.5
    assert "margin_k" not in mixing


@pytest.mark.parametrize(("excess", "needed"), [(0, None), (2, None), (10, "50 °C")])
async def test_the_warning_takes_the_circuit_s_own_excess(
    rig: Rig, excess: float, needed: str | None
) -> None:
    """The straight circuit holds the boiler to 42 °C, the floor's maximum is 40 °C: the warning
    comes only where 40 plus the excess is above 42."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry_options = mixing_options(rig, water_excess=excess)
    entry_options["circuits"][0] |= {"max_flow": 42.0}
    await set_up(rig, add_entry(rig, entry_options))
    issue = ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"{MIXING_MARGIN_ISSUE}_{rig.entry.entry_id}_floor"
    )
    if needed is None:
        assert issue is None
    else:
        assert issue is not None
        assert (issue.translation_placeholders or {})["needed"] == needed


VALVE_CONTROL = {
    "thermostat_type": "thermostat_over_climate",
    "auto_regulation_mode": "auto_regulation_valve",
}


async def _idle_head(rig: Rig, settings: dict[str, Any], *, bath: bool = True) -> None:
    """The radiators' room asks for heat and its valve is open, but its head reports no device
    active, as an idle radiator head does; the floor calls or not."""
    await start_mixing(rig)
    rig.zones.configure("living", **settings)
    rig.zones.set(
        "living",
        hvac_action="heating",
        valve_open_percent=60,
        on_percent=0.6,
        specific_states={"is_device_active": False},
    )
    if not bath:
        rig.zones.set("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.switch(True)
    await rig.advance(60)


async def test_a_room_under_valve_control_with_an_idle_head_gets_its_water(rig: Rig) -> None:
    """R2: VT regulates that room's valve itself, so an asking room with an open valve holds its
    group's water whatever the head reports: the curve, above the floor's 35 °C."""
    rig.outdoor = 0.0
    await _idle_head(rig, VALVE_CONTROL)
    await rig.advance(600)  # the water is next decided for the 0 °C read after the start
    assert rig.gateway.setpoints()[-1] == pytest.approx(curve_of(1.0, 0.0).flow(0.0), abs=0.06)


async def test_an_idle_head_does_not_start_the_boiler_by_itself(rig: Rig) -> None:
    """R2: the rule is for the water alone — what starts the boiler is VT's helper."""
    rig.zones.set_helper("off")
    await _idle_head(rig, VALVE_CONTROL, bath=False)
    await rig.advance(300)
    assert not heating_on(rig)


@pytest.mark.parametrize(
    ("kind", "mode"),
    [
        (None, None),
        ("thermostat_over_climate", None),
        ("thermostat_over_climate", "auto_regulation_strong"),
        ("thermostat_over_climate", ["auto_regulation_valve"]),
        ("thermostat_over_climate", True),
        ("thermostat_over_switch", "auto_regulation_valve"),  # the mode left over
        (7, "auto_regulation_valve"),
    ],
)
async def test_an_idle_head_of_any_other_thermostat_holds_no_water(
    rig: Rig, kind: Any, mode: Any
) -> None:
    rig.outdoor = 0.0
    await _idle_head(rig, {"thermostat_type": kind, "auto_regulation_mode": mode})
    assert rig.gateway.setpoints()[-1] == FLOOR_TARGET + 5.0
