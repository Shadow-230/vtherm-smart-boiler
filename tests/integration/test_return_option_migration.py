"""W32 (R2): the migration to minor version 36 drops the two options of the return by itself after
another controller (``return_after_outside_change``, ``return_after_switch_hand_back``) from the
control section; every other stored value stays; a control section of another shape is left as it
is; an entry that never had them is left as it is. Written from ``research/2026-12-25-w32-resume-
button-spec.md``, not from the migration's code.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import async_migrate_entry
from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow
from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import Rig, issue, rig, start  # noqa: F401
from .test_control_resume import aside, step_aside, until_aside

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEYS = ("return_after_outside_change", "return_after_switch_hand_back")
OTHER_CONTROL = {
    "write_path": "opentherm_gw",
    "gateway_id": "gw",
    "topology": "gateway_with_thermostat",
    "thermostat_kind": "opentherm",
    "hard_min": 30.0,
    "curve": {"slope": 1.1, "shift": 0.5},
    "alarm_reactions": {"write_ignored": "hand_back"},
    "decision_interval_min": 3,
}
# What a hand edit, an older version or a script may have stored under the keys.
VALUES: list[Any] = [True, False, "true", "garbage", 1, 0, 0.5, None, [], {}, ["x"], {"a": 1}]


def entry_at(hass: HomeAssistant, minor: int, options: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=minor
    )
    entry.add_to_hass(hass)
    return entry


def with_keys(value_one: Any, value_two: Any) -> dict[str, Any]:
    return {
        "signals": {"flame": "binary_sensor.flame", "flow_temperature": "sensor.flow"},
        "boiler": {"class": "flow_setpoint", "dhw": "combi"},
        "control": {**OTHER_CONTROL, KEYS[0]: value_one, KEYS[1]: value_two},
    }


def test_the_entry_version_is_36_or_later() -> None:
    """R2: the step is minor version 36 — the entry's new version."""
    assert SmartBoilerConfigFlow.MINOR_VERSION >= 36


@pytest.mark.parametrize("minor", [35, 34])
@pytest.mark.parametrize("value", VALUES, ids=repr)
async def test_both_keys_are_dropped_whatever_they_hold(
    hass: HomeAssistant, minor: int, value: Any
) -> None:
    """R2: a True, a False or anything else stored under either key goes with the key; the entry
    ends at this version, and every other stored value stays as it was."""
    options = with_keys(value, value)
    before = copy.deepcopy(options)
    entry = entry_at(hass, minor, options)
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == SmartBoilerConfigFlow.MINOR_VERSION
    assert entry.options["control"] == OTHER_CONTROL
    assert entry.options["signals"] == before["signals"]
    assert entry.options["boiler"] == before["boiler"]


@pytest.mark.parametrize("which", KEYS)
async def test_one_key_alone_is_dropped_too(hass: HomeAssistant, which: str) -> None:
    """R2: a section that holds one of the two — the other absent — loses it as well."""
    options = with_keys(True, True)
    del options["control"][next(key for key in KEYS if key != which)]
    entry = entry_at(hass, 35, options)
    assert await async_migrate_entry(hass, entry)
    assert entry.options["control"] == OTHER_CONTROL


@pytest.mark.parametrize("minor", [36, 35])
async def test_an_entry_that_never_had_the_keys_ends_as_it_began(
    hass: HomeAssistant, minor: int
) -> None:
    """R2: a section without them is left as it is — nothing added, nothing else changed."""
    options = {
        "signals": {"flame": "binary_sensor.flame"},
        "control": dict(OTHER_CONTROL),
    }
    entry = entry_at(hass, minor, copy.deepcopy(options))
    assert await async_migrate_entry(hass, entry)
    assert entry.options["control"] == OTHER_CONTROL
    assert entry.options["signals"] == options["signals"]
    assert not any(key in entry.options["control"] for key in KEYS)


@pytest.mark.parametrize(
    "control",
    ["gateway", ["return_after_outside_change"], 5, 0.5, True, None, {}],
    ids=repr,
)
async def test_a_control_section_of_another_shape_is_left_as_it_is(
    hass: HomeAssistant, control: Any
) -> None:
    """R2: a control section that is no mapping — or an empty one — has nothing to drop: the
    migration neither crashes nor rewrites it, and the rest of the options stay."""
    options = {"signals": {"flame": "binary_sensor.flame"}, "control": control}
    entry = entry_at(hass, 35, copy.deepcopy(options))
    assert await async_migrate_entry(hass, entry)
    assert entry.minor_version == SmartBoilerConfigFlow.MINOR_VERSION
    assert entry.options["control"] == control
    assert entry.options["signals"] == options["signals"]


async def test_an_entry_without_a_control_section_gets_none(hass: HomeAssistant) -> None:
    """R2: a monitoring-only entry gets no control section out of the migration."""
    entry = entry_at(hass, 35, {"signals": {"flame": "binary_sensor.flame"}})
    assert await async_migrate_entry(hass, entry)
    assert "control" not in entry.options
    assert entry.minor_version == SmartBoilerConfigFlow.MINOR_VERSION


async def test_a_second_migration_changes_nothing(hass: HomeAssistant) -> None:
    """R2: migrating an entry already at this version, or one whose keys a hand edit put back,
    is a no-op for the version and drops nothing the migration did not own."""
    entry = entry_at(hass, 35, with_keys(True, True))
    assert await async_migrate_entry(hass, entry)
    once = copy.deepcopy(dict(entry.options))
    assert await async_migrate_entry(hass, entry)
    assert dict(entry.options) == once
    assert entry.minor_version == SmartBoilerConfigFlow.MINOR_VERSION


async def test_an_entry_from_a_newer_version_is_not_touched(hass: HomeAssistant) -> None:
    """R2's negative: an entry whose major version is newer than this one reads cannot be
    migrated — refused, its options left with the keys."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=with_keys(True, True), version=2
    )
    entry.add_to_hass(hass)
    assert not await async_migrate_entry(hass, entry)
    assert entry.options["control"][KEYS[0]] is True


@pytest.mark.parametrize("keys", [(True, True), (True, False), (False, True), (False, False)])
@pytest.mark.parametrize("topology", ["gateway_standalone", "gateway_with_thermostat"])
async def test_an_entry_stored_with_the_options_set_up_never_returns_by_itself(
    rig: Rig, topology: str, keys: tuple[bool, bool]
) -> None:
    """R1, R2 through a real start: the entry as an earlier version stored it, at the old
    minor version, with the options on — the set-up migrates it, its section ends without the
    keys, and after stepping aside for another controller control stays aside through hours of
    quiet, the latch and its issue standing, nothing written."""
    if topology == "gateway_standalone":
        rig.gateway.thermostat = 0.0
        rig.gateway.publish()
    await start(
        rig,
        topology=topology,
        return_after_outside_change=keys[0],
        return_after_switch_hand_back=keys[1],
    )
    assert rig.entry is not None
    assert rig.entry.minor_version == SmartBoilerConfigFlow.MINOR_VERSION
    assert not any(key in rig.entry.options["control"] for key in KEYS)
    await rig.switch(True)
    await rig.advance(30)
    rig.gateway.forced = 60.0
    await until_aside(rig)
    rig.gateway.forced = None
    rig.gateway.publish()
    calls = len(rig.gateway.calls)
    await rig.advance(5 * 3600, step=60.0)
    assert aside(rig) == ["outside_change"]
    assert issue(rig, "control_latched") is not None
    assert len(rig.gateway.calls) == calls


async def test_the_step_aside_helper_matches_the_rig(rig: Rig) -> None:
    """The shared scene works on the current version's own options (a sanity check of the
    helper this file borrows)."""
    await step_aside(rig)
    assert aside(rig) == ["outside_change"]
