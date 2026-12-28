"""Setup, unload and reload; missing and stale data; replayed history through the entities."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from custom_components.boiler_sim.profiles import BOILERS, HOUSES, radiator_zones
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vtherm_smart_boiler.const import DOMAIN, SUMMARY_SECONDS
from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.core.signals import Signal
from sim.simulator import DAY, Scenario, daily_cycle, simulate

from .harness import (
    BOILER_ENTITIES,
    WEATHER_ENTITY,
    FakeBoiler,
    FakeForecasts,
    FakeZones,
    analyse_now,
    analysis_idle,
    apply_event,
    left_control_store,
    replay_events,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

MAIN = (
    Signal.FLAME,
    Signal.FLOW,
    Signal.RETURN,
    Signal.MODULATION,
    Signal.DHW_ACTIVE,
    Signal.PRESSURE,
)


def entry_for(boiler: FakeBoiler, zones: FakeZones | None = None, **extra) -> MockConfigEntry:
    """The entry for ``boiler``; ``zones``' rooms are VT's (I12.11): nothing of them is stored."""
    options = {
        "signals": {s.value: boiler.entity(s) for s in boiler.signals},
        "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0},
    } | extra
    return MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)


async def setup(hass: HomeAssistant, entry: MockConfigEntry, *, background: bool = True) -> None:
    """Set the entry up and, by default, let the recorder read and the first analysis that
    setup starts in the background finish: an analysis the test asks for while that one runs
    would be skipped — only one runs at a time — and the test would depend on the machine's
    speed (Z1). ``background=False``: a test that holds that work on purpose."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=background)


def entity_id(hass: HomeAssistant, entry: MockConfigEntry, domain: str, key: str) -> str:
    """One of the plugin's entities."""
    registry = er.async_get(hass)
    found = registry.async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")
    assert found is not None, key
    return found


async def test_setup_creates_entities_and_reads_signals(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    boiler = FakeBoiler(hass, MAIN)
    boiler.set_many(
        {
            Signal.FLAME: True,
            Signal.FLOW: 45.0,
            Signal.RETURN: 38.0,
            Signal.MODULATION: 30.0,
            Signal.DHW_ACTIVE: False,
            Signal.PRESSURE: 1.5,
        }
    )
    living = zones.add(
        "living",
        current_temperature=20.0,
        temperature=21.0,
        hvac_action="heating",
        valve_open_percent=70,
        on_percent=0.7,
    )
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    connection = hass.states.get(entity_id(hass, entry, "binary_sensor", "connection"))
    assert connection is not None
    assert connection.state == "on"
    registry = er.async_get(hass)
    critical = hass.states.get(entity_id(hass, entry, "sensor", "critical_zone_main"))
    assert critical is not None
    assert critical.attributes["zone"] == living
    high = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_pressure_high"))
    assert high is not None
    assert high.state == "off"
    # Y1: no "add water" threshold by default — no low-pressure alarm at all.
    unique = {
        e.unique_id for e in registry.entities.values() if e.config_entry_id == entry.entry_id
    }
    assert f"{entry.entry_id}_alarm_pressure_low" not in unique
    # no return mapped would mean no condensing sensor; here it exists
    entity_id(hass, entry, "sensor", "condensing_share")


async def test_feature_entities_follow_the_mapping(hass: HomeAssistant) -> None:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    registry = er.async_get(hass)
    unique = {
        e.unique_id for e in registry.entities.values() if e.config_entry_id == entry.entry_id
    }
    assert f"{entry.entry_id}_condensing_share" not in unique
    assert f"{entry.entry_id}_alarm_pressure_low" not in unique
    assert f"{entry.entry_id}_verdict" in unique


async def test_unload_and_reload(hass: HomeAssistant) -> None:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is not coordinator
    assert coordinator._unsubs == []  # the old instance left nothing running
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    boiler.set(Signal.FLOW, 40.0)  # no listener left to react
    await hass.async_block_till_done()


async def test_an_unload_leaves_no_listener_on_the_bus(
    hass: HomeAssistant, freezer, zones: FakeZones
) -> None:
    """P-123: after a setup, a reload and an unload, Home Assistant's bus holds exactly the
    listeners it held before the setup — per event type, none left behind by the plugin (its
    state trackers, its start and stop hooks, its entities'). The platforms' own components are
    set up first: Home Assistant keeps their listeners for good, whoever loaded them. A store's
    save still pending at the unload — the plugin's, or Home Assistant's own for its entries
    and entities — holds Home Assistant's final-write hook until it is written: the clock is
    moved past every such delay first."""
    from homeassistant.setup import async_setup_component
    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler import PLATFORMS

    async def saves_written() -> None:
        for _ in range(2):  # the delayed saves, then what their writing leaves
            freezer.tick(timedelta(hours=1))
            async_fire_time_changed(hass, dt_util.utcnow())
            await hass.async_block_till_done()

    for platform in PLATFORMS:
        assert await async_setup_component(hass, platform, {})
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    zones.add("living", hvac_action="heating", valve_open_percent=60)
    await saves_written()
    before = dict(hass.bus.async_listeners())
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    assert dict(hass.bus.async_listeners()) != before  # the plugin listens while it runs
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await saves_written()
    assert dict(hass.bus.async_listeners()) == before


async def test_a_second_entry_beside_a_running_one_fails_the_test(hass: HomeAssistant) -> None:
    """P-125, T11: the tests' guard (``tests/integration/conftest.py``) stops a test that sets
    up a second entry of this single-entry integration beside one that runs; once the first is
    unloaded, the second sets up."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    first = entry_for(boiler)
    await setup(hass, first)
    second = entry_for(boiler)
    second.add_to_hass(hass)
    with pytest.raises(AssertionError, match="single-entry"):
        await hass.config_entries.async_setup(second.entry_id)
    assert await hass.config_entries.async_unload(first.entry_id)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert second.state is ConfigEntryState.LOADED


async def test_only_an_options_change_reloads_the_entry(hass: HomeAssistant) -> None:
    """P73: a reload hands control back and starts a new session — a new title or preference
    must not cause one."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    hass.config_entries.async_update_entry(entry, title="Boiler in the cellar")
    await hass.async_block_till_done()
    assert entry.runtime_data is coordinator
    # H7: the level of detail changes only what the options show.
    hass.config_entries.async_update_entry(entry, options={**entry.options, "level": "advanced"})
    await hass.async_block_till_done()
    assert entry.runtime_data is coordinator
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "weather": "weather.home"}
    )
    await hass.async_block_till_done()
    assert entry.runtime_data is not coordinator


def test_changing_attributes_stay_out_of_the_recorder() -> None:
    """P33: attributes that change with every update would fill the database."""
    from custom_components.vtherm_smart_boiler.binary_sensor import (
        AlarmSensor,
        OutdoorSensorProblem,
    )
    from custom_components.vtherm_smart_boiler.sensor import (
        BoilerSensor,
        ControlSetpointSensor,
        ControlStateSensor,
        CriticalZoneSensor,
        CurveWaterNowSensor,
    )

    for cls, changing in (
        (
            ControlStateSensor,
            {
                "reasons",
                "target",
                "heating_on",
                "unknown_zones",
                "comfort_correction",
                "activation_at",
                "curve_outdoor_now",  # I15.2: followed at every step, control off too
            },
        ),
        (ControlSetpointSensor, {"requested", "read_back", "last_change"}),
        (CurveWaterNowSensor, {"outdoor", "comfort_correction"}),  # I20.9
        (CriticalZoneSensor, {"demand", "deficit"}),
        (BoilerSensor, {"reasons", "breaks", "temperature", "deficit", "contributions"}),
        (OutdoorSensorProblem, {"mean_difference"}),
    ):
        assert changing <= cls._unrecorded_attributes, cls.__name__
    # P-72: the continuous values are no attributes at all any more; the diagnostics keep them.
    assert not AlarmSensor._unrecorded_attributes & {"excess", "value"}


async def test_what_changes_often_is_saved_slowly_a_latch_soon(hass: HomeAssistant) -> None:
    """P33: what is recomputed at every update — the long-run counts, the day summaries — must
    not rewrite the store every two minutes; what control needs kept is not held back by it."""
    from custom_components.vtherm_smart_boiler.coordinator import (
        SAVE_DELAY_S,
        SLOW_SAVE_DELAY_S,
    )

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    delays: list[float] = []
    coordinator._store.async_delay_save = lambda _data, delay: delays.append(delay)
    coordinator._save_due = None
    coordinator.schedule_save(SLOW_SAVE_DELAY_S)
    coordinator.schedule_save(SLOW_SAVE_DELAY_S)  # one pending already
    coordinator.schedule_save()  # sooner: brought forward
    coordinator.schedule_save(SLOW_SAVE_DELAY_S)  # later than the pending one: nothing
    assert delays == [SLOW_SAVE_DELAY_S, SAVE_DELAY_S]


async def test_the_recorder_backfill_runs_after_setup_and_goes_before_live_samples(
    hass: HomeAssistant, freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P34, P109: eight days of history are read after setup, in the background, with named
    arguments, and turned into samples off the event loop; they go before the samples recorded
    live meanwhile."""
    import asyncio

    from homeassistant.core import State
    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    now = dt_util.utcnow()
    release = asyncio.Event()
    asked: list[dict] = []

    def significant_states(hass, start_time, *, end_time=None, entity_ids=None, filters=None,
                           include_start_time_state=True, significant_changes_only=True,
                           minimal_response=False, no_attributes=False):  # fmt: skip
        asked.append(
            {
                "entity_ids": entity_ids,
                "significant": significant_changes_only,
                "attributes": not no_attributes,
                "start": start_time.timestamp(),
                "state_at_start": include_start_time_state,
            }
        )
        flow = boiler.entity(Signal.FLOW)
        unit = {"unit_of_measurement": "°C"}
        return {
            flow: [
                State(flow, "30.0", unit, last_updated=now - timedelta(days=2)),
                State(flow, "40.0", unit, last_updated=now - timedelta(days=1)),
            ]
        }

    class Recorder:
        async def async_add_executor_job(self, target, *args):
            await release.wait()
            return await hass.async_add_executor_job(target, *args)

    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: Recorder())
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: significant_states)
    hass.config.components.add("recorder")
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    entry = entry_for(boiler)
    await setup(hass, entry, background=False)  # does not wait for the recorder
    assert entry.state is ConfigEntryState.LOADED
    history = entry.runtime_data.history.signals[Signal.FLOW]
    assert [s.value for s in history] == [45.0]
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [s.value for s in history] == [30.0, 40.0, 45.0]
    watched = list(entry.runtime_data.config.watched_entities)
    t = now.timestamp()
    plain = {"significant": False, "attributes": False}  # every change, no attributes (I14.19)
    # The newest day first, one entity a query, each from its state at the day's start.
    recent = [
        {"entity_ids": [e], **plain, "start": t - DAY, "state_at_start": True} for e in watched
    ]
    assert asked[: len(watched)] == recent
    # Then the whole window, an entity-day at a time: the first day from each entity's state
    # at the window's start, every later day from just before its start (a row on the edge is
    # read once).
    window = [
        {
            "entity_ids": [e],
            **plain,
            "start": pytest.approx(t - 8 * DAY + day * DAY - (0 if day == 0 else 0.001)),
            "state_at_start": day == 0,
        }
        for e in watched
        for day in range(8)
    ]
    assert asked[len(watched) : 9 * len(watched)] == window
    # Then older days, the flame first, as far as the recorder reaches (no flame there: it
    # stops at once).
    older = asked[9 * len(watched) :]
    assert [query["entity_ids"] for query in older] == [[boiler.entity(Signal.FLAME)]]


async def test_no_recorder_query_asks_for_vts_climates(
    hass: HomeAssistant, freezer, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I12.7b (the user's decision of 2026-11-25): the rooms' past is no longer rebuilt from the
    recorder's records of VT's climates — neither the rolling eight days nor the older days the
    day summaries are built from ask for them. A room enters the history from the plugin's own
    read through ``vtherm_api`` at the first refresh; without a helper (monitoring only) no
    helper is asked for either. Negative: a climate state the recorder would give is not there."""
    from homeassistant.core import State
    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    now = dt_util.utcnow()
    living = zones.add("living", current_temperature=20.5, temperature=21.0, hvac_action="heating")
    asked: list[tuple[bool, list[str]]] = []

    def significant_states(hass, start_time, *, end_time=None, entity_ids=None, **_kwargs):
        asked.append((end_time is None, list(entity_ids)))
        if start_time < now - timedelta(days=12):
            return {}  # the recorder reaches no further back
        flame = boiler.entity(Signal.FLAME)
        climate = {"current_temperature": 18.0, "hvac_action": "heating", "is_ready": True}
        return {
            flame: [State(flame, "off", {}, last_updated=start_time)],
            living: [State(living, "heat", climate, last_updated=start_time)],
        }

    class Recorder:
        async def async_add_executor_job(self, target, *args):
            return await hass.async_add_executor_job(target, *args)

    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: Recorder())
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: significant_states)
    hass.config.components.add("recorder")
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 45.0})
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    assert {rolling for rolling, _ids in asked} == {True, False}  # both kinds of query ran
    assert all(living not in ids for _rolling, ids in asked)
    assert all(not any(e.startswith("input_boolean.") for e in ids) for _rolling, ids in asked)
    zone = entry.runtime_data.history.zones[living]
    assert [(s.t, s.value) for s in zone.temperature] == [(now.timestamp(), 20.5)]
    assert [s.value for s in zone.calling] == [True]


async def test_the_rooms_history_survives_a_restart_and_goes_with_the_entry(
    hass: HomeAssistant, freezer, hass_storage: dict[str, Any], zones: FakeZones
) -> None:
    """I12.7b: each room as read at every refresh goes into the history by its changes only; the
    rooms' store keeps it, written at the stop; read back at the next start, it is unknown from
    that write until the room is read again. The store goes with the entry."""
    from custom_components.vtherm_smart_boiler.core.series import Series

    def samples(series: Series[Any]) -> list[tuple[float, Any]]:
        return [(s.t, s.value) for s in series]

    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    t0 = datetime(2026, 1, 10, 12, tzinfo=UTC).timestamp()
    living = zones.add("living", current_temperature=20.5, temperature=21.0, hvac_action="heating")
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 45.0})
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    freezer.tick(timedelta(minutes=5))
    zones.set("living", current_temperature=20.8, temperature=21.0, hvac_action="idle")
    await coordinator.async_refresh()
    await coordinator.async_refresh()  # nothing changed: nothing added
    zone = coordinator.history.zones[living]
    assert samples(zone.temperature) == [(t0, 20.5), (t0 + 300, 20.8)]
    assert samples(zone.target) == [(t0, 21.0)]
    assert samples(zone.calling) == [(t0, True), (t0 + 300, False)]
    freezer.tick(timedelta(minutes=1))
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    key = f"{DOMAIN}.{entry.entry_id}.rooms"
    stored = hass_storage[key]["data"]
    assert stored["saved_at"] == t0 + 360
    assert set(stored["zones"]) == {living}
    freezer.tick(timedelta(hours=1))  # an hour down
    zones.set("living", current_temperature=19.0, temperature=21.0, hvac_action="heating")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    zone = entry.runtime_data.history.zones[living]
    back = t0 + 360 + 3600
    assert samples(zone.temperature) == [(t0, 20.5), (t0 + 300, 20.8), (t0 + 360, None),
                                         (back, 19.0)]  # fmt: skip
    assert samples(zone.target) == [(t0, 21.0), (t0 + 360, None), (back, 21.0)]
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_the_rooms_store_is_written_half_an_hour_late_and_keeps_eight_days(
    hass: HomeAssistant,
    freezer,
    hass_storage: dict[str, Any],
    zones: FakeZones,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """I12.7b: a change of a room schedules one write of the rooms' store, half an hour later —
    later changes do not put it off, nor schedule another while it waits. What is read back
    reaches eight days back, the value holding then included; an unreadable series is left out,
    the rest kept; a store that says not when it was written is ignored."""
    from homeassistant.helpers.storage import Store

    from custom_components.vtherm_smart_boiler.coordinator import ROOMS_SAVE_DELAY_S

    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    now = datetime(2026, 1, 10, 12, tzinfo=UTC).timestamp()
    living = zones.add("living", current_temperature=20.0, temperature=21.0)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 45.0})
    entry = entry_for(boiler, zones)
    key = f"{DOMAIN}.{entry.entry_id}.rooms"
    first = round(now - 10 * DAY)
    temperature = f"{first}:18.0,{DAY:.0f}:18.5,{7 * DAY:.0f}:19.0"  # 10, 9 and 2 days ago
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "saved_at": now - DAY,
            "zones": {living: {"temperature": temperature, "target": "x:21"}},
        },
    }
    delays: list[float] = []
    delay_save = Store.async_delay_save

    def recorded(store: Store[Any], data_func: Any, delay: float = 0) -> None:
        if store.key == key:
            delays.append(delay)
        delay_save(store, data_func, delay)

    monkeypatch.setattr(Store, "async_delay_save", recorded)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    zone = coordinator.history.zones[living]
    assert [(s.t, s.value) for s in zone.temperature] == [
        (now - 9 * DAY, 18.5),
        (now - 2 * DAY, 19.0),
        (now - DAY, None),
        (now, 20.0),
    ]
    assert [s.value for s in zone.target] == [21.0]  # the damaged series left out
    assert delays == [ROOMS_SAVE_DELAY_S]  # the first read's change
    for degrees in (20.3, 20.6):
        freezer.tick(timedelta(minutes=1))
        zones.set("living", current_temperature=degrees, temperature=21.0)
        await coordinator.async_refresh()
    assert delays == [ROOMS_SAVE_DELAY_S]  # one write pending: none more
    freezer.tick(timedelta(seconds=ROOMS_SAVE_DELAY_S))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass_storage[key]["data"]["saved_at"] > now
    zones.set("living", current_temperature=20.9, temperature=21.0)
    await coordinator.async_refresh()
    assert delays == [ROOMS_SAVE_DELAY_S] * 2  # written: the next change schedules another
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    hass_storage[key]["data"].pop("saved_at")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    zone = entry.runtime_data.history.zones[living]
    assert [s.value for s in zone.temperature] == [20.9]  # nothing read back


async def test_no_day_is_kept_before_the_history_is_back(
    hass: HomeAssistant, freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """H8: an analysis that runs while a slow recorder is still being read sees only the hours
    since setup; a day it summarised then would be kept, a few hours of it, for a year."""
    import asyncio

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    release = asyncio.Event()

    async def slow_backfill(self: Any, now: float) -> None:
        await release.wait()

    monkeypatch.setattr(coordinator_module.SmartBoilerCoordinator, "_async_backfill", slow_backfill)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry, background=False)
    coordinator = entry.runtime_data
    freezer.tick(timedelta(days=1))  # a whole day since setup: a day to summarise
    boiler.set(Signal.FLAME, True)
    await hass.async_block_till_done()
    await analyse_now(coordinator)
    assert coordinator.analysis is not None
    assert coordinator.daily == {}  # nothing kept while the history is not back
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    await analyse_now(coordinator)
    assert coordinator.daily  # kept once it is


async def test_a_slow_analysis_does_not_set_the_quick_path_back(
    hass: HomeAssistant, freezer, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The analysis runs for a while in the executor; what it publishes is computed when it
    ends, not when it began — else a flow gone stale meanwhile would read as fresh again."""
    import threading

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    zones.add("living", hvac_action="heating", valve_open_percent=50)
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    # The flow's age limit taken as earned — the user sets none (I15.4).
    monkeypatch.setattr(coordinator, "max_age", {Signal.FLOW: 1800.0}.get)
    connection_id = entity_id(hass, entry, "binary_sensor", "connection")
    assert hass.states.get(connection_id).state == "on"
    release = threading.Event()
    real = coordinator_module.analyse

    def slow(*args):
        release.wait(10)
        return real(*args)

    monkeypatch.setattr(coordinator_module, "analyse", slow)
    task = hass.async_create_task(coordinator.async_run_analysis())
    await asyncio.sleep(0)
    freezer.tick(timedelta(hours=1))
    zones.set("living", hvac_action="heating", valve_open_percent=50)
    await coordinator.async_refresh()
    assert hass.states.get(connection_id).state == "off"  # the flow is stale now
    release.set()
    await task
    await hass.async_block_till_done()
    assert hass.states.get(connection_id).state == "off"
    assert hass.states.get(connection_id).attributes["problems"] == ["flow"]


async def test_entities_the_options_no_longer_create_are_removed(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """P39: a circuit taken out of the options takes its entities with it; an entity the user
    disabled stays disabled, not removed."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    zones.add("living")
    entry = entry_for(
        boiler, zones, circuits=[{"id": "main"}, {"id": "circuit_2", "control": "separate"}]
    )
    options = dict(entry.options)
    options["zones"] = [{"entity_id": zones.entities["living"], "circuit": "main"}]
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    await setup(hass, entry)
    registry = er.async_get(hass)
    gone = entity_id(hass, entry, "sensor", "critical_zone_circuit_2")
    disabled = entity_id(hass, entry, "sensor", "critical_zone_main")
    registry.async_update_entity(disabled, disabled_by=er.RegistryEntryDisabler.USER)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "circuits": [entry.options["circuits"][0]]}
    )
    await hass.async_block_till_done()
    assert registry.async_get(gone) is None
    assert registry.async_get(disabled) is not None


def count_setups(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every setup of the plugin's entry from now on: a reload is one more."""
    import custom_components.vtherm_smart_boiler as plugin

    setups: list[str] = []
    real = plugin.async_setup_entry

    async def counted(hass: HomeAssistant, entry: Any) -> bool:
        setups.append(entry.entry_id)
        return await real(hass, entry)

    monkeypatch.setattr(plugin, "async_setup_entry", counted)
    return setups


async def test_a_renamed_entity_is_followed(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-19 (follow, provisional, K4): a VT climate and a boiler signal renamed in Home
    Assistant at once — as renaming their device does: the options hold the new entity IDs
    after one reload, as any options save; and the new IDs are followed from then on."""
    registry = er.async_get(hass)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    flow = registry.async_get_or_create(
        "sensor", "fake_boiler", "flow", suggested_object_id="fake_boiler_flow"
    )
    assert flow.entity_id == boiler.entity(Signal.FLOW)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    living = zones.add("living")
    # I12.11: the only circuit lists no room, only its emitter lists — here the living room's.
    entry = entry_for(boiler, zones, circuits=[{"id": "main", "convectors": [living]}])
    await setup(hass, entry)
    setups = count_setups(monkeypatch)
    registry.async_update_entity(living, new_entity_id="climate.lounge")
    registry.async_update_entity(flow.entity_id, new_entity_id="sensor.boiler_flow")
    await hass.async_block_till_done()
    assert entry.options["circuits"][0]["convectors"] == ["climate.lounge"]
    assert entry.options["signals"]["flow"] == "sensor.boiler_flow"
    assert setups == [entry.entry_id]  # one reload
    assert entry.state is ConfigEntryState.LOADED
    registry.async_update_entity("climate.lounge", new_entity_id="climate.salon")
    await hass.async_block_till_done()
    assert entry.options["circuits"][0]["convectors"] == ["climate.salon"]
    assert len(setups) == 2


@pytest.mark.parametrize("change", ["rename", "remove"])
async def test_a_registry_change_during_setup_is_followed(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    """PB-55: the registry follower is registered last, so a rename or removal reaching Home
    Assistant while the entry was set up was never followed nor reported — the options kept an
    ID no longer in the registry. Found at the end of setup now: a rename followed (one more
    setup), a removal reported. Negative: a named entity outside the registry (the fire
    signal's plain state) changes nothing."""
    from homeassistant.helpers import issue_registry as ir

    registry = er.async_get(hass)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    flow = registry.async_get_or_create(
        "sensor", "fake_boiler", "flow", suggested_object_id="fake_boiler_flow"
    )
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    real = SmartBoilerCoordinator.async_load_texts
    done: list[bool] = []

    async def meanwhile(self: Any) -> None:
        if not done:  # the first setup only
            done.append(True)
            if change == "rename":
                registry.async_update_entity(flow.entity_id, new_entity_id="sensor.boiler_flow")
            else:
                registry.async_remove(flow.entity_id)
        await real(self)

    monkeypatch.setattr(SmartBoilerCoordinator, "async_load_texts", meanwhile)
    setups = count_setups(monkeypatch)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    # 3.3c: nothing followed before the setup has returned — a reload begun earlier made the
    # setup read as failed now and then.
    assert entry.options["signals"]["flow"] == flow.entity_id
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    removed = ir.async_get(hass).async_get_issue(
        DOMAIN, f"entity_removed_{entry.entry_id}_{flow.entity_id}"
    )
    if change == "rename":
        assert entry.options["signals"]["flow"] == "sensor.boiler_flow"
        assert len(setups) == 2  # the reload the options' save starts
        assert removed is None
    else:
        assert entry.options["signals"]["flow"] == flow.entity_id
        assert len(setups) == 1
        assert removed is not None
    assert entry.options["signals"]["flame"] == boiler.entity(Signal.FLAME)
    other = ir.async_get(hass).async_get_issue(
        DOMAIN, f"entity_removed_{entry.entry_id}_{boiler.entity(Signal.FLAME)}"
    )
    assert other is None


@pytest.mark.parametrize("record", [True, False], ids=["setup_record", "no_setup_record"])
async def test_a_rename_during_a_reload_is_followed_once_it_has_returned(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, record: bool
) -> None:
    """3.3c (PB-55): a rename reaching Home Assistant while the entry is set up again — the
    integration itself already set up — is followed only after that setup has returned to its
    caller, which so reads it as loaded; then once: one more setup. Also where Home Assistant's
    record of integrations being set up is not found (another version): the entry's own state
    is then the last step waited for."""
    import homeassistant.setup as ha_setup

    registry = er.async_get(hass)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    flow = registry.async_get_or_create(
        "sensor", "fake_boiler", "flow", suggested_object_id="fake_boiler_flow"
    )
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    real = SmartBoilerCoordinator.async_load_texts
    done: list[bool] = []

    async def meanwhile(self: Any) -> None:
        if not done:
            done.append(True)
            registry.async_update_entity(flow.entity_id, new_entity_id="sensor.boiler_flow")
        await real(self)

    monkeypatch.setattr(SmartBoilerCoordinator, "async_load_texts", meanwhile)
    if not record:
        monkeypatch.delattr(ha_setup, "_DATA_SETUP")
    setups = count_setups(monkeypatch)
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.options["signals"]["flow"] == flow.entity_id  # not yet
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options["signals"]["flow"] == "sensor.boiler_flow"
    assert len(setups) == 2  # the reload asked for, then the one the options' save starts
    assert entry.state is ConfigEntryState.LOADED


async def test_other_registry_changes_are_not_followed(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negatives: an entity the options do not name renamed or removed, and a named entity
    changed in anything but its ID (its name, disabled or not), change nothing: no reload, no
    issue."""
    from homeassistant.helpers import issue_registry as ir

    registry = er.async_get(hass)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    living = zones.add("living")
    other = registry.async_get_or_create("sensor", "fake", "other")
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    options = dict(entry.options)
    setups = count_setups(monkeypatch)
    registry.async_update_entity(other.entity_id, new_entity_id="sensor.renamed_other")
    registry.async_update_entity(living, name="Living room")
    registry.async_remove("sensor.renamed_other")
    await hass.async_block_till_done()
    assert dict(entry.options) == options
    assert setups == []
    assert not [i for (d, i) in ir.async_get(hass).issues if d == DOMAIN and "removed" in i]


async def test_a_removed_entity_raises_a_repair_issue(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """P-19: an entity the options name removed from Home Assistant — a VT thermostat deleted —
    raises a repair issue naming the fields and the entity: a warning, not fixable, kept across
    restarts; the plugin goes on without it. Back in the registry, the issue goes; so does it
    once the options no longer name the entity."""
    from homeassistant.helpers import issue_registry as ir

    registry = er.async_get(hass)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    living = zones.add("living")
    bedroom = zones.add("bedroom")
    # I12.11: the only circuit names its rooms in its emitter lists only.
    entry = entry_for(boiler, zones, circuits=[{"id": "main", "convectors": [living, bedroom]}])
    await setup(hass, entry)
    issue_id = f"entity_removed_{entry.entry_id}_{living}"

    def remove(entity: str) -> None:  # as a VT thermostat deleted: its state goes with it
        registry.async_remove(entity)
        hass.states.async_remove(entity)

    remove(living)
    await hass.async_block_till_done()
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_key == "entity_removed"
    assert issue.severity is ir.IssueSeverity.WARNING
    assert not issue.is_fixable
    assert issue.is_persistent
    assert issue.translation_placeholders == {
        "field": "zones",
        "entity": living,
    }
    assert entry.state is ConfigEntryState.LOADED  # goes on without it
    zones.add("living")  # the same thermostat registered again
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    gone = f"entity_removed_{entry.entry_id}_{bedroom}"
    remove(bedroom)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, gone) is not None
    circuits = [{**entry.options["circuits"][0], "convectors": [living]}]
    hass.config_entries.async_update_entry(entry, options={**entry.options, "circuits": circuits})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, gone) is None  # no longer named
    remove(living)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None  # with the entry


async def test_the_zones_entities_from_before_leave_the_registry(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I8.1d: the per-zone entities up to 0.2 — heat reaching the zone, the emitter power factor,
    under either key — are no longer created and go at the next setup."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    living = zones.add("living")
    entry = entry_for(boiler, zones)
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    key = registry.async_get(living).id
    old = [
        registry.async_get_or_create(
            domain, DOMAIN, f"{entry.entry_id}_{name}_{zone}", config_entry=entry
        ).entity_id
        for domain, name, zone in (
            ("binary_sensor", "hot_water", living),
            ("binary_sensor", "hot_water", key),
            ("sensor", "emitter_power_factor", key),
        )
    ]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert all(registry.async_get(entity) is None for entity in old)
    assert entity_id(hass, entry, "binary_sensor", "connection")


async def test_a_store_with_broken_fields_still_loads(
    hass: HomeAssistant, hass_storage: dict[str, Any], zones: FakeZones
) -> None:
    """P66: a broken field is skipped, not the whole store. The monitoring start is the entry's
    creation (V1, R6): a broken stored start no longer starts it again — here the entry was just
    created, so it is about now."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    living = zones.add("living")
    entry = entry_for(boiler, zones)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {
            "monitoring_since": "long ago",
            "factors": {living: {"value": "high"}, "climate.gone": 3},  # before I8.2: ignored
            "measured": ["not", "a", "mapping"],
            "control": {},
        },
    }
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.monitoring_since == pytest.approx(
        datetime.now(UTC).timestamp(), abs=60
    )


async def test_a_store_that_is_not_a_mapping_is_ignored(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    zones: FakeZones,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Stored data of another shape starts from the defaults, with a warning. The monitoring
    start is the entry's creation, not restarted by the loss (V1, R6): about now, as the entry
    was just created."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler, zones)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": ["not", "a", "mapping"],
    }
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert "Ignoring stored data that is not a mapping" in caplog.text
    assert entry.runtime_data.monitoring_since == pytest.approx(
        datetime.now(UTC).timestamp(), abs=60
    )


async def test_a_stopped_installation_writes_nothing_more(
    hass: HomeAssistant, hass_storage: dict[str, Any], zones: FakeZones
) -> None:
    """P66: after a reload the old installation's analysis may still end; it must not write
    over the store of the new one."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    old = entry.runtime_data
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    old.monitoring_since = 0.0  # what the old one would write
    old.schedule_save()
    await analyse_now(old)
    async_fire_time_changed(hass, datetime.now(UTC) + timedelta(minutes=20))  # past any delay
    await hass.async_block_till_done()
    assert hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]["monitoring_since"] != 0.0


async def test_an_entry_from_before_drops_the_options_that_are_gone(
    hass: HomeAssistant,
) -> None:
    """P71: an entry migration: options removed in 0.2.1 (anti-cycling, the daily cap, the
    summer threshold) leave the stored options."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    old_control = {
        "write_path": "entity",
        "min_burn_min": 5,
        "min_pause_min": 10,
        "daily_cap": 100,
        "cap_reaction": "hand_back",
        "summer_threshold": 16,
        "max_starts_per_hour": 4,
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={**entry.options, "control": old_control},
        version=1,
        minor_version=1,
    )
    await left_control_store(hass, entry)
    await setup(hass, entry)
    assert entry.minor_version == 36
    # Minor version 3 (X6): the lowest water temperature 0.2.1 used, kept.
    assert entry.options["control"] == {
        "write_path": "entity",
        "hard_min": 25.0,
        "comfort_correction": False,  # what it ran with, stored (G11 B)
        "curve": {"slope": 1.2, "shift": 0.0},  # I14.12 (29): never entered, the default
    }


@pytest.mark.parametrize(
    ("monitor", "threshold"),
    [
        ({"pressure_low_warning": 1.0, "pressure_low_alarm": 0.7}, None),  # 0.2.1's defaults
        ({"pressure_low_warning": 0.8, "pressure_low_alarm": 0.5}, 0.8),  # the warning, set
        ({"pressure_low_warning": 1.0, "pressure_low_alarm": 0.6}, 0.6),  # the alarm, set
        ({"pressure_low_warning": 0.8, "add_water_below": 1.2}, 1.2),  # already there: kept
        ({"pressure_low_warning": "broken"}, None),  # unreadable: nothing carried over
        ({}, None),
    ],
)
async def test_the_alarm_migration_moves_to_the_add_water_threshold(
    hass: HomeAssistant, monitor: dict[str, Any], threshold: float | None
) -> None:
    """Y1 (minor version 4; feeds P-124): 0.2.1's two low-pressure limits go; one stored other
    than its default — the warning, else the alarm — becomes the "add water" threshold (none at
    the defaults). Stored alarm reactions decision 7 no longer offers go, and one warning issue
    names those that were set to hand back; the ignored write's stays — offered again once the
    gateway's thermostat question allows it, informing until then (PB-72)."""
    from homeassistant.helpers import issue_registry as ir

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    options = dict(entry_for(boiler).options)
    options["monitor"] = {"monitoring_days": 7, **monitor}
    options["control"] = {
        "write_path": "opentherm_gw",
        "gateway_id": "gw",
        "topology": "gateway_standalone",
        "thermostat_kind": "none",
        "hard_min": 25.0,
        "alarm_reactions": {
            "pressure_low": "hand_back",
            "write_ignored": "hand_back",
            "frequent_starts": "info",
            "outside_change": "info",
        },
    }
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=3
    )
    entry.add_to_hass(hass)
    await left_control_store(hass, entry)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 36
    stored = entry.options["monitor"]
    assert "pressure_low_warning" not in stored
    assert "pressure_low_alarm" not in stored
    assert stored.get("add_water_below") == threshold
    assert "monitoring_days" not in stored  # I14.14: no field (minor version 27)
    # PB-72: stand-alone the ignored write's reaction is not offered, but kept: it informs.
    assert entry.options["control"]["alarm_reactions"] == {"write_ignored": "hand_back"}
    assert entry.runtime_data.config.control.reaction("write_ignored").value == "info"
    found = ir.async_get(hass).async_get_issue(DOMAIN, f"reactions_removed_{entry.entry_id}")
    assert found is not None
    assert found.translation_placeholders == {"alarms": "pressure_low"}
    assert found.severity is ir.IssueSeverity.WARNING


async def test_the_alarm_migration_keeps_an_offered_reaction_and_raises_no_issue(
    hass: HomeAssistant,
) -> None:
    """Negative: with a thermostat to take over, the ignored write's reaction is kept; reactions
    that were information only go without an issue."""
    from homeassistant.helpers import issue_registry as ir

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    options = dict(entry_for(boiler).options)
    options["control"] = {
        "write_path": "opentherm_gw",
        "gateway_id": "gw",
        "topology": "gateway_with_thermostat",
        "thermostat_kind": "opentherm",
        "hard_min": 25.0,
        "alarm_reactions": {"write_ignored": "hand_back", "low_flow": "info"},
    }
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=3
    )
    entry.add_to_hass(hass)
    await left_control_store(hass, entry)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 36
    assert entry.options["control"]["alarm_reactions"] == {"write_ignored": "hand_back"}
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"reactions_removed_{entry.entry_id}") is None


@pytest.mark.parametrize(
    ("control", "hard_min"),
    [
        ({"write_path": "opentherm_gw"}, 25.0),  # none stored: 0.2.1's floor, kept
        ({"write_path": "opentherm_gw", "hard_min": None}, 25.0),
        ({"write_path": "opentherm_gw", "hard_min": ""}, 25.0),
        ({"write_path": "opentherm_gw", "hard_min": 30}, 30),  # the user's own: unchanged
        ({"write_path": "opentherm_gw", "hard_min": 20.0}, 20.0),
        (None, None),  # no control section: no key
        ({}, None),  # an empty section: control not configured, nothing to keep
    ],
)
async def test_migration_keeps_the_floor_of_a_control_section_without_it(
    hass: HomeAssistant, control: dict[str, Any] | None, hard_min: float | None
) -> None:
    """Decision 2: the lowest water temperature's default becomes 20 °C; an entry of minor
    version 2 whose control section has none gets 25.0 written by the migration, so no
    installation's floor drops silently (provisional, K4). A value the user stored stays; an
    entry without control gets no key."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    options = dict(entry_for(boiler).options)
    if control is not None:
        options["control"] = control
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=2
    )
    entry.add_to_hass(hass)
    await left_control_store(hass, entry)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 36
    stored = entry.options.get("control")
    if hard_min is None:
        assert stored == control
    else:
        assert stored is not None
        assert stored["hard_min"] == hard_min


# P-124: one entry as each minor version stored it — 0.2.0's (1), then what each migration step
# made of it — and the options this version holds for all of them.
_GATEWAY = {
    "write_path": "opentherm_gw",
    "gateway_id": "gw",
    "topology": "gateway_with_thermostat",
    "thermostat_kind": "opentherm",
}
_REACTIONS = {"pressure_low": "hand_back", "write_ignored": "hand_back", "outside_change": "info"}
_OLD_MONITOR = {"monitoring_days": 7, "pressure_low_warning": 0.8, "pressure_low_alarm": 0.5}
_CURVE = {"design_outdoor": -18.0, "design_flow": 55.0}
STORED_BY_MINOR: dict[int, dict[str, Any]] = {
    1: {
        "boiler": {"class": "flow_setpoint", "dhw": "combi", "shared_return": True},
        "control": _GATEWAY
        | {
            "min_burn_min": 5,
            "daily_cap": 100,
            "alarm_reactions": _REACTIONS,
            "curve": _CURVE,
            "learning_pauses": True,  # gone at 23 (I12.9)
        },
        "monitor": _OLD_MONITOR,
    },
    2: {  # 0.2.1's removed options gone (shared_return among them)
        "boiler": {"class": "flow_setpoint", "dhw": "combi"},
        "control": _GATEWAY | {"alarm_reactions": _REACTIONS, "curve": _CURVE},
        "monitor": _OLD_MONITOR,
    },
    3: {  # X6: 0.2.1's lowest water temperature kept
        "boiler": {"class": "flow_setpoint", "dhw": "combi"},
        "control": _GATEWAY | {"alarm_reactions": _REACTIONS, "hard_min": 25.0, "curve": _CURVE},
        "monitor": _OLD_MONITOR,
    },
    4: {  # Y1: the "add water" threshold; the one reaction still offered
        "boiler": {"class": "flow_setpoint", "dhw": "combi"},
        "control": _GATEWAY
        | {"alarm_reactions": {"write_ignored": "hand_back"}, "hard_min": 25.0, "curve": _CURVE},
        "monitor": {"monitoring_days": 7, "add_water_below": 0.8},
    },
}
STORED_BY_MINOR[5] = STORED_BY_MINOR[4]  # no pressure: 5 writes nothing
STORED_BY_MINOR[6] = {  # I6: the curve's design outdoor temperature is the building's
    "boiler": {"class": "flow_setpoint", "dhw": "combi"},
    "control": _GATEWAY
    | {
        "alarm_reactions": {"write_ignored": "hand_back"},
        "hard_min": 25.0,
        "curve": {"design_flow": 55.0},
    },
    "monitor": {"monitoring_days": 7, "add_water_below": 0.8},
    "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0, "design_outdoor": -18.0},
}
STORED_BY_MINOR[7] = {  # G11 B: the correction it ran with, off, now stored
    "boiler": {"class": "flow_setpoint", "dhw": "combi"},
    "control": _GATEWAY
    | {
        "alarm_reactions": {"write_ignored": "hand_back"},
        "hard_min": 25.0,
        "curve": {"design_flow": 55.0},
        "comfort_correction": False,
    },
    "monitor": {"monitoring_days": 7, "add_water_below": 0.8},
    "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0, "design_outdoor": -18.0},
}
BEFORE_21 = {  # G11 D: the curve's room temperature it ran with, Manual, now stored
    "boiler": {"class": "flow_setpoint", "dhw": "combi"},
    "control": _GATEWAY
    | {
        "alarm_reactions": {"write_ignored": "hand_back"},
        "hard_min": 25.0,
        "curve": {"design_flow": 55.0, "room_mode": "manual"},
        "comfort_correction": False,
    },
    "monitor": {"monitoring_days": 7, "add_water_below": 0.8},
    "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0, "design_outdoor": -18.0},
}
# 21 (2026-10-14) stored the count by zones it ran with; 22 (I12) drops the demand settings; 23
# (I12.9) the learning pauses; 24 (I12.10) the frost settings.
# I14.14 (27): the monitor's values that lost their fields go — the days of data among them.
BEFORE_28 = BEFORE_21 | {"monitor": {"add_water_below": 0.8}}
STORED_BY_MINOR[8] = BEFORE_21 | {"reference_room": {"strategy": "average"}}
STORED_BY_MINOR[9] = BEFORE_21 | {"monitor": {**BEFORE_21["monitor"], "foreign_heat_hold_min": 30}}
STORED_BY_MINOR[10] = BEFORE_21 | {  # I8.1a, I8.1c: reference room, foreign heat gone
    "monitor": {**BEFORE_21["monitor"], "near_room_k": 3.0}
}
STORED_BY_MINOR[11] = BEFORE_21 | {  # I8.1d: the per-zone values gone
    "control": {**BEFORE_21["control"], "ceiling_band": 10.0}
}
STORED_BY_MINOR[12] = BEFORE_21  # I8.3a: the correction range gone; no building here
STORED_BY_MINOR[13] = BEFORE_21  # I8.3b: the coarse building answers gone; no mode here
STORED_BY_MINOR[14] = BEFORE_21  # I8.4a: room temperature only reads as monitoring
STORED_BY_MINOR[15] = BEFORE_21  # I8.4b: the MQTT topics stored once; none here
STORED_BY_MINOR[16] = BEFORE_21  # I8.4c: a gateway's monitor mode is a control mode
STORED_BY_MINOR[17] = BEFORE_21  # I8.5a: the relay's answer, the orphan limits; none here
STORED_BY_MINOR[18] = BEFORE_21  # I8.5b: the read-backs are signals; none here
STORED_BY_MINOR[19] = BEFORE_21  # I8.7a: the highest water temperature is the circuit's
STORED_BY_MINOR[20] = BEFORE_21  # I8.7c: the zones are the circuits'; none here
STORED_BY_MINOR[21] = BEFORE_21 | {  # the count by zones it ran with, the default count of 1
    "control": {**BEFORE_21["control"], "count_by": "zones", "count_threshold": 1}
}
STORED_BY_MINOR[22] = BEFORE_28 | {  # I12: VT's central boiler decides; no demand settings
    "control": {**BEFORE_28["control"], "learning_pauses": False}
}
STORED_BY_MINOR[23] = BEFORE_28 | {  # I12.9: no learning pauses; frost settings stored
    "control": {
        **BEFORE_28["control"],
        "frost_limit": 4.0,
        "frost_release": 6.0,
        "frost_zone": "climate.bedroom",
    }
}
STORED_BY_MINOR[24] = BEFORE_28  # I12.10: frost protection is VT's
STORED_BY_MINOR[25] = BEFORE_28 | {  # I12.11: no zones here; the cap's tick and value
    "control": {**BEFORE_28["control"], "modulation_cap": True, "modulation_cap_pct": 70}
}
STORED_BY_MINOR[26] = BEFORE_28 | {  # I14.3: the cap gone; the monitor's values stored
    "monitor": {
        "add_water_below": 0.8,
        "monitoring_days": 10,
        "verdict_window_days": 30,
        "condensing_return": 52,
        "short_burn_min": 8,
        "starts_per_hour_limit": 9,
        "unstable_burns_limit": 4,
    }
}
STORED_BY_MINOR[27] = BEFORE_28  # I14.14: the monitor's judgements without fields
# I14.11 (28): the curve as its slope and shift, fitted to the old one — −18 °C / 55 °C, the
# radiators' exponent 1.3 (one circuit, no room listed); the design outdoor temperature measured.
CURRENT_OPTIONS = BEFORE_28 | {
    "control": {**BEFORE_28["control"], "curve": {"slope": 0.9, "shift": 1.4}},
    "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0},
}
STORED_BY_MINOR[28] = CURRENT_OPTIONS
STORED_BY_MINOR[29] = CURRENT_OPTIONS | {  # I14.12: a slope held stays as it is
    # 2026-11-30 (30): the old flue-gas warning default stored goes, so the new one applies.
    "monitor": {**CURRENT_OPTIONS["monitor"], "flue_gas_warning": 85.0}
}
STORED_BY_MINOR[30] = CURRENT_OPTIONS | {  # I15.4 (31): no freshness, no sidebar settings
    "freshness": {"flow": 600.0, "weather": 0},
    "sidebar": {"title": "Heating", "icon": "mdi:fire", "admins_only": True},
}
STORED_BY_MINOR[31] = CURRENT_OPTIONS  # 2026-12-05 (32): no switch here, so the page is on
# 2026-12-05 (32): the Boiler page's switch is a setting; with no switch, the page is on.
PAGE_ON = {"sidebar_page": True}
# I22 (34, the owner's decision of 2026-12-08): the comfort correction, not offered in this
# version, stored on is stored off; its limit stays as stored.
STORED_BY_MINOR[34] = CURRENT_OPTIONS | PAGE_ON
# W33 (35, the owner's decisions of 2026-12-18): the outdoor cut-off's three keys; the step writes
# nothing — an absent key reads as its default — so the options end as they began.
# W32 (36, the owner's word of 2026-12-25): the two options of the return by itself after another
# controller are dropped from the control section; every other stored value stays. Entries
# stored at 35 still carry them (a True and a False, each read as nothing) and end without them.
STORED_BY_MINOR[36] = STORED_BY_MINOR[34]
STORED_BY_MINOR[35] = STORED_BY_MINOR[34] | {
    "control": {
        **CURRENT_OPTIONS["control"],
        "return_after_outside_change": True,
        "return_after_switch_hand_back": False,
    }
}
STORED_BY_MINOR[33] = STORED_BY_MINOR[34] | {
    "control": {**CURRENT_OPTIONS["control"], "comfort_correction": True}
}
# I22.4 (33): the removed field "your heat hot water now script or button" goes from the
# stored signals; the others stay.
STORED_BY_MINOR[32] = STORED_BY_MINOR[34] | {
    "signals": {
        **{signal.value: BOILER_ENTITIES[signal] for signal in (Signal.FLAME, Signal.FLOW)},
        "dhw_heat_now": "script.heat_water",
    }
}


def through_21(section: dict[str, Any]) -> dict[str, Any]:
    """A control section through minor version 21's count by zones and 22's removal of it (I12):
    as it was — and through 29 (I14.12): one that sets the water and holds no slope gets the
    default, 1.2 where the curve's rooms are not known, as at a migration."""
    from custom_components.vtherm_smart_boiler.control_config import with_default_slope

    return with_default_slope(section, frozenset())


@pytest.mark.parametrize(
    ("minor", "stored", "expected"),
    [
        (4, {}, {"pressure_high_warning": 2.5, "pressure_high_alarm": 2.8}),
        (
            1,
            {"pressure_high_alarm": 3.0},
            {"pressure_high_warning": 2.5, "pressure_high_alarm": 3.0},
        ),
        (5, {}, {}),
    ],
    ids=["ran_with_the_defaults", "one_stored", "this_version"],
)
async def test_an_entry_from_before_keeps_the_high_pressure_limits_it_ran_with(
    hass: HomeAssistant, minor: int, stored: dict[str, float], expected: dict[str, float]
) -> None:
    """Decision 13 of 0.2.3 (SB-18, minor version 5): an entry from before with the water
    pressure mapped keeps the 2.5 / 2.8 bar it ran with — written into its options, shown in
    the form — and so its alarm; a stored limit stays as stored. Negative: an entry of this
    version without limits gets none — no high-pressure alarm, the feature naming what it
    lacks."""
    from custom_components.vtherm_smart_boiler.core.signal_check import Feature

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.PRESSURE))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.PRESSURE: 1.5})
    options = dict(entry_for(boiler).options) | {"monitor": {"monitoring_days": 7, **stored}}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=minor
    )
    await setup(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["monitor"] == expected  # I14.14: the days of data have no field
    key = f"{entry.entry_id}_alarm_pressure_high"
    found = er.async_get(hass).async_get_entity_id("binary_sensor", DOMAIN, key)
    assert (found is not None) is bool(expected)
    missing = entry.runtime_data.data.features[Feature.PRESSURE_WARNING].missing
    assert missing == (() if expected else ("pressure_high_threshold",))


@pytest.mark.parametrize(
    ("options", "expected", "replaced"),
    [
        (  # I14.11 (28): fitted with the building's −18 °C, which then goes
            {"control": {"curve": {"design_outdoor": -18.0, "design_flow": 55.0}}},
            {"control": {"curve": {"slope": 0.9, "shift": 1.4}}, "parameters": {}},
            False,
        ),
        (  # no design flow: no curve; the building, and with it the design load, gone at 27
            {
                "control": {"curve": {"design_outdoor": -18.0}},
                "parameters": {"design_outdoor": -20.0, "loss_coefficient": 0.2},
            },
            {"control": {"curve": {}}, "parameters": {}},
            True,
        ),
        (
            {"control": {"curve": {"design_outdoor": "cold"}}, "parameters": {}},
            {"control": {"curve": {}}, "parameters": {}},
            False,
        ),
        (
            {"control": {"curve": {"design_outdoor": -50.0}}},
            {"control": {"curve": {}}},
            False,
        ),
        (  # the building's −20 °C fits the curve
            {"control": {"curve": {"design_flow": 55.0}}, "parameters": {"design_outdoor": -20.0}},
            {"control": {"curve": {"slope": 0.87, "shift": 1.2}}, "parameters": {}},
            False,
        ),
        (
            {"parameters": {"design_outdoor": -20.0}},
            {"parameters": {}},
            False,
        ),
    ],
    ids=["moved", "replaces_the_buildings", "not_a_number", "out_of_bounds", "none", "no_control"],
)
async def test_the_curves_design_outdoor_temperature_becomes_the_buildings(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    options: dict[str, Any],
    expected: dict[str, Any],
    replaced: bool,
) -> None:
    """I6 (minor version 6): one design outdoor temperature, the building's. A curve's own value
    moves there and replaces the building's, logged, so control's curve stays as it ran; a value
    the building could not take stays in the curve, which control reads first; an entry without
    one is left as it is. I14.11 (28) then fits the curve's slope and shift with it, and the
    design outdoor temperature goes."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=5
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert dict(entry.options) == expected | PAGE_ON
    assert ("replaces the building's -20.0 °C" in caplog.text) is replaced


@pytest.mark.parametrize(
    ("control", "expected"),
    [
        (
            {"write_path": "opentherm_gw"},
            {"write_path": "opentherm_gw", "comfort_correction": False},
        ),
        (  # through 34 (I22): not offered in this version, stored off
            {"write_path": "opentherm_gw", "comfort_correction": True},
            {"write_path": "opentherm_gw", "comfort_correction": False},
        ),
        ({"write_path": "relay"}, {"write_path": "relay", "comfort_correction": False}),
        ({}, {}),  # an empty section: control not configured, the new default once it is
        (None, None),
    ],
    ids=["never_stored", "stored_on", "relay", "empty", "no_control"],
)
async def test_an_upgraded_entry_keeps_the_comfort_correction_it_ran_with(
    hass: HomeAssistant, control: dict[str, Any] | None, expected: dict[str, Any] | None
) -> None:
    """G11 B (minor version 7): the comfort correction was on by default in full control then. A
    control section that never stored an answer ran with it off — the default since K4.1 — and
    keeps that, stored; a stored answer stays — until minor version 34 (I22) stores an "on" off,
    as the correction is not offered in this version; an entry without control gets nothing
    written, and the new default once control is set up."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    options = {} if control is None else {"control": control}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=6
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36  # through the later steps too
    assert entry.options.get("control") == (None if expected is None else through_21(expected))


@pytest.mark.parametrize(
    ("control", "expected"),
    [
        (
            {"write_path": "opentherm_gw", "comfort_correction": True},
            {"write_path": "opentherm_gw", "comfort_correction": False},
        ),
        (  # the limit stays as stored, for a later re-enable
            {"write_path": "entity", "comfort_correction": True, "comfort_correction_max_k": 6.0},
            {"write_path": "entity", "comfort_correction": False, "comfort_correction_max_k": 6.0},
        ),
        (  # a hand edit of the wrong type, its limit out of range: off, the limit as it is
            {"write_path": "entity", "comfort_correction": "yes", "comfort_correction_max_k": 99},
            {"write_path": "entity", "comfort_correction": False, "comfort_correction_max_k": 99},
        ),
        (
            {"write_path": "opentherm_gw", "comfort_correction": False},
            {"write_path": "opentherm_gw", "comfort_correction": False},
        ),
        ({"write_path": "opentherm_gw"}, {"write_path": "opentherm_gw"}),  # no answer stored
        ({"comfort_correction": True}, {"comfort_correction": False}),  # a section not set up
        (["opentherm_gw"], ["opentherm_gw"]),  # another shape: left for the reader
        (None, None),
    ],
    ids=["on", "limit_kept", "wrong_type", "off", "no_answer", "not_set_up", "other_shape",
         "no_control"],
)  # fmt: skip
async def test_an_upgraded_entry_stores_the_comfort_correction_off(
    hass: HomeAssistant, control: Any, expected: Any
) -> None:
    """I22 (minor version 34, the owner's decision of 2026-12-08): the comfort correction is not
    offered in this version. A control section that stored it on — or as anything but off —
    stores it off; its limit, and everything else, stays as stored."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    options = {} if control is None else {"control": control}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=33
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options.get("control") == expected


async def test_an_upgraded_entry_drops_foreign_heat(hass: HomeAssistant) -> None:
    """I8.1c (minor version 10): foreign heat is gone; the zones' sources and the monitor's hold
    time go, and nothing else changes."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    zone = {"entity_id": "climate.a", "emitter": "radiator"}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "zones": [zone | {"foreign_heat": [{"entity_id": "switch.stove", "kind": "switch"}]}],
            "monitor": {"monitoring_days": 7, "foreign_heat_hold_min": 30},
        },
        version=1,
        minor_version=9,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    # I8.7c (minor version 20): the zone moved to the circuit the options implied; 25
    # (I12.11): the only circuit takes every room, its list and the zones' section gone.
    implied = {"id": "main", "control": "unmixed_shared"}
    # I14.14 (27): the days of data have no field.
    assert dict(entry.options) == {"circuits": [implied], "monitor": {}} | PAGE_ON


@pytest.mark.parametrize(
    ("control", "expected"),
    [
        (  # the default range, wider than the limit: the limit alone bound the correction
            {"write_path": "entity", "ceiling_band": 10.0, "comfort_correction": True},
            {"write_path": "entity", "comfort_correction": False},  # off through 34 (I22)
        ),
        (  # narrower than the default limit: it becomes the limit
            {"write_path": "entity", "ceiling_band": 2.0, "comfort_correction": True},
            {"write_path": "entity", "comfort_correction": False, "comfort_correction_max_k": 2.0},
        ),
        (  # narrower than a stored limit
            {"write_path": "entity", "ceiling_band": 4.0, "comfort_correction_max_k": 6.0},
            {"write_path": "entity", "comfort_correction_max_k": 4.0},
        ),
        (  # too small to let any correction through: the correction off
            {"write_path": "entity", "ceiling_band": 0.0, "comfort_correction": True},
            {"write_path": "entity", "comfort_correction": False},
        ),
        (  # no number: dropped
            {"write_path": "entity", "ceiling_band": "wide"},
            {"write_path": "entity"},
        ),
        (  # a limit that is no number stays for the parser to refuse
            {"write_path": "entity", "ceiling_band": 2.0, "comfort_correction_max_k": "x"},
            {"write_path": "entity", "comfort_correction_max_k": "x"},
        ),
        (  # a section not set up yet loses the key too
            {"ceiling_band": 10.0},
            {},
        ),
    ],
    ids=["wider", "narrower", "narrower_than_stored", "none_through", "no_number",
         "limit_unreadable", "not_set_up"],
)  # fmt: skip
async def test_an_upgraded_entry_drops_the_correction_range(
    hass: HomeAssistant, control: dict[str, Any], expected: dict[str, Any]
) -> None:
    """I8.3 (minor version 12, decision B6): the curve's "correction range" goes; the comfort
    correction's own limit is the only bound above the curve, and control runs as it did — of
    two bounds, the cautious one."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"control": control},
        version=1,
        minor_version=11,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["control"] == through_21(expected)


def test_a_session_taken_with_a_correction_range_compares_as_migrated() -> None:
    """I8.3: the options a stored session took the boiler with, read through the migration, so
    a restart after the update compares like with like."""
    from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

    taken = {"write_path": "entity", "comfort_correction": True, "ceiling_band": 2.0}
    assert section_as_migrated(taken) == {
        "write_path": "entity",
        "comfort_correction": True,
        "comfort_correction_max_k": 2.0,
    }


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        (  # the coarse answers go; the threshold entered too, at 27
            {
                "building": {"floor_area": 120, "insulation": "good", "thermal_mass": "heavy"},
                "parameters": {"heating_threshold": 16.0},
            },
            {"parameters": {}},
        ),
        (  # an entered loss becomes the design load it gives, which goes with the building
            {"parameters": {"loss_coefficient": 0.2, "design_outdoor": -15.0}},
            {"parameters": {}},
        ),
        (  # it won over a stored design load
            {
                "building": {"design_load_kw": 9.0, "floor_area": 100},
                "parameters": {"loss_coefficient": 0.25, "design_outdoor": -20.0},
            },
            {"parameters": {}},
        ),
        (  # a stored indoor reference stays
            {"parameters": {"loss_coefficient": 0.1, "indoor_reference": 21.0}},
            {"parameters": {"indoor_reference": 21.0}},
        ),
        (  # brought into the form's range, then gone
            {"parameters": {"loss_coefficient": 0.001}},
            {"parameters": {}},
        ),
        (  # no positive number: dropped
            {"parameters": {"loss_coefficient": "big"}},
            {"parameters": {}},
        ),
    ],
    ids=["coarse_answers", "loss", "loss_over_design_load", "defaults", "clamped", "unreadable"],
)
async def test_an_upgraded_entry_keeps_the_heat_loss_it_entered(
    hass: HomeAssistant, stored: dict[str, Any], expected: dict[str, Any]
) -> None:
    """I8.3b (minor version 13, decision B5): the floor area, the insulation and the thermal mass
    go; an entered loss coefficient becomes the design load it gives, so the heat loss stays as
    entered. I14.11 (28): the building goes, with its design load, design outdoor temperature
    and heating threshold — the plugin measures them (the owner's note 8)."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=stored, version=1, minor_version=12
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert dict(entry.options) == expected | PAGE_ON


@pytest.mark.parametrize(
    ("mode", "expected"),
    [("room_values", "monitor"), ("full", "full"), ("monitor", "monitor")],
)
async def test_room_temperature_only_reads_as_monitoring_only(
    hass: HomeAssistant, mode: str, expected: str
) -> None:
    """I8.4a (minor version 14, decision C2): "room temperature only" left the panel until it
    works; an entry with it reads as monitoring only — what it did; its class stays. Other
    modes are left as they are."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    boiler = {"connection": "opentherm_gw", "control_mode": mode, "class": "flow_setpoint"}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"boiler": boiler},
        version=1,
        minor_version=13,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["boiler"] == boiler | {"control_mode": expected}


@pytest.mark.parametrize(
    ("boiler", "control", "expected_boiler", "expected_control"),
    [
        (  # the control's copy goes to the connection: the writes used it
            {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "old"},
            {"write_path": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"},
            {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"},
            {"write_path": "otgw_mqtt"},
        ),
        (  # an entry made before the connection question: its boiler section takes them
            {"class": "flow_setpoint"},
            {"write_path": "otgw_mqtt", "mqtt_top": "GW", "mqtt_node": "n1"},
            {"class": "flow_setpoint", "mqtt_top": "GW", "mqtt_node": "n1"},
            {"write_path": "otgw_mqtt"},
        ),
        (  # no topics in the control section: nothing changes
            {"connection": "ems_esp", "ems_esp_base": "ems-esp"},
            {"write_path": "entity"},
            {"connection": "ems_esp", "ems_esp_base": "ems-esp"},
            {"write_path": "entity"},
        ),
    ],
    ids=["control_wins", "before_the_question", "nothing_to_move"],
)
async def test_the_mqtt_topics_are_stored_once(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    boiler: dict[str, Any],
    control: dict[str, Any],
    expected_boiler: dict[str, Any],
    expected_control: dict[str, Any],
) -> None:
    """I8.4b (minor version 15, decision D2): the OTGW firmware's topics were stored with the
    connection and in the control section; once now, with the connection — the control's where
    they differ (what the writes used), logged."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry, control_as_run

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"boiler": boiler, "control": control},
        version=1,
        minor_version=14,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["boiler"] == expected_boiler
    assert entry.options["control"] == through_21(expected_control)
    assert ("is replaced by the control's" in caplog.text) is (boiler.get("mqtt_node") == "old")
    # A session taken with the topics in the control section compares as it ran.
    assert control_as_run(entry.options) == through_21(control)


@pytest.mark.parametrize(
    ("boiler", "control", "expected_boiler", "expected_control"),
    [
        (  # the gateway only listened: monitoring only, its class as the connection gives it
            {"connection": "boiler_module", "control_mode": "full", "class": "flow_setpoint"},
            {"write_path": "entity", "topology": "monitor_mode", "hard_min": 25.0},
            {"connection": "boiler_module", "control_mode": "monitor", "class": "read_only"},
            {"write_path": "entity", "hard_min": 25.0},
        ),
        (  # made before the connection question: the mode alone, its class as stored
            {"class": "flow_setpoint"},
            {"write_path": "opentherm_gw", "topology": "monitor_mode"},
            {"class": "flow_setpoint", "control_mode": "monitor"},
            {"write_path": "opentherm_gw"},
        ),
        (  # another topology: nothing changes
            {"connection": "opentherm_gw", "control_mode": "full", "class": "flow_setpoint"},
            {"write_path": "opentherm_gw", "topology": "gateway_standalone"},
            {"connection": "opentherm_gw", "control_mode": "full", "class": "flow_setpoint"},
            {"write_path": "opentherm_gw", "topology": "gateway_standalone"},
        ),
    ],
    ids=["monitor_mode", "before_the_question", "other_topology"],
)
async def test_a_gateways_monitor_mode_is_monitoring_only(
    hass: HomeAssistant,
    boiler: dict[str, Any],
    control: dict[str, Any],
    expected_boiler: dict[str, Any],
    expected_control: dict[str, Any],
) -> None:
    """I8.4c (minor version 16, decision B7): a gateway that only listens was a topology; it is
    the control mode monitoring only now — the control section kept, without the topology."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"boiler": boiler, "control": control},
        version=1,
        minor_version=15,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["boiler"] == expected_boiler
    assert entry.options["control"] == through_21(expected_control)


@pytest.mark.parametrize("file", ["read", "broken"])
async def test_the_migration_reads_the_device_files_first(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, file: str
) -> None:
    """T4: an entry's migration runs before its setup, and reads the device files first — the
    class follows the connection as its file gives it. Where no checked file gives the
    connection, the class stored stays: control is blocked for it anyway."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry
    from custom_components.vtherm_smart_boiler import device_template_loader as loader
    from custom_components.vtherm_smart_boiler.control_config import use_device_files

    use_device_files({})  # nothing read yet in this run
    if file == "broken":
        folder = tmp_path / "device_templates"
        folder.mkdir()
        (folder / "boiler_module.yaml").write_text("schema_version: [\n", encoding="utf-8")
        read = loader.load_templates
        monkeypatch.setattr(loader, "load_templates", lambda: read(folder))
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "boiler": {"connection": "boiler_module", "control_mode": "full", "class": "on_off"},
            "control": {"write_path": "entity", "topology": "monitor_mode", "hard_min": 25.0},
        },
        version=1,
        minor_version=15,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    expected = "read_only" if file == "read" else "on_off"
    assert entry.options["boiler"]["class"] == expected
    assert entry.options["boiler"]["control_mode"] == "monitor"


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (  # a relay with a boiler signal beyond its own answers Yes: nothing goes at the save
            {"boiler": {"connection": "relay"}, "signals": {"flame": "a", "pressure": "b"}},
            {
                "boiler": {"connection": "relay", "relay_reads_boiler": True},
                "signals": {"flame": "a", "pressure": "b"},
            },
        ),
        (  # only what a relay reads: the default, No, holds
            {"boiler": {"connection": "relay"}, "signals": {"flame": "a", "outdoor": "c"}},
            {"boiler": {"connection": "relay"}, "signals": {"flame": "a", "outdoor": "c"}},
        ),
        (  # an answer stored stays
            {
                "boiler": {"connection": "relay", "relay_reads_boiler": False},
                "signals": {"pressure": "b"},
            },
            {
                "boiler": {"connection": "relay", "relay_reads_boiler": False},
                "signals": {"pressure": "b"},
            },
        ),
        (  # no relay: no question
            {"boiler": {"connection": "opentherm_gw"}, "signals": {"pressure": "b"}},
            {"boiler": {"connection": "opentherm_gw"}, "signals": {"pressure": "b"}},
        ),
        (  # the limits of a signal not mapped and of a weather entity not set go (17) — and
            # every limit at 31 (I15.4)
            {
                "boiler": "garbage",
                "signals": {"flame": "a"},
                "freshness": {"flame": 300.0, "pressure": 600.0, "weather": 3600.0},
            },
            {"boiler": "garbage", "signals": {"flame": "a"}},
        ),
        (  # the weather entity's limit stays with it (17); signals not a mapping are none
            {
                "signals": "garbage",
                "weather": "weather.home",
                "freshness": {"flame": 300.0, "weather": 3600.0},
            },
            {"signals": "garbage", "weather": "weather.home"},
        ),
    ],
    ids=["relay_reads_more", "relay_reads_its_own", "answer_kept", "no_relay", "orphan", "weather"],
)
async def test_a_relay_answers_and_limits_follow_the_signals(
    hass: HomeAssistant, options: dict[str, Any], expected: dict[str, Any]
) -> None:
    """I8.5a (minor version 17, decisions D4 and D7): a relay entry with a boiler signal mapped
    beyond what a relay reads answers "read through another integration" Yes, so the next save
    keeps them; an age limit stored for a signal not mapped goes."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=16
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert dict(entry.options) == expected | PAGE_ON


@pytest.mark.parametrize(
    ("signals", "control", "expected_signals"),
    [
        (  # both read-backs move; the signal the read-back replaces is logged
            {"flame": "a", "ch_setpoint": "sensor.old"},
            {"confirmed_entity": "sensor.cs", "ch_confirmed_entity": "binary_sensor.ch"},
            {"flame": "a", "ch_setpoint": "sensor.cs", "ch_enabled": "binary_sensor.ch"},
        ),
        (  # one entity in both: nothing to replace
            {"ch_setpoint": "sensor.cs"},
            {"confirmed_entity": "sensor.cs", "ch_confirmed_entity": ""},
            {"ch_setpoint": "sensor.cs"},
        ),
        (  # no signals yet: the read-backs alone
            None,
            {"confirmed_entity": "sensor.cs"},
            {"ch_setpoint": "sensor.cs"},
        ),
    ],
    ids=["moved", "same", "no_signals"],
)
async def test_the_read_backs_become_boiler_signals(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    signals: Any,
    control: dict[str, Any],
    expected_signals: dict[str, Any],
) -> None:
    """I8.5b (minor version 18, decision D3): the setpoint read-back is the "CH setpoint" signal
    — where they differ, the read-back's entity, which control was judged with — and the heating
    on/off read-back a signal field; the control section keeps neither, and runs as before."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry, control_as_run

    section = {"write_path": "opentherm_gw", "hard_min": 25.0} | control
    stored = {"control": section} | ({} if signals is None else {"signals": signals})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options=stored,
        version=1,
        minor_version=17,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["signals"] == expected_signals
    assert entry.options["control"] == through_21({"write_path": "opentherm_gw", "hard_min": 25.0})
    assert ("is replaced by the control's read-back" in caplog.text) is (
        isinstance(signals, dict) and signals.get("ch_setpoint") == "sensor.old"
    )
    # A session taken with the read-backs in the control section compares as it ran.
    assert control_as_run(entry.options) == through_21({k: v for k, v in section.items() if v})


_WRITES = {"write_path": "opentherm_gw"}


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (  # the lower of the two
            {"control": _WRITES | {"hard_max": 60.0}, "circuits": [{"id": "a", "max_flow": 50}]},
            {"control": _WRITES, "circuits": [{"id": "a", "max_flow": 50.0}]},
        ),
        (  # a circuit without its own maximum takes the section's
            {"control": _WRITES | {"hard_max": 60}, "circuits": [{"id": "a"}, "garbage"]},
            {"control": _WRITES, "circuits": [{"id": "a", "max_flow": 60.0}, "garbage"]},
        ),
        (  # none stored: the default it ran with, lower than the circuit's
            {"control": _WRITES, "circuits": [{"id": "a", "max_flow": 80}]},
            {"control": _WRITES, "circuits": [{"id": "a", "max_flow": 70.0}]},
        ),
        (  # no circuit stored: the one the options implied
            {"control": _WRITES | {"hard_max": 65.0}},
            {
                "control": _WRITES,
                "circuits": [{"id": "main", "control": "unmixed_shared", "max_flow": 65.0}],
            },
        ),
        (  # no number, or none the circuits take: the default, which needs no maximum
            {"control": _WRITES | {"hard_max": "hot"}, "circuits": [{"id": "a"}]},
            {"control": _WRITES, "circuits": [{"id": "a"}]},
        ),
        (
            {"control": _WRITES | {"hard_max": 95.0}, "circuits": [{"id": "a", "max_flow": 60}]},
            {"control": _WRITES, "circuits": [{"id": "a", "max_flow": 60.0}]},
        ),
        (  # the default and no circuit stored: nothing written
            {"control": _WRITES | {"hard_max": 70.0}},
            {"control": _WRITES},
        ),
        (  # circuits of another shape: left, the section's value with them
            {"control": _WRITES | {"hard_max": 60.0}, "circuits": "garbage"},
            {"control": _WRITES | {"hard_max": 60.0}, "circuits": "garbage"},
        ),
        (  # no control that writes, nothing stored: nothing to merge
            {"control": {"topology": "virtual"}, "circuits": [{"id": "a"}]},
            {"control": {"topology": "virtual"}, "circuits": [{"id": "a"}]},
        ),
        ({"circuits": [{"id": "a"}]}, {"circuits": [{"id": "a"}]}),
    ],
    ids=[
        "lower",
        "taken",
        "default_ran_with",
        "implied_circuit",
        "no_number",
        "out_of_range",
        "default_no_circuit",
        "circuits_garbage",
        "no_write",
        "no_control",
    ],
)
async def test_the_highest_water_temperature_becomes_the_circuits(
    hass: HomeAssistant, options: dict[str, Any], expected: dict[str, Any]
) -> None:
    """I8.7a (minor version 19, decision F2): the curve's highest water temperature is merged
    into each circuit's — the lower of the two, as the boiler's water never went above it —
    and the control section keeps none."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=18
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    # Minor version 20 gave each circuit its list of zones (none here); 25 drops the only
    # circuit's (I12.11: it takes every room) — one circuit in each case here.
    if isinstance(expected.get("control"), dict):
        expected = expected | {"control": through_21(expected["control"])}
    assert dict(entry.options) == expected | PAGE_ON


_TWO = [{"id": "main", "control": "unmixed_shared"}, {"id": "floor", "control": "separate"}]


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (  # each zone to its circuit, its emitter to the circuit's list, the tick kept
            {
                "circuits": _TWO,
                "zones": [
                    {"entity_id": "climate.a", "circuit": "main", "emitter": "radiator"},
                    {"entity_id": "climate.b", "circuit": "floor", "emitter": "underfloor"},
                    {
                        "entity_id": "climate.c",
                        "circuit": "main",
                        "emitter": "convector",
                        "closes_when_off": True,
                    },
                ],
            },
            {
                "circuits": [
                    _TWO[0] | {"zones": ["climate.a", "climate.c"], "convectors": ["climate.c"]},
                    _TWO[1] | {"zones": ["climate.b"], "underfloor": ["climate.b"]},
                ],
            },
        ),
        (  # no circuit named, one stored: its; none stored: the one implied — every room (25)
            {"zones": [{"entity_id": "climate.a"}]},
            {"circuits": [{"id": "main", "control": "unmixed_shared"}]},
        ),
        (  # left for the check: a circuit not there, none among several, another shape
            {"circuits": _TWO, "zones": [{"entity_id": "climate.a", "circuit": "gone"}]},
            None,
        ),
        ({"circuits": _TWO, "zones": [{"entity_id": "climate.a"}]}, None),
        ({"circuits": _TWO, "zones": ["climate.a"]}, None),
        ({"circuits": [{"control": "separate"}], "zones": []}, None),
        ({"circuits": "garbage", "zones": [{"entity_id": "climate.a"}]}, None),
        ({}, None),  # nothing to move
    ],
    ids=["moved", "implied", "unknown", "ambiguous", "zone_garbage", "no_id", "garbage", "empty"],
)
async def test_the_zones_become_the_circuits(
    hass: HomeAssistant, options: dict[str, Any], expected: dict[str, Any] | None
) -> None:
    """I8.7c (minor version 20, decisions F2 and F4): each circuit lists the zones it feeds and,
    of them, those with underfloor and with convectors. What cannot move safely is left as
    stored, for the check to report. Then 25 (I12.11): the zones' section goes, "valves close"
    with it, and the only circuit's list — every room is its."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=19
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    if expected is None:  # left at 20; 25 drops the zones' section, and an only circuit's list
        expected = {k: v for k, v in options.items() if k != "zones"}
    assert dict(entry.options) == expected | PAGE_ON


@pytest.mark.parametrize(
    ("circuits", "expected"),
    [
        (  # one circuit: its rooms and devices go, its emitter lists stay
            [{"id": "main", "zones": ["c.a", "c.b"], "devices": {"c.a": ["s.a"]},
              "underfloor": ["c.b"], "max_flow": 45}],
            [{"id": "main", "underfloor": ["c.b"], "max_flow": 45}],
        ),
        (  # several: each keeps its list, the mapping
            [{"id": "main", "zones": ["c.a"]}, {"id": "floor", "zones": ["c.b"]}],
            [{"id": "main", "zones": ["c.a"]}, {"id": "floor", "zones": ["c.b"]}],
        ),
    ],
    ids=["one_circuit", "several"],
)  # fmt: skip
async def test_the_rooms_come_from_vt_after_the_migration(
    hass: HomeAssistant, circuits: list[dict[str, Any]], expected: list[dict[str, Any]]
) -> None:
    """I12.11 (minor version 25, the user's decision of 2026-11-25): an entry of minor version 24
    loses its zones' section — "valves close when off" with it — and, with one circuit, that
    circuit's list of rooms and its devices; with several, each keeps its list."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    options = {
        "circuits": circuits,
        "zones": [{"entity_id": "c.a", "closes_when_off": True}],
        "monitor": {"monitoring_days": 7},
    }
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=24
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert dict(entry.options) == {"circuits": expected, "monitor": {}} | PAGE_ON  # I14.14 (27)


async def test_signals_of_another_shape_keep_the_read_backs_where_they_were(
    hass: HomeAssistant,
) -> None:
    """I8.5b: signals of another shape are left as stored — the options' check reports them —
    and the read-backs stay in the control section."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    options = {"signals": ["sensor.flow"], "control": {"confirmed_entity": "sensor.cs"}}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=17
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert dict(entry.options) == options | PAGE_ON


def test_a_section_without_read_backs_is_left_alone() -> None:
    """I8.5b: no path that reads back, or no signals: the section as stored; a read-back of its
    own (a hand edit) is taken first."""
    from custom_components.vtherm_smart_boiler.control_config import with_read_backs

    signals = {"ch_setpoint": "sensor.cs", "ch_enabled": "binary_sensor.ch"}
    relay = {"write_path": "relay"}
    assert with_read_backs(relay, signals) is relay
    gateway = {"write_path": "opentherm_gw"}
    assert with_read_backs(gateway, None) is gateway
    assert with_read_backs(gateway, {"flame": "a"}) is gateway
    own = {"write_path": "entity", "confirmed_entity": "sensor.own"}
    assert with_read_backs(own, signals) == own | {"ch_confirmed_entity": "binary_sensor.ch"}


async def test_an_upgraded_entry_drops_the_zone_values(hass: HomeAssistant) -> None:
    """I8.1d (minor version 11): the zones' emitter output and exponent and the monitor's "near
    room temperature" go, and nothing else changes; a zone that is not a mapping is left as
    stored, for the options' check to report."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    zone = {"entity_id": "climate.a", "emitter": "radiator"}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "zones": [zone | {"reference_output_w": 1500.0, "exponent": 1.3}, "climate.b"],
            "monitor": {"monitoring_days": 7, "near_room_k": 3.0},
        },
        version=1,
        minor_version=10,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    # 20 left the zone that is no mapping for the check; 25 (I12.11) drops the zones' section;
    # I14.14 (27): the days of data, no field.
    assert dict(entry.options) == {"monitor": {}} | PAGE_ON


async def test_an_upgraded_entry_drops_the_reference_room(hass: HomeAssistant) -> None:
    """I8.1 (minor version 9): the reference room is gone; its stored settings go with it, and
    nothing else changes."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    kept = {"level": "simple", "signals": {"flow": "sensor.flow"}}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options=kept | {"reference_room": {"strategy": "chosen_zone", "zone": "climate.a"}},
        version=1,
        minor_version=8,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert dict(entry.options) == kept | PAGE_ON  # no switch: on (32)


@pytest.mark.parametrize(
    ("control", "expected"),
    [
        (  # I14.11 (28): Manual at 21 °C, fitted from the 20 °C reference
            {"write_path": "opentherm_gw", "curve": {"design_flow": 55.0, "room": 21.0}},
            {"write_path": "opentherm_gw", "curve": {"slope": 0.9, "shift": 3.5}},
        ),
        (  # Manual at 20 °C
            {"write_path": "opentherm_gw", "curve": {"design_flow": 55.0}},
            {"write_path": "opentherm_gw", "curve": {"slope": 0.97, "shift": 1.3}},
        ),
        (  # no design flow: not entered
            {"write_path": "opentherm_gw", "curve": {"room_mode": "auto"}},
            {"write_path": "opentherm_gw", "curve": {}},
        ),
        ({"write_path": "relay"}, {"write_path": "relay"}),  # no curve: nothing to keep
        ({}, {}),
    ],
    ids=["room_stored", "room_default", "mode_stored", "relay", "empty"],
)
async def test_an_upgraded_entry_keeps_the_curves_room_it_ran_with(
    hass: HomeAssistant, control: dict[str, Any], expected: dict[str, Any]
) -> None:
    """G11 D (minor version 8): the curve's room temperature is Auto by default now. A curve
    that stored no mode ran on the value entered, and keeps that — "Manual", its room as stored
    (none: 20 °C, as it ran); a stored mode stays; a section without a curve gets Auto once one
    is entered. Through I14.11 (28) each ends as its slope and shift from the 20 °C reference."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"control": control},
        version=1,
        minor_version=7,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["control"] == through_21(expected)


@pytest.mark.parametrize(
    ("control", "expected", "told"),
    [
        (
            {"write_path": "entity", "count_by": "zones", "count_threshold": 1},
            {"write_path": "entity"},
            None,
        ),
        (
            {
                "write_path": "relay",
                "count_by": "devices",
                "count_threshold": 2,
                "power_threshold_kw": 3.5,
                "opening_threshold": 40,
                "activation_delay_s": 120,
            },
            {"write_path": "relay"},
            {"count": "2", "power": "3.5", "opening": "40", "delay": "120"},
        ),
        (
            {"write_path": "entity", "count_threshold": 0, "activation_delay_s": 60},
            {"write_path": "entity"},
            {"count": "-", "power": "-", "opening": "-", "delay": "60"},
        ),
        ({"count_threshold": 3}, {}, None),  # control not set up: nothing to tell
    ],
    ids=["defaults", "every_setting", "a_delay", "not_set_up"],
)
async def test_vts_central_boiler_takes_over_the_demand_settings(
    hass: HomeAssistant, control: dict[str, Any], expected: dict[str, Any], told: dict | None
) -> None:
    """Minor version 22 (I12, the user's decision of 2026-11-25): VT's central boiler decides
    whether the boiler heats, with its own thresholds and delay — the plugin's demand settings
    leave the control section. Where one was set that VT's central boiler must now be given — a
    count above 1, a power or opening threshold, a delay above 0 — one persistent warning says
    so, with the values. Negative: the defaults, or control not set up, tell nothing."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"control": control},
        version=1,
        minor_version=21,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["control"] == through_21(expected)
    found = ir.async_get(hass).async_get_issue(DOMAIN, f"vt_settings_moved_{entry.entry_id}")
    if told is None:
        assert found is None
        return
    assert found is not None
    assert found.translation_key == "vt_settings_moved"
    assert found.translation_placeholders == told
    assert found.severity is ir.IssueSeverity.WARNING
    assert found.is_persistent


@pytest.mark.parametrize(
    ("control", "told"),
    [
        ({"write_path": "entity", "frost_limit": 4.0, "frost_release": 6.0}, True),
        ({"write_path": "entity"}, True),  # the defaults: the plugin's frost protection ran too
        ({"frost_limit": 4.0}, False),  # control not set up: nothing to tell
    ],
    ids=["frost_set", "defaults", "not_set_up"],
)
async def test_frost_protection_moving_to_vt_is_told_once(
    hass: HomeAssistant, control: dict[str, Any], told: bool
) -> None:
    """Minor version 24 (I12.10, the user's decision of 2026-11-25): the plugin's frost
    protection goes, and where control was set up one persistent warning says that frost
    protection is VT's alone now — a house that relied on the plugin's would otherwise be
    unprotected without knowing it. Negative: control not set up tells nothing; the issue goes
    with the entry."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.vtherm_smart_boiler import async_migrate_entry, async_remove_entry

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"control": control},
        version=1,
        minor_version=23,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert not {"frost_limit", "frost_release"} & set(entry.options["control"])
    issue_id = f"frost_moved_to_vt_{entry.entry_id}"
    found = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    if not told:
        assert found is None
        return
    assert found is not None
    assert found.translation_key == "frost_moved_to_vt"
    assert found.severity is ir.IssueSeverity.WARNING
    assert found.is_persistent
    await async_remove_entry(hass, entry)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.parametrize("minor", sorted(STORED_BY_MINOR))
async def test_an_entry_of_any_earlier_minor_version_migrates_to_this_ones_options(
    hass: HomeAssistant, minor: int
) -> None:
    """P-124: from minor version 1 through each later one to this one, each step applied once and
    in order from where the entry stands — ``boiler.shared_return`` and 0.2.1's removed control
    options go (2), the lowest water temperature 0.2.1 used is kept (3, X6), the low-pressure
    limits become the "add water" threshold and the reactions decision 7 no longer offers go,
    with their warning (4, Y1), the curve's design outdoor temperature becomes the building's
    (6, I6), the comfort correction it ran with, off, is stored (7, G11), and so is the curve's
    room temperature it ran with, Manual (8, G11), the reference room goes (9, I8), foreign heat
    (10, I8), the per-zone values (11, I8), the correction range (12, I8), the coarse building
    answers (13, I8), room temperature only (14, I8), the MQTT topics stored once (15, I8),
    the gateway's monitor mode as monitoring only (16, I8), the relay's answer with the age
    limits of signals not mapped (17, I8), the read-backs as signals (18, I8), the highest
    water temperature as the circuit's (19, I8), the zones as the circuits' (20, I8), the
    count by zones it ran with (21, 2026-10-14), the demand settings gone (22, I12): VT's
    central boiler decides, the learning pauses gone (23, I12.9), the frost settings gone (24,
    I12.10): frost protection is VT's, the zones' section with the only circuit's list (25,
    I12.11): the rooms are VT's, the modulation cap's tick and value (26, I14.3), the monitor's
    values that lost their fields (27, I14.14), the curve as its slope and shift, the
    building's design outdoor temperature gone (28, I14.11), the default slope where none is
    held (29, I14.12), the old flue-gas warning default gone (30, 2026-11-30), and the
    freshness limits and the Boiler page's sidebar settings gone (31, I15.4), and the Boiler
    page's switch become a setting, on where there was none (32, 2026-12-05), and the removed
    "heat hot water now" field's option gone from the signals (33, I22.4), and the comfort
    correction stored on stored off, not offered in this version (34, I22), and the outdoor
    cut-off's keys left unwritten, read as their defaults (35, W33), and the two options of the
    return by itself after another controller dropped (36, W32). Every starting
    point ends with the same options;
    an entry already current is left as it is, and warns of nothing."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow

    assert max(STORED_BY_MINOR) == SmartBoilerConfigFlow.MINOR_VERSION
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    base = dict(entry_for(boiler).options)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options=base | STORED_BY_MINOR[minor],
        version=1,
        minor_version=minor,
    )
    await left_control_store(hass, entry)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, SmartBoilerConfigFlow.MINOR_VERSION)
    assert dict(entry.options) == base | STORED_BY_MINOR[max(STORED_BY_MINOR)]
    found = ir.async_get(hass).async_get_issue(DOMAIN, f"reactions_removed_{entry.entry_id}")
    if minor < 4:
        assert found is not None
        assert found.translation_placeholders == {"alarms": "pressure_low"}
    else:
        assert found is None


@pytest.mark.parametrize(
    "dropped",
    [
        {"freshness": {"flow": 600.0, "weather": 5400.0}},
        {"freshness": {"flow": 0}},  # the user's "no limit"
        {"freshness": "garbage"},  # a hand edit: dropped all the same
        {"sidebar": {"title": "Heating"}},
        {"sidebar": {"icon": "mdi:fire", "admins_only": True}},
        {"freshness": {"pressure": 1800.0}, "sidebar": {"title": "Kocioł", "icon": "mdi:fire"}},
    ],
    ids=["limits", "zero", "garbage", "title", "icon_admins", "both"],
)
async def test_the_freshness_limits_and_the_sidebar_settings_go(
    hass: HomeAssistant, dropped: dict[str, Any]
) -> None:
    """I15.4 (minor version 31, the owner's decisions 4 and 7 of 2026-11-30): a stored freshness
    limit and the Boiler page's stored sidebar settings go at the update — the automatic limits
    judge every signal, the page keeps its own name and icon, for everyone. Every other stored
    value stays where it is."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    kept = {
        "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
        "monitor": {"add_water_below": 0.8},
        "level": "advanced",
    }
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=kept | dropped, version=1, minor_version=30
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert dict(entry.options) == kept | PAGE_ON  # no switch: on (32)


@pytest.mark.parametrize(
    ("circuits", "curve", "expected"),
    [
        # One circuit, a room on it listed as underfloor: the curve ran with 1.1.
        ([{"id": "main", "underfloor": ["climate.a"]}], {"design_flow": 35.0}, (0.46, -0.9)),
        # An exponent entered wins over the rooms'.
        ([{"id": "main"}], {"design_flow": 55.0, "exponent": 1.4}, (0.94, 2.5)),
        # Several circuits: the straight one's rooms, convectors only — 1.4; offset kept as shift.
        (
            [
                {
                    "id": "a",
                    "control": "separate",
                    "zones": ["climate.b"],
                    "underfloor": ["climate.b"],
                },
                {"id": "b", "zones": ["climate.c"], "convectors": ["climate.c"]},
            ],
            {"design_flow": 60.0, "design_outdoor": -20.0, "offset": 2.0},
            (0.96, 4.9),
        ),
        # The circuits unreadable: the radiators' 1.3.
        ("not a list", {"design_flow": 55.0}, (0.97, 1.3)),
        # Already a slope: left as it is.
        ([{"id": "main"}], {"slope": 1.2, "shift": -1.0}, (1.2, -1.0)),
    ],
    ids=["underfloor", "exponent_entered", "convectors", "circuits_unreadable", "slope"],
)
async def test_the_curve_becomes_its_slope_and_shift(
    hass: HomeAssistant, circuits: Any, curve: dict[str, Any], expected: tuple[float, float]
) -> None:
    """I14.11 (minor version 28): the curve as its slope and shift from the 20 °C reference,
    fitted to the one it ran with — its exponent as entered, else as its rooms gave it (I12.17):
    the lowest emitter on the circuit it served. The fallback setpoint goes, and the building
    with the heating threshold entered; other parameters stay."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry

    options = {
        "circuits": circuits,
        "control": {"write_path": "opentherm_gw", "curve": curve, "fallback_setpoint": 50.0},
        "building": {"design_load_kw": 8.0},
        "parameters": {"heating_threshold": 16.0, "boiler_min_power": 4.0},
    }
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=27
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    slope, shift = expected
    assert (
        dict(entry.options)
        == {
            "circuits": circuits,
            "control": {"write_path": "opentherm_gw", "curve": {"slope": slope, "shift": shift}},
            "parameters": {"boiler_min_power": 4.0},
        }
        | PAGE_ON
    )


@pytest.mark.parametrize(
    ("version", "minor", "refused"),
    [(2, 1, True), (3, 4, True), (1, 99, False)],  # 99: newer than any minor version here
    ids=["version_2", "version_3", "newer_minor_of_version_1"],
)
async def test_a_newer_entry_is_refused(
    hass: HomeAssistant, version: int, minor: int, refused: bool
) -> None:
    """P-124: an entry a newer version stored (version 2 and up) is not set up — nothing here can
    read it: migration error, its options untouched, nothing of the plugin created. Negative: a
    newer minor version of version 1 is, as Home Assistant counts it, one this version can read:
    set up as it is, its minor version kept."""
    from homeassistant.helpers import entity_registry as er

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    options = dict(entry_for(boiler).options) | {"a_later_option": {"x": 1}}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options=options,
        version=version,
        minor_version=minor,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id) is not refused
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (entry.version, entry.minor_version) == (version, minor)
    assert dict(entry.options) == options
    created = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    if refused:
        assert entry.state is ConfigEntryState.MIGRATION_ERROR
        assert created == []
        # PB-99: Home Assistant refuses a newer major version before migrating; the plugin's
        # own guard is reached only when called directly — it refuses too, changing nothing.
        from custom_components.vtherm_smart_boiler import async_migrate_entry

        assert await async_migrate_entry(hass, entry) is False
        assert (entry.version, entry.minor_version) == (version, minor)
        assert dict(entry.options) == options
    else:
        assert entry.state is ConfigEntryState.LOADED
        assert created


def _stored_days(start: float, count: int, settings: str) -> dict[str, dict[str, Any]]:
    """Days of a boiler cycling twice an hour with 2-minute burns, as the plugin stores them."""
    from custom_components.vtherm_smart_boiler.core.daily import DaySummary

    days = {}
    for d in range(count):
        begin = start + d * DAY
        day = DaySummary(
            begin, begin + DAY, DAY, 48, 48, 48, 48 * 120.0, DAY,
            48 * 120.0, 48 * 120.0, 7.0, None, settings=settings,
        )  # fmt: skip
        days[str(int(begin))] = day.to_dict()
    return days


def _settings_of(entry: MockConfigEntry) -> str:
    """The key of the settings an entry's days are summarised with."""
    from custom_components.vtherm_smart_boiler.config import EntryConfig
    from custom_components.vtherm_smart_boiler.coordinator import summary_settings
    from custom_components.vtherm_smart_boiler.core.daily import settings_key

    return settings_key(summary_settings(EntryConfig.from_options(entry.options)))


async def test_the_diagnosis_comes_from_the_days_kept_across_a_restart(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """W1: day summaries outlive the rolling history; after a restart the diagnosis does not
    wait for new data."""
    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.RETURN: 28.0})
    entry = entry_for(boiler)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {
            "monitoring_since": now - 30 * DAY,
            "daily": _stored_days(now - 20 * DAY, 20, _settings_of(entry)),
        },
    }
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert len(coordinator.daily) == 20
    assert coordinator.analysis is not None
    diagnosis = coordinator.analysis.diagnosis
    # All short burns: their starts' cost found from the stored days, a problem worth a look.
    assert diagnosis.diagnosis.value == "worth_a_look"
    [short] = [r for r in diagnosis.reasons if r.code.value == "start_loss_high"]
    assert short.kind.value == "problem"
    stored = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    assert len(stored["daily"]) >= 20


async def test_an_unchanged_building_fit_is_not_saved_again(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A14: the analysis runs every five minutes and fits the building each time; saving the
    whole store after every run, a year of days in it, wore SD cards for nothing. A fit that
    has not moved is not saved again."""
    from custom_components.vtherm_smart_boiler.core.daily import DaySummary

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler, parameters={"heating_threshold": 16.0})
    key = _settings_of(entry)
    days = {}
    for d in range(12):
        begin = now - (20 - d) * DAY
        outdoor = -4.0 + d
        day = DaySummary(
            begin, begin + DAY, DAY, 10, 10, 0, 6 * 3600.0, DAY, 0.0, 0.0,
            None, None, outdoor_mean=outdoor, heat_kwh=0.2 * 24 * (16.0 - outdoor), settings=key,
        )  # fmt: skip
        days[str(int(begin))] = day.to_dict()
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"monitoring_since": now - 30 * DAY, "daily": days},
    }
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert coordinator.analysis is not None
    assert coordinator.analysis.fit is not None
    saves: list[float] = []
    monkeypatch.setattr(coordinator, "schedule_save", lambda delay=0.0: saves.append(delay))
    freezer.tick(300)
    await analyse_now(coordinator)
    assert coordinator.analysis.fit is not None
    assert saves == []  # the same fit: nothing to write


async def test_days_kept_with_other_settings_no_longer_count(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """A4: days summarised before the user corrected a setting keep the old judgement: they are
    kept, should the setting come back, but no longer count."""
    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.RETURN: 28.0})
    entry = entry_for(boiler)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {
            "monitoring_since": now - 30 * DAY,
            "daily": _stored_days(now - 20 * DAY, 20, "settings before the correction"),
        },
    }
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert coordinator.analysis is not None
    assert coordinator.analysis.diagnosis.diagnosis.value == "not_enough_data"
    assert len(coordinator.daily) == 20  # kept all the same


# --- W63-D9: the gas source a day was measured with ----------------------------------------------
# ``gas_source(config)`` names the source in force, ``gas_key(config, source)`` its key ("" where
# there is no source to compare by); the coordinator holds the key from its start, stamps each day
# it keeps with it and, at its load, gives it to every day stored without one.

GAS_RATES = {"gas_at_min_power": 3.0, "gas_at_max_power": 12.0}


def _gas_options(
    *,
    meter: str | None = None,
    modulation: str | None = None,
    rates: dict[str, float] | None = None,
    **boiler: Any,
) -> dict[str, Any]:
    """Options with the flame and flow, and what the gas source reads: a meter, a modulation, the
    gas rates; ``boiler``: the boiler section (``gas_use``, ``heat_source``, ``dhw`` ...)."""
    signals = {"flame": "binary_sensor.f", "flow": "sensor.w"}
    if meter is not None:
        signals["gas_meter"] = meter
    if modulation is not None:
        signals["modulation"] = modulation
    options: dict[str, Any] = {
        "signals": signals,
        "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0} | (rates or {}),
    }
    if boiler:
        options["boiler"] = dict(boiler)
    return options


def _gas_config(**kwargs: Any):
    from custom_components.vtherm_smart_boiler.config import EntryConfig

    return EntryConfig.from_options(_gas_options(**kwargs))


SOURCES = {
    "sensor.meter_a": "registry-a",
    "sensor.meter_a_renamed": "registry-a",  # the same entity, renamed
    "sensor.meter_b": "registry-b",
    "sensor.modulation_a": "registry-m",
    "sensor.modulation_a_renamed": "registry-m",
    "sensor.modulation_b": "registry-n",
}


def _registry_of(entity_id: str) -> str:
    return SOURCES.get(entity_id, entity_id)


def _entry_with_boiler_section(boiler: FakeBoiler, **section: Any) -> MockConfigEntry:
    """``entry_for`` with a boiler section of its own (its first parameter is named ``boiler``)."""
    options = {**entry_for(boiler).options, "boiler": section}
    return MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        # The meter, whatever else is mapped: it is first.
        ({"meter": "sensor.meter_a"}, "meter"),
        ({"meter": "sensor.meter_a", "gas_use": True}, "meter"),
        (
            {"meter": "sensor.meter_a", "modulation": "sensor.modulation_a", "rates": GAS_RATES},
            "meter",
        ),
        # The modulation with both rates.
        ({"modulation": "sensor.modulation_a", "rates": GAS_RATES, "gas_use": True}, "modulation"),
        ({"modulation": "sensor.modulation_a", "rates": GAS_RATES}, "modulation"),  # switch implied
        # Gas use off: whatever is mapped, no source.
        ({"meter": "sensor.meter_a", "gas_use": False}, "off"),
        (
            {"modulation": "sensor.modulation_a", "rates": GAS_RATES, "gas_use": False},
            "off",
        ),
        ({"gas_use": False}, "off"),
        ({}, "off"),
        # On, but with nothing to measure by: a modulation alone, one rate, rates alone.
        ({"gas_use": True}, "none"),
        ({"modulation": "sensor.modulation_a", "gas_use": True}, "none"),
        (
            {
                "modulation": "sensor.modulation_a",
                "rates": {"gas_at_min_power": 3.0},
                "gas_use": True,
            },
            "none",
        ),
        (
            {
                "modulation": "sensor.modulation_a",
                "rates": {"gas_at_max_power": 12.0},
                "gas_use": True,
            },
            "none",
        ),
        ({"rates": GAS_RATES, "gas_use": True}, "none"),
        ({"meter": "", "gas_use": True}, "none"),  # a field left empty maps nothing
        # An oil boiler's settings have no gas fields, whatever the switch says.
        ({"heat_source": "oil", "gas_use": True}, "not_offered"),
        ({"heat_source": "oil", "gas_use": False}, "not_offered"),
        ({"heat_source": "oil"}, "not_offered"),
        # Other fuels: the plain rule.
        ({"heat_source": "gas", "gas_use": True}, "none"),
        ({"heat_source": "lpg", "gas_use": True}, "none"),
        ({"heat_source": "other", "gas_use": True}, "none"),
        ({"heat_source": "electric", "gas_use": True}, "none"),
        ({"heat_source": "gas", "meter": "sensor.meter_a"}, "meter"),
    ],
)
def test_the_gas_source_is_the_first_that_fits(options: dict[str, Any], expected: str) -> None:
    from custom_components.vtherm_smart_boiler.coordinator import gas_source

    assert gas_source(_gas_config(**options)) == expected


def test_the_gas_key_is_empty_where_there_is_no_source_to_compare_by() -> None:
    from custom_components.vtherm_smart_boiler.coordinator import gas_key

    for options in (
        {},
        {"gas_use": False},
        {"meter": "sensor.meter_a", "gas_use": False},
        {"modulation": "sensor.modulation_a", "rates": GAS_RATES, "gas_use": False},
        {"gas_use": True},  # on, nothing to measure by
        {"modulation": "sensor.modulation_a", "rates": {"gas_at_min_power": 3.0}, "gas_use": True},
        {"heat_source": "oil", "gas_use": True},
        {"heat_source": "oil"},
    ):
        assert gas_key(_gas_config(**options), _registry_of) == "", options


def test_the_gas_key_of_a_meter_follows_its_registry_source_and_the_hot_water() -> None:
    from custom_components.vtherm_smart_boiler.coordinator import gas_key

    def key(meter: str = "sensor.meter_a", **boiler: Any) -> str:
        return gas_key(_gas_config(meter=meter, **boiler), _registry_of)

    original = key()
    assert isinstance(original, str)
    assert original != ""
    assert key() == original  # the same settings, the same key
    # A rename keeps the registry source, so the key: the days stay.
    assert key("sensor.meter_a_renamed") == original
    # Another meter, another key.
    assert key("sensor.meter_b") != original
    # Hot water declared or not changes what the heating gas is.
    assert key(dhw="none") != key(dhw="combi")
    # The rates and the modulation's scale do nothing to a metered gas.
    assert key(modulation_scale="capacity") == key(modulation_scale="range") == original
    both = _gas_config(meter="sensor.meter_a", modulation="sensor.modulation_a", rates=GAS_RATES)
    assert gas_key(both, _registry_of) == original
    # Without a lookup the entity ID stands for the entity.
    plain = gas_key(_gas_config(meter="sensor.meter_a"))
    assert plain != ""
    assert gas_key(_gas_config(meter="sensor.meter_b")) != plain


def test_the_gas_key_of_the_modulation_follows_its_source_its_rates_its_scale_and_hot_water() -> (
    None
):
    from custom_components.vtherm_smart_boiler.coordinator import gas_key

    def key(
        modulation: str = "sensor.modulation_a",
        rates: dict[str, float] | None = None,
        **boiler: Any,
    ) -> str:
        config = _gas_config(modulation=modulation, rates=rates or GAS_RATES, **boiler)
        return gas_key(config, _registry_of)

    original = key()
    assert original != ""
    assert key() == original
    assert key("sensor.modulation_a_renamed") == original  # a rename keeps the registry source
    assert key("sensor.modulation_b") != original
    assert key(rates=GAS_RATES | {"gas_at_min_power": 3.5}) != original
    assert key(rates=GAS_RATES | {"gas_at_max_power": 13.0}) != original
    assert key(modulation_scale="capacity") != key(modulation_scale="range")
    assert key(dhw="none") != key(dhw="combi")
    # The meter's key and the modulation's are never the same: a source swapped changes it.
    meter = gas_key(_gas_config(meter="sensor.meter_a"), _registry_of)
    assert meter != original


def test_the_gas_source_comes_and_goes_with_the_switch_and_the_key_returns_with_it() -> None:
    """The table: the switch off leaves no key; on again with the same source the key is the
    one it was, so the older days count again."""
    from custom_components.vtherm_smart_boiler.coordinator import gas_key

    on = _gas_config(meter="sensor.meter_a", gas_use=True)
    off = _gas_config(meter="sensor.meter_a", gas_use=False)
    again = _gas_config(meter="sensor.meter_a_renamed", gas_use=True)
    assert gas_key(off, _registry_of) == ""
    assert gas_key(on, _registry_of) != ""
    assert gas_key(again, _registry_of) == gas_key(on, _registry_of)
    # The meter gone and the rates used: another key, so the meter's days are left out.
    rated = _gas_config(modulation="sensor.modulation_a", rates=GAS_RATES, gas_use=True)
    assert gas_key(rated, _registry_of) not in ("", gas_key(on, _registry_of))


def test_the_settings_key_gains_nothing_for_the_gas_source() -> None:
    """A new key in ``summary_settings`` would set every kept day aside, the heat loss's with
    them: the gas source lives in each day's own field instead."""
    from custom_components.vtherm_smart_boiler.coordinator import summary_settings

    settings = summary_settings(_gas_config(meter="sensor.meter_a", gas_use=True))
    assert set(settings) == {"options", "parameters", "signals", "weather"}
    assert set(settings["options"]) == {
        "condensing_return",
        "short_burn_s",
        "modulation_scale",
        "has_dhw",
        "setpoint_margin",
    }


async def test_the_coordinator_holds_the_gas_key_from_its_start(hass: HomeAssistant) -> None:
    from custom_components.vtherm_smart_boiler.coordinator import gas_key

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    metered = entry_for(boiler)
    meter = er.async_get(hass).async_get_or_create(
        "sensor", "fake", "gas_meter", suggested_object_id="fake_gas_meter"
    )
    await setup(hass, metered)
    coordinator = metered.runtime_data
    assert coordinator.config.signals[Signal.GAS_METER] == meter.entity_id
    assert coordinator.gas_key != ""
    assert coordinator.gas_key == gas_key(coordinator.config, coordinator._registry_source)
    # The registry source stands for the entity, not its ID: the key is not the ID's.
    assert coordinator.gas_key != gas_key(coordinator.config)
    assert await hass.config_entries.async_unload(metered.entry_id)
    await hass.async_block_till_done()

    unmetered = _entry_with_boiler_section(boiler, gas_use=False)
    await setup(hass, unmetered)
    assert unmetered.runtime_data.gas_key == ""


def _days_without_a_gas_key(
    now: float, entry: MockConfigEntry
) -> tuple[dict[str, dict[str, Any]], dict[float, str]]:
    """Six stored days, long past, none summarised under the settings in force but one, each with
    its own stored ``gas_key``: absent, empty, a number, a list, a text, and absent beside the
    settings in force. The days' starts with the stored key a load must leave as it is."""
    first = float(int(now - 200 * DAY))
    shapes: list[tuple[str, Any]] = [
        ("settings one", ...),  # absent: stored before the field
        ("settings two", ""),
        ("settings three", 7),  # a stored value that is no text
        ("settings four", ["x"]),
        ("settings five", "an-older-source"),  # told: stays
        (_settings_of(entry), ...),  # the settings in force, no key
    ]
    stored: dict[str, dict[str, Any]] = {}
    told: dict[float, str] = {}
    for k, (settings, key) in enumerate(shapes):
        [(label, data)] = _stored_days(first + k * DAY, 1, settings).items()
        data.pop("gas_key", None)
        if key is not ...:
            data["gas_key"] = key
        stored[label] = data
        if key == "an-older-source":
            told[first + k * DAY] = key
    return stored, told


async def test_days_stored_without_a_gas_source_take_the_one_in_force_whatever_their_settings(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """D9 at the first load after an update: every day with no key — absent, empty, or a stored
    value that is no text — takes the key in force, though its settings are other ones (they also
    cover entities that have nothing to do with the gas, so days would be lost for good); a day
    that has a key keeps it; none is dropped; and a save is scheduled."""
    from custom_components.vtherm_smart_boiler.coordinator import SLOW_SAVE_DELAY_S

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    stored, told = _days_without_a_gas_key(now, entry)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {"monitoring_since": now - 300 * DAY, "daily": stored},
    }
    await setup(hass, entry)
    coordinator = entry.runtime_data
    in_force = coordinator.gas_key
    assert in_force != ""
    assert len(coordinator.daily) == 6  # none dropped
    kept = sorted(coordinator.daily.values(), key=lambda d: d.start)
    assert [d.settings for d in kept] == [
        "settings one",
        "settings two",
        "settings three",
        "settings four",
        "settings five",
        _settings_of(entry),
    ]  # the settings are not touched
    assert [d.gas_key for d in kept] == [in_force] * 4 + ["an-older-source", in_force]
    assert {d.start: d.gas_key for d in kept if d.start in told} == told
    # A save was scheduled, within the slow delay: the stamps are written, not kept in memory.
    assert coordinator._save_due is not None
    assert now <= coordinator._save_due <= now + SLOW_SAVE_DELAY_S
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    saved = hass_storage[key]["data"]["daily"]
    assert sorted(day["gas_key"] for day in saved.values()) == sorted(
        [in_force] * 5 + ["an-older-source"]
    )


async def test_days_stored_without_a_gas_source_stay_without_where_none_is_in_force(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """Negative: gas use switched off — a meter still named in the options — leaves no key in
    force, so the days take none; a day's own key stays; nothing is dropped or stamped with
    something else."""
    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = _entry_with_boiler_section(boiler, gas_use=False)
    stored, _told = _days_without_a_gas_key(now, entry)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {"monitoring_since": now - 300 * DAY, "daily": stored},
    }
    await setup(hass, entry)
    coordinator = entry.runtime_data
    assert coordinator.gas_key == ""
    assert len(coordinator.daily) == 6
    kept = sorted(coordinator.daily.values(), key=lambda d: d.start)
    assert [d.gas_key for d in kept] == [""] * 4 + ["an-older-source", ""]


@pytest.mark.parametrize(
    ("gas_in_force", "days", "stamps"),
    [
        (True, "keyed", False),  # every stored day has its key: nothing to stamp
        (True, "none", False),  # no stored day at all
        (False, "unkeyed", False),  # days without a key, but no key in force to give
        (False, "keyed", False),
        (True, "unkeyed", True),  # the positive control: days to stamp, a key to stamp with
    ],
    ids=["every_day_keyed", "no_days", "no_key_in_force", "no_key_in_force_keyed", "to_stamp"],
)
async def test_a_load_with_nothing_to_stamp_schedules_no_save_of_its_own(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    monkeypatch: pytest.MonkeyPatch,
    gas_in_force: bool,
    days: str,
    stamps: bool,
) -> None:
    """The load gives the key in force to the days stored without one and schedules a save only
    where it did: ``_stamp_gas_key`` says whether any day changed, and nothing else the load
    does schedules a save (watched from the start of the load to its end, so that the saves the
    analysis asks for later are not taken for the load's)."""
    from custom_components.vtherm_smart_boiler.coordinator import (
        SAVE_DELAY_S,
        SLOW_SAVE_DELAY_S,
        SmartBoilerCoordinator,
    )

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler) if gas_in_force else _entry_with_boiler_section(boiler, gas_use=False)
    stored: dict[str, dict[str, Any]] = {}
    if days != "none":
        first = float(int(now - 200 * DAY))
        for k in range(4):
            [(label, data)] = _stored_days(first + k * DAY, 1, "settings one").items()
            data.pop("gas_key", None)
            if days == "keyed":
                data["gas_key"] = "an-older-source"
            stored[label] = data
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {"monitoring_since": now - 300 * DAY, "daily": stored},
    }

    stamped: list[bool] = []
    saves: list[float] = []
    due_after_load: list[float | None] = []
    due_when_asked: list[float | None] = []
    inside = False
    original_stamp = SmartBoilerCoordinator._stamp_gas_key
    original_save = SmartBoilerCoordinator.schedule_save
    original_load = SmartBoilerCoordinator._async_load_store

    def stamp(self: SmartBoilerCoordinator) -> bool:
        stamped.append(original_stamp(self))
        return stamped[-1]

    def save(self: SmartBoilerCoordinator, *args: Any, **kwargs: Any) -> None:
        if inside:
            saves.append(args[0] if args else kwargs.get("delay", SAVE_DELAY_S))
        original_save(self, *args, **kwargs)
        if inside:
            due_when_asked.append(self._save_due)

    async def load(self: SmartBoilerCoordinator, at: float) -> None:
        nonlocal inside
        inside = True
        try:
            await original_load(self, at)
        finally:
            inside = False
        due_after_load.append(self._save_due)

    monkeypatch.setattr(SmartBoilerCoordinator, "_stamp_gas_key", stamp)
    monkeypatch.setattr(SmartBoilerCoordinator, "schedule_save", save)
    monkeypatch.setattr(SmartBoilerCoordinator, "_async_load_store", load)
    await setup(hass, entry)
    assert (entry.runtime_data.gas_key != "") is gas_in_force
    assert stamped == [stamps]
    if stamps:
        assert saves == [SLOW_SAVE_DELAY_S]
        assert due_when_asked == [now + SLOW_SAVE_DELAY_S]  # cleared again later in the load
    else:
        assert saves == []
        assert due_after_load == [None]  # no save pending as the load ends
    assert len(entry.runtime_data.daily) == len(stored)


async def test_a_day_kept_is_stamped_with_the_gas_source_in_force(
    hass: HomeAssistant, freezer
) -> None:
    """``_keep_days`` stamps each day it adds — a new one, or one summarised again under other
    settings — with the key in force at that moment; one kept under the same settings is not
    replaced, so it keeps the key it was measured with."""
    from dataclasses import replace

    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler.core.daily import DaySummary

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    now = dt_util.utcnow().timestamp()
    first = float(int(now - 150 * DAY))

    def summary(k: int, settings: str) -> DaySummary:
        return replace(DaySummary.empty(first + k * DAY, first + (k + 1) * DAY), settings=settings)

    coordinator.daily[first] = replace(summary(0, "old"), gas_key="an-older-source")
    coordinator.daily[first + DAY] = replace(summary(1, "same"), gas_key="an-older-source")
    coordinator._keep_days([summary(0, "new"), summary(1, "same"), summary(2, "new")], now)
    assert coordinator.daily[first].settings == "new"
    assert coordinator.daily[first].gas_key == coordinator.gas_key != ""  # summarised again
    assert coordinator.daily[first + 2 * DAY].gas_key == coordinator.gas_key  # a new day
    assert coordinator.daily[first + DAY].gas_key == "an-older-source"  # left as it was


async def test_a_day_kept_while_no_gas_source_is_in_force_is_stamped_with_none(
    hass: HomeAssistant, freezer
) -> None:
    from dataclasses import replace

    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler.core.daily import DaySummary

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = _entry_with_boiler_section(boiler, gas_use=False)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    now = dt_util.utcnow().timestamp()
    start = float(int(now - 150 * DAY))
    fresh = replace(DaySummary.empty(start, start + DAY), settings="new")
    coordinator._keep_days([fresh], now)
    assert coordinator.daily[start].gas_key == ""


async def test_days_before_the_history_are_filled_as_far_as_the_recorder_reaches(
    hass: HomeAssistant, freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W1: the recorder keeps ten days by default, or whatever it was set to: every day it
    still has is summarised, and the search stops where it has no more."""
    from homeassistant.core import State

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    reach = now - 30 * DAY
    asked: list[float] = []

    def significant_states(hass, start_time, *, end_time=None, entity_ids=None, **_kwargs):
        asked.append(start_time.timestamp())
        end = now if end_time is None else end_time.timestamp()
        begin = max(start_time.timestamp(), reach)
        if begin >= end:
            return {}
        flame = boiler.entity(Signal.FLAME)
        rows = []
        t = begin
        while t < end:  # a ten-minute burn every half hour
            moment = datetime.fromtimestamp(t, UTC)
            rows.append(State(flame, "off", {}, last_updated=moment))
            rows.append(State(flame, "on", {}, last_updated=moment + timedelta(minutes=5)))
            rows.append(State(flame, "off", {}, last_updated=moment + timedelta(minutes=15)))
            t += 1800.0
        return {flame: rows}

    class Recorder:
        async def async_add_executor_job(self, target, *args):
            return await hass.async_add_executor_job(target, *args)

    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: Recorder())
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: significant_states)
    hass.config.components.add("recorder")
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    days = sorted(entry.runtime_data.daily)
    assert days[0] == pytest.approx(reach, abs=DAY)  # as far as the recorder reaches
    assert len(days) >= 29
    assert min(asked) > now - 60 * DAY  # it stopped where the recorder had no more


async def test_the_week_where_the_recorder_ends_is_not_read_again(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A day without data is never kept, so the week in which the recorder's data ends was read
    again at every start, and the week before it once more, to find nothing. Where it ends is
    kept now: set up again under the same settings, no day before the rolling history is asked
    for. Under other settings it is asked again, once (another flame entity may reach
    elsewhere); the days found are the same."""
    from homeassistant.core import State

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module
    from custom_components.vtherm_smart_boiler.const import HISTORY_DAYS

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    reach = now - 12.5 * DAY  # the recorder's first data, in the middle of a day
    asked: list[float] = []

    def significant_states(hass, start_time, *, end_time=None, entity_ids=None, **_kwargs):
        asked.append(start_time.timestamp())
        end = dt_now() if end_time is None else end_time.timestamp()
        begin = max(start_time.timestamp(), reach)
        if begin >= end:
            return {}
        flame = boiler.entity(Signal.FLAME)
        rows, t = [], begin
        while t < end:  # a ten-minute burn every half hour
            moment = datetime.fromtimestamp(t, UTC)
            rows.append(State(flame, "off", {}, last_updated=moment))
            rows.append(State(flame, "on", {}, last_updated=moment + timedelta(minutes=5)))
            rows.append(State(flame, "off", {}, last_updated=moment + timedelta(minutes=15)))
            t += 1800.0
        return {flame: [row for row in rows if row.last_updated.timestamp() < end]}

    def dt_now() -> float:
        from homeassistant.util import dt as dt_util

        return dt_util.utcnow().timestamp()

    class Recorder:
        async def async_add_executor_job(self, target, *args):
            return await hass.async_add_executor_job(target, *args)

    def older_reads() -> set[float]:
        # The weeks read before the rolling history, each by where it begins.
        return {t for t in asked if t < dt_now() - HISTORY_DAYS * DAY - 1}

    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: Recorder())
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: significant_states)
    hass.config.components.add("recorder")
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    days = sorted(entry.runtime_data.daily)
    assert days[0] <= reach < days[0] + DAY  # its first local day, partly seen
    assert len(older_reads()) == 2  # the week where it ends, and the empty one before
    key = entry.runtime_data.settings_key
    assert entry.runtime_data._reach == (days[0], key)
    asked.clear()
    freezer.tick(60)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    stored = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]  # written at the unload
    assert stored["reach"] == {"since": days[0], "settings": key}
    assert older_reads() == set()  # nothing before the rolling history asked for again
    assert sorted(entry.runtime_data.daily) == days
    # Other settings: asked again, once — the same days found.
    asked.clear()
    parameters = {"boiler_min_power": 5.0, "boiler_max_power": 25.0}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "parameters": parameters}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(older_reads()) == 2
    assert sorted(entry.runtime_data.daily) == days
    assert entry.runtime_data._reach == (days[0], entry.runtime_data.settings_key)


async def test_the_circuits_flow_and_need_entities_are_not_read_from_the_recorder(
    hass: HomeAssistant, freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A circuit's flow and need entities were read from the recorder for eight days at each
    start, and for every older week, then dropped: the history keeps nothing of them — control
    and the alarms read them live. They are followed still (each change refreshes); the
    recorder is asked only for what the history keeps, a circuit's request entity with it."""
    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    asked = _fake_recorder(hass, monkeypatch, lambda start, end, entity_ids: {})
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    for entity, value in (
        ("sensor.floor_flow", "31.0"),
        ("binary_sensor.floor_asks", "off"),
        ("sensor.floor_needs", "30.0"),
    ):
        hass.states.async_set(entity, value)
    circuits = [
        {"id": "main", "control": "unmixed_shared"},
        {
            "id": "floor",
            "control": "separate",
            "flow_entity": "sensor.floor_flow",
            "request_entity": "binary_sensor.floor_asks",
            "needed_entity": "sensor.floor_needs",
        },
    ]
    entry = entry_for(boiler, circuits=circuits)
    await setup(hass, entry)
    config = entry.runtime_data.config
    assert config.circuit_flow_entities == {"floor": "sensor.floor_flow"}
    assert config.circuit_need_entities == {"floor": "sensor.floor_needs"}
    assert "sensor.floor_flow" in config.watched_entities  # followed still
    read = {entity for query in asked for entity in query["entity_ids"]}
    assert "binary_sensor.floor_asks" in read
    assert read == {
        boiler.entity(Signal.FLAME),
        boiler.entity(Signal.FLOW),
        "binary_sensor.floor_asks",
    }


@pytest.mark.parametrize(("hot_water", "alarm"), [(True, "off"), (False, "on")])
async def test_short_hot_water_draws_are_no_ignition_problem(
    hass: HomeAssistant, freezer, hot_water: bool, alarm: str
) -> None:
    """P47: a combi boiler's short draws are hot water, not flames lost after ignition; the
    same short burns for heating are — 3 or more within 15 min, the call for heat not known (the
    owner's decision of 2026-11-30)."""
    freezer.move_to(datetime(2026, 1, 10, 6, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.DHW_ACTIVE: False})
    entry = entry_for(boiler)
    options = {**entry.options, "boiler": {"class": "read_only", "dhw": "combi"}}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    await setup(hass, entry)
    # Y1: a count is judged with the flame known for half its window at least (12 h a day).
    freezer.tick(timedelta(hours=12))
    for _ in range(12):  # twelve 40-second burns, 4 minutes apart
        freezer.tick(timedelta(minutes=4))
        boiler.set_many({Signal.DHW_ACTIVE: hot_water, Signal.FLAME: True})
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=40))
        boiler.set_many({Signal.FLAME: False, Signal.DHW_ACTIVE: False})
        await hass.async_block_till_done()
    # P-80: the count comes from the analysis' burns, as of its last run.
    await analyse_now(entry.runtime_data)
    await hass.async_block_till_done()
    ignition = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_unstable_ignition"))
    assert ignition.state == alarm


@pytest.mark.parametrize(("rises", "alarm"), [(2, "off"), (3, "on")])
async def test_the_boilers_own_failed_start_count_judges_unstable_ignition(
    hass: HomeAssistant, freezer, rises: int, alarm: str
) -> None:
    """I14.14: with the boiler's own count of unsuccessful burner starts mapped (OpenTherm ID
    113), unstable ignition is judged by its rise over the day — more than 2 warns — and not by
    short burns, which here there are none of."""
    freezer.move_to(datetime(2026, 1, 10, 6, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    counter = "sensor.fake_boiler_failed_starts"
    hass.states.async_set(counter, "40")
    entry = entry_for(boiler)
    signals = {**entry.options["signals"], "failed_ignitions": counter}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={**entry.options, "signals": signals}
    )
    await setup(hass, entry)
    freezer.tick(timedelta(hours=13))
    for count in range(41, 41 + rises):
        freezer.tick(timedelta(minutes=30))
        hass.states.async_set(counter, str(count))
        await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=1))
    await analyse_now(entry.runtime_data)
    await entry.runtime_data.async_refresh()  # the monitor's next run judges the alarms
    await hass.async_block_till_done()
    ignition = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_unstable_ignition"))
    assert ignition.state == alarm


async def test_the_boilers_anti_cycling_time_and_tries_set_the_alarms_limits(
    hass: HomeAssistant, freezer
) -> None:
    """The owner's decision of 2026-11-30: a boiler whose anti-cycling time is 7 min can start
    at most 6.7 times an hour — 7 starts are the alarm, below the default 12; with 5 tries before
    a lockout, 3 failed starts in a day are not."""
    freezer.move_to(datetime(2026, 1, 10, 6, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    counter = "sensor.fake_boiler_failed_starts"
    hass.states.async_set(counter, "40")
    entry = entry_for(boiler)
    options = {
        **entry.options,
        "signals": {**entry.options["signals"], "failed_ignitions": counter},
        # No hot water: every burn heats.
        "boiler": {"dhw": "none", "anti_cycling_min": 7.0, "ignition_tries": 5.0},
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    await setup(hass, entry)
    freezer.tick(timedelta(hours=13))
    for count in range(41, 44):
        freezer.tick(timedelta(minutes=30))
        hass.states.async_set(counter, str(count))
        await hass.async_block_till_done()
    for _ in range(7):  # seven 2-minute burns within the hour
        freezer.tick(timedelta(minutes=6))
        boiler.set(Signal.FLAME, True)
        await hass.async_block_till_done()
        freezer.tick(timedelta(minutes=2))
        boiler.set(Signal.FLAME, False)
        await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=1))
    await analyse_now(entry.runtime_data)
    await entry.runtime_data.async_refresh()  # the monitor's next run judges the alarms
    await hass.async_block_till_done()
    starts = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_frequent_starts"))
    assert (starts.state, starts.attributes["level"], starts.attributes["limit"]) == (
        "on",
        "alarm",
        6.7,
    )
    ignition = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_unstable_ignition"))
    assert (ignition.state, ignition.attributes["limit"]) == ("off", 4.0)
    assert ignition.attributes["basis"] == "last_day"


@pytest.mark.parametrize(("lost", "alarm"), [(False, "off"), (True, "on")])
async def test_a_tpi_zones_short_pulses_are_no_ignition_problem(
    hass: HomeAssistant, freezer, zones: FakeZones, lost: bool, alarm: str
) -> None:
    """R6, A2: a TPI zone at 10 % keeps its duty cycle through the cycle while its relay pulses.
    Burns that follow the relay — lit after it closes, out after it opens — lost no flame; short
    burns going out while the relay is still closed, three in one call for heat, are flames lost
    (the owner's decision of 2026-11-30). The room enters the history as the refresh that follows
    its change reads it (I12.7b)."""
    freezer.move_to(datetime(2026, 1, 10, 6, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    zones.add("living", on_percent=0.1)
    await setup(hass, entry_for(boiler, zones))
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    async def relay(action: str) -> None:
        zones.set("living", hvac_action=action, on_percent=0.1)
        await entry.runtime_data.async_refresh()

    # Y1: a count is judged with the flame known for half its window at least (12 h a day).
    freezer.tick(timedelta(hours=12))
    for _ in range(12):  # twelve five-minute cycles, 30 s on each
        await relay("heating")
        freezer.tick(timedelta(seconds=10))
        boiler.set(Signal.FLAME, True)
        await hass.async_block_till_done()
        if lost:
            for _ in range(2):  # lit again twice in the same call
                freezer.tick(timedelta(seconds=15))
                boiler.set(Signal.FLAME, False)  # out while the relay is still closed
                await hass.async_block_till_done()
                freezer.tick(timedelta(seconds=10))
                boiler.set(Signal.FLAME, True)
                await hass.async_block_till_done()
            freezer.tick(timedelta(seconds=15))
            boiler.set(Signal.FLAME, False)
            freezer.tick(timedelta(seconds=5))
            await relay("idle")
        else:
            freezer.tick(timedelta(seconds=20))
            await relay("idle")
            freezer.tick(timedelta(seconds=2))
            boiler.set(Signal.FLAME, False)  # out once the relay has opened
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=218 if lost else 268))
    # P-80: the count comes from the analysis' burns, as of its last run.
    await analyse_now(entry.runtime_data)
    await hass.async_block_till_done()
    ignition = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_unstable_ignition"))
    assert ignition.state == alarm


async def test_the_gas_unit_follows_the_meter(hass: HomeAssistant) -> None:
    """P70: a meter whose unit is not known at setup does not leave "gas" in the unit."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    meter = boiler.entity(Signal.GAS_METER)
    hass.states.async_set(meter, "unavailable", {})
    entry = entry_for(boiler)
    await setup(hass, entry)
    hass.states.async_set(meter, "1234.5", {"unit_of_measurement": "m³"})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    sensor = hass.states.get(entity_id(hass, entry, "sensor", "gas_per_degree_day"))
    assert sensor.attributes["unit_of_measurement"] == "m³/°C·d"


async def test_invalid_options_fail_setup_with_a_reason(hass: HomeAssistant) -> None:
    # No signal is required any more (X8), and an unknown key is ignored (PB-68): an
    # implausible parameter is refused.
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", options={"parameters": {"boiler_min_power": 0.0}}
    )
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.reason is not None


async def test_missing_entities_show_as_signal_problems(hass: HomeAssistant) -> None:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN))
    boiler.set(Signal.FLAME, False)  # flow and return never appear
    entry = entry_for(boiler)
    await setup(hass, entry)
    connection = hass.states.get(entity_id(hass, entry, "binary_sensor", "connection"))
    assert connection is not None
    assert connection.state == "off"
    assert connection.attributes["problems"] == ["flow"]
    problems = hass.states.get(entity_id(hass, entry, "sensor", "signal_problems"))
    assert problems is not None
    assert problems.state == "2"


@pytest.mark.parametrize(("limit", "stale"), [(None, False), (1800.0, True)])
async def test_a_steady_flow_is_stale_only_past_its_limit(
    hass: HomeAssistant,
    freezer,
    zones: FakeZones,
    monkeypatch: pytest.MonkeyPatch,
    limit: float | None,
    stale: bool,
) -> None:
    """One freshness rule: many sources report only on change, so a flow steady for an hour is
    still fresh — unless its source has earned a shorter age limit (I15.4: the user sets
    none)."""
    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    zones.add("living", hvac_action="heating", valve_open_percent=50)
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    if limit is not None:
        monkeypatch.setattr(entry.runtime_data, "max_age", {Signal.FLOW: limit}.get)
    connection_id = entity_id(hass, entry, "binary_sensor", "connection")
    assert hass.states.get(connection_id).state == "on"
    freezer.tick(timedelta(hours=1))
    zones.set("living", hvac_action="heating", valve_open_percent=50)  # the zone stays fresh
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    await entry.runtime_data.async_refresh()  # whatever the timers did under load
    await hass.async_block_till_done()
    state = hass.states.get(connection_id)
    assert (state.state == "off") is stale
    assert state.attributes["problems"] == (["flow"] if stale else [])


async def test_replayed_history_reaches_the_diagnosis(
    hass: HomeAssistant, freezer, forecasts: FakeForecasts
) -> None:
    from custom_components.vtherm_smart_boiler.core.parameters import (
        Estimate,
        ParameterKey,
        Source,
    )

    start = datetime(2026, 1, 1, tzinfo=UTC).timestamp()
    scenario = Scenario(
        BOILERS["condensing_large"],
        HOUSES["average"],
        radiator_zones(),
        daily_cycle([9.0] * 8),
        days=8,
        start=start,
        step_s=30.0,  # at most MAX_STEP_S (PB-92)
    )
    history = simulate(scenario).history
    freezer.move_to(datetime.fromtimestamp(start, UTC))
    # the forecast fixture set the weather state before the clock moved back: set it again
    hass.states.async_set(WEATHER_ENTITY, "cloudy", {"temperature": 9.0, "temperature_unit": "°C"})
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN, Signal.MODULATION))
    zones = FakeZones(hass)
    for zone_id in history.zones:
        zones.add(zone_id)
    events = replay_events(history, zones)
    apply_event(boiler, zones, events[0][1])
    entry = entry_for(
        boiler,
        zones,
        weather=WEATHER_ENTITY,
        parameters={"boiler_min_power": 4.0, "boiler_max_power": 25.0},
    )
    await setup(hass, entry)
    for t, changes in events[1:]:
        freezer.move_to(datetime.fromtimestamp(t, UTC))
        apply_event(boiler, zones, changes)
    freezer.move_to(datetime.fromtimestamp(start + 8 * DAY, UTC))
    # The first analysis starts in the background at setup; while it runs, another returns at
    # once — so wait for it before running one over the whole history.
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    # The clock jumped 8 days, so the periodic analysis is due. It fires here and is waited for:
    # left to fire on its own, it raced the analysis below — run after it, it judged the load
    # with the building values that analysis had fitted again over these 7 days (shown, never
    # used) in place of the ones set below, and the diagnosis said "load unknown" by the
    # machine's speed (CI, 2026-11-30).
    async_fire_time_changed(hass, datetime.fromtimestamp(start + 8 * DAY + SUMMARY_SECONDS, UTC))
    await hass.async_block_till_done(wait_background_tasks=True)
    await analysis_idle(coordinator)
    # The building as earlier weeks measured it (I14.11: nothing is entered): 0.25 kW/K, 18 °C.
    for key, value in (
        (ParameterKey.LOSS_COEFFICIENT, 0.25),
        (ParameterKey.HEATING_THRESHOLD, 18.0),
    ):
        coordinator.parameters = coordinator.parameters.with_estimate(
            key, Estimate(value, Source.MEASURED, 0.8)
        )
    await analyse_now(coordinator)
    await hass.async_block_till_done()
    diagnosis = hass.states.get(entity_id(hass, entry, "sensor", "verdict"))
    assert diagnosis is not None
    # Every check made — the load too, with the model measured (S-17) — and its row with what
    # its text needs: above 2 °C (18 − 4 / 0.25) the house needs less than the 4 kW minimum.
    assert diagnosis.state in ("fine", "worth_a_look")
    reasons = {r["code"]: r for r in diagnosis.attributes["reasons"]}
    assert "load_unknown" not in reasons
    assert "checks_made" not in reasons
    [load] = [r for code, r in reasons.items() if code.startswith("load_")]
    assert (load["crossover"], load["min_power_kw"]) == (2.0, 4.0)
    assert load["mean_burn_min"] > 0
    assert all("changed_by_control" not in r for r in reasons.values())
    starts = hass.states.get(entity_id(hass, entry, "sensor", "starts_per_hour"))
    assert starts is not None
    assert float(starts.state) > 1.0
    assert forecasts.calls  # snapshots were taken


async def test_everything_stored_survives_a_restart(
    hass: HomeAssistant, hass_storage: dict[str, Any], zones: FakeZones
) -> None:
    """A restart loads what the last run stored and, stopped again, stores the same: the start
    of monitoring (the entry's creation, V1), the measured building values and the day
    summaries. The zones' emitter factors a build before I8.2 stored are no longer kept."""
    from custom_components.vtherm_smart_boiler.core.daily import DaySummary
    from custom_components.vtherm_smart_boiler.core.parameters import ParameterKey, Source

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    living = zones.add("living")
    entry = entry_for(boiler, zones)
    now = datetime.now(UTC).timestamp()
    start = float(int(now - 3 * DAY))
    day = DaySummary(
        start, start + DAY, DAY, 12, 10, 1, 7200.0, 36000.0, 3600.0, 7200.0,
        8.5, None, 4.0, 60.0,
    )  # fmt: skip
    created = float(int(now - 10 * DAY))
    entry.created_at = datetime.fromtimestamp(created, UTC)
    stored = {
        "monitoring_since": created,
        "factors": {living: {"value": 0.8, "at": now - 600, "output_w": None}},
        "measured": {
            "loss_coefficient": {
                "value": 0.25,
                "confidence": 0.6,
                "at": now - DAY,
                "range_share": 0.18,  # I13.4: kept with its range
            }
        },
        "daily": {str(int(start)): day.to_dict()},
    }
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {"version": 1, "key": key, "data": stored}
    await setup(hass, entry)
    coordinator = entry.runtime_data
    assert coordinator.monitoring_since == stored["monitoring_since"]
    assert coordinator.daily == {start: day}
    loss = coordinator.parameters.get(ParameterKey.LOSS_COEFFICIENT).estimate(Source.MEASURED)
    assert loss is not None
    assert (loss.value, loss.confidence, loss.range_share) == (0.25, 0.6, 0.18)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    saved = hass_storage[key]["data"]
    for field_name in ("monitoring_since", "measured", "daily"):
        assert saved[field_name] == stored[field_name], field_name
    assert "factors" not in saved


async def test_a_day_that_cannot_be_true_is_not_stored_again(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    zones: FakeZones,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """I19.9: at load, a day ending more than a day after now is dropped — and not written back
    at the next save —, while one ending less than a day ahead (a clock set back) is kept; a
    count of infinity is a broken day, not a crash; two records of the same day are one; a day
    over a year old goes without a word, as before."""
    from custom_components.vtherm_smart_boiler.core.daily import DaySummary

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler, zones)
    now = datetime.now(UTC).timestamp()
    past = float(int(now - 3 * DAY))
    behind = float(int(now - DAY + 3600))  # ends an hour ahead: a clock set back an hour
    ahead = float(int(now + 3600))  # ends a day and an hour ahead
    old = float(int(now - 400 * DAY))

    def day(start: float) -> dict[str, Any]:
        return DaySummary(
            start, start + DAY, DAY, 12, 10, 1, 7200.0, 36000.0, 3600.0, 7200.0, 8.5, None
        ).to_dict()

    stored = {
        str(int(past)): day(past),
        f"{int(past)}.0": day(past),  # the same day twice
        str(int(behind)): day(behind),
        str(int(ahead)): day(ahead),
        str(int(old)): day(old),
        "endless": {**day(past - DAY), "starts": float("inf")},
    }
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {"version": 1, "key": key, "data": {"daily": stored}}
    with caplog.at_level("WARNING"):
        await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert set(entry.runtime_data.daily) == {past, behind}
    assert f"{int(ahead)} (dated in the future)" in caplog.text
    assert str(int(old)) not in caplog.text
    assert "Ignoring an unreadable stored day summary" in caplog.text
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    saved = hass_storage[key]["data"]["daily"]
    assert saved == {str(int(past)): day(past), str(int(behind)): day(behind)}


async def test_a_new_entry_without_control_owes_nothing(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """V1, R3 and R4: a new monitor-only entry has no stores. Nothing is owed and nothing is
    reported; both stores are written, and only after both were read."""
    from unittest.mock import patch

    from homeassistant.helpers import issue_registry as ir
    from homeassistant.helpers.storage import Store

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    keys = {f"{DOMAIN}.{entry.entry_id}", f"{DOMAIN}.{entry.entry_id}.control"}
    order: list[tuple[str, str]] = []
    load, write = Store.async_load, Store._async_write_data

    async def recorded_load(store: Store[Any]) -> Any:
        if store.key in keys:
            order.append(("read", store.key))
        return await load(store)

    async def recorded_write(store: Store[Any], data: dict[str, Any]) -> None:
        if store.key in keys:
            order.append(("write", store.key))
        await write(store, data)

    # Patched for the setup only: the storage mock's own patches must be undone after these.
    with (
        patch.object(Store, "async_load", recorded_load),
        patch.object(Store, "_async_write_data", recorded_write),
    ):
        await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    reads = [key for action, key in order if action == "read"]
    first_write = next(i for i, (action, _) in enumerate(order) if action == "write")
    assert set(reads[:2]) == keys  # both read ...
    assert all(action == "read" for action, _ in order[:first_write])  # ... before any write
    assert keys <= set(hass_storage)
    assert hass_storage[f"{DOMAIN}.{entry.entry_id}.control"]["data"] == {}
    assert hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]["control_store"] == 1
    assert entry.runtime_data.stored_control == {}
    assert entry.runtime_data.hand_back_unit is None
    issues = ir.async_get(hass)
    for key in ("control_state_unreadable", "hand_back_owed"):
        assert issues.async_get_issue(DOMAIN, f"{key}_{entry.entry_id}") is None
    # F2 of the test report: a new entry's first start is the normal case — information, not a
    # warning or an error.
    said = [record for record in caplog.records if "nothing is owed" in record.getMessage()]
    assert [record.levelname for record in said] == ["INFO"]


async def test_a_lost_control_store_without_control_is_a_warning(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """F2's negative: an entry that has run — its store written by this version, with the
    marker — whose control store is gone. Control is not configured, so nothing is owed, but a
    store that should be there is missing: a warning, as before. With control configured the
    same loss is an error and the boiler is taken as held (``test_stored_options``)."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {"version": 1, "key": key, "data": {"control_store": 1}}
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.hand_back_unit is None
    said = [record for record in caplog.records if "nothing is owed" in record.getMessage()]
    assert [record.levelname for record in said] == ["WARNING"]


def atomic(store: object) -> bool:
    """Whether a Home Assistant store writes atomically: its own flag up to 2026.10, its file
    writer's from 2026.11 (``Store._io``)."""
    io = getattr(store, "_io", store)
    return bool(getattr(io, "_atomic_writes", False))


async def test_both_stores_are_written_atomically(hass: HomeAssistant) -> None:
    """V1, R1: a crash while writing leaves the old file whole, for either store and for every
    place that writes them."""
    from custom_components.vtherm_smart_boiler.coordinator import control_store, main_store

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    assert atomic(coordinator._store)
    assert atomic(coordinator._control_store)
    assert coordinator._control_store.key == f"{DOMAIN}.{entry.entry_id}.control"
    assert atomic(main_store(hass, entry.entry_id))
    assert atomic(control_store(hass, entry.entry_id))


async def test_a_relay_only_entry_monitors_without_boiler_signals(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """X8 (R4): no boiler signal at all — the entry sets up and monitors; the connection is
    unknown (nothing tells), the features name the flame they miss, and no alarm that needs
    burns exists. With the relay path the connection follows the relay."""
    from custom_components.vtherm_smart_boiler.core.signal_check import Feature
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    zones.add("living")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"signals": {}, "zones": [{"entity_id": e} for e in zones.entities.values()]},
    )
    await setup(hass, entry)
    connection = hass.states.get(entity_id(hass, entry, "binary_sensor", "connection"))
    assert connection is not None
    assert connection.state == "unknown"
    assert connection.attributes["problems"] == []
    data = entry.runtime_data.data
    assert data.features[Feature.CYCLES].missing == (Signal.FLAME,)
    registry = er.async_get(hass)
    for kind in ("frequent_starts", "unstable_ignition"):
        unique_id = f"{entry.entry_id}_alarm_{kind}"
        assert registry.async_get_entity_id("binary_sensor", DOMAIN, unique_id) is None


@pytest.mark.parametrize(("shown", "on"), [("off", "on"), ("unavailable", "off")])
async def test_the_connection_follows_the_relay(
    hass: HomeAssistant, zones: FakeZones, shown: str, on: str
) -> None:
    zones.add("living")
    hass.states.async_set("switch.boiler_relay", shown)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "signals": {},
            "boiler": {"class": "on_off"},
            "zones": [{"entity_id": e} for e in zones.entities.values()],
            "control": {"write_path": "relay", "relay_entity": "switch.boiler_relay"},
        },
    )
    await left_control_store(hass, entry)
    await setup(hass, entry)
    connection = hass.states.get(entity_id(hass, entry, "binary_sensor", "connection"))
    assert connection is not None
    assert connection.state == on
    assert connection.attributes["problems"] == ([] if on == "on" else ["relay"])


# --- Y2: cycles, gas and days ----------------------------------------------------------------


def _fake_recorder(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, rows) -> list[dict]:
    """Home Assistant's recorder answered from ``rows(start, end, entity_ids)``: what each read
    asked is returned."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    asked: list[dict] = []

    def significant_states(hass, start_time, *, end_time=None, entity_ids=None, **_kwargs):
        asked.append({"start": start_time, "end": end_time, "entity_ids": list(entity_ids)})
        return rows(start_time, end_time, entity_ids)

    class Recorder:
        async def async_add_executor_job(self, target, *args):
            return await hass.async_add_executor_job(target, *args)

    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: Recorder())
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: significant_states)
    hass.config.components.add("recorder")
    return asked


# The restart the downtime tests share: the plugin last ran at 10:00 (``STOPPED``), Home
# Assistant starts again at 16:00 (``RESTART``); the recorder holds the flame off from 20:00 the
# day before and on from 09:50, and the flow at 40 °C.
RESTART = datetime(2026, 1, 10, 16, tzinfo=UTC)
STOPPED = RESTART.timestamp() - 6 * 3600.0
MIDNIGHT = datetime(2026, 1, 10, tzinfo=UTC).timestamp()


def _alive_key(entry: MockConfigEntry) -> str:
    return f"{DOMAIN}.{entry.entry_id}.alive"


async def _restart(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    monkeypatch: pytest.MonkeyPatch,
    *,
    alive: dict[str, Any] | None = None,
    main: dict[str, Any] | None = None,
    created: datetime | None = None,
) -> MockConfigEntry:
    """Set up an entry at ``RESTART`` over the recorded rows, with the last-run record ``alive``
    (``{"data": ...}``; ``None``: none) and the main store's ``main`` data (``None``: none)."""
    from homeassistant.core import State

    freezer.move_to(RESTART)
    now = RESTART.timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    flame, flow = boiler.entity(Signal.FLAME), boiler.entity(Signal.FLOW)

    def at(t: float) -> datetime:
        return datetime.fromtimestamp(t, UTC)

    def rows(start_time, end_time, entity_ids):
        unit = {"unit_of_measurement": "°C"}
        return {
            flame: [
                State(flame, "off", {}, last_updated=at(now - 20 * 3600.0)),
                State(flame, "on", {}, last_updated=at(STOPPED - 600.0)),
            ],
            flow: [State(flow, "40.0", unit, last_updated=at(now - 20 * 3600.0))],
        }

    _fake_recorder(hass, monkeypatch, rows)
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 40.0})  # burning again at the start
    entry = entry_for(boiler)
    # An entry that has run for a month, unless told otherwise.
    entry.created_at = RESTART - timedelta(days=30) if created is None else created
    key = f"{DOMAIN}.{entry.entry_id}"
    if main is not None:
        hass_storage[key] = {"version": 1, "key": key, "data": main}
    if alive is not None:
        hass_storage[_alive_key(entry)] = {"version": 1, "key": _alive_key(entry)} | alive
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def test_home_assistants_downtime_is_unknown_after_a_restart(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-95 (A11): the plugin's last-run record — a small store of its own — says when it last
    ran: at a clean stop, the stop. Read back from the recorder, the history is unknown from
    then until the first state after the start: a burn that was on when Home Assistant stopped
    does not burn through the six hours it was down. The record goes on: the stop writes it,
    the entry's main store keeps only a copy of the downtimes, and no ``alive_at``."""
    entry = await _restart(
        hass,
        hass_storage,
        freezer,
        monkeypatch,
        alive={"data": {"alive_at": STOPPED, "down": []}},
        main={"monitoring_since": STOPPED - 30 * DAY},
    )
    now = RESTART.timestamp()
    coordinator = entry.runtime_data
    series = coordinator.history.signals[Signal.FLAME]
    water = coordinator.history.signals[Signal.FLOW]
    assert coordinator.down == [(STOPPED, now)]
    assert series.value_at(STOPPED - 60) is True
    assert water.value_at(STOPPED - 60) == 40.0
    assert series.value_at(STOPPED + 60) is None
    assert series.value_at(now - 60) is None
    assert water.value_at(now - 60) is None
    assert series.value_at(now) is True  # known again from the start
    freezer.tick(60)
    assert await hass.config_entries.async_unload(entry.entry_id)
    from custom_components.vtherm_smart_boiler.coordinator import RUN_KEY

    record = hass_storage[_alive_key(entry)]["data"]
    run = hass.data[RUN_KEY]
    assert record == {
        "alive_at": pytest.approx(now + 60),
        "down": [[STOPPED, now]],
        "interface_restarts": [],  # I22.19: none shown
        "interface_watch": None,  # W29: no restart indicator followed (null is an answer)
        "run": run,
    }
    main = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    assert "alive_at" not in main
    assert main["down"] == [[STOPPED, now]]
    # PB-65: set up again in the same Home Assistant run (a reload, the entry enabled again):
    # the recorder ran through it — no downtime, the steady flow known throughout.
    freezer.tick(60)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.down == [(STOPPED, now)]
    assert entry.runtime_data.history.signals[Signal.FLOW].value_at(now + 90) == 40.0
    # Negative: a record from another run (Home Assistant restarted) is a downtime.
    freezer.tick(60)
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.data[RUN_KEY] = "another run"
    freezer.tick(60)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.down == [(STOPPED, now), (now + 180, now + 240)]


async def test_home_assistants_stop_writes_the_last_run_record(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """PB-57: Home Assistant's stop unloads no entry, so the record was written only every ten
    minutes — up to ten minutes before each restart counted as downtime. A shutdown job writes
    it — and the rooms' history (I12.7b) — at the stop, and stays in Home Assistant's list while
    the jobs run; an unload without a stop removes it (negative: nothing of the entry left
    behind)."""
    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    name = f"{DOMAIN} last run"

    def ours() -> list[Any]:
        return [j for j in hass._shutdown_jobs if j.job.name == name]

    assert len(ours()) == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert ours() == []
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(ours()) == 1
    freezer.tick(5 * 60)  # before the ten-minute write
    stop = datetime(2026, 2, 1, 0, 5, tzinfo=UTC).timestamp()
    await ours()[0].job.target()
    await hass.async_block_till_done()
    assert hass_storage[_alive_key(entry)]["data"]["alive_at"] == pytest.approx(stop)
    # I12.7b: the rooms' history too — Home Assistant's stop unloads no entry (PB-57).
    rooms = hass_storage[f"{DOMAIN}.{entry.entry_id}.rooms"]["data"]
    assert rooms["saved_at"] == pytest.approx(stop)
    assert len(ours()) == 1  # the job does not remove itself while the jobs run


@pytest.mark.parametrize("platforms_unload", [False, True])
async def test_the_coordinator_stops_whatever_the_platforms_report(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, platforms_unload: bool
) -> None:
    """PB-59: a failed platform unload left the coordinator running — timers, the state
    listener, store writes and notices — in FAILED_UNLOAD until a restart. It stops either
    way; the platforms' answer is still Home Assistant's (negative: a clean unload)."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    assert coordinator._unsubs

    async def unload_platforms(*_args: Any) -> bool:
        return platforms_unload

    monkeypatch.setattr(hass.config_entries, "async_unload_platforms", unload_platforms)
    assert await hass.config_entries.async_unload(entry.entry_id) is platforms_unload
    expected = ConfigEntryState.NOT_LOADED if platforms_unload else ConfigEntryState.FAILED_UNLOAD
    assert entry.state is expected
    assert coordinator._stopped
    assert coordinator._unsubs == []
    assert not [j for j in hass._shutdown_jobs if j.job.name == f"{DOMAIN} last run"]


async def test_a_control_save_writes_the_entry_store_slowly_unless_the_hold_changed(
    hass: HomeAssistant, freezer
) -> None:
    """PB-60: the entry store — a year of day summaries — was rewritten within 120 s of
    almost every control save. Its copy of the control state now waits the slow delay while
    the boiler's hold and an owed hand-back stay as they are; a change of them is written at
    once (negative)."""
    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler.coordinator import SLOW_SAVE_DELAY_S

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    now = dt_util.utcnow().timestamp()
    for save in ("scheduled", "now"):
        await coordinator.async_save_now()
        assert coordinator._save_due is None
        if save == "scheduled":
            coordinator.schedule_control_save()
        else:
            assert await coordinator.async_save_control_now()
        assert coordinator._save_due == pytest.approx(now + SLOW_SAVE_DELAY_S)
    await coordinator.async_save_now()
    coordinator._main_owed = (True, True)  # the copy says held: the hold changed
    coordinator.schedule_control_save()
    assert coordinator._save_due == pytest.approx(now)


@pytest.mark.parametrize("polling", [False, True])
async def test_the_quick_path_follows_its_own_clock(
    hass: HomeAssistant, freezer, polling: bool
) -> None:
    """PB-62: the monitor's 30-s refresh ran only while an entity listened and polling was
    enabled for the entry; with polling disabled the monitor — and V6's failure window — ran
    only on state changes. It runs on the plugin's own clock either way, once per tick (not
    twice with polling on); after the unload it stops (negative)."""
    from homeassistant.util import dt as dt_util

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    options = entry_for(boiler).options
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, pref_disable_polling=not polling
    )
    await setup(hass, entry)
    coordinator = entry.runtime_data
    refreshes: list[float] = []
    real = coordinator._async_update_data

    async def counted() -> Any:
        refreshes.append(dt_util.utcnow().timestamp())
        return await real()

    coordinator._async_update_data = counted
    for _ in range(3):
        freezer.tick(30)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
    assert len(refreshes) == 3
    assert coordinator.data.now == pytest.approx(dt_util.utcnow().timestamp())
    assert await hass.config_entries.async_unload(entry.entry_id)
    refreshes.clear()
    freezer.tick(60)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert refreshes == []


async def test_a_dev_builds_alive_at_is_read_once(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-95's migration: a build that kept ``alive_at`` in the entry's main store has no
    last-run record; its ``alive_at`` and downtimes are read from the main store once — the
    record is written from then on, the main store no longer carries it."""
    entry = await _restart(
        hass,
        hass_storage,
        freezer,
        monkeypatch,
        main={
            "monitoring_since": STOPPED - 30 * DAY,
            "alive_at": STOPPED,
            "down": [[STOPPED - 2 * DAY, STOPPED - 2 * DAY + 600]],
        },
    )
    now = RESTART.timestamp()
    coordinator = entry.runtime_data
    assert coordinator.down == [(STOPPED - 2 * DAY, STOPPED - 2 * DAY + 600), (STOPPED, now)]
    assert coordinator.history.signals[Signal.FLAME].value_at(STOPPED + 60) is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass_storage[_alive_key(entry)]["data"]["alive_at"] == pytest.approx(now)
    assert "alive_at" not in hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]


@pytest.mark.parametrize(
    "alive",
    [None, {"data": None}, {"data": {"alive_at": "yesterday", "down": []}}, {"data": [1, 2]}],
    ids=["missing", "corrupt", "non_numeric", "not_a_mapping"],
)
async def test_an_unreadable_last_run_record_is_never_no_downtime(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    monkeypatch: pytest.MonkeyPatch,
    alive: dict[str, Any] | None,
) -> None:
    """P-95's negative: without a readable last-run record the downtime is not taken as none —
    it is unknown back to the latest moment the main store shows the plugin running, here the
    end of the day it summarised last (midnight). The recorder's rows since are dropped, the
    way a crash's are: unknown rather than wrong."""
    first = {"monitoring_since": STOPPED - 30 * DAY}
    entry = await _restart(hass, hass_storage, freezer, monkeypatch, alive=alive, main=first)
    coordinator = entry.runtime_data
    kept = _stored_days(MIDNIGHT - DAY, 1, _settings_of(entry))
    now = RESTART.timestamp()
    # The main store holds no day here: its only sign of running is the monitoring start, a
    # month back, so the whole rolling history is unknown — never "no downtime".
    assert coordinator.down == [(now - 8 * DAY, now)]
    assert coordinator.history.signals[Signal.FLAME].value_at(STOPPED - 60) is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    # With a day summarised up to midnight in the main store, the downtime starts there.
    hass_storage.pop(_alive_key(entry), None)
    if alive is not None:
        hass_storage[_alive_key(entry)] = {"version": 1, "key": _alive_key(entry)} | alive
    main = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    main["daily"] = kept
    main.pop("down", None)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    now = datetime.now(UTC).timestamp()
    assert coordinator.down == [(MIDNIGHT, now)]
    series = coordinator.history.signals[Signal.FLAME]
    assert series.value_at(MIDNIGHT - 60) is False  # before it: known
    assert series.value_at(STOPPED - 60) is None  # the rows after it: dropped


@pytest.mark.parametrize(("created_days_ago", "unknown_s"), [(0.001, 86.4), (30, 8 * DAY)])
async def test_without_any_store_the_downtime_counts_from_the_entrys_creation(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    monkeypatch: pytest.MonkeyPatch,
    created_days_ago: float,
    unknown_s: float,
) -> None:
    """P-95's negative: neither the last-run record nor the main store — a first run, or both
    lost. The downtime counts from the entry's creation, never further back than the rolling
    history: a new entry marks only the moments since it was created, and the recorder's
    history from before stays whole; an old one whose stores are lost has the whole rolling
    history unknown."""
    created = RESTART - timedelta(days=created_days_ago)
    entry = await _restart(hass, hass_storage, freezer, monkeypatch, created=created)
    now = RESTART.timestamp()
    coordinator = entry.runtime_data
    assert coordinator.down == [(pytest.approx(now - unknown_s), now)]
    series = coordinator.history.signals[Signal.FLAME]
    assert series.value_at(STOPPED - 60) is (True if created_days_ago < 1 else None)


async def test_the_last_run_record_has_a_store_of_its_own(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-95: after a crash the downtime starts at the last-run record's last write, so it is
    written every ten minutes (provisional, K4) — to a small store of its own. Sixty minutes of
    running with nothing else changing write it six times, and the entry's main store, a year
    of day summaries in it, not at all: many installations run on SD cards or eMMC."""
    start = datetime(2026, 1, 10, 12, tzinfo=UTC)
    freezer.move_to(start)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert coordinator._alive_store.key == _alive_key(entry)
    assert atomic(coordinator._alive_store)
    assert _alive_key(entry) not in hass_storage  # nothing yet: written every ten minutes
    for _ in range(5):  # the start's own save of the main store goes out first, as before
        freezer.tick(60)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    writes = {"main": 0, "alive": 0}

    def spy(store: Any, name: str) -> None:
        write = type(store)._async_write_data

        async def counted(data: Any) -> None:
            writes[name] += 1
            await write(store, data)

        store._async_write_data = counted

    spy(coordinator._store, "main")
    spy(coordinator._alive_store, "alive")
    for _ in range(60):
        freezer.tick(60)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert writes == {"main": 0, "alive": 6}
    record = hass_storage[_alive_key(entry)]["data"]
    assert record["alive_at"] == pytest.approx(start.timestamp() + 60 * 60)


async def test_analysis_during_backfill_keeps_no_partial_days(
    hass: HomeAssistant, freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-53: an analysis copies the history while the recorder is still being read; the
    backfill ends while it runs. Its copy holds only the hours since setup: its days are not
    kept, for a year, as whole ones. The next analysis, with the history back, keeps them."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    release = asyncio.Event()

    async def slow_backfill(self: Any, now: float) -> None:
        await release.wait()

    monkeypatch.setattr(coordinator_module.SmartBoilerCoordinator, "_async_backfill", slow_backfill)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry, background=False)
    coordinator = entry.runtime_data
    freezer.tick(timedelta(days=1))  # a whole day since setup: a day to summarise
    boiler.set(Signal.FLAME, True)
    await hass.async_block_till_done()
    real = coordinator_module.analyse

    def backfill_ends_meanwhile(*args: Any, **kwargs: Any) -> Any:
        coordinator._history_back = True  # the recorder's history arrives while this runs
        return real(*args, **kwargs)

    monkeypatch.setattr(coordinator_module, "analyse", backfill_ends_meanwhile)
    await analyse_now(coordinator)
    assert coordinator.analysis is not None
    assert coordinator.analysis.new_days  # it did summarise the day …
    assert coordinator.daily == {}  # … and kept none of it
    monkeypatch.setattr(coordinator_module, "analyse", real)
    await analyse_now(coordinator)
    assert coordinator.daily  # the history was back when this one copied it
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.mark.parametrize(
    ("change", "kept"),
    [
        ({"parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0,
                         "water_volume": 120.0}}, True),
        ({"signals": "add pressure"}, True),
        # I14.14: the condensing return follows the fuel — oil's dew point, not gas's.
        ({"boiler": {"heat_source": "oil"}}, False),
    ],
)  # fmt: skip
async def test_an_unrelated_option_keeps_the_stored_days(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, change: dict, kept: bool
) -> None:
    """P-87: any option change made every stored day stop counting — the diagnosis shrank to what
    the recorder still held. Only what a day's summary depends on does that now: the water
    volume or a pressure signal keep the days; the fuel, which sets the condensing return, does
    not."""
    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.RETURN: 28.0})
    boiler.set(Signal.PRESSURE, 1.5)
    entry = entry_for(boiler)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "monitoring_since": now - 30 * DAY,
            "daily": _stored_days(now - 20 * DAY, 20, _settings_of(entry)),
        },
    }
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    # The stored days decide (costly starts found, "not changed" — answer K).
    assert entry.runtime_data.analysis.diagnosis.diagnosis.value == "worth_a_look"
    if change.get("signals") == "add pressure":
        signals = dict(entry.options["signals"]) | {"pressure": boiler.entity(Signal.PRESSURE)}
        change = {"signals": signals}
    before = entry.runtime_data
    hass.config_entries.async_update_entry(entry, options={**entry.options, **change})
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert coordinator is not before  # reloaded
    assert (coordinator.settings_key == before.settings_key) is kept
    assert len(coordinator.daily) == 20  # kept in the store either way
    diagnosis = coordinator.analysis.diagnosis.diagnosis.value
    assert diagnosis == ("worth_a_look" if kept else "not_enough_data")


async def test_a_renamed_signal_keeps_the_stored_days(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """PB-17: the day-summary key held the entity IDs, so a rename the plugin follows (P-19)
    dropped every stored day from the diagnosis. It holds the registry entry now: the flame
    entity renamed, the days still count; a different entity mapped instead does not keep
    them (negative)."""
    from custom_components.vtherm_smart_boiler.config import EntryConfig
    from custom_components.vtherm_smart_boiler.coordinator import summary_settings
    from custom_components.vtherm_smart_boiler.core.daily import settings_key

    freezer.move_to(datetime(2026, 2, 1, tzinfo=UTC))
    now = datetime(2026, 2, 1, tzinfo=UTC).timestamp()
    registry = er.async_get(hass)
    flame = registry.async_get_or_create(
        "binary_sensor", "fake_boiler", "flame", suggested_object_id="fake_boiler_flame"
    )
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN))
    assert flame.entity_id == boiler.entity(Signal.FLAME)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.RETURN: 28.0})
    entry = entry_for(boiler)

    def source(entity: str) -> str:
        return flame.id if entity == flame.entity_id else entity

    stored = settings_key(summary_settings(EntryConfig.from_options(entry.options), source))
    assert stored != _settings_of(entry)  # keyed on the registry entry, not the entity ID
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "monitoring_since": now - 30 * DAY,
            "daily": _stored_days(now - 20 * DAY, 20, stored),
        },
    }
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.settings_key == stored
    registry.async_update_entity(flame.entity_id, new_entity_id="binary_sensor.burner")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options["signals"]["flame"] == "binary_sensor.burner"
    hass.states.async_set("binary_sensor.burner", "off")
    coordinator = entry.runtime_data
    assert coordinator.settings_key == stored
    await analyse_now(coordinator)
    assert coordinator.analysis.diagnosis.diagnosis.value == "worth_a_look"
    # Negative: another entity in its place is another source — the days no longer count.
    signals = dict(entry.options["signals"]) | {"flame": "binary_sensor.other_flame"}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "signals": signals})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.settings_key != stored


@pytest.mark.parametrize(("meter", "kept"), [(True, True), (False, False)])
def test_gas_rates_shape_the_days_only_without_a_meter(
    hass: HomeAssistant, meter: bool, kept: bool
) -> None:
    """PB-17: with a gas meter the gas comes from it, so a gas rate entered keeps the stored
    days; without one the rates give the gas, and a changed rate does not (negative)."""
    signals = (Signal.FLAME, Signal.GAS_METER) if meter else (Signal.FLAME, Signal.MODULATION)
    entry = entry_for(FakeBoiler(hass, signals))
    rates = {"gas_at_min_power": 0.4, "gas_at_max_power": 2.5}
    changed = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={**entry.options, "parameters": {**entry.options["parameters"], **rates}},
    )
    assert (_settings_of(changed) == _settings_of(entry)) is kept


async def test_burns_are_classified_per_analysis(
    hass: HomeAssistant, freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-80: the quick path classified the last day's burns at every refresh — every few
    seconds, a day of burns each time. The starts and ignition alarms use the analysis' burns
    now (up to five minutes old); before the first analysis they cannot be judged."""
    from dataclasses import replace

    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module
    from custom_components.vtherm_smart_boiler.core import cycles
    from custom_components.vtherm_smart_boiler.core.alarms import HELD, UNKNOWN_INPUT, AlarmKind

    freezer.move_to(datetime(2026, 1, 10, 6, tzinfo=UTC))
    release = asyncio.Event()

    async def slow_backfill(self: Any, now: float) -> None:
        await release.wait()

    monkeypatch.setattr(coordinator_module.SmartBoilerCoordinator, "_async_backfill", slow_backfill)
    calls: list[int] = []
    real = cycles.classify_burn

    def counted(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(cycles, "classify_burn", counted)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    # Declared without hot water: every burn heats.
    declared = {**entry_for(boiler).options, "boiler": {"class": "read_only", "dhw": "none"}}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=declared)
    await setup(hass, entry, background=False)
    coordinator = entry.runtime_data
    for _ in range(20):  # three-minute burns, one every four minutes: fifteen an hour
        freezer.tick(60)
        boiler.set(Signal.FLAME, True)
        await hass.async_block_till_done()
        freezer.tick(180)
        boiler.set(Signal.FLAME, False)
        await hass.async_block_till_done()
    # The clock's analysis may still run in the background (it classifies burns too): done
    # before the test takes its own count (Z1).
    await analysis_idle(coordinator)
    coordinator.analysis = None  # as before the first analysis
    coordinator._alarms = {}
    calls.clear()
    now = dt_util.utcnow().timestamp()
    assert coordinator.heating_starts(now) is None  # the comfort correction's rule 3: unknown
    await coordinator.async_refresh()
    assert calls == []  # the quick path classifies nothing
    starts = coordinator.data.alarms[AlarmKind.FREQUENT_STARTS]
    assert starts.active is None  # no analysis yet: not judged
    assert starts.reason == UNKNOWN_INPUT
    await analyse_now(coordinator)
    assert calls  # the analysis did
    count = len(calls)
    await coordinator.async_refresh()
    assert len(calls) == count
    starts = coordinator.data.alarms[AlarmKind.FREQUENT_STARTS]
    assert starts.active is True
    assert starts.value == 15  # the starts of the last hour, from the analysis' burns
    seen = coordinator.heating_starts(dt_util.utcnow().timestamp())
    assert seen is not None
    assert len(seen) == 20  # rule 3's two hours hold every burn
    # An analysis that has stopped for three runs judges nothing: the alarm holds (S-16).
    now = dt_util.utcnow().timestamp()
    coordinator.analysis = replace(coordinator.analysis, at=now - 3 * 300 - 1)
    assert coordinator.heating_starts(now) is None  # stopped: rule 3 does not judge
    await coordinator.async_refresh()
    starts = coordinator.data.alarms[AlarmKind.FREQUENT_STARTS]
    assert (starts.active, starts.reason) == (True, HELD)
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_trends_and_the_outdoor_check_age_with_the_analysis(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PB-18: the trend alarms and the outdoor check came from the last successful analysis
    with no age — an analysis failing at every run left them at their last state for good.
    Older than three runs, each trend is not judged: it holds for an hour after that
    analysis, then is unknown; the outdoor check likewise; the failing analysis is shown."""
    from dataclasses import replace

    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module
    from custom_components.vtherm_smart_boiler.core.alarms import (
        HELD,
        UNKNOWN_INPUT,
        Alarm,
        AlarmKind,
    )
    from custom_components.vtherm_smart_boiler.core.signal_check import (
        OutdoorCheck,
        OutdoorStatus,
    )

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    now = dt_util.utcnow().timestamp()
    assert coordinator.analysis is not None
    kind = AlarmKind.PRESSURE_FALLING
    stuck = OutdoorCheck(OutdoorStatus.STUCK)

    def analysed(age: float) -> None:
        at = now - age
        trend = Alarm(kind, True, limit=0.2, known_at=at)
        coordinator.analysis = replace(
            coordinator.analysis, at=at, trends={kind: trend}, outdoor=stuck
        )

    analysed(0)
    assert coordinator.trends(now)[kind].active is True
    assert coordinator.outdoor_check(now) is stuck
    analysed(3 * 300 + 1)  # stopped: not judged, held
    held = coordinator.trends(now)[kind]
    assert (held.active, held.reason) == (True, HELD)
    assert coordinator.outdoor_check(now) is stuck
    analysed(3600 + 1)  # an hour after it: unknown
    gone = coordinator.trends(now)[kind]
    assert (gone.active, gone.reason, gone.limit) == (None, UNKNOWN_INPUT, 0.2)
    assert coordinator.outdoor_check(now) is None
    # Negative: no analysis at all, nothing to show.
    coordinator.analysis = None
    assert coordinator.trends(now) == {}
    assert coordinator.outdoor_check(now) is None
    # The failing analysis is shown, and no longer once it works.
    assert coordinator.analysis_failing is False

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise ValueError("a data-dependent failure")

    real = coordinator_module.analyse
    monkeypatch.setattr(coordinator_module, "analyse", broken)
    await analyse_now(coordinator)
    assert coordinator.analysis_failing is True
    monkeypatch.setattr(coordinator_module, "analyse", real)
    await analyse_now(coordinator)
    assert coordinator.analysis_failing is False


@pytest.mark.parametrize("reported", [True, False])
async def test_gas_used_with_the_burner_off_is_shown_apart(
    hass: HomeAssistant, freezer, reported: bool
) -> None:
    """S-31: the meter counts another consumer too (a cooker). What it counted while the burner
    was known off is left out of heating gas and shown apart, on gas per degree-day; with no
    meter reading there is nothing to show, and the attribute is absent."""
    freezer.move_to(datetime(2026, 1, 10, 12, tzinfo=UTC))
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    meter = boiler.entity(Signal.GAS_METER)
    unit = {"unit_of_measurement": "m³", "device_class": "gas", "state_class": "total_increasing"}
    hass.states.async_set(meter, "100.0" if reported else "unavailable", unit)
    entry = entry_for(boiler)
    await setup(hass, entry)
    freezer.tick(timedelta(hours=1))
    hass.states.async_set(meter, "100.4" if reported else "unavailable", unit)  # the cooker
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=5))
    await analyse_now(entry.runtime_data)
    await hass.async_block_till_done()
    sensor = hass.states.get(entity_id(hass, entry, "sensor", "gas_per_degree_day"))
    assert sensor is not None
    if reported:
        assert sensor.attributes["other_gas"] == pytest.approx(0.4)
        week = entry.runtime_data.analysis.week
        assert week.gas is not None
        assert week.gas.amount == pytest.approx(0.0)  # none of it heating gas
    else:
        assert "other_gas" not in sensor.attributes


# --- Y4 ------------------------------------------------------------------------------------------


EN_TEXTS = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "custom_components/vtherm_smart_boiler/translations/en.json"
    ).read_text(encoding="utf-8")
)


async def test_invalid_options_name_their_reason_in_words(hass: HomeAssistant) -> None:
    """P-74: options this version cannot use stop the entry with the reason the options form
    shows, in Home Assistant's language — not a raw code; a code without a text stands for
    itself."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", options={"boiler": {"class": "no such class"}}
    )
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "invalid_options"
    placeholders = entry.error_reason_translation_placeholders or {}
    assert placeholders["reason"] == EN_TEXTS["options"]["error"]["invalid_boiler"]
    assert "invalid_boiler" not in (entry.reason or "")


async def test_gas_per_degree_day_has_no_unit_until_the_meter_has_one(
    hass: HomeAssistant,
) -> None:
    """P-75: while the meter's unit is not known, the sensor shows neither a unit nor a value —
    never an English "gas"; once the meter reports its unit, both."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    meter = boiler.entity(Signal.GAS_METER)
    hass.states.async_set(meter, "1234.5", {})  # no unit reported yet
    entry = entry_for(boiler)
    await setup(hass, entry)
    await analyse_now(entry.runtime_data)
    sensor_id = entity_id(hass, entry, "sensor", "gas_per_degree_day")
    sensor = hass.states.get(sensor_id)
    assert sensor is not None
    assert "unit_of_measurement" not in sensor.attributes
    assert sensor.state == "unknown"
    hass.states.async_set(meter, "1234.5", {"unit_of_measurement": "m³"})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    sensor = hass.states.get(sensor_id)
    assert sensor is not None
    assert sensor.attributes["unit_of_measurement"] == "m³/°C·d"
    assert "gas" not in sensor.attributes["unit_of_measurement"]


async def test_timestamps_are_iso(hass: HomeAssistant, zones: FakeZones) -> None:
    """P-78: every moment an attribute shows is ISO 8601 — the monitoring start — never seconds
    since the epoch."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    zones.add("living", hvac_action="heating", valve_open_percent=70, on_percent=0.7)
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    registry = er.async_get(hass)
    checked = 0
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        state = hass.states.get(registered.entity_id)
        if state is None:
            continue
        for name, value in state.attributes.items():
            if not (name.endswith("_at") or name.endswith("_since")):
                continue
            checked += 1
            assert value is None or isinstance(value, str), (registered.entity_id, name)
            if value is not None:
                assert datetime.fromisoformat(value).tzinfo is not None, (name, value)
    assert checked >= 1
    diagnosis = hass.states.get(entity_id(hass, entry, "sensor", "verdict"))
    assert diagnosis is not None
    assert isinstance(diagnosis.attributes["monitoring_since"], str)


async def test_change_report_and_forecast_snapshots_need_their_data(
    hass: HomeAssistant, forecasts: FakeForecasts
) -> None:
    """P-100: without degree-days — no outdoor sensor, no weather entity — no change report;
    without a weather entity no forecast snapshots. With them, both are created."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    bare = entry_for(boiler)
    await setup(hass, bare)
    registry = er.async_get(hass)
    for key in ("change_report", "forecast_snapshots"):
        assert registry.async_get_entity_id("sensor", DOMAIN, f"{bare.entry_id}_{key}") is None
    assert await hass.config_entries.async_unload(bare.entry_id)
    with_weather = entry_for(boiler, weather=WEATHER_ENTITY)
    await setup(hass, with_weather)
    for key in ("change_report", "forecast_snapshots"):
        found = registry.async_get_entity_id("sensor", DOMAIN, f"{with_weather.entry_id}_{key}")
        assert found is not None, key


def test_percent_sensors_use_unit_of_ratio() -> None:
    """P-102: the percentage unit Home Assistant asks for since 2026.7."""
    from homeassistant.const import UnitOfRatio

    from custom_components.vtherm_smart_boiler import sensor

    percents = [
        d for d in sensor.BOILER_SENSORS if d.native_unit_of_measurement == UnitOfRatio.PERCENTAGE
    ]
    assert {d.key for d in percents} == {
        "short_burn_share",
        "condensing_share",
        "change_report",
        "room_active_share",  # I14.15
    }
    assert all(type(d.native_unit_of_measurement) is UnitOfRatio for d in percents)
    source = (Path(sensor.__file__)).read_text(encoding="utf-8")
    assert "PERCENTAGE," not in source.replace("UnitOfRatio.PERCENTAGE,", "")


async def test_a_critical_zone_is_named_by_its_circuits_number(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """P-73: the critical zone's name gives the circuit as the options show it — its number —
    not its stored ID; its own states are translated."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    zones.add("living")
    entry = entry_for(
        boiler, zones, circuits=[{"id": "main"}, {"id": "circuit_2", "control": "separate"}]
    )
    options = dict(entry.options)
    options["zones"] = [{"entity_id": zones.entities["living"], "circuit": "main"}]
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    await setup(hass, entry)
    second = hass.states.get(entity_id(hass, entry, "sensor", "critical_zone_circuit_2"))
    assert second is not None
    assert second.name.endswith("circuit 2")
    assert "circuit_2" not in second.name
    assert second.state == "no_active_zone"  # a state with its text (P-73)


def test_every_platform_takes_the_typed_entry() -> None:
    """P-101: the entry's runtime data is typed — every platform, the diagnostics' data aside,
    takes ``SmartBoilerConfigEntry``; the package's ``__init__`` imports it for typing only."""
    import ast
    import inspect

    from custom_components.vtherm_smart_boiler import (
        PLATFORMS,
        binary_sensor,
        button,
        coordinator,
        sensor,
    )

    assert coordinator.SmartBoilerConfigEntry.__value__.__args__ == (  # type: ignore[attr-defined]
        coordinator.SmartBoilerCoordinator,
    )
    platforms = (sensor, binary_sensor, button)
    assert {module.__name__.rsplit(".", 1)[1] for module in platforms} == set(PLATFORMS)
    for module in platforms:
        hints = inspect.get_annotations(module.async_setup_entry)
        assert hints["entry"] == "SmartBoilerConfigEntry", module.__name__
    package = Path(coordinator.__file__).parent / "__init__.py"
    tree = ast.parse(package.read_text(encoding="utf-8"))
    top = [n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "coordinator"]
    assert top == []  # at module level only under TYPE_CHECKING, inside ``if``


def test_entity_classes_have_their_docstrings() -> None:
    """P-77: a class docstring after the attributes is none; each entity class has its own."""
    from custom_components.vtherm_smart_boiler import binary_sensor

    for cls in (
        binary_sensor.AlarmSensor,
        binary_sensor.OutdoorSensorProblem,
        binary_sensor.ConnectionSensor,
        binary_sensor.ControlAlarmSensor,
    ):
        assert cls.__doc__, cls.__name__


async def test_the_continuous_values_stay_in_the_diagnostics(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """P-72: an alarm's value leaves the attributes — a state row per change — and stays in the
    diagnostics, with a zone's flow excess."""
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.PRESSURE))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0, Signal.PRESSURE: 1.5})
    zones.add("living", hvac_action="heating", valve_open_percent=70, on_percent=0.7)
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    alarm = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_pressure_high"))
    assert alarm is not None
    assert "value" not in alarm.attributes
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["alarms"]["pressure_high"]["value"] == 1.5
    (zone,) = result["zones"].values()
    assert zone["heat"]["excess"] is not None


def test_text_attributes_stay_out_of_the_recorder() -> None:
    """P-39: the ``_text`` siblings are the codes again in words — kept out of the recorder, as
    the features' texts are."""
    from custom_components.vtherm_smart_boiler.binary_sensor import (
        ControlStateSensor as ControlSensor,
    )
    from custom_components.vtherm_smart_boiler.core.signal_check import Feature
    from custom_components.vtherm_smart_boiler.sensor import (
        BoilerSensor,
        ControlStateSensor,
        FeaturesSensor,
    )

    for cls, texts in (
        (BoilerSensor, {"reasons_text"}),
        (
            ControlStateSensor,
            {"reasons_text", "blockers_text", "latched_by_text"},
        ),
        (ControlSensor, {"blockers_text", "blocked_by_text"}),  # the switch's place (I11.3)
        (FeaturesSensor, {f"{feature.value}_missing_text" for feature in Feature}),
    ):
        assert texts <= cls._unrecorded_attributes, cls.__name__


async def test_without_the_texts_the_codes_stand_for_themselves(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative (P-39, P-74): texts that cannot be loaded leave the codes shown as they are —
    never an error, never an empty text for a code."""
    from homeassistant.helpers import translation

    # The modules that take the helper by name bind it as they load: loaded before the patch,
    # they keep the real one once it is undone — the page's settings, loaded with the WebSocket
    # commands, would keep the broken one for every later test on the same worker.
    from custom_components.vtherm_smart_boiler import (  # noqa: F401
        _async_options_error_text,
        config_flow,
        settings_ws,
    )
    from custom_components.vtherm_smart_boiler.entity import coded_text

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})

    async def broken(*_args: Any, **_kwargs: Any) -> dict[str, str]:
        raise RuntimeError("no translations")

    monkeypatch.setattr(translation, "async_get_translations", broken)
    entry = entry_for(boiler)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    assert coordinator.texts == {}
    shown = coded_text(coordinator, "sensor", "control_state", "reasons", ("control_off", "x"))
    assert shown == "control_off, x"
    assert await _async_options_error_text(hass, "invalid_boiler") == "invalid_boiler"
    monkeypatch.undo()
    assert await _async_options_error_text(hass, "no_such_code") == "no_such_code"


async def test_the_analysis_runs_every_5_min_and_the_forecast_every_30(
    hass: HomeAssistant, freezer, forecasts: FakeForecasts, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TB-18: once set up, the clock alone runs the analysis every ``SUMMARY_SECONDS`` and takes
    a forecast snapshot every ``FORECAST_SECONDS`` — over an hour, twelve and two."""
    boiler = FakeBoiler(hass, MAIN)
    entry = entry_for(boiler, weather=WEATHER_ENTITY)
    await setup(hass, entry)
    coordinator = entry.runtime_data
    runs: list[bool] = []
    takes: list[float] = []

    async def run_analysis(*_args: Any, **_kwargs: Any) -> None:
        runs.append(True)

    async def take(now: float) -> int:
        takes.append(now)
        return 1

    monkeypatch.setattr(coordinator, "async_run_analysis", run_analysis)
    monkeypatch.setattr(coordinator.forecasts, "async_take", take)
    for _ in range(60):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert len(runs) == 12
    assert len(takes) == 2


@pytest.mark.parametrize(
    ("control", "rooms", "expected"),
    [
        # The rooms the curve serves, all underfloor: the underfloor default.
        ({"write_path": "opentherm_gw"}, ["climate.a"], {"slope": 0.5, "shift": 0.0}),
        # The rooms not known yet (VT has handed none over): the radiators' default.
        ({"write_path": "entity", "curve": {"shift": 2.0}}, [], {"slope": 1.2, "shift": 2.0}),
        # A slope held stays; the relay has no curve.
        ({"write_path": "opentherm_gw", "curve": {"slope": 0.8}}, ["climate.a"], {"slope": 0.8}),
        ({"write_path": "relay"}, ["climate.a"], None),
    ],
    ids=["underfloor", "not_known", "held", "relay"],
)
async def test_the_default_slope_is_stored_once_at_the_upgrade(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    control: dict[str, Any],
    rooms: list[str],
    expected: dict[str, float] | None,
) -> None:
    """I14.12 (minor version 29, the owner's decision of 2026-11-30): the curve has a default. A
    control section that sets the water and holds no slope — its curve never entered — gets it
    stored at the upgrade, by the rooms VT hands over then, so it never moves later: 0.5 where
    the curve's rooms are all underfloor, else 1.2. A slope held stays; the relay has none."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry, vtherm_link

    monkeypatch.setattr(vtherm_link, "rooms", lambda _hass: rooms)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "circuits": [{"id": "main", "control": "unmixed_shared", "underfloor": ["climate.a"]}],
            "control": control,
        },
        version=1,
        minor_version=28,
    )
    entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == 36
    assert entry.options["control"].get("curve") == expected


@pytest.mark.parametrize(
    ("stored", "kept", "reviewed"),
    [(85.0, None, False), (87.0, 87.0, True), (None, None, False)],
    ids=["old_default", "chosen", "nothing_stored"],
)
async def test_an_upgraded_entry_moves_the_old_flue_gas_default_and_reviews_a_chosen_one(
    hass: HomeAssistant, stored: float | None, kept: float | None, reviewed: bool
) -> None:
    """The owner's decision of 2026-11-30 (minor version 30): a stored flue-gas warning of 85 °C,
    the old default, goes so 90 °C applies, with no notice; any other stays, and a fixable
    warning issue asks the user to review it; nothing stored stays as it is. A value changed in
    the options afterwards ends the review: the setup that follows has no issue."""
    from homeassistant.helpers import issue_registry as ir

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.FLUE_GAS))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.FLUE_GAS: 40.0})
    entry = entry_for(boiler)
    monitor = {} if stored is None else {"flue_gas_warning": stored, "flue_gas_alarm": 100.0}
    options = {**entry.options, "monitor": monitor}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=29
    )
    await setup(hass, entry)
    assert entry.minor_version == 36
    assert entry.options.get("monitor", {}).get("flue_gas_warning") == kept
    warning = entry.runtime_data.config.monitor.alarms.flue_gas.warning
    assert warning == (kept or 90.0)
    issue_id = f"changed_default_flue_gas_warning_{entry.entry_id}"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert (issue is not None) == reviewed
    if issue is None:
        return
    assert (issue.is_fixable, issue.severity) == (True, ir.IssueSeverity.WARNING)
    assert issue.translation_placeholders["value"] == "87 °C"
    changed = {**entry.options, "monitor": {"flue_gas_warning": 88.0, "flue_gas_alarm": 100.0}}
    hass.config_entries.async_update_entry(entry, options=changed)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
