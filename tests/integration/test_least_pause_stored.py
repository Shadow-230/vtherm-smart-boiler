"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, R15, "The settings"; the contract
``research/2026-12-31-plan-w61/contract-pause.md``, A and B): a stored least pause that cannot be
used — wrong type, NaN, out of range, a switch that is no yes or no — leaves the pause off with a
repair issue, ``least_pause_invalid`` (a warning, not fixable); the entry loads and control runs.
The issue is a live state: raised or deleted at each setup from the stored value, as the guard's
and the outdoor cut-off's are. Monitoring only, and a switch that is off, are never judged.

Written from the plan and the contract, not from the code.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import math
import re
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import async_remove_entry
from custom_components.vtherm_smart_boiler.const import DOMAIN

from .guard_support import SWITCH as GUARD_SWITCH
from .pause_support import INVALID_ISSUE, MINUTES, SWITCH, issue, running, with_pause
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
    without_control,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

BAD = [
    {MINUTES: 2},
    {MINUTES: 2.99},
    {MINUTES: 10.01},
    {MINUTES: 11},
    {MINUTES: 0},
    {MINUTES: -5},
    {MINUTES: 600},
    {MINUTES: "5"},
    {MINUTES: "five"},
    {MINUTES: ""},
    {MINUTES: math.nan},
    {MINUTES: math.inf},
    {MINUTES: -math.inf},
    {MINUTES: True},
    {MINUTES: False},
    {MINUTES: [5]},
    {MINUTES: {"m": 5}},
    {SWITCH: "yes"},
    {SWITCH: "false"},
    {SWITCH: 1},
    {SWITCH: 0},
    {SWITCH: [True]},
    {SWITCH: math.nan},
]


async def heats(rig: Rig) -> None:
    """Control on, the room calling: the boiler is told to heat — the pause holds nothing."""
    await rig.switch(True)
    await rig.advance(60)
    assert ("ch", True) in rig.gateway.calls
    assert ("ch", False) not in rig.gateway.calls


@pytest.mark.parametrize("bad", BAD, ids=repr)
async def test_a_value_that_cannot_be_used_switches_the_pause_off_and_control_runs(
    rig: Rig, bad: dict[str, Any]
) -> None:
    """A repair issue names it, the entry loads, control is not stopped and the room's call heats
    as it would with no pause — nothing is held for a value nobody can read."""
    entry = await running(rig, **({SWITCH: True} | bad))
    assert entry.state is ConfigEntryState.LOADED
    assert not entry.runtime_data.config.control_problem
    found = issue(rig)
    assert found is not None
    assert found.translation_key == INVALID_ISSUE
    assert found.severity is ir.IssueSeverity.WARNING
    assert found.is_fixable is False
    assert issue(rig, "control_options_invalid") is None
    await heats(rig)


@pytest.mark.parametrize(
    "good",
    [
        {},
        {MINUTES: 3},
        {MINUTES: 10},
        {MINUTES: 5},
        {MINUTES: 3.0},
        {MINUTES: 10.0},
        {MINUTES: 4.5},  # off the form's step: usable, only the bounds count
        {MINUTES: None},  # none stored: the start value
    ],
    ids=repr,
)
async def test_a_value_that_can_be_used_raises_no_issue(rig: Rig, good: dict[str, Any]) -> None:
    entry = await running(rig, **({SWITCH: True} | good))
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None


@pytest.mark.parametrize("stored", [None, False])
async def test_a_pause_off_or_missing_raises_no_issue(rig: Rig, stored: Any) -> None:
    entry = await running(rig) if stored is None else await running(rig, **{SWITCH: stored})
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None
    await heats(rig)


@pytest.mark.parametrize(
    "hidden",
    [
        {MINUTES: 99},
        {MINUTES: "soon"},
        {MINUTES: math.nan},
        {MINUTES: None},
        {MINUTES: True},
        {MINUTES: -4},
        {MINUTES: [3]},
    ],
    ids=repr,
)
async def test_the_switch_off_keeps_a_hidden_length_unchecked_and_raises_no_issue(
    rig: Rig, hidden: dict[str, Any]
) -> None:
    entry = await running(rig, **({SWITCH: False} | hidden))
    assert issue(rig) is None
    assert dict(entry.options["control"])[SWITCH] is False
    for key, value in hidden.items():
        assert repr(entry.options["control"][key]) == repr(value)  # NaN included
    await heats(rig)


async def test_a_length_stored_with_no_switch_is_never_judged(rig: Rig) -> None:
    entry = await running(rig, **{MINUTES: 99})
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None
    await heats(rig)


async def test_monitoring_only_keeps_a_stored_pause_unused_and_raises_no_issue(rig: Rig) -> None:
    """No write path: nothing to hold, so nothing to judge — even what cannot be used."""
    bad = {"control": {SWITCH: True, MINUTES: math.nan}, "level": "advanced"}
    entry = add_current_entry(rig, without_control(options(rig.zones)) | bad)
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None
    assert entry.runtime_data.control is None
    assert dict(entry.options["control"]).keys() == bad["control"].keys()  # kept as stored


# --- the issue is a live state --------------------------------------------------------------------


async def test_the_issue_is_raised_and_cleared_at_each_setup(rig: Rig) -> None:
    """The value fixed and saved — the save reloads — takes it away; broken again by hand in the
    store, the next setup raises it again, though it was deleted by hand meanwhile."""
    entry = await running(rig, **{SWITCH: True, MINUTES: 50})
    assert issue(rig) is not None
    fixed = with_pause(dict(entry.options), **{MINUTES: 5})
    rig.hass.config_entries.async_update_entry(entry, options=fixed)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None
    broken = with_pause(dict(entry.options), **{MINUTES: math.nan})
    rig.hass.config_entries.async_update_entry(entry, options=broken)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is not None
    ir.async_delete_issue(rig.hass, DOMAIN, f"{INVALID_ISSUE}_{entry.entry_id}")
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is not None


async def test_the_switch_turned_off_clears_the_issue(rig: Rig) -> None:
    entry = await running(rig, **{SWITCH: True, MINUTES: 60})
    assert issue(rig) is not None
    rig.hass.config_entries.async_update_entry(
        entry, options=with_pause(dict(entry.options), **{SWITCH: False})
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is None


async def test_the_issue_names_the_values_as_stored(rig: Rig) -> None:
    """The user finds what to change: the stored values are in the issue's placeholders, a missing
    one as a dash, and every placeholder the texts use is given."""
    await running(rig, **{SWITCH: True, MINUTES: "soon"})
    found = issue(rig)
    assert found is not None
    given = found.translation_placeholders or {}
    assert set(given) == {"switch", "minutes"}
    assert given["minutes"] == "soon"
    assert given["switch"] == "True"
    import json
    from pathlib import Path

    texts = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations"
    for language in ("en", "pl"):
        text = json.loads((texts / f"{language}.json").read_text(encoding="utf-8"))["issues"][
            INVALID_ISSUE
        ]
        named = set(re.findall(r"{(\w+)}", text["title"] + text["description"]))
        assert named <= set(given), (language, named - set(given))


async def test_a_missing_value_is_named_as_a_dash(rig: Rig) -> None:
    await running(rig, **{SWITCH: "yes"})
    found = issue(rig)
    assert found is not None
    given = found.translation_placeholders or {}
    assert given["switch"] == "yes"
    assert given["minutes"] == "-"


async def test_an_issue_of_the_pause_and_of_the_guard_stand_side_by_side(rig: Rig) -> None:
    """Two options, each its own issue: a bad pause with a bad guard raises both; fixing the
    pause leaves the guard's."""
    entry = await running(
        rig, **{SWITCH: True, MINUTES: 99, GUARD_SWITCH: True, "valve_guard_start": 150}
    )
    assert issue(rig) is not None
    assert issue(rig, "valve_guard_invalid") is not None
    rig.hass.config_entries.async_update_entry(
        entry, options=with_pause(dict(entry.options), **{MINUTES: 5})
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is None
    assert issue(rig, "valve_guard_invalid") is not None


async def test_removing_the_entry_deletes_the_issue(rig: Rig) -> None:
    entry = await running(rig, **{SWITCH: True, MINUTES: 99})
    assert issue(rig) is not None
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await async_remove_entry(rig.hass, entry)
    assert issue(rig) is None


async def test_unloading_leaves_no_other_issue_of_the_pause_behind(rig: Rig) -> None:
    entry = await running(rig, **{SWITCH: True})
    assert issue(rig) is None
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    assert issue(rig) is None


async def test_a_usable_pause_alone_gives_the_sensor_heating_held(rig: Rig) -> None:
    """The contract: the sensor "Heating held" exists also where only the pause is on (the limit
    and the cut-off off). It holds nothing while the boiler heats: off, or not known yet."""
    await running(rig, **{SWITCH: True, MINUTES: 5}, outdoor_cutoff=False)
    await heats(rig)
    sensor = rig.state("binary_sensor", "heating_held")
    assert sensor.state in ("off", "unavailable")
    assert sensor.state != "on"


async def test_a_pause_that_cannot_be_used_holds_nothing_back_in_the_sensor(rig: Rig) -> None:
    """A pause that cannot be used is off: whatever the sensor says, it is never "on" for it, and
    the room's call heats."""
    await running(rig, **{SWITCH: True, MINUTES: 99}, outdoor_cutoff=False)
    await heats(rig)
    await rig.advance(200)
    assert rig.entry is not None
    found = er.async_get(rig.hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{rig.entry.entry_id}_heating_held"
    )
    if found is not None:  # the sensor may exist or not for a pause that is off; never "on"
        state = rig.hass.states.get(found)
        assert state is not None
        assert state.state != "on"
