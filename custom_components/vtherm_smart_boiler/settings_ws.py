"""The plugin's settings in the VTherm Dashboard (``docs/en/development/plans/
plan-vd-vtherm-dashboard.md``, VD6), for an administrator only.

The options flow stays the only source of truth: nothing here knows a field, a check or a save
of its own. ``settings`` reads, for each item the options flow's menu offers, the form it opens —
its fields as Home Assistant serializes a form for its own screens, the values the form shows,
the options flow's texts in the user's language — at the level of detail asked, as the options
flow shows them once "General" is answered so; each read in a window of its own, closed at once,
so nothing is stored. ``settings/save`` drives one options flow with the page's answers: each
changed item opened from the menu in the menu's order, its forms answered with what the page
showed, then the flow's own "Save and finish", which stores the options and reloads the plugin
as it does from Home Assistant's screens. It stops — nothing saved, the window closed — at the
first form that needs the user: a refusal, fields the page has not shown, a confirmation. A
field the page showed that the user's own answer has hidden since is answered as the form shows
it, as Home Assistant's own form sends every field it shows; an answer no form shows any more is
not dropped unseen. A confirmation or a warning is answered only as the user answered that very
form, named by its token; never for them.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

import probatio as vol  # Home Assistant's schemas for WebSocket commands since 2026.10
from homeassistant import data_entry_flow
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    require_admin,
    websocket_command,
)
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData, UnknownFlow
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.translation import async_get_translations

from .config import SECTION_CODES
from .config_flow import (
    CIRCUIT_WARNINGS,
    NOW,
    SECTIONS,
    circuit_items,
    control_mode_off,
    left_since_setup,
    options_to_edit,
    problem_step,
    section_of,
    validate_problem,
)
from .const import DOMAIN, LEVEL, LEVEL_ADVANCED, LEVEL_SIMPLE

NOT_CONFIGURED = "not_configured"
MENU = "init"
SAVE = "save"
# The menu's "General" under its other label, where hidden advanced settings are active.
ALIASES = {"level_hidden": "level"}
# Forms that confirm: answered only as the user confirmed them (I7, open after R6 #3).
CONFIRMATIONS = ("confirm_blocking",)
# Forms that refuse the save, by the item they concern: shown, never answered (I11.1: control
# not switched on — the wish is answered in "Control mode").
REFUSALS = {"control_blocked": "mode"}
# Answers a form refuses once, as a warning: the same answer given again is saved — a circuit's
# need on underfloor zones (the user's decision of 2026-10-14), a floor given water of its own
# (W32), a floor's highest water above 55 °C (I22.18) and a slope too steep for a floor (the
# owner, 2026-12-30) —, the separate contact of a new relay (PB-45). One left out here could never
# be saved from the page.
RELAY_CONTACT = "relay_contact_confirm_again"
WARNINGS = (*CIRCUIT_WARNINGS, RELAY_CONTACT)
# How often one form may be answered within one item: a form shows itself again only with the
# fields an answer revealed (A2), a few times at most.
MAX_ROUNDS = 6

# What a stop asks of the page.
ERRORS = "errors"  # a form refused the answers: its errors where they belong
WARNING = "warning"  # a form warns once: confirmed by the user, the same answers go again
MORE = "more"  # a form or fields the page has not shown: shown, for the user to answer
CONFIRM = "confirm"  # a confirmation, with its own text: given by the user or nothing is saved
REFUSED = "refused"  # the save is refused (control not switched on): its text, nothing else
NOT_OFFERED = "not_offered"  # a changed item the menu does not offer any more
ABORTED = "aborted"  # the flow ended without saving: changed meanwhile (I19.7)
NOT_SAVED = "not_saved"  # back at the menu without a save: a confirmation not given


def _entry(hass: HomeAssistant) -> ConfigEntry | None:
    """The plugin's entry, whatever its state: there is at most one, and its settings are the
    place to fix a setup that failed."""
    entries = hass.config_entries.async_entries(DOMAIN)
    return entries[0] if entries else None


def _not_configured(connection: ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_error(msg["id"], NOT_CONFIGURED, "Smart Boiler is not set up")


def form_values(schema: Any) -> dict[str, Any]:
    """The values a form shows: each field's default, or, where it has none, its suggested value
    — what Home Assistant's own form fills in."""
    values: dict[str, Any] = {}
    for marker in getattr(schema, "schema", {}):
        value: Any = None
        default = getattr(marker, "default", None)
        if callable(default):
            value = default()
        if value is vol.UNDEFINED or value is None or repr(value) == "...":
            value = (getattr(marker, "description", None) or {}).get("suggested_value")
        if value is not None:
            values[str(marker)] = value
    return values


def serialized_fields(schema: Any) -> list[dict[str, Any]]:
    """A form's fields as Home Assistant serializes them for its own screens (its flow views):
    each field's name, whether it is required, its default and suggested value, and its
    selector."""
    if schema is None:
        return []
    found = vol.to_field_list(schema, custom_serializer=cv.custom_serializer)
    fields = [dict(item) for item in found] if isinstance(found, list) else []
    # Home Assistant 2026.11 adds each marker's visibility condition; 2026.10 has none.
    add = getattr(data_entry_flow, "add_visible_conditions_to_serialized_schema", None)
    if add is not None:
        add(schema, fields)
    return fields


def _plain(value: Any) -> Any:
    """A value as JSON carries it: what it cannot carry, as text."""
    return json.loads(json.dumps(value, default=str))


def _options_of(result: Mapping[str, Any]) -> list[str]:
    """A menu's items, as text."""
    return [str(option) for option in result.get("menu_options") or []]


def form_token(result: Mapping[str, Any]) -> str:
    """What names a form as the user saw it: its step, its fields, its errors and its texts'
    values — without the line of what the plugin sees now, which changes by itself."""
    placeholders = {
        str(key): str(value)
        for key, value in (result.get("description_placeholders") or {}).items()
        if key != NOW
    }
    shown = {
        "step": result.get("step_id"),
        "fields": sorted(
            str(marker) for marker in getattr(result.get("data_schema"), "schema", {})
        ),
        "errors": dict(result.get("errors") or {}),
        "placeholders": placeholders,
    }
    return hashlib.sha256(json.dumps(shown, sort_keys=True).encode()).hexdigest()[:16]


def warning_token(item: str, result: Mapping[str, Any], answers: Mapping[str, Any]) -> str:
    """What names a warning as the user keeps it: its form, whose it is — two circuits have the
    same one — and the answers it warns of, so that another value is warned of anew. A new
    relay's separate contact is a tick beside the relay it is about: there every answer counts."""
    errors = result.get("errors") or {}
    names = answers if RELAY_CONTACT in errors.values() else errors
    about = {name: _plain(answers.get(name)) for name in names}
    text = json.dumps([item, form_token(result), about], sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


@dataclass
class Texts:
    """The options flow's texts and its selectors' option labels, in one language."""

    options: Mapping[str, str]
    selectors: Mapping[str, str]

    def step(self, step: str, kind: str, name: str | None = None) -> str:
        key = f"component.{DOMAIN}.options.step.{step}.{kind}"
        return self.options.get(f"{key}.{name}" if name else key, "")

    def error(self, code: str) -> str:
        return self.options.get(f"component.{DOMAIN}.options.error.{code}", "")

    def abort(self, reason: str) -> str:
        return self.options.get(f"component.{DOMAIN}.options.abort.{reason}", "")

    def selector_options(self, keys: set[str]) -> dict[str, str]:
        """The option labels of the selectors named ``keys``, as Home Assistant's selectors ask
        for them: ``<translation key>.options.<value>``."""
        prefix = f"component.{DOMAIN}.selector."
        return {
            key[len(prefix) :]: text
            for key, text in self.selectors.items()
            if key.startswith(prefix) and key[len(prefix) :].split(".", 1)[0] in keys
        }


async def _texts(hass: HomeAssistant, language: str) -> Texts:
    options = await async_get_translations(hass, language, "options", [DOMAIN])
    selectors = await async_get_translations(hass, language, "selector", [DOMAIN])
    return Texts(options, selectors)


def _filled(text: str, placeholders: Mapping[str, Any]) -> str:
    """A text with its ``{name}`` placeholders put in, as Home Assistant's screens put them."""
    for name, value in placeholders.items():
        text = text.replace(f"{{{name}}}", str(value))
    return text


def _translation_keys(fields: list[dict[str, Any]]) -> set[str]:
    keys: set[str] = set()
    for item in fields:
        selector = item.get("selector")
        if isinstance(selector, Mapping):
            for config in selector.values():
                if isinstance(config, Mapping) and config.get("translation_key"):
                    keys.add(str(config["translation_key"]))
    return keys


def form_view(result: Mapping[str, Any], texts: Texts) -> dict[str, Any]:
    """A form as the page shows it: the options flow's step, its fields with their labels and
    help, the values it shows, its errors with their texts, and its token."""
    step = str(result["step_id"])
    placeholders = dict(result.get("description_placeholders") or {})
    schema = result.get("data_schema")
    fields = serialized_fields(schema)
    for item in fields:
        name = str(item.get("name"))
        item["label"] = _filled(texts.step(step, "data", name), placeholders) or name
        item["helper"] = _filled(texts.step(step, "data_description", name), placeholders)
    errors = {str(key): str(code) for key, code in (result.get("errors") or {}).items()}
    view: dict[str, Any] = _plain(
        {
            "step_id": step,
            "title": _filled(texts.step(step, "title"), placeholders),
            "description": _filled(texts.step(step, "description"), placeholders),
            "fields": fields,
            "values": form_values(schema),
            "errors": errors,
            "error_texts": {
                key: _filled(texts.error(code), placeholders) or code
                for key, code in errors.items()
            },
            "token": form_token(result),
        }
    )
    return view


def _field_names(result: Mapping[str, Any]) -> set[str]:
    return {str(marker) for marker in getattr(result.get("data_schema"), "schema", {})}


def _item(name: str) -> str:
    return ALIASES.get(name, name)


# --- reading -------------------------------------------------------------------------------


async def _async_open(hass: HomeAssistant, entry: ConfigEntry, level: str | None) -> Any:
    """A new settings window's menu — with "General" answered at ``level`` first, where it
    differs from the stored one, as the user would before opening the other items."""
    manager = hass.config_entries.options
    menu = await manager.async_init(entry.entry_id)
    stored = entry.options.get(LEVEL, LEVEL_SIMPLE)
    if level is None or level == stored or menu.get("type") is not FlowResultType.MENU:
        return menu
    # "General", first on every menu, under one of its two labels (``ALIASES``).
    general = next(option for option in _options_of(menu) if _item(option) == "level")
    form = await manager.async_configure(menu["flow_id"], {"next_step_id": general})
    answer = {**form_values(form.get("data_schema")), LEVEL: level, "restore_defaults": False}
    return await manager.async_configure(menu["flow_id"], answer)


def _close(hass: HomeAssistant, flow_id: str) -> None:
    with suppress(UnknownFlow):  # a save finishes the flow itself
        hass.config_entries.options.async_abort(flow_id)


async def _item_forms(
    hass: HomeAssistant, flow_id: str, result: Any, texts: Texts, items: set[str]
) -> list[dict[str, Any]]:
    """An item's forms as stored: its first, and those the flow leads to from it — the relay's own
    settings after the device control writes to —, each reached by the answers stored: only there
    can they be changed. A form that is a menu item of its own, a confirmation or an error ends
    them. Nothing is stored: the flow is closed after."""
    forms: list[dict[str, Any]] = []
    met: set[str] = set()
    while result.get("type") is FlowResultType.FORM and not result.get("errors"):
        step = str(result["step_id"])
        if step in met or step in CONFIRMATIONS or (forms and step in items):
            break
        met.add(step)
        view = form_view(result, texts)
        forms.append(view)
        names = {str(field.get("name")) for field in view["fields"]}
        try:
            result = await hass.config_entries.options.async_configure(
                flow_id, _given(form_values(result.get("data_schema")), names)
            )
        except InvalidData:  # a stored value outside its field's bounds: its own form tells
            break
    return forms


def _item_states(entry: ConfigEntry, items: list[str]) -> dict[str, str]:
    """Each item's state that the stored options tell: "missing" — left since the setup
    (I14.4), stored in another shape (PB-06), or where the settings' last check sends the user
    —, "off" — control's mode where control is off: monitoring only, or switched off —, else
    "ok"."""
    options, unreadable = options_to_edit(entry.options)
    sections = list(left_since_setup(options))
    sections += [section_of(problem_step(SECTION_CODES[key], key)) for key in unreadable]
    if (problem := validate_problem(options)) is not None:
        sections.append(section_of(problem_step(*problem)))
    missing = {
        circuit_items(options)[0] if section == "circuit" else section for section in sections
    }
    states = {item: "missing" if item in missing else "ok" for item in items}
    coordinator = getattr(entry, "runtime_data", None)
    unit = None if coordinator is None else getattr(coordinator, "control", None)
    switched_off = unit is not None and not unit.hand_back_only and unit.wish is False
    if states.get("mode") == "ok" and (control_mode_off(options) or switched_off):
        states["mode"] = "off"
    return states


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/settings",
        vol.Optional("language"): str,
        vol.Optional("level"): vol.In([LEVEL_SIMPLE, LEVEL_ADVANCED]),
    }
)
@require_admin
@async_response
async def ws_settings(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """The settings as the options flow shows them, item by item, each in a window of its own
    closed at once: nothing is stored."""
    entry = _entry(hass)
    if entry is None:
        _not_configured(connection, msg)
        return
    texts = await _texts(hass, msg.get("language") or hass.config.language)
    level = msg.get("level")
    menu = await _async_open(hass, entry, level)
    _close(hass, menu["flow_id"])
    if menu.get("type") is not FlowResultType.MENU:
        connection.send_error(msg["id"], "not_available", "the settings cannot be opened now")
        return
    offered = [option for option in _options_of(menu) if option != SAVE]
    labels = dict(menu.get("description_placeholders") or {})
    states = _item_states(entry, [_item(option) for option in offered])
    items: list[dict[str, Any]] = []
    keys: set[str] = set()
    for option in offered:
        opened = await _async_open(hass, entry, level)
        flow_id = opened["flow_id"]
        try:
            result = await hass.config_entries.options.async_configure(
                flow_id, {"next_step_id": option}
            )
            forms = await _item_forms(hass, flow_id, result, texts, {_item(o) for o in offered})
        finally:
            _close(hass, flow_id)
        for view in forms:
            keys |= _translation_keys(view["fields"])
        name = _item(option)
        missing = sum(
            1
            for form in forms
            for item in form["fields"]
            if item.get("required") and form["values"].get(item["name"]) in (None, "")
        )
        state = states.get(name, "ok")
        if missing:
            state = "missing"
        items.append(
            {
                "item": name,
                "label": _filled(texts.step(MENU, "menu_options", option), labels) or option,
                "state": state,
                "missing": missing,
                "forms": forms,
            }
        )
    connection.send_result(
        msg["id"],
        {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "running": entry.state is ConfigEntryState.LOADED,
            "level": level or entry.options.get(LEVEL, LEVEL_SIMPLE),
            "stored_level": entry.options.get(LEVEL, LEVEL_SIMPLE),
            "hidden_advanced": "level_hidden" in offered,
            "sections": [_item(section) for section in SECTIONS],
            "items": items,
            "selectors": texts.selector_options(keys),
        },
    )


# --- saving --------------------------------------------------------------------------------


@dataclass
class Stop:
    """Where a save stopped: what it asks of the page, the item the form belongs to, the form."""

    kind: str
    item: str | None = None
    form: dict[str, Any] | None = None
    text: str = ""
    also: list[Stop] = field(default_factory=list)  # the save's other warnings, kept with it

    def answer(self) -> dict[str, Any]:
        stop: dict[str, Any] = {"kind": self.kind, "item": self.item, "form": self.form}
        if self.text:
            stop["text"] = self.text
        if self.also:
            stop["also"] = [other.answer()["stop"] for other in self.also]
        return {"saved": False, "stop": stop}


def _given(answers: Mapping[str, Any], names: set[str]) -> dict[str, Any]:
    """The answers to send a form: those of its fields the page holds a value for — a field the
    page shows emptied is left out, as Home Assistant's own form leaves it out."""
    return {key: value for key, value in answers.items() if key in names and value is not None}


def _choices(item: Mapping[str, Any]) -> list[str] | None:
    """The choices of a serialized field that is a list of ticks — a select that takes several —,
    their values as text; ``None`` for any other field. An entity picker is no list of ticks."""
    selector = item.get("selector")
    select = selector.get("select") if isinstance(selector, Mapping) else None
    if not isinstance(select, Mapping) or select.get("multiple") is not True:
        return None
    options = select.get("options")
    if not isinstance(options, list | tuple):
        return None
    return [
        str(option["value"]) if isinstance(option, Mapping) and "value" in option else str(option)
        for option in options
    ]


def _with_fresh_choices(
    values: dict[str, Any],
    result: Mapping[str, Any],
    offered: Mapping[str, list[str]],
    *,
    drop_gone: bool = False,
) -> dict[str, Any]:
    """W67: the answers to a list of ticks, with each choice the page did not show given the tick
    the fresh form holds for it. ``offered``: the choices the page showed, by field. A room VT
    handed over between the form the page read and its save is in the fresh form and not in the
    page's answer; left out of it, it would be read as unticked — and, in a list of ticks that
    names the rooms that are exceptions, become one. A choice the page showed is answered as the
    page ticked it; an answer naming no choice of the fresh form stays for its selector to refuse,
    or goes (``drop_gone``) where the answers are to be shown: no tick box is left to clear it by.
    A field the page sent no choices for, or the form has no list of ticks at, is left as it is."""
    if not offered:
        return values
    held = form_values(result.get("data_schema"))
    fresh = {
        str(item.get("name")): choices
        for item in serialized_fields(result.get("data_schema"))
        if (choices := _choices(item)) is not None
    }
    found = dict(values)
    for name, shown in offered.items():
        answer, choices = values.get(name), fresh.get(name)
        if choices is None or not isinstance(answer, list | tuple):
            continue
        page = set(shown)
        ticked = held.get(name)
        ticks = {str(tick) for tick in ticked} if isinstance(ticked, list | tuple) else set()
        kept = {str(tick) for tick in answer if str(tick) in page or str(tick) not in choices}
        new = {choice for choice in choices if choice not in page and choice in ticks}
        wanted = kept | new
        gone = [] if drop_gone else sorted(wanted - set(choices))
        found[name] = [choice for choice in choices if choice in wanted] + gone
    return found


@dataclass
class _Drive:
    """One options flow driven with the page's answers (``sections``: by menu item, then by
    step) and the confirmations the user gave (``confirm``: by form token)."""

    hass: HomeAssistant
    texts: Texts
    sections: Mapping[str, Mapping[str, Mapping[str, Any]]]
    confirm: Mapping[str, Mapping[str, Any]]
    # The fields the page has shown for each form, by item then step: those an answer of the
    # user's has hidden since are answered as the form shows them, as Home Assistant's own form
    # sends a field it shows.
    seen: Mapping[str, Mapping[str, list[str]]] = field(default_factory=dict)
    # W67: the choices the page has offered in each list of ticks, by item, step and field. A
    # choice it did not show is answered as the fresh form holds it (``_with_fresh_choices``);
    # none sent: every answer as before.
    offered: Mapping[str, Mapping[str, Mapping[str, list[str]]]] = field(default_factory=dict)
    done: set[str] = field(default_factory=set)
    # The warnings the user has not kept yet: all of the save's are gathered, so that one
    # confirmation keeps them (the owner, 2026-12-26); with any, nothing is saved.
    warned: list[Stop] = field(default_factory=list)

    async def _configure(self, flow_id: str, data: dict[str, Any]) -> Any:
        return await self.hass.config_entries.options.async_configure(flow_id, data)

    def _view(
        self,
        result: Mapping[str, Any],
        answers: Mapping[str, Any] | None = None,
        offered: Mapping[str, list[str]] | None = None,
    ) -> dict[str, Any]:
        """A form's view; with the page's ``answers`` to it as its values, so the page keeps its
        draft as the user left it. In a list of ticks (``offered``: the choices the page showed)
        each choice the page did not show is ticked as the form holds it: the next save names it
        among those shown, so it would count as unticked by the user."""
        view = form_view(result, self.texts)
        if answers is not None:
            names = {str(item.get("name")) for item in view["fields"]}
            shown = _with_fresh_choices(
                _given(answers, names), result, offered or {}, drop_gone=True
            )
            view["values"] = {**view["values"], **_plain(shown)}
        return view

    def _answers(
        self, item: str, step: str
    ) -> tuple[Mapping[str, Any] | None, set[str], Mapping[str, list[str]]]:
        """The page's answers to the form ``step`` met within ``item``, the fields it has shown
        for it and the choices it offered in its lists of ticks: its own, or — a form the flow
        leads to that is a menu item of its own, the mode after the connection — that item's."""
        for owner in (item, step):
            answers = (self.sections.get(owner) or {}).get(step)
            if answers is not None:
                if owner != item:
                    self.done.add(step)
                return (
                    answers,
                    set((self.seen.get(owner) or {}).get(step) or ()),
                    (self.offered.get(owner) or {}).get(step) or {},
                )
        return None, set(), {}

    async def run(self, flow_id: str, result: Any) -> Stop | None:
        """``None`` once saved."""
        while result.get("type") is FlowResultType.MENU:
            offered = _options_of(result)
            pending = [
                o for o in offered if _item(o) in self.sections and _item(o) not in self.done
            ]
            if not pending:
                break
            option = pending[0]
            item = _item(option)
            self.done.add(item)
            result = await self._configure(flow_id, {"next_step_id": option})
            stop, result = await self._item(flow_id, item, result)
            if stop is not None:
                return stop
        if result.get("type") is not FlowResultType.MENU:
            return self._end(result, None)
        if left := [item for item in self.sections if item not in self.done]:
            return Stop(NOT_OFFERED, left[0])
        if self.warned:
            first, *others = self.warned
            first.also = others
            return first
        result = await self._configure(flow_id, {"next_step_id": SAVE})
        return await self._save(flow_id, result)

    async def _item(self, flow_id: str, item: str, result: Any) -> tuple[Stop | None, Any]:
        """An item's forms answered until the flow is back at the menu. Every answer goes to a
        field a form of the item shows: one no form shows any more — another item's change hid
        it — is not dropped unseen; the form is shown again as it is now."""
        last: dict[str, dict[str, Any]] = {}  # each step's answers last sent
        given: dict[str, Mapping[str, Any]] = {}  # each step's answers from the page
        shown: dict[str, Any] = {}  # each step's form last shown
        seen: dict[str, set[str]] = {}  # each step's fields shown
        shown_before: dict[str, set[str]] = {}  # each step's fields the page has shown
        offered: dict[str, Mapping[str, list[str]]] = {}  # each step's lists of ticks, offered
        rounds: dict[str, int] = {}
        while result.get("type") is FlowResultType.FORM:
            step = str(result["step_id"])
            names = _field_names(result)
            token = form_token(result)
            errors = dict(result.get("errors") or {})
            shown[step] = result
            seen[step] = seen.get(step, set()) | names
            answers = None if step in CONFIRMATIONS else given.get(step)
            if answers is None and step not in CONFIRMATIONS:
                answers, shown_before[step], offered[step] = self._answers(item, step)
            if answers is None:
                if token not in self.confirm:
                    kind = CONFIRM if step in CONFIRMATIONS else MORE
                    return Stop(kind, item, self._view(result)), result
                values = _given(self.confirm[token], names)
            elif step in last and errors:
                view = self._view(result, answers, offered.get(step))
                if not all(code in WARNINGS for code in errors.values()):
                    return Stop(ERRORS, item, view), result
                view["token"] = warning_token(item, result, last[step])
                if view["token"] not in self.confirm:
                    self.warned.append(Stop(WARNING, item, view))
                # Confirmed, or gone on with to find the save's other warnings, nothing saved:
                # the same answers again.
                values = last[step]
            elif (names - set(answers)) - shown_before.get(step, set()):
                return Stop(MORE, item, self._view(result, answers, offered.get(step))), result
            else:
                # A field the page showed and an answer has hidden since: as the form shows it.
                hidden = names - set(answers)
                shows = form_values(result.get("data_schema"))
                given[step] = answers
                values = _with_fresh_choices(
                    {
                        **{key: value for key, value in shows.items() if key in hidden},
                        **_given(answers, names),
                    },
                    result,
                    offered.get(step, {}),
                )
            rounds[step] = rounds.get(step, 0) + 1
            if rounds[step] > MAX_ROUNDS:
                return Stop(MORE, item, self._view(result, answers, offered.get(step))), result
            last[step] = values
            try:
                result = await self._configure(flow_id, values)
            except InvalidData as err:  # outside a field's bounds, as Home Assistant's own form
                view = self._view(result, answers, offered.get(step))
                where = str(err.path[0]) if err.path else "base"
                view["errors"] = {where: "invalid_value"}
                view["error_texts"] = {where: str(err.error_message or err)}
                return Stop(ERRORS, item, view), result
        for step, answers in given.items():
            if set(answers) - seen[step]:
                return Stop(MORE, item, self._view(shown[step], answers, offered.get(step))), result
        return None, result

    async def _save(self, flow_id: str, result: Any) -> Stop | None:
        """The flow's own "Save and finish", with the confirmations the user gave."""
        for _ in range(len(CONFIRMATIONS) + 2):
            if result.get("type") is not FlowResultType.FORM:
                break
            step = str(result["step_id"])
            token = form_token(result)
            if step in REFUSALS:
                return Stop(REFUSED, REFUSALS[step], self._view(result))
            if step in CONFIRMATIONS and token in self.confirm:
                values = _given(self.confirm[token], _field_names(result))
                result = await self._configure(flow_id, values)
                continue
            if step in CONFIRMATIONS:
                return Stop(CONFIRM, None, self._view(result))
            # A step the save sends the user back to, with what it found (I7).
            kind = ERRORS if result.get("errors") else MORE
            return Stop(kind, self._step_item(step), self._view(result))
        return self._end(result, None)

    def _step_item(self, step: str) -> str:
        section = section_of(step)
        return "circuit_1" if section == "circuit" else _item(section)

    def _end(self, result: Any, item: str | None) -> Stop | None:
        kind = result.get("type")
        if kind is FlowResultType.CREATE_ENTRY:
            return None
        if kind is FlowResultType.ABORT:
            reason = str(result.get("reason"))
            return Stop(ABORTED, item, None, self.texts.abort(reason) or reason)
        if kind is FlowResultType.FORM:
            return Stop(MORE, item, self._view(result))
        return Stop(NOT_SAVED, item)


_ANSWERS = vol.Schema({str: {str: {str: object}}})


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/settings/save",
        vol.Required("sections"): dict,
        vol.Optional("confirm"): dict,
        vol.Optional("seen"): dict,
        vol.Optional("offered"): dict,
        vol.Optional("language"): str,
    }
)
@require_admin
@async_response
async def ws_settings_save(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """The page's changes saved through the options flow — its forms, its checks, its
    confirmations and its own save with its one reload; or where it stopped, nothing saved."""
    entry = _entry(hass)
    if entry is None:
        _not_configured(connection, msg)
        return
    try:
        sections = _ANSWERS(msg["sections"])
        confirm = vol.Schema({str: {str: object}})(msg.get("confirm") or {})
        seen = vol.Schema({str: {str: [str]}})(msg.get("seen") or {})
        offered = vol.Schema({str: {str: {str: [str]}}})(msg.get("offered") or {})
    except vol.Invalid as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    texts = await _texts(hass, msg.get("language") or hass.config.language)
    manager = hass.config_entries.options
    menu = await manager.async_init(entry.entry_id)
    flow_id = menu["flow_id"]
    try:
        drive = _Drive(hass, texts, sections, confirm, seen, offered)
        stop = await drive.run(str(flow_id), menu)
    finally:
        _close(hass, flow_id)
    connection.send_result(msg["id"], {"saved": True} if stop is None else stop.answer())


HANDLERS = (ws_settings, ws_settings_save)
