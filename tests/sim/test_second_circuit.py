"""L74: the second circuit the boiler, or its mixer module, mixes — on the running component,
written from the spec (``research/2026-12-25-l74-simulator-layouts-spec.md``, section 2), not from
the code: its entities (made by the YAML's ``second_circuit``, unavailable while none is fitted),
its physics in both devices, every write recorded, and each fault of ``set_second_circuit``."""

from __future__ import annotations

from typing import Any

import pytest
import voluptuous as vol
from custom_components.boiler_sim.plant import boiler_setpoint
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from tests.sim.test_layouts import (
    BATH,
    BEDROOM,
    LIVING,
    MIXED2,
    SECOND,
    STRAIGHT,
    cool,
    fit,
    hass_config_dir,  # noqa: F401  (the fixture)
    layout,
    room,
    run_heating,
)
from tests.sim.test_mixing_component import advance, number, scenario, setup, write

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SETPOINT = "number.boiler_sim_second_setpoint"
SWITCH = "switch.boiler_sim_second_heating"
PRESENT = "binary_sensor.boiler_sim_second_present"
ACTIVE = "binary_sensor.boiler_sim_second_active"
READ_BACK = "sensor.boiler_sim_second_read_back"
WATER = "sensor.boiler_sim_second_water"


def state_of(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


# --- its entities -------------------------------------------------------------------------------

# Rooms start at 14 °C. In the half hour watched, the house's own gains and the rooms that are
# heated bring one without water to 14.10 °C, and its own water brings a slow one to 14.20 °C.
UNHEATED = HEATED = 14.15


async def test_without_the_yaml_key_no_second_circuit_is_made_or_fitted(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer)
    for entity_id in SECOND:
        assert hass.states.get(entity_id) is None, entity_id
    before = layout(hass)
    with pytest.raises(ServiceValidationError):
        await fit(hass, MIXED2)
    assert layout(hass) == before
    with pytest.raises(ServiceValidationError):
        await scenario(hass, "set_second_circuit", present=False)


async def test_a_yaml_boiler_mixed_without_the_key_is_not_set_up(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert not await setup(hass, freezer, circuits=[MIXED2])


async def test_with_the_key_the_entities_wait_unavailable_until_a_circuit_is_fitted(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer, second_circuit=True)
    for entity_id in SECOND:
        assert state_of(hass, entity_id) == "unavailable", entity_id
    with pytest.raises(ServiceValidationError):
        await scenario(hass, "set_second_circuit", present=False)
    await fit(hass, MIXED2)
    for entity_id in SECOND:
        assert state_of(hass, entity_id) != "unavailable", entity_id
    await fit(hass, STRAIGHT)  # the circuit taken out again
    for entity_id in SECOND:
        assert state_of(hass, entity_id) == "unavailable", entity_id
    with pytest.raises(ServiceValidationError):
        await scenario(hass, "set_second_circuit", runs=False)


async def test_a_yaml_boiler_mixed_makes_its_entities_available(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer, second_circuit=True, circuits=[MIXED2])
    assert state_of(hass, PRESENT) == "on"
    assert state_of(hass, SWITCH) in ("on", "off")
    state = hass.states.get(SETPOINT)
    assert state is not None
    limits = (state.attributes["min"], state.attributes["max"], state.attributes["step"])
    assert limits == (5.0, 90.0, 0.5)
    for entity_id in (SETPOINT, WATER, READ_BACK):
        shown = hass.states.get(entity_id)
        assert shown is not None
        assert shown.attributes["unit_of_measurement"] == "°C", entity_id


async def test_every_write_to_the_second_circuit_is_recorded_with_its_time(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer, second_circuit=True, circuits=[MIXED2])
    sim = hass.data["boiler_sim"].sim
    count = len(sim.second_writes)
    await write(hass, SETPOINT, 33.0)
    assert len(sim.second_writes) == count + 1
    when, *_kind, value = sim.second_writes[-1]
    assert value == 33.0
    assert when == pytest.approx(hass.data["boiler_sim"].now(), abs=1.0)


# --- its physics, in both devices ---------------------------------------------------------------


async def start_second(
    hass: HomeAssistant, freezer: Any, device: str, setpoint: float = 32.0, **conf: Any
) -> None:
    """The living room on the second circuit at ``setpoint``, its switch on; every room cold."""
    assert await setup(hass, freezer, second_circuit=True, **conf)
    await fit(hass, MIXED2 | {"device": device})
    await cool(hass, LIVING, BEDROOM, BATH)
    await write(hass, SETPOINT, setpoint)
    await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    await hass.async_block_till_done()


@pytest.mark.parametrize("device", ["boiler", "module"])
async def test_the_second_circuit_mixes_its_setpoint_from_hotter_water(
    hass: HomeAssistant, freezer: Any, device: str
) -> None:
    """Circuit 1 heating on the boiler's own curve: the water is hotter than 32 °C, the second
    circuit mixes it down to 32 °C and shows what it holds."""
    await start_second(hass, freezer, device)
    sim = hass.data["boiler_sim"].sim
    peak = 0.0
    for _ in range(180):
        await advance(hass, freezer, 10)
        peak = max(peak, sim.last.flow)
    assert peak > 37.0
    assert number(hass, WATER) == pytest.approx(32.0, abs=1.0)
    assert number(hass, READ_BACK) == 32.0
    assert state_of(hass, ACTIVE) == "on"
    assert room(hass, LIVING) > HEATED  # its rooms get the heat


@pytest.mark.parametrize("device", ["boiler", "module"])
async def test_a_switch_off_gives_its_rooms_no_heat_and_the_water_stands(
    hass: HomeAssistant, freezer: Any, device: str
) -> None:
    await start_second(hass, freezer, device)
    await hass.services.async_call("switch", "turn_off", {"entity_id": SWITCH}, blocking=True)
    await run_heating(hass, freezer, 1800)
    assert state_of(hass, ACTIVE) == "off"
    assert number(hass, WATER) < 28.0  # no flow: it stands at its start, far from 32
    assert room(hass, LIVING) < UNHEATED  # cooling, no heat
    assert room(hass, BEDROOM) > HEATED or room(hass, BATH) > HEATED  # circuit 1 heats its own


async def test_the_boiler_heats_for_the_second_circuit_while_circuit_1_is_off(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Stand-alone without an override the boiler does not heat for circuit 1. With the second
    circuit's switch on and the boiler mixing, it heats to at least its setpoint plus the mixer's
    5 K, and only the second circuit's room gets water."""
    await start_second(hass, freezer, "boiler", topology="standalone")
    sim = hass.data["boiler_sim"].sim
    peak = 0.0
    burned = False
    for _ in range(180):
        await advance(hass, freezer, 10)
        peak = max(peak, sim.last.flow)
        burned = burned or sim.last.flame
    assert burned
    assert peak >= 36.0
    assert number(hass, WATER) == pytest.approx(32.0, abs=1.0)
    assert room(hass, LIVING) > HEATED
    assert room(hass, BEDROOM) < UNHEATED  # no water for the rooms of circuit 1
    assert room(hass, BATH) < UNHEATED
    assert state_of(hass, ACTIVE) == "on"


async def test_a_mixer_module_does_not_make_the_boiler_heat_for_its_circuit_alone(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The module mixes from the water the boiler makes for circuit 1; circuit 1 off, nothing
    heats, whatever the module's setpoint, and the circuit is not active."""
    await start_second(hass, freezer, "module", setpoint=60.0, topology="standalone")
    assert not await run_heating(hass, freezer, 1800)
    assert state_of(hass, ACTIVE) == "off"
    assert room(hass, LIVING) < UNHEATED


@pytest.mark.parametrize(("device", "raised"), [("boiler", True), ("module", False)])
async def test_only_the_boiler_mixed_circuit_raises_the_boiler_s_water(
    hass: HomeAssistant, freezer: Any, device: str, raised: bool
) -> None:
    """Circuit 1 heating on the boiler's own curve, the second circuit asking more than the curve
    gives: the boiler makes its setpoint plus the mixer's 5 K; the module's water follows
    circuit 1's setpoint alone."""
    asked = 60.0
    await start_second(hass, freezer, device, setpoint=asked)
    sim = hass.data["boiler_sim"].sim
    curve = boiler_setpoint(sim.plant.boiler, 0.0)
    assert curve + 0.5 < asked  # the case the test is about
    peak = 0.0
    for _ in range(90):
        await advance(hass, freezer, 10)
        peak = max(peak, sim.last.setpoint)
    if raised:
        assert peak >= asked + 5.0 - 0.5
    else:
        assert peak <= curve + 0.5


# --- its faults ---------------------------------------------------------------------------------


async def test_a_circuit_that_is_not_present_does_not_run(
    hass: HomeAssistant, freezer: Any
) -> None:
    await start_second(hass, freezer, "boiler")
    await run_heating(hass, freezer, 300)
    assert state_of(hass, ACTIVE) == "on"
    await scenario(hass, "set_second_circuit", present=False)
    await advance(hass, freezer, 10)
    assert state_of(hass, PRESENT) == "off"
    assert state_of(hass, ACTIVE) == "off"
    await scenario(hass, "set_second_circuit", present=True)
    await advance(hass, freezer, 10)
    assert state_of(hass, PRESENT) == "on"
    assert state_of(hass, ACTIVE) == "on"


async def test_a_circuit_that_never_runs_is_never_active(hass: HomeAssistant, freezer: Any) -> None:
    await start_second(hass, freezer, "boiler")
    await scenario(hass, "set_second_circuit", runs=False)
    for _ in range(90):
        await advance(hass, freezer, 10)
        assert state_of(hass, ACTIVE) == "off"
    assert state_of(hass, SWITCH) == "on"
    assert room(hass, LIVING) < UNHEATED


async def test_a_circuit_that_ignores_writes_keeps_what_it_had(
    hass: HomeAssistant, freezer: Any
) -> None:
    await start_second(hass, freezer, "boiler")
    await scenario(hass, "set_second_circuit", ignores_writes=True)
    await write(hass, SETPOINT, 40.0)
    assert number(hass, SETPOINT) == 40.0  # what was written
    assert number(hass, READ_BACK) == 32.0  # what the boiler holds
    await advance(hass, freezer, 900)
    assert number(hass, WATER) == pytest.approx(32.0, abs=1.5)
    await scenario(hass, "set_second_circuit", ignores_writes=False)
    await write(hass, SETPOINT, 36.0)
    assert number(hass, READ_BACK) == 36.0


async def test_a_module_that_ignores_writes_shows_the_setpoint_it_keeps(
    hass: HomeAssistant, freezer: Any
) -> None:
    """As over EMS-ESP: its setpoint entity is the module's own report, not what was written."""
    await start_second(hass, freezer, "module")
    assert number(hass, SETPOINT) == 32.0
    await scenario(hass, "set_second_circuit", ignores_writes=True)
    await write(hass, SETPOINT, 40.0)
    assert number(hass, SETPOINT) == 32.0
    assert number(hass, READ_BACK) == 32.0
    await scenario(hass, "set_second_circuit", ignores_writes=False)
    await write(hass, SETPOINT, 36.0)
    assert number(hass, SETPOINT) == 36.0


async def test_an_unavailable_circuit_shows_all_its_entities_unavailable_and_comes_back(
    hass: HomeAssistant, freezer: Any
) -> None:
    await start_second(hass, freezer, "boiler")
    await scenario(hass, "set_second_circuit", available=False)
    for entity_id in SECOND:
        assert state_of(hass, entity_id) == "unavailable", entity_id
    await scenario(hass, "set_second_circuit", available=True)
    for entity_id in SECOND:
        assert state_of(hass, entity_id) != "unavailable", entity_id


async def test_the_fields_left_out_keep_their_value(hass: HomeAssistant, freezer: Any) -> None:
    await start_second(hass, freezer, "boiler")
    await scenario(hass, "set_second_circuit", present=False, runs=False)
    await scenario(hass, "set_second_circuit", ignores_writes=True)
    await scenario(hass, "set_second_circuit")
    await advance(hass, freezer, 10)
    assert state_of(hass, PRESENT) == "off"
    assert state_of(hass, ACTIVE) == "off"
    await write(hass, SETPOINT, 41.0)
    assert number(hass, READ_BACK) == 32.0  # still ignoring writes
    await scenario(hass, "set_second_circuit", present=True)
    await advance(hass, freezer, 10)
    assert state_of(hass, ACTIVE) == "off"  # still not running


@pytest.mark.parametrize("field", ["present", "runs", "ignores_writes", "available"])
async def test_a_second_circuit_fault_of_the_wrong_type_is_refused(
    hass: HomeAssistant, freezer: Any, field: str
) -> None:
    await start_second(hass, freezer, "boiler")
    with pytest.raises((ServiceValidationError, vol.Invalid)):
        await scenario(hass, "set_second_circuit", **{field: "maybe"})
    assert state_of(hass, PRESENT) == "on"
