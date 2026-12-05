"""The writable flow setpoint (its write type set in the configuration, or by one of the plugin's
device files — T9), zone targets and, with a hot-water tank, its writable setpoint."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DOMAIN, SimHub
from .entity import SimEntity


async def async_setup_platform(
    hass: HomeAssistant,
    config: dict[str, Any],
    async_add_entities: AddEntitiesCallback,
    discovery_info: dict[str, Any] | None = None,
) -> None:
    if discovery_info is None:
        return
    hub: SimHub = hass.data[DOMAIN]
    entities: list[NumberEntity] = [FlowSetpoint(hub)]
    entities += [ZoneTarget(hub, zone.zone_id) for zone in hub.sim.zones]
    if hub.sim.tank is not None:
        entities.append(DhwSetpoint(hub))
    async_add_entities(entities)


class FlowSetpoint(SimEntity, NumberEntity):
    """What a controller writes; the boiler's own setpoint is the control setpoint sensor. Its
    device restarting, it is out of reach, and comes back with what it was given lost: at its
    initial value where the configuration gives one, else unknown."""

    platform_domain = "number"
    _on_device = True
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = 0.0
    _attr_native_max_value = 90.0
    _attr_native_step = 0.5
    _attr_mode = NumberMode.BOX

    def __init__(self, hub: SimHub) -> None:
        super().__init__(hub, "flow_setpoint", "flow setpoint")
        self._written: float | None = hub.sim.config.initial_setpoint
        self._restarts = hub.sim.device_restarts

    @property
    def native_value(self) -> float | None:
        if self.hub.sim.device_restarts != self._restarts:
            self._restarts = self.hub.sim.device_restarts
            self._written = self.hub.sim.config.initial_setpoint  # what it was given, lost
        return self._written

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        config = self.hub.sim.config
        shown: dict[str, Any] = {"write_type": config.write_type.value}
        device = config.device
        if device is not None:  # T9: what the device file says, for J4's checks
            shown |= {
                "device": device.device,
                "expires_after_s": device.expires_after_s,
                "off_setpoint": device.off_setpoint,
                "initial_setpoint": config.initial_setpoint,
            }
        return shown

    async def async_set_native_value(self, value: float) -> None:
        self._written = value
        self.hub.sim.entity_setpoint(self.hub.now(), value)
        self.hub.refresh()


class ZoneTarget(SimEntity, NumberEntity):
    """The target of a zone's thermostatic heads (when VT does not drive its valve)."""

    platform_domain = "number"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = 5.0
    _attr_native_max_value = 30.0
    _attr_native_step = 0.5
    _attr_mode = NumberMode.BOX

    def __init__(self, hub: SimHub, zone: str) -> None:
        super().__init__(hub, f"{zone}_target", f"{zone} target")
        self.zone = zone

    @property
    def native_value(self) -> float:
        index = [z.zone_id for z in self.hub.sim.zones].index(self.zone)
        return self.hub.sim.plant.targets[index]

    async def async_set_native_value(self, value: float) -> None:
        self.hub.sim.set_zone_target(self.zone, value)
        self.hub.refresh()


class DhwSetpoint(SimEntity, NumberEntity):
    """The tank's setpoint as the user's own entity writes it — through the gateway, which keeps
    what it was sent (an OTGW's ``SW=`` in its EEPROM): the boiler takes a write at once, and the
    value is stored at once, so it comes back through a restart and a crash alike. What the
    boiler confirms is the gateway's "Hot water setpoint" (ID 56)."""

    platform_domain = "number"
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.BOX

    def __init__(self, hub: SimHub) -> None:
        super().__init__(hub, "dhw_setpoint", "hot-water setpoint")
        tank = hub.sim.tank
        assert tank is not None
        self._attr_native_min_value = tank.setup.setpoint_min
        self._attr_native_max_value = tank.setup.setpoint_max
        self._attr_native_step = tank.setup.setpoint_step

    @property
    def native_value(self) -> float | None:
        tank = self.hub.sim.tank
        return None if tank is None else tank.setpoint

    async def async_set_native_value(self, value: float) -> None:
        self.hub.sim.dhw_setpoint_write(self.hub.now(), value)
        self.hub.refresh()
        await self.hub.async_remember()
