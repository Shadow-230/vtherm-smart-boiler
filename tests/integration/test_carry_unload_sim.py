"""I23.5.6 (b), positive, on the simulator: a settings save on a route whose setpoint lapses by
itself leaves the simulated boiler under control all through the reload — its override never
lapses and its burner never stops — where the fake devices of ``test_carry_unload.py`` only log
what was sent. Written from ``plan-i23-5-settings-save.md`` ("Positive (I23.5.6 b)"), not from the
code. The firmware-MQTT route has no simulated device (the simulator speaks ``opentherm_gw`` and
entities): it is covered with the fake gateway there.
"""

# The acceptance rig's fixtures are imported by name.
# ruff: noqa: F811

from __future__ import annotations

import asyncio
import copy
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState

from .test_acceptance import (
    ENTITY_CONTROL,
    LOWEST,
    Rig,
    entity_setpoints,
    rig,  # noqa: F401
    start,
)
from .test_control import low_setpoint_off  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "low_setpoint_off")

GATEWAY_ROUTES: dict[str, dict[str, Any]] = {
    "gateway_with_thermostat": {},
    "gateway_standalone": {"topology": "gateway_standalone"},
}

# A picked entity handed back by the device's own one-minute timeout (the plan's "entity route
# with a timeout hand-back"): the device lets the override go by itself.
TIMEOUT_ENTITY: dict[str, Any] = {
    k: v
    for k, v in ENTITY_CONTROL.items()
    if not k.startswith(("hand_back", "ch_"))  # a held heating switch is handed back, not carried
} | {
    "write_type": "expiring",
    "hand_back": "timeout",
    "hand_back_timeout_min": 1,
}


async def save_interval(rig: Rig, minutes: int = 2) -> None:
    """A save that touches nothing of the route: the decision interval."""
    assert rig.entry is not None
    saved = copy.deepcopy(dict(rig.entry.options))
    saved["control"]["decision_interval_min"] = minutes
    rig.hass.config_entries.async_update_entry(rig.entry, options=saved)
    for _ in range(100):  # not ``block_till_done``: a hand-back waiting on the frozen clock
        await asyncio.sleep(0)  # would never end it


async def run_to_loaded(rig: Rig, watched: list[bool], flames: list[bool]) -> None:
    """Advance in ten-second steps until the entry is set up again, noting at each step whether
    the simulated override is in force and the burner burns."""
    assert rig.entry is not None
    for _ in range(30):
        if rig.entry.state is ConfigEntryState.LOADED:
            break
        await rig.advance(10)
        watched.append(rig.sim.plant.override_active(rig.now()))
        flames.append(rig.sim.last.flame)
    assert rig.entry.state is ConfigEntryState.LOADED


def gateway_kinds(rig: Rig, since: int) -> list[tuple[str, object]]:
    return [(kind, value) for _t, kind, value in rig.gateway()[since:]]


@pytest.mark.parametrize("age", [0, 10, 20, 30])
@pytest.mark.parametrize("route", sorted(GATEWAY_ROUTES))
async def test_a_save_on_a_gateway_keeps_the_override_and_the_burner(
    rig: Rig, route: str, age: int
) -> None:
    """OTGW through ``opentherm_gw``, with and without the thermostat, the save at any time
    within the keep-alive's period: the gateway never gets ``CS=0`` or the lowest water, its
    override never lapses and the burner never stops, across the reload and after."""
    await start(rig, **GATEWAY_ROUTES[route])
    await rig.switch(True)
    await rig.advance(600)
    assert rig.sim.plant.override_active(rig.now())
    await rig.advance(age)
    assert rig.sim.last.flame, "the simulated boiler burns before the save"
    before = len(rig.gateway())
    watched: list[bool] = [rig.sim.plant.override_active(rig.now())]
    flames: list[bool] = [rig.sim.last.flame]
    await save_interval(rig)
    watched.append(rig.sim.plant.override_active(rig.now()))
    flames.append(rig.sim.last.flame)
    await run_to_loaded(rig, watched, flames)
    for _ in range(12):  # two more minutes, a step at a time
        await rig.advance(10)
        watched.append(rig.sim.plant.override_active(rig.now()))
        flames.append(rig.sim.last.flame)
    sent = gateway_kinds(rig, before)
    assert ("setpoint", 0.0) not in sent, sent  # never the gateway's own control
    assert ("setpoint", LOWEST) not in sent, sent  # no hand-back's lowest
    assert all(watched), watched  # the override never lapsed
    assert all(flames), flames  # the burner never stopped
    assert ("ch", True) in sent or any(kind == "setpoint" for kind, _ in sent)
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize("age", [0, 20, 40])
async def test_a_save_on_an_entity_with_a_timeout_hand_back_keeps_the_override(
    rig: Rig, age: int
) -> None:
    """A picked setpoint entity whose device's timeout is one minute, handed back by it: the
    save writes the last value once more — no lowest, nothing else — and the simulated
    override is in force at every step across the reload, the burner never stopped."""
    await start(rig, **TIMEOUT_ENTITY)
    await rig.switch(True)
    await rig.advance(600)
    assert rig.sim.plant.override_active(rig.now())
    await rig.advance(age)
    assert rig.sim.last.flame
    count = len(entity_setpoints(rig))
    watched = [rig.sim.plant.override_active(rig.now())]
    flames = [rig.sim.last.flame]
    await save_interval(rig)
    watched.append(rig.sim.plant.override_active(rig.now()))
    flames.append(rig.sim.last.flame)
    await run_to_loaded(rig, watched, flames)
    for _ in range(12):
        await rig.advance(10)
        watched.append(rig.sim.plant.override_active(rig.now()))
        flames.append(rig.sim.last.flame)
    written = entity_setpoints(rig)[count:]
    assert LOWEST not in written, written
    assert 0.0 not in written, written
    assert len(written) >= 2  # the final keep-alive, then the new run's own writes
    assert all(watched), watched
    assert all(flames), flames


async def test_a_manual_reload_still_hands_back_whole_on_the_simulator(rig: Rig) -> None:
    """Contrast (decision D1): a manual reload, not a save, hands the gateway back — the
    override is released at once, as before — and the new run takes control again."""
    await start(rig)
    await rig.switch(True)
    await rig.advance(600)
    assert rig.sim.plant.override_active(rig.now())
    before = len(rig.gateway())
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert ("setpoint", 0.0) in gateway_kinds(rig, before)
    await rig.advance(30)
    assert rig.sim.plant.override_active(rig.now())  # control resumed
