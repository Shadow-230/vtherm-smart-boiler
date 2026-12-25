"""W33 (``docs/en/development/plans/plan-w33-outdoor-cutoff.md``, R1, W33-D2, W33-D13): the outdoor
cut-off's stored value and the upgrade, in Home Assistant.

A stored value is read at each setup: a key missing or none is its default; the switch off keeps
the hidden threshold and band unchecked; a value that cannot be used — wrong type, NaN, out of
range, past the 9 °C floor — leaves the cut-off off with the status ``invalid``, control running,
and a repair issue that is a live state (raised or deleted at each setup). The migration to minor
version 35 writes nothing into the options and raises one persistent issue, ``outdoor_cutoff_on``,
where a write path is stored; it goes once the stored cut-off differs from its defaults or the
entry is monitoring only, and is never raised again. Removing the entry deletes both issues.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import math
from typing import Any

import pytest
from homeassistant.components.repairs import ConfirmRepairFlow
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import async_migrate_entry, async_remove_entry
from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.repairs import async_create_fix_flow

from .cutoff_support import (
    BAND,
    DEFAULTS,
    INVALID_ISSUE,
    KEYS,
    MINOR,
    ON_ISSUE,
    SWITCH,
    TEMPERATURE,
    cutoff_issues,
    issue,
    with_cutoff,
    without_cutoff_keys,
)
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    options,
    ran_before,
    rig,  # noqa: F401
    set_up,
    without_control,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def warm(rig: Rig, outdoor: float = 25.0) -> None:
    """The outdoor sensor reads ``outdoor`` from the start, so the curve's mean is it too."""
    rig.outdoor = outdoor
    rig.live()


def control_state(rig: Rig) -> Any:
    return rig.state("sensor", "control_state")


def old_entry(rig: Rig, entry_options: dict[str, Any], minor: int = 34) -> MockConfigEntry:
    """An entry stored by the version before W33 (minor 34): none of the cut-off's keys, which
    the migration to 35 may not write either."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options=entry_options,
        version=1,
        minor_version=minor,
    )
    entry.add_to_hass(rig.hass)
    ran_before(rig, entry)
    return entry


async def heats_above_20(rig: Rig) -> None:
    """Control on, the room calling, 25 °C outdoors: the cut-off off lets heating through."""
    await rig.switch(True)
    await rig.advance(60)
    assert ("ch", True) in rig.gateway.calls
    assert ("ch", False) not in rig.gateway.calls
    assert control_state(rig).state == "heating"


async def holds_above_20(rig: Rig) -> None:
    """The cut-off on: VT calls, heating is held off and the reason says so."""
    await rig.switch(True)
    await rig.advance(60)
    assert ("ch", True) not in rig.gateway.calls
    state = control_state(rig)
    assert state.state == "idle"
    assert "outdoor_cutoff" in state.attributes["reasons"]


# --- a stored value is read at each setup -----------------------------------------------------


@pytest.mark.parametrize("keys", [{}, dict.fromkeys(KEYS), {SWITCH: None}, {BAND: None}])
async def test_a_key_missing_or_none_is_its_default(rig: Rig, keys: dict[str, Any]) -> None:
    """W33-D13: missing or none is the default — on at 20 °C with a band of 1 K: it holds at 25 °C
    and raises no issue (a current entry: no migration)."""
    warm(rig)
    entry = add_current_entry(rig, with_cutoff(without_cutoff_keys(options(rig.zones)), **keys))
    await set_up(rig, entry)
    assert cutoff_issues(rig.hass, entry) == {}
    await holds_above_20(rig)
    attributes = control_state(rig).attributes
    assert attributes["outdoor_cutoff"] == "holding"
    assert (attributes["outdoor_cutoff_threshold"], attributes["outdoor_cutoff_band"]) == (
        20.0,
        1.0,
    )


@pytest.mark.parametrize(
    "bad",
    [
        {TEMPERATURE: 9},
        {TEMPERATURE: 9.9},
        {TEMPERATURE: 31},
        {TEMPERATURE: math.nan},
        {TEMPERATURE: math.inf},
        {TEMPERATURE: -math.inf},
        {TEMPERATURE: "warm"},
        {TEMPERATURE: [20]},
        {TEMPERATURE: True},
        {BAND: 0},
        {BAND: 0.4},
        {BAND: 4},
        {BAND: math.nan},
        {BAND: "one"},
        {BAND: [1]},
        {SWITCH: "yes"},
        {SWITCH: 1},
        {SWITCH: [True]},
        {TEMPERATURE: 10.0, BAND: 1.5},  # threshold − band = 8.5, past the 9 °C floor
        {TEMPERATURE: 10.48, BAND: 1.5},  # 8.98: 0.02 under the floor, beyond the tolerance
        {TEMPERATURE: 1.0, BAND: 20.0},  # swapped
    ],
    ids=repr,
)
async def test_a_value_that_cannot_be_used_leaves_the_cutoff_off_and_control_running(
    rig: Rig, bad: dict[str, Any]
) -> None:
    """W33-D13 (decision 13 of the owner): the cut-off off with the status ``invalid``, control
    runs — the warm day heats, as VT calls —, a repair issue names it, and the control-options
    issue of a broken control section is not raised."""
    warm(rig)
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), **bad))
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert not entry.runtime_data.config.control_problem
    found = issue(rig.hass, entry, INVALID_ISSUE)
    assert found is not None
    assert found.translation_key == INVALID_ISSUE
    assert issue(rig.hass, entry, ON_ISSUE) is None
    assert issue(rig.hass, entry, "control_options_invalid") is None
    await heats_above_20(rig)
    attributes = control_state(rig).attributes
    assert attributes["outdoor_cutoff"] == "invalid"
    assert "outdoor_cutoff" not in attributes["reasons"]
    assert rig.state("binary_sensor", "boiler_called").state == "on"


@pytest.mark.parametrize(
    "usable",
    [
        {TEMPERATURE: 10.56, BAND: 1.56},  # 51 °F with a band of 2.8 °F, stored off the 0.5 step
        {TEMPERATURE: 10.495, BAND: 1.5},  # 0.005 under the floor: within the tolerance
        {TEMPERATURE: 20.3, BAND: 1.2},
        {TEMPERATURE: 10.0, BAND: 1.0},
        {TEMPERATURE: 30.0, BAND: 3.0},
        {TEMPERATURE: 12.0, BAND: 3.0},  # returns at exactly 9 °C
    ],
    ids=repr,
)
async def test_a_value_off_the_step_or_at_the_floor_is_usable_and_raises_no_issue(
    rig: Rig, usable: dict[str, Any]
) -> None:
    """R1: a stored value off the 0.5 step (a °F answer gives it) is never unusable for that: only
    the bounds and the floor, with its tolerance, count."""
    warm(rig, outdoor=35.0)
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), **usable))
    await set_up(rig, entry)
    assert cutoff_issues(rig.hass, entry) == {}
    await rig.switch(True)
    await rig.advance(60)
    attributes = control_state(rig).attributes
    assert attributes["outdoor_cutoff"] == "holding"
    # shown on the plugin's two stored decimals (10.495 as 10.49)
    assert attributes["outdoor_cutoff_threshold"] == pytest.approx(usable[TEMPERATURE], abs=0.005)
    assert attributes["outdoor_cutoff_band"] == pytest.approx(usable[BAND], abs=0.005)
    assert ("ch", True) not in rig.gateway.calls


@pytest.mark.parametrize(
    "hidden",
    [
        {TEMPERATURE: 25.0, BAND: 2.0},
        {TEMPERATURE: 10.0, BAND: 3.0},  # past the floor, hidden behind the switch off
        {TEMPERATURE: "warm", BAND: math.nan},
        {TEMPERATURE: None, BAND: None},
    ],
    ids=repr,
)
async def test_the_switch_off_keeps_hidden_values_unchecked(
    rig: Rig, hidden: dict[str, Any]
) -> None:
    """R1: the switch off — a usable ``false`` —: the cut-off off, the hidden values neither
    checked nor refused, no issue, and the warm day heats."""
    warm(rig)
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), **{SWITCH: False}, **hidden))
    await set_up(rig, entry)
    assert cutoff_issues(rig.hass, entry) == {}
    await heats_above_20(rig)
    assert control_state(rig).attributes["outdoor_cutoff"] == "off"
    assert dict(entry.options["control"])[SWITCH] is False  # kept as stored
    for key, value in hidden.items():
        assert repr(entry.options["control"][key]) == repr(value)  # NaN included


async def test_a_stray_summer_threshold_is_never_read(rig: Rig) -> None:
    """0.2.1 removed ``summer_threshold``; a stray one stored beside the option is not its
    threshold: at 18 °C outdoors, below the default 20 °C, heating runs."""
    warm(rig, outdoor=18.0)
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), summer_threshold=16))
    await set_up(rig, entry)
    await heats_above_20(rig)
    assert control_state(rig).attributes["outdoor_cutoff"] == "below"
    assert cutoff_issues(rig.hass, entry) == {}


# --- the repair issue of an unusable value is a live state ------------------------------------


async def test_the_unusable_values_issue_is_raised_and_cleared_at_each_setup(rig: Rig) -> None:
    """W33-D13: raised at setup from the stored value; the value fixed and saved — the save
    reloads — takes it away; made unusable again by hand in the store, the next setup raises it
    again."""
    warm(rig)
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), **{TEMPERATURE: "warm"}))
    await set_up(rig, entry)
    assert issue(rig.hass, entry, INVALID_ISSUE) is not None
    fixed = with_cutoff(dict(entry.options), **{TEMPERATURE: 22.0})
    rig.hass.config_entries.async_update_entry(entry, options=fixed)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig.hass, entry, INVALID_ISSUE) is None
    broken = with_cutoff(dict(entry.options), **{BAND: math.nan})
    rig.hass.config_entries.async_update_entry(entry, options=broken)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig.hass, entry, INVALID_ISSUE) is not None
    # A reload from the same store raises it again though it was deleted by hand meanwhile.
    ir.async_delete_issue(rig.hass, DOMAIN, f"{INVALID_ISSUE}_{entry.entry_id}")
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig.hass, entry, INVALID_ISSUE) is not None


async def test_the_switch_turned_off_clears_the_unusable_values_issue(rig: Rig) -> None:
    """The switch off makes the hidden pair unchecked: the issue goes at the reload."""
    warm(rig)
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), **{TEMPERATURE: 99.0}))
    await set_up(rig, entry)
    assert issue(rig.hass, entry, INVALID_ISSUE) is not None
    rig.hass.config_entries.async_update_entry(
        entry, options=with_cutoff(dict(entry.options), **{SWITCH: False})
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig.hass, entry, INVALID_ISSUE) is None


async def test_monitoring_only_keeps_a_stored_value_unused_and_raises_no_issue(rig: Rig) -> None:
    """R4: monitoring only has no write path to hold: the three keys, stored in a control section
    kept beside it, are kept and unused — no entity, no issue, even for an unusable one."""
    bad = {"control": {SWITCH: True, TEMPERATURE: "warm", BAND: math.nan}}
    entry = add_current_entry(rig, without_control(options(rig.zones)) | bad)
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert cutoff_issues(rig.hass, entry) == {}
    assert entry.runtime_data.control is None
    assert dict(entry.options["control"]) == bad["control"]  # kept as stored


# --- the upgrade -------------------------------------------------------------------------------


async def test_the_migration_writes_nothing_and_raises_the_notice_once(rig: Rig) -> None:
    """R1: an entry at minor version 34, control configured, none of the keys: the migration to
    35 stores nothing — missing keys read as their defaults — and raises ``outdoor_cutoff_on``:
    persistent, fixable with Home Assistant's confirm flow."""
    stored = options(rig.zones)
    entry = old_entry(rig, copy.deepcopy(stored))
    assert await async_migrate_entry(rig.hass, entry)
    assert entry.minor_version == MINOR == SmartBoilerConfigFlow.MINOR_VERSION
    assert dict(entry.options) == stored  # nothing written
    assert not set(KEYS) & set(entry.options["control"])
    found = issue(rig.hass, entry, ON_ISSUE)
    assert found is not None
    assert found.translation_key == ON_ISSUE
    assert found.is_persistent
    assert found.is_fixable
    # "The outdoor cut-off is on at 20 °C": the default threshold, filled in the user's unit.
    assert found.translation_placeholders is not None
    assert "20" in found.translation_placeholders["threshold"]
    assert not issue(rig.hass, entry, INVALID_ISSUE)
    flow = await async_create_fix_flow(rig.hass, found.issue_id, {"entry_id": entry.entry_id})
    assert isinstance(flow, ConfirmRepairFlow)  # acknowledged, it goes: the plain confirmation


async def test_an_upgraded_entry_runs_with_the_cutoff_on_at_20_with_1_k(rig: Rig) -> None:
    """After the migration the cut-off is on at 20 °C with a 1 K band, whatever is stored: the
    house that heated above 20 °C outdoors now holds heating off, and the issue says so."""
    warm(rig)
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    assert entry.minor_version == MINOR
    assert issue(rig.hass, entry, ON_ISSUE) is not None
    await holds_above_20(rig)
    attributes = control_state(rig).attributes
    assert (attributes["outdoor_cutoff_threshold"], attributes["outdoor_cutoff_band"]) == (
        DEFAULTS[TEMPERATURE],
        DEFAULTS[BAND],
    )


async def test_the_notice_is_raised_with_control_configured_but_switched_off(rig: Rig) -> None:
    """A write path stored counts, switched on or not: the control section holds one, the wish is
    off (the rig's control starts off)."""
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    assert rig.state("binary_sensor", "control").state == "off"
    assert issue(rig.hass, entry, ON_ISSUE) is not None


async def test_the_notice_is_not_raised_again_once_acknowledged_and_restarted(rig: Rig) -> None:
    """Raised once, by the migration, never again: acknowledged — the issue deleted, as the
    confirm flow does — and the entry reloaded or restarted, it stays gone."""
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    assert issue(rig.hass, entry, ON_ISSUE) is not None
    ir.async_delete_issue(rig.hass, DOMAIN, f"{ON_ISSUE}_{entry.entry_id}")
    for _ in range(2):
        assert await rig.hass.config_entries.async_reload(entry.entry_id)
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert issue(rig.hass, entry, ON_ISSUE) is None


async def test_the_notice_survives_a_restart_while_it_stands(rig: Rig) -> None:
    """Persistent, and no setup deletes it while the stored cut-off is at its defaults."""
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    found = issue(rig.hass, entry, ON_ISSUE)
    assert found is not None
    assert found.is_persistent


@pytest.mark.parametrize(
    "change",
    [
        {SWITCH: False},
        {TEMPERATURE: 22.0},
        {BAND: 1.5},
        {TEMPERATURE: 20.0, BAND: 2.0},
        {TEMPERATURE: 20.5},
    ],
    ids=repr,
)
async def test_the_notice_goes_once_the_setting_differs_from_its_defaults(
    rig: Rig, change: dict[str, Any]
) -> None:
    """A setting changed — off, another threshold or band — takes the notice away at the reload
    the save causes."""
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    assert issue(rig.hass, entry, ON_ISSUE) is not None
    rig.hass.config_entries.async_update_entry(
        entry, options=with_cutoff(dict(entry.options), **change)
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig.hass, entry, ON_ISSUE) is None


async def test_the_notice_stays_where_the_setting_is_saved_unchanged(rig: Rig) -> None:
    """The defaults saved as they are — or the entry reloaded with them — change nothing: the
    notice stays until the setting really differs."""
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    saved = with_cutoff(dict(entry.options), **DEFAULTS)
    rig.hass.config_entries.async_update_entry(entry, options=saved)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue(rig.hass, entry, ON_ISSUE) is not None


async def test_the_notice_goes_once_the_entry_is_monitoring_only(rig: Rig) -> None:
    """Checked at each setup: control taken out of the options, the notice has no write path to
    speak of and goes at the next setup."""
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    assert issue(rig.hass, entry, ON_ISSUE) is not None
    rig.hass.config_entries.async_update_entry(entry, options=without_control(dict(entry.options)))
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig.hass, entry, ON_ISSUE) is None


async def test_monitoring_only_at_the_upgrade_raises_no_notice(rig: Rig) -> None:
    """R1: monitoring only has the option on, unused: no write path stored, no issue — and no
    cut-off entity."""
    entry = old_entry(rig, without_control(options(rig.zones)))
    await set_up(rig, entry)
    assert cutoff_issues(rig.hass, entry) == {}
    assert entry.minor_version == MINOR


async def test_a_new_entry_has_the_cutoff_on_and_no_notice(rig: Rig) -> None:
    """An entry made by this version — stored at the current minor version, no migration — has
    the option on with no issue."""
    warm(rig)
    entry = add_current_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    assert cutoff_issues(rig.hass, entry) == {}
    await holds_above_20(rig)


async def test_an_entry_at_the_current_version_is_not_told_again(rig: Rig) -> None:
    """An entry already at the current minor version raises nothing at a setup, as every
    migration step runs only once."""
    entry = old_entry(rig, options(rig.zones), minor=MINOR)
    await set_up(rig, entry)
    assert cutoff_issues(rig.hass, entry) == {}


async def test_the_upgrade_from_the_first_minor_version_strips_summer_threshold(rig: Rig) -> None:
    """An entry at minor version 1 with the removed ``summer_threshold: 16``: stripped by the
    old migration, the new keys at their defaults (missing, not written), the notice raised."""
    stored = options(rig.zones)
    stored["control"] = {**stored["control"], "summer_threshold": 16}
    entry = old_entry(rig, stored, minor=1)
    await set_up(rig, entry)
    assert entry.minor_version == MINOR
    assert "summer_threshold" not in entry.options["control"]
    assert not set(KEYS) & set(entry.options["control"])
    assert issue(rig.hass, entry, ON_ISSUE) is not None


@pytest.mark.parametrize(
    "control",
    [
        None,
        "gateway",
        ["opentherm_gw"],
        5,
        {},
        {"write_path": None},
        {"write_path": ""},
        {"write_path": 5},
        {"write_path": ["opentherm_gw"]},
        {"write_path": "none"},
    ],
    ids=str,
)
async def test_the_migration_takes_a_control_section_of_any_shape_and_tells_nothing_false(
    rig: Rig, control: Any
) -> None:
    """Wrong or missing input at the step that decides whether to tell: a control section that
    is no mapping, or one with no write path a notice could be about, is no control configured —
    the migration runs to 35, writes nothing, raises no notice and does not crash."""
    stored = options(rig.zones) | {"control": control}
    entry = old_entry(rig, copy.deepcopy(stored))
    assert await async_migrate_entry(rig.hass, entry)
    assert entry.minor_version == MINOR
    assert dict(entry.options) == stored
    assert cutoff_issues(rig.hass, entry) == {}


async def test_the_migration_takes_a_control_section_with_a_stored_cutoff_of_the_wrong_type(
    rig: Rig,
) -> None:
    """Keys of the wrong type already stored at the step (a hand edit, a newer or other version):
    it writes nothing and corrects nothing — the read at each setup judges them — and does not
    crash."""
    stored = options(rig.zones)
    stored["control"] = {**stored["control"], SWITCH: "yes", TEMPERATURE: "warm", BAND: None}
    entry = old_entry(rig, copy.deepcopy(stored))
    assert await async_migrate_entry(rig.hass, entry)
    assert entry.minor_version == MINOR
    assert dict(entry.options) == stored


# --- removing the entry ------------------------------------------------------------------------


async def test_removing_the_entry_deletes_both_issues(rig: Rig) -> None:
    """``async_remove_entry`` deletes the upgrade's notice and the unusable value's issue with
    the rest."""
    entry = old_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    for key in (ON_ISSUE, INVALID_ISSUE):  # both at once: the second by hand
        if issue(rig.hass, entry, key) is None:
            ir.async_create_issue(
                rig.hass,
                DOMAIN,
                f"{key}_{entry.entry_id}",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=key,
            )
    assert set(cutoff_issues(rig.hass, entry)) == {ON_ISSUE, INVALID_ISSUE}
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await async_remove_entry(rig.hass, entry)
    assert cutoff_issues(rig.hass, entry) == {}
