"""The boiler's data for AI assistants (``docs/en/development/plans/plan-mcp.md``, M1, M2).

Home Assistant's LLM tools platform: Home Assistant gathers ``async_get_tools`` from every loaded
integration whenever it puts a set of AI tools together — for its MCP server and for a voice
assistant that uses a language model. The plugin adds seven tools to "Assist" (the owner's
decision 1), and only while at least one of its own entities is exposed to the assistant asking,
as Home Assistant decides exposure for Assist; the rooms' tool tells only the rooms whose VT
thermostat is exposed. The plugin needs no MCP code: Home Assistant serves the tools.

Every tool only reads (decision 3): nothing changes control, a setting or hot water. Each answers
from what the plugin already computes for its page and its entities (``websocket_api``,
``sensor``), from the entry running now; its codes come with their texts in Home Assistant's
language — the entities' texts and the page's —, its temperatures in Home Assistant's unit. While
the plugin does not run, a tool answers a clear error; with wrong arguments, an error naming them;
a tool that fails answers an error and logs it — never an exception. A Home Assistant without the
LLM tools platform, its read-only annotations or its exposure check gets no tools, never an error.
What a tool returns goes to the AI provider the user chose (decision 4, the user guide).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm as ha_llm
from homeassistant.util import dt as dt_util

from .binary_sensor import ALARM_LIMIT_UNITS
from .const import DOMAIN
from .core.installation import DhwType
from .core.signals import Signal
from .entity import code_text, feature_configured, in_system_units
from .panel import page_texts
from .sensor import (
    BOILER_SENSORS,
    CURVE_WATER_UNITS,
    burner_metrics,
    curve_drives,
    curve_water_attributes,
    curve_water_now,
    verdict_attributes,
)
from .units import shown_unit, system_unit, to_shown
from .websocket_api import (
    NOT_RUNNING,
    PRESSURE_ALARMS,
    alarms_view,
    hot_water_view,
    journal_view,
    running_coordinator,
    thermostat_view,
)

if TYPE_CHECKING:
    from homeassistant.components.llm import LLMTools

    from .coordinator import MonitorData, SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

PROMPT = (
    "Smart Boiler for Versatile Thermostat watches the home's boiler for Versatile Thermostat "
    "and, where the user switched its control on, sets the boiler's water temperature. Its "
    f"tools ({DOMAIN}__…) tell the boiler's state, its alarms, what the plugin noted and why, "
    "the burner's starts, the heating curve, the rooms as the boiler sees them and hot water. "
    "They only read: none of them changes the boiler, a setting or hot water. Temperatures are "
    "in the unit each answer names."
)
INVALID_ARGUMENTS = "invalid_arguments"
FAILED = "failed"
NOT_RUNNING_MESSAGE = (
    "Smart Boiler is not running: it is not set up, or its setup failed. Check it under "
    "Settings → Devices & services."
)
FAILED_MESSAGE = (
    "The tool could not read Smart Boiler's data; the error is in Home Assistant's log."
)
JOURNAL_HOURS = 24.0  # the journal's window by default ...
JOURNAL_HOURS_MAX = 168.0  # ... and at most: seven days of the fourteen it keeps
JOURNAL_LIMIT = 50  # the entries told by default ...
JOURNAL_LIMIT_MAX = 200  # ... and at most
BURNER_WINDOW_H = 24  # the burner's figures: the last analysis's last 24 h


def _llm_tools() -> Any:
    """Home Assistant's ``LLMTools``; ``None`` where it has no LLM tools platform."""
    try:
        from homeassistant.components.llm import LLMTools
    except ImportError:
        return None
    return LLMTools


def _should_expose() -> Callable[[HomeAssistant, str, str], bool] | None:
    """Home Assistant's own exposure check for an assistant; ``None`` where it has none."""
    try:
        from homeassistant.components.homeassistant.exposed_entities import (
            async_should_expose,
        )
    except ImportError:
        return None
    return async_should_expose


# Looked up as Home Assistant imports the platform, outside the event loop.
_LLM_TOOLS = _llm_tools()
_SHOULD_EXPOSE = _should_expose()


def _exposed(hass: HomeAssistant, assistant: str, entity_id: str) -> bool:
    """Whether the entity is exposed to the assistant, as Home Assistant decides it for Assist;
    never where Home Assistant cannot tell."""
    should_expose = _SHOULD_EXPOSE
    if should_expose is None:
        return False
    try:
        return should_expose(hass, assistant, entity_id) is True
    except KeyError:  # Home Assistant's exposed entities are not set up
        return False


def _own_entity_exposed(hass: HomeAssistant, assistant: str) -> bool:
    """Whether one of the plugin's own entities — enabled, of its entry — is exposed to the
    assistant: the user's switch for the tools, in Home Assistant's own "Expose" screen."""
    registry = er.async_get(hass)
    return any(
        _exposed(hass, assistant, found.entity_id)
        for entry in hass.config_entries.async_entries(DOMAIN)
        for found in er.async_entries_for_config_entry(registry, entry.entry_id)
        if found.disabled_by is None
    )


@callback
def async_get_tools(
    hass: HomeAssistant, llm_context: ha_llm.LLMContext, api_id: str
) -> LLMTools | None:
    """The seven tools and the prompt for Assist, while one of the plugin's entities is exposed
    to the assistant asking; nothing for another set, or where Home Assistant lacks a piece."""
    tools_class = _LLM_TOOLS
    if tools_class is None or not all(
        hasattr(ha_llm, piece) for piece in ("ToolAnnotations", "ToolResult")
    ):
        return None
    assistant = llm_context.assistant
    if api_id != ha_llm.LLM_API_ASSIST or not isinstance(assistant, str) or not assistant:
        return None
    if not _own_entity_exposed(hass, assistant):
        return None
    read_only = ha_llm.ToolAnnotations(
        read_only=True, destructive=False, idempotent=True, open_world=False
    )
    found: LLMTools = tools_class(tools=[tool(read_only) for tool in TOOLS], prompt=PROMPT)
    return found


# --- what every tool shares ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Ask:
    """One call: the running entry, the page's texts and Home Assistant's unit, the assistant."""

    hass: HomeAssistant
    coordinator: SmartBoilerCoordinator
    page: Mapping[str, str]
    system: str
    assistant: str

    def temperature(self, value: float | None, digits: int = 1) -> float | None:
        """A temperature in °C in Home Assistant's unit."""
        return None if value is None else round(to_shown(value, "°C", self.system), digits)

    def difference(self, value: float | None, digits: int = 2) -> float | None:
        """A difference in kelvin in Home Assistant's degrees."""
        return None if value is None else round(to_shown(value, "K", self.system), digits)

    def text(self, platform: str, key: str, attribute: str, code: str | None) -> str | None:
        """An entity attribute's code in Home Assistant's language (P-39)."""
        if code is None:
            return None
        return code_text(self.coordinator, platform, key, attribute, code)

    def state_text(self, platform: str, key: str, state: str | None) -> str | None:
        """An entity state's code in Home Assistant's language; the code where none exists."""
        if state is None:
            return None
        path = f"component.{DOMAIN}.entity.{platform}.{key}.state.{state}"
        return self.coordinator.texts.get(path, state)

    def name(self, platform: str, key: str) -> str:
        """An entity's name in Home Assistant's language; its key where none exists."""
        return self.coordinator.texts.get(f"component.{DOMAIN}.entity.{platform}.{key}.name", key)

    def page_text(self, key: str, default: str | None = None) -> str | None:
        """One of the page's texts in Home Assistant's language."""
        return self.page.get(key, default)

    @property
    def data(self) -> MonitorData | None:
        """What the monitor saw at its last look; none before its first."""
        return self.coordinator.data

    def fresh_number(self, signal: Signal) -> float | None:
        """A boiler signal's value as the plugin reads it now; unknown where it is not fresh."""
        data = self.data
        if data is None:
            return None
        return data.snapshot.number(signal, self.coordinator.max_age(signal))

    def fresh_flag(self, signal: Signal) -> bool | None:
        """A boiler signal's on or off as the plugin reads it now; unknown where not fresh."""
        data = self.data
        if data is None:
            return None
        return data.snapshot.flag(signal, self.coordinator.max_age(signal))


def _time(at: float | None) -> str | None:
    """A Unix time as ISO 8601 in Home Assistant's time zone."""
    if at is None:
        return None
    return dt_util.as_local(dt_util.utc_from_timestamp(at)).isoformat(timespec="seconds")


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def _monitor(ask: Ask, key: str) -> tuple[Any, dict[str, Any]]:
    """A monitor sensor's value and attributes, as its sensor computes them (``BOILER_SENSORS``),
    its attributes in Home Assistant's unit; unknown before the monitor's first look."""
    data = ask.data
    description = next(found for found in BOILER_SENSORS if found.key == key)
    if data is None:
        return None, {}
    attributes = {} if description.attributes_fn is None else description.attributes_fn(data)
    if description.attribute_units is not None:
        attributes = in_system_units(attributes, description.attribute_units, ask.system)
    return description.value_fn(data), attributes


def _why(ask: Ask, stored: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """An event's evidence (``core.why``, stored form) told: each fact with its label in the
    page's words, temperatures and differences in Home Assistant's unit, moments in its time,
    codes with their text, the rooms by name — only those whose VT thermostat is exposed to the
    assistant, as the rooms' tool tells them; the others counted, never named."""
    if stored is None:
        return None
    kept = stored.get("rows", [])
    rows = [row for row in kept if _exposed(ask.hass, ask.assistant, row["key"])]
    names = {row["key"]: row.get("label") or row["key"] for row in rows}

    def fact(raw: list[Any]) -> dict[str, Any]:
        key, value, unit = raw
        shown: dict[str, Any] = {"key": key, "text": ask.page_text(f"why.{key}", key)}
        number = isinstance(value, int | float) and not isinstance(value, bool)
        if unit == "temperature" and number:
            shown.update(value=ask.temperature(value), unit=ask.system)
        elif unit == "difference" and number:
            shown.update(value=ask.difference(value), unit=shown_unit("K", ask.system))
        elif unit == "moment" and number:
            shown["value"] = _time(value)
        elif unit == "code":
            shown["value"] = value
            if isinstance(value, str):
                shown["value_text"] = ask.page_text(f"why.{key}_{value}", value)
        elif unit == "rows" and isinstance(value, list):
            shown["value"] = [names[row] for row in value if row in names]
            if len(shown["value"]) < len(value):
                shown["not_exposed"] = len(value) - len(shown["value"])
        else:
            shown["value"] = value
            unit_shown = {"duration": "s", "percent": "%", "power": "W"}.get(unit)
            if unit_shown is not None:
                shown["unit"] = unit_shown
        return shown

    def start(row: Mapping[str, Any]) -> dict[str, Any]:
        try:
            at = _time(float(row["key"]))
        except ValueError:
            at = row["key"]
        return {"time": at, "facts": [fact(raw) for raw in row.get("facts", [])]}

    told: dict[str, Any] = {
        "facts": [fact(raw) for raw in stored.get("facts", [])],
        "rooms": [
            {"room": names[row["key"]], "facts": [fact(raw) for raw in row.get("facts", [])]}
            for row in rows
        ],
    }
    if len(rows) < len(kept):
        told["rooms_not_exposed"] = len(kept) - len(rows)
    if stored.get("cut"):
        told["rooms_not_shown"] = stored["cut"]
    if stored.get("starts"):
        told["starts"] = [start(row) for row in stored["starts"]]
    if stored.get("starts_cut"):
        told["starts_not_shown"] = stored["starts_cut"]
    return told


def _finding_text(ask: Ask, subject: str | None, code: str | None) -> str | None:
    """What an alarm found, as the page words it: its finding, else its entity's status."""
    if code is None:
        return None
    found = ask.page_text(f"why.finding_{code}")
    if found is not None:
        return found
    return ask.text("binary_sensor", subject or "", "status", code)


class ReadTool(ha_llm.Tool):
    """A read-only tool of the plugin's: arguments checked, the running entry found, the page's
    texts read; an error — never an exception — where any of it fails."""

    integration = DOMAIN

    def __init__(self, annotations: Any) -> None:
        self.annotations = annotations

    async def async_call(
        self, hass: HomeAssistant, tool_input: ha_llm.ToolInput, llm_context: ha_llm.LLMContext
    ) -> ha_llm.ToolResult:
        try:
            args = self.parameters(tool_input.tool_args)
        except probatio.Invalid as err:
            return _error(INVALID_ARGUMENTS, f"Wrong arguments: {err}")
        coordinator = running_coordinator(hass)
        if coordinator is None:
            return _error(NOT_RUNNING, NOT_RUNNING_MESSAGE)
        try:
            page = await hass.async_add_executor_job(page_texts, hass.config.language)
            ask = Ask(
                hass,
                coordinator,
                page,
                system_unit(hass.config.units.temperature_unit),
                llm_context.assistant,
            )
            data = self.answer(ask, args)
        except Exception:
            _LOGGER.exception("The AI assistants' tool %s failed", self.name)
            return _error(FAILED, FAILED_MESSAGE)
        if data is None:
            return _error(NOT_RUNNING, NOT_RUNNING_MESSAGE)
        return ha_llm.ToolResult(data=data)

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any] | None:
        """The tool's answer; ``None`` where the entry runs without what it needs yet."""
        raise NotImplementedError


def _error(code: str, message: str) -> ha_llm.ToolResult:
    return ha_llm.ToolResult(data={"error": code, "message": message}, error=True)


# --- the seven tools ------------------------------------------------------------------------


class BoilerStatusTool(ReadTool):
    name = f"{DOMAIN}__boiler_status"
    title = "Boiler status"
    description = (
        "The home boiler now, as Smart Boiler for Versatile Thermostat reads it: whether the "
        "burner is on and its modulation, flow and return water, the boiler's own water "
        "setpoint, outdoor temperature, water pressure in bar, hot water, and the plugin's "
        "control — its state with the reasons, whether it calls the boiler for heat and why "
        "not, the water it asks and the boiler confirmed, the water the heating curve gives now. "
        "Use it for 'is the boiler heating?', 'how hot is the water?', 'what is the pressure?'. "
        "null means not known now (not linked, or not reported lately); control null: the "
        "plugin only watches the boiler. Temperatures in temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        data = ask.data
        since_stopped, _attributes = _monitor(ask, "since_boiler_stopped")
        return {
            "temperature_unit": ask.system,
            "boiler_seen": data is not None,
            "boiler_link_ok": None if data is None else data.connected,
            "burner_on": ask.fresh_flag(Signal.FLAME),
            "modulation_percent": _round(ask.fresh_number(Signal.MODULATION), 1),
            "hot_water_now": ask.fresh_flag(Signal.DHW_ACTIVE),
            "flow": ask.temperature(ask.fresh_number(Signal.FLOW)),
            "return": ask.temperature(ask.fresh_number(Signal.RETURN)),
            "boiler_water_setpoint": ask.temperature(ask.fresh_number(Signal.CH_SETPOINT)),
            "outdoor": ask.temperature(ask.fresh_number(Signal.OUTDOOR)),
            "pressure_bar": _round(ask.fresh_number(Signal.PRESSURE), 2),
            "hot_water_temperature": ask.temperature(ask.fresh_number(Signal.DHW_TEMPERATURE)),
            "hours_since_boiler_stopped": since_stopped,
            "control": _control(ask),
        }


def _control(ask: Ask) -> dict[str, Any] | None:
    """Control as its entities show it; ``None`` where the plugin only watches the boiler."""
    control = ask.coordinator.control
    if control is None:
        return None
    status = control.status
    mode = status.mode.value
    return {
        "on": status.enabled,
        "state": mode,
        "state_text": ask.state_text("sensor", "control_state", mode),
        "reasons": list(status.reasons),
        "reasons_text": [
            ask.text("sensor", "control_state", "reasons", code) for code in status.reasons
        ],
        "heat_call": status.boiler_called,
        "heat_call_reason": status.call_reason,
        "heat_call_reason_text": ask.text(
            "binary_sensor", "boiler_called", "call_reason", status.call_reason
        ),
        "rooms_calling": status.demand_count,
        "water_asked": ask.temperature(status.target),
        "water_confirmed": ask.temperature(status.confirmed_setpoint),
        "curve_water_now": ask.temperature(
            curve_water_now(control.options, status.outdoor_effective)
        ),
    }


class AlarmsTool(ReadTool):
    name = f"{DOMAIN}__alarms"
    title = "Boiler alarms"
    description = (
        "The boiler's alarms and warnings on now, as Smart Boiler for Versatile Thermostat "
        "judges them — each with its name, level, what it means, why it is held or what it "
        "found, its limit, since when, and its evidence where kept —, the alarms that cannot be "
        "judged now, and the check points (boiler link, signals, boiler fault, water pressure, "
        "control, boiler diagnosis), each fine, a problem, not known, off or not set up. Use it "
        "for 'is anything wrong with the boiler?'. The monitor's alarms only inform."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        view = alarms_view(ask.hass, ask.coordinator)
        units = {f"alarm_{kind.value}": unit for kind, (unit, _d) in ALARM_LIMIT_UNITS.items()}
        alarms = []
        for alarm in view["alarms"]:
            key = alarm["key"]
            unit = units.get(key)
            alarms.append(
                {
                    "key": key,
                    "name": ask.name("binary_sensor", key),
                    "level": alarm["level"],
                    "level_text": ask.page_text(f"journal.level_{alarm['level']}"),
                    "about": ask.page_text(f"journal.about_{key}"),
                    "reason": alarm["reason"],
                    "reason_text": ask.text("binary_sensor", key, "reason", alarm["reason"]),
                    "finding": alarm["finding"],
                    "finding_text": _finding_text(ask, key, alarm["finding"]),
                    "limit": alarm["limit"],
                    "limit_unit": (
                        "bar"
                        if key in PRESSURE_ALARMS
                        else None
                        if unit is None
                        else shown_unit(unit, ask.system)
                    ),
                    "since": _time(alarm["since"]),
                    "why": _why(ask, alarm["why"]),
                }
            )
        return {
            "temperature_unit": ask.system,
            "alarms": alarms,
            "cannot_be_judged": [
                {"key": key, "name": ask.name("binary_sensor", key)} for key in view["unknown"]
            ],
            "checks": [_check(ask, check) for check in view["checks"]],
        }


def _check(ask: Ask, check: dict[str, Any]) -> dict[str, Any]:
    """A check point with its name, its state and its codes in Home Assistant's language."""
    key, codes = check["key"], check["codes"]
    if key in ("link", "signals", "boiler_fault"):
        texts = [ask.text("binary_sensor", "connection", "problems", code) for code in codes]
    elif key == "pressure":
        texts = [ask.name("binary_sensor", code) for code in codes]
    elif key == "control":
        texts = [ask.state_text("sensor", "control_state", code) for code in codes]
    else:
        texts = [ask.state_text("sensor", "verdict", code) for code in codes]
    widget = "dashboard.widget.alarms"
    return {
        "key": key,
        "name": ask.page_text(f"{widget}.check_{key}", key),
        "state": check["state"],
        "state_text": ask.page_text(f"{widget}.state_{check['state']}", check["state"]),
        "codes": codes,
        "codes_text": texts,
        "value": check["value"],
        **({"unit": "bar"} if key == "pressure" else {}),
    }


def _hours(value: Any) -> Any:
    """A number of hours: true and false are no number, though Python counts them as one."""
    if isinstance(value, bool):
        raise probatio.Invalid("a number of hours, not true or false")
    return value


def _count(value: Any) -> Any:
    if isinstance(value, bool):
        raise probatio.Invalid("a number of entries, not true or false")
    return value


class JournalTool(ReadTool):
    name = f"{DOMAIN}__journal"
    title = "Boiler journal"
    description = (
        "What Smart Boiler for Versatile Thermostat noted and why, newest first: the plugin's "
        "starts and stops with their cause, heat calls and why they ended, the water temperature "
        "control set, control taking or handing back the boiler, alarms raised, changed and "
        "cleared with their evidence, settings saved. Use it for 'why did the boiler stop?', "
        "'what happened last night?'. Give hours to look back (default 24, at most 168) and a "
        "limit on the entries told (default 50, at most 200); left_out counts the older ones "
        "in the window not told. Temperatures in temperature_unit."
    )
    parameters = probatio.Schema(
        {
            probatio.Optional(
                "hours",
                default=JOURNAL_HOURS,
                description="How many hours to look back from now (1 to 168).",
            ): probatio.All(
                _hours, probatio.Coerce(float), probatio.Range(min=1, max=JOURNAL_HOURS_MAX)
            ),
            probatio.Optional(
                "limit",
                default=JOURNAL_LIMIT,
                description="The most entries to tell, newest first (1 to 200).",
            ): probatio.All(
                _count, probatio.Coerce(int), probatio.Range(min=1, max=JOURNAL_LIMIT_MAX)
            ),
        }
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any] | None:
        now = dt_util.utcnow().timestamp()
        hours: float = args["hours"]
        since = now - hours * 3600.0
        found = journal_view(ask.coordinator, since)
        if found is None:
            return None
        entries = list(reversed(found["entries"]))
        told = entries[: args["limit"]]
        return {
            "temperature_unit": ask.system,
            "window": {"from": _time(since), "to": _time(now), "hours": hours},
            "kept_days": found["days"],
            "entries": [_entry(ask, entry) for entry in told],
            "left_out": len(entries) - len(told),
        }


_ALARM_KINDS = frozenset({"alarm_on", "alarm_changed", "alarm_off"})


def _entry(ask: Ask, stored: Mapping[str, Any]) -> dict[str, Any]:
    """A journal entry told: its time, its kind in the page's words, and what it carries, each
    code with its text — the water in Home Assistant's unit."""
    kind: str = stored["kind"]
    subject, level, cause = stored.get("subject"), stored.get("level"), stored.get("cause")
    value, previous = ask.temperature(stored.get("value")), ask.temperature(stored.get("previous"))
    told: dict[str, Any] = {"time": _time(stored["at"]), "kind": kind}

    def degrees(found: float | None) -> str:
        return "?" if found is None else f"{found:g} {ask.system}"

    if kind == "water":
        key = "journal.water_first" if previous is None else "journal.water"
    elif kind == "alarm_on":
        key = f"journal.raised_{level if level == 'warning' else 'alarm'}"
    elif kind == "alarm_changed":
        key = "journal.changed_plain"
    elif kind == "alarm_off":
        key = "journal.cleared"
    else:
        key = f"journal.{kind}"
    text = ask.page_text(key) or kind
    told["text"] = text.replace("{value}", degrees(value)).replace("{previous}", degrees(previous))
    reasons: list[str] = list(stored.get("reasons", []))
    if reasons:
        told["reasons"] = reasons
        told["reasons_text"] = [_reason_text(ask, kind, subject, code) for code in reasons]
    if value is not None:
        told["value"] = value
    if previous is not None:
        told["previous"] = previous
    if subject is not None:
        told["subject"] = subject
        if kind in _ALARM_KINDS:
            told["subject_name"] = ask.name("binary_sensor", subject)
            told["about"] = ask.page_text(f"journal.about_{subject}")
    if level is not None:
        told["level"] = level
        told["level_text"] = ask.page_text(f"journal.level_{level}", level)
    if cause is not None:
        told["cause"] = cause
        told["cause_text"] = ask.page_text(
            "journal.still_on"
            if cause == "still_on"
            else f"journal.ended_{cause}"
            if kind == "alarm_off"
            else f"journal.{kind}_{cause}",
            cause,
        )
    if stored.get("duration") is not None:
        told["duration_s"] = stored["duration"]
    if stored.get("since") is not None:
        told["since"] = _time(stored["since"])
    if stored.get("was_level") is not None:
        told["was_level"] = stored["was_level"]
    if stored.get("was_reason") is not None:
        told["was_reason"] = stored["was_reason"]
        told["was_reason_text"] = _finding_text(ask, subject, stored["was_reason"])
    if stored.get("why") is not None:
        told["why"] = _why(ask, stored["why"])
    return told


def _reason_text(ask: Ask, kind: str, subject: str | None, code: str) -> str | None:
    """A journal entry's reason in Home Assistant's language, by what the entry is."""
    if kind == "call_off":
        return ask.text("binary_sensor", "boiler_called", "call_reason", code)
    if kind == "settings":
        return ask.page_text(f"journal.section_{code}", code)
    if kind in _ALARM_KINDS:
        return _finding_text(ask, subject, code)
    return ask.text("sensor", "control_state", "reasons", code)


class BurnerTool(ReadTool):
    name = f"{DOMAIN}__burner"
    title = "Boiler burner"
    description = (
        "The boiler's burner over the last 24 hours as Smart Boiler for Versatile Thermostat's "
        "last analysis counted it — heating starts per hour, the median heating burn in minutes, "
        "the share of short burns, burner hours, the condensing share — and the boiler diagnosis: "
        "its verdict (fine, worth a look, or not enough data yet) with each reason and its "
        "figures, and what it rests on. Use it for 'does the boiler cycle too often?', 'is the "
        "boiler set up well?'. null: not analysed yet. Temperatures in temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        data = ask.data
        analysis = None if data is None else data.analysis
        metrics = None if analysis is None else burner_metrics(analysis.day)
        if metrics is not None:
            for key, metric in metrics.items():
                metric["name"] = ask.name("sensor", key)
        since_stopped, attributes = _monitor(ask, "since_boiler_stopped")
        return {
            "temperature_unit": ask.system,
            "analysed_at": None if analysis is None else _time(analysis.at),
            "window_hours": BURNER_WINDOW_H,
            "metrics": metrics,
            "hours_since_boiler_stopped": since_stopped,
            "stopped_now": attributes.get("stopped_now"),
            "verdict": None if data is None else _verdict(ask),
        }


def _verdict(ask: Ask) -> dict[str, Any]:
    """The boiler diagnosis as its sensor shows it, each reason with its text."""
    coordinator = ask.coordinator
    state, _ = _monitor(ask, "verdict")
    attributes = verdict_attributes(coordinator, coordinator.data, ask.system)
    reasons = []
    for reason in attributes["reasons"]:
        told = {**reason, "text": ask.text("sensor", "verdict", "reasons", reason["code"])}
        if "detail" in reason:
            told["detail_text"] = ask.text("sensor", "verdict", "detail", reason["detail"])
        if "cause" in reason:
            told["cause_text"] = ask.text("sensor", "verdict", "cause", reason["cause"])
        reasons.append(told)
    return {
        "state": state,
        "state_text": ask.state_text("sensor", "verdict", state),
        "reasons": reasons,
        "provisional": attributes["provisional"],
        "heating_days": attributes["heating_days"],
        "days_under_control": attributes["days_under_control"],
        "monitoring_since": attributes["monitoring_since"],
        "sizing": attributes["sizing"],
    }


class HeatingCurveTool(ReadTool):
    name = f"{DOMAIN}__heating_curve"
    title = "Heating curve"
    description = (
        "Smart Boiler for Versatile Thermostat's heating curve, which sets the boiler's water "
        "temperature from the outdoor temperature: its slope and shift, the water it gives now "
        "and the outdoor temperature used, the lowest and highest water, whether it drives the "
        "boiler now, and the suggested minimum flow temperature for mild days with its evidence. "
        "Use it for 'how is the heating curve set?'. set false: control sets no water here "
        "(not set up, or a relay switching the boiler). Temperatures and the shift in "
        "temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        told: dict[str, Any] = {"temperature_unit": ask.system, "set": False}
        control = ask.coordinator.control
        attributes = (
            None
            if control is None
            else curve_water_attributes(
                control.options, control.status, drives_boiler=curve_drives(control)
            )
        )
        if control is not None and attributes is not None and attributes["slope"] is not None:
            shown = in_system_units(attributes, CURVE_WATER_UNITS, ask.system)
            water = curve_water_now(control.options, control.status.outdoor_effective)
            told.update(
                {
                    "set": True,
                    "slope": shown["slope"],
                    "shift": shown["shift"],
                    "exponent": shown["exponent"],
                    "water_now": ask.temperature(water),
                    "outdoor_used": shown["outdoor"],
                    "outdoor_source": shown["outdoor_source"],
                    "outdoor_source_text": ask.text(
                        "sensor", "curve_water_now", "outdoor_source", shown["outdoor_source"]
                    ),
                    "lowest_water": shown["lowest_water"],
                    "highest_water": shown["highest_water"],
                    "drives_boiler": shown["drives_boiler"],
                    "comfort_correction": shown["comfort_correction"],
                }
            )
        told["mild_days_lowest_water"] = _suggestion(ask)
        return told


def _suggestion(ask: Ask) -> dict[str, Any] | None:
    """The minimum flow temperature for mild days the plugin suggests — never applied —, as its
    sensor shows it; ``None`` where its feature is not set up."""
    key = "lowest_water_suggestion"
    if not feature_configured(ask.coordinator, key):
        return None
    value, attributes = _monitor(ask, key)
    state = attributes.get("state")
    return {
        "value": ask.temperature(value),
        **attributes,
        "state_text": ask.text("sensor", key, "state", state),
        "missing_text": [
            ask.text("sensor", key, "missing", code) for code in attributes.get("missing", [])
        ],
    }


class RoomsTool(ReadTool):
    name = f"{DOMAIN}__rooms"
    title = "Rooms and the boiler"
    description = (
        "Each Versatile Thermostat thermostat exposed to this assistant, as Smart Boiler for "
        "Versatile Thermostat sees it for the boiler: its role (room: counted by VT's central "
        "boiler; parent: over other thermostats; outside: not counted), whether it calls for "
        "heat now, its heating circuits and whether it is the room that needs heat most there, "
        "its shortfall below its setpoint (negative above it), and its window. Use it for "
        "'which room keeps the boiler on?'. Temperatures in temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        link = ask.coordinator.link
        rooms = []
        for entity_id in link.thermostats():
            if not _exposed(ask.hass, ask.assistant, entity_id):
                continue  # nothing of a thermostat not exposed is read or told
            view = thermostat_view(ask.coordinator, entity_id)
            window = view["window"]
            rooms.append(
                {
                    "name": link.thermostat_name(entity_id),
                    "room": link.zone_name(entity_id),
                    "entity_id": entity_id,
                    "role": view["role"],
                    "calling": view["calling"],
                    "circuits": [
                        {"name": circuit["name"], "needs_heat_most": circuit["critical"]}
                        for circuit in view["circuits"]
                    ],
                    "needs_heat_most": view["critical"],
                    "shortfall": ask.difference(view["deficit"]),
                    "window": window,
                    "window_text": None
                    if window is None
                    else ask.page_text(f"dashboard.widget.room.window_{window}", window),
                    "outside_on_purpose": view["on_purpose"],
                    "drives": view["children"],
                }
            )
        return {"temperature_unit": ask.system, "rooms": rooms}


class HotWaterTool(ReadTool):
    name = f"{DOMAIN}__hot_water"
    title = "Hot water"
    description = (
        "Hot water as Smart Boiler for Versatile Thermostat reads it from the boiler: whether it "
        "heats hot water now, the hot-water temperature and setpoint, the last charge (a tank's "
        "heating, or a combi boiler's hot-water run) and one running, today's charges, and the "
        "built-in 'heat now' — whether it can run, a run under way, the runs left today. Use it "
        "for 'is the hot water heating?', 'when did the tank last heat?'. This tool starts "
        "nothing. Temperatures in temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        coordinator = ask.coordinator
        now = dt_util.utcnow().timestamp()
        view = hot_water_view(coordinator, None, now)
        difference = view["start_difference"]
        return {
            "temperature_unit": ask.system,
            "signal_linked": view["mapped"],
            "tank": coordinator.config.installation.boiler.dhw is DhwType.STORAGE,
            "heating_hot_water_now": ask.fresh_flag(Signal.DHW_ACTIVE),
            "temperature_now": ask.temperature(ask.fresh_number(Signal.DHW_TEMPERATURE)),
            "setpoint": ask.temperature(ask.fresh_number(Signal.DHW_SETPOINT)),
            "last": _charge(ask, view["last"]),
            "running": _charge(ask, view["ongoing"]),
            "today": {
                "since": _time(view["since"]),
                "charges": view["count"],
                "minutes": round(view["seconds"] / 60.0, 1),
            },
            "start_difference": None
            if difference is None
            else {"value": ask.difference(difference["kelvin"]), "charges": difference["charges"]},
            "heat_now": _heat_now(coordinator, now),
        }


def _charge(ask: Ask, charge: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if charge is None:
        return None
    return {
        "start": _time(charge["start"]),
        "end": _time(charge["end"]),
        "minutes": round(charge["seconds"] / 60.0, 1),
        "temperature_start": ask.temperature(charge["temperature_start"]),
        "temperature_end": ask.temperature(charge["temperature_end"]),
    }


def _heat_now(coordinator: SmartBoilerCoordinator, now: float) -> dict[str, Any] | None:
    """The built-in "heat now" as the page's tile shows it — read, never started here."""
    runner = coordinator.heat_now
    if runner is None:
        return None
    view = runner.view(now)
    run = view["run"]
    return {
        "available": view["available"],
        "phase": view["phase"],
        "refusal": view["refusal"],
        "runs_left": view["runs_left"],
        "runs_max": view["runs_max"],
        "possible_at": _time(view["possible_at"]),
        "run": None
        if run is None
        else {
            "from": run["original"],
            "to": run["raised"],
            "unit": run["unit"],
            "started_at": _time(run["started_at"]),
        },
        "outcome": view["outcome"],
    }


TOOLS: tuple[Callable[[Any], ReadTool], ...] = (
    BoilerStatusTool,
    AlarmsTool,
    JournalTool,
    BurnerTool,
    HeatingCurveTool,
    RoomsTool,
    HotWaterTool,
)
