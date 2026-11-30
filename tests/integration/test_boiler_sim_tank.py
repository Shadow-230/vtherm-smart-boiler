"""The test-only simulator's hot-water tank and the boiler's ignition counts in Home Assistant (J4's
"heat now" and counters scenarios, ``devenv/j4/tank.py``): the writable setpoint and what the
gateway stub shows of the tank (IDs 26 and 56, hot water enabled), the setpoint stored at each
write so that it comes back through a restart and a crash — as a gateway keeps its ``SW=`` —, the
scenario services, and the counts of IDs 113 and 114 on the stub, whose true 0 the plugin reads
as 0 (#301). Without a tank nothing of it is made."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .test_boiler_sim import advance, scenario, setup_sim, value

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TANK = {"tank": {"setpoint": 50, "difference": 5, "temperature": 48}}
NUMBER = "number.boiler_sim_dhw_setpoint"
HYSTERESIS = "sensor.boiler_sim_dhw_hysteresis"
TEMPERATURE = "sensor.otgw_sim_boiler_dhw_temp"
CONFIRMED = "sensor.otgw_sim_boiler_dhw_setpoint"
ENABLED = "binary_sensor.otgw_sim_boiler_master_dhw_enabled"
ACTIVE = "binary_sensor.boiler_sim_dhw_active"
FAILED = "sensor.otgw_sim_boiler_unsuccessful_burner_starts"
LOSSES = "sensor.otgw_sim_boiler_flame_signal_too_low"
COUNTS = "sensor.boiler_sim_persistent_writes"
MEMORY = "boiler_sim.memory"


async def write(hass: HomeAssistant, setpoint: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": NUMBER, "value": setpoint}, blocking=True
    )
    await hass.async_block_till_done()


async def test_the_tank_as_the_plugin_reads_and_writes_it(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """The user's setpoint entity, with the boiler's bounds; the switch-on difference as EMS-ESP
    shows it; the tank's temperature and the confirmed setpoint on the gateway's boiler device,
    with hot water enabled. A raise starts a charge at once and is confirmed; each write is
    stored at once and counted."""
    await setup_sim(hass, freezer, **TANK)
    shown = hass.states.get(NUMBER)
    assert shown is not None
    assert (shown.attributes["min"], shown.attributes["max"], shown.attributes["step"]) == (
        40.0,
        65.0,
        1.0,
    )
    assert float(shown.state) == 50.0
    assert float(value(hass, HYSTERESIS)) == -5.0
    assert hass.states.get(HYSTERESIS).attributes["unit_of_measurement"] == "K"
    assert float(value(hass, TEMPERATURE)) == 48.0
    assert float(value(hass, CONFIRMED)) == 50.0
    assert value(hass, ENABLED) == "on"
    assert value(hass, ACTIVE) == "off"
    await write(hass, 56.0)
    assert float(value(hass, NUMBER)) == 56.0
    assert float(value(hass, CONFIRMED)) == 56.0
    assert value(hass, ACTIVE) == "on"  # the boiler follows its setpoint at once
    stored = hass_storage[MEMORY]["data"]
    assert stored["tank"]["setpoint"] == 56.0  # at once, not at the next stop
    assert stored["tank"]["write_count"] == 1
    attributes = hass.states.get(COUNTS).attributes
    assert attributes["dhw_setpoint_writes"] == 1
    assert [v for _t, v in attributes["dhw_setpoint_log"]] == [56.0]
    assert attributes["dhw_setpoint_restored"] is None
    await write(hass, 50.0)
    await advance(hass, freezer, 600)
    assert value(hass, ACTIVE) == "off"  # charged up to the original setpoint
    assert 50.0 <= float(value(hass, TEMPERATURE)) < 51.0


async def test_the_setpoint_comes_back_as_the_gateway_kept_it(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """A start after a crash right after a raise: the gateway kept the raise, so the setpoint
    entity shows it, and the boiler charges to it; the writes counted before still count."""
    hass_storage[MEMORY] = {
        "version": 1,
        "key": MEMORY,
        "data": {
            "tank": {"setpoint": 56.0, "write_count": 7, "writes": [[1.0, 56.0]]},
            "counters": {"failed_ignitions": 4, "flame_losses": 2},
        },
    }
    await setup_sim(hass, freezer, **TANK)
    assert float(value(hass, NUMBER)) == 56.0
    assert float(value(hass, CONFIRMED)) == 56.0
    assert value(hass, ACTIVE) == "on"
    attributes = hass.states.get(COUNTS).attributes
    assert attributes["dhw_setpoint_restored"] == 56.0
    assert attributes["dhw_setpoint_writes"] == 7
    assert (value(hass, FAILED), value(hass, LOSSES)) == ("4", "2")


async def test_the_scenario_services_of_the_tank(hass: HomeAssistant, freezer: Any) -> None:
    """A draw cools the tank into a charge; the tank set at once; a held charge; the confirmed
    setpoint frozen after one write: the raise confirmed, the return not."""
    await setup_sim(hass, freezer, **TANK)
    await scenario(hass, "draw_hot_water", minutes=4)
    await advance(hass, freezer, 120)
    assert value(hass, ACTIVE) == "on"
    await advance(hass, freezer, 600)  # the draw over, the tank charged
    assert value(hass, ACTIVE) == "off"
    await scenario(hass, "set_tank", temperature=47.0, setpoint=50.0, difference=5.0)
    await advance(hass, freezer, 60)  # 47 °C: above the start point, 45 °C
    assert value(hass, ACTIVE) == "off"
    assert float(value(hass, TEMPERATURE)) == 47.0
    await scenario(hass, "hold_dhw_charge")
    await write(hass, 56.0)
    await advance(hass, freezer, 60)
    assert value(hass, ACTIVE) == "off"
    await scenario(hass, "hold_dhw_charge", held=False)
    await advance(hass, freezer, 10)
    assert value(hass, ACTIVE) == "on"
    await write(hass, 50.0)
    await scenario(hass, "freeze_dhw_setpoint", after_writes=1)
    await write(hass, 56.0)
    await write(hass, 50.0)
    assert float(value(hass, NUMBER)) == 50.0
    assert float(value(hass, CONFIRMED)) == 56.0  # the return not confirmed
    await scenario(hass, "freeze_dhw_setpoint", frozen=False)
    assert float(value(hass, CONFIRMED)) == 50.0


async def test_without_a_tank_nothing_of_one_is_made(hass: HomeAssistant, freezer: Any) -> None:
    await setup_sim(hass, freezer)
    for entity in (NUMBER, HYSTERESIS, TEMPERATURE, CONFIRMED, ENABLED):
        assert hass.states.get(entity) is None, entity
    assert "dhw_setpoint_writes" not in hass.states.get(COUNTS).attributes
    for service, data in (
        ("draw_hot_water", {"minutes": 1}),
        ("set_tank", {"temperature": 40}),
        ("hold_dhw_charge", {}),
        ("freeze_dhw_setpoint", {}),
    ):
        with pytest.raises(ServiceValidationError, match="no hot-water tank"):
            await scenario(hass, service, **data)


async def test_the_ignition_counts_on_the_gateway(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """IDs 113 and 114 on the gateway's boiler device: a true 0 shown as 0, which the plugin
    reads as 0 from the gateway too (#301); each failed start or flame loss raises its count,
    stored at once; a reset at the boiler sets both to 0; the gateway's own reset shows 0 until
    its poll, then the count again."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal
    from custom_components.vtherm_smart_boiler.transport.entities import (
        gateway_signals,
        reading_from_state,
    )

    await setup_sim(hass, freezer)
    assert (value(hass, FAILED), value(hass, LOSSES)) == ("0", "0")
    mapping = {Signal.FAILED_IGNITIONS: FAILED, Signal.FLAME_LOSSES: LOSSES}
    assert gateway_signals(hass, mapping) == frozenset(mapping)
    for signal, entity in mapping.items():
        assert reading_from_state(signal, hass.states.get(entity), from_gateway=True).value == 0.0
    await scenario(hass, "ignition_faults", failed_starts=2, flame_losses=1)
    assert (value(hass, FAILED), value(hass, LOSSES)) == ("2", "1")
    assert hass_storage[MEMORY]["data"]["counters"] == {"failed_ignitions": 2, "flame_losses": 1}
    await scenario(hass, "reset_ignition_counters")
    assert (value(hass, FAILED), value(hass, LOSSES)) == ("0", "0")
    await scenario(hass, "ignition_faults", failed_starts=3)
    await scenario(hass, "reset_gateway")
    assert value(hass, FAILED) == "unavailable"
    await advance(hass, freezer, 20)
    assert value(hass, FAILED) == "0"
    await advance(hass, freezer, 70)
    assert value(hass, FAILED) == "3"
