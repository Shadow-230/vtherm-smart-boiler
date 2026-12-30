"""J4: the plugin's options saved through Home Assistant's REST API as a user saves them (I7,
I8): the menu's items opened one after another, each form answered with what it shows and the
changes it asks for, back to the menu, then "Save and finish".

The changes are one flat set of field names: each goes to whichever form asks it, so a field
that moved between forms (I8: the read-backs to the boiler signals, the gateway's questions to
the boiler interface, the comfort correction to the curve, VT's activation delay to the
behaviour; I15.4: the signals and the boiler's facts to the boiler's panels, the "off" setpoint
to the control mode) needs no other change here than the items walked. A ``None`` value empties
the field. Pure: the caller passes its ``rest`` — the runner's client, or a test's.

I14.12: the curve's slope and shift, the ramp and the decision interval are in no settings form
any more — the Boiler page saves them, through the plugin's own command (``save_page``). Given
the caller's WebSocket command (``page``), ``save_options`` saves those changes there first, then
the forms'.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable, Mapping
from typing import Any

Rest = Callable[[str, str, dict[str, Any] | None], Awaitable[tuple[int, dict[str, Any]]]]
# A WebSocket command answered with its result; a refused one raises ``RuntimeError`` with the
# error's code in its text (the runner's ``HA.ws_cmd``, or a test's).
WsCmd = Callable[[dict[str, Any]], Awaitable[Any]]

FLOW = "/api/config/config_entries/options/flow"
# I14.12: what the Boiler page saves (the plugin's ``config_flow.PAGE_KEYS``), and how long a
# save waits for the entry to run again after a reload: 30 tries, 2 s apart.
PAGE_KEYS = ("slope", "shift", "ramp_k_per_min", "decision_interval_min")
PAGE_COMMAND = "vtherm_smart_boiler"
PAGE_TRIES = 30
PAGE_WAIT_S = 2.0
# The forms that only ask to confirm, and their answer.
CONFIRMATIONS = {
    "confirm_blocking": {"save_anyway": True},
}
# The warnings a form gives once and saves the same answers after, as a person confirms them: a
# floor that keeps a steep curve, on the way back to the base (base.py) or in a scenario's own
# restore. The form's other warnings and refusals still stop a save: they are a scenario's point.
WARNINGS_CONFIRMED = frozenset({"floor_slope_kept"})
# A form shown more often than this in one item is going round in circles.
MAX_SHOWINGS = 4


class OptionsNotSaved(RuntimeError):
    """The options were not saved: a form refused its answer, or the flow went elsewhere."""

    def __init__(self, message: str, result: dict[str, Any]) -> None:
        super().__init__(message)
        self.result = result


def shown(form: Mapping[str, Any]) -> dict[str, Any]:
    """What a form shows: each field's suggested value, else its default; empty fields left
    out, as a user leaves them."""
    values: dict[str, Any] = {}
    for field in form.get("data_schema") or []:
        value = (field.get("description") or {}).get("suggested_value", field.get("default"))
        if value is not None:
            values[field["name"]] = value
    return values


def fields(form: Mapping[str, Any]) -> set[str]:
    return {field["name"] for field in form.get("data_schema") or []}


# I11.1: the window "Control not switched on" after "Save and finish" with "Control on" ticked.
CONTROL_BLOCKED = "control_blocked"


async def save_options(
    rest: Rest,
    entry_id: str,
    changes: Mapping[str, Any],
    items: Iterable[str],
    *,
    required: Iterable[str] = (),
    strict: bool = True,
    note: Callable[[str], None] | None = None,
    page: WsCmd | None = None,
) -> dict[str, Any]:
    """Open the options, answer ``items`` in order — an item not on the menu is passed by —
    with ``changes``, and save. Every key of ``required`` must be asked by a form on the way,
    or nothing is saved. Returns the flow's last answer, and under ``"seen"`` what each form
    showed before it was answered (a scenario puts back what it changed from it).

    ``page`` (I14.12): the changes the Boiler page saves (``PAGE_KEYS``) go there first
    (``save_page``) — a required one the page does not offer saves nothing; without ``page``
    no form asks them.

    ``strict``: a refusal raises ``OptionsNotSaved``; otherwise the refusing answer is returned
    — its ``errors`` — for a scenario whose point is the refusal. Either way the flow is closed
    and nothing is saved, but a page save made before a form refused."""
    required = set(required)
    if page is not None and (on_page := {k: changes[k] for k in PAGE_KEYS if k in changes}):
        done = await save_page(page, on_page, required=required, strict=strict, note=note)
        if done.get("errors"):
            return done
        required -= set(on_page)
        changes = {k: v for k, v in changes.items() if k not in on_page}
    _status, d = await rest("POST", FLOW, {"handler": entry_id, "show_advanced_options": True})
    path = f"{FLOW}/{d['flow_id']}"
    asked: set[str] = set()
    seen: dict[str, dict[str, Any]] = {}

    async def refused(message: str, result: dict[str, Any]) -> dict[str, Any]:
        await rest("DELETE", path, None)
        if strict:
            raise OptionsNotSaved(message, result)
        if note is not None:
            note(f"options not saved: {message}")
        return result if result.get("errors") else {**result, "errors": {"base": message}}

    async def answer_forms(d: dict[str, Any]) -> dict[str, Any]:
        showings: dict[str, int] = {}
        while d.get("type") == "form":
            step = str(d["step_id"])
            if errors := d.get("errors"):
                if not set(errors.values()) <= WARNINGS_CONFIRMED:
                    return d
                if note is not None:
                    note(f"options: warned and confirmed {errors}")
            if step == CONTROL_BLOCKED:
                # I11.1: control not switched on — a blocker that needs the user; its text and
                # count in the form's placeholders. A refusal: nothing is saved.
                return {**d, "errors": {"control_on": CONTROL_BLOCKED}}
            showings[step] = showings.get(step, 0) + 1
            if showings[step] > MAX_SHOWINGS:
                return {**d, "errors": {"base": f"{step} shown again and again"}}
            if step in CONFIRMATIONS:
                if note is not None:
                    placeholders = d.get("description_placeholders") or {}
                    note(f"options: '{step}' confirmed {placeholders}".rstrip(" {}"))
                body = dict(CONFIRMATIONS[step])
            else:
                seen.setdefault(step, shown(d))
                body = shown(d)
                for key in fields(d) & set(changes):
                    asked.add(key)
                    value = changes[key]
                    if value is None:
                        body.pop(key, None)
                    else:
                        body[key] = value
            _status, d = await rest("POST", path, body)
        return d

    for item in items:
        if d.get("type") != "menu":
            return await refused(f"not at the menu before {item}: {str(d)[:200]}", d)
        if item not in d.get("menu_options", []):
            continue
        _status, d = await rest("POST", path, {"next_step_id": item})
        d = await answer_forms(d)
        if d.get("errors"):
            return await refused(f"{item}: {d['errors']}", d)
    missing = sorted(set(required) - asked)
    if missing:
        return await refused(f"no form asked {missing}", {"type": "not_asked", "missing": missing})
    if d.get("type") != "menu":
        return await refused(f"not at the menu before saving: {str(d)[:200]}", d)
    _status, d = await rest("POST", path, {"next_step_id": "save"})
    d = await answer_forms(d)
    if d.get("errors") or d.get("type") != "create_entry":
        return await refused(f"save: {d.get('errors') or str(d)[:200]}", d)
    return {**d, "seen": seen}


async def options_shown(rest: Rest, entry_id: str, item: str) -> dict[str, Any] | None:
    """What the options' ``item`` shows in its first form, as a user sees it before changing
    anything (``shown``): the options opened, the item's form read, the flow closed — nothing
    saved. ``None`` where the menu offers no such item or it opens no form. The stored options
    as the plugin reads them, its real entity IDs too: the diagnostics redact them (L28)."""
    _status, d = await rest("POST", FLOW, {"handler": entry_id, "show_advanced_options": True})
    path = f"{FLOW}/{d['flow_id']}"
    try:
        if d.get("type") != "menu" or item not in (d.get("menu_options") or []):
            return None
        _status, d = await rest("POST", path, {"next_step_id": item})
        return shown(d) if d.get("type") == "form" else None
    finally:
        await rest("DELETE", path, None)


async def options_texts(rest: Rest, entry_id: str, item: str) -> dict[str, Any] | None:
    """The texts the options' ``item`` puts into its first form's description (its
    ``description_placeholders``), read as ``options_shown`` reads the form: the flow closed,
    nothing saved. ``None`` where the menu offers no such item or it opens no form (L66)."""
    _status, d = await rest("POST", FLOW, {"handler": entry_id, "show_advanced_options": True})
    path = f"{FLOW}/{d['flow_id']}"
    try:
        if d.get("type") != "menu" or item not in (d.get("menu_options") or []):
            return None
        _status, d = await rest("POST", path, {"next_step_id": item})
        return dict(d.get("description_placeholders") or {}) if d.get("type") == "form" else None
    finally:
        await rest("DELETE", path, None)


async def page_view(page: WsCmd) -> dict[str, Any]:
    """The installation as the Boiler page reads it, once the entry runs: while a save reloads
    it the plugin answers ``not_running``, and the read is tried again (``PAGE_TRIES``)."""
    for attempt in range(PAGE_TRIES):
        try:
            view: dict[str, Any] = await page({"type": f"{PAGE_COMMAND}/installation"})
            return view
        except RuntimeError as err:
            if "not_running" not in str(err) or attempt == PAGE_TRIES - 1:
                raise
            await asyncio.sleep(PAGE_WAIT_S)
    raise AssertionError("unreachable")  # pragma: no cover


async def save_page(
    page: WsCmd,
    changes: Mapping[str, Any],
    *,
    required: Iterable[str] = (),
    strict: bool = True,
    note: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """I14.12: the Boiler page's numbers saved as an administrator saves them on the page — the
    plugin's own command, which drives the settings' form for the page. Only what differs from
    what the page shows is sent — the default curve included, which a save stored; nothing
    differs, nothing is saved (``"unchanged"``). A ``None`` value is left as it is: the page
    empties nothing. A required change the page does not offer now — the ramp at the simple
    level, a relay — or one the settings refuse is a refusal, raised where ``strict``."""
    view = await page_view(page)
    curve = view.get("curve") or {}
    offered = set(curve.get("page") or {})
    asked = {key for key, value in changes.items() if value is not None}

    def refused(message: str, result: dict[str, Any]) -> dict[str, Any]:
        if strict:
            raise OptionsNotSaved(message, result)
        if note is not None:
            note(f"page not saved: {message}")
        return result if result.get("errors") else {**result, "errors": {"base": message}}

    missing = sorted((asked & set(required)) - offered)
    if missing:
        return refused(f"the page offers no {missing}", {"type": "not_asked", "missing": missing})
    wanted = {
        key: changes[key] for key in sorted(asked & offered) if curve.get(key) != changes[key]
    }
    if not wanted:
        return {"type": "unchanged"}
    answer = await page({"type": f"{PAGE_COMMAND}/curve/save", **wanted})
    if not answer.get("saved"):
        return refused(f"page: {answer.get('errors')}", {**answer, "type": "page"})
    if note is not None:
        note(f"page saved {wanted}")
    return {"type": "saved", "saved": wanted}


# VT's cycle in minutes, asked in its options' "main" form (VT 10.5.1 and 10.6.5,
# ``config_schema.py`` ``STEP_MAIN_DATA_SCHEMA``); its central configuration's asks none.
VT_CYCLE = "cycle_min"


async def set_vt_cycle(rest: Rest, entry_id: str, minutes: int) -> bool:
    """A VT thermostat's cycle set to ``minutes`` through VT's own options flow, as a user changes
    it (K4, #150: the starts criterion's runs with VT's default 5 min and with 15 min): the
    menu's "main" form answered with what it shows but the cycle — and a form VT shows after it
    (``spec_main`` for a thermostat without VT's central configuration) with what it shows —
    then "finalize". ``False``, the flow closed and nothing saved, for an entry whose "main"
    form asks no cycle. Raises ``OptionsNotSaved`` where VT refuses an answer or does not
    save."""
    return await set_vt_fields(rest, entry_id, "main", {VT_CYCLE: minutes})


async def set_vt_fields(rest: Rest, entry_id: str, step: str, changes: dict[str, Any]) -> bool:
    """A VT entry's ``changes`` saved through VT's own options flow, as a user makes them
    (I12.27: VT's activation delay in its central configuration's "central_boiler" form, "Used by
    central boiler" in a thermostat's "main" form; I12.31: a thermostat's own safety delay, asked
    in the "advanced" form VT shows again once its central settings are unticked): the menu's
    ``step`` answered with what it shows but the changes it asks, each form VT shows after it
    likewise, then "finalize". ``False``, the flow closed and nothing saved, where the menu offers
    no such step, its form asks none of the changes, or a change is asked by no form. Raises
    ``OptionsNotSaved`` where VT refuses an answer or does not save."""
    _status, d = await rest("POST", FLOW, {"handler": entry_id, "show_advanced_options": True})
    path = f"{FLOW}/{d['flow_id']}"
    if d.get("type") == "menu":
        if step not in (d.get("menu_options") or []):
            await rest("DELETE", path, None)
            return False
        _status, d = await rest("POST", path, {"next_step_id": step})
    if d.get("type") != "form" or d.get("step_id") != step or not set(changes) & fields(d):
        await rest("DELETE", path, None)
        return False
    asked: set[str] = set()
    showings = 0
    while d.get("type") == "form" and not d.get("errors") and showings <= MAX_SHOWINGS:
        showings += 1
        here = {key: value for key, value in changes.items() if key in fields(d)}
        asked |= here.keys()
        _status, d = await rest("POST", path, shown(d) | here)
    if d.get("type") == "form":
        await rest("DELETE", path, None)
        raise OptionsNotSaved(
            f"VT refused {sorted(changes)}: {d.get('errors') or d.get('step_id')}", d
        )
    if asked != set(changes):
        await rest("DELETE", path, None)
        return False
    if d.get("type") == "menu":
        _status, d = await rest("POST", path, {"next_step_id": "finalize"})
    if d.get("type") != "create_entry":
        await rest("DELETE", path, None)
        raise OptionsNotSaved(f"VT did not save {sorted(changes)}: {d.get('type')}", d)
    return True
