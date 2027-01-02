"""W68 guard: every assistants' tool and the diagnostics file, asked after Home Assistant's own
stores were read again as after a restart, and the plugin's own stores too.

Four faults of 0.4's first test run were of this kind, each invisible until a restart: a repair
restored from the issue registry has its severity as plain text, not as the enum the plugin wrote,
and the whole list of repairs was ``null``. The tests of those tools had built everything fresh.
So here a house with all 0.4 added is asked, then set up again from what the first run stored
(control state, journal, history, held valves, advice) over the issue, device and entity registries
and the exposed entities read back by their own readers, and asked again:

- no tool answers an error, no answer says ``incomplete``, and the diagnostics file's
  ``read_failures`` is empty;
- every field that had a value before still has one, except the few a run that has just started
  cannot have — each listed below with its reason.

Written from the plan and the interfaces, not from the code. A tool added later is asked by the
same walk (``guards_support.ask_everything``).
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .guards_support import (
    DIAGNOSTICS,
    ONYX,
    QUARTZ,
    ask_everything,
    leaves,
    restart,
    rich_house,
)
from .test_control import Rig, rig  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# A field that had a value before the restart and may have none just after it, by its place in the
# answer (``tool.key.key``, the positions in lists left out), each with why. What the run that has
# just started has not lived through yet is here; nothing that a store keeps.
_NOT_HELD = (
    "what VT asked of the plugin in this run: the last reason a valve was not kept open is kept in "
    "memory, forgotten with the run (W68.5), and VT has not closed a valve since the start"
)
_NO_RECORDER = (
    "the rolling history comes back from the recorder (and its copy, used only beside it); this "
    "house has no recorder, so the run that has just started begins with none"
)
NOT_YET: dict[str, str] = {
    "boiler_status.control.hold_last_valves.not_held.at": _NOT_HELD,
    "boiler_status.control.hold_last_valves.not_held.cause": _NOT_HELD,
    "boiler_status.control.hold_last_valves.not_held.cause_text": _NOT_HELD,
    "diagnostics.control.valve_hold.not_held.at": _NOT_HELD,
    "diagnostics.control.valve_hold.not_held.cause": _NOT_HELD,
    "diagnostics.control.valve_hold.not_held.room": _NOT_HELD,
    "diagnostics.control.valve_hold.not_held.valve": _NOT_HELD,
    "diagnostics.analysis.breaks.bands": _NO_RECORDER,
    "diagnostics.analysis.week.by_outdoor": _NO_RECORDER,
}

# What each of the plugin's own stores is called, for the check that the first run wrote it.
STORES = ("", ".advice", ".control", ".held_valves", ".journal")


def shape(path: tuple[Any, ...]) -> str:
    """A way to a field with the positions in lists left out."""
    return ".".join(str(part) for part in path if not isinstance(part, int))


def values_of(answers: dict[str, dict[str, Any]]) -> dict[str, bool]:
    """Each place an answer has a field, by its shape: whether any of them holds a value."""
    found: dict[str, bool] = {}
    for tool, answer in answers.items():
        for path, value in leaves(answer):
            key = f"{tool}.{shape(path)}"
            found[key] = found.get(key, False) or value is not None
    return found


async def test_every_field_that_had_a_value_has_one_after_a_restart(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_storage: dict[str, Any]
) -> None:
    await rich_house(rig, monkeypatch, hidden=(QUARTZ, ONYX))
    assert rig.entry is not None
    before = await ask_everything(rig)
    await restart(rig, monkeypatch)
    for key in STORES:  # the first run wrote each of its own stores, the restart read them
        assert f"{DOMAIN}.{rig.entry.entry_id}{key}" in hass_storage, key
    await rig.advance(180)
    after = await ask_everything(rig)
    assert set(after) == set(before)
    had, has = values_of(before), values_of(after)
    lost = sorted(key for key, valued in had.items() if valued and not has.get(key, False))
    unexplained = [key for key in lost if key not in NOT_YET]
    assert not unexplained, "had a value before the restart, none after:\n" + "\n".join(unexplained)
    stale = [key for key in NOT_YET if key not in lost]
    assert not stale, "a reason listed that no longer holds:\n" + "\n".join(stale)


async def test_nothing_is_incomplete_and_nothing_failed_to_be_read_after_a_restart(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await rich_house(rig, monkeypatch, hidden=(QUARTZ, ONYX))
    await restart(rig, monkeypatch)
    await rig.advance(180)
    answers = await ask_everything(rig)
    for name, answer in answers.items():
        assert "incomplete" not in _keys(answer), name
    assert answers[DIAGNOSTICS]["read_failures"] == []


def _keys(node: Any) -> set[str]:
    """Every key anywhere in an answer."""
    found: set[str] = set()
    if isinstance(node, dict):
        for key, child in node.items():
            found.add(str(key))
            found |= _keys(child)
    elif isinstance(node, list):
        for child in node:
            found |= _keys(child)
    return found


@pytest.mark.parametrize("severity", list(ir.IssueSeverity))
async def test_a_repair_restored_from_the_store_is_told_with_its_severity(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, severity: ir.IssueSeverity
) -> None:
    """The fault this guard is made for, at the tool it broke: a persistent repair in each
    severity, read back by Home Assistant's own reader, is in the alarms tool's list."""
    await rich_house(rig, monkeypatch)
    assert rig.entry is not None
    ir.async_create_issue(
        rig.hass,
        DOMAIN,
        f"rooms_held_long_{rig.entry.entry_id}",
        is_fixable=False,
        is_persistent=True,
        severity=severity,
        translation_key="rooms_held_long",
    )
    before = (await ask_everything(rig))["alarms"]["repairs"]
    await restart(rig, monkeypatch)
    after = (await ask_everything(rig))["alarms"]["repairs"]
    assert after is not None
    told = {item["key"]: item for item in after}
    assert told["rooms_held_long"]["severity"] == severity.value
    assert told["rooms_held_long"] in before
    assert all(item["severity"] in {s.value for s in ir.IssueSeverity} for item in after)
    assert all(item["title"] for item in after)
