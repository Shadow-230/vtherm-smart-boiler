"""The history's copy: a cache of what the recorder holds, so a start or a reload reads the
recorder only since the copy was written — and reads it in full, as before, on any doubt.

The recorder here is a small stand-in that answers as Home Assistant's does (each entity's state
at the start, then its rows strictly after it); ``test_recorder`` checks the copy against Home
Assistant's own recorder."""

from __future__ import annotations

import asyncio
import copy
import logging
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vtherm_smart_boiler.const import DOMAIN, HISTORY_DAYS
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0
START = datetime(2026, 1, 10, 12, tzinfo=UTC)
SIGNALS = (Signal.FLAME, Signal.FLOW)


class Recorder:
    """Home Assistant's recorder as the plugin uses it: rows by entity, each read answered from
    them — the state at the start (where the recorder holds an older state at all), then the rows
    strictly after it and before the end — with its oldest state known."""

    def __init__(self, hass: HomeAssistant, boiler: FakeBoiler) -> None:
        self.hass = hass
        self.boiler = boiler
        self.rows: list[tuple[str, float, str, dict[str, Any]]] = []
        self.asked: list[tuple[float, list[str]]] = []
        self.fail_from: float | None = None  # a read from here on fails
        self.fail_before: float | None = None  # a read from before here fails
        self.oldest: float | None = None  # overrides the oldest state (a purge)
        # The job counted ``hold_at`` waits for ``release`` (a slow database).
        self.jobs = 0
        self.hold_at: int | None = None
        self.held = asyncio.Event()
        self.release = asyncio.Event()

    @property
    def states_manager(self) -> Any:
        oldest = self.oldest
        if oldest is None and self.rows:
            oldest = min(t for _entity, t, _state, _attributes in self.rows)

        class Manager:
            oldest_ts = oldest

        return Manager()

    async def async_add_executor_job(self, target: Any, *args: Any) -> Any:
        self.jobs += 1
        if self.jobs == self.hold_at:
            self.held.set()
            await self.release.wait()
        return await self.hass.async_add_executor_job(target, *args)

    def set(self, values: dict[Signal, Any]) -> None:
        """The boiler's states set now, and recorded."""
        self.boiler.set_many(values)
        now = dt_util.utcnow().timestamp()
        for signal in values:
            state = self.hass.states.get(self.boiler.entity(signal))
            assert state is not None
            self.rows.append((state.entity_id, now, state.state, dict(state.attributes)))

    def significant_states(
        self,
        hass: HomeAssistant,
        start_time: datetime,
        *,
        end_time: datetime | None = None,
        entity_ids: list[str] | None = None,
        include_start_time_state: bool = True,
        **_kwargs: Any,
    ) -> dict[str, list[State]]:
        start = start_time.timestamp()
        end = math.inf if end_time is None else end_time.timestamp()
        self.asked.append((start, list(entity_ids or [])))
        if self.fail_from is not None and start >= self.fail_from:
            raise RuntimeError("the recorder's database is locked")
        if self.fail_before is not None and start < self.fail_before:
            raise RuntimeError("the recorder's database is locked")
        oldest = self.states_manager.oldest_ts
        found: dict[str, list[State]] = {}
        for entity in entity_ids or []:
            mine = sorted(row[1:] for row in self.rows if row[0] == entity)
            rows: list[State] = []
            before = [row for row in mine if row[0] < start]
            if include_start_time_state and oldest is not None and oldest < start and before:
                _t, state, attributes = before[-1]
                rows.append(State(entity, state, attributes, last_updated=start_time))
            for t, state, attributes in mine:
                if start < t < end:
                    moment = datetime.fromtimestamp(t, UTC)
                    rows.append(State(entity, state, attributes, last_updated=moment))
            if rows:
                found[entity] = rows
        return found


@pytest.fixture
def recorder(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> Recorder:
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    fake = Recorder(hass, FakeBoiler(hass, SIGNALS))
    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: fake)
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: fake.significant_states)
    hass.config.components.add("recorder")
    return fake


def _key(entry: MockConfigEntry) -> str:
    return f"{DOMAIN}.{entry.entry_id}.history"


def _entry(boiler: FakeBoiler, **options: Any) -> MockConfigEntry:
    base = {
        "signals": boiler.mapping(),
        "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0},
    }
    return MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=base | options)


def _burns(recorder: Recorder, freezer: Any, hours: int) -> None:
    """A ten-minute burn every half hour, the flow rising and falling with it."""
    for _ in range(hours * 2):
        recorder.set({Signal.FLAME: True, Signal.FLOW: 45.0})
        freezer.tick(timedelta(minutes=10))
        recorder.set({Signal.FLAME: False, Signal.FLOW: 35.0})
        freezer.tick(timedelta(minutes=20))


async def _start(hass: HomeAssistant, recorder: Recorder, freezer: Any) -> MockConfigEntry:
    """Two days recorded, then the entry set up: read in full, the copy written after."""
    freezer.move_to(START)
    _burns(recorder, freezer, 48)
    entry = _entry(recorder.boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def _reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


def _read_from(recorder: Recorder) -> float:
    """Where the earliest read of the rolling history began."""
    window = dt_util.utcnow().timestamp() - HISTORY_DAYS * DAY - 1
    return min(start for start, _entities in recorder.asked if start >= window)


async def test_a_reload_reads_the_recorder_only_since_the_copy(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: Any, recorder: Recorder
) -> None:
    """Every options save reloads the entry, a curve saved from the page too: each read eight
    days of the recorder again. The unload writes the copy; the setup that follows reads the
    copy, then the recorder from its end only — the burns the history holds stay the same."""
    entry = await _start(hass, recorder, freezer)
    now = dt_util.utcnow().timestamp()
    assert _read_from(recorder) == pytest.approx(now - HISTORY_DAYS * DAY)  # in full, once
    assert entry.runtime_data.start_read["copy_used"] is False
    flame = [(s.t, s.value) for s in entry.runtime_data.history.signals[Signal.FLAME]]
    assert len(flame) > 150
    _burns(recorder, freezer, 1)
    recorder.asked.clear()
    await _reload(hass, entry)
    cut = hass_storage[_key(entry)]["data"]["cut"]
    assert cut == math.floor(dt_util.utcnow().timestamp()) - 0.5
    assert min(start for start, _entities in recorder.asked) == cut  # the gap only
    read = entry.runtime_data.start_read
    assert read["copy_used"] is True
    assert read["recorder_read_from"] == cut
    assert read["rows_total"] == 2  # each entity's state at the copy's end
    again = [(s.t, s.value) for s in entry.runtime_data.history.signals[Signal.FLAME]]
    assert again[: len(flame)] == flame
    assert len(again) == len(flame) + 4  # the hour since: two burns
    # An options save that keeps every source: the copy again, the recorder from its end.
    freezer.tick(60)
    recorder.asked.clear()
    parameters = {"boiler_min_power": 5.0, "boiler_max_power": 25.0}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "parameters": parameters}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.start_read["copy_used"] is True
    assert _read_from(recorder) > now  # older days apart: other settings summarise them again


async def test_a_burn_of_a_tenth_of_a_second_is_there_after_a_reload(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: Any, recorder: Recorder
) -> None:
    """O14: the copy kept whole seconds, so a burn shorter than one was gone after a reload (the
    recorder and the live history had it). Two such burns, well before the copy's cut: both
    edges of both are in the history after the reload, to the millisecond, read from the copy."""
    entry = await _start(hass, recorder, freezer)
    base = dt_util.utcnow().timestamp()
    expected: list[tuple[float, bool]] = []
    for on, off in ((0.2, 0.3), (0.6, 0.7)):
        for offset, flame in ((on, True), (off, False)):
            freezer.move_to(datetime.fromtimestamp(base + offset, UTC))
            recorder.set({Signal.FLAME: flame})
            await hass.async_block_till_done()
            expected += [(base + offset, flame)]
    freezer.tick(timedelta(minutes=5))

    def burns() -> list[tuple[float, Any]]:
        flame = entry.runtime_data.history.signals[Signal.FLAME]
        return [(s.t, s.value) for s in flame if base <= s.t < base + 1]

    def same(found: list[tuple[float, Any]]) -> bool:  # to the millisecond, floored
        return len(found) == len(expected) and all(
            value == flame and -1e-6 <= wanted - t < 0.0011
            for (t, value), (wanted, flame) in zip(found, expected, strict=True)
        )

    assert same(burns())  # the live history has them
    await _reload(hass, entry)
    assert hass_storage[_key(entry)]["data"]["format"] == 2
    assert entry.runtime_data.start_read["copy_used"] is True
    assert same(burns()), burns()


def _unit(hass: HomeAssistant, recorder: Recorder) -> None:
    entity = recorder.boiler.entity(Signal.FLOW)
    state = hass.states.get(entity)
    assert state is not None
    hass.states.async_set(entity, "95.0", {**state.attributes, "unit_of_measurement": "°F"})


def _version(hass_storage: dict[str, Any], key: str) -> None:
    hass_storage[key]["data"]["fingerprint"]["plugin"] = "0.1.0"


def _garbled(hass_storage: dict[str, Any], key: str) -> None:
    hass_storage[key]["data"]["series"]["signal.flame"] = "100:1,x"


def _newer_store(hass_storage: dict[str, Any], key: str) -> None:
    hass_storage[key]["version"] = 99


def _format_one(hass_storage: dict[str, Any], key: str) -> None:
    """The copy as the plugin wrote it before the milliseconds (O14): format 1, times in seconds."""
    data = hass_storage[key]["data"]
    data["format"] = 1
    for name, text in data["series"].items():
        steps = [part.partition(":") for part in text.split(",")] if text else []
        data["series"][name] = ",".join(f"{int(step) // 1000}:{value}" for step, _c, value in steps)


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("entities", "series are not the same"),
        ("unit", "unit of signal.flow"),
        ("version", "plugin"),
        ("garbled", "signal.flame cannot be read"),
        ("newer_store", "the copy cannot be read"),
        ("format_one", "another format (1)"),
        ("too_old", "before the window"),
        ("purged", "no longer reaches"),
        ("gap_fails", "could not be read since"),
    ],
)
async def test_a_copy_in_doubt_is_not_used(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
    case: str,
    reason: str,
) -> None:
    """Another set of entities, another unit, a copy of another version or of another format,
    one that does not parse, one older than the window, a gap the recorder's purge has passed,
    a gap that cannot be read: the copy is not used — the log and the diagnostics say why — and
    the recorder is read in full, as before."""
    entry = await _start(hass, recorder, freezer)
    assert await hass.config_entries.async_unload(entry.entry_id)
    key = _key(entry)
    assert key in hass_storage
    cut = hass_storage[key]["data"]["cut"]
    freezer.tick(60)
    if case == "entities":
        recorder.boiler.set(Signal.PRESSURE, 1.5)
        signals = {**entry.options["signals"], "pressure": recorder.boiler.entity(Signal.PRESSURE)}
        hass.config_entries.async_update_entry(entry, options={**entry.options, "signals": signals})
    elif case == "unit":
        _unit(hass, recorder)
    elif case in ("version", "garbled", "newer_store", "format_one"):
        {
            "version": _version,
            "garbled": _garbled,
            "newer_store": _newer_store,
            "format_one": _format_one,
        }[case](hass_storage, key)
    elif case == "too_old":
        freezer.tick(timedelta(days=HISTORY_DAYS + 1))
    elif case == "purged":
        recorder.oldest = cut + 30
    else:
        recorder.fail_from = cut
    recorder.asked.clear()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    read = entry.runtime_data.start_read
    assert read["copy_used"] is False
    assert reason in read["copy_not_used_because"]
    now = dt_util.utcnow().timestamp()
    assert _read_from(recorder) == pytest.approx(now - HISTORY_DAYS * DAY)
    assert entry.runtime_data._history_whole


async def test_without_the_recorders_history_module_nothing_is_read(
    hass: HomeAssistant, freezer: Any, recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The recorder loaded but its history not importable (a Home Assistant that moved it):
    neither the copy nor the recorder is read; the history is what comes live."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    def missing(hass: HomeAssistant) -> Any:
        raise ImportError("no recorder history")

    monkeypatch.setattr(coordinator_module, "_recorder", missing)
    entry = await _start(hass, recorder, freezer)
    assert entry.runtime_data.start_read["copy_not_used_because"] == "no recorder"
    assert recorder.asked == []
    assert not entry.runtime_data._history_whole


async def test_a_copy_built_while_the_entry_unloads_is_not_written_over_the_newer_one(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The hourly copy is built off the event loop; an unload that comes meanwhile writes its
    own, newer one — the hourly one is then not written after it."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    entry = await _start(hass, recorder, freezer)
    coordinator = entry.runtime_data
    cut = hass_storage[_key(entry)]["data"]["cut"]
    real = coordinator_module.history_to_stored

    def unloaded_meanwhile(*args: Any) -> Any:
        coordinator._stopped = True
        return real(*args)

    monkeypatch.setattr(coordinator_module, "history_to_stored", unloaded_meanwhile)
    freezer.tick(timedelta(hours=1))
    await coordinator._async_history_tick(dt_util.utcnow())
    assert hass_storage[_key(entry)]["data"]["cut"] == cut  # not written
    coordinator._stopped = False


async def test_the_copy_is_written_hourly_and_at_home_assistants_stop(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: Any, recorder: Recorder
) -> None:
    """Once the history is whole: every hour, and from Home Assistant's shutdown job — its stop
    unloads no entry (PB-57) —, which stays in the list while the jobs run. A crash costs only a
    longer read of the recorder at the next start."""
    entry = await _start(hass, recorder, freezer)
    first = hass_storage[_key(entry)]["data"]["cut"]
    freezer.tick(timedelta(minutes=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass_storage[_key(entry)]["data"]["cut"] == first  # not yet
    freezer.tick(timedelta(minutes=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    hourly = hass_storage[_key(entry)]["data"]["cut"]
    assert first + 3600 <= hourly <= first + 61 * 60
    name = f"{DOMAIN} last run"
    jobs = [j for j in hass._shutdown_jobs if j.job.name == name]
    assert len(jobs) == 1
    freezer.tick(timedelta(minutes=5))
    await jobs[0].job.target()
    await hass.async_block_till_done()
    assert hass_storage[_key(entry)]["data"]["cut"] == pytest.approx(hourly + 300, abs=1)
    assert len([j for j in hass._shutdown_jobs if j.job.name == name]) == 1


async def test_a_slow_copy_at_the_stop_is_cut_off_and_the_job_stays(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Home Assistant gives its shutdown jobs 20 s together, control's hand-back and heat now's
    return among them: a copy that does not get written in time at the stop is cut off and said;
    the last-run record is written first all the same, the copy left stays as it was, and the
    job does not remove itself while the jobs run."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    entry = await _start(hass, recorder, freezer)
    coordinator = entry.runtime_data
    cut = hass_storage[_key(entry)]["data"]["cut"]
    monkeypatch.setattr(coordinator_module, "STOP_COPY_TIMEOUT_S", 0.01)

    entered = asyncio.Event()

    async def stuck(**_kwargs: Any) -> None:
        if not entered.is_set():  # the stop here; the test's own teardown stops quickly
            entered.set()
            await asyncio.sleep(10)

    monkeypatch.setattr(coordinator, "_async_save_history", stuck)
    name = f"{DOMAIN} last run"
    [job] = [j for j in hass._shutdown_jobs if j.job.name == name]
    freezer.tick(timedelta(minutes=5))
    running = hass.async_create_task(job.job.target())
    await entered.wait()
    freezer.tick(1)  # the clock is frozen: moved past the cap, and the timers told
    async_fire_time_changed(hass)
    await running
    await hass.async_block_till_done()
    assert "The history's copy was not written within 0 s" in caplog.text
    alive = hass_storage[f"{DOMAIN}.{entry.entry_id}.alive"]["data"]["alive_at"]
    assert alive == pytest.approx(dt_util.utcnow().timestamp())
    assert hass_storage[_key(entry)]["data"]["cut"] == cut
    assert len([j for j in hass._shutdown_jobs if j.job.name == name]) == 1


async def test_without_the_whole_history_no_copy_is_written(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """Without a recorder the history holds only what came since setup: a copy of it would pass
    for eight days at the next start. Nothing is written, at the stop either."""
    freezer.move_to(START)
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = _entry(boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.start_read["copy_not_used_because"] == "no recorder"
    freezer.tick(timedelta(hours=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert _key(entry) not in hass_storage


async def test_a_copy_too_big_or_that_cannot_be_written_is_left_and_said(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """More samples than the cap in all (a value flapping on every report): not written, told
    once — the copy left is still a valid one, read with a longer gap. A write that fails is
    logged and changes nothing else."""
    from homeassistant.helpers.storage import Store

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    entry = await _start(hass, recorder, freezer)
    cut = hass_storage[_key(entry)]["data"]["cut"]
    monkeypatch.setattr(coordinator_module, "HISTORY_STORE_MAX_SAMPLES", 10)
    caplog.set_level(logging.INFO)
    for _ in range(2):
        freezer.tick(timedelta(hours=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass_storage[_key(entry)]["data"]["cut"] == cut  # the copy left as it was
    assert caplog.text.count("The history's copy is not written") == 1
    monkeypatch.setattr(coordinator_module, "HISTORY_STORE_MAX_SAMPLES", 400_000)

    async def fail(self: Store[Any], data: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(Store, "async_save", fail)
    freezer.tick(timedelta(hours=1))
    async_fire_time_changed(hass)
    # The copy is written from a background task: wait for it, or the warning may come after
    # the check (seen once on Home Assistant 2026.10.4, 2026-11-30).
    await hass.async_block_till_done(wait_background_tasks=True)
    assert "Could not write the history's copy" in caplog.text
    assert hass_storage[_key(entry)]["data"]["cut"] == cut


async def test_the_copy_goes_with_the_entry(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: Any, recorder: Recorder
) -> None:
    entry = await _start(hass, recorder, freezer)
    assert _key(entry) in hass_storage
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _key(entry) not in hass_storage


async def test_the_start_is_logged_once_with_what_it_read(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """For the owner to confirm the gain on a test instance: one line at information level per
    start — the copy used or why not, the recorder's rows per entity and in all, the samples kept
    per series and in all, how long it took."""
    caplog.set_level(logging.INFO)
    entry = await _start(hass, recorder, freezer)
    lines = [r.getMessage() for r in caplog.records if "The history at the start" in r.message]
    assert len(lines) == 1
    flame = recorder.boiler.entity(Signal.FLAME)
    assert "from the recorder (copy not used: no copy yet)" in lines[0]
    assert f"{flame} " in lines[0]
    assert "signal.flame " in lines[0]
    caplog.clear()
    await _reload(hass, entry)
    lines = [r.getMessage() for r in caplog.records if "The history at the start" in r.message]
    assert len(lines) == 1
    assert "from its copy, then the recorder since" in lines[0]
    assert "2 recorder rows" in lines[0]
    read = copy.deepcopy(entry.runtime_data.start_read)
    assert read["rows"] == {flame: 1, recorder.boiler.entity(Signal.FLOW): 1}
    assert read["samples_total"] == sum(read["samples"].values())


# --- the full read, gently (where the copy cannot be used) -----------------------------------


async def test_the_full_read_waits_for_home_assistant_to_have_started(
    hass: HomeAssistant, freezer: Any, recorder: Recorder
) -> None:
    """While Home Assistant starts, the recorder is not read: its own start comes first, and
    every entity has its state once it has started. A reload, Home Assistant running, reads at
    once."""
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    from homeassistant.core import CoreState

    freezer.move_to(START)
    _burns(recorder, freezer, 2)
    hass.set_state(CoreState.starting)
    entry = _entry(recorder.boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert recorder.asked == []
    assert entry.runtime_data.start_read is None
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert recorder.asked
    assert entry.runtime_data.start_read is not None


async def test_an_entry_unloaded_before_home_assistant_has_started_reads_nothing(
    hass: HomeAssistant, freezer: Any, recorder: Recorder
) -> None:
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    from homeassistant.core import CoreState

    freezer.move_to(START)
    _burns(recorder, freezer, 2)
    hass.set_state(CoreState.starting)
    entry = _entry(recorder.boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    coordinator._start_history(hass)  # even called: a stopped entry starts nothing
    await hass.async_block_till_done(wait_background_tasks=True)
    assert recorder.asked == []
    assert coordinator.start_read is None


def _week_of_burns(recorder: Recorder, freezer: Any) -> None:
    """Nine days: a ten-minute burn every half hour, the water cold between them, the pressure
    steady — a falling-pressure trend can be judged from them, and says no."""
    freezer.move_to(START)
    for _ in range(9 * 48):
        recorder.set({Signal.FLAME: True, Signal.FLOW: 45.0, Signal.PRESSURE: 1.5})
        freezer.tick(timedelta(minutes=10))
        recorder.set({Signal.FLAME: False, Signal.FLOW: 30.0})
        freezer.tick(timedelta(minutes=20))


async def test_the_newest_day_comes_first_and_the_older_days_stay_unknown_until_read(
    hass: HomeAssistant, freezer: Any, recorder: Recorder
) -> None:
    """The full read gives the newest day first, every entity, put in place at once; the older
    days follow an entity-day at a time. Meanwhile they are unknown, as without data: an
    analysis then judges no trend from a day (each needs its days 4 to 8 back), keeps no day
    summary (P-53) and suggests no lowest water temperature (its evidence spans a week); once the
    whole history is in, the trend is judged."""
    from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind

    from .harness import analyse_now

    recorder.boiler.signals = (*SIGNALS, Signal.PRESSURE)
    _week_of_burns(recorder, freezer)
    now = dt_util.utcnow().timestamp()
    recorder.hold_at = 4  # the newest day of the three entities read, then the older days
    entry = _entry(recorder.boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await recorder.held.wait()
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert [start for start, _entities in recorder.asked] == [now - DAY] * 3
    flame = coordinator.history.signals[Signal.FLAME]
    assert flame.first_time == now - DAY  # the newest day only, in place
    assert len(flame) > 40
    await analyse_now(coordinator)
    analysis = coordinator.analysis
    assert analysis is not None
    assert analysis.day.heating.starts + analysis.day.unknown.starts >= 40  # the day: known
    assert analysis.trends[AlarmKind.PRESSURE_FALLING].active is None  # from a day: unknown
    assert coordinator.daily == {}
    assert coordinator.lowest_water is None
    assert not coordinator._history_whole
    recorder.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert coordinator._history_whole
    assert coordinator.history.signals[Signal.FLAME].first_time < now - 7 * DAY
    assert coordinator.analysis.trends[AlarmKind.PRESSURE_FALLING].active is False
    assert coordinator.daily  # kept now
    starts = sorted({start for start, _entities in recorder.asked[3:] if start > now - 9 * DAY})
    assert len(starts) == 8  # the window, a day at a time


async def test_a_row_on_the_edge_of_two_pieces_is_read_once(
    hass: HomeAssistant, freezer: Any, recorder: Recorder
) -> None:
    """The recorder gives the rows strictly after the moment asked from: a row exactly where one
    day's piece ends and the next begins would be lost, were the next asked for from its start.
    It is asked for from just before, and the row is read once."""
    now = START.timestamp() + 9 * DAY
    edge = now - HISTORY_DAYS * DAY + 3 * DAY  # where the fourth day's piece begins
    flow = recorder.boiler.entity(Signal.FLOW)
    unit = {"unit_of_measurement": "°C", "device_class": "temperature"}
    recorder.rows += [
        (flow, edge - 3600, "35.0", unit),
        (flow, edge, "47.5", unit),
        (flow, edge + 3600, "35.0", unit),
    ]
    freezer.move_to(datetime.fromtimestamp(now, UTC))
    recorder.boiler.set_many({Signal.FLAME: False, Signal.FLOW: 35.0})
    entry = _entry(recorder.boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    samples = [(s.t, s.value) for s in entry.runtime_data.history.signals[Signal.FLOW]]
    assert samples.count((edge, 47.5)) == 1


@pytest.mark.parametrize("hold_at", [1, 4])
async def test_a_full_read_stops_with_the_entry(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
    hold_at: int,
) -> None:
    """The entry stopping while the recorder is read — in its newest day, or in the older days:
    the read goes no further, nothing more is put in place, no copy is written."""
    freezer.move_to(START)
    _burns(recorder, freezer, 48)
    recorder.hold_at = hold_at
    entry = _entry(recorder.boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await recorder.held.wait()
    coordinator = entry.runtime_data
    coordinator._stopped = True  # as an unload sets it
    asked = len(recorder.asked)
    recorder.release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(recorder.asked) == asked + 1  # the read held, then nothing
    assert not coordinator._history_whole
    assert _key(entry) not in hass_storage
    coordinator._stopped = False


async def test_a_full_read_that_fails_in_the_older_days_keeps_the_newest_day(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    recorder: Recorder,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The older days cannot be read: logged; the newest day, read and put in place first, stays;
    the history is not whole, so no copy is written of it."""
    freezer.move_to(START)
    _burns(recorder, freezer, 48)
    recorder.fail_before = dt_util.utcnow().timestamp() - DAY - 1
    entry = _entry(recorder.boiler)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert "Could not read the recorder history" in caplog.text
    flame = coordinator.history.signals[Signal.FLAME]
    assert flame.first_time == pytest.approx(dt_util.utcnow().timestamp() - DAY)
    assert not coordinator._history_whole
    assert _key(entry) not in hass_storage
    assert coordinator.start_read["rows_total"] > 0
