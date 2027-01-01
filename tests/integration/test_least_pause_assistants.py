"""W4: the least pause after heating in the assistants' tools — the status tool's
``control.least_pause`` ``{on, problem, minutes, waits, ends_at}``, the settings tool's worked-out
row, the tools' descriptions — and in the diagnostics download (``llm.py``, ``diagnostics.py``).

Written from the plan and the contract (``research/2026-12-31-plan-w61/contract-pause.md``, B):
each state told as it is — the setting off, a stored value that cannot be used, pausing, its last
moments, free, control off, handed back — and "not known" (waiting for the boiler's data) is
``None``, never false; ``ends_at`` is an ISO time while the pause runs and ``None`` else; no figure
that is not finite goes out, and every answer goes through strict JSON.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import datetime
from typing import Any

import pytest
from homeassistant.helpers.json import json_bytes

from custom_components.vtherm_smart_boiler import llm as plugin_llm
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_llm import answer, expose, exposure, tools
from .test_valve_guard_journal import ASKS, QUIET

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEYS = {"on", "problem", "minutes", "waits", "ends_at"}
MINUTE = 60.0
PAUSE = {"least_pause": True, "least_pause_min": 5, "outdoor_cutoff": False}


async def running(rig: Rig, *, asks: bool = True, on: bool = True, **control: Any) -> None:
    """One room that asks for heat, the pause stored as ``PAUSE`` (changed by ``control``), the
    entry set up, control switched on, and its "Control state" exposed to the assistant."""
    rig.zones.set("living", **(ASKS if asks else QUIET))
    await set_up(rig, add_current_entry(rig, options(rig.zones, **{**PAUSE, **control})))
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    if on:
        await rig.switch(True)


async def heat_then_stop(rig: Rig, **control: Any) -> float:
    """The room asks, the boiler heats; then nobody asks and the plugin turns heating off. The
    moment of the stop, as the freezer's clock has it."""
    await running(rig, **control)
    await rig.advance(120)
    assert ("ch", True) in rig.gateway.calls
    rig.zones.set("living", **QUIET)
    for _ in range(60):
        await rig.advance(10)
        if rig.gateway.calls and rig.gateway.calls[-1] != ("ch", True):
            break
    return rig.freezer.time_to_freeze.timestamp()


def now(rig: Rig) -> float:
    return rig.freezer.time_to_freeze.timestamp()


async def status(rig: Rig) -> dict[str, Any]:
    found = await answer(rig.hass, "boiler_status")
    json.dumps(found, allow_nan=False)
    return dict(found)


async def told(rig: Rig) -> dict[str, Any]:
    found = (await status(rig))["control"]["least_pause"]
    assert set(found) == KEYS
    return dict(found)


async def worked(rig: Rig) -> dict[str, Any]:
    found = await answer(rig.hass, "settings")
    json.dumps(found, allow_nan=False)
    return {item["key"]: item for item in found["worked_out"]}


def ends(found: dict[str, Any]) -> float:
    """``ends_at`` as seconds since the epoch."""
    assert isinstance(found["ends_at"], str)
    return datetime.fromisoformat(found["ends_at"]).timestamp()


# --- each state -----------------------------------------------------------------------------


async def test_the_pause_off_is_told_off_and_waits_for_nothing(rig: Rig) -> None:
    await running(rig, least_pause=False)
    await rig.advance(200)
    found = await told(rig)
    assert found["on"] is False
    assert found["problem"] is False
    assert found["waits"] is False
    assert found["ends_at"] is None
    assert found["minutes"] is None


async def test_the_pause_never_stored_is_told_off_as_well(rig: Rig) -> None:
    rig.zones.set("living", **ASKS)
    await set_up(rig, add_current_entry(rig, options(rig.zones, outdoor_cutoff=False)))
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    await rig.switch(True)
    await rig.advance(200)
    found = await told(rig)
    assert (found["on"], found["problem"], found["waits"], found["ends_at"]) == (
        False,
        False,
        False,
        None,
    )


async def test_heating_is_told_free_with_its_length_and_no_end(rig: Rig) -> None:
    """It never stops a burn: while the boiler heats nothing waits."""
    await running(rig, least_pause_min=7)
    await rig.advance(120)
    assert ("ch", True) in rig.gateway.calls
    found = await told(rig)
    assert found["on"] is True
    assert found["problem"] is False
    assert found["minutes"] == 7
    assert found["waits"] is False
    assert found["ends_at"] is None


async def test_after_the_stop_it_is_told_pausing_with_its_end(rig: Rig) -> None:
    stopped = await heat_then_stop(rig, least_pause_min=5)
    found = await told(rig)
    assert found["waits"] is True
    assert found["on"] is True
    assert found["minutes"] == 5
    # It ends 5 minutes after the step that turned heating off: no later than 5 minutes from the
    # moment this test saw the stop, no earlier than 5 minutes before it.
    assert stopped - 60 < ends(found) - 5 * MINUTE <= stopped + 1
    rows = await worked(rig)
    row = rows["least_pause_ends_at"]
    assert row["value"] == found["ends_at"]


async def test_the_end_is_told_in_the_last_moments_and_then_the_pause_is_free(rig: Rig) -> None:
    await heat_then_stop(rig, least_pause_min=3)
    first = await told(rig)
    assert first["waits"] is True
    end = ends(first)
    await rig.advance(max(0.0, end - now(rig) - 20), step=5)  # the last moments
    last = await told(rig)
    assert last["waits"] is True
    assert ends(last) == end  # the end does not move while it runs
    await rig.advance(40, step=5)
    free = await told(rig)
    assert free["waits"] is False
    assert free["ends_at"] is None
    assert (await worked(rig))["least_pause_ends_at"]["value"] is None


async def test_a_stored_value_that_cannot_be_used_is_told_and_the_pause_waits_for_nothing(
    rig: Rig,
) -> None:
    await running(rig, least_pause_min=99)
    await rig.advance(200)
    found = await told(rig)
    assert found["on"] is True
    assert found["problem"] is True
    assert found["waits"] is False
    assert found["ends_at"] is None
    assert found["minutes"] is None  # no length is told that cannot be used


@pytest.mark.parametrize(
    "bad",
    [2, 11, 0, -3, "5", "soon", True, math.nan, math.inf, [5], {"m": 5}],
    ids=lambda value: f"{type(value).__name__}-{str(value)[:8]}",
)
async def test_each_wrong_stored_length_is_told_a_problem_and_never_breaks_the_tool(
    rig: Rig, bad: Any
) -> None:
    """Negative (wrong type, range, NaN, a flag): the tool answers, the answer goes through JSON,
    ``problem`` is true and the pause waits for nothing — the room's call still heats."""
    await running(rig, least_pause_min=bad)
    await rig.advance(120)
    found = await told(rig)
    assert found["problem"] is True
    assert found["waits"] is False
    assert found["ends_at"] is None
    assert ("ch", True) in rig.gateway.calls  # control runs


@pytest.mark.parametrize("bad", ["yes", 1, 0, math.nan, [True]], ids=repr)
async def test_a_switch_that_is_no_yes_or_no_is_told_a_problem(rig: Rig, bad: Any) -> None:
    await running(rig, least_pause=bad)
    await rig.advance(120)
    found = await told(rig)
    assert found["problem"] is True
    assert found["waits"] is False
    assert found["ends_at"] is None
    assert ("ch", True) in rig.gateway.calls


async def test_before_control_knows_waits_is_none_never_false(rig: Rig) -> None:
    """Control waiting for the boiler's data decides nothing: the pause is not known, told as
    ``None`` — never as "not waiting"."""
    rig.flow = None
    rig.live()
    await running(rig)
    await rig.advance(60, step=20)
    assert rig.state("sensor", "control_state").state == "waiting_data"
    found = await told(rig)
    assert found["on"] is True
    assert found["waits"] is None
    assert found["ends_at"] is None


async def test_control_switched_off_never_tells_a_pause_that_waits(rig: Rig) -> None:
    await running(rig, on=False)
    await rig.advance(120)
    found = await told(rig)
    assert found["waits"] is not True
    assert found["ends_at"] is None


async def test_handed_back_never_tells_a_pause_that_waits(rig: Rig) -> None:
    """A hand-back is no stop: nothing waits after it."""
    await running(rig)
    await rig.advance(120)
    await rig.switch(False)
    await rig.advance(120)
    found = await told(rig)
    assert found["waits"] is not True
    assert found["ends_at"] is None
    json.dumps(await status(rig), allow_nan=False)


async def test_control_not_set_up_tells_no_pause(rig: Rig) -> None:
    from .test_websocket import monitoring  # a monitoring-only entry has no control

    _boiler, entry = await monitoring(rig.hass)
    await exposure(rig.hass)
    from custom_components.vtherm_smart_boiler.websocket_api import own_entities

    expose(rig.hass, next(iter(own_entities(rig.hass, entry.runtime_data).values())))
    found = await answer(rig.hass, "boiler_status")
    assert found["control"] is None
    json.dumps(found, allow_nan=False)
    rows = {item["key"]: item for item in (await answer(rig.hass, "settings"))["worked_out"]}
    assert rows.get("least_pause_ends_at", {}).get("value") is None


# --- the reason -----------------------------------------------------------------------------


async def test_a_call_kept_back_by_the_pause_is_named_and_never_told_as_vt_not_calling(
    rig: Rig,
) -> None:
    """While the pause holds a call back its reason is ``least_pause``, in the limit's block as
    "Heating held" has it; the tool never says VT does not call for a hold of the plugin's."""
    await heat_then_stop(rig, least_pause_min=10)
    rig.zones.set("living", **ASKS)  # the room asks again, inside the pause
    await rig.advance(30)
    found = await status(rig)
    assert found["control"]["least_pause"]["waits"] is True
    assert ("ch", True) not in rig.gateway.calls[-1:]
    text = json.dumps(found).lower()
    for phrase in ("does not call", "no demand", "nobody calls", "no room calls"):
        assert phrase not in text, phrase
    held = found["control"]["valve_guard"]
    assert held["held"] is True
    assert held["reason"] == "least_pause"
    assert held["reason_text"]
    assert held["may_start"] is False
    assert held["heat_wanted"] is True
    assert (await worked(rig))["least_pause_ends_at"]["value"] == found["control"]["least_pause"][
        "ends_at"
    ]


# --- wrong figures --------------------------------------------------------------------------


BAD = [math.nan, math.inf, -math.inf]


async def with_bad_end(rig: Rig, bad: float) -> tuple[plugin_llm.Ask, Any, Any]:
    """The entry heating, its pause running, and control's status with the end replaced by ``bad``,
    with the tools' own readers called in the same breath."""
    await heat_then_stop(rig)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    control = coordinator.control
    assert control is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, {}, "°C", "conversation")
    current = control.status
    assert current.pause_until is not None
    control._status = replace(current, pause_until=bad)
    return ask, control, current


@pytest.mark.parametrize("bad", BAD)
async def test_an_end_that_is_no_number_is_never_told_by_the_status_tool(
    rig: Rig, bad: float
) -> None:
    _ask, control, current = await with_bad_end(rig, bad)
    try:
        found = plugin_llm._least_pause_now(control)
        json.dumps(found, allow_nan=False)
        assert found["ends_at"] is None  # no end that is no number is told as a time
    finally:
        control._status = current


@pytest.mark.parametrize("bad", BAD)
async def test_an_end_that_is_no_number_is_never_told_by_the_settings_tool(
    rig: Rig, bad: float
) -> None:
    ask, control, current = await with_bad_end(rig, bad)
    try:
        assert rig.entry is not None
        rows = {row["key"]: row for row in plugin_llm._worked_out(ask, rig.entry.options)}
        json.dumps(rows, allow_nan=False)
        assert rows["least_pause_ends_at"]["value"] is None
    finally:
        control._status = current


@pytest.mark.parametrize("bad", BAD)
async def test_an_end_that_is_no_number_is_never_dumped_by_the_diagnostics(
    rig: Rig, bad: float
) -> None:
    _ask, control, current = await with_bad_end(rig, bad)
    try:
        assert rig.entry is not None
        result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
        json_bytes(result)
        assert result["control"]["least_pause"]["ends_at"] is None
    finally:
        control._status = current


# --- the tools' descriptions ----------------------------------------------------------------


async def test_the_status_tool_describes_the_pause_and_its_fields(rig: Rig) -> None:
    await running(rig)
    tool = tools(rig.hass)["vtherm_smart_boiler__boiler_status"]
    text = (tool.description or "").lower()
    assert "least_pause" in text
    for word in ("problem", "minutes", "waits", "ends_at"):
        assert word in text, word
    assert "null" in text  # "not known" is told
    assert "never read null as false" in text


@pytest.mark.parametrize("stored", [5, 99, math.nan, "soon", None], ids=repr)
async def test_the_settings_tool_tells_the_stored_pause_and_never_breaks(
    rig: Rig, stored: Any
) -> None:
    """The stored switch and length are among the settings the tool lists, whatever the length is:
    the answer goes through strict JSON."""
    await running(rig, least_pause_min=stored)
    await rig.advance(60)
    found = await answer(rig.hass, "settings")
    text = json.dumps(found, allow_nan=False)
    assert "least_pause" in text


async def test_the_settings_tool_describes_the_pause_row(rig: Rig) -> None:
    await running(rig)
    tool = tools(rig.hass)["vtherm_smart_boiler__settings"]
    text = (tool.description or "").lower()
    assert "least pause" in text


# --- the diagnostics ------------------------------------------------------------------------


async def dumped(rig: Rig) -> dict[str, Any]:
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    json_bytes(result)  # as Home Assistant writes the download: a NaN is a null there
    return dict(result)


async def test_the_diagnostics_tell_the_pause_off(rig: Rig) -> None:
    await running(rig, least_pause=False)
    await rig.advance(120)
    found = (await dumped(rig))["control"]["least_pause"]
    assert found["problem"] is False
    assert found["waits"] is False
    assert found["ends_at"] is None
    assert found["settings"] is None or found["settings"].get("on") is False


async def test_the_diagnostics_tell_the_settings_as_used_and_the_pause_running(rig: Rig) -> None:
    await heat_then_stop(rig, least_pause_min=6)
    found = (await dumped(rig))["control"]["least_pause"]
    assert found["problem"] is False
    assert found["waits"] is True
    assert isinstance(found["ends_at"], str)
    assert found["ends_at"]
    assert found["settings"]["on"] is True
    assert found["settings"]["minutes"] == 6


async def test_the_diagnostics_tell_a_stored_value_that_cannot_be_used(rig: Rig) -> None:
    await running(rig, least_pause_min="soon")
    await rig.advance(120)
    found = (await dumped(rig))["control"]["least_pause"]
    assert found["problem"] is True
    assert found["waits"] is False
    assert found["ends_at"] is None


async def test_the_diagnostics_tell_not_known_as_none_while_control_waits_for_data(
    rig: Rig,
) -> None:
    rig.flow = None
    rig.live()
    await running(rig)
    await rig.advance(60, step=20)
    found = (await dumped(rig))["control"]["least_pause"]
    assert found["waits"] is None
    assert found["ends_at"] is None


async def test_the_diagnostics_name_no_entity_or_room_for_the_pause(rig: Rig) -> None:
    await heat_then_stop(rig)
    text = json.dumps((await dumped(rig))["control"]["least_pause"])
    for needle in ("fake_living", "climate.", "switch.", "number."):
        assert needle not in text
