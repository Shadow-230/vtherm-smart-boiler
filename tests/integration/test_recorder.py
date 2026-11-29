"""The history rebuilt from Home Assistant's own recorder, not a stand-in for it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler, analyse_now

# The recorder is set up before Home Assistant's test instance, which it needs to be.
pytestmark = pytest.mark.usefixtures("recorder_mock", "enable_custom_integrations")


async def test_the_history_is_rebuilt_from_home_assistants_own_recorder(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Home Assistant's recorder itself, not a stand-in for it: three days of burns, the flow
    unavailable for an hour among them, are read back at setup, in order and with the gap, and
    the analysis counts the burns."""
    start = datetime(2026, 1, 10, tzinfo=UTC)
    freezer.move_to(start)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    # The recorder takes each state change as it is set; waiting for it once, at the end,
    # keeps the test quick.
    for step in range(3 * 24 * 2):  # every half hour: ten minutes burning, twenty off
        boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
        freezer.tick(timedelta(minutes=10))
        boiler.set_many({Signal.FLAME: False, Signal.FLOW: 35.0})
        if step == 60:
            boiler.set(Signal.FLOW, None)  # unavailable for an hour
            freezer.tick(timedelta(hours=1))
            boiler.set(Signal.FLOW, 35.0)
        freezer.tick(timedelta(minutes=20))
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "signals": boiler.mapping(),
            "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0},
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    flame = coordinator.history.signals[Signal.FLAME]
    flow = coordinator.history.signals[Signal.FLOW]
    assert next(iter(flame)).t == pytest.approx(start.timestamp(), abs=60)
    ons = [s.t for s in flame if s.value is True]
    assert len(ons) == 3 * 24 * 2
    assert [s.value for s in flow].count(None) == 1  # the hour without a reading
    await analyse_now(coordinator)
    day = coordinator.data.analysis.day
    burns = day.heating.starts + day.unknown.starts + day.dhw.starts
    assert burns == pytest.approx(48, abs=1)


async def test_the_recorder_is_read_entity_by_entity_thinned_in_the_entitys_unit(
    hass: HomeAssistant, freezer: Any
) -> None:
    """I14.19: the backfill reads each entity on its own, without its attributes — a signal's
    unit is its entity's now — and keeps a number only past its band: a flow jittering by
    0.01 °F every 10 s for two hours, in °F, comes back in °C and as a handful of samples."""
    start = datetime(2026, 1, 10, tzinfo=UTC)
    freezer.move_to(start)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    fahrenheit = {"unit_of_measurement": "°F", "device_class": "temperature"}
    flow = boiler.entity(Signal.FLOW)
    hass.states.async_set(boiler.entity(Signal.FLAME), "off")
    for step in range(2 * 360):  # every 10 s for two hours: 113.00 °F ± 0.01
        hass.states.async_set(flow, f"{113 + (step % 3 - 1) / 100:.2f}", fahrenheit)
        freezer.tick(timedelta(seconds=10))
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"signals": boiler.mapping()},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    series = entry.runtime_data.history.signals[Signal.FLOW]
    values = [s.value for s in series if s.value is not None]
    assert values
    assert all(v == pytest.approx(45.0, abs=0.1) for v in values)  # 113 °F
    assert len(series) < 10  # not 720
