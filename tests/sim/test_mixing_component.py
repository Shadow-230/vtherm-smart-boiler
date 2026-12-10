"""I28.6: the mixing circuit in Home Assistant, as the plugin and J4 see it — the entities each
drive makes (and none without the circuit), their units and limits, writes through the number
services, the faults through the scenario services, what is kept through a restart, and a
configuration whose values contradict each other refused."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import async_fire_time_changed

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")
START = datetime(2026, 1, 12, 8, tzinfo=UTC)
MIXED = "sensor.boiler_sim_mixed_water"
RETURN = "sensor.boiler_sim_mixing_return"
POSITION = "sensor.boiler_sim_mixing_valve_position"
VALVE = "number.boiler_sim_mixing_valve"
TARGET = "number.boiler_sim_mixing_target"
MEMORY = "boiler_sim.memory"
SHARED = {"zones": "shared_loop", "outdoor": 0.0, "topology": "with_thermostat"}


@pytest.fixture
def hass_config_dir(tmp_path: Path) -> str:
    """A fresh, empty configuration directory per test, under its ``tmp_path``."""
    config = tmp_path / "config"
    config.mkdir()
    return str(config)


async def setup(hass: HomeAssistant, freezer: Any, **conf: Any) -> bool:
    freezer.move_to(START)
    done = await async_setup_component(hass, "boiler_sim", {"boiler_sim": SHARED | conf})
    await hass.async_block_till_done()
    return done


async def advance(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    for _ in range(int(seconds // 10)):
        freezer.tick(10)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


async def write(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )
    await hass.async_block_till_done()


async def scenario(hass: HomeAssistant, service: str, **data: Any) -> None:
    await hass.services.async_call("boiler_sim", service, data, blocking=True)
    await hass.async_block_till_done()


def number(hass: HomeAssistant, entity_id: str) -> float:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return float(state.state)


async def test_drive_a_makes_the_target_and_the_sensors(hass: HomeAssistant, freezer: Any) -> None:
    """Drive A: the controller's target in °C within its limits, the mixed water, the circuit's
    return and the valve's position — no writable position. A target written brings the mixed
    water to it."""
    assert await setup(hass, freezer, mixing={"zones": ["zone_living"], "drive": "target"})
    for entity_id, unit in ((MIXED, "°C"), (RETURN, "°C"), (POSITION, "%"), (TARGET, "°C")):
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.attributes["unit_of_measurement"] == unit, entity_id
    assert hass.states.get(VALVE) is None
    target = hass.states.get(TARGET)
    assert target is not None
    assert (target.attributes["min"], target.attributes["max"], target.attributes["step"]) == (
        20.0,
        55.0,
        0.5,
    )
    assert float(target.state) == 30.0
    mixed = hass.states.get(MIXED)
    assert mixed is not None
    assert mixed.attributes["device_class"] == "temperature"
    assert mixed.attributes["drive"] == "target"
    assert mixed.attributes["zones"] == ["zone_living"]
    await write(hass, TARGET, 34.0)
    await advance(hass, freezer, 1800)
    assert number(hass, MIXED) == pytest.approx(34.0, abs=0.5)
    assert number(hass, RETURN) < number(hass, MIXED)
    assert 0.0 < number(hass, POSITION) < 100.0
    shown = hass.states.get(TARGET)
    assert shown is not None
    assert shown.attributes["target_in_force"] == 34.0
    assert shown.attributes["writes"] == 1


async def test_drive_b_makes_the_position_and_the_valve_takes_its_time(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Drive B: the valve's position, 0–100 %, written; the valve's own position follows at its
    speed — half a 120-s stroke after 60 s; no controller's target."""
    assert await setup(hass, freezer, mixing={"zones": ["zone_living"], "drive": "position"})
    assert hass.states.get(TARGET) is None
    valve = hass.states.get(VALVE)
    assert valve is not None
    assert valve.attributes["unit_of_measurement"] == "%"
    assert (valve.attributes["min"], valve.attributes["max"]) == (0.0, 100.0)
    await write(hass, VALVE, 100.0)
    assert number(hass, VALVE) == 100.0
    await advance(hass, freezer, 60)
    assert number(hass, POSITION) == pytest.approx(50.0, abs=1.0)
    await advance(hass, freezer, 120)
    assert number(hass, POSITION) == 100.0


async def test_the_faults_through_the_scenario_services(hass: HomeAssistant, freezer: Any) -> None:
    """The mixed water's sensor lost and back; the valve stuck; the controller's target ignored,
    shown as written or read back; each refused where the circuit is driven otherwise."""
    assert await setup(hass, freezer, mixing={"zones": ["zone_living"]})
    await scenario(hass, "fail_signal", signal="mixed_water")
    assert hass.states.get(MIXED).state == "unavailable"  # type: ignore[union-attr]
    assert hass.states.get(RETURN).state != "unavailable"  # type: ignore[union-attr]
    await scenario(hass, "fail_signal", signal="mixed_water", failed=False)
    assert hass.states.get(MIXED).state != "unavailable"  # type: ignore[union-attr]

    await scenario(hass, "stick_mixing_valve")
    await write(hass, TARGET, 50.0)
    await advance(hass, freezer, 300)
    assert number(hass, POSITION) == 0.0
    assert hass.states.get(TARGET).attributes["stuck"] is True  # type: ignore[union-attr]
    await scenario(hass, "stick_mixing_valve", stuck=False)
    await advance(hass, freezer, 30)
    assert number(hass, POSITION) > 0.0

    await scenario(hass, "ignore_mixing_target")
    await write(hass, TARGET, 25.0)
    shown = hass.states.get(TARGET)
    assert shown is not None
    assert float(shown.state) == 25.0  # as written
    assert shown.attributes["target_in_force"] == 50.0
    assert shown.attributes["target_ignored"] is True
    await scenario(hass, "ignore_mixing_target", read_back=True)
    assert number(hass, TARGET) == 50.0  # the write undone
    await scenario(hass, "ignore_mixing_target", enabled=False)
    assert number(hass, TARGET) == 25.0
    assert hass.states.get(TARGET).attributes["target_in_force"] == 50.0  # type: ignore[union-attr]


async def test_a_failed_valve_entity_takes_no_write(hass: HomeAssistant, freezer: Any) -> None:
    """The valve's writable position unavailable: Home Assistant passes it no write, and the valve
    stays at its command; back, it takes the next."""
    assert await setup(hass, freezer, mixing={"zones": ["zone_living"], "drive": "position"})
    await scenario(hass, "fail_signal", signal="mixing_valve")
    assert hass.states.get(VALVE).state == "unavailable"  # type: ignore[union-attr]
    await write(hass, VALVE, 80.0)
    circuit = hass.data["boiler_sim"].sim.mixing
    assert circuit.valve.command == 0.0
    assert hass.data["boiler_sim"].sim.mixing_writes == []
    await scenario(hass, "fail_signal", signal="mixing_valve", failed=False)
    await write(hass, VALVE, 80.0)
    assert circuit.valve.command == 80.0


async def test_the_mixing_services_are_refused_where_they_do_not_apply(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer, mixing={"zones": ["zone_living"], "drive": "position"})
    with pytest.raises(ServiceValidationError, match="not driven by a target"):
        await scenario(hass, "ignore_mixing_target")


async def test_without_the_circuit_nothing_of_it_is_made(hass: HomeAssistant, freezer: Any) -> None:
    """The default installation: none of the circuit's entities, nothing kept for it, and its
    services refused, as the tank's are without a tank."""
    assert await setup(hass, freezer)
    for entity_id in (MIXED, RETURN, POSITION, VALVE, TARGET):
        assert hass.states.get(entity_id) is None, entity_id
    assert hass.data["boiler_sim"].sim.mixing is None
    for service in ("stick_mixing_valve", "ignore_mixing_target"):
        with pytest.raises(ServiceValidationError, match="no mixing circuit"):
            await scenario(hass, service)


@pytest.mark.parametrize(
    "mixing",
    [
        {"zones": ["zone_ground"]},  # not in the shared loop's layout
        {"zones": ["zone_living", "zone_living"]},
        {"zones": ["zone_living"], "target": 60.0},  # above its highest
        {"zones": ["zone_living"], "target_min": 40.0, "target_max": 35.0, "target": 38.0},
        {"zones": []},
        {"zones": ["zone_living"], "drive": "three_point"},
        {"zones": ["zone_living"], "flow_kw_per_k": 2.0},  # above the boiler pump's
        {"zones": ["zone_living"], "position": 120.0},
    ],
)
async def test_a_configuration_that_contradicts_itself_is_not_set_up(
    hass: HomeAssistant, freezer: Any, mixing: dict[str, Any]
) -> None:
    assert not await setup(hass, freezer, mixing=mixing)
    assert hass.states.get(MIXED) is None


async def test_the_target_is_kept_through_a_restart(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """A write is stored at once — a crash right after it finds it —, and a start finds the
    controller's target as the device kept it."""
    hass_storage[MEMORY] = {
        "version": 1,
        "key": MEMORY,
        "data": {"tank": None, "counters": {}, "mixing": {"command": 40.0, "target": 37.0}},
    }
    assert await setup(hass, freezer, mixing={"zones": ["zone_living"]})
    assert number(hass, TARGET) == 37.0
    assert number(hass, POSITION) == 40.0
    await write(hass, TARGET, 32.0)
    assert hass_storage[MEMORY]["data"]["mixing"]["target"] == 32.0


async def test_the_position_is_kept_through_a_restart(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    assert await setup(hass, freezer, mixing={"zones": ["zone_living"], "drive": "position"})
    await write(hass, VALVE, 45.0)
    assert hass_storage[MEMORY]["data"]["mixing"] == {"command": 45.0}
