"""W32 (R6.2, R6.4, Q2): the control tests' rig with a boiler that shows warmer water than asked
for, and the helpers the probe's Home Assistant tests share.

The boiler is a setpoint entity that, like EMS-ESP's, is itself the report of the boiler: it shows
what it was last given, but never less than its own lowest water (``floor``), and another
controller (``forced``) may hold it. ``shown_zero`` plays a report of 0 for a while.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import ServiceCall
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import async_fire_time_changed

from .test_control import FakeNumber, FakeSwitch, Rig, add_entry, options, set_up, unit_of

# The boiler's own lowest water the tests use, above what the curve asks for at the rig's
# outdoor temperature (about 37 °C), and the step of the entity they write to.
FLOOR = 43.3
STEP = 0.5
RANGE = {"min": 0, "max": 90, "step": STEP}


@dataclass
class FloorNumber(FakeNumber):
    """A boiler's setpoint entity with a lowest water of its own: the report is the value given
    or ``floor``, the warmer. ``floor`` ``None``: none. ``forced``: another controller holds that
    value over every write. ``shown_zero``: the report is 0, whatever was given, until cleared.
    ``attempts``: every value sent, those refused included; ``watch``: told of each one before the
    boiler takes it."""

    floor: float | None = None
    shown_zero: bool = False
    whole_degrees: bool = False  # a boiler that rounds its report to whole degrees
    given: float | None = None  # the last value written to it
    attempts: list[float] = field(default_factory=list)
    watch: Callable[[float], None] | None = None
    # The boiler's report is a second entity (a sensor the user picks), the entity written to
    # showing what it was given.
    report: str | None = None

    def register(self) -> None:
        async def set_value(call: ServiceCall) -> None:
            if not self.available:
                return
            value = float(call.data["value"])
            self.attempts.append(value)
            if self.watch is not None:
                self.watch(value)
            if value == self.refuse:
                raise HomeAssistantError("the device refused the value")
            self.writes.append(value)
            self.given = value
            self.show()

        self.hass.services.async_register("input_number", "set_value", set_value)
        self.show()

    def show(self) -> None:
        """Publish what the boiler reports now."""
        value = self.given if self.given is not None else self.value
        if self.floor is not None and value > 0.0:
            value = max(value, self.floor)
        if self.forced is not None:
            value = self.forced
        if self.whole_degrees:
            value = float(round(value))
        if self.shown_zero:
            value = 0.0
        self.value = value
        if self.report is None:
            self.publish(value)
            return
        self.publish(self.given if self.given is not None else value)
        state = str(value) if self.available else "unavailable"
        self.hass.states.async_set(self.report, state, {"unit_of_measurement": self.unit})


def ems_esp_options(rig: Rig, number: FakeNumber, **control: Any) -> dict[str, Any]:
    """An entry's options with control through EMS-ESP: the entity written to is itself the
    boiler's report, no heating switch (``off`` is the setpoint 0)."""
    ems_esp = {
        "write_path": "entity",
        "setpoint_entity": number.entity_id,
        "write_type": "expiring",
        "hand_back": "timeout",
        "confirmed_entity": number.entity_id,
        "topology": "virtual",
    } | control
    entry_options = options(rig.zones, **ems_esp)
    entry_options["boiler"] |= {"connection": "ems_esp", "control_mode": "full"}
    return entry_options


def held_options(
    rig: Rig, number: FloorNumber, connection: str, switch: FakeSwitch, **control: Any
) -> dict[str, Any]:
    """An entry's options with control through a held setpoint entity and a heating switch, the
    connection ``connection`` ("esphome", "other_entity"); the read-back is the entity's
    ``report`` where it has one."""
    held = {
        "write_path": "entity",
        "setpoint_entity": number.entity_id,
        "write_type": "held",
        "hand_back": "value",
        "hand_back_value": 50,
        "hand_back_value_effect": "own_control",
        "confirmed_entity": number.report or number.entity_id,
        "ch_entity": switch.entity_id,
        "ch_write_type": "held",
        "topology": "virtual",
    } | control
    entry_options = options(rig.zones, **held)
    entry_options["boiler"] |= {"connection": connection, "control_mode": "full"}
    return entry_options


async def start_held(rig: Rig, number: FloorNumber, connection: str, **control: Any) -> FakeSwitch:
    """Set an entry up over ``number`` and a heating switch, and switch control on."""
    switch = FakeSwitch(rig.hass)
    switch.register()
    await set_up(rig, add_entry(rig, held_options(rig, number, connection, switch, **control)))
    await rig.switch(True)
    return switch


async def start_ems_esp(rig: Rig, number: FakeNumber, **control: Any) -> None:
    """Set an EMS-ESP entry up over ``number`` and switch control on."""
    await set_up(rig, add_entry(rig, ems_esp_options(rig, number, **control)))
    await rig.switch(True)


async def until(
    rig: Rig, done: Callable[[], bool], seconds: float = 900.0, step: float = 10.0
) -> bool:
    """Advance the clock by ``step`` until ``done()``, at most ``seconds``; whether it was."""
    spent = 0.0
    while not done():
        if spent >= seconds:
            return False
        await rig.advance(step, step)
        spent += step
    return True


async def ticking(
    rig: Rig, action: Awaitable[Any], seconds: float = 300.0, step: float = 5.0
) -> Any:
    """Await ``action`` — an unload, a reload, Home Assistant's stop — while the frozen clock is
    moved on: a hand-back at a stop waits for the boiler to show it, on the loop's own clock."""
    task = asyncio.ensure_future(action)
    spent = 0.0
    while not task.done() and spent < seconds:
        rig.freezer.tick(step)
        rig.live()
        async_fire_time_changed(rig.hass)
        for _ in range(100):
            if task.done():
                break
            await asyncio.sleep(0)
        spent += step
    assert task.done(), "the stop did not end"
    return await task


def guard(rig: Rig) -> Any:
    """The setpoint guard's state as the running control unit holds it."""
    return unit_of(rig)._session.loop.setpoint


HAND_BACK_VALUE = 50.0  # what ``held_options`` hands back to: the user's own, no probe's


def warmer(number: FloorNumber, than: float, by: float = 1.0) -> bool:
    """Whether a value warmer than ``than`` by more than ``by`` has been sent — the hand-back's
    own value (``HAND_BACK_VALUE``, within one step of it) not counted."""
    return any(
        value > than + by and abs(value - HAND_BACK_VALUE) > 0.5 for value in number.attempts
    )
