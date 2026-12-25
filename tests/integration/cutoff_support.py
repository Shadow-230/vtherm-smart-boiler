"""W33 (``docs/en/development/plans/plan-w33-outdoor-cutoff.md``): the names the outdoor cut-off's
Home Assistant tests share, in one place.

The plan fixes the option's keys (R1), the issue ``outdoor_cutoff_on``, the status
``no_live_reading``, the Control state's attributes and the journal kinds. It leaves open the ID of
the unusable value's issue, the binary sensor's key and the form's hint placeholder: their names
are the code's, kept here in one place.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

# R1: the three keys of the ``control`` section.
SWITCH = "outdoor_cutoff"
TEMPERATURE = "outdoor_cutoff_temperature"
BAND = "outdoor_cutoff_band"
KEYS = (SWITCH, TEMPERATURE, BAND)
DEFAULTS = {SWITCH: True, TEMPERATURE: 20.0, BAND: 1.0}

# The upgrade's one-time notice (R1) and the unusable value's issue (W33-D13; the plan does not
# name its ID), each ``<key>_<entry_id>``.
ON_ISSUE = "outdoor_cutoff_on"
INVALID_ISSUE = "outdoor_cutoff_invalid"
# The "Outdoor cut-off" binary sensor's key (its unique ID's suffix).
BINARY_SENSOR = "outdoor_cutoff"
# The placeholder of the form's description that carries the monitor's measured heating
# threshold (W33-D2); empty where nothing is shown.
HINT_PLACEHOLDER = "cutoff_hint"

# The journal kinds (W33-D6) and the Control state's reason.
JOURNAL_START, JOURNAL_END = "cutoff_start", "cutoff_end"
REASON = "outdoor_cutoff"

# The entry's current minor version, where the migration that raises the notice (35, W33.5b) has
# run and the later ones (36, W32: the return options dropped) with it.
MINOR = 36


def issue(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{key}_{entry.entry_id}")


def cutoff_issues(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, ir.IssueEntry]:
    """The two cut-off issues that exist now, by key."""
    found = {key: issue(hass, entry, key) for key in (ON_ISSUE, INVALID_ISSUE)}
    return {key: value for key, value in found.items() if value is not None}


def with_cutoff(entry_options: dict[str, Any], **keys: Any) -> dict[str, Any]:
    """The options with the given cut-off keys in their control section (a key given as
    ``None`` is stored as none)."""
    out = dict(entry_options)
    out["control"] = {**entry_options["control"], **keys}
    return out


def without_cutoff_keys(entry_options: dict[str, Any]) -> dict[str, Any]:
    """The options as an entry from before W33 stored them: none of the three keys."""
    out = dict(entry_options)
    out["control"] = {k: v for k, v in entry_options["control"].items() if k not in KEYS}
    return out
