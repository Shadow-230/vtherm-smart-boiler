"""W61.11: what the journal is told of the limit of open valves — ``valves_held`` once the hold has
stood two minutes, dated when it began; ``valves_held_end`` at once, with how long it held —
through the real control (``journal.observed``).

Written from the plan and the contract (``research/2026-12-31-plan-w61/contract-wave5.md``, 2):
told only while the limit bites and heat is wanted; the cut-off's hold and a relay still opening
are none; control off or handed back ends a told hold at once; a reload ends it before "stopped";
at most 24 starts a day, across a restart too; the page's other entries stay. Each scenario reads
the journal as the page and the assistants do (``journal_view``).
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.const import journal_store_key
from custom_components.vtherm_smart_boiler.websocket_api import journal_view

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

START, END = "valves_held", "valves_held_end"
GUARD = {
    "valve_guard": True,
    "valve_guard_start": 50,
    "valve_guard_stop": 25,
    "valve_guard_opening_min": 3,
    "valve_guard_wait_min": 2,
    "outdoor_cutoff": False,
}
ASKS = {"hvac_action": "heating", "valve_open_percent": 60, "on_percent": 0.6}
QUIET = {"hvac_action": "idle", "valve_open_percent": 0, "on_percent": 0.0}
DAY = 86400.0


def all_entries(rig: Rig) -> list[dict[str, Any]]:
    """The journal as the page and the assistants read it; it goes through JSON always."""
    assert rig.entry is not None
    view = journal_view(rig.entry.runtime_data, None)
    assert view is not None
    json.dumps(view, allow_nan=False)
    entries: list[dict[str, Any]] = view["entries"]
    assert [e["at"] for e in entries] == sorted(e["at"] for e in entries)
    return entries


def told(rig: Rig) -> list[dict[str, Any]]:
    """The limit's entries of the journal."""
    return [e for e in all_entries(rig) if e["kind"] in (START, END)]


def kinds_told(rig: Rig) -> list[str]:
    return [e["kind"] for e in told(rig)]


def kinds(rig: Rig) -> list[str]:
    return [e["kind"] for e in all_entries(rig)]


def now(rig: Rig) -> float:
    return rig.freezer.time_to_freeze.timestamp()


def held_state(rig: Rig) -> tuple[str, Any]:
    """The sensor "Heating held": its state and its reason."""
    state = rig.state("binary_sensor", "heating_held")
    return state.state, state.attributes.get("reason")


async def house(rig: Rig, opening: Any = 30, *, on: bool = True, **control: Any) -> Any:
    """One room on one valve at ``opening`` % that asks for heat, the limit on (X 50, Y 25), the
    entry set up and — with ``on`` — control switched on."""
    rig.zones.give_valves("living", opening)
    rig.zones.set("living", **ASKS)
    entry = add_current_entry(rig, options(rig.zones, **{**GUARD, **control}))
    await set_up(rig, entry)
    if on:
        await rig.switch(True)
    return entry


async def hold_told(rig: Rig, opening: Any = 30, **control: Any) -> None:
    """A house whose hold has been told: one start in the journal."""
    await house(rig, opening, **control)
    await rig.advance(130)
    assert kinds_told(rig) == [START]


# --- the start and the end ----------------------------------------------------------------------


async def test_a_hold_under_two_minutes_is_no_entry(rig: Rig) -> None:
    """The valve opens within the wait: nothing told, at the start nor at the end."""
    await house(rig)
    await rig.advance(60)
    assert held_state(rig) == ("on", "valves_too_closed")
    rig.zones.set_valve("living", 60)
    await rig.advance(120)
    assert held_state(rig)[0] == "off"
    assert told(rig) == []


async def test_a_hold_is_told_after_two_minutes_dated_when_it_began(rig: Rig) -> None:
    began = now(rig)
    await house(rig)
    await rig.advance(110)
    assert told(rig) == []
    await rig.advance(30)
    [start] = told(rig)
    assert start["kind"] == START
    assert start["cause"] == "too_closed"
    assert start["value"] == pytest.approx(30.0)
    assert start["threshold"] == pytest.approx(50.0)
    assert start["at"] == pytest.approx(began, abs=20.0)
    assert start["at"] < now(rig) - 100.0  # the moment it began, not the one it was told
    await rig.advance(600, step=60)
    assert kinds_told(rig) == [START]  # told once however long it holds


async def test_the_end_is_at_once_with_how_long_it_held_and_the_figures_last_seen(
    rig: Rig,
) -> None:
    await hold_told(rig)
    [start] = told(rig)
    await rig.advance(100)
    rig.zones.set_valve("living", 40)
    await rig.advance(20)
    rig.zones.set_valve("living", 70)
    opened = now(rig)
    await rig.advance(10)
    assert held_state(rig)[0] == "off"
    [start, end] = told(rig)
    assert end["kind"] == END
    assert end["at"] == pytest.approx(opened, abs=20.0)
    assert end["at"] - start["at"] == pytest.approx(end["duration"], abs=1.0)
    assert end["duration"] > 200
    assert end["cause"] == "too_closed"
    assert end["threshold"] == pytest.approx(50.0)
    assert end["value"] <= 70.0


async def test_a_hold_that_comes_again_is_told_again(rig: Rig) -> None:
    await hold_told(rig)
    rig.zones.set_valve("living", 70)
    await rig.advance(30)
    rig.zones.set_valve("living", 20)
    await rig.advance(500, step=20)
    assert kinds_told(rig) == [START, END, START]
    first, _end, second = told(rig)
    assert second["at"] > first["at"]
    assert second["value"] == pytest.approx(20.0)


async def test_the_entries_of_a_run_stay_in_time_order_with_the_others_beside_them(
    rig: Rig,
) -> None:
    """The start is dated when the hold began, earlier than an entry journaled meanwhile: it
    stands before it, and every other entry is still there (took over, the water)."""
    await house(rig)
    await rig.advance(60)
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    journal.lowest_water_found(now(rig), 38.0, 35.0)
    await rig.advance(80)
    entries = all_entries(rig)  # also asserts the time order
    order = [e["kind"] for e in entries]
    assert order.index(START) < order.index("lowest_water_found")
    for kind in ("started", "took_over"):
        assert kind in order


async def test_the_other_entries_are_still_told_beside_the_hold(rig: Rig) -> None:
    await house(rig)
    await rig.advance(200)
    order = kinds(rig)
    assert order[0] == "started"
    assert "took_over" in order
    assert START in order


# --- a change of cause ---------------------------------------------------------------------------


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "abc", "nan", "-5", "150", ""])
async def test_a_valve_that_cannot_be_read_is_a_hold_not_known(rig: Rig, reading: str) -> None:
    """Negative (wrong, missing): a valve with no reading — never guessed as closed or open — is
    told as its own cause, with figures that are numbers or none."""
    await house(rig, reading)
    await rig.advance(400, step=20)
    assert held_state(rig) == ("on", "valves_not_known")
    assert kinds_told(rig) == [START]
    [start] = told(rig)
    assert start["cause"] == "not_known"
    for key in ("value", "threshold"):
        assert start.get(key) is None or math.isfinite(start[key])


async def test_a_valve_lost_that_gone_from_home_assistant_is_a_hold_not_known(rig: Rig) -> None:
    await house(rig, None)
    await rig.advance(400, step=20)
    assert held_state(rig) == ("on", "valves_not_known")
    assert [e["cause"] for e in told(rig)] == ["not_known"]


async def test_a_change_of_cause_in_a_told_hold_is_one_more_start_after_two_minutes_no_end(
    rig: Rig,
) -> None:
    """The hold stays one hold: the new cause is told as one more start, dated when it changed,
    once it has stood two minutes — and no end comes between."""
    await hold_told(rig)
    changed = now(rig)
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(100, step=20)
    assert kinds_told(rig) == [START]  # not yet two minutes
    await rig.advance(300, step=20)
    assert held_state(rig) == ("on", "valves_not_known")
    assert kinds_told(rig) == [START, START]
    first, second = told(rig)
    assert (first["cause"], second["cause"]) == ("too_closed", "not_known")
    assert second["at"] == pytest.approx(changed, abs=20.0)
    assert second["at"] < now(rig) - 100.0


async def test_the_one_end_tells_the_cause_last_told_and_the_time_from_the_first_start(
    rig: Rig,
) -> None:
    await hold_told(rig)
    began = told(rig)[0]["at"]
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(300, step=20)
    assert kinds_told(rig) == [START, START]
    rig.zones.set_valve("living", 70)
    await rig.advance(60, step=20)
    assert held_state(rig)[0] == "off"
    assert kinds_told(rig) == [START, START, END]
    end = told(rig)[2]
    assert end["cause"] == "not_known"
    assert end["duration"] == pytest.approx(end["at"] - began, abs=2.0)
    assert end["duration"] > 300


async def test_a_stop_after_a_told_change_ends_with_the_cause_told_and_the_time_from_the_first(
    rig: Rig,
) -> None:
    """Switching control off after the change was told: the start, the one more start, the one
    end (at the stop) with the new cause."""
    await hold_told(rig)
    began = told(rig)[0]["at"]
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(200, step=20)
    await rig.switch(False)
    assert kinds_told(rig) == [START, START, END]
    end = told(rig)[2]
    assert end["cause"] == "not_known"
    assert end["duration"] == pytest.approx(end["at"] - began, abs=2.0)


async def test_a_stop_before_the_change_was_told_ends_with_the_cause_told(rig: Rig) -> None:
    await hold_told(rig)
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(60, step=20)
    await rig.switch(False)
    assert kinds_told(rig) == [START, END]
    assert told(rig)[1]["cause"] == "too_closed"


async def test_a_restart_after_a_told_change_tells_a_new_hold_and_counts_the_starts_told(
    rig: Rig,
) -> None:
    """A stop after a told change, control on again: a new hold begins, told after two minutes;
    the two starts told before still count toward the day's 24."""
    await hold_told(rig)
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(200, step=20)
    await rig.switch(False)
    await rig.advance(60, step=20)
    await rig.switch(True)
    await rig.advance(200, step=20)
    assert kinds_told(rig) == [START, START, END, START]


async def test_a_cause_that_comes_back_before_it_was_told_tells_nothing(rig: Rig) -> None:
    await hold_told(rig)
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(60, step=20)
    rig.zones.set_valve("living", 30)
    await rig.advance(300, step=20)
    assert held_state(rig) == ("on", "valves_too_closed")
    assert kinds_told(rig) == [START]


async def test_a_cause_flickering_every_30_seconds_for_an_hour_tells_one_start_and_no_more(
    rig: Rig,
) -> None:
    await hold_told(rig)
    for step in range(120):
        rig.zones.set_valve("living", "unavailable" if step % 2 == 0 else 30)
        await rig.advance(30, step=10)
    assert kinds_told(rig) == [START]
    rig.zones.set_valve("living", 70)
    await rig.advance(60, step=20)
    assert kinds_told(rig) == [START, END]
    assert told(rig)[1]["cause"] == "too_closed"


async def test_a_change_of_cause_before_the_start_was_told_is_no_end(rig: Rig) -> None:
    await house(rig)
    await rig.advance(60)
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(400, step=20)
    assert END not in kinds_told(rig)
    assert [e["cause"] for e in told(rig)] == ["not_known"]


# --- when nothing is told ------------------------------------------------------------------


async def test_a_hold_nobody_wants_heat_through_is_no_entry(rig: Rig) -> None:
    """Valves closed but no room wants heat: the limit keeps nothing back that anyone wants."""
    await house(rig, 0)
    rig.zones.set("living", **QUIET)
    await rig.advance(600, step=30)
    assert told(rig) == []
    rig.zones.set_valve("living", "unavailable")
    await rig.advance(600, step=30)
    assert told(rig) == []


async def test_a_relay_still_opening_is_no_hold_and_no_entry(rig: Rig) -> None:
    """A room on a relay that has just come on: the boiler waits (``valves_opening``) and the
    journal is told nothing, however long it waits."""
    rig.zones.give_relays("living", ["on"])
    rig.zones.set("living", hvac_action="heating", on_percent=0.6)
    await set_up(rig, add_current_entry(rig, options(rig.zones, **GUARD)))
    await rig.switch(True)
    await rig.advance(150)
    call = rig.state("binary_sensor", "boiler_called").attributes.get("call_reason")
    assert call == "valves_opening"
    assert held_state(rig)[0] == "off"
    assert told(rig) == []


async def test_the_cutoffs_hold_is_no_valve_entry(rig: Rig) -> None:
    """A warm day with the outdoor cut-off on and the valves open: held by the cut-off, whose
    entries are its own; none of the limit's."""
    rig.outdoor = 25.0
    rig.live()
    await house(rig, 70, outdoor_cutoff=True)
    await rig.advance(400, step=20)
    assert held_state(rig) == ("on", "outdoor_cutoff")
    assert told(rig) == []
    assert "cutoff_start" in kinds(rig)


async def test_the_journal_tells_the_valves_only_while_the_sensor_says_so(rig: Rig) -> None:
    """Valves too closed on a warm day, the cut-off on: both hold, the reason is the limit's and
    a start is told (the cut-off's own entries come beside it)."""
    rig.outdoor = 25.0
    rig.live()
    await house(rig, 30, outdoor_cutoff=True)
    await rig.advance(400, step=20)
    assert held_state(rig) == ("on", "valves_too_closed")
    assert kinds_told(rig) == [START]
    assert told(rig)[0]["cause"] == "too_closed"


async def test_a_sum_of_49_6_is_told_as_49(rig: Rig) -> None:
    """The figure of the journal is the sum rounded down, as every other place shows it."""
    await house(rig, "49.6")
    await rig.advance(200, step=20)
    assert held_state(rig) == ("on", "valves_too_closed")
    [start] = told(rig)
    assert start["value"] == 49


# --- control off, handed back, a reload ----------------------------------------------------


async def test_control_switched_off_ends_a_told_hold_at_once(rig: Rig) -> None:
    await hold_told(rig)
    await rig.advance(60)
    await rig.switch(False)
    off_at = now(rig)
    assert kinds_told(rig) == [START, END]
    end = told(rig)[1]
    assert end["at"] == pytest.approx(off_at, abs=2.0)
    assert end["duration"] > 150
    assert "handed_back" in kinds(rig)
    await rig.advance(400, step=20)
    assert kinds_told(rig) == [START, END]  # control off: nothing held, nothing told


async def test_control_switched_off_in_an_untold_hold_tells_nothing(rig: Rig) -> None:
    await house(rig)
    await rig.advance(60)
    await rig.switch(False)
    await rig.advance(300, step=20)
    assert told(rig) == []


async def test_control_switched_on_again_tells_a_new_hold_after_two_minutes(rig: Rig) -> None:
    await hold_told(rig)
    await rig.switch(False)
    await rig.advance(60)
    await rig.switch(True)
    await rig.advance(60)
    assert kinds_told(rig) == [START, END]
    await rig.advance(200)
    assert kinds_told(rig) == [START, END, START]


def break_control(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Control's step fails from now on; returns the step as it was."""
    original = control_module.loop_step

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(control_module, "loop_step", broken)
    return original


async def test_a_control_error_that_hands_the_boiler_back_ends_a_told_hold(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Handed back by an error in control's step (the contract: "control off or handed back: a
    told hold ends at once"): the limit holds nothing while the boiler is handed back. A failed
    step is also a look that does not know, where the journal keeps what it had: the two
    readings of this case meet here."""
    await hold_told(rig)
    break_control(monkeypatch)
    await rig.advance(60, step=10)
    assert rig.state("binary_sensor", "alarm_control_error").state == "on"
    assert "handed_back" in kinds(rig)
    assert kinds_told(rig) == [START, END]


async def test_a_control_error_tells_no_second_start_and_switching_off_ends_the_hold(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await hold_told(rig)
    original = break_control(monkeypatch)
    await rig.advance(500, step=20)
    assert kinds_told(rig).count(START) == 1
    monkeypatch.setattr(control_module, "loop_step", original)
    await rig.switch(False)
    await rig.advance(30)
    assert kinds_told(rig) == [START, END]


async def test_data_lost_keeps_the_hold_as_it_was_until_control_hands_back(rig: Rig) -> None:
    """Control waiting for data does not know: no end and no new start while it waits; the hand
    back after five minutes ends a told hold."""
    await hold_told(rig)
    rig.flow = None
    rig.live()
    await rig.advance(200, step=20)
    assert rig.state("sensor", "control_state").state == "waiting_data"
    assert kinds_told(rig) == [START]
    await rig.advance(200, step=20)
    assert rig.state("sensor", "control_state").state == "handed_back"
    assert kinds_told(rig) == [START, END]


async def test_a_reload_ends_a_told_hold_before_stopped_and_tells_it_again_after(rig: Rig) -> None:
    await hold_told(rig)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    order = kinds(rig)
    end = order.index(END)
    assert order.index(START) < end < order.index("stopped")
    assert order.count(START) == 1
    assert told(rig)[1]["cause"] == "too_closed"
    assert told(rig)[1]["duration"] >= 100
    await rig.advance(400, step=20)
    assert kinds_told(rig) == [START, END, START]  # the new run's hold, told on its own


async def test_a_reload_in_an_untold_hold_has_no_end_entry(rig: Rig) -> None:
    await house(rig)
    await rig.advance(60)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert END not in kinds_told(rig)
    await rig.advance(400, step=20)
    assert kinds_told(rig) in ([START], [])
    assert END not in kinds_told(rig)


# --- the day's limit across a restart ------------------------------------------------------


def stored_starts(count: int, latest: float, *, apart: float = 600.0) -> list[dict[str, Any]]:
    """``count`` holds a run left in the store, the newest at ``latest``."""
    return [
        {"at": latest - apart * k, "kind": START, "cause": "too_closed", "value": 20.0}
        for k in range(count)
    ]


async def test_24_starts_told_in_the_last_day_keep_a_new_hold_untold_after_a_restart(
    rig: Rig,
) -> None:
    rig.zones.give_valves("living", 30)
    rig.zones.set("living", **ASKS)
    entry = add_current_entry(rig, options(rig.zones, **GUARD))
    key = journal_store_key(entry.entry_id)
    stored = stored_starts(24, now(rig) - 100.0)
    rig.storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"entries": sorted(stored, key=lambda e: e["at"])},
    }
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(400, step=20)
    assert held_state(rig) == ("on", "valves_too_closed")  # the limit holds, as ever
    assert sum(e["kind"] == START for e in told(rig)) == 24  # the stored ones; no 25th
    assert END not in kinds_told(rig)


async def test_23_starts_told_in_the_last_day_leave_room_for_one_more(rig: Rig) -> None:
    rig.zones.give_valves("living", 30)
    rig.zones.set("living", **ASKS)
    entry = add_current_entry(rig, options(rig.zones, **GUARD))
    key = journal_store_key(entry.entry_id)
    stored = stored_starts(23, now(rig) - 100.0)
    rig.storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"entries": sorted(stored, key=lambda e: e["at"])},
    }
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(400, step=20)
    assert sum(e["kind"] == START for e in told(rig)) == 24


async def test_starts_older_than_a_day_do_not_count_after_a_restart(rig: Rig) -> None:
    rig.zones.give_valves("living", 30)
    rig.zones.set("living", **ASKS)
    entry = add_current_entry(rig, options(rig.zones, **GUARD))
    key = journal_store_key(entry.entry_id)
    stored = stored_starts(30, now(rig) - DAY - 1000.0, apart=60.0)
    rig.storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"entries": sorted(stored, key=lambda e: e["at"])},
    }
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(400, step=20)
    assert sum(e["kind"] == START for e in told(rig)) == 31


async def test_a_stored_journal_with_broken_valve_entries_never_stops_the_plugin(
    rig: Rig,
) -> None:
    """Negative (wrong type, NaN, bool, an unknown cause, from before W61): entries that cannot
    be read are left out; the others stay; the plugin runs and tells its hold."""
    rig.zones.give_valves("living", 30)
    rig.zones.set("living", **ASKS)
    entry = add_current_entry(rig, options(rig.zones, **GUARD))
    key = journal_store_key(entry.entry_id)
    start = now(rig) - 1000.0
    stored = [
        {"at": start, "kind": "call_on", "reasons": ["demand"]},
        {"at": start + 1, "kind": START, "cause": "from_the_future", "value": 10.0},
        {"at": start + 2, "kind": START, "cause": 7, "value": 10.0},
        {"at": start + 3, "kind": START, "cause": "too_closed", "value": "30"},
        {"at": start + 4, "kind": END, "cause": "too_closed", "duration": float("nan")},
        {"at": start + 5, "kind": END, "cause": "too_closed", "duration": True},
        {"at": "now", "kind": START, "cause": "too_closed"},
        {"kind": END},
        "valves_held",
        None,
    ]
    rig.storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"entries": stored},
    }
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(400, step=20)
    assert "call_on" in kinds(rig)
    assert held_state(rig) == ("on", "valves_too_closed")
    assert told(rig)[-1]["kind"] == START
    assert told(rig)[-1]["cause"] == "too_closed"
    all_entries(rig)  # the view goes through JSON with no NaN


# --- the frequent starts alarm's split --------------------------------------------------------


def test_the_alarms_split_tells_the_starts_after_a_hold() -> None:
    """The split's new key ``hold``, beside the others; an older plugin's split without it is 0;
    nothing while the alarm is not raised."""
    from custom_components.vtherm_smart_boiler.binary_sensor import starts_attributes
    from custom_components.vtherm_smart_boiler.core.starts import Cause, StartsLook, StartSplit

    look = StartsLook(3600.0, split=StartSplit(call=2, restart=1, hold=7), cause=Cause.HOLDS)
    told_split = starts_attributes(look)
    assert told_split["starts_by_trigger"]["hold"] == 7
    assert told_split["starts_by_trigger"]["call"] == 2
    assert told_split["cause"] == "holds"
    json.dumps(told_split, allow_nan=False)
    restored = StartSplit.from_dict(
        {"call": 1, "restart": 0, "hot_water": 0, "unknown": 0, "short_calls": 0}
    )
    assert starts_attributes(StartsLook(3600.0, split=restored))["starts_by_trigger"]["hold"] == 0
    idle = starts_attributes(None)
    assert idle["starts_by_trigger"] is None
    assert idle["cause"] is None


@pytest.mark.parametrize("bad", ["many", None, float("nan"), [3]], ids=str)
def test_a_stored_split_with_a_wrong_hold_is_refused_not_read_as_a_count(bad: Any) -> None:
    """Negative (wrong type, NaN): a kept split whose ``hold`` cannot be used is refused, as a
    wrong count of any other trigger is — never read as a count that is not one."""
    from custom_components.vtherm_smart_boiler.core.starts import StartSplit

    data = {"call": 1, "restart": 0, "hot_water": 0, "unknown": 0, "short_calls": 0, "hold": bad}
    with pytest.raises((KeyError, TypeError, ValueError, OverflowError)):
        StartSplit.from_dict(data)
