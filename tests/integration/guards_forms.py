"""W68: the settings' forms walked, for the guard that each value a form starts from is the default
the settings tool tells (``test_guards_form_defaults.py``).

A form is reached as a user reaches it: the options flow's menu, one item at a time; where an item
opens a chain of forms, each answered with what it shows to reach the next. A form shows some
fields only once another is answered (the limit's numbers once it is switched on), so each choice
of each tick and list is tried too, one after the other, and what it reveals is read as the form
then shows it. Nothing is saved: each walk ends by aborting the flow.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import voluptuous as vol
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import selector

from . import control_chain
from .guard_support import abort_open
from .test_control import Rig

# The menu's items that are no form to read: each is an act (saving, restoring, removing).
ACTS = {"save", "restore_defaults", "remove_circuit", "finish", "back"}
# How deep a choice may reveal another (a tick that shows a number that shows a tick): one, as
# the fields a choice reveals are each its own.
DEPTH = 1
# A list with more options than this is a list of the house's rooms or areas, not a choice.
FEW = 8


@dataclass
class Shown:
    """One form as a flow showed it: where it was reached (the menu items followed), the value each
    of its fields starts from (``form_values``: its default, else what it suggests), and — for a
    form shown again after an answer — what the answer was (``revealed_by``) and the fields it
    added (``new``)."""

    path: tuple[str, ...]
    step: str
    values: dict[str, Any]
    fields: list[str]
    revealed_by: tuple[tuple[str, Any], ...] = ()
    new: tuple[str, ...] = ()


@dataclass
class Walk:
    forms: list[Shown] = field(default_factory=list)
    stopped: list[tuple[tuple[str, ...], str]] = field(default_factory=list)  # a chain that broke

    def starts(self) -> list[tuple[Shown, str, Any]]:
        """Every field some form starts with a value for: the form it was seen on, the field, and
        that value — a field of a form shown again, only where the answer added it."""
        found = []
        for form in self.forms:
            for name in form.new if form.revealed_by else form.fields:
                found.append((form, name, form.values.get(name)))
        return found


def _choices(result: dict[str, Any], name: str, now: Any) -> list[Any]:
    """The other answers a field takes that a form may answer by showing more: a tick's other
    value, a list's other options."""
    for marker, rule in result["data_schema"].schema.items():
        if str(marker) != name:
            continue
        if isinstance(rule, selector.BooleanSelector) or rule is bool:
            return [not now] if isinstance(now, bool) else [True, False]
        if isinstance(rule, selector.SelectSelector) and not rule.config.get("multiple"):
            options = rule.config["options"]
            found = [o["value"] if isinstance(o, dict) else o for o in options]
            if len(found) > FEW:  # a long list of rooms or areas, not a choice of the form's own
                return []
            return [value for value in found if value != now]
    return []


def _new_shown(
    path: tuple[str, ...], result: dict[str, Any], before: set[str], by: tuple[tuple[str, Any], ...]
) -> Shown | None:
    names = [str(marker) for marker in result["data_schema"].schema]
    added = tuple(name for name in names if name not in before)
    if not added:
        return None
    return Shown(path, result["step_id"], control_chain.form_values(result), names, by, added)


async def _reach(rig: Rig, path: tuple[str, ...]) -> dict[str, Any]:
    """The flow opened and led along ``path``; its last answer."""
    assert rig.entry is not None
    manager = rig.hass.config_entries.options
    result = await manager.async_init(rig.entry.entry_id)
    for item in path:
        result = await manager.async_configure(result["flow_id"], {"next_step_id": item})
    return dict(result)


async def _answer(rig: Rig, result: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    """A form answered; the flow's next answer, or a refusal as ``errors``."""
    manager = rig.hass.config_entries.options
    try:
        return dict(await manager.async_configure(result["flow_id"], values))
    except InvalidData as err:
        return {
            "type": FlowResultType.FORM,
            "step_id": result["step_id"],
            "errors": {str(key): "invalid" for key in (err.schema_errors or {"form": 1})},
            "data_schema": vol.Schema({}),
            "flow_id": result["flow_id"],
        }


async def walk_forms(rig: Rig) -> Walk:
    """Every form of every item of the options menu the house offers, with its start values, and
    what each choice of a tick or a list reveals."""
    walk = Walk()

    async def reveal(
        path: tuple[str, ...], step: str, given: dict[str, Any], by: tuple[tuple[str, Any], ...]
    ) -> None:
        """Each other choice of each tick and list of the form at ``step`` reached by ``path``,
        answered on top of ``given``; a form shown again with more fields is read, and gone through
        the same way ``DEPTH`` deep."""
        result = await _reach(rig, path)
        try:
            while result["type"] is FlowResultType.FORM and result["step_id"] != step:
                result = await _answer(rig, result, control_chain.form_values(result))
            if result["type"] is not FlowResultType.FORM or result.get("errors"):
                return
            base = {**control_chain.form_values(result), **given}
            names = {str(marker) for marker in result["data_schema"].schema}
            asked = [
                (name, choice)
                for name in names
                for choice in _choices(result, name, base.get(name))
                if name not in dict(by)
            ]
        finally:
            abort_open(rig)
        for name, choice in asked:
            now = (*by, (name, choice))
            result = await _reach(rig, path)
            try:
                while result["type"] is FlowResultType.FORM and result["step_id"] != step:
                    result = await _answer(rig, result, control_chain.form_values(result))
                sent = {**control_chain.form_values(result), **given, name: choice}
                again = await _answer(rig, result, sent)
                shown = (
                    _new_shown(path, again, names, now)
                    if again["type"] is FlowResultType.FORM
                    and again["step_id"] == step
                    and not again.get("errors")
                    else None
                )
            finally:
                abort_open(rig)
            if shown is not None:
                walk.forms.append(shown)
                if len(now) < DEPTH:
                    await reveal(path, step, sent, now)

    async def visit(path: tuple[str, ...]) -> None:
        result = await _reach(rig, path)
        try:
            if result["type"] is FlowResultType.MENU:
                options = [str(option) for option in result["menu_options"]]
                abort_open(rig)
                for option in options:
                    if option not in ACTS and len(path) < 3:
                        await visit((*path, option))
                return
            seen: list[str] = []
            while result["type"] is FlowResultType.FORM and result["step_id"] not in seen:
                values = control_chain.form_values(result)
                names = [str(marker) for marker in result["data_schema"].schema]
                seen.append(result["step_id"])
                walk.forms.append(Shown(path, result["step_id"], values, names))
                result = await _answer(rig, result, values)
                if result.get("errors"):
                    walk.stopped.append((path, f"{seen[-1]}: {result['errors']}"))
                    break
        finally:
            abort_open(rig)
        for step in seen:
            await reveal(path, step, {}, ())

    await visit(())
    return walk
