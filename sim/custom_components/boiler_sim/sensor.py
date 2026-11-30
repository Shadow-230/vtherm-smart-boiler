"""Boiler signals, room temperatures and valve openings, command counters and, with a hot-water
tank, the boiler's own switch-on difference."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfPressure, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DOMAIN, SimHub
from .entity import SimEntity
from .simulation import Simulation

_TEMPERATURE = (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS)

BOILER_SENSORS: dict[str, tuple[str, Any, Callable[[Simulation], float]]] = {
    "flow": ("flow", _TEMPERATURE, lambda s: round(s.last.flow, 1)),
    "return": ("return", _TEMPERATURE, lambda s: round(s.last.return_, 1)),
    "ch_setpoint": ("control setpoint", _TEMPERATURE, lambda s: round(s.last.setpoint, 1)),
    "outdoor": ("outdoor", _TEMPERATURE, lambda s: round(s.outdoor, 1)),
    "modulation": ("modulation", (None, PERCENTAGE), lambda s: round(s.last.modulation)),
    "pressure": (
        "pressure",
        (SensorDeviceClass.PRESSURE, UnitOfPressure.BAR),
        lambda s: round(s.last.pressure, 2),
    ),
}


async def async_setup_platform(
    hass: HomeAssistant,
    config: dict[str, Any],
    async_add_entities: AddEntitiesCallback,
    discovery_info: dict[str, Any] | None = None,
) -> None:
    if discovery_info is None:
        return
    hub: SimHub = hass.data[DOMAIN]
    entities: list[SensorEntity] = [
        BoilerSensor(hub, key, name, kind, value)
        for key, (name, kind, value) in BOILER_SENSORS.items()
    ]
    for zone in hub.sim.zones:
        entities += [RoomSensor(hub, zone.zone_id), OpeningSensor(hub, zone.zone_id)]
    entities.append(CounterSensor(hub))
    if hub.sim.tank is not None:
        entities.append(DhwHysteresis(hub))
    async_add_entities(entities)


class BoilerSensor(SimEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        hub: SimHub,
        key: str,
        name: str,
        kind: tuple[SensorDeviceClass | None, str],
        value: Callable[[Simulation], float],
    ) -> None:
        super().__init__(hub, key, name)
        self._attr_device_class, self._attr_native_unit_of_measurement = kind
        self._value = value

    @property
    def native_value(self) -> float:
        return self._value(self.hub.sim)


class RoomSensor(SimEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, hub: SimHub, zone: str) -> None:
        super().__init__(hub, f"{zone}_temperature", f"{zone} temperature")
        self.zone = zone

    @property
    def native_value(self) -> float:
        return round(self.hub.sim.room_shown(self.zone), 2)


class OpeningSensor(SimEntity, SensorEntity):
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, hub: SimHub, zone: str) -> None:
        super().__init__(hub, f"{zone}_opening", f"{zone} valve opening")
        self.zone = zone

    @property
    def native_value(self) -> int:
        return round(self.hub.sim.opening(self.zone) * 100)


class CounterSensor(SimEntity, SensorEntity):
    """Commands the boiler received: writes of type persistent wear its memory (its state);
    heating on/off writes, DHW-enable writes and each path's commands are counted apart (P-113)."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, hub: SimHub) -> None:
        super().__init__(hub, "persistent_writes", "persistent writes")

    @property
    def native_value(self) -> int:
        return self.hub.sim.commands.persistent_writes

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        sim = self.hub.sim
        commands = sim.commands
        return {
            "gateway_commands": len(commands.gateway),
            "entity_commands": len(commands.entity),
            "relay_commands": 0 if sim.relay is None else len(sim.relay.commands),
            "ch_writes": commands.ch_writes,
            "dhw_enable_writes": commands.dhw_enable_writes,
            "override_active": sim.plant.override_active(self.hub.now()),
            **self._tank(),
        }

    def _tank(self) -> dict[str, Any]:
        """With a tank: its setpoint's writes — counted and logged through a restart too — the
        setpoint the component started again from, and the tank's own state, for J4's checks."""
        tank = self.hub.sim.tank
        if tank is None:
            return {}
        return {
            "dhw_setpoint_writes": tank.write_count,
            "dhw_setpoint_log": [[round(t, 1), v] for t, v in tank.writes],
            "dhw_setpoint_restored": tank.restored,
            "dhw_setpoint": tank.setpoint,
            "dhw_temperature": round(tank.temperature, 2),
            "dhw_charging": tank.charging,
            "dhw_charge_held": tank.held,
            "dhw_setpoint_frozen": tank.frozen_at is not None,
        }


class DhwHysteresis(SimEntity, SensorEntity):
    """The boiler's own switch-on difference for the tank, as EMS-ESP shows its "hysteresis on":
    negative, in kelvin."""

    _attr_native_unit_of_measurement = "K"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, hub: SimHub) -> None:
        super().__init__(hub, "dhw_hysteresis", "hot-water hysteresis on")

    @property
    def native_value(self) -> float | None:
        tank = self.hub.sim.tank
        return None if tank is None else -tank.difference_k
