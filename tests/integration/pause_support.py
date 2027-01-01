"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings"; the contract
``research/2026-12-31-plan-w61/contract-pause.md``, B): the names the least pause after heating's
Home Assistant tests share, in one place.

The contract fixes the option's keys, the form's place (Control mode, the advanced level, after the
limit of open valves) and the repair issue's name; the tests read the form by its fields.
"""

from __future__ import annotations

from typing import Any

from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import Rig, add_current_entry, options, set_up

# The two keys of the ``control`` section.
SWITCH = "least_pause"
MINUTES = "least_pause_min"
KEYS = (SWITCH, MINUTES)
DEFAULTS = {SWITCH: False, MINUTES: 5}
# The repair issue of a stored value that cannot be used, ``<key>_<entry_id>``.
INVALID_ISSUE = "least_pause_invalid"
# The refusal's key in the form's errors, and its text's key.
OUT_OF_RANGE = "least_pause_out_of_range"
# The guard's switch, the field the pause follows.
GUARD_SWITCH = "valve_guard"


def stored(rig: Rig) -> dict[str, Any]:
    """The pause's keys as the options hold them (a key never written is absent)."""
    assert rig.entry is not None
    control = rig.entry.options["control"]
    return {key: control[key] for key in KEYS if key in control}


def with_pause(
    entry_options: dict[str, Any], level: str = "advanced", **keys: Any
) -> dict[str, Any]:
    """The options at ``level`` with the given pause keys in their control section."""
    out = dict(entry_options)
    out["level"] = level
    out["control"] = {**entry_options["control"], **keys}
    return out


async def running(rig: Rig, level: str = "advanced", **pause: Any) -> MockConfigEntry:
    """The entry set up at ``level`` with ``pause`` stored in its control section."""
    entry = add_current_entry(rig, with_pause(options(rig.zones), level, **pause))
    await set_up(rig, entry)
    return entry


def issue(rig: Rig, key: str = INVALID_ISSUE) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(DOMAIN, f"{key}_{rig.entry.entry_id}")
