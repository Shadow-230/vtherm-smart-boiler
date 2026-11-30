"""The boiler device's "Control setpoint 1" — the gateway's read-back: its acknowledgement of a
command at once, then what the boiler gets — and the thermostat device's "Room setpoint 1" and
"Room temperature 1" of a wall thermostat that sends them, the boiler's water pressure, with
its 0.0 after a gateway reset (TB-38), the boiler's ignition counts (IDs 113 and 114, with the
same 0 after a reset), and, with a hot-water tank, its temperature (ID 26) and the setpoint the
boiler confirms (ID 56), by the real integration's keys."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfPressure, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Gateway, Hub, SimGatewayEntry
from .entity import StubEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SimGatewayEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    gateway_id = str(entry.data["id"])
    # Device, key, name, what it reads, and the scenario signal that fails it.
    readings = (
        ("boiler", "control_setpoint", "Control setpoint 1", read_back, None),
        ("thermostat", "room_setpoint", "Room setpoint 1", room_setpoint, "thermostat_setpoint"),
        ("thermostat", "room_temperature", "Room temperature 1", room_temperature, None),
    )
    async_add_entities(
        Temperature(hub, gateway_id, device, key, name, value, failable)
        for device, key, name, value, failable in readings
    )
    async_add_entities([Pressure(hub, gateway_id)])
    # The boiler's own counts, by the OTGW firmware's names for IDs 113 and 114.
    async_add_entities(
        Counter(hub, gateway_id, key, name, counter)
        for key, name, counter in (
            ("unsuccessful_burner_starts", "Unsuccessful burner starts", "failed_ignitions"),
            ("flame_signal_too_low", "Flame signal too low", "flame_losses"),
        )
    )
    if hub.sim.has_tank():
        # pyotgw 2.2.3's keys, on the boiler device as the real integration has them.
        tank = (
            ("boiler", "dhw_temp", "Hot water 1 temperature", dhw_temperature, None),
            ("boiler", "dhw_setpoint", "Hot water setpoint", dhw_setpoint, None),
        )
        async_add_entities(
            Temperature(hub, gateway_id, device, key, name, value, failable)
            for device, key, name, value, failable in tank
        )


def read_back(sim: Gateway) -> float | None:
    return sim.gateway_read_back()


def room_setpoint(sim: Gateway) -> float | None:
    return sim.wall_setpoint()


def room_temperature(sim: Gateway) -> float | None:
    return sim.wall_room()


def dhw_temperature(sim: Gateway) -> float | None:
    return sim.gateway_dhw_temperature()


def dhw_setpoint(sim: Gateway) -> float | None:
    return sim.gateway_dhw_setpoint()


class Temperature(StubEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        hub: Hub,
        gateway_id: str,
        device: str,
        key: str,
        name: str,
        value: Callable[[Gateway], float | None],
        failable: str | None = None,
    ) -> None:
        super().__init__(hub, gateway_id, device, key, name)
        self._value = value
        self._failable = failable

    @property
    def available(self) -> bool:
        failed = self._failable is not None and self.hub.sim.signal_failed(self._failable)
        return super().available and not failed

    @property
    def native_value(self) -> float | None:
        value = self._value(self.hub.sim)
        return None if value is None else round(value, 2)


class Pressure(StubEntity, SensorEntity):
    """The boiler's water pressure (pyotgw 2.2.3's ``ch_water_pressure``)."""

    _attr_device_class = SensorDeviceClass.PRESSURE
    _attr_native_unit_of_measurement = UnitOfPressure.BAR
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, hub: Hub, gateway_id: str) -> None:
        super().__init__(hub, gateway_id, "boiler", "ch_water_pressure", "Water pressure")

    @property
    def available(self) -> bool:
        return super().available and not self.hub.sim.signal_failed("pressure")

    @property
    def native_value(self) -> float | None:
        value = self.hub.sim.gateway_pressure()
        return None if value is None else round(value, 2)


class Counter(StubEntity, SensorEntity):
    """One of the boiler's ignition counts: a true 0 is a reading, and so is the gateway's 0
    after its reset, until its poll reads the count again."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, hub: Hub, gateway_id: str, key: str, name: str, counter: str) -> None:
        super().__init__(hub, gateway_id, "boiler", key, name)
        self._counter = counter

    @property
    def native_value(self) -> int | None:
        return self.hub.sim.gateway_counter(self._counter)
