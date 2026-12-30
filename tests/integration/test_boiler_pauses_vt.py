"""W64 under a real VT (``plan-w64-boiler-pause.md``, "Tests", "At control's level": a real VT
with its activation delay, then a pause): VT waits its activation delay — "Gives no heat" is off,
as today (I21.3), the delay being part of every start — and the boiler's own pause is told only
after the 60 s that count from the heating command's start. The way of ``test_vendor.py``: VT's
own central boiler, its thermostat and the plugin set up through Home Assistant's start.
"""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import Event, HomeAssistant, callback

from custom_components.vtherm_smart_boiler.core.signals import Signal

from .conftest import requires_vendor
from .harness import BOILER_ENTITIES
from .test_vendor import (
    ABOVE_ANY_COUNT,
    VT_HELPER,
    controlling_with_the_plugin,
    later,
    plugin_entity,
    steady_room,
    vt_central_with_delay,
    vt_threshold,
)

pytestmark = [requires_vendor, pytest.mark.usefixtures("enable_custom_integrations")]

PUMP = BOILER_ENTITIES[Signal.PUMP_RUNNING]
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}


async def counting_pauses(hass: HomeAssistant, freezer: Any, entry: Any) -> None:
    """The pump's signal mapped and the switch on, as the settings would save them; the plugin
    reloads and takes control up again as it was."""
    hass.states.async_set(PUMP, "off")
    changed = dict(entry.options)
    changed["signals"] = {**changed["signals"], Signal.PUMP_RUNNING.value: PUMP}
    changed["boiler"] = {**changed["boiler"], "count_pauses": True}
    hass.config_entries.async_update_entry(entry, options=changed)
    await hass.async_block_till_done()
    await later(hass, freezer, 30.0)


async def test_vts_activation_delay_is_off_and_the_pause_is_told_a_minute_after_it(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """I21.3 with W64: the pump seen running on after a burn under VT's call; VT then stops
    calling (the sensor on, ``vt_not_calling``) and calls again — its activation delay of 120 s
    begins, announced. Through the delay "Gives no heat" is off, never ``boiler_pause``, though the
    burner and the pump both stand; once VT's helper is on and the plugin heats, the pause is
    told after a minute, and ends with the burner."""
    entry, boiler = await controlling_with_the_plugin(
        hass, hass_storage, vt_central_with_delay(), steady_room()
    )
    await counting_pauses(hass, freezer, entry)
    hass.states.async_set("sensor.living_temperature", "17.0", CELSIUS)  # a full call
    no_heat = plugin_entity(hass, entry, "binary_sensor", "no_heat")
    control_state = plugin_entity(hass, entry, "sensor", "control_state")
    seen: list[tuple[str, Any, Any]] = []

    @callback
    def note(event: Event) -> None:
        new = event.data["new_state"]
        if event.data["entity_id"] == no_heat and new is not None:
            seen.append(
                (new.state, new.attributes.get("reason"), new.attributes.get("boiler_pauses"))
            )

    hass.bus.async_listen("state_changed", note)

    def told() -> tuple[str, Any]:
        state = hass.states.get(no_heat)
        return state.state, state.attributes.get("reason")

    await vt_threshold(hass, 1)  # VT calls; its delay, then its helper on
    waited = 0.0
    while hass.states.get(VT_HELPER).state != "on" and waited < 900.0:
        await later(hass, freezer, 10.0)
        waited += 10.0
    assert hass.states.get(VT_HELPER).state == "on"

    # A burn for heating, the pump with it, then the pump's run-on after the burner stops.
    boiler.set(Signal.FLAME, True)
    hass.states.async_set(PUMP, "on")
    for _ in range(30):
        await later(hass, freezer, 10.0)
    assert hass.states.get(control_state).state == "heating"
    boiler.set(Signal.FLAME, False)
    for _ in range(6):
        await later(hass, freezer, 10.0)
    assert hass.states.get(no_heat).attributes["boiler_pauses"] == "counted"
    assert told() == ("off", None)

    # VT stops calling: its helper off at once; the pump stands, the room still calls.
    hass.states.async_set(PUMP, "off")
    await vt_threshold(hass, ABOVE_ANY_COUNT)
    for _ in range(4):
        await later(hass, freezer, 10.0)
    assert hass.states.get(VT_HELPER).state == "off"
    assert told() == ("on", "vt_not_calling")

    # VT calls again: its delay begins. Off for all of it, the burner and the pump both off.
    seen.clear()
    await vt_threshold(hass, 1)
    waited = 0.0
    while hass.states.get(VT_HELPER).state != "on" and waited < 900.0:
        await later(hass, freezer, 10.0)
        waited += 10.0
        if hass.states.get(VT_HELPER).state != "on":
            assert told() == ("off", None), (waited, seen)
    assert hass.states.get(VT_HELPER).state == "on"
    assert waited >= 100.0  # VT's delay, in full
    assert ("on", "boiler_pause") not in [(s, r) for s, r, _ in seen], seen

    # The plugin heats on VT's call: the minute counts from there.
    for _ in range(4):
        await later(hass, freezer, 10.0)
        assert told() == ("off", None), seen
    for _ in range(9):
        await later(hass, freezer, 10.0)
    assert hass.states.get(control_state).state == "heating"
    assert told() == ("on", "boiler_pause")
    boiler.set(Signal.FLAME, True)
    await later(hass, freezer, 20.0)
    assert told() == ("off", None)
