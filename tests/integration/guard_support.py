"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings"): the names the
guard of open valves' Home Assistant tests share, in one place.

The plan and the contract (``research/2026-12-31-plan-w61/contract-wave2.md``, 4.1 and 4.2) fix the
option's keys; they leave open the name of the form's one placeholder that carries the notes and
the keys of the refusals' texts: the tests read the notes as the text of every placeholder the
guard adds (``guard_text``) and the refusals by their field.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

from . import control_chain
from .test_control import Rig, add_current_entry, options, set_up

# The five keys of the ``control`` section (the plan's "The settings").
SWITCH = "valve_guard"
# The form's choice for the first key (2027-01-01: a choice of two, where it was a switch); what is
# stored stays a bool, ``False`` for the first, ``True`` for the second.
ALARM_ONLY = "alarm_only"
HOLD_AND_ALARM = "hold_and_alarm"
CHOICES = (ALARM_ONLY, HOLD_AND_ALARM)
START = "valve_guard_start"
STOP = "valve_guard_stop"
OPENING = "valve_guard_opening_min"
WAIT = "valve_guard_wait_min"
KEYS = (SWITCH, START, STOP, OPENING, WAIT)
NUMBERS = (START, STOP, OPENING, WAIT)
DEFAULTS = {SWITCH: False, START: 50, STOP: 25, OPENING: 3, WAIT: 2}
# The repair issue of a stored value that cannot be used, ``<key>_<entry_id>``.
INVALID_ISSUE = "valve_guard_invalid"
# The circuit's tick and entity.
OWN_WAY = "own_way"
OWN_WAY_ENTITY = "own_way_entity"

# The placeholders "Control mode"'s description has without the guard: what the notes are not.
# (W66: the two temperatures of the tick near freezing are in a field's words, no note either.)
OTHER_PLACEHOLDERS = {
    "waits",
    "cutoff_hint",
    "guide",
    "pause_min",
    "pause_max",
    # W66 put the two temperatures of a tick into "Control mode"; W67 moved them to the tab
    # "Rooms and limits" (``frost``, ``release``). Neither is a note of the guard.
    "small_frost",
    "small_release",
    "frost",
    "release",
}


def choice(on: Any) -> Any:
    """What the form answers for the limit where the test means ``on``: a bool becomes its choice
    (``True``: hold and alarm, ``False``: alarm only); anything else is left as it is, so a test of
    an answer that is neither passes it through."""
    if isinstance(on, bool):
        return HOLD_AND_ALARM if on else ALARM_ONLY
    return on


def asks_decider(monkeypatch: pytest.MonkeyPatch, answer: bool) -> None:
    """The running VT asks a central boiler decider (``answer``) or does not, for the forms.
    ``vt_asks_decider`` is patched where the module defines it and where the forms may have
    imported it; its own reading is tested in ``test_vt_asks_decider.py``."""
    from custom_components.vtherm_smart_boiler import boiler_decider, config_flow

    def asks(*_args: Any, **_kwargs: Any) -> bool:
        return answer

    monkeypatch.setattr(boiler_decider, "vt_asks_decider", asks)
    monkeypatch.setattr(config_flow, "vt_asks_decider", asks, raising=False)


def fields_of(result: dict[str, Any]) -> list[str]:
    return [str(marker) for marker in result["data_schema"].schema]


def guard_text(result: dict[str, Any]) -> str:
    """The notes of the guard on "Control mode": the text of every description placeholder that
    is neither the cut-off's nor the form's waiting note — one placeholder in the plan; which
    one, the code's."""
    placeholders = result.get("description_placeholders") or {}
    return "\n".join(
        str(value)
        for key, value in placeholders.items()
        if key not in OTHER_PLACEHOLDERS and not str(key).startswith("cutoff")
    ).strip()


def names_room(text: str, entity_id: str, name: str) -> bool:
    """Whether ``text`` names a room by its entity, its thermostat's name or its short name."""
    short = entity_id.split(".", 1)[1]
    lowered = text.lower()
    return any(
        candidate.lower() in lowered
        for candidate in (entity_id, short, short.replace("_", " "), name)
    )


@dataclass
class Tried:
    """What one try at saving "Control mode" came to."""

    saved: bool
    result: dict[str, Any] = field(default_factory=dict)
    invalid: set[str] = field(default_factory=set)

    @property
    def refused_on(self) -> set[str]:
        """The fields the refusal is on: the form's own errors or Home Assistant's check of the
        field's box."""
        return set(self.result.get("errors") or {}) | self.invalid


async def open_mode(rig: Rig) -> dict[str, Any]:
    assert rig.entry is not None
    manager = rig.hass.config_entries.options
    menu = await manager.async_init(rig.entry.entry_id)
    result = await manager.async_configure(menu["flow_id"], {"next_step_id": "mode"})
    assert result["step_id"] == "mode"
    return result


def abort_open(rig: Rig) -> None:
    manager = rig.hass.config_entries.options
    for flow in manager.async_progress():
        manager.async_abort(flow["flow_id"])


async def try_mode(rig: Rig, *, save: bool = True, **answered: Any) -> Tried:
    """ "Control mode" answered with what it shows and ``answered`` — each field only once the form
    shows it, as a user fills in the fields a first answer reveals — and, where the form takes
    it, "Save and finish". A refusal leaves nothing open. The limit's own field is answered in the
    form's words: a bool given for it is turned into its choice (``choice``)."""
    if SWITCH in answered:
        answered = {**answered, SWITCH: choice(answered[SWITCH])}
    manager = rig.hass.config_entries.options
    result = await open_mode(rig)
    try:
        for _ in range(4):
            asked = set(fields_of(result))
            sent = control_chain.form_values(result) | {
                key: value for key, value in answered.items() if key in asked
            }
            result = await manager.async_configure(result["flow_id"], sent)
            if (
                result["type"] is not FlowResultType.FORM
                or result.get("errors")
                or set(fields_of(result)) == asked
            ):
                break
    except InvalidData as err:
        abort_open(rig)
        fields = set(err.schema_errors) | {str(part) for part in (err.path or [])}
        return Tried(False, {}, fields)
    if result["type"] is not FlowResultType.MENU:
        abort_open(rig)
        return Tried(False, result)
    if not save:
        abort_open(rig)
        return Tried(True, result)
    done = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    if done["type"] is FlowResultType.FORM and set(fields_of(done)) == {"save_anyway"}:
        # "Monitoring only" beside a stored control section: the form asks once more.
        done = await manager.async_configure(done["flow_id"], {"save_anyway": True})
    assert done["type"] is FlowResultType.CREATE_ENTRY, done
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return Tried(True, done)


def stored(rig: Rig) -> dict[str, Any]:
    """The guard's keys as the options hold them (a key never written is absent)."""
    assert rig.entry is not None
    control = rig.entry.options["control"]
    return {key: control[key] for key in KEYS if key in control}


def with_guard(entry_options: dict[str, Any], **keys: Any) -> dict[str, Any]:
    """The options with the given guard keys in their control section."""
    out = dict(entry_options)
    out["control"] = {**entry_options["control"], **keys}
    return out


async def running(rig: Rig, **guard: Any) -> MockConfigEntry:
    """The entry set up with ``guard`` stored in its control section."""
    entry = add_current_entry(rig, with_guard(options(rig.zones), **guard))
    await set_up(rig, entry)
    return entry


def issue(rig: Rig, key: str = INVALID_ISSUE) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(DOMAIN, f"{key}_{rig.entry.entry_id}")
