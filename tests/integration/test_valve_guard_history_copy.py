"""W61.9 (``docs/en/development/plans/plan-w61-enough-flow.md``, "What tells something wrong
today, and its cure"; the contract ``research/2026-12-31-plan-w61/contract-wave4.md``, sections 2
and 10): the holds' series in the history's copy and rebuilt from the recorder.

- **The copy.** The series (``held``) is written with the others and read back across a reload and
  a restart; a copy written before it, with only the cut-off's series or with neither, is still
  used (its absence is no change in what the others are read from) and the rest of the history
  stays; a copy that is damaged is not used — the recorder is read in full — and a value it holds
  that no kind names is not known, never a hold; the plugin's downtime inside a hold is not known.
- **The rebuild.** Where the recorder is read, the series is the plugin's own binary sensor
  "Heating held" as it was shown: ``on`` a hold whose wanted heat the other series tell, ``off``
  none, anything else not known — whatever its reason attribute says or lacks.

Written from the plan and the contract and the history copy's existing tests, not from the code.
The recorder is the small stand-in of ``test_history_copy``.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any, NamedTuple

import pytest
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.history import HoldKind
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .test_control import Rig, rig  # noqa: F401
from .test_history_copy import Recorder
from .test_valve_guard_history import begin, history, now

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOUR = 3600.0
HELD = "held"
HOLDS = {"held", "idle", "opening", "shown"}  # the values that are a hold, as text


@pytest.fixture
def recorded(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> Recorder:
    """The recorder the plugin reads at a start, answering from the rows a test gives it."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    fake = Recorder(rig.hass, rig.boiler)
    monkeypatch.setattr(coordinator_module, "_recorder", lambda hass: fake)
    monkeypatch.setattr(coordinator_module, "_significant_states", lambda: fake.significant_states)
    rig.hass.config.components.add("recorder")
    return fake


def key(rig: Rig) -> str:
    assert rig.entry is not None
    return f"{DOMAIN}.{rig.entry.entry_id}.history"


def plain(rig: Rig) -> list[tuple[float, str | None]]:
    """The held series as text: a kind read from the copy is a plain text, one made live a
    ``HoldKind``; both are the same kind."""
    return [
        (s.t, None if s.value is None else str(getattr(s.value, "value", s.value)))
        for s in history(rig).held
    ]


def values(rig: Rig) -> list[str | None]:
    return [value for _t, value in plain(rig)]


def before(rig: Rig, t: float) -> list[str | None]:
    """The values told before ``t``."""
    return [value for at, value in plain(rig) if at < t]


def in_order(found: list[Any], wanted: list[Any]) -> bool:
    """Whether ``wanted`` is a subsequence of ``found``."""
    rest = iter(found)
    return all(any(item == value for item in rest) for value in wanted)


async def unload(rig: Rig) -> None:
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def again(rig: Rig, *, copy: bool | None) -> dict[str, Any]:
    """The entry set up again; ``copy`` False: its copy removed first, so the recorder is read in
    full; True: the copy is expected to be used; ``None``: whatever follows. What the start read."""
    assert rig.entry is not None
    if copy is False:
        rig.storage.pop(key(rig), None)
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    read: dict[str, Any] = rig.entry.runtime_data.start_read
    if copy is not None:
        assert read["copy_used"] is copy, read
    return read


async def registered(rig: Rig, **settings: Any) -> str:
    """The entry set up once so its entities are in the registry — the recorder is read for what
    the registry names — then unloaded; the "Heating held" sensor's entity ID."""
    await begin(rig, **settings)
    entity = rig.entity("binary_sensor", "heating_held")
    await unload(rig)
    return entity


def row(
    recorder: Recorder, entity: str, t: float, state: str, attributes: dict[str, Any] | None = None
) -> None:
    recorder.rows.append((entity, t, state, attributes or {}))


class Copy(NamedTuple):
    """What the entry held when its copy was written."""

    cut: float
    flame: list[tuple[float, Any]]
    cutoff: list[tuple[float, Any]]
    held: list[tuple[float, str | None]]


async def hold_in_a_copy(rig: Rig, recorded: Recorder) -> Copy:
    """A flame burn recorded; the entry read in full, the valves too closed and a room calling for
    two minutes — a hold — and unloaded, its copy written."""
    recorded.set({Signal.FLAME: True})
    rig.freezer.tick(300)
    recorded.set({Signal.FLAME: False})
    rig.zones.give_valves("living", 20)
    entity = await registered(rig)
    row(recorded, entity, now() - 3 * HOUR, "off")
    await again(rig, copy=False)
    await rig.advance(150)
    assert values(rig)[-1] == HELD
    flame = [(s.t, s.value) for s in history(rig).signals[Signal.FLAME]]
    cutoff = [(s.t, s.value) for s in history(rig).outdoor_cutoff]
    held = plain(rig)
    await unload(rig)
    assert key(rig) in rig.storage
    return Copy(now(), flame, cutoff, held)


def the_rest_stays(rig: Rig, copy: Copy, *, from_copy: bool = True) -> None:
    """What the others held when the copy was written is in the history as it was. The cut-off's
    series only where the copy was used: the recorder has no row of its sensor in these tests."""
    flame = [(s.t, s.value) for s in history(rig).signals[Signal.FLAME]]
    assert flame[: len(copy.flame)] == copy.flame
    if from_copy:
        cutoff = [(s.t, s.value) for s in history(rig).outdoor_cutoff]
        assert cutoff[: len(copy.cutoff)] == copy.cutoff


# --- the copy -------------------------------------------------------------------------------


async def test_a_hold_goes_through_a_reload_in_the_copy_sample_for_sample(
    rig: Rig, recorded: Recorder
) -> None:
    """A reload reads the copy, and the series is what it was, each sample, its hold standing;
    the hold then goes on as live samples."""
    copy = await hold_in_a_copy(rig, recorded)
    await again(rig, copy=True)
    assert plain(rig)[: len(copy.held)] == copy.held
    assert history(rig).hold_at(copy.cut - 5) is HoldKind.HELD
    the_rest_stays(rig, copy)
    await rig.advance(60)
    assert history(rig).held_back(now())


async def test_the_downtime_of_a_restart_inside_a_hold_is_not_known(
    rig: Rig, recorded: Recorder
) -> None:
    """The plugin was not running from its stop to its setup: what it held before the stop is not
    known to hold through it — unknown from the stop until this run knows again (the state the
    sensor showed at Home Assistant's start); a state the recorder shows inside is not trusted."""
    from custom_components.vtherm_smart_boiler.coordinator import RUN_KEY

    copy = await hold_in_a_copy(rig, recorded)
    stopped = copy.cut
    entity = rig.entity("binary_sensor", "heating_held")
    rig.hass.data[RUN_KEY] = "the next run"  # Home Assistant restarted
    rig.freezer.tick(timedelta(minutes=30))
    row(recorded, entity, stopped + 600, "off")  # inside the downtime: not to be trusted
    rig.freezer.tick(timedelta(minutes=25))
    row(recorded, entity, now() - 5, "on")  # Home Assistant's start: the hold stands
    rig.freezer.tick(10)
    setup_at = now()
    await again(rig, copy=True)
    assert rig.entry is not None
    assert rig.entry.runtime_data.down[-1] == (pytest.approx(stopped, abs=1), setup_at)
    found = history(rig)
    assert found.hold_at(stopped - 5) is HoldKind.HELD  # before the stop: as it was
    assert found.hold_at(stopped + 600) is None  # down: not known, not the "off" recorded there
    assert not found.held_back(stopped + 600)
    assert found.held_wanted_s(stopped + 1, setup_at - 1) == 0
    assert [v for t, v in plain(rig) if stopped + 1 < t < setup_at - 1] == []
    assert in_order(values(rig), [HELD, None])  # held, then unknown through the downtime
    assert values(rig)[-1] in (HELD, "shown")  # and known again once this run knows
    the_rest_stays(rig, copy)


async def test_a_copy_written_before_the_series_is_still_used_and_the_rest_stays(
    rig: Rig, recorded: Recorder
) -> None:
    """A copy with the cut-off's series and not the holds' (the cut-off was kept before the holds
    were): used all the same — what the others held is what it was, the holds' series reads as
    none told up to the copy's end, and the holds after it are live."""
    copy = await hold_in_a_copy(rig, recorded)
    stored = rig.storage[key(rig)]["data"]
    assert HELD in stored["series"]
    assert "outdoor_cutoff" in stored["series"]
    del stored["series"][HELD]
    del stored["fingerprint"]["series"][HELD]
    stored["codes"].pop(HELD, None)
    rig.freezer.tick(timedelta(minutes=5))
    await again(rig, copy=True)
    the_rest_stays(rig, copy)
    assert set(before(rig, copy.cut - 1)) <= {None, "none"}  # the copy told none
    assert not history(rig).held_back(copy.cut - 30)
    await rig.advance(150)
    assert values(rig)[-1] == HELD  # live again


async def test_a_copy_written_before_the_cutoff_was_kept_is_still_used(
    rig: Rig, recorded: Recorder
) -> None:
    """Neither the cut-off's series nor the holds' named (neither in the fingerprint): used, the
    rest of the history as it was."""
    copy = await hold_in_a_copy(rig, recorded)
    stored = rig.storage[key(rig)]["data"]
    for name in (HELD, "outdoor_cutoff"):
        del stored["series"][name]
        del stored["fingerprint"]["series"][name]
        stored["codes"].pop(name, None)
    rig.freezer.tick(timedelta(minutes=5))
    await again(rig, copy=True)
    assert [(s.t, s.value) for s in history(rig).signals[Signal.FLAME]][
        : len(copy.flame)
    ] == copy.flame
    assert set(before(rig, copy.cut - 1)) <= {None, "none"}
    await rig.advance(150)
    assert values(rig)[-1] == HELD


async def test_a_copy_without_the_series_and_another_difference_is_not_used(
    rig: Rig, recorded: Recorder
) -> None:
    """Negative: the exemption is for the missing series only — a copy that also names another
    source differently is read in full as always."""
    await hold_in_a_copy(rig, recorded)
    stored = rig.storage[key(rig)]["data"]
    del stored["series"][HELD]
    del stored["fingerprint"]["series"][HELD]
    other = next(name for name in stored["fingerprint"]["series"] if name.startswith("signal."))
    stored["fingerprint"]["series"][other] = {**stored["fingerprint"]["series"][other], "unit": "x"}
    read = await again(rig, copy=None)
    assert read["copy_used"] is False
    assert "signal" in read["copy_not_used_because"]


def series_as(text: Any) -> Callable[[dict[str, Any]], None]:
    return lambda data: data["series"].__setitem__(HELD, text)


def codes_as(table: Any) -> Callable[[dict[str, Any]], None]:
    return lambda data: data["codes"].__setitem__(HELD, table)


def series_gone(data: dict[str, Any]) -> None:
    del data["series"][HELD]


def codes_gone(data: dict[str, Any]) -> None:
    del data["codes"][HELD]


DAMAGED: dict[str, Callable[[dict[str, Any]], None]] = {
    "series_is_a_number": series_as(5),
    "series_is_a_list": series_as([1, 2]),
    "series_is_none": series_as(None),
    "series_is_gone": series_gone,
    "codes_gone": codes_gone,
    "codes_not_a_list": codes_as("held"),
    "codes_not_text": codes_as([1, 2, 3]),
    "codes_empty": codes_as([]),
    "nan_time": series_as("nan:0"),
    "infinite_time": series_as("inf:0"),
    "text_time": series_as("soon:0"),
    "a_code_no_table_has": series_as("1000:7"),
    "a_negative_code": series_as("1000:-1"),
    "a_code_that_is_no_number": series_as("1000:x"),
    "a_sample_far_in_the_future": series_as("99999999999999:0"),
    "times_out_of_order": series_as("5000:0,-100:0"),
    "a_step_of_hundreds_of_digits": series_as("1" + "0" * 400 + ":0"),
    "a_missing_colon": series_as("1000"),
}


@pytest.mark.parametrize("case", list(DAMAGED), ids=list(DAMAGED))
async def test_a_damaged_holds_series_makes_the_copy_unused_and_the_recorder_is_read_in_full(
    rig: Rig, recorded: Recorder, case: str
) -> None:
    """Wrong types, a time that is NaN, in the future or out of order, a code no table has, the
    series or its codes gone: the copy is not used — the log and the diagnostics say why — the
    history is read from the recorder in full, so the rest of it stays, and nothing crashes. No
    hold is taken from the damage."""
    copy = await hold_in_a_copy(rig, recorded)
    DAMAGED[case](rig.storage[key(rig)]["data"])
    rig.freezer.tick(60)
    setup_at = now()
    read = await again(rig, copy=None)
    assert read["copy_used"] is False
    assert "held" in read["copy_not_used_because"]
    the_rest_stays(rig, copy, from_copy=False)
    assert not set(before(rig, setup_at - 1)) & HOLDS
    assert not history(rig).held_back(setup_at - 7200)


@pytest.mark.parametrize("foreign", ["bogus", "HELD", "", "held ", "5"])
async def test_a_kind_no_one_names_is_not_known_and_never_a_hold(
    rig: Rig, recorded: Recorder, foreign: str
) -> None:
    """A foreign text in a readable copy (a kind of a later version, another case, an empty text):
    the copy is used, the value counts as not known — never a hold, never none — the rest reads."""
    copy = await hold_in_a_copy(rig, recorded)
    stored = rig.storage[key(rig)]["data"]
    table = stored["codes"][HELD]
    table[table.index(HELD)] = foreign
    rig.freezer.tick(60)
    await again(rig, copy=True)
    moments = [t for t, v in plain(rig) if v == foreign]
    assert moments
    for t in moments:
        assert history(rig).hold_at(t + 0.5) is None
        assert not history(rig).held_back(t + 0.5)
    assert history(rig).held_wanted_s(copy.cut - 120, copy.cut - 1) == 0
    the_rest_stays(rig, copy)


async def test_a_time_twice_in_the_copy_keeps_one_sample_in_order(
    rig: Rig, recorded: Recorder
) -> None:
    """Mixed-up: two samples at the same moment — the series keeps one of them, in order, and
    the copy is used."""
    copy = await hold_in_a_copy(rig, recorded)
    stored = rig.storage[key(rig)]["data"]
    parts = stored["series"][HELD].split(",")
    assert len(parts) >= 2
    parts[1] = "0:" + parts[1].partition(":")[2]  # the second sample at the first one's moment
    stored["series"][HELD] = ",".join(parts)
    rig.freezer.tick(60)
    await again(rig, copy=True)
    found = [(t, v) for t, v in plain(rig) if t < copy.cut]
    times = [t for t, _v in found]
    assert times == sorted(times)
    assert len(times) == len(set(times))
    assert found[0] == (copy.held[0][0], copy.held[1][1])  # the later value stands


async def test_the_copy_of_a_clock_set_back_is_not_used_and_none_of_its_holds_follow(
    rig: Rig, recorded: Recorder
) -> None:
    """A copy whose end lies after now (the clock went back) is not used; the recorder is read in
    full, and nothing of the copy's future holds."""
    copy = await hold_in_a_copy(rig, recorded)
    rig.freezer.move_to(dt_util.utc_from_timestamp(copy.cut - 3600))
    read = await again(rig, copy=None)
    assert read["copy_used"] is False
    assert not history(rig).held_back(now() - 60)  # the copy's hold was in the future: gone


# --- the rebuild from the recorder ----------------------------------------------------------


async def test_a_full_read_gives_shown_for_on_none_for_off_and_not_known_for_anything_else(
    rig: Rig, recorded: Recorder
) -> None:
    """``on`` a hold (shown: its wanted heat is told by the other series), ``off`` none;
    ``unavailable``, ``unknown`` and a state of no known word are not known — never a hold, never
    none. In order, no sample lost."""
    entity = await registered(rig)
    t0 = now()
    rows = [
        (-6 * HOUR, "off", "none"),
        (-5 * HOUR, "on", "shown"),
        (-4 * HOUR, "unavailable", None),
        (-3 * HOUR, "off", "none"),
        (-2 * HOUR, "unknown", None),
        (-1 * HOUR, "on", "shown"),
        (-0.5 * HOUR, "maybe", None),
    ]
    for offset, state, _kind in rows:
        row(recorded, entity, t0 + offset, state)
    await again(rig, copy=False)
    read = [(t, v) for t, v in plain(rig) if t < t0 - 60]
    assert [v for _t, v in read] == [kind for _o, _s, kind in rows]
    assert [t for t, _v in read] == pytest.approx([t0 + o for o, _s, _k in rows], abs=1)


async def test_a_shown_hold_is_held_where_vts_helper_was_on_and_idle_where_nobody_asked(
    rig: Rig, recorded: Recorder
) -> None:
    """The sensor says only that heat was held; who wanted it is read from the other series:
    VT's helper on, or a room or a circuit asking — else nobody did."""
    entity = await registered(rig)
    helper = rig.zones.helper
    t0 = now()
    row(recorded, entity, t0 - 6 * HOUR, "off")
    row(recorded, helper, t0 - 6 * HOUR, "off")
    row(recorded, entity, t0 - 5 * HOUR, "on")  # held, VT's helper off: nobody wanted heat
    row(recorded, entity, t0 - 4 * HOUR, "off")
    row(recorded, helper, t0 - 3 * HOUR, "on")
    row(recorded, entity, t0 - 3 * HOUR + 60, "on")  # held, VT's helper on: wanted heat kept back
    row(recorded, entity, t0 - 2 * HOUR, "off")
    await again(rig, copy=False)
    found = history(rig)
    assert found.hold_at(t0 - 5 * HOUR + 600) is HoldKind.IDLE
    assert found.hold_at(t0 - 3 * HOUR + 600) is HoldKind.HELD
    assert found.hold_at(t0 - 4 * HOUR + 600) is HoldKind.NONE
    assert found.hold_at(t0 - 2 * HOUR + 600) is HoldKind.NONE
    assert found.held_back(t0 - 5 * HOUR + 600)  # an idle hold is a hold
    wanted = found.held_wanted_s(t0 - 6 * HOUR, t0 - HOUR)
    assert wanted == pytest.approx(HOUR - 60, abs=5)  # only the hour VT's helper was on counts


@pytest.mark.parametrize(
    ("attributes", "kind"),
    [
        ({}, "shown"),
        ({"reason": None}, "shown"),
        ({"reason": "no_such_reason"}, "shown"),
        ({"reason": 7}, "shown"),
        ({"reason": "least_pause"}, "shown_pause"),  # W4: a hold as well, told apart
        ({"reason": "valves_too_closed", "may_start": "maybe", "openings_sum": "many"}, "shown"),
        ({"reason": "small_rooms_wait", "openings_sum": 0}, "shown_small"),  # W66: told apart
    ],
    ids=[
        "missing",
        "none",
        "unknown",
        "number",
        "the_least_pause",
        "odd_attributes",
        "a_small_room",
    ],
)
async def test_the_reason_attribute_changes_nothing_the_state_decides(
    rig: Rig, recorded: Recorder, attributes: dict[str, Any], kind: str
) -> None:
    """A reason that is missing, unknown, of a later version or contradicts the state: ``on`` is
    a hold all the same, ``off`` is none; the state is what was recorded. Only the least pause's
    reason and a small room's wait say which hold it was."""
    entity = await registered(rig)
    t0 = now()
    row(recorded, entity, t0 - 4 * HOUR, "on", attributes)
    row(recorded, entity, t0 - 2 * HOUR, "off", attributes)  # contradictory: a reason with "off"
    await again(rig, copy=False)
    found = [(t, v) for t, v in plain(rig) if t < t0 - 60]
    assert [v for _t, v in found] == [kind, "none"]
    assert history(rig).held_back(t0 - 3 * HOUR)
    assert not history(rig).held_back(t0 - HOUR)


async def test_no_row_of_the_sensor_leaves_the_series_empty(rig: Rig, recorded: Recorder) -> None:
    """The recorder has rows of other entities and none of the sensor's: no hold is made up and no
    "none" for a day nobody recorded. A state "on" of another entity — even one of the plugin's own
    — is no row of this one."""
    await registered(rig)
    t0 = now()
    row(recorded, "binary_sensor.somebody_elses_heating_held", t0 - 2 * HOUR, "on")
    row(recorded, rig.entity("binary_sensor", "control"), t0 - 2 * HOUR, "on")
    await again(rig, copy=False)
    assert [v for t, v in plain(rig) if t < t0 - 60] == []
    assert not history(rig).held_back(t0 - 2 * HOUR + 10)


async def test_with_every_hold_off_an_earlier_hold_is_still_read(
    rig: Rig, recorded: Recorder
) -> None:
    """The limit and the cut-off were on and held heat, and are off now: "Heating held" is there all
    the same, and the hold of that day is read as it was — no hold is made up after it."""
    await begin(rig, guard=False, cutoff=False)
    entity = rig.entity("binary_sensor", "heating_held")
    await unload(rig)
    t0 = now()
    row(recorded, entity, t0 - 3 * HOUR, "on", {"reason": "outdoor_cutoff"})
    row(recorded, entity, t0 - 2 * HOUR, "off", {"reason": None})
    await again(rig, copy=False)
    assert [v for t, v in plain(rig) if t < t0 - 60] == ["shown", "none"]
    assert history(rig).held_back(t0 - 2.5 * HOUR)
    assert not history(rig).held_back(t0 - HOUR)


async def test_a_gap_after_the_copy_is_read_for_the_sensor_too(
    rig: Rig, recorded: Recorder
) -> None:
    """A copy is used and what the sensor showed since its end is read from the recorder, in
    order: a hold, none, a hold again — each a hold or none as shown, a state of no known word
    not known."""
    copy = await hold_in_a_copy(rig, recorded)
    entity = rig.entity("binary_sensor", "heating_held")
    row(recorded, entity, copy.cut + 600, "on")
    row(recorded, entity, copy.cut + 1800, "off")
    row(recorded, entity, copy.cut + 2400, "unavailable")
    row(recorded, entity, copy.cut + 3600, "on")
    rig.freezer.tick(timedelta(hours=2))
    await again(rig, copy=True)
    after = [(t, v) for t, v in plain(rig) if copy.cut + 1 < t < copy.cut + 5000]
    assert [v for _t, v in after] == ["shown", "none", None, "shown"]
    assert [t for t, _v in after] == pytest.approx(
        [copy.cut + 600, copy.cut + 1800, copy.cut + 2400, copy.cut + 3600], abs=1
    )
    found = history(rig)
    assert found.held_back(copy.cut + 1000)
    assert not found.held_back(copy.cut + 2000)
    assert found.hold_at(copy.cut + 3000) is None
    assert found.held_back(copy.cut + 4000)
