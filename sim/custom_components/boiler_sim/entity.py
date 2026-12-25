"""Base of the simulator's entities: pushed on every simulation step, unavailable when failed."""

from __future__ import annotations

from homeassistant.helpers.entity import Entity

from . import DOMAIN, SimHub
from .circuits import BoilerMixedCircuit


class SimEntity(Entity):
    _attr_should_poll = False

    def __init__(self, hub: SimHub, key: str, name: str) -> None:
        self.hub = hub
        self.key = key
        self._attr_unique_id = f"{DOMAIN}_{key}"
        self._attr_name = f"Boiler sim {name}"
        self.entity_id = f"{self.platform_domain}.{DOMAIN}_{key}"

    platform_domain = "sensor"

    # The writable setpoint's device: its entities go while it restarts (S-13).
    _on_device = False

    @property
    def available(self) -> bool:
        if self._on_device and not self.hub.sim.device_reachable():
            return False
        return not self.hub.sim.signal_failed(self.key)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.hub.add_listener(self.async_write_ha_state))


class MixingEntity(SimEntity):
    """An entity of the configuration's mixing circuit (I28.6): out of reach while other circuits
    are fitted in its place (``set_circuits``)."""

    @property
    def available(self) -> bool:
        return self.hub.sim.mixing is not None and super().available


class SecondEntity(SimEntity):
    """An entity of the circuit the boiler, or its mixer module, mixes itself (L74): there from
    the start with ``second_circuit``, out of reach while no such circuit is fitted or a scenario
    says so (``set_second_circuit``)."""

    @property
    def second(self) -> BoilerMixedCircuit:
        second = self.hub.sim.second
        assert second is not None  # unavailable without it
        return second

    @property
    def available(self) -> bool:
        second = self.hub.sim.second
        return second is not None and second.available and super().available
