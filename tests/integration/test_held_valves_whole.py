"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, R33 to R38, the table after R41; the
plan of the held valves): the end of a hold the natural way, with control and the writer of valves
both real and the boiler's pump in between.

Written from the plan, not from the code. Control and the writer are each tested with the other
played (``test_held_valves_control.py`` with a stand-in writer, ``test_valve_writer.py`` with a
stand-in control); only an open window ended a hold with both real. Here a valve is held in a burn,
the burner goes out, and the pump runs on and stops — or gives no signal, or never stops. What
the valve is sent is asserted, at the moments the plan names: nothing before them, the opening
entity and then the closing entity at them, and the boiler is never asked to heat meanwhile.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest
from homeassistant.core import ServiceCall
from vtherm_api import ValveCommandCause, ValveWriteDecision, ValveWriteRequest

from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import BOILER_ENTITIES
from .test_control import Rig, add_current_entry, rig, set_up  # noqa: F401
from .valve_guard_house import asking, quiet
from .valve_hold_support import (
    ASKS,
    SWITCH,
    VALVE,
    house,
    regulated,
    valve_writes,
    vt14,  # noqa: F401
    vt_asks,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "vt14")

PUMP = BOILER_ENTITIES[Signal.PUMP_RUNNING]
CLOSING = "number.fake_living_valve_close"
MINUTE = 60.0
STEP = 10.0
OPEN = 60


def valves_take_commands(rig: Rig) -> None:
    """A valve that does what it is told: the opening entity takes its value, the closing entity
    its own."""

    async def set_value(call: ServiceCall) -> None:
        entities = call.data["entity_id"]
        for entity in [entities] if isinstance(entities, str) else entities:
            rig.hass.states.async_set(
                entity, str(call.data["value"]), {"min": 0, "max": 100, "step": 1}
            )

    rig.hass.services.async_register("number", "set_value", set_value)


async def vt_closes(rig: Rig) -> ValveWriteDecision | None:
    """VT is about to close the room's valve for its regulation, its closing entity named."""
    request = ValveWriteRequest(
        climate_entity_id="climate.fake_living_head",
        opening_degree_entity_id=VALVE,
        closing_degree_entity_id=CLOSING,
        percent_open=0,
        opening_degree=0,
        requested_opening_degree=0,
        max_opening_degree=100.0,
        hvac_mode="heat",
        cause=ValveCommandCause.REGULATION,
    )
    decision: ValveWriteDecision | None = await rig.zones.managers[
        "living"
    ].async_before_valve_write(request)
    return decision


def heating_on(rig: Rig) -> bool | None:
    state = rig.state("sensor", "control_state").attributes["heating_on"]
    return state if isinstance(state, bool) else None


async def held_in_a_burn(rig: Rig, *, pump: str | None) -> None:
    """A room on a valve VT regulates, a burn for it (with the pump's signal ``pump`` where the
    house has one), and the last valve held open as VT closes it."""
    regulated(rig)
    valves_take_commands(rig)
    rig.hass.states.async_set(CLOSING, str(100 - OPEN), {"min": 0, "max": 100, "step": 1})
    rig.zones.set("living", **ASKS)
    rig.flame = True
    found = house(rig, "advanced", outdoor_cutoff=False, **{SWITCH: True})
    if pump is not None:
        rig.hass.states.async_set(PUMP, pump)
        found["signals"][Signal.PUMP_RUNNING.value] = PUMP
    await set_up(rig, add_current_entry(rig, found))
    await rig.switch(True)
    await rig.advance(120)
    assert ("ch", True) in rig.gateway.calls
    assert await vt_asks(rig, OPEN) is None  # an opening is VT's own
    decision = await vt_closes(rig)
    assert decision is not None
    assert decision.handled is True
    asking(rig, "living", share=0.04)  # VT still shows a small share, and counts the valve
    await rig.advance(STEP)
    assert rig.state("binary_sensor", "valve_held").state == "on"


async def until_heating_ends(rig: Rig) -> float:
    """The step at which control stops heating (only the held valve still calls); the burner is
    out from then on. Returns its moment."""
    for _ in range(60):
        await rig.advance(STEP)
        if heating_on(rig) is False:
            rig.flame = False
            rig.live()
            return float(rig.freezer.time_to_freeze.timestamp())
    raise AssertionError("heating never ended")


async def closed_after(rig: Rig, since: float, limit: float) -> float | None:
    """Seconds after ``since`` at which the plugin first writes the valve, ``None`` where it does
    not within ``limit`` seconds of it; nothing is written before."""
    while True:
        now = float(rig.freezer.time_to_freeze.timestamp())
        if valve_writes(rig):
            quiet(rig, "living")  # the valve is shut: VT's share falls to nothing
            return now - since
        if now - since >= limit:
            return None
        await rig.advance(STEP)


def closing_writes(rig: Rig) -> list[tuple[str, float]]:
    """What the valve was sent: the entity and the value, in order."""
    return [(data["entity_id"], float(data["value"])) for _d, _s, data in valve_writes(rig)]


async def assert_shut_the_way_the_plan_says(rig: Rig, heated: int) -> None:
    """The opening entity gets 0 and then the closing entity 100, once; the sensor goes off; the
    boiler was not asked to heat after the hold began."""
    await rig.advance(MINUTE)
    assert closing_writes(rig) == [(VALVE, 0.0), (CLOSING, 100.0)]
    assert rig.state("binary_sensor", "valve_held").state == "off"
    assert rig.gateway.calls[heated:].count(("ch", True)) == 0


async def test_with_a_pump_the_valve_is_closed_a_minute_after_the_pump_stopped(rig: Rig) -> None:
    """Z35: the burner goes out and the pump runs on for two minutes. Until it has stood for a
    minute nothing is written to the valve; then the opening entity is sent 0 and the closing
    entity 100, and the sensor "Valve held open" goes off. The boiler is not asked to heat
    again."""
    await held_in_a_burn(rig, pump="on")
    ended = await until_heating_ends(rig)
    heated = len(rig.gateway.calls)
    await rig.advance(2 * MINUTE)
    assert valve_writes(rig) == []
    assert rig.state("binary_sensor", "valve_held").state == "on"
    rig.hass.states.async_set(PUMP, "off")
    stood = float(rig.freezer.time_to_freeze.timestamp())
    assert ended < stood
    after = await closed_after(rig, stood, 5 * MINUTE)
    assert after is not None
    assert 50 <= after <= 90
    await assert_shut_the_way_the_plan_says(rig, heated)


async def test_a_pump_that_rests_a_moment_does_not_end_the_hold_while_the_boiler_is_off(
    rig: Rig,
) -> None:
    """Z35: the pump stops for 40 seconds and runs again: that ends nothing. It stops for good
    and the valve is closed a minute later, not before."""
    await held_in_a_burn(rig, pump="on")
    await until_heating_ends(rig)
    heated = len(rig.gateway.calls)
    await rig.advance(MINUTE)
    rig.hass.states.async_set(PUMP, "off")
    await rig.advance(40)
    rig.hass.states.async_set(PUMP, "on")
    await rig.advance(2 * MINUTE)
    assert valve_writes(rig) == []
    rig.hass.states.async_set(PUMP, "off")
    stood = float(rig.freezer.time_to_freeze.timestamp())
    after = await closed_after(rig, stood, 5 * MINUTE)
    assert after is not None
    assert 50 <= after <= 90
    await assert_shut_the_way_the_plan_says(rig, heated)


async def test_without_a_pump_signal_the_valve_is_closed_five_minutes_after_the_burn(
    rig: Rig,
) -> None:
    """Z37: the house has no pump signal. Nothing is written for five minutes after heating
    ended and the burner went out; then the valve is closed the same way."""
    await held_in_a_burn(rig, pump=None)
    ended = await until_heating_ends(rig)
    heated = len(rig.gateway.calls)
    after = await closed_after(rig, ended, 10 * MINUTE)
    assert after is not None
    assert 5 * MINUTE - 20 <= after <= 5 * MINUTE + 40  # from the step that ended heating
    await assert_shut_the_way_the_plan_says(rig, heated)


async def test_a_pump_that_never_stops_gets_the_valve_closed_after_twenty_minutes(
    rig: Rig,
) -> None:
    """Z38: the pump's signal stays on whatever the boiler does. The valve is not closed by the
    pump's word, and is not left open for ever: 20 minutes after heating ended it is closed, and
    nothing was written before."""
    await held_in_a_burn(rig, pump="on")
    ended = await until_heating_ends(rig)
    heated = len(rig.gateway.calls)
    await rig.advance(19 * MINUTE)
    assert valve_writes(rig) == []
    assert rig.state("binary_sensor", "valve_held").state == "on"
    after = await closed_after(rig, ended, 25 * MINUTE)
    assert after is not None
    assert 20 * MINUTE - 20 <= after <= 20 * MINUTE + 40  # from the step that ended heating
    await assert_shut_the_way_the_plan_says(rig, heated)
