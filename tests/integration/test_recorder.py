"""The history rebuilt from Home Assistant's own recorder, not a stand-in for it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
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


# --- the history's copy (a cache of what the recorder holds) ---------------------------------

COPY_SIGNALS = (Signal.FLAME, Signal.FLOW, Signal.PRESSURE)


def _copy_key(entry: MockConfigEntry) -> str:
    return f"{DOMAIN}.{entry.entry_id}.history"


def _copy_entry(boiler: FakeBoiler) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )


def _step(boiler: FakeBoiler, freezer: Any, first: int, count: int) -> None:
    """Five-minute steps: the flame on one step in three; the flow creeping up by 0.04 °C and
    the pressure by 0.01 bar — each under its band, so which samples are kept depends on the
    last one kept (I14.19) — then falling back."""
    for k in range(first, first + count):
        boiler.set_many(
            {
                Signal.FLAME: k % 3 == 0,
                Signal.FLOW: round(40.0 + 0.04 * (k % 50), 2),
                Signal.PRESSURE: round(1.5 + 0.01 * (k % 7), 2),
            }
        )
        freezer.tick(timedelta(minutes=5))


def _samples(entry: MockConfigEntry) -> dict[str, list[tuple[float, Any]]]:
    from custom_components.vtherm_smart_boiler.core.history_store import named_series

    history = entry.runtime_data.history
    return {
        name: [(s.t, s.value) for s in series] for name, series in named_series(history).items()
    }


async def _set_up_again(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await async_wait_recording_done(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_the_history_from_its_copy_and_the_gap_equals_a_full_read(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """Home Assistant's recorder itself: a day of a boiler, read in full at the first setup, then
    followed live; the copy written at the unload (an options save reloads the entry); more
    recorded meanwhile. Set up again, the history comes from the copy and the recorder since its
    end — a few rows, not the day — and equals, sample for sample, the history a full read gives
    (the copy removed): the bands carry on across the copy's end as in one read."""
    freezer.move_to(datetime(2026, 1, 10, tzinfo=UTC))
    boiler = FakeBoiler(hass, COPY_SIGNALS)
    _step(boiler, freezer, 0, 300)  # 25 hours
    entry = _copy_entry(boiler)
    entry.add_to_hass(hass)
    await _set_up_again(hass, entry)
    first = entry.runtime_data.start_read
    assert first["copy_used"] is False
    assert first["copy_not_used_because"] == "no copy yet"
    assert first["rows_total"] > 600
    assert _copy_key(entry) in hass_storage  # written after the full read
    _step(boiler, freezer, 300, 30)  # followed live
    assert await hass.config_entries.async_unload(entry.entry_id)
    cut = hass_storage[_copy_key(entry)]["data"]["cut"]
    # Half a second before the whole second: a row at the gap's start itself is one the
    # recorder's read gives neither before nor after it — a state set as the unload ran.
    assert cut == int(dt_util.utcnow().timestamp()) - 0.5
    _step(boiler, freezer, 330, 20)  # recorded while the entry is unloaded
    await _set_up_again(hass, entry)
    from_copy = _samples(entry)
    read = entry.runtime_data.start_read
    assert read["copy_used"] is True
    assert read["recorder_read_from"] == cut
    assert read["rows_total"] <= 3 * 21  # the gap: each entity's state then and 20 steps
    assert await hass.config_entries.async_unload(entry.entry_id)
    del hass_storage[_copy_key(entry)]
    await _set_up_again(hass, entry)
    assert entry.runtime_data.start_read["copy_used"] is False
    full = _samples(entry)
    assert len(full[f"signal.{Signal.FLOW.value}"]) > 50
    assert from_copy == full


async def test_after_a_restart_the_copy_and_the_gap_equal_a_full_read(
    hass: HomeAssistant, freezer: Any, hass_storage: dict[str, Any]
) -> None:
    """P-95 across the copy: Home Assistant stopped (the copy and the last-run record written at
    the stop), down an hour, then started — writing every state again before the plugin's setup.
    From the copy and the gap the history is unknown from the stop to the setup and known again
    from the setup, as a full read has it; the two are the same, sample for sample."""
    from custom_components.vtherm_smart_boiler.coordinator import RUN_KEY

    freezer.move_to(datetime(2026, 1, 10, tzinfo=UTC))
    boiler = FakeBoiler(hass, COPY_SIGNALS)
    _step(boiler, freezer, 0, 200)
    entry = _copy_entry(boiler)
    entry.add_to_hass(hass)
    await _set_up_again(hass, entry)
    _step(boiler, freezer, 200, 10)
    stopped = dt_util.utcnow().timestamp()
    assert await hass.config_entries.async_unload(entry.entry_id)  # a clean stop
    hass.data[RUN_KEY] = "the next run"
    freezer.tick(timedelta(hours=1))  # down: nothing recorded
    for signal in COPY_SIGNALS:  # Home Assistant writes every state at its start
        state = hass.states.get(boiler.entity(signal))
        assert state is not None
        hass.states.async_set(state.entity_id, state.state, state.attributes, force_update=True)
    freezer.tick(30)
    setup_at = dt_util.utcnow().timestamp()
    await _set_up_again(hass, entry)
    assert entry.runtime_data.down[-1] == (stopped, setup_at)
    assert entry.runtime_data.start_read["copy_used"] is True
    from_copy = _samples(entry)
    flame = from_copy[f"signal.{Signal.FLAME.value}"]
    assert (stopped, None) in flame
    assert [t for t, _value in flame if stopped < t < setup_at] == []  # unknown until the setup
    assert flame[-1][0] == setup_at
    assert await hass.config_entries.async_unload(entry.entry_id)
    del hass_storage[_copy_key(entry)]
    await _set_up_again(hass, entry)
    assert entry.runtime_data.start_read["copy_used"] is False
    assert from_copy == _samples(entry)
