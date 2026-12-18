"""W33-D14: the outdoor cut-off's history series, rebuilt from the recorder.

The series (``history.outdoor_cutoff``) says when control held heating off by the cut-off. Live it
is fed by control itself; at a start, a reload or a gap it is read back from the recorder through
the plugin's own binary sensor "Outdoor cut-off": ``on`` means held, ``off`` not held, anything
else unknown. Written from the plan ("Home Assistant layer — the outdoor input", the monitor's
analyses under the cut-off) and the history copy's existing tests, not from the code.

The recorder is the small stand-in of ``test_history_copy`` (it answers as Home Assistant's does).
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import Rig, add_current_entry, options, rig, set_up  # noqa: F401
from .test_history_copy import Recorder

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOUR = 3600.0
SERIES = "outdoor_cutoff"


@pytest.fixture
def recorded(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> Recorder:
    """The recorder the plugin reads at a start, answering from the rows a test gives it."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    fake = Recorder(rig.hass, rig.boiler)
    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: fake)
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: fake.significant_states)
    rig.hass.config.components.add("recorder")
    return fake


def _key(rig: Rig) -> str:
    assert rig.entry is not None
    return f"{DOMAIN}.{rig.entry.entry_id}.history"


def _cutoff_samples(rig: Rig) -> list[tuple[float, Any]]:
    assert rig.entry is not None
    history = rig.entry.runtime_data.history
    return [(s.t, s.value) for s in history.outdoor_cutoff]


async def _set_up_registered(rig: Rig, **control: Any) -> str:
    """The entry set up once, so its entities are in the registry — the recorder is read for
    what the registry names — then unloaded; the cut-off sensor's entity ID returned (``""``
    where the entry has none)."""
    await set_up(rig, add_current_entry(rig, options(rig.zones, **control)))
    assert rig.entry is not None
    found = {e for e in rig.hass.states.async_entity_ids("binary_sensor") if "cut_off" in e}
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return next(iter(found), "")


async def _again(rig: Rig, *, copy: bool | None) -> dict[str, Any]:
    """The entry set up again; ``copy`` False: its copy removed first, so the recorder is read in
    full; True: the copy is expected to be used; ``None``: the copy left as it is, whatever
    follows. What the start read, returned."""
    assert rig.entry is not None
    if copy is False:
        rig.storage.pop(_key(rig), None)
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    read: dict[str, Any] = rig.entry.runtime_data.start_read
    if copy is not None:
        assert read["copy_used"] is copy, read
    return read


def _row(recorder: Recorder, entity: str, t: float, state: str) -> None:
    recorder.rows.append((entity, t, state, {}))


async def test_a_full_read_gives_the_recorded_states_and_unknown_for_anything_else(
    rig: Rig, recorded: Recorder
) -> None:
    """On is held, off is not held; unavailable, unknown and a state of no known word are
    unknown (``None``) — never taken as held, never as not held. In order, no sample lost."""
    entity = await _set_up_registered(rig)
    assert entity
    now = dt_util.utcnow().timestamp()
    rows = [
        (-6 * HOUR, "off", False),
        (-5 * HOUR, "on", True),
        (-4 * HOUR, "unavailable", None),
        (-3 * HOUR, "off", False),
        (-2 * HOUR, "unknown", None),
        (-1 * HOUR, "on", True),
        (-0.5 * HOUR, "maybe", None),
    ]
    for offset, state, _held in rows:
        _row(recorded, entity, now + offset, state)
    await _again(rig, copy=False)
    read = [(t, v) for t, v in _cutoff_samples(rig) if t < now - 60]
    assert [v for _t, v in read] == [held for _o, _s, held in rows]
    assert [t for t, _v in read] == pytest.approx([now + o for o, _s, _h in rows], abs=1)


async def test_no_sensor_in_the_recorder_leaves_the_series_empty(
    rig: Rig, recorded: Recorder
) -> None:
    """The recorder has rows of other entities and none of the cut-off's: nothing is made up —
    no held and no not-held for a day nobody recorded. Negative: a state "on" recorded for
    another entity, even one of the plugin's own, is no row of the cut-off."""
    entity = await _set_up_registered(rig)
    assert entity
    now = dt_util.utcnow().timestamp()
    _row(recorded, "binary_sensor.somebody_elses_cut_off", now - 2 * HOUR, "on")
    _row(recorded, rig.entity("binary_sensor", "control"), now - 2 * HOUR, "on")
    await _again(rig, copy=False)
    assert [v for t, v in _cutoff_samples(rig) if t < now - 60] == []


async def test_with_the_option_off_no_sensor_exists_and_the_series_stays_empty(
    rig: Rig, recorded: Recorder
) -> None:
    """No "Outdoor cut-off" entity (option off): rows of an entity ID it would have had are not
    read, no hold is made up from them, and nothing crashes."""
    assert await _set_up_registered(rig, outdoor_cutoff=False) == ""
    now = dt_util.utcnow().timestamp()
    _row(recorded, "binary_sensor.boiler_outdoor_cut_off", now - 2 * HOUR, "on")
    await _again(rig, copy=False)
    assert [t for t, v in _cutoff_samples(rig) if v is True] == []


async def _copy_with_a_row(rig: Rig, recorded: Recorder, entity: str) -> float:
    """A row of the sensor recorded, the entry read in full and unloaded — its copy written; the
    time of the unload (the copy's end)."""
    _row(recorded, entity, dt_util.utcnow().timestamp() - 3 * HOUR, "off")
    await _again(rig, copy=False)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert _key(rig) in rig.storage
    return dt_util.utcnow().timestamp()


async def test_a_copy_written_without_the_series_is_still_used(
    rig: Rig, recorded: Recorder
) -> None:
    """A copy written before the cut-off was kept names no such series: it is used all the same
    (its absence is no change in what the others are read from), the cut-off's series reads as
    none up to the copy's end — and the gap after the copy is read for it."""
    entity = await _set_up_registered(rig)
    assert entity
    cut = await _copy_with_a_row(rig, recorded, entity)
    stored = rig.storage[_key(rig)]["data"]
    assert SERIES in stored["series"]
    assert SERIES in stored["fingerprint"]["series"]
    del stored["series"][SERIES]
    del stored["fingerprint"]["series"][SERIES]
    rig.freezer.tick(timedelta(hours=2))
    _row(recorded, entity, cut + HOUR, "on")  # recorded after the copy
    await _again(rig, copy=True)
    samples = _cutoff_samples(rig)
    assert [t for t, _v in samples if t < cut - 1] == []  # the copy named none
    assert [(t, v) for t, v in samples if v is True] == [(pytest.approx(cut + HOUR, abs=1), True)]


async def test_a_copy_without_the_series_and_another_difference_is_not_used(
    rig: Rig, recorded: Recorder
) -> None:
    """Negative: the exemption is for the missing cut-off series only — a copy that also lacks
    another series, or names a different source for one, is read in full as always."""
    entity = await _set_up_registered(rig)
    assert entity
    await _copy_with_a_row(rig, recorded, entity)
    stored = rig.storage[_key(rig)]["data"]
    del stored["series"][SERIES]
    del stored["fingerprint"]["series"][SERIES]
    other = next(name for name in stored["fingerprint"]["series"] if name.startswith("signal."))
    stored["fingerprint"]["series"][other] = {**stored["fingerprint"]["series"][other], "unit": "x"}
    read = await _again(rig, copy=None)
    assert read["copy_used"] is False
    assert "signal" in read["copy_not_used_because"]


async def test_a_plugin_downtime_is_unknown_in_the_series_and_the_copy_equals_a_full_read(
    rig: Rig, recorded: Recorder
) -> None:
    """The plugin was not running from its stop to its setup: what the cut-off held before the
    stop is not known to hold through it — unknown from the stop until this run knows again (its
    state at the setup); a state the recorder shows inside the downtime is dropped. The history
    from the copy and the gap is the same, sample for sample, as from a full read."""
    from custom_components.vtherm_smart_boiler.coordinator import RUN_KEY

    entity = await _set_up_registered(rig)
    assert entity
    start = dt_util.utcnow().timestamp()
    _row(recorded, entity, start - 3 * HOUR, "off")
    await _again(rig, copy=False)
    assert rig.entry is not None
    # Control starts to hold, as the sensor shows it live — and the recorder has it.
    rig.freezer.tick(timedelta(hours=1))
    held_at = dt_util.utcnow().timestamp()
    rig.hass.states.async_set(entity, "on")
    _row(recorded, entity, held_at, "on")
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    rig.freezer.tick(timedelta(minutes=10))
    stopped = dt_util.utcnow().timestamp()
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)  # a clean stop
    rig.hass.data[RUN_KEY] = "the next run"
    rig.freezer.tick(timedelta(hours=1))  # down: the plugin runs nothing
    _row(recorded, entity, stopped + 600, "on")  # inside the downtime: not to be trusted
    rig.freezer.tick(timedelta(minutes=55))
    _row(recorded, entity, dt_util.utcnow().timestamp() - 5, "off")  # Home Assistant's start
    rig.freezer.tick(10)
    setup_at = dt_util.utcnow().timestamp()
    await _again(rig, copy=True)
    assert rig.entry.runtime_data.down[-1] == (pytest.approx(stopped, abs=1), setup_at)
    from_copy = [(t, v) for t, v in _cutoff_samples(rig) if t < setup_at + 1]
    assert any(v is True and t < stopped for t, v in from_copy)  # held before the stop
    assert (pytest.approx(stopped, abs=1), None) in from_copy  # unknown from the stop
    assert [t for t, _v in from_copy if stopped + 1 < t < setup_at - 1] == []  # none inside
    assert [v for _t, v in from_copy][-3:] == [True, None, False]  # held, unknown, known again
    assert from_copy[-1] == (pytest.approx(setup_at, abs=1), False)
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    rig.storage.pop(_key(rig), None)
    await _again(rig, copy=False)
    full = [(t, v) for t, v in _cutoff_samples(rig) if t < setup_at + 1]
    assert [v for _t, v in full][-3:] == [True, None, False]
    assert (
        full[-2:] == from_copy[-2:]
    )  # the downtime and its end, as the copy and the gap give them
    assert not any(v is True and stopped + 1 < t < setup_at - 1 for t, v in full)
