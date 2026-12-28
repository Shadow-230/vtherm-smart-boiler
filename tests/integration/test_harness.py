"""The integration-test harness itself: fakes and replay behave as Home Assistant states."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from custom_components.boiler_sim.profiles import BOILERS, HOUSES, radiator_zones
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.units import signal_value
from sim.simulator import Scenario, daily_cycle, simulate

from .harness import (
    VT_PLATFORM,
    WEATHER_ENTITY,
    FakeBoiler,
    FakeForecasts,
    FakeZones,
    apply_event,
    replay_events,
)


async def test_fake_boiler_states_carry_units(hass: HomeAssistant, boiler: FakeBoiler) -> None:
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 47.5, Signal.PRESSURE: None})
    flame = hass.states.get(boiler.entity(Signal.FLAME))
    flow = hass.states.get(boiler.entity(Signal.FLOW))
    assert flame is not None
    assert flame.state == "on"
    assert flow is not None
    assert signal_value(Signal.FLOW, flow.state, flow.attributes["unit_of_measurement"]) == 47.5
    pressure = hass.states.get(boiler.entity(Signal.PRESSURE))
    assert pressure is not None
    assert pressure.state == "unavailable"
    assert boiler.mapping()["flame"] == "binary_sensor.fake_boiler_flame"


async def test_fake_zones_are_registered_as_vt(hass: HomeAssistant, zones: FakeZones) -> None:
    entity_id = zones.add("living", hvac_action="heating", valve_open_percent=40)
    entry = er.async_get(hass).async_get(entity_id)
    assert entry is not None
    assert entry.platform == VT_PLATFORM
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.attributes["hvac_action"] == "heating"
    assert state.attributes["valve_open_percent"] == pytest.approx(40)


async def test_a_zone_has_no_valve_or_relay_unless_a_test_gives_one(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """W62: a zone added plainly has no type and no devices in its ``entry_infos``, as before —
    a type changes other logic — and only ``give_valves`` / ``give_relays`` say them, with the
    entities' states."""
    zones.add("living", hvac_action="heating")
    plain = zones.thermostats["living"].entry_infos
    assert "thermostat_type" not in plain
    assert "underlying_entity_ids" not in plain
    valves = zones.give_valves("living", [17, "unavailable", None], maximum=200)
    infos = zones.thermostats["living"].entry_infos
    assert infos["thermostat_type"] == "thermostat_over_valve"
    assert infos["underlying_entity_ids"] == valves
    first = hass.states.get(valves[0])
    assert first is not None
    assert (first.state, first.attributes["max"]) == ("17", 200)
    second = hass.states.get(valves[1])
    assert second is not None
    assert second.state == "unavailable"
    assert hass.states.get(valves[2]) is None  # no state at all
    zones.set_valve("living", 40, 2)
    assert hass.states.get(valves[2]).state == "40"  # type: ignore[union-attr]
    regulated = zones.give_valves("living", 5, kind="over_climate_valve", maximum=None)
    infos = zones.thermostats["living"].entry_infos
    assert infos["thermostat_type"] == "thermostat_over_climate"
    assert infos["auto_regulation_mode"] == "auto_regulation_valve"
    assert infos["opening_degree_entity_ids"] == regulated
    shown = hass.states.get(regulated[0])
    assert shown is not None
    assert "max" not in shown.attributes
    relays = zones.give_relays("living", ["off", None], inverted=True, device_active=False)
    infos = zones.thermostats["living"].entry_infos
    assert infos["thermostat_type"] == "thermostat_over_switch"
    assert infos["inverse_switch_command"] is True
    assert infos["underlying_entity_ids"] == relays
    assert hass.states.get(relays[0]).state == "off"  # type: ignore[union-attr]
    assert hass.states.get(relays[1]) is None
    thermostat = zones.thermostats["living"]
    assert thermostat.members["is_device_active"] is False
    zones.say_device_active("living", True)
    assert zones.thermostats["living"].members["is_device_active"] is True
    zones.say_device_active("living", None)
    assert "is_device_active" not in zones.thermostats["living"].members
    with pytest.raises(ValueError, match="nothing"):
        zones.give_valves("living", 1, kind="nothing")


async def test_fake_forecasts_answer_and_record(
    hass: HomeAssistant, forecasts: FakeForecasts
) -> None:
    response = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": WEATHER_ENTITY, "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    assert response is not None
    assert len(response[WEATHER_ENTITY]["forecast"]) == 48
    assert forecasts.calls == [{"entity_id": WEATHER_ENTITY, "type": "hourly"}]


async def test_replay_of_a_simulated_hour(hass: HomeAssistant, freezer, boiler: FakeBoiler) -> None:
    start = datetime(2026, 1, 10, tzinfo=UTC).timestamp()
    scenario = Scenario(
        BOILERS["condensing_large"],
        HOUSES["average"],
        radiator_zones(),
        daily_cycle([5.0]),
        days=1 / 24,
        start=start,
    )
    history = simulate(scenario).history
    zones = FakeZones(hass)
    for zone_id in history.zones:
        zones.add(zone_id)
    last = start
    for t, changes in replay_events(history, zones):
        freezer.move_to(datetime.fromtimestamp(t, UTC))
        apply_event(boiler, zones, changes)
        async_fire_time_changed(hass)
        last = t
    await hass.async_block_till_done()
    flow = hass.states.get(boiler.entity(Signal.FLOW))
    assert flow is not None
    assert float(flow.state) == history.signal(Signal.FLOW).value_at(last)
    zone_state = hass.states.get(zones.entities["zone_living"])
    assert zone_state is not None
    expected = history.zones["zone_living"].temperature.value_at(last)
    assert zone_state.attributes["current_temperature"] == expected
