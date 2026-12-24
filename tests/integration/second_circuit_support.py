"""W32, step 10 (R6.3): a house for the tests of the circuit the boiler mixes itself — the radiators
on circuit 1, a floor on circuit 2 —, over ESPHome and on EMS-ESP without the boiler's control
unit, and the plugin's writes to all of it in one list, in their order."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import MockConfigEntry

from .test_control import (
    DEFAULT_LOWEST,
    STRAIGHT_CIRCUIT,
    FakeNumber,
    FakeSwitch,
    Rig,
    add_current_entry,
    held_entity,
    options,
    set_up,
)

ESPHOME, EMS_ESP = "esphome", "ems_esp"
# Circuit 1's entities, the control tests' fakes; circuit 2's, in domains of their own.
FLOW, CH = "input_number.fake_boiler_flow", "input_boolean.fake_ch"
WATER2, SWITCH2 = "number.ch2_flow", "switch.ch2"
PRESENT, ACTIVE = "binary_sensor.ch2_present", "binary_sensor.ch2_active"
FLOOR_NAME = "Ground floor"
FLOOR_WATER = 32.0
FLOOR_MAX = 40.0
EXCESS = 5.0
LOWEST = DEFAULT_LOWEST  # 20 °C
RELEASE = FLOOR_MAX  # circuit 1's hand-back value, 50 °C, held at circuit 2's highest

Write = tuple[str, float | bool]


@dataclass
class Second:
    """Circuit 2's device: its setpoint and switch, and over ESPHome what the boiler says of the
    circuit. ``late``: a value shows at the next ``report`` only; ``keeps``: it keeps its own value
    whatever it is given; ``fails``: its services raise; ``runs``: the boiler runs the circuit;
    ``zero_while_off``: a module that shows no water while its pump is off; ``hangs``: its services
    wait for it; ``old``: another device, of settings from before, the same services set."""

    hass: HomeAssistant
    value: float | str = 20.0
    on: bool = False
    present: str | None = "on"
    late: bool = False
    keeps: float | None = None
    fails: set[str] = field(default_factory=set)  # "set_value", "turn_on", "turn_off"
    runs: bool = True
    available: bool = True
    attributes: dict[str, Any] = field(
        default_factory=lambda: {
            "unit_of_measurement": "°C",
            "device_class": "temperature",
            "min": 5,
            "max": 80,
            "step": 1,
        }
    )
    water: str = WATER2
    switch: str = SWITCH2
    zero_while_off: bool = False
    gone: set[str] = field(default_factory=set)  # entities of it Home Assistant has not
    switch_says: str | None = None  # what its switch shows, whatever it was told
    hangs: asyncio.Event | None = None
    old: Second | None = None

    def register(self) -> None:
        async def set_value(call: ServiceCall) -> None:
            entity = call.data["entity_id"]
            device = self if self.old is None or entity != self.old.water else self.old
            await device._take("set_value")
            if device.available:
                assert entity == device.water
                device.value = float(call.data["value"]) if device.keeps is None else device.keeps
                if not device.late:
                    device.report()

        async def turn(call: ServiceCall) -> None:
            entity = call.data["entity_id"]
            device = self if self.old is None or entity != self.old.switch else self.old
            await device._take(call.service)
            assert entity == device.switch
            device.on = call.service == "turn_on"
            device.report(water=not device.late)

        self.hass.services.async_register("number", "set_value", set_value)
        self.hass.services.async_register("switch", "turn_on", turn)
        self.hass.services.async_register("switch", "turn_off", turn)
        self.report()

    async def _take(self, service: str) -> None:
        if self.hangs is not None:
            await self.hangs.wait()
        if service in self.fails:
            raise HomeAssistantError("the device refused it")

    def report(self, *, water: bool = True) -> None:
        states = self.hass.states
        if water:
            shown = "0.0" if self.zero_while_off and not self.on else str(self.value)
            shown = shown if self.available else "unavailable"
            states.async_set(self.water, shown, self.attributes)
        states.async_set(self.switch, self.switch_says or ("on" if self.on else "off"))
        for entity in self.gone:
            states.async_remove(entity)
        if self.water != WATER2:
            return  # an earlier device: what the boiler says is the circuit's of now
        if self.present is None:
            states.async_remove(PRESENT)
        else:
            states.async_set(PRESENT, self.present)
        states.async_set(ACTIVE, "on" if self.on and self.runs else "off")

    def says(self, value: float | str) -> None:
        """The device shows ``value``, whatever it was given."""
        self.value = value
        self.report()


def floor_circuit(rig: Rig, connection: str, **changes: Any) -> dict[str, Any]:
    own: dict[str, Any] = (
        {"second_present": PRESENT, "second_active": ACTIVE}
        if connection == ESPHOME
        else {"boiler_controls_circuit": "no"}
    )
    circuit = {
        "id": "floor",
        "name": FLOOR_NAME,
        "control": "through_boiler",
        "zones": [rig.zones.entities["bath"]],
        "underfloor": [rig.zones.entities["bath"]],
        "max_flow": FLOOR_MAX,
        "water_choice": "fixed",
        "water_temperature": FLOOR_WATER,
        "second_setpoint": WATER2,
        "second_switch": SWITCH2,
    }
    return circuit | own | changes


def second_options(rig: Rig, connection: str, **changes: Any) -> dict[str, Any]:
    """The entry's options; ``changes``: the floor circuit's."""
    number, switch = FakeNumber(rig.hass), FakeSwitch(rig.hass)
    if connection == ESPHOME:
        found = options(
            rig.zones,
            **held_entity(
                number, ch_entity=switch.entity_id, ch_write_type="held", esphome_safe_start=True
            ),
        )
    else:
        found = options(
            rig.zones,
            write_path="entity",
            setpoint_entity=number.entity_id,
            write_type="expiring",
            hand_back="timeout",
            confirmed_entity=number.entity_id,
            topology="virtual",
        )
    found["boiler"] |= {"connection": connection, "control_mode": "full"}
    found["circuits"] = [
        STRAIGHT_CIRCUIT | {"name": "Upstairs", "zones": [rig.zones.entities["living"]]},
        floor_circuit(rig, connection, **changes),
    ]
    return found


def devices(rig: Rig, **second: Any) -> Second:
    """Both circuits' devices, registered: circuit 1's fakes, then circuit 2's."""
    if "bath" not in rig.zones.entities:
        rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    FakeNumber(rig.hass).register()
    FakeSwitch(rig.hass).register()
    device = Second(rig.hass, **second)
    device.register()
    return device


async def house(
    rig: Rig,
    connection: str,
    *,
    control: bool = True,
    stored: Any = None,
    device: dict[str, Any] | None = None,
    **changes: Any,
) -> Second:
    """The house set up, control switched on unless told not. ``stored``: what a run that crashed
    left of circuit 2 in the control store, control on or off as now; ``device``: circuit 2's
    device; ``changes``: its circuit's settings."""
    found = devices(rig, **(device or {}))
    entry = add_current_entry(rig, second_options(rig, connection, **changes))
    if stored is not None:
        control_store(rig, entry).update(enabled=control, second_circuit=stored)
    await set_up(rig, entry)
    if control:
        await rig.switch(True)
    return found


def control_store(rig: Rig, entry: MockConfigEntry | None = None) -> dict[str, Any]:
    entry = entry or rig.entry
    assert entry is not None
    data: dict[str, Any] = rig.storage[f"vtherm_smart_boiler.{entry.entry_id}.control"]["data"]
    return data


def held(connection: str, **changes: Any) -> dict[str, Any]:
    """What a run that crashed left of circuit 2: held at the floor's water."""
    return {
        "circuit": "floor",
        "device": connection,
        "setpoint": WATER2,
        "switch": SWITCH2,
        "read_back": None,
        "lowest": LOWEST,
        "maximum": FLOOR_MAX,
        "release": 50.0 if connection == ESPHOME else None,
        "target": FLOOR_WATER,
        "heats": True,
    } | changes


def writes(rig: Rig, since: int = 0) -> list[Write]:
    """Every write of the plugin's to either circuit, in order, a refused one too."""
    assert rig.spy is not None
    found: list[Write] = []
    for _domain, service, data in rig.spy.plugin_calls():
        if service == "set_value":
            found.append((data["entity_id"], data["value"]))
        elif service in ("turn_on", "turn_off"):
            found.append((data["entity_id"], service == "turn_on"))
    return found[since:]


def to(rig: Rig, *entities: str, since: int = 0) -> list[float | bool]:
    return [value for entity, value in writes(rig, since) if entity in entities]


def second_writes(rig: Rig, since: int = 0) -> list[Write]:
    return [(e, value) for e, value in writes(rig, since) if e not in (FLOW, CH)]


def second_state(rig: Rig) -> dict[str, Any]:
    found: dict[str, Any] = rig.state("sensor", "control_state").attributes["second_circuit"]
    return found


def lost(rig: Rig) -> str:
    return rig.state("binary_sensor", "alarm_second_circuit_lost").state


def controlling(rig: Rig) -> bool:
    """Control is on and holds the boiler: not blocked, latched or handed back."""
    if rig.state("binary_sensor", "control").state != "on":
        return False
    return rig.state("sensor", "control_state").state in ("heating", "idle", "fallback")


def room(rig: Rig, name: str, calls: bool) -> None:
    if calls:
        rig.zones.set(name, hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    else:
        rig.zones.set(name, hvac_action="idle", valve_open_percent=0, on_percent=0.0)


async def until(rig: Rig, reached: Callable[[], bool], limit_s: float = 900.0) -> float:
    """Time let run until ``reached``; how long it took. Fails at ``limit_s``."""
    waited = 0.0
    while not reached():
        assert waited < limit_s, f"not within {limit_s:.0f} s"
        await rig.advance(10)
        waited += 10
    return waited
