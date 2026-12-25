"""The writable flow setpoint (its write type set in the configuration, or by one of the plugin's
device files — T9), zone targets, with a hot-water tank its writable setpoint and, with a mixing
circuit (I28.6), its valve's writable position (drive B) or its controller's writable target
(drive A); with ``second_circuit`` (L74) the setpoint of the circuit the boiler mixes itself."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DOMAIN, SimHub
from .circuits import SECOND_MAX, SECOND_MIN, SecondKind
from .entity import MixingEntity, SecondEntity, SimEntity
from .mixing import MixingCircuit, MixingDrive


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
    mixing = hub.sim.mixing
    if mixing is not None:
        drive = mixing.drive
        entities.append(MixingPosition(hub) if drive is MixingDrive.POSITION else MixingTarget(hub))
    if hub.sim.config.second_circuit:
        entities.append(SecondSetpoint(hub))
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


def _circuit(hub: SimHub) -> MixingCircuit:
    circuit = hub.sim.mixing
    assert circuit is not None
    return circuit


class SecondSetpoint(SecondEntity, NumberEntity):
    """The setpoint of the circuit the boiler, or its mixer module, mixes itself (L74), unknown
    before the first write. The boiler's shows what was written (ESPHome; what it holds is the
    read-back sensor's); a module's shows what the module holds, its own report (EMS-ESP)."""

    platform_domain = "number"
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = SECOND_MIN
    _attr_native_max_value = SECOND_MAX
    _attr_native_step = 0.5
    _attr_mode = NumberMode.BOX

    def __init__(self, hub: SimHub) -> None:
        super().__init__(hub, "second_setpoint", "second circuit setpoint")

    @property
    def native_value(self) -> float | None:
        second = self.second
        if second.written is None or second.device is SecondKind.BOILER:
            return second.written
        return second.held

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        writes = [w for w in self.hub.sim.second_writes if w[1] == "setpoint"]
        return {"writes": len(writes)}

    async def async_set_native_value(self, value: float) -> None:
        self.hub.sim.second_setpoint_write(self.hub.now(), value)
        self.hub.refresh()


class MixingPosition(MixingEntity, NumberEntity):
    """Drive B (I28.6): the mixing valve's position, 0–100 % (0 all the circuit's return, 100 all
    the boiler's flow), as the plugin writes it. It shows the command; the valve reaches it at its
    own speed — where it is now: ``position`` here, and the valve's position sensor. The actuator
    keeps its command through a restart (``boiler_sim.memory``)."""

    platform_domain = "number"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_native_min_value = 0.0
    _attr_native_max_value = 100.0
    _attr_native_step = 1.0
    _attr_mode = NumberMode.BOX

    def __init__(self, hub: SimHub) -> None:
        super().__init__(hub, "mixing_valve", "mixing valve")

    @property
    def native_value(self) -> float:
        return round(_circuit(self.hub).valve.command, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        valve = _circuit(self.hub).valve
        writes = [w for w in self.hub.sim.mixing_writes if w[1] == "position"]
        return {
            "position": round(valve.position, 1),
            "stuck": valve.stuck,
            "full_stroke_s": valve.full_stroke_s,
            "writes": len(writes),
        }

    async def async_set_native_value(self, value: float) -> None:
        self.hub.sim.mixing_position_write(self.hub.now(), value)
        self.hub.refresh()
        await self.hub.async_remember()


class MixingTarget(MixingEntity, NumberEntity):
    """Drive A (I28.6): the target of the built-in controller that moves the mixing valve, °C,
    within the controller's own limits. It shows what was written; while the controller ignores
    its target (``ignore_mixing_target``) with ``read_back``, the target the controller keeps.
    The controller keeps its target through a restart (``boiler_sim.memory``)."""

    platform_domain = "number"
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_step = 0.5
    _attr_mode = NumberMode.BOX

    def __init__(self, hub: SimHub) -> None:
        super().__init__(hub, "mixing_target", "mixing target")
        controller = _circuit(hub).controller
        assert controller is not None
        self._attr_native_min_value = controller.target_min
        self._attr_native_max_value = controller.target_max
        self._written = controller.target

    @property
    def native_value(self) -> float:
        controller = _circuit(self.hub).controller
        assert controller is not None
        return controller.target if self.hub.sim.mixing_read_back else self._written

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        circuit = _circuit(self.hub)
        controller = circuit.controller
        assert controller is not None
        writes = [w for w in self.hub.sim.mixing_writes if w[1] == "target"]
        return {
            "target_in_force": controller.target,
            "target_ignored": controller.ignored,
            "read_back": self.hub.sim.mixing_read_back,
            "valve_command": round(circuit.valve.command, 1),
            "position": round(circuit.valve.position, 1),
            "stuck": circuit.valve.stuck,
            "writes": len(writes),
        }

    async def async_set_native_value(self, value: float) -> None:
        self._written = value
        self.hub.sim.mixing_target_write(self.hub.now(), value)
        self.hub.refresh()
        await self.hub.async_remember()
