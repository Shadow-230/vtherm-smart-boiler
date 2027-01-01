"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, R9; the contract
``research/2026-12-31-plan-w61/contract-wave2.md``, 4.4): a stored guard of open valves that cannot
be used — wrong type, NaN, out of range, too close, a switch that is no yes or no — switches the
guard off with a repair issue, ``valve_guard_invalid`` (a warning, not fixable); control runs. The
issue is a live state: raised or deleted at each setup from the stored value, as the outdoor
cut-off's is. Monitoring only, and a switch that is off, are never judged.

Written from the plan and the contract, not from the code.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import async_remove_entry
from custom_components.vtherm_smart_boiler.const import DOMAIN

from .guard_support import (
    INVALID_ISSUE,
    OPENING,
    START,
    STOP,
    SWITCH,
    WAIT,
    issue,
    running,
    with_guard,
)
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
    without_control,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TEXTS = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations"

BAD = [
    {START: "high"},
    {START: 19},
    {START: 19.9},
    {START: 101},
    {START: math.nan},
    {START: math.inf},
    {START: True},
    {START: [50]},
    {START: "50"},
    {STOP: "low"},
    {STOP: 4},
    {STOP: math.nan},
    {STOP: False},
    {OPENING: -1},
    {OPENING: 11},
    {OPENING: "3"},
    {OPENING: math.nan},
    {WAIT: 0},
    {WAIT: 16},
    {WAIT: "2"},
    {WAIT: True},
    {START: 50, STOP: 50},  # Y equal to X
    {START: 50, STOP: 45},  # closer than 10
    {START: 50, STOP: 60},  # Y above X
    {START: 25, STOP: 50},  # swapped
    {START: 30},  # the default Y, 25, is then too close
    {SWITCH: "yes"},
    {SWITCH: "false"},
    {SWITCH: 1},
    {SWITCH: 0},
    {SWITCH: [True]},
    {SWITCH: math.nan},
]


async def heats(rig: Rig) -> None:
    """Control on, the room calling: the boiler is told to heat — the guard holds nothing."""
    await rig.switch(True)
    await rig.advance(60)
    assert ("ch", True) in rig.gateway.calls
    assert ("ch", False) not in rig.gateway.calls


@pytest.mark.parametrize("bad", BAD, ids=repr)
async def test_a_value_that_cannot_be_used_switches_the_guard_off_and_control_runs(
    rig: Rig, bad: dict[str, Any]
) -> None:
    """R9: a repair issue names it, the entry loads, control is not stopped and the room's call
    heats as it would with no guard — nothing is held for a value nobody can read."""
    keys = {SWITCH: True} | bad
    entry = await running(rig, **keys)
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
        {START: 50, STOP: 25},
        {START: 20, STOP: 5},
        {START: 20, STOP: 10},
        {START: 100, STOP: 90},
        {START: 50, STOP: 40},
        {START: 22.5, STOP: 12.5},  # off the form's step: usable
        {OPENING: 0},
        {OPENING: 10},
        {WAIT: 1},
        {WAIT: 15},
        {START: None},  # none stored: the default
        {STOP: None},
        {OPENING: None},
        {WAIT: None},
    ],
    ids=repr,
)
async def test_a_value_that_can_be_used_raises_no_issue(rig: Rig, good: dict[str, Any]) -> None:
    entry = await running(rig, **{SWITCH: True} | good)
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None


@pytest.mark.parametrize("stored", [None, False])
async def test_a_guard_off_or_missing_raises_no_issue(rig: Rig, stored: Any) -> None:
    entry = await running(rig) if stored is None else await running(rig, **{SWITCH: stored})
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None
    await heats(rig)


@pytest.mark.parametrize(
    "hidden",
    [
        {START: 50, STOP: 50},
        {START: "high", STOP: math.nan},
        {START: None, STOP: None, OPENING: None, WAIT: None},
        {OPENING: -4, WAIT: 99},
        {START: True, STOP: False},
    ],
    ids=repr,
)
async def test_the_switch_off_keeps_hidden_numbers_unchecked_and_raises_no_issue(
    rig: Rig, hidden: dict[str, Any]
) -> None:
    entry = await running(rig, **{SWITCH: False} | hidden)
    assert issue(rig) is None
    assert dict(entry.options["control"])[SWITCH] is False
    for key, value in hidden.items():
        assert repr(entry.options["control"][key]) == repr(value)  # NaN included
    await heats(rig)


async def test_monitoring_only_keeps_a_stored_guard_unused_and_raises_no_issue(rig: Rig) -> None:
    """No write path: nothing to hold, so nothing to judge — even what cannot be used."""
    bad = {"control": {SWITCH: True, START: "high", STOP: math.nan}}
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
    entry = await running(rig, **{SWITCH: True, STOP: 50})
    assert issue(rig) is not None
    fixed = with_guard(dict(entry.options), **{STOP: 25})
    rig.hass.config_entries.async_update_entry(entry, options=fixed)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None
    broken = with_guard(dict(entry.options), **{WAIT: math.nan})
    rig.hass.config_entries.async_update_entry(entry, options=broken)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is not None
    ir.async_delete_issue(rig.hass, DOMAIN, f"{INVALID_ISSUE}_{entry.entry_id}")
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is not None


async def test_the_switch_turned_off_clears_the_issue(rig: Rig) -> None:
    entry = await running(rig, **{SWITCH: True, START: 150})
    assert issue(rig) is not None
    rig.hass.config_entries.async_update_entry(
        entry, options=with_guard(dict(entry.options), **{SWITCH: False})
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is None


async def test_the_issue_follows_the_values_it_names(rig: Rig) -> None:
    """One issue, whichever value is wrong: a second wrong value changes nothing in what is
    raised, and putting one right while the other stays wrong leaves it."""
    entry = await running(rig, **{SWITCH: True, START: 150, WAIT: 0})
    assert issue(rig) is not None
    rig.hass.config_entries.async_update_entry(
        entry, options=with_guard(dict(entry.options), **{START: 50})
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is not None  # W is still 0
    rig.hass.config_entries.async_update_entry(
        entry, options=with_guard(dict(entry.options), **{WAIT: 2})
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is None


async def test_the_issue_names_the_values_as_stored(rig: Rig) -> None:
    """The user finds what to change: the stored values are in the issue's placeholders, a missing
    one as a dash, and every placeholder the texts use is given."""
    await running(rig, **{SWITCH: True, START: "high", STOP: 25})
    found = issue(rig)
    assert found is not None
    given = found.translation_placeholders or {}
    assert given
    assert "high" in " ".join(str(value) for value in given.values())
    for language in ("en", "pl"):
        texts = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))["issues"]
        text = texts[INVALID_ISSUE]
        assert text["title"].strip()
        assert text["description"].strip()
        named = set(re.findall(r"{(\w+)}", text["title"] + text["description"]))
        assert named <= set(given), (language, named - set(given))


async def test_an_issue_of_the_cutoff_and_of_the_guard_stand_side_by_side(rig: Rig) -> None:
    """Two options, each its own issue: a bad cut-off with a bad guard raises both; fixing the
    guard leaves the cut-off's."""
    entry = await running(rig, **{SWITCH: True, START: 150, "outdoor_cutoff_temperature": "warm"})
    assert issue(rig) is not None
    assert issue(rig, "outdoor_cutoff_invalid") is not None
    rig.hass.config_entries.async_update_entry(
        entry, options=with_guard(dict(entry.options), **{START: 50})
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig) is None
    assert issue(rig, "outdoor_cutoff_invalid") is not None


async def test_removing_the_entry_deletes_the_issue(rig: Rig) -> None:
    entry = await running(rig, **{SWITCH: True, START: 150})
    assert issue(rig) is not None
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await async_remove_entry(rig.hass, entry)
    assert issue(rig) is None


async def test_unloading_leaves_no_other_issue_of_the_guard_behind(rig: Rig) -> None:
    entry = await running(rig, **{SWITCH: True})
    assert issue(rig) is None
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    assert issue(rig) is None
