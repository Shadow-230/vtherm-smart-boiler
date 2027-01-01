"""W61.11: the limit of open valves in the assistants' tools — the status tool's
``control.valve_guard``, the settings tool's ``valve_guard_status`` and ``valve_guard_sum``, the
journal tool's ``valves_held`` and ``valves_held_end`` (``llm.py``).

Written from the plan and the contract (``research/2026-12-31-plan-w61/contract-wave5.md``, 3):
each status told as it is; "not known" is ``None``, never false; a valve that cannot be read is
named only where its entity is exposed to the assistant, while the count is always there; the
sums stay percent whatever Home Assistant's unit; the tool never says VT does not call for a hold
the plugin makes itself; every answer goes through JSON.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus
from custom_components.vtherm_smart_boiler.websocket_api import own_entities

from .test_control import (  # the rig fixture comes with them
    FLOOR_ASKS,
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_llm import answer, expose, exposure, tools
from .test_valve_guard_journal import ASKS, GUARD
from .test_websocket import monitoring
from .valve_guard_house import (
    MINUTE,
    WAY,
    open_house,
    plain_room,
    valve_room,
    with_tank,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEYS = {
    "status",  # W67: the word of the limit's status (off, free, holding, invalid, ...)
    "on",
    "problem",
    "held",
    "reason",
    "reason_text",
    "may_start",
    "openings_sum",
    "start_above",
    "stop_below",
    "not_known",
    "not_known_count",
    "locked_rooms",
    "locked_rooms_count",
    "locked_circuits",
    "small_rooms",
    "small_rooms_count",
    "heat_wanted",
    # W67: who lifts the limits near freezing, and what keeps the low-flow alarm from ever coming.
    "limits_lifted_by",
    "limits_lifted_by_count",
    "alarm_cannot_come_because",
}
VALVE = "number.fake_living_valve_0"
# What the tool must never say of a hold the plugin makes itself.
NOT_VT = ("does not call", "no demand", "nobody calls", "no room calls", "not called")


async def running(
    rig: Rig,
    opening: Any = 30,
    *,
    on: bool = True,
    reading: dict[str, float] | None = None,
    **control: Any,
) -> None:
    """One room on one valve at ``opening`` % that asks for heat, the limit on (X 50, Y 25), the
    entry set up, control switched on, and its "Control state" exposed to the assistant.
    ``reading``: the room's temperatures as its thermostat shows them (W67: a room near freezing
    lifts the limits, so a test in °F says its room's degrees in °F)."""
    if opening is not None:
        rig.zones.give_valves("living", opening)
    rig.zones.set("living", **ASKS, **(reading or {}))
    await set_up(rig, add_current_entry(rig, options(rig.zones, **{**GUARD, **control})))
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    if on:
        await rig.switch(True)


async def status(rig: Rig) -> dict[str, Any]:
    found = await answer(rig.hass, "boiler_status")
    json.dumps(found, allow_nan=False)
    return dict(found)


async def guard(rig: Rig) -> dict[str, Any]:
    found = (await status(rig))["control"]["valve_guard"]
    assert set(found) == KEYS
    return dict(found)


async def worked(rig: Rig) -> dict[str, Any]:
    found = await answer(rig.hass, "settings")
    json.dumps(found, allow_nan=False)
    return {item["key"]: item for item in found["worked_out"]}


def never_says_vt_does_not_call(found: dict[str, Any]) -> None:
    text = json.dumps(found).lower()
    for phrase in NOT_VT:
        assert phrase not in text, phrase


# --- each status -------------------------------------------------------------------------------


async def test_the_limit_off_is_told_off_and_nothing_held(rig: Rig) -> None:
    await running(rig, 30, valve_guard=False)
    await rig.advance(200)
    told = await guard(rig)
    assert told["on"] is False
    assert told["held"] is False
    assert told["reason"] is None
    assert (told["start_above"], told["stop_below"], told["openings_sum"]) == (None, None, None)
    assert told["not_known"] is None
    assert told["not_known_count"] is None
    assert (told["locked_rooms"], told["locked_rooms_count"]) == (None, None)
    assert told["locked_circuits"] is None
    rows = await worked(rig)
    assert rows["valve_guard_status"]["value"] == "off"
    assert rows["valve_guard_sum"]["value"] is None


async def test_open_valves_are_told_free_with_the_sum(rig: Rig) -> None:
    await running(rig, 70)
    await rig.advance(200)
    told = await guard(rig)
    assert (told["on"], told["held"], told["reason"]) == (True, False, None)
    assert told["may_start"] is True
    assert (told["openings_sum"], told["start_above"], told["stop_below"]) == (70, 50.0, 25.0)
    assert (told["not_known"], told["not_known_count"]) == ([], 0)
    assert (told["locked_rooms"], told["locked_rooms_count"]) == ([], 0)
    rows = await worked(rig)
    assert rows["valve_guard_status"]["value"] == GuardStatus.FREE.value
    assert (rows["valve_guard_sum"]["value"], rows["valve_guard_sum"]["unit"]) == (70, "%")


async def test_closed_valves_are_told_held_with_its_reason_in_words(rig: Rig) -> None:
    await running(rig, 30)
    await rig.advance(200)
    found = await status(rig)
    told = found["control"]["valve_guard"]
    assert (told["held"], told["reason"]) == (True, "valves_too_closed")
    assert told["reason_text"]
    assert told["reason_text"] != "valves_too_closed"
    assert told["may_start"] is False
    assert told["heat_wanted"] is True  # the room asks for the heat the hold keeps back
    assert told["locked_circuits"] == []
    assert (told["openings_sum"], told["start_above"], told["stop_below"]) == (30, 50.0, 25.0)
    assert (await worked(rig))["valve_guard_status"]["value"] == "held"
    never_says_vt_does_not_call(found)


async def test_a_relay_still_opening_is_told_opening_and_not_held(rig: Rig) -> None:
    rig.zones.give_relays("living", ["on"])
    await running(rig, None)
    await rig.advance(100)
    told = await guard(rig)
    assert told["held"] is False
    assert told["reason"] is None
    assert (await worked(rig))["valve_guard_status"]["value"] == "opening"


async def test_a_valve_that_cannot_be_read_is_told_locked(rig: Rig) -> None:
    await running(rig, "unavailable")
    await rig.advance(400, step=20)
    told = await guard(rig)
    assert (told["held"], told["reason"]) == (True, "valves_not_known")
    assert told["reason_text"]
    assert told["may_start"] is False
    assert told["not_known_count"] == 1
    assert (await worked(rig))["valve_guard_status"]["value"] == "locked"
    never_says_vt_does_not_call(await status(rig))


async def test_a_stored_value_that_cannot_be_used_is_told_invalid_and_holds_nothing(
    rig: Rig,
) -> None:
    await running(rig, 30, valve_guard_start="abc")
    await rig.advance(300, step=20)
    told = await guard(rig)
    assert told["on"] is True
    assert told["problem"]  # it names what is wrong
    assert told["held"] is False
    assert told["reason"] is None
    assert (await worked(rig))["valve_guard_status"]["value"] == "invalid"


@pytest.mark.parametrize(
    ("bad", "problem"),
    [
        ({"valve_guard_start": 150}, "start"),
        ({"valve_guard_start": -5}, "start"),
        ({"valve_guard_start": float("nan")}, "start"),
        ({"valve_guard_start": True}, "start"),
        ({"valve_guard_stop": 80}, "stop"),  # above the start: swapped
        ({"valve_guard_stop": "low"}, "stop"),
        ({"valve_guard_opening_min": -1}, "opening"),
        ({"valve_guard_wait_min": "soon"}, "wait"),
        ({"valve_guard": "yes"}, "switch"),
    ],
    ids=lambda case: str(case),
)
async def test_each_wrong_stored_value_is_told_and_never_breaks_the_tool(
    rig: Rig, bad: dict[str, Any], problem: str
) -> None:
    """Negative (wrong type, range, NaN, bool, swapped): the tool answers, the answer goes
    through JSON, ``problem`` names the value that cannot be used, and such a limit holds nothing:
    not held, the status invalid."""
    await running(rig, 30, **bad)
    await rig.advance(300, step=20)
    told = await guard(rig)
    assert told["problem"] == problem
    assert told["held"] is False
    assert told["reason"] is None
    assert (await worked(rig))["valve_guard_status"]["value"] == "invalid"
    never_says_vt_does_not_call(await status(rig))


async def test_before_control_knows_held_is_none_never_false(rig: Rig) -> None:
    """Control waiting for the boiler's data decides nothing: the hold is not known, told as
    ``None`` with no reason and no "may start" — never as "not held"."""
    rig.flow = None
    rig.live()
    await running(rig, 30)
    await rig.advance(60, step=20)
    assert rig.state("sensor", "control_state").state == "waiting_data"
    told = await guard(rig)
    assert told["held"] is None
    assert told["reason"] is None
    assert told["may_start"] is None
    assert told["heat_wanted"] is None
    assert told["locked_rooms"] == told["locked_circuits"] == []  # no lock's alarm is on


async def test_control_not_set_up_tells_no_valve_guard(hass: HomeAssistant) -> None:
    _boiler, entry = await monitoring(hass)
    await exposure(hass)
    expose(hass, next(iter(own_entities(hass, entry.runtime_data).values())))
    found = await answer(hass, "boiler_status")
    assert found["control"] is None
    json.dumps(found, allow_nan=False)
    settings = await answer(hass, "settings")
    rows = {item["key"]: item for item in settings["worked_out"]}
    assert rows.get("valve_guard_status", {}).get("value") is None
    assert rows.get("valve_guard_sum", {}).get("value") is None


# --- exposure ------------------------------------------------------------------------------------


async def test_a_valve_not_exposed_is_counted_and_never_named(rig: Rig) -> None:
    await running(rig, "unavailable")
    await rig.advance(400, step=20)
    told = await guard(rig)
    assert told["not_known_count"] == 1
    assert told["not_known"] == []
    assert VALVE not in json.dumps(await status(rig))


async def test_a_valve_exposed_is_named(rig: Rig) -> None:
    await running(rig, "unavailable")
    expose(rig.hass, VALVE)
    await rig.advance(400, step=20)
    told = await guard(rig)
    assert told["not_known_count"] == 1
    assert len(told["not_known"]) == 1
    assert told["not_known"][0]


async def test_a_locked_room_is_named_only_where_its_thermostat_is_exposed(rig: Rig) -> None:
    """The room without heat for a valve that cannot be read: always counted, named only where the
    user exposed its thermostat to the assistant."""
    await running(rig, "unavailable")
    await rig.advance(400, step=20)
    told = await guard(rig)
    assert (told["locked_rooms"], told["locked_rooms_count"]) == ([], 1)
    assert rig.entry is not None
    [room] = rig.entry.runtime_data.control.status.guard.lock_rooms
    expose(rig.hass, room)
    told = await guard(rig)
    assert told["locked_rooms_count"] == 1
    assert len(told["locked_rooms"]) == 1
    assert told["locked_rooms"][0]


async def test_a_valve_whose_state_is_gone_is_counted_and_named_only_where_exposed(
    rig: Rig,
) -> None:
    await running(rig, None)
    rig.zones.give_valves("living", None)
    await rig.advance(400, step=20)
    told = await guard(rig)
    assert told["not_known_count"] == 1
    assert told["not_known"] == []
    expose(rig.hass, VALVE)
    named = (await guard(rig))["not_known"]
    assert len(named) == 1
    assert named[0]


# --- units, wrong figures ------------------------------------------------------------------


async def test_the_sums_stay_percent_in_fahrenheit(rig: Rig) -> None:
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    # W67: 20 °F would be a frozen room, whose limits are lifted: the room reads 68 °F, as it would.
    await running(rig, 30, reading={"current_temperature": 68.0, "temperature": 70.0})
    await rig.advance(200)
    told = await guard(rig)
    assert (told["openings_sum"], told["start_above"], told["stop_below"]) == (30, 50.0, 25.0)
    rows = await worked(rig)
    assert (rows["valve_guard_sum"]["value"], rows["valve_guard_sum"]["unit"]) == (30, "%")
    journal = await answer(rig.hass, "journal", hours=1)
    started = [e for e in journal["entries"] if e["kind"] == "valves_held"]
    assert [(e["value"], e["threshold"]) for e in started] == [(30.0, 50.0)]
    assert "°" not in json.dumps(started)
    assert "°F" not in json.dumps(told)


BAD = [math.nan, math.inf, -math.inf]


async def with_bad_figures(rig: Rig, **figures: float) -> Any:
    """The entry running with the guard's ``figures`` wrong (NaN, infinity) in control's status,
    and the tools' own readers of it: ``(ask, control, status as it was)``. The tools' functions
    are called in the same breath, with no pause in which the entities could write the state."""
    from custom_components.vtherm_smart_boiler import llm as plugin_llm

    await running(rig, 30)
    await rig.advance(200)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    control = coordinator.control
    assert control is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, {}, "°C", "conversation")
    current = control.status
    control._status = replace(current, guard=replace(current.guard, **figures))
    return ask, control, current


@pytest.mark.parametrize("bad", BAD)
async def test_a_sum_that_is_no_number_is_told_unknown_by_the_status_tool(
    rig: Rig, bad: float
) -> None:
    """Negative (NaN, infinity): a figure that is no finite number is ``None``, the answer is
    strict JSON."""
    from custom_components.vtherm_smart_boiler import llm as plugin_llm

    ask, control, current = await with_bad_figures(rig, sum_pct=bad)
    try:
        told = plugin_llm._valve_guard_now(ask, control)
        json.dumps(told, allow_nan=False)
        assert told["openings_sum"] is None
    finally:
        control._status = current


@pytest.mark.parametrize("bad", BAD)
async def test_a_sum_that_is_no_number_is_told_unknown_by_the_settings_tool(
    rig: Rig, bad: float
) -> None:
    """Negative (NaN, infinity): the settings tool answers, its sum unknown."""
    from custom_components.vtherm_smart_boiler import llm as plugin_llm

    ask, control, current = await with_bad_figures(rig, sum_pct=bad)
    try:
        assert rig.entry is not None
        rows = {row["key"]: row for row in plugin_llm._worked_out(ask, rig.entry.options)}
        json.dumps(rows, allow_nan=False)
        assert rows["valve_guard_sum"]["value"] is None
    finally:
        control._status = current


@pytest.mark.parametrize("bad", BAD)
async def test_a_start_or_stop_that_is_no_number_is_never_told_as_one(rig: Rig, bad: float) -> None:
    """Negative (NaN, infinity): the sums a start needs and a stop falls below are numbers or
    ``None`` in strict JSON, never NaN."""
    from custom_components.vtherm_smart_boiler import llm as plugin_llm

    ask, control, current = await with_bad_figures(rig, start=bad, stop=bad)
    try:
        told = plugin_llm._valve_guard_now(ask, control)
        json.dumps(told, allow_nan=False)
        for key in ("start_above", "stop_below"):
            assert told[key] is None
    finally:
        control._status = current


async def test_an_entry_of_the_journal_that_is_broken_is_told_without_a_crash(rig: Rig) -> None:
    """Negative (wrong type, NaN, bool): the journal tool tells what it can and nothing invalid."""
    await running(rig, 30)
    await rig.advance(200)
    assert rig.entry is not None
    from custom_components.vtherm_smart_boiler import llm as plugin_llm

    ask = plugin_llm.Ask(rig.hass, rig.entry.runtime_data, {}, "°C", "conversation")
    for stored in (
        {"at": 1.0, "kind": "valves_held", "value": "30", "threshold": math.nan},
        {"at": 1.0, "kind": "valves_held", "value": True, "threshold": True},
        {"at": 1.0, "kind": "valves_held_end", "value": math.inf, "cause": 5},
        {"at": 1.0, "kind": "valves_held_end", "cause": "from_the_future", "duration": None},
        {"at": 1.0, "kind": "valves_held"},
    ):
        told = plugin_llm._entry(ask, stored)
        json.dumps(told, allow_nan=False)
        assert told["kind"] == stored["kind"]
        assert told["text"]
        for key in ("value", "threshold"):
            assert told.get(key) is None or (
                isinstance(told[key], float) and math.isfinite(told[key])
            )


# --- the journal tool ----------------------------------------------------------------------


async def test_the_journal_tool_tells_a_hold_and_its_end_in_percent_and_words(rig: Rig) -> None:
    await running(rig, 30)
    await rig.advance(200)
    rig.zones.set_valve("living", 70)
    await rig.advance(30)
    journal = await answer(rig.hass, "journal", hours=1)
    json.dumps(journal, allow_nan=False)
    held = [e for e in journal["entries"] if e["kind"].startswith("valves_held")]
    assert [e["kind"] for e in held] == ["valves_held_end", "valves_held"]  # newest first
    end, start = held
    assert (start["value"], start["threshold"], start["cause"]) == (30.0, 50.0, "too_closed")
    assert start["cause_text"]
    assert start["text"]
    assert end["duration_s"] > 150
    assert end["cause"] == "too_closed"
    for entry in held:
        assert "{" not in entry["text"]
        assert "None" not in entry["text"]
        never_says_vt_does_not_call(entry)


async def test_the_tools_never_tell_a_hold_of_the_plugins_as_vt_not_calling(rig: Rig) -> None:
    await running(rig, 30)
    await rig.advance(200)
    for name in ("boiler_status", "journal", "alarms", "settings"):
        never_says_vt_does_not_call(await answer(rig.hass, name))


# --- heat wanted, the circuits, the locks by kind ----------------------------------------------


async def exposed(rig: Rig) -> None:
    """The house set up by ``open_house``: its "Control state" exposed to the assistant."""
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))


async def test_a_hold_nobody_wants_is_told_held_with_heat_wanted_false(rig: Rig) -> None:
    """A warm house, its valves shut and no room asking: the limit holds, and the tool says nobody
    wants the heat — never that VT does not call for a hold of the plugin's."""
    valve_room(rig, "living", 0, asks=False)
    house = await open_house(rig)
    await exposed(rig)
    await house.run(5 * MINUTE)
    found = await status(rig)
    told = found["control"]["valve_guard"]
    assert set(told) == KEYS
    assert (told["held"], told["reason"]) == (True, "valves_too_closed")
    assert told["heat_wanted"] is False
    assert told["may_start"] is False
    never_says_vt_does_not_call(told)


async def test_a_circuit_that_passes_the_limit_heats_while_the_rooms_are_held(rig: Rig) -> None:
    """A tank with a way of its own heats with every valve shut, the rooms held all the same:
    ``held`` is true and so is ``heat_call`` — the tool never reads the one as the other."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, circuits=with_tank(own_way=True))
    await exposed(rig)
    await house.run(30 * MINUTE, step=30)
    assert house.control_state().state == "heating"
    found = await status(rig)
    assert found["control"]["heat_call"] is True
    told = found["control"]["valve_guard"]
    assert set(told) == KEYS
    assert told["held"] is True
    assert told["may_start"] is False
    assert told["heat_wanted"] is False  # no room asks: the hold keeps back nothing wanted
    assert told["locked_circuits"] == []
    never_says_vt_does_not_call(told)


async def test_a_plain_head_is_a_lock_with_no_valve_lost(rig: Rig) -> None:
    """Negative (missing): a room on a plain head asks and cannot tell its opening: a lock with
    nothing lost — no valve named or counted, the room counted, no circuit."""
    plain_room(rig, "living")
    house = await open_house(rig)
    await exposed(rig)
    await house.run(5 * MINUTE)
    told = await guard(rig)
    assert (told["held"], told["reason"]) == (True, "valves_not_known")
    assert told["not_known_count"] == 0
    assert told["not_known"] == []
    assert told["locked_rooms_count"] == 1
    assert told["locked_circuits"] == []
    never_says_vt_does_not_call(told)
    assert (await worked(rig))["valve_guard_status"]["value"] == "locked"


@pytest.mark.parametrize("state", ["unavailable", "unknown", None])
async def test_a_circuits_way_that_cannot_be_read_names_the_circuit_while_the_alarm_is_on(
    rig: Rig, state: str | None
) -> None:
    """Negative (missing, unavailable): the way of a circuit that asks cannot be read: the lock
    names the circuit by its name (never an entity), no valve lost, once the lock's alarm is on."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    if state is not None:
        rig.hass.states.async_set(WAY, state)
    house = await open_house(rig, circuits=with_tank(own_way=True, own_way_entity=WAY))
    await exposed(rig)
    await house.run(20 * MINUTE, step=30)
    assert house.alarm().state == "on"
    found = await status(rig)
    told = found["control"]["valve_guard"]
    assert (told["held"], told["reason"]) == (True, "valves_not_known")
    assert told["not_known_count"] == 0
    assert told["locked_circuits"] == ["Tank"]
    assert WAY not in json.dumps(found)
    never_says_vt_does_not_call(told)
    rig.hass.states.async_set(FLOOR_ASKS, "off")  # it asks no more: nothing to lock for
    await house.run(20 * MINUTE, step=30)
    assert house.alarm().state == "off"
    assert (await guard(rig))["locked_circuits"] == []


@pytest.mark.parametrize(("reading", "told_as"), [("49.6", 49), ("49.9999999", 50), ("30", 30)])
async def test_a_sum_is_told_rounded_down_the_same_in_every_place(
    rig: Rig, reading: str, told_as: int
) -> None:
    """The sum 49.6 is told as 49 — the limit is not reached, and the figure does not read as
    though it were — 49.9999999 as 50 (float noise), in the status tool, the settings tool and
    the sensor."""
    await running(rig, reading)
    await rig.advance(200)
    told = await guard(rig)
    assert told["openings_sum"] == told_as
    rows = await worked(rig)
    assert rows["valve_guard_sum"]["value"] == told_as
    assert rig.state("binary_sensor", "heating_held").attributes["openings_sum"] == told_as


async def test_the_status_tool_describes_heat_wanted_and_the_circuits_and_no_false_off(
    rig: Rig,
) -> None:
    """The tool's text names the new fields and never says the boiler stays off for a hold: a
    circuit with a way of its own may heat through it."""
    await running(rig, 30)
    tool = tools(rig.hass)["vtherm_smart_boiler__boiler_status"]
    text = (tool.description or "").lower()
    assert "heat_wanted" in text
    assert "locked_circuits" in text
    assert "boiler stays off" not in text
    assert "boiler is off" not in text
    assert "no heat at all" not in text
