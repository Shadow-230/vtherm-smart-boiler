"""The boiler's data for AI assistants (``docs/en/development/plans/plan-m-mcp.md``, M1, M2).

Home Assistant's LLM tools platform: Home Assistant gathers ``async_get_tools`` from every loaded
integration whenever it puts a set of AI tools together — for its MCP server and for a voice
assistant that uses a language model. The plugin adds nine tools to "Assist" (the owner's
decision 1), and only while at least one of its own entities is exposed to the assistant asking,
as Home Assistant decides exposure for Assist; the rooms' tool tells only the rooms whose VT
thermostat is exposed. The plugin needs no MCP code: Home Assistant serves the tools.

I22.19, I22.20 (the owner's decisions 1a and 2a of 2026-12-08): the journal tells what a settings
save changed, and the "Settings" tool the settings in force — an entity named only where it is
exposed to the assistant asking, the MQTT top topic and node never by their values.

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
import math
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import llm as ha_llm
from homeassistant.util import dt as dt_util

from .binary_sensor import ALARM_LIMIT_UNITS
from .config import (
    BOILER_CONTROLS_CIRCUIT,
    CIRCUIT_ZONES,
    FLOOR_CHOICE,
    FLOOR_LIMITER,
    FLOOR_SHIFT,
    FLOOR_SLOPE,
    FLOOR_TEMPERATURE,
    HAS_MIXER,
    HAS_MIXER_ANSWERS,
    MIXING_DRIVE,
    MIXING_SHIFT,
    MIXING_SLOPE,
    MIXING_TARGET,
    MIXING_TARGET_ENTITY,
    MIXING_TEMPERATURE,
    MIXING_VALVE_ENTITY,
    NEEDED_TEMPERATURE,
    OUTSIDE_BOILER,
    SECOND_ENTITIES,
    SECOND_PUMP_WITH_SETPOINT,
    SECOND_SETPOINT,
    SECOND_SWITCH,
    WATER_CHOICE,
    WATER_EXCESS,
    WATER_SHIFT,
    WATER_SLOPE,
    WATER_TEMPERATURE,
)
from .config_flow import (
    EMITTER_LISTS,
    INTERFACE,
    OFF_SETPOINT,
    PAGE_STEP,
    PANELS,
    REDACTED_SETTINGS,
    SETTING_BY_FIELD,
    SETTING_GROUPS,
    SETTINGS,
    GuardView,
    Setting,
    control_alarms_schema,
    control_entity_schema,
    control_path,
    fall_applies,
    form_rooms,
    guard_default,
    guard_shown,
    interface_fields,
    off_setpoint_shown,
    page_fields,
    panel_fields,
    pause_shown,
    picked_vt_thresholds,
    rooms_to_hold,
    section_shown,
    stored_curve,
)
from .const import BOILER, CIRCUITS, CONTROL, DOMAIN, SIGNALS
from .control_config import (
    COMFORT_CORRECTION_KEYS,
    FALL_RATE,
    LEAST_PAUSE,
    LEAST_PAUSE_MIN,
    MQTT_TOPIC_KEYS,
    ROOM_LISTS,
    VALVE_GUARD,
    VALVE_GUARD_OPENING_MIN,
    VALVE_GUARD_START,
    VALVE_GUARD_STOP,
    VALVE_GUARD_WAIT_MIN,
    WritePath,
    comfort_correction_offered,
    floor_group,
)
from .coordinator import gas_source
from .core.alarms import AlarmKind
from .core.boiler_call import CallReason
from .core.building import MIN_FIT_DAYS, MIN_KNOWN_DAYS, MIN_OUTDOOR_SPREAD_K
from .core.controller import ControlMode, circuit_group, fallback_setpoint
from .core.curve import CURVE_BEND, slope_of
from .core.day_starts import StartsMean, recent_starts
from .core.diagnosis import LoadMissing
from .core.installation import CircuitControl, DhwType, MixingDrive, MixingTarget
from .core.journal import option_fields
from .core.parameters import PARAMETER_DEFS, ParameterKey, Source
from .core.signals import Signal
from .core.signature import Comparison, SignatureFit
from .core.valve_guard import shown_sum
from .core.water import WaterChoice
from .core.water_source import MAIN_GROUP, WaterSource
from .core.zone_boiler_demand import DemandNow
from .core.zone_call import CallAnswer
from .entity import (
    code_text,
    cutoff_attributes,
    feature_configured,
    in_system_units,
)
from .failed_reads import failed_reads, read_failed, read_worked
from .gateway_health import gateway_view, ignition_view
from .panel import page_texts
from .sensor import (
    BOILER_SENSORS,
    CURVE_WATER_UNITS,
    burner_metrics,
    curve_drives,
    curve_water_attributes,
    curve_water_now,
    shown_attributes,
    verdict_attributes,
)
from .units import shown_kind, shown_unit, system_unit, to_shown
from .vtherm_link import (
    ThermostatRole,
    any_handed_over,
    holds_thermostats,
    read_vt_thresholds,
    read_zone_boiler_demand,
    room_parent,
    vt_holds_valves,
)
from .websocket_api import (
    NOT_RUNNING,
    PRESSURE_ALARMS,
    alarms_view,
    gas_meter_unit,
    hot_water_view,
    journal_view,
    running_coordinator,
    signature_in_use,
    thermostat_view,
    zones_call_view,
)

if TYPE_CHECKING:
    from homeassistant.components.llm import LLMTools

    from .coordinator import MonitorData, SmartBoilerCoordinator
    from .vtherm_link import RoomOpenings

_LOGGER = logging.getLogger(__name__)

PROMPT = (
    "Smart Boiler for Versatile Thermostat watches the home's boiler for Versatile Thermostat "
    "and, where the user switched its control on, sets the boiler's water temperature. Its "
    f"tools ({DOMAIN}__…) tell the boiler's state, its alarms, what the plugin noted and why, "
    "the burner's starts, their last four weeks and the heating gas against the weather, the "
    "heating curve, the rooms as the boiler sees them, hot water and the plugin's settings. They "
    "only read: none of them changes the boiler, a setting or hot water. Temperatures are in the "
    "unit each answer names."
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
OUTDOOR_SILENT = f"alarm_{AlarmKind.OUTDOOR_SILENT.value}"  # W21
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
    """The nine tools and the prompt for Assist, while one of the plugin's entities is exposed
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
    # I22.19, I22.20: the settings' own texts (their forms' labels, the menu's items) in Home
    # Assistant's language; none where they could not be read — the codes stand then.
    settings: Mapping[str, str] = field(default_factory=dict)
    # W67: the repairs' texts (their titles) in Home Assistant's language; none where they were not
    # asked for or could not be read.
    issues: Mapping[str, str] = field(default_factory=dict)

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
    return description.value_fn(data), shown_attributes(description, attributes, ask.system)


def _why(ask: Ask, stored: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """An event's evidence (``core.why``, stored form) told: each fact with its label in the
    page's words, temperatures and differences in Home Assistant's unit, moments in its time,
    codes with their text, the rooms by name — only those whose VT thermostat is exposed to the
    assistant, as the rooms' tool tells them; the others counted, never named."""
    if stored is None:
        return None
    kept = stored.get("rows", [])
    rows = [row for row in kept if _exposed(ask.hass, ask.assistant, row["key"])]
    # The label is the room's name as it was then: a parent's too, which may not be exposed.
    names = {
        row["key"]: _room_told(ask, row["key"])
        if _parent_hidden(ask, row["key"])
        else row.get("label") or row["key"]
        for row in rows
    }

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


# W68: said by every tool.
INCOMPLETE = (
    "Where the answer has incomplete, the parts it lists, by their codes, could not be read: what "
    "is null or missing there is a fault of the plugin's, not 'none' nor 'not known yet'; the "
    "integration's diagnostics file tells more under read_failures."
)


class ReadTool(ha_llm.Tool):
    """A read-only tool of the plugin's: arguments checked, the running entry found, the page's
    texts read; an error — never an exception — where any of it fails."""

    integration = DOMAIN
    settings_texts = False  # I22.19, I22.20: whether the answer names the settings' fields
    issue_texts = False  # W67: whether the answer names the plugin's repairs
    # W68: the places read before the answer is made, whose last failure leaves parts of it out.
    read_before: tuple[str, ...] = ("entity_texts",)

    def __init__(self, annotations: Any) -> None:
        self.annotations = annotations
        self.description = f"{self.description} {INCOMPLETE}"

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
        reads, place = failed_reads(hass), f"tool_{self.name.removeprefix(f'{DOMAIN}__')}"
        # W68: what failed before the answer: the entities' words, control's step.
        missed = {part for part in self.read_before if reads.failing(part)}
        try:
            page = await hass.async_add_executor_job(page_texts, hass.config.language)
            settings = (
                await _texts(hass, "options", "settings_texts") if self.settings_texts else {}
            )
            issues = await _texts(hass, "issues", "repairs_texts") if self.issue_texts else {}
            missed |= {"settings_texts"} if settings is None else set()
            missed |= {"repairs_texts"} if issues is None else set()
            ask = Ask(
                hass,
                coordinator,
                page,
                system_unit(hass.config.units.temperature_unit),
                llm_context.assistant,
                settings or {},
                issues or {},
            )
            before = reads.counts()
            data = self.answer(ask, args)
            # Nothing else runs while an answer is made: what failed since failed in it.
            missed |= {part for part, n in reads.counts().items() if n > before.get(part, 0)}
        except Exception:
            read_failed(hass, place, _LOGGER, "The AI assistants' tool %s failed", self.name)
            return _error(FAILED, FAILED_MESSAGE)
        read_worked(hass, place)
        if data is None:
            return _error(NOT_RUNNING, NOT_RUNNING_MESSAGE)
        return ha_llm.ToolResult(data=data | {"incomplete": sorted(missed)} if missed else data)

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any] | None:
        """The tool's answer; ``None`` where the entry runs without what it needs yet."""
        raise NotImplementedError


def _error(code: str, message: str) -> ha_llm.ToolResult:
    return ha_llm.ToolResult(data={"error": code, "message": message}, error=True)


async def _texts(hass: HomeAssistant, category: str, place: str) -> dict[str, str] | None:
    """The settings' or the repairs' texts in Home Assistant's language; ``None`` where they cannot
    be read: the codes, or the repairs' keys, are told instead."""
    from homeassistant.helpers.translation import async_get_translations

    try:
        found = await async_get_translations(hass, hass.config.language, category, {DOMAIN})
    except Exception:
        read_failed(hass, place, _LOGGER, "The plugin's %s could not be read", place)
        return None
    read_worked(hass, place)
    return found


# --- I22.19, I22.20: a setting told ------------------------------------------------------------

ENTITY_ID = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
# The owner's decision 1a: an entity is named only where it is exposed to the assistant asking.
NOT_EXPOSED = "an entity, not exposed"
SET_NOT_EXPOSED = "set, not exposed"
# The owner's decision 2a: the MQTT top topic and node only as set, empty or changed. The
# OpenTherm Gateway integration's gateway too, here: a device's identifier the diagnostics hide
# as well, and the tools' answers go to the AI provider (the cautious side).
TOLD_ONLY_AS_SET = frozenset({*REDACTED_SETTINGS, "gateway_id"})


def _setting_of(name: str) -> Setting | None:
    """The catalogue's setting of a field: a circuit's by its key without its place."""
    return SETTING_BY_FIELD.get(".".join(part for part in name.split(".") if not part.isdigit()))


def _label(ask: Ask, name: str) -> str | None:
    """A field's label as its form shows it, in Home Assistant's language; ``None`` without."""
    setting = _setting_of(name)
    if setting is None:
        return None
    key = name.rsplit(".", 1)[-1]
    return ask.settings.get(f"component.{DOMAIN}.options.step.{setting.step}.data.{key}")


def _parent_hidden(ask: Ask, room: str) -> bool:
    """Whether another thermostat drives this room's (I14.8) and is not exposed to the assistant
    asking: the room's name, which is the parent's, is not told then."""
    parent = room_parent(ask.hass, room)
    return parent is not None and not _exposed(ask.hass, ask.assistant, parent)


def _room_told(ask: Ask, room: str) -> str:
    """A room whose own thermostat is exposed, by its name as shown everywhere (``room_name``);
    under a parent that is not exposed, by its own thermostat's name."""
    link = ask.coordinator.link
    return link.thermostat_name(room) if _parent_hidden(ask, room) else link.zone_name(room)


def _rooms_told(ask: Ask, rooms: Iterable[str]) -> list[str]:
    """The rooms' names as ``_room_told`` tells them, in order, each room once: of two thermostats
    under one parent that is not exposed, the first one's name."""
    link = ask.coordinator.link
    told: dict[str, str] = {}
    for room in rooms:
        told.setdefault(link.zone_name(room), _room_told(ask, room))
    return list(told.values())


def _entity_told(ask: Ask, value: str, hidden: str = NOT_EXPOSED) -> str:
    """An entity's ID where it is exposed to the assistant asking; else ``hidden``."""
    return value if _exposed(ask.hass, ask.assistant, value) else hidden


def _value_told(
    ask: Ask, value: Any, unit: str | None, hidden: str = NOT_EXPOSED, digits: int = 2
) -> Any:
    """A stored value told: a temperature or a difference in Home Assistant's unit, to
    ``digits`` decimals; anything that looks like an entity's ID named only where exposed (a
    list item by item)."""
    if isinstance(value, list | tuple):
        return [_value_told(ask, item, unit, hidden, digits) for item in value]
    if isinstance(value, str) and ENTITY_ID.match(value):
        return _entity_told(ask, value, hidden)
    number = isinstance(value, int | float) and not isinstance(value, bool)
    if number and unit is not None and shown_kind(unit):
        return round(to_shown(float(value), unit, ask.system), digits)
    return value


# The settings that list rooms: told with the rooms' names beside their IDs, as everywhere else.
_ROOM_FIELDS = frozenset({CIRCUIT_ZONES, OUTSIDE_BOILER, *EMITTER_LISTS, *ROOM_LISTS})


def _rooms_named(ask: Ask, name: str, **values: Any) -> dict[str, Any]:
    """For a setting that lists rooms, the rooms' names of each of ``values`` under its own key, in
    the value's order: ``None`` for a room not exposed to the assistant asking, or for what names no
    room, and for a value that is no list. Nothing for any other setting."""
    if _key_of(name) not in _ROOM_FIELDS:
        return {}
    return {
        key: [
            _room_told(ask, room)
            if isinstance(room, str) and _exposed(ask.hass, ask.assistant, room)
            else None
            for room in value
        ]
        if isinstance(value, list | tuple)
        else None
        for key, value in values.items()
    }


def _unit_told(ask: Ask, unit: str | None) -> str | None:
    return None if unit is None else shown_unit(unit, ask.system)


def _change(ask: Ask, change: Mapping[str, Any]) -> dict[str, Any]:
    """I22.19: one field a settings save changed, before → after: its label, a temperature in
    Home Assistant's unit, an entity named only where exposed, rooms with their names beside, the
    MQTT top topic and node only as changed."""
    name, unit = str(change.get("field")), change.get("unit")
    unit = unit if isinstance(unit, str) else None
    told: dict[str, Any] = {"field": name, "name": _label(ask, name)}
    if change.get("redacted") is True or name.rsplit(".", 1)[-1] in TOLD_ONLY_AS_SET:
        return told | {"redacted": True, "changed": True}
    return told | {
        "before": _value_told(ask, change.get("before"), unit),
        "after": _value_told(ask, change.get("after"), unit),
        **_rooms_named(
            ask, name, before_names=change.get("before"), after_names=change.get("after")
        ),
        "unit": _unit_told(ask, unit),
    }


# --- the nine tools -------------------------------------------------------------------------


class BoilerStatusTool(ReadTool):
    # After a failed step, or one that could not follow the held valves, what it tells is not now's.
    read_before = ("entity_texts", "control_step", "held_valves")
    name = f"{DOMAIN}__boiler_status"
    title = "Boiler status"
    description = (
        "The home boiler now, as Smart Boiler for Versatile Thermostat reads it: whether the "
        "burner is on and its modulation, flow and return water, the boiler's own water "
        "setpoint, outdoor temperature, water pressure in bar, hot water, and the plugin's "
        "control — its state with the reasons, blockers (what keeps it from running, told while it "
        "is off too), latched_by (the alarms after which it gave the boiler back until it is "
        "switched off and on), whether it calls the boiler for heat and why "
        "not, the outdoor cut-off (central heating held off above an outdoor temperature: its "
        "status, the threshold, the outdoor value read), valve_guard (the limit of open "
        "valves, explained below), the water it asks and the boiler confirmed, the water the "
        "heating curve gives now, "
        "and each circuit behind a mixing valve it runs (its target, the mixed water, what the "
        "valve was told, whether the valve is closed for safety, and rule: what holds a valve run "
        "by its position now. step: narrowed as the boiler's water setpoint goes up at once; "
        "hot_water or hot_water_limit: the valve is held back because hot water heats, or did up "
        "to 2 minutes ago; if the rooms get heat meanwhile, the setting 'Hot water has priority' "
        "should be off; proportion: closed faster, its water is far too warm; reopening: opened "
        "faster after such a step or hot water; loop: the ordinary control; null: closed, held, "
        "not controlled now, or a controller that takes a target) and, with one, whose water the "
        "boiler gives (which circuit or the main curve, for which rooms — one not exposed is only "
        "counted, rooms_not_exposed —, and whether they call "
        "now, called last, or nobody calls for the first circuit's water); second_circuit, only "
        "with a circuit the boiler mixes itself, which may heat alone while nobody calls for the "
        "first circuit (its phase says so): its phase, its water, what its device reports back, "
        "and why it was given back; gateway_health, only where the user picked a sensor that shows "
        "the restarts of the boiler's interface (the gateway): how many in the last 24 hours and "
        "7 days (more: 200 or more), the last one, since when they are counted and the hours Home "
        "Assistant was off in that time (ha_off), when none is counted; a count of null is not "
        "known now, never none. It is information only, no fault; ignition_health, only where the "
        "user picked the boiler's own counts of failed ignitions or flame losses: for each the "
        "boiler's count as it stands (value) and how much it rose in the last 24 hours and 7 "
        "days, null where not known; the note zero: a 0 may also mean that the boiler does not "
        "count it. "
        "valve_guard, in control, is the limit of open valves (heating starts only once the open "
        "valves together reach a sum, in percent, and stops below a lower one after a wait, at "
        "most 3 minutes with everything shut; with on false it holds nothing and only the "
        "low-flow alarm tells of a pump that pushes against shut valves): held, whether "
        "the plugin itself keeps the rooms' heat back now (true, false, or null, not known — "
        "never read null as false); reason (the least pause after heating, too few valves open, "
        "small_rooms_wait: a room too small to heat alone waits for other rooms' valves, "
        "a valve that cannot be read, the outdoor cut-off, or only_held_valves: Versatile "
        "Thermostat would call for nothing but valves the plugin keeps open for the pump, so no "
        "room goes without heat it wants); heat_wanted, whether anyone asks "
        "for the heat the hold keeps back (true, false, or null, not known); may_start, "
        "whether heating would start if VT called; the sum now (openings_sum), the sum a "
        "start needs (start_above) and the one it stops below (stop_below); the valves that "
        "cannot be read (not_known, named only where exposed; not_known_count); the rooms "
        "that cannot be served (locked_rooms, named only "
        "where their thermostat is exposed; locked_rooms_count); the circuits whose way "
        "cannot be read (locked_circuits, by name, while the lock's alarm is on); and the rooms "
        "the user marked as too small to heat alone whose mark counts now (small_rooms, named "
        "only where their thermostat is exposed; small_rooms_count; null while the limit is "
        "off): together they add at most as much to the sum as the other rooms do, so "
        "openings_sum is 0 while only they are open; where too few valves are open whatever the "
        "marks, it counts them in full; limits_lifted_by (named only where the thermostat is "
        "exposed; limits_lifted_by_count; null while the limit is off): the rooms that lift all "
        "these limits now, each because it is near freezing (below 7 °C, until it reaches 9 °C), "
        "asks for heat and its own valve is not surely shut — while any does, no mark counts, "
        "nothing locks and the limit holds nothing, though Versatile Thermostat or Zone Boiler "
        "Demand must still call, and the least pause and the low-flow alarm stay; status: free, "
        "opening (a relay is still opening), held, locked, small_rooms (held by the marks alone), "
        "invalid or off; problem: which stored value cannot be used, else null — the limit then "
        "holds nothing (status invalid); alarm_cannot_come_because: what in this installation "
        "keeps the low-flow alarm from ever coming — bypass (a bypass or low-loss header), "
        "no_pump_signal, rooms_never_tell (a room whose valves tell no opening) or "
        "no_hot_water_signal; with the setting 'alarm only' that alarm is the only guard against a "
        "pump that pushes against shut valves. While held "
        "and heat_wanted are both true the rooms get no heat by the plugin's own limit, never "
        "'VT does not call'; while heat_wanted is false nobody asks, and the reason is the heat "
        "call's own. The boiler may still heat for a circuit with a way of its own: heat_call "
        "is then true. A lock with not_known_count 0 means a room whose valve never tells its "
        "opening, or a circuit whose way cannot be read: the plugin cannot tell whether a "
        "valve is open. "
        "least_pause, in control, is the least pause after heating (once the plugin has turned "
        "heating off, nothing starts for a set number of minutes, frost calls and a circuit run "
        "by other automation, such as a tank's, included; a burn is never stopped and the hot "
        "water the boiler heats itself is never held): on (whether the setting is on); problem "
        "(true: the stored setting cannot be used, so the pause is off); minutes "
        "(the length set); waits, whether the pause is running now, so that "
        "no call would start the boiler (true, false, or null, not known "
        "— never read null as false); ends_at, when it ends (ISO time, null while it is not "
        "running). While it holds a call back the reason is least_pause. "
        "hold_last_valves, in control, keeps the last open valves open after heating until the "
        "boiler's pump stops, at most 20 minutes, and then closes them itself: on (whether the "
        "setting is on); can_act (false: in this installation it never holds a valve, whatever "
        "the setting; null: not known yet, Versatile Thermostat has told no room) with "
        "cannot_act_because: vt_older_than_14 (or not loaded), bypass (a bypass or low-loss header "
        "is ticked, so the water has a way), no_flame_signal (nothing tells that the boiler "
        "heated), no_fitting_valve (every room has one of these: a relay or a head that regulates "
        "itself; a thermostat of another kind than Versatile Thermostat's over climate with direct "
        "valve control; a circuit with a mixing valve the plugin runs, one the boiler mixes itself "
        "or one run by other automation; no circuit, or outside the boiler on purpose); held_count "
        "and held, the "
        "valves kept open now or being closed (room and valve null where not exposed), since "
        "when, closing (told to close, not read closed yet) and did_not_close (10 minutes after "
        "that: the radiator may stay warm); shut_late_count and shut_late: valves a late command "
        "of the plugin's may have shut after Versatile Thermostat had opened them (named only "
        "where exposed; the alarm 'A held valve did not close' tells them too): such a room may "
        "stay cold; not_held_count and not_held, while the setting is on: each valve Versatile "
        "Thermostat closed itself, with why the plugin did not keep it open the last time (cause, "
        "a code, and cause_text) and when (at), room and valve null where not exposed — most are "
        "normal, such as another valve open enough; not_trusted after a start or a saved setting "
        "ends with the next report of the room's thermometer. A room with a held valve does not "
        "call for heat, though its valve is open. "
        "zone_boiler_demand, in control, only where the plugin Zone Boiler Demand is set up (null: "
        "it is not): it decides zone by zone whether the boiler heats, in place of Versatile "
        "Thermostat's two thresholds: decides (false: it does not decide now, control or reason "
        "says why, and the thresholds do, but with control taken another plugin does, and with "
        "not_configured nobody may; null: it cannot be read), heat (its answer), reason (its own "
        "code), and for its zones that call by power the watts they ask for together "
        "(asked_power_w), from which they start the boiler (starts_from_w: Versatile "
        "Thermostat's power threshold, null: off or not known) and below which their call ends "
        "(ends_below_w); zones_counting, how many zones count. "
        "rooms_calling: how many rooms call for heat now; start_due_at: while Versatile "
        "Thermostat's central boiler waits out its activation delay, when it ends (ISO time, null "
        "while none runs); no_heat: the boiler gives the rooms no heat now (true, false, or null, "
        "not known), with no_heat_reason, its cause as a code with its text (VT's central boiler "
        "does not call, hot water, the boiler's fault, handed back, the outdoor cut-off, the "
        "boiler's own pause, too few valves, a small room waiting, a valve that cannot be read, "
        "or the least pause), and boiler_pauses (counted, or waiting_for_pump: the boiler's own "
        "pauses are told once its pump was seen running on after a burn; null: that switch is "
        "off). "
        "Use it for 'is the boiler heating?', 'why does control not run?', 'how hot is the "
        "water?', 'what is the pressure?'. "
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
            "gateway_health": _gateway_health(ask),
            "ignition_health": _ignition_health(ask),
        }


def _gateway_health(ask: Ask) -> dict[str, Any] | None:
    """W29: how often the boiler's interface restarted, as the page's card has it
    (``gateway_health.gateway_view``), its moments in Home Assistant's time; ``None`` where no
    restart indicator is followed."""
    group = gateway_view(ask.hass, ask.coordinator, dt_util.utcnow().timestamp())
    if group is None:
        return None
    facts = group["facts"]
    if facts is not None:
        facts = facts | {key: _time(facts[key]) for key in ("last_restart", "since")}
    return group | {"facts": facts, "notes": _notes_told(group["notes"])}


def _ignition_health(ask: Ask) -> dict[str, Any] | None:
    """W29.8: the boiler's own counts of failed ignitions and flame losses, as the page's card has
    them (``gateway_health.ignition_view``), their moments in Home Assistant's time; ``None``
    where neither is mapped."""
    group = ignition_view(ask.hass, ask.coordinator, dt_util.utcnow().timestamp())
    if group is None:
        return None
    readings = [
        reading | {"reported_at": _time(reading["reported_at"])} for reading in group["readings"]
    ]
    return group | {"readings": readings, "notes": _notes_told(group["notes"])}


def _notes_told(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A group's notes (W29) with their moments (``at``) in Home Assistant's time."""
    return [
        note | {"values": {k: _time(v) if k == "at" else v for k, v in note["values"].items()}}
        for note in notes
    ]


def _control(ask: Ask) -> dict[str, Any] | None:
    """Control as its entities show it; ``None`` where the plugin only watches the boiler."""
    control = ask.coordinator.control
    if control is None:
        return None
    status = control.status
    mode = status.mode.value
    no_heat = status.no_heat
    no_heat_reason = None if no_heat.reason is None else no_heat.reason.value
    demand = read_zone_boiler_demand(ask.hass)
    return {
        "on": status.enabled,
        "state": mode,
        "state_text": ask.state_text("sensor", "control_state", mode),
        "reasons": list(status.reasons),
        "reasons_text": [
            ask.text("sensor", "control_state", "reasons", code) for code in status.reasons
        ],
        # The reason "a blocker keeps control from running" says nothing without them.
        "blockers": list(status.blockers),
        "blockers_text": [
            ask.text("sensor", "control_state", "blockers", code) for code in status.blockers
        ],
        "latched_by": list(status.latched_by),
        "latched_by_text": [
            ask.text("sensor", "control_state", "latched_by", code) for code in status.latched_by
        ],
        "heat_call": status.boiler_called,
        "heat_call_reason": status.call_reason,
        "heat_call_reason_text": _call_reason_text(ask, status.call_reason, demand),
        # The owner, 2027-01-01: what Zone Boiler Demand says, where it is set up.
        "zone_boiler_demand": _demand_told(demand),
        "rooms_calling": status.demand_count,
        # When VT's activation delay for its central boiler ends while it runs, as the Heat call's
        # "Start due at" shows it (``activation_at``); ``None`` while none runs.
        "start_due_at": _moment(status.activation_at),
        # I12.9: "Gives no heat" — ``None`` while it cannot be told, control off included — and its
        # reason; W64: whether the boiler's own pauses count yet, ``None`` with the switch off and
        # while control is off.
        "no_heat": no_heat.on,
        "no_heat_reason": no_heat_reason,
        "no_heat_reason_text": ask.text("binary_sensor", "no_heat", "reason", no_heat_reason),
        "boiler_pauses": status.boiler_pauses,
        "boiler_pauses_text": ask.text(
            "binary_sensor", "no_heat", "boiler_pauses", status.boiler_pauses
        ),
        # W33: the outdoor cut-off, control on or off ("holding" while control does not control
        # reads "would hold").
        "outdoor_cutoff": _cutoff_now(ask, control),
        # W61: the limit of open valves, and whether heating is held by it, the cut-off or else.
        "valve_guard": _valve_guard_now(ask, control),
        # W4: the least pause after heating, and whether it runs now.
        "least_pause": _least_pause_now(control),
        # W9: the last valves held open until the boiler's pump stops, and those held now.
        "hold_last_valves": _hold_last_valves_now(ask, control),
        "water_asked": ask.temperature(status.target),
        "water_confirmed": ask.temperature(status.confirmed_setpoint),
        "curve_water_now": ask.temperature(
            curve_water_now(control.options, status.outdoor_effective)
        ),
        # I28.5: each circuit behind a mixing valve the plugin runs, as Control state shows it.
        "mixing_circuits": [_mixing_now(ask, item) for item in status.mixing],
        **_second_now(ask, status.second_circuit),
        # W32 (R8): whose water the boiler gives now.
        "water_source": _water_source(ask, status.water_source),
        # W32 (Q2): a warmer setpoint asked for once, to see whether the boiler follows, and the
        # boiler's own lowest water while it holds that above the setpoint asked for.
        "setpoint_probe": None
        if status.setpoint_probe is None
        else {
            "state": status.setpoint_probe,
            "text": ask.text("sensor", "control_state", "setpoint_probe", status.setpoint_probe),
            "value": ask.temperature(status.setpoint_probe_value),
        },
        "boiler_lowest_water": ask.temperature(status.boiler_lowest_water),
    }


def _call_reason_text(ask: Ask, reason: str | None, demand: DemandNow | None) -> str | None:
    """Why the boiler is not called, in words. Where Zone Boiler Demand decides and asks for no
    heat, the page's sentence that names it, in place of VT's thresholds."""
    if reason == CallReason.BELOW_THRESHOLD and demand is not None and demand.heat is False:
        said = ask.page_text("status.stands_zone_boiler_demand")
        if said is not None:
            return said
    return ask.text("binary_sensor", "boiler_called", "call_reason", reason)


def _demand_told(demand: DemandNow | None) -> dict[str, Any] | None:
    """What Zone Boiler Demand says of the boiler now; ``None`` where it is not set up. No zone is
    named: only how many count."""
    if demand is None:
        return None
    return {
        "decides": demand.decides,
        "heat": demand.heat,
        "control": demand.control,
        "reason": demand.reason,
        "asked_power_w": demand.asked_w,
        "starts_from_w": demand.start_w,
        "ends_below_w": demand.end_w,
        "zones_counting": demand.zones,
    }


def _water_source(ask: Ask, source: WaterSource | None) -> dict[str, Any] | None:
    """W32 (R8): whose water the boiler gives now, by names — why, the circuits (the main curve
    named as such, a circuit's floor rooms with water of their own as its underfloor), their
    rooms, and the rooms of which VT gives nothing, each only where its thermostat is exposed,
    the others counted; ``None`` where control does not say (no circuit has water of its own, or
    no water decided now)."""
    if source is None:
        return None
    circuits = _group_names(ask)
    named = set(source.rooms) | set(source.unknown_rooms)
    shown = {room for room in named if _exposed(ask.hass, ask.assistant, room)}
    hidden = len(named) - len(shown)
    return {
        "basis": source.basis.value,
        "basis_text": ask.text("sensor", "control_state", "water_basis", source.basis.value),
        "circuits": [circuits.get(group, group) for group in source.groups],
        "rooms": _rooms_told(ask, [room for room in source.rooms if room in shown]),
        "rooms_without_data_from_vt": _rooms_told(
            ask, [room for room in source.unknown_rooms if room in shown]
        ),
        **({"rooms_not_exposed": hidden} if hidden else {}),
    }


def _group_names(ask: Ask) -> dict[str, str | None]:
    """W32: the name of each group of water by its ID — the main curve named as such, a circuit's
    own, and "<circuit>: underfloor" for the floor rooms of a straight one with water of their
    own."""
    names = ask.coordinator.config.circuit_names
    underfloor = ask.page_text("emitter_underfloor", "underfloor")
    return (
        {circuit_group(circuit_id): name for circuit_id, name in names.items()}
        | {floor_group(circuit_id): f"{name}: {underfloor}" for circuit_id, name in names.items()}
        | {MAIN_GROUP: ask.page_text("water_source.main", "main curve")}
    )


def _room_water(ask: Ask, view: Mapping[str, Any]) -> dict[str, Any]:
    """W32 (R8): what a room's water follows, by the names the status tool's ``water_source``
    uses; no key where everyone in the house shares the main curve (``room_water_view``)."""
    waters = view.get("room_waters")
    if waters is None:
        return {}
    names = _group_names(ask)
    return {
        "water": [
            {"circuit": names.get(water["group"], water["group"]), "follows": water["choice"]}
            for water in waters
        ]
    }


def _cutoff_now(ask: Ask, control: Any) -> dict[str, Any]:
    """W33: the outdoor cut-off as Control state shows it — whether the option is on, its status
    with its text, whether it holds heating off now (``holding``) or would hold while control does
    not control (``would_hold``), since when it has had that status, the threshold and the band,
    and the outdoor value read with where it comes from (the curve's own); temperatures in Home
    Assistant's unit, the band as a difference. ``holding`` is the rule control's step applied
    (``ControlStatus.cutoff_holds``), as the binary sensor and the history read it. Before
    control's first step nothing is known yet: all but the option are empty."""
    status = control.status
    cutoff = status.cutoff
    option = control.options.loop.control.outdoor_cutoff
    option_on = option is not None and option.on
    if cutoff is None:
        return {
            "option_on": option_on,
            "status": None,
            "status_text": None,
            "holding": None,
            "would_hold": None,
            "since": None,
            "threshold": None,
            "band": None,
            "outdoor": None,
            "outdoor_source": None,
            "outdoor_source_text": None,
        }
    shown = cutoff_attributes(cutoff)
    return {
        "option_on": option_on,
        "status": cutoff.status.value,
        "status_text": ask.text("sensor", "control_state", "outdoor_cutoff", cutoff.status.value),
        "holding": status.cutoff_holds,
        "would_hold": cutoff.holding and not status.cutoff_holds,
        "since": shown["outdoor_cutoff_since"],
        "threshold": ask.temperature(cutoff.threshold),
        "band": ask.difference(cutoff.band, 1),
        "outdoor": ask.temperature(cutoff.value),
        "outdoor_source": None if cutoff.source is None else cutoff.source.value,
        "outdoor_source_text": (
            None
            if cutoff.source is None
            else ask.text("sensor", "control_state", "outdoor_source", cutoff.source.value)
        ),
    }


def _valve_guard_now(ask: Ask, control: Any) -> dict[str, Any]:
    """W61: the limit of open valves as "Heating held" shows it. ``held``: whether the plugin
    itself keeps the rooms' heat back now, whether or not VT calls — ``None`` while that is not
    known (before control's first step, after a failed one, while it waits for data), never
    false then — with its ``reason`` (the least pause after heating, too few valves open, a room
    too small to heat alone that waits for others (W66), a valve that cannot be read, the outdoor
    cut-off, or only valves the plugin holds open for the pump (W9) left to call) and its text.
    ``may_start``: whether VT's call would heat the rooms now (``None``: not known, or control does
    not set the heating). The sum of the openings, the sum a start needs and the one
    heating stops below are whole percent, ``None`` while the limit is off or not known.
    ``not_known``: the valves that cannot be read, counted as closed — each named where its
    entity is exposed to the assistant, else only counted in ``not_known_count`` —, and
    ``locked_rooms``: the rooms that cannot be served for it, named likewise where their thermostat
    is exposed, all counted in ``locked_rooms_count``; ``locked_circuits``: the circuits whose way
    cannot be read, by name, while the lock's alarm is on. ``small_rooms``: the rooms whose
    mark "too small to heat alone" counts now, named and counted likewise. ``heat_wanted``:
    whether anyone asks for the heat the hold keeps back (``None``: not known). ``status``: the
    guard's own word (free, opening, held, locked, small_rooms, invalid, off; ``None`` before
    control's first step). W67: ``limits_lifted_by``: the rooms that lift the limits now — near
    freezing, asking for heat, their own way not surely shut —, named where their thermostat is
    exposed, counted in ``limits_lifted_by_count``; ``None`` while the limit is off or not known.
    ``problem``: which stored value cannot be used, else ``None``. ``alarm_cannot_come_because``:
    what in this installation keeps the low-flow alarm from ever coming, as the settings' form
    says it. Nothing here says VT does not call: a hold of the plugin's is its own."""
    status = control.status
    option = control.options.loop.control.valve_guard
    guard = status.guard
    known = status.held_known
    followed = guard is not None and guard.start is not None
    lifted = control.limits_lifted_by
    reason = status.held.value if known and status.held is not None else None
    total = guard.told_pct if guard is not None and followed else None
    unread = guard.not_known if guard is not None and followed else None
    # The circuits whose way cannot be read are the lock alarm's (``status.lock``), told while on.
    circuits = () if status.lock is None else status.lock.circuits
    names = ask.coordinator.config.circuit_names
    return {
        "on": option is not None and option.on,
        "problem": control.options.valve_guard_problem,
        "status": None if guard is None else guard.status.value,
        "held": None if not known else status.held is not None,
        "reason": reason,
        "reason_text": ask.text("binary_sensor", "heating_held", "reason", reason),
        "heat_wanted": status.heat_wanted if known else None,
        "may_start": status.may_start if known else None,
        "openings_sum": shown_sum(total),
        "start_above": _percent(guard.start) if guard is not None and followed else None,
        "stop_below": _percent(guard.stop) if guard is not None and followed else None,
        "not_known_count": None if unread is None else len(unread),
        "not_known": None
        if unread is None
        else [
            _valve_name(ask, valve) for valve in unread if _exposed(ask.hass, ask.assistant, valve)
        ],
        "locked_rooms_count": None
        if guard is None or not followed
        else len(ask.coordinator.link.zone_names(guard.lock_rooms)),
        "locked_rooms": None
        if guard is None or not followed
        else _rooms_told(
            ask, [room for room in guard.lock_rooms if _exposed(ask.hass, ask.assistant, room)]
        ),
        "locked_circuits": None
        if guard is None or not followed
        else [names.get(circuit, circuit) for circuit in circuits],
        "small_rooms_count": None
        if guard is None or not followed
        else len(ask.coordinator.link.zone_names(guard.small_rooms)),
        "small_rooms": None
        if guard is None or not followed
        else _rooms_told(
            ask, [room for room in guard.small_rooms if _exposed(ask.hass, ask.assistant, room)]
        ),
        "limits_lifted_by_count": None
        if lifted is None or not followed
        else len(ask.coordinator.link.zone_names(lifted)),
        "limits_lifted_by": None
        if lifted is None or not followed
        else _rooms_told(ask, [room for room in lifted if _exposed(ask.hass, ask.assistant, room)]),
        "alarm_cannot_come_because": _alarm_cannot_come(ask),
    }


def _valves_and_relays(ask: Ask) -> tuple[RoomOpenings, ...]:
    """The rooms' valves and relays as they read now, those outside the boiler on purpose too, by
    the rooms the settings' form reads (``form_rooms``); while VT holds none, as it reloads, by
    those the running plugin knew."""
    if holds_thermostats(ask.hass):
        return form_rooms(ask.hass, ask.coordinator.config_entry.options)
    link, installation = ask.coordinator.link, ask.coordinator.config.installation
    return link.openings([*link.rooms(), *sorted(installation.outside_zones)])


def _alarm_cannot_come(ask: Ask) -> list[str]:
    """W67: what in this installation keeps the low-flow alarm from ever coming — with the hold
    "alarm only" it is the only guard —, by the settings' form's notes (``guard_notes``), read from
    the running installation, its rooms as the form reads them: ``bypass`` (the water always has a
    way; nothing else is said), ``no_pump_signal`` (neither a pump-running nor a
    central-heating-active signal is mapped),
    ``rooms_never_tell`` (a room whose devices tell no opening: the alarm cannot tell a shut way
    from one it cannot read) and ``no_hot_water_signal`` (a boiler with hot water and no signal of
    it). Empty where none applies."""
    coordinator = ask.coordinator
    if coordinator.config.installation.boiler.bypass:
        return ["bypass"]
    because = []
    signals = coordinator.config.signals
    if not any(signal in signals for signal in (Signal.PUMP_RUNNING, Signal.CH_ACTIVE)):
        because.append("no_pump_signal")
    rooms = _valves_and_relays(ask)
    handed_over = any_handed_over(ask.hass) and holds_thermostats(ask.hass)
    if handed_over and any(not room.tells for room in rooms):
        because.append("rooms_never_tell")
    if coordinator.config.monitor.monitor.has_dhw and Signal.DHW_ACTIVE not in signals:
        because.append("no_hot_water_signal")
    return because


def _least_pause_now(control: Any) -> dict[str, Any]:
    """W4: the least pause after heating. ``on``: the setting; ``problem``: a stored value that
    cannot be used, which leaves the pause off; ``minutes``: its length while it is on and usable;
    ``waits``: whether the pause runs now, so no call would start the boiler — ``False`` while the
    setting is off or unusable, ``None`` while it is not known (before control's first step, after
    a failed one, while it waits for data), never false then; ``ends_at``: when it ends, ISO 8601,
    ``None`` while it does not run."""
    status = control.status
    option = control.options.loop.control.least_pause
    problem = control.options.least_pause_problem
    on = option is not None and option.on
    usable = on and not problem
    until = status.pause_until
    return {
        "on": on,
        "problem": problem,
        "minutes": option.minutes if usable else None,
        "waits": (None if not status.held_known else until is not None) if usable else False,
        "ends_at": _moment(until) if usable else None,
    }


def _hold_last_valves_now(ask: Ask, control: Any) -> dict[str, Any]:
    """W9: the last valves held open until the boiler's pump stops. ``on``: the setting;
    ``can_act``: whether this installation lets it hold a valve, on or off — ``None`` while VT has
    told no room —, and ``cannot_act_because`` with each thing that stands in its way;
    ``held_count`` and ``held``: the valves held open now or still being closed, as "Valve held
    open" shows them, a valve and its room each named only where that entity is exposed to the
    assistant. ``shut_late``: the valves a late command of the plugin's may have shut after VT had
    opened them (the alarm "A held valve did not close"'s other finding), counted in
    ``shut_late_count``, named likewise: their rooms may stay cold. W68: ``not_held``: each valve
    VT closed itself, with why the plugin did not keep it open, the last time; counted in
    ``not_held_count``, named likewise; both ``None`` where the writer cannot say."""
    coordinator = ask.coordinator
    installation = coordinator.config.installation
    because = []
    if not vt_holds_valves(ask.hass):
        because.append("vt_older_than_14")
    if installation.boiler.bypass:
        because.append("bypass")
    if (
        Signal.FLAME not in coordinator.config.signals
        and control.options.write_path is not WritePath.RELAY
    ):
        because.append("no_flame_signal")
    rooms = _valves_and_relays(ask)
    told = any(room.tells for room in rooms) or (
        any_handed_over(ask.hass) and holds_thermostats(ask.hass)
    )
    fits = bool(rooms_to_hold(installation, rooms))
    if told and not fits:
        because.append("no_fitting_valve")
    shown = control.status.held_valves
    held = [valve for valve in shown.valves if valve.state != "left"]
    not_held = _not_held_now(ask)
    return {
        "on": control.options.loop.control.hold_last_valves,
        "can_act": False if because else True if fits else None,
        "cannot_act_because": because,
        "held_count": len(held),
        "held": [
            {
                "room": _room_told(ask, valve.room_id)
                if _exposed(ask.hass, ask.assistant, valve.room_id)
                else None,
                "valve": _valve_name(ask, valve.valve)
                if _exposed(ask.hass, ask.assistant, valve.valve)
                else None,
                "since": _moment(valve.since),
                "closing": valve.state == "closing",
                "did_not_close": valve.stuck,
            }
            for valve in held
        ],
        "shut_late_count": len(shown.shut_by_us),
        "shut_late": [
            {
                "room": _room_told(ask, room_id)
                if _exposed(ask.hass, ask.assistant, room_id)
                else None,
                "valve": _valve_name(ask, valve)
                if _exposed(ask.hass, ask.assistant, valve)
                else None,
            }
            for room_id, valve in shown.shut_by_us
        ],
        "not_held_count": None if not_held is None else len(not_held),
        "not_held": not_held,
    }


def _not_held_now(ask: Ask) -> list[dict[str, Any]] | None:
    """W68: each valve VT closed itself, with why the plugin did not keep it open, the last time;
    the valve and its room each named only where exposed. ``None`` where the writer cannot say.
    Never raises: the rest of the answer does not hang on it."""
    try:
        told = [
            {
                "room": _room_told(ask, kept.room_id)
                if _exposed(ask.hass, ask.assistant, kept.room_id)
                else None,
                "valve": _valve_name(ask, kept.valve)
                if _exposed(ask.hass, ask.assistant, kept.valve)
                else None,
                "cause": kept.cause.value,
                "cause_text": ask.page_text(f"journal.valve_not_held_{kept.cause.value}")
                # Most causes end a hold as they keep it from beginning: the journal's words.
                or ask.page_text(f"journal.valve_hold_end_{kept.cause.value}"),
                "at": _moment(kept.at),
            }
            for kept in ask.coordinator.valve_writer.not_held
        ]
    except Exception:
        text = "Could not read why valves were not kept open"
        read_failed(ask.hass, "valves_not_held", _LOGGER, text)
        return None
    read_worked(ask.hass, "valves_not_held")
    return told


def _valve_name(ask: Ask, entity_id: str) -> str:
    """A valve or relay as Home Assistant names it, as the lock's alarm names it; its ID where
    it has no name."""
    state = ask.hass.states.get(entity_id)
    return state.name if state is not None and state.name else entity_id


def _second_now(ask: Ask, item: Mapping[str, Any] | None) -> dict[str, Any]:
    """W32 (R6.3): the circuit the boiler mixes itself now, as Control state shows it, with the
    phase and the reason it was given back in words; nothing without one."""
    if item is None:
        return {}
    phase, fault = str(item["phase"]), item["fault"]
    return {
        "second_circuit": {
            "circuit": ask.coordinator.config.circuit_names.get(item["circuit"], item["circuit"]),
            "phase": phase,
            "phase_text": ask.page_text(f"second_circuit.phase_{phase}", phase),
            "target": ask.temperature(item["target"]),
            "read_back": ask.temperature(item["read_back"]),
            "given_back_for": fault,
            "given_back_for_text": _finding_text(ask, "alarm_second_circuit_lost", fault),
        }
    }


def _mixing_now(ask: Ask, item: Mapping[str, Any]) -> dict[str, Any]:
    """I28.5: a mixing valve the plugin runs now — its target and mixed water in Home
    Assistant's unit, what its drive last wrote (a temperature for a controller, a position in %
    for a valve), the drive's state, a safety close's cause and which rule holds the valve
    (W58, ``core.mixing.ValveRule``)."""
    target = item.get("drive") == "target"
    command = item.get("command")
    return {
        "circuit": ask.coordinator.config.circuit_names.get(item["circuit"], item["circuit"]),
        "drive": item.get("drive"),
        "target": ask.temperature(item.get("target")),
        "mixed_water": ask.temperature(item.get("mixed_water")),
        "command": ask.temperature(command) if target else command,
        "command_unit": ask.system if target else "%",
        "state": item.get("state"),
        "safety_closed": item.get("safety"),
        "valve_not_closing": item.get("valve_not_closing"),
        "rule": item.get("rule"),
    }


class AlarmsTool(ReadTool):
    name = f"{DOMAIN}__alarms"
    title = "Boiler alarms"
    description = (
        "The boiler's alarms and warnings on now, as Smart Boiler for Versatile Thermostat "
        "judges them — each with its name, level, what it means, why it is held or what it "
        "found, its limit, since when, and its evidence where kept —, the alarms that cannot be "
        "judged now, each with the reason where known, and the check points (boiler link, signals, "
        "boiler fault, water pressure, control with what blocks it, boiler diagnosis), each fine, "
        "a problem, not known, off or not set up; outdoor, "
        "only under the warning that Versatile Thermostat gets nothing new from its outdoor "
        "sensor: the silent sensors, since when, and the rooms whose heat it has cut so far; "
        "repairs: the plugin's open repairs in Home Assistant (Settings, Repairs) that the user "
        "has not dismissed — each with its key, its title, its severity (critical, error, "
        "warning) and since when; a name in a title (a room, a zone, a circuit, a sensor or "
        "another entity) is shown as '…', so a title such as 'a valve may have been left open', "
        "'rooms have waited an hour' or 'a room is near freezing' says what is wrong, not where; "
        "null: the repairs could not be read. Use "
        "it for 'is anything wrong with the boiler?'. The monitor's alarms only inform."
    )
    issue_texts = True

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        view = alarms_view(ask.hass, ask.coordinator)
        units = {f"alarm_{kind.value}": unit for kind, (unit, _d) in ALARM_LIMIT_UNITS.items()}
        judged = {} if ask.data is None else ask.data.alarms
        reasons = {f"alarm_{kind.value}": alarm.reason for kind, alarm in judged.items()}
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
                    **({"outdoor": _outdoor_silent(ask)} if key == OUTDOOR_SILENT else {}),
                }
            )
        return {
            "temperature_unit": ask.system,
            "alarms": alarms,
            # Why, as its entity says it — none for one that gives no reason. I31.10: a trend
            # short of samples says which window lacks how many.
            "cannot_be_judged": [
                {
                    "key": key,
                    "name": ask.name("binary_sensor", key),
                    "reason": reasons.get(key),
                    "reason_text": ask.text("binary_sensor", key, "reason", reasons.get(key)),
                }
                | ({"short_of": short} if (short := view["shortfalls"].get(key)) else {})
                for key in view["unknown"]
            ],
            "checks": [_check(ask, check) for check in view["checks"]],
            "repairs": _repairs(ask),
        }


# W67: the placeholders of a repair's title that hold a number, a temperature or a time; any other
# — a room, a zone, a circuit, a sensor or another entity, and anything not known — is shown as "…".
_TITLE_VALUES = frozenset(
    {"maximum", "threshold", "until", "minutes", "value", "limit", "change", "count", "sum"}
)
_ELLIPSIS = "…"


def _repair_title(ask: Ask, key: str, placeholders: Mapping[str, Any] | None) -> str | None:
    """A repair's title in Home Assistant's language, its placeholders put in: a number, a
    temperature or a time as it is, a name — of a room, a zone, a circuit, an entity — as "…".
    ``None`` where the language has no text for it."""
    text = ask.issues.get(f"component.{DOMAIN}.issues.{key}.title")
    if text is None:
        return None
    shown = placeholders or {}

    def put(found: re.Match[str]) -> str:
        name = found.group(1)
        return str(shown.get(name, _ELLIPSIS)) if name in _TITLE_VALUES else _ELLIPSIS

    return re.sub(r"\{([A-Za-z0-9_]+)\}", put, text)


def _repairs(ask: Ask) -> list[dict[str, Any]] | None:
    """W67: this integration's open repairs in Home Assistant's issue registry that the user has
    not dismissed, oldest first: its key (the text's), its title with no name in it, its severity
    and since when. Home Assistant gives a persistent repair's severity back as plain text after a
    restart, until the plugin raises it again: read alike. What cannot be told of one repair is
    ``None`` there, and the others stand; ``None`` where the registry cannot be read: nothing
    raises."""
    try:
        entry_id = ask.coordinator.config_entry.entry_id
        found = [
            issue
            for issue in ir.async_get(ask.hass).issues.values()
            if issue.domain == DOMAIN
            and issue.active
            and issue.dismissed_version is None
            and issue.config_entry_id in (None, entry_id)
        ]
        found.sort(key=lambda issue: (issue.created, issue.issue_id))
        told = [_repair(ask, issue) for issue in found]
    except Exception:
        read_failed(ask.hass, "repairs", _LOGGER, "The plugin's repairs could not be read")
        return None
    read_worked(ask.hass, "repairs")
    if all(one["title"] is not None for one in told):
        read_worked(ask.hass, "repair_titles")
    return told


def _repair(ask: Ask, issue: ir.IssueEntry) -> dict[str, Any]:
    """One open repair told; its title ``None`` where its text cannot be put together."""
    key = issue.translation_key or issue.issue_id
    try:
        title = _repair_title(ask, key, issue.translation_placeholders)
    except Exception:
        text = "The title of the repair %s could not be read"
        read_failed(ask.hass, "repair_titles", _LOGGER, text, key)
        title = None
    return {
        "key": key,
        "title": title,
        # An enum of texts, or the plain text of one loaded from Home Assistant's store.
        "severity": None if issue.severity is None else str(issue.severity),
        "since": _time(issue.created.timestamp()),
    }


def _outdoor_silent(ask: Ask) -> dict[str, Any]:
    """W21: what the warning about VT's outdoor sensor found, as its entity's attributes have it:
    the sensors, an ID only where it is exposed; since when they are silent; the rooms VT has cut
    so far, each by its own VT thermostat's name and only where that is exposed, the others
    counted."""
    finding = ask.coordinator.outdoor_finding
    sensors = () if finding is None else finding.sensors
    held = () if finding is None else finding.held
    told = [room for room in held if _exposed(ask.hass, ask.assistant, room)]
    hidden = len(held) - len(told)
    return {
        "sensors": [_entity_told(ask, sensor) for sensor in sensors],
        "silent_since": None if finding is None else _time(finding.since),
        "rooms_cut": [ask.coordinator.link.thermostat_name(room) for room in told],
        **({"rooms_not_exposed": hidden} if hidden else {}),
    }


def _check(ask: Ask, check: dict[str, Any]) -> dict[str, Any]:
    """A check point with its name, its state and its codes in Home Assistant's language."""
    key, codes = check["key"], check["codes"]
    if key in ("link", "signals", "boiler_fault"):
        texts = [ask.text("binary_sensor", "connection", "problems", code) for code in codes]
    elif key == "pressure":
        texts = [ask.name("binary_sensor", code) for code in codes]
    elif key == "control":  # its mode, then what keeps it from controlling
        kept_by = "latched_by" if codes[:1] == [ControlMode.HANDED_BACK.value] else "blockers"
        texts = [ask.state_text("sensor", "control_state", code) for code in codes[:1]] + [
            ask.text("sensor", "control_state", kept_by, code) for code in codes[1:]
        ]
    else:  # the verdict, then the problems it found by their reason's words (I31.2)
        texts = [ask.state_text("sensor", "verdict", code) for code in codes[:1]] + [
            ask.text("sensor", "verdict", "reasons", code) for code in codes[1:]
        ]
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
        "control set, control taking or handing back the boiler, the limit of open valves "
        "keeping wanted heat back (valves_held, with its cause, the sum of the openings as "
        "value and the sum a start needs as threshold, in percent, dated when it began and told "
        "after it has held two minutes, and once more where its cause changes and the new one "
        "has stood two minutes; the cause small_rooms — a room too small to heat alone waited "
        "for other rooms — only after 30 minutes, and without the sums; "
        "valves_held_end, once, with how long it held, duration_s, and its cause as valves_held "
        "has it, with cause_text in words; at most 24 a day "
        "are kept — this is the plugin's own limit, never 'VT does not call'; the least pause "
        "after heating is never journaled, so no entry tells it, the status tool does), "
        "a valve kept open for the boiler's pump (valve_hold) and the end of that with its cause "
        "(valve_hold_end), the room named only where its thermostat is exposed, "
        "alarms raised, changed and cleared with their evidence, settings saved with each field "
        "they changed, before and after (an entity named only where it is exposed to this "
        "assistant; a list of rooms with their names beside, before_names and after_names, in the "
        "same order, null for a room not exposed; the MQTT topics only as changed). Use it for "
        "'why did the boiler stop?', "
        "'what happened last night?', 'what did the last settings save change?'. Give hours to "
        "look back (default 24, at most 168) and a limit on the entries told (default 50, at "
        "most 200); left_out counts the older ones in the window not told. Temperatures in "
        "temperature_unit; the hold of "
        "VT's off in seconds (value_s, previous_s); the limit of open valves' sums in percent."
    )
    settings_texts = True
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
_CUTOFF_KINDS = frozenset({"cutoff_start", "cutoff_end"})
# W34: a measured building value reset, and the reset undone (``core.journal.Kind``).
_BUILDING_KINDS = frozenset({"building_reset", "building_restored"})
# W61: the limit of open valves began to hold heating back, and let go: one set of cause texts.
_VALVES_HELD_KINDS = frozenset({"valves_held", "valves_held_end"})
# W9: a valve held open for the boiler's pump, and its end, each about a room.
_VALVE_HOLD_KINDS = frozenset({"valve_hold", "valve_hold_end"})
# The journal's kinds whose value and the one before are a temperature (°C as kept) — the water,
# or the outdoor value the cut-off acted on (W33, its threshold too) —, and the one whose are
# seconds — the hold of VT's "off" (I26.2): never a temperature, whatever Home Assistant's unit.
# Every kind whose page text names a value is in one of the two (a test checks).
JOURNAL_WATER_KINDS = frozenset(
    {"water", "circuit_need", "circuit_need_end", "mixing_target", "cutoff_start", "cutoff_end"}
)
JOURNAL_SECONDS_KINDS = frozenset({"vt_off_hold"})
# W61: the limit of open valves — its value and threshold are sums of openings in percent, never
# temperatures, whatever Home Assistant's unit.
JOURNAL_PERCENT_KINDS = frozenset({"valves_held", "valves_held_end"})


def _percent(value: Any) -> float | None:
    """A journaled sum of openings in percent; anything that is no finite number unknown."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _seconds(value: Any) -> float | None:
    """A journaled length of time in whole seconds; anything that is no finite number unknown."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(round(value))


def _entry(ask: Ask, stored: Mapping[str, Any]) -> dict[str, Any]:
    """A journal entry told: its time, its kind in the page's words, and what it carries, each
    code with its text — the water in Home Assistant's unit, the hold of VT's "off" in seconds
    (``value_s``, ``previous_s``), as the page tells it."""
    kind: str = stored["kind"]
    subject, level, cause = stored.get("subject"), stored.get("level"), stored.get("cause")
    seconds = kind in JOURNAL_SECONDS_KINDS
    percent = kind in JOURNAL_PERCENT_KINDS
    # W34: a reset's value is the heat loss's, kW per degree, or the heating threshold's, a
    # temperature: only the second follows Home Assistant's temperature unit as a temperature.
    loss = kind in _BUILDING_KINDS and subject == ParameterKey.LOSS_COEFFICIENT.value
    if seconds:
        value, previous = _seconds(stored.get("value")), _seconds(stored.get("previous"))
    elif percent:
        value, previous = _percent(stored.get("value")), None
    elif loss:
        value = _value_told(ask, stored.get("value"), "kW/K", digits=3)
        previous = None
    else:
        value = ask.temperature(stored.get("value"))
        previous = ask.temperature(stored.get("previous"))
    told: dict[str, Any] = {"time": _time(stored["at"]), "kind": kind}

    def degrees(found: float | None) -> str:
        if found is None:
            return "?"
        if seconds:
            text = ask.page_text("why.duration_s") or "{s} s"
            return text.replace("{s}", f"{found:g}")
        if percent:
            return f"{found:g} %"
        return f"{found:g} {ask.system}"

    if seconds:
        # I26.2, as the page: none told, followed at once (0), or held so long.
        key = (
            "journal.vt_off_hold_plain"
            if value is None
            else "journal.vt_off_hold_at_once"
            if value == 0
            else "journal.vt_off_hold"
        )
    elif kind in ("water", "mixing_target"):
        # The first value journaled has none before it: "set to", never "(was ?)" (I28.5).
        key = f"journal.{kind}_first" if previous is None else f"journal.{kind}"
    elif kind == "alarm_on":
        key = f"journal.raised_{level if level == 'warning' else 'alarm'}"
    elif kind == "alarm_changed":
        key = "journal.changed_plain"
    elif kind == "alarm_off":
        key = "journal.cleared"
    else:
        key = f"journal.{kind}"
    text = ask.page_text(key) or kind
    if kind in _BUILDING_KINDS:
        # W34: these texts name the value reset or restored, as on the page; what it was is told
        # beside them, in ``value``.
        about = ask.page_text(f"journal.building_of.{subject}") or ask.page_text(
            "journal.building_unknown"
        )
        text = text.replace("{value}", about or str(subject))
    # W33: the cut-off's threshold, °C as kept (its page text may name it as {threshold}).
    threshold = (
        _percent(stored.get("threshold")) if percent else ask.temperature(stored.get("threshold"))
    )
    told["text"] = (
        text.replace("{value}", degrees(value))
        .replace("{previous}", degrees(previous))
        .replace("{threshold}", degrees(threshold))
    )
    reasons: list[str] = list(stored.get("reasons", []))
    if reasons:
        told["reasons"] = reasons
        told["reasons_text"] = [_reason_text(ask, kind, subject, code) for code in reasons]
    if seconds:
        if value is not None:
            told["value_s"] = value
        if previous is not None:
            told["previous_s"] = previous
            was = ask.page_text("journal.vt_off_hold_was") or "{previous}"
            told["previous_text"] = was.replace("{previous}", degrees(previous))
    else:
        if value is not None:
            told["value"] = value
        if previous is not None:
            told["previous"] = previous
    if threshold is not None:
        told["threshold"] = threshold
    if kind in _VALVE_HOLD_KINDS:
        # W9: the subject is a room, which only an exposed thermostat may name.
        if subject is not None and _exposed(ask.hass, ask.assistant, subject):
            told["subject"] = subject
            told["subject_name"] = _room_told(ask, subject)
    elif subject is not None:
        told["subject"] = subject
        if kind in _ALARM_KINDS:
            told["subject_name"] = ask.name("binary_sensor", subject)
            told["about"] = ask.page_text(f"journal.about_{subject}")
        elif kind in _BUILDING_KINDS:
            told["subject_name"] = ask.name("sensor", subject)
    if kind in _BUILDING_KINDS:
        # W34: whether a person pressed or an automation — never who: no user ID leaves here.
        told["by"] = "person" if stored.get("by_person") else "automation"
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
            # The limit's start and its end share the causes' texts (``journal-view.ts``).
            else f"journal.valves_held_{cause}"
            if kind in _VALVES_HELD_KINDS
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
    changes = stored.get("changes")
    if isinstance(changes, list) and changes:  # I22.19: what a settings save changed
        told["changes"] = [_change(ask, change) for change in changes if isinstance(change, dict)]
    return told


def _reason_text(ask: Ask, kind: str, subject: str | None, code: str) -> str | None:
    """A journal entry's reason in Home Assistant's language, by what the entry is."""
    if kind == "call_off":
        return ask.text("binary_sensor", "boiler_called", "call_reason", code)
    if kind == "settings":
        return ask.page_text(f"journal.section_{code}", code)
    if kind in _CUTOFF_KINDS:  # W33: the outdoor value's source, as Control state names it
        return ask.text("sensor", "control_state", "outdoor_source", code)
    if kind in _ALARM_KINDS:
        return _finding_text(ask, subject, code)
    if kind in JOURNAL_SECONDS_KINDS:  # I26.2: the rule the hold follows, in the page's words
        return ask.page_text(f"journal.vt_off_hold_{code}", code)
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
            if (measuring := _measuring(ask, reason["detail"])) is not None:
                told["measuring"] = measuring
        if "cause" in reason:
            told["cause_text"] = ask.text("sensor", "verdict", "cause", reason["cause"])
        reasons.append(told)
    return {
        "state": state,
        "state_text": ask.state_text("sensor", "verdict", state),
        "reasons": reasons,
        "provisional": attributes["provisional"],
        # I22.10, I22.14: which method the starts use, why the diagnosis is provisional, and the
        # kept days read back from before monitoring began.
        "starts_method": attributes.get("starts_method"),
        "provisional_cause": attributes.get("provisional_cause"),
        "days_read_back": attributes.get("days_read_back"),
        "heating_days": attributes["heating_days"],
        "days_under_control": attributes["days_under_control"],
        "monitoring_since": attributes["monitoring_since"],
        "sizing": attributes["sizing"],
    }


# The details of the load check that wait for the house to be measured, with the values each waits
# for (``LoadMissing``), as the page's card knows them.
_HOUSE_WAITS: dict[str, tuple[ParameterKey, ...]] = {
    LoadMissing.HOUSE: (ParameterKey.LOSS_COEFFICIENT, ParameterKey.HEATING_THRESHOLD),
    LoadMissing.HEAT_LOSS: (ParameterKey.LOSS_COEFFICIENT,),
    LoadMissing.HEATING_THRESHOLD: (ParameterKey.HEATING_THRESHOLD,),
}


def _measuring(ask: Ask, detail: str) -> dict[str, Any] | None:
    """How far the measuring has got that the check of the mild days waits for, as the page's card
    tells it: of two values the one with the fewer heating days. ``None`` where the check waits
    for something else, or before the first analysis."""
    early = {} if ask.data is None else ask.data.early
    values = [early[key] for key in _HOUSE_WAITS.get(detail, ()) if key in early]
    if not values:
        return None
    slowest = min(values, key=lambda value: value.days)
    return {
        "heating_days": slowest.days,
        "heating_days_needed": MIN_KNOWN_DAYS,
        "outdoor_spread": ask.difference(slowest.spread, 1),
        "outdoor_spread_needed": ask.difference(MIN_OUTDOOR_SPREAD_K, 1),
        "outdoor_spread_unit": shown_unit("K", ask.system),
        "waits_for": slowest.waits_for.value,
    }


class AnalysesTool(ReadTool):
    name = f"{DOMAIN}__analyses"
    title = "Boiler analyses"
    description = (
        "The boiler over weeks and months, as Smart Boiler for Versatile Thermostat's page shows "
        "it on its tab Analyses. burner_starts: the heating starts (without hot water) of each of "
        "the last 28 days, today left out — data: whole, part (the flame was not known for part "
        "of the day, so there may have been more starts) or none (no data, never 0 starts) —, "
        "their means over the last 7 days, the 7 before and all days, each with the mean outdoor "
        "temperature, as the weather alone changes the number of starts, and by_hour, the mean "
        "starts of each clock hour from 00 to 23; a mean needs 4 whole days, else null. "
        "energy_signature: heating gas a day against the outdoor temperature, over every day kept, "
        "up to a year, not the last weeks alone: for the days the plugin only watched the boiler "
        "(observing) and those it controlled it (control). Each group: days, its heating days "
        "with gas; its line where there is one, else the reason (too_few_days, too_little_spread "
        "of outdoor temperatures, not_heating, too_scattered). comparison: the gas of both at one "
        "outdoor temperature and the change under control in percent (negative: less gas), with "
        "its likely range; only with difference_shown true is it a difference the days can show; "
        "null: a line is missing, or the two saw no outdoor temperature in common — nothing can "
        "be said of a saving, which is not the same as none. gas_unit null: the unit is not known, "
        "do not assume m³. gas_source: meter, modulation (an estimate), none (nothing set up), "
        "off, not_offered (this boiler has no gas); days_left_out: days of another gas source. "
        "Use it for 'does the boiler start more often than last week?', 'at what hours "
        "does it start most?', 'does the control save gas?'. Temperatures in temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        starts = recent_starts(
            ask.coordinator.daily.values(),
            dt_util.now().date(),
            dt_util.get_default_time_zone(),
        )
        signature = signature_in_use(ask.coordinator)
        return {
            "temperature_unit": ask.system,
            "burner_starts": {
                "days": [
                    {
                        "date": found.day.isoformat(),
                        "starts": found.starts,
                        "data": found.data,
                        "outdoor": ask.temperature(found.outdoor),
                    }
                    for found in starts.days
                ],
                "last_7_days": _starts_mean(ask, starts.last_week),
                "week_before": _starts_mean(ask, starts.week_before),
                "all_days": _starts_mean(ask, starts.all_days),
                "by_hour": [_round(mean, 2) for mean in starts.hours],
            },
            "energy_signature": {
                "gas_source": gas_source(ask.coordinator.config),
                "gas_unit": gas_meter_unit(ask.hass, ask.coordinator),
                "observing": _signature_group(ask, signature.observing),
                "control": _signature_group(ask, signature.control),
                "comparison": _signature_change(ask, signature.comparison),
                "days_left_out": signature.left_out,
                "days_needed": MIN_FIT_DAYS,
                "outdoor_spread_needed": ask.difference(MIN_OUTDOOR_SPREAD_K),
            },
        }


def _starts_mean(ask: Ask, mean: StartsMean) -> dict[str, Any]:
    return {
        "whole_days": mean.whole_days,
        "starts_a_day": _round(mean.starts, 2),
        "outdoor": ask.temperature(mean.outdoor),
    }


def _signature_group(ask: Ask, group: SignatureFit) -> dict[str, Any]:
    """One group of the energy signature: its line told by its two ends, so that no slope per
    degree has to be turned into another unit."""
    line = group.line
    return {
        "days": group.days,
        "outdoor_spread": ask.difference(group.spread),
        "reason": None if group.reason is None else group.reason.value,
        "line": None
        if line is None
        else {
            "days": line.days,
            "outdoor_from": ask.temperature(line.low),
            "outdoor_to": ask.temperature(line.high),
            "gas_a_day_at_from": _round(line.at(line.low), 2),
            "gas_a_day_at_to": _round(line.at(line.high), 2),
            "gas_ends_at": ask.temperature(line.balance),
            "r_squared": _round(line.r_squared, 2),
        },
    }


def _signature_change(ask: Ask, compared: Comparison | None) -> dict[str, Any] | None:
    """Both groups' gas at one outdoor temperature, and the change under control in percent: no
    less than all of it, as the page caps it."""
    if compared is None:
        return None

    def percent(share: float | None) -> float | None:
        return None if share is None else _round(max(share, -1.0) * 100.0, 1)

    return {
        "outdoor": ask.temperature(compared.outdoor),
        "observing_gas_a_day": _round(compared.observing, 2),
        "control_gas_a_day": _round(compared.control, 2),
        "change_percent": percent(compared.change),
        "change_percent_low": percent(compared.change_low),
        "change_percent_high": percent(compared.change_high),
        "difference_shown": compared.shown,
    }


class HeatingCurveTool(ReadTool):
    name = f"{DOMAIN}__heating_curve"
    title = "Heating curve"
    description = (
        "Smart Boiler for Versatile Thermostat's heating curve, which sets the boiler's water "
        "temperature from the outdoor temperature: its slope and shift, the water it gives now "
        "and the outdoor temperature used, the lowest and highest water, whether it drives the "
        "boiler now, and the suggested minimum flow temperature for mild days with its evidence; "
        "and each circuit behind a mixing valve the plugin runs: its own fixed water or curve, its "
        "highest water, its water now and its excess — the boiler gives at least that water plus "
        "the excess while the circuit heats; and own_water: each other circuit, or a circuit's "
        "floor rooms, whose water the user chose by itself (the main curve, a curve of its own or "
        "a fixed temperature), told the same way. "
        "Use it for 'how is the heating curve set?'. set false: control sets no water here "
        "(not set up, or a relay switching the boiler). Temperatures and the shift in "
        "temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        # I22 (the owner's decision of 2026-12-08): the comfort correction is not offered, and
        # the tool says nothing of it.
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
                }
            )
        told["mild_days_lowest_water"] = _suggestion(ask)
        told["mixing_circuits"] = [] if control is None else _mixing_curves(ask, control)
        told["own_water"] = [] if control is None else _own_water(ask, control)
        return told


def _own_water(ask: Ask, control: Any) -> list[dict[str, Any]]:
    """W32: each other circuit, or a circuit's floor rooms, with an answer of its own about its
    water — what it follows, its fixed water or its curve's slope and shift, its highest water,
    and the excess before its mixer (``None`` without one)."""
    names = _group_names(ask)
    return [
        {
            "circuit": names.get(group.group_id, group.group_id),
            "follows": group.choice.value,
            "fixed_water": ask.temperature(group.fixed),
            "slope": None if group.curve is None else round(slope_of(group.curve), 2),
            "shift": None if group.curve is None else ask.difference(group.curve.offset),
            "highest_water": ask.temperature(group.highest),
            "excess": ask.difference(group.excess if group.takes_excess else None),
        }
        for group in control.options.loop.control.own_water
    ]


def _mixing_curves(ask: Ask, control: Any) -> list[dict[str, Any]]:
    """I28.5: each circuit behind a mixing valve the plugin runs — what its water follows, its
    fixed temperature or its curve's slope and shift, its highest water, its water now, and the
    excess: how much warmer the boiler's water is kept while the circuit counts as heating."""
    now = {item["circuit"]: item for item in control.status.mixing}
    found: list[dict[str, Any]] = []
    for circuit in control.options.loop.control.mixing:
        curve = circuit.curve
        found.append(
            {
                "circuit": ask.coordinator.config.circuit_names.get(
                    circuit.circuit_id, circuit.circuit_id
                ),
                "follows": circuit.target_mode.value,
                "fixed_water": ask.temperature(circuit.fixed),
                "slope": None if curve is None else round(slope_of(curve), 2),
                "shift": None if curve is None else ask.difference(curve.offset),
                "highest_water": ask.temperature(circuit.maximum),
                "water_now": ask.temperature(now.get(circuit.circuit_id, {}).get("target")),
                "excess": ask.difference(circuit.excess),
            }
        )
    return found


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


def _drives(ask: Ask, entity_id: str, role: str) -> dict[str, Any]:
    """The thermostats a parent drives, by their names, only the exposed ones — the others are
    counted, as in :func:`_water_source`; nothing for a thermostat of another role."""
    link = ask.coordinator.link
    children = link.children(entity_id) if role == ThermostatRole.PARENT.value else []
    told = [child for child in children if _exposed(ask.hass, ask.assistant, child)]
    hidden = len(children) - len(told)
    return {
        "drives": [link.thermostat_name(child) for child in told],
        **({"drives_not_exposed": hidden} if hidden else {}),
    }


class RoomsTool(ReadTool):
    name = f"{DOMAIN}__rooms"
    title = "Rooms and the boiler"
    description = (
        "Each Versatile Thermostat thermostat exposed to this assistant, as Smart Boiler for "
        "Versatile Thermostat sees it for the boiler: its role (room: counted by VT's central "
        "boiler; parent: over other thermostats, which drives names, drives_not_exposed counting "
        "those not exposed to this assistant; outside: not counted), whether it calls for "
        "heat now, its heating circuits and whether it is the room that needs heat most there, "
        "its shortfall below its setpoint (negative above it), and its window; held_open: the "
        "plugin keeps a valve of the room open for the boiler's pump, or is closing it itself, so "
        "that valve is open though the room does not call (null: not known); water, only where "
        "a circuit has water of its own: what the room's water follows (main_curve, own_curve or "
        "fixed) — whose water the boiler gives now is the boiler status tool's water_source. "
        "While the limit of open valves holds heating (the status tool's valve_guard), two "
        "settings of each room that the boiler counts: too_small_to_heat_alone (the user marked "
        "it, so alone it does not start the boiler but waits for other rooms' valves) and "
        "limits_ignored_near_freezing (true unless the user listed it as a room that keeps the "
        "limits near freezing; a room that is always cold should); both null where the limit "
        "does not hold heating. near_freezing: the room is below 7 °C, or was and is not yet "
        "9 °C — null where the plugin does not follow it, and where the room's temperature has "
        "not been known for an hour: it may be cold. can_call_alone: whether the room "
        "starts Versatile Thermostat's central boiler by itself, as the thresholds tile tells it "
        "(yes; from: from a share of its demand, can_call_alone_from_percent; above; never: it "
        "waits for other rooms; only_with_others: the user marked it as too small to heat alone; "
        "unknown: the thresholds are not picked or cannot be read; null: Zone Boiler Demand "
        "decides, or the plugin does not control the boiler). Use "
        "it for 'which room keeps the boiler on?'. Temperatures in temperature_unit."
    )

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        link = ask.coordinator.link
        states = _hold_states(ask)
        limits = _room_limits(ask)
        near = _near_freezing(ask)
        alone = _calls_alone(ask)
        rooms = []
        for entity_id in link.thermostats():
            if not _exposed(ask.hass, ask.assistant, entity_id):
                continue  # nothing of a thermostat not exposed is read or told
            view = thermostat_view(ask.coordinator, entity_id)
            window = view["window"]
            counted = limits is not None and view["role"] == ThermostatRole.ROOM.value
            call = None if alone is None else alone.get(entity_id)
            rooms.append(
                {
                    "name": link.thermostat_name(entity_id),
                    "room": _room_told(ask, entity_id),
                    "entity_id": entity_id,
                    "role": view["role"],
                    "calling": view["calling"],
                    "held_open": _held_open(states, entity_id, view["role"]),
                    "circuits": [
                        {"name": circuit["name"], "needs_heat_most": circuit["critical"]}
                        for circuit in view["circuits"]
                    ],
                    "needs_heat_most": view["critical"],
                    **_room_water(ask, view),
                    "shortfall": ask.difference(view["deficit"]),
                    "window": window,
                    "window_text": None
                    if window is None
                    else ask.page_text(f"dashboard.widget.room.window_{window}", window),
                    "outside_on_purpose": view["on_purpose"],
                    **_drives(ask, entity_id, view["role"]),
                    "too_small_to_heat_alone": (
                        entity_id in limits.small if limits is not None and counted else None
                    ),
                    "limits_ignored_near_freezing": (
                        entity_id not in limits.frost_kept
                        if limits is not None and counted
                        else None
                    ),
                    "near_freezing": near.get(entity_id) if counted else None,
                    **_called_alone(call),
                }
            )
        return {"temperature_unit": ask.system, "rooms": rooms}


@dataclass(frozen=True, slots=True)
class _RoomLimits:
    """W67: the two lists of "Rooms and limits" as control reads them, while the limit of open
    valves holds heating: the rooms marked as too small to heat alone, and the rooms that keep the
    limits near freezing."""

    small: frozenset[str]
    frost_kept: frozenset[str]


def _room_limits(ask: Ask) -> _RoomLimits | None:
    """The room lists while the limit of open valves holds heating — on, its stored values usable,
    control set up and not only handing back; ``None`` otherwise: no room has them then."""
    control = ask.coordinator.control
    if control is None or control.hand_back_only:
        return None
    guard = control.options.loop.control.valve_guard
    if guard is None or not guard.on or control.options.valve_guard_problem is not None:
        return None
    return _RoomLimits(frozenset(guard.small_rooms), frozenset(guard.frost_kept))


def _near_freezing(ask: Ask) -> dict[str, bool | None]:
    """W67: whether each room is near freezing now, ``None`` without a real reading of the last
    hour; empty where control is not set up or the limit does not hold heating: none is followed
    then."""
    control = ask.coordinator.control
    if control is None or _room_limits(ask) is None:
        return {}
    return control.near_freezing_told(dt_util.utcnow().timestamp())


# W66: the room is marked, so the mark answers in place of the thresholds.
ONLY_WITH_OTHERS = "only_with_others"


def _called_alone(call: Mapping[str, Any] | None) -> dict[str, Any]:
    """One room's answer of ``_calls_alone`` as the thresholds tile shows it: a room the user
    marked as too small to heat alone only with others, whatever share of its demand VT would call
    from."""
    if call is None:
        return {"can_call_alone": None, "can_call_alone_from_percent": None}
    if call["marked"] and call["answer"] != CallAnswer.UNKNOWN.value:
        return {"can_call_alone": ONLY_WITH_OTHERS, "can_call_alone_from_percent": None}
    return {"can_call_alone": call["answer"], "can_call_alone_from_percent": call["from_percent"]}


def _calls_alone(ask: Ask) -> dict[str, Mapping[str, Any]] | None:
    """I16.3: whether each room calls the boiler by itself, by room, as the thresholds tile tells
    it (``zones_call_view``: the answer yes, from, above, never or unknown, and the share of its
    demand it calls from); ``None`` without control. Never raises."""
    try:
        picked = picked_vt_thresholds(ask.coordinator.config_entry.options)
        if picked is None:
            return None
        zones = zones_call_view(ask.coordinator, picked)["zones"]
        found = {str(zone["entity_id"]): zone for zone in zones}
    except Exception:
        text = "Whether the rooms call the boiler alone could not be told"
        read_failed(ask.hass, "rooms_call_alone", _LOGGER, text)
        return None
    read_worked(ask.hass, "rooms_call_alone")
    return found


def _hold_states(ask: Ask) -> dict[str, set[str]] | None:
    """W9: by room, what its valves with a note are now (``valve_writer.HeldValve.state``, or
    "stuck", the alarm's: one that did not close); ``None`` where the writer cannot say. Never
    raises: the rest of the answer does not hang on it."""
    states: dict[str, set[str]] = {}
    try:
        for held in ask.coordinator.valve_writer.shown.valves:
            states.setdefault(held.room_id, set()).add("stuck" if held.stuck else held.state)
    except Exception:
        text = "Could not read which valves are held open"
        read_failed(ask.hass, "held_valves_shown", _LOGGER, text)
        return None
    read_worked(ask.hass, "held_valves_shown")
    return states


def _held_open(states: Mapping[str, set[str]] | None, room_id: str, role: str) -> bool | None:
    """W9: whether the plugin holds a valve of the room open, or is closing one itself, as the
    page tells it: one that did not close is the alarm's. ``None``,
    not known: the writer cannot say, an earlier run left a valve that is not judged yet, or VT
    holds no such thermostat now."""
    if states is None:
        return None
    found = states.get(room_id, set())
    if found - {"left", "stuck"}:
        return True
    return None if "left" in found or role == ThermostatRole.UNKNOWN else False


class HotWaterTool(ReadTool):
    name = f"{DOMAIN}__hot_water"
    title = "Hot water"
    description = (
        "Hot water as Smart Boiler for Versatile Thermostat reads it from the boiler: whether it "
        "heats hot water now, the hot-water temperature and setpoint, the last charge (a tank's "
        "heating, or a combi boiler's hot-water run) and one running, today's charges, and the "
        "'heat hot water now' request — a 1 or 0 the user's own automations act on: whether one "
        "is on, since and until when, why a press would be refused now (no_hot_water, "
        "already_on, charging), and the last one's outcome (charge_started, no_charge, unknown, "
        "cut_by_stop). The plugin itself writes nothing to hot water. Use it for 'is the hot "
        "water heating?', 'when did the tank last heat?'. This tool asks for nothing. "
        "Temperatures in temperature_unit."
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
            "heat_now_request": _request(coordinator, now),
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


def _moment(value: object) -> str | None:
    """A Unix time from a view, as ISO 8601; anything that is no finite number as unknown."""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return _time(float(value))


def _request(coordinator: SmartBoilerCoordinator, now: float) -> dict[str, Any] | None:
    """I22.4: the "heat hot water now" request as the page's tile shows it — the plugin's 1 or
    0 the user's automations act on (``coordinator.hot_water_request``): whether one is on,
    since and until when, why a press would be refused now, and the last one's outcome. Read,
    never made here; ``None`` before the request runs."""
    runner = getattr(coordinator, "hot_water_request", None)
    if runner is None:
        return None
    view = runner.view(now)
    if not isinstance(view, Mapping):
        return None
    last = view.get("last")
    limit = view.get("limit_s")
    told: dict[str, Any] = {
        "available": view.get("available") is True,
        "on": view.get("on") is True,
        "asked_at": _moment(view.get("asked_at")),
        "until": _moment(view.get("until")),
        "limit_minutes": None
        if isinstance(limit, bool) or not isinstance(limit, int | float) or not math.isfinite(limit)
        else round(limit / 60.0, 1),
        "refusal": view.get("refusal"),
        "last": None,
    }
    if isinstance(last, Mapping):
        told["last"] = {
            "asked_at": _moment(last.get("asked_at")),
            "ended_at": _moment(last.get("ended_at")),
            "outcome": last.get("outcome"),
            "charge_started_at": _moment(last.get("charge_at")),
        }
    return told


GROUP_OTHER = "other"  # a stored field the catalogue does not list
GROUP_BUILDING = "building"
GROUP_WORKED_OUT = "worked_out"


class SettingsTool(ReadTool):
    """I22.20: the settings in force, read only, grouped as the settings' menu."""

    name = f"{DOMAIN}__settings"
    title = "Boiler settings"
    description = (
        "Smart Boiler for Versatile Thermostat's settings in force, read only, grouped as its "
        "settings' menu: connection and boiler type, the boiler interface, the boiler's signals "
        "(each role with its entity and the signal's state), hot water, faults and safety, gas "
        "and power, the heating circuits, the control mode and whether control is on, the "
        "control device and its hand-back, the alarm reactions, the heating curve, lowest water, "
        "ramp and decision interval, the link with Versatile Thermostat. Each value with its "
        "unit, its default and whether it differs; source: "
        "yours (stored), default, or measured (the building's values). worked_out: values the "
        "plugin reads or works out, each with where it comes from (vt: Versatile Thermostat's "
        "own settings, where vt_device_threshold is only a reserve if Zone Boiler Demand decides, "
        "see the status tool; vt_off_hold_default, _learned, _minimum or _none: how long control "
        "holds VT's off — the default, learned from how soon the rooms called again over the last "
        "week, the shortest, or none, followed at once; outdoor_cutoff_status and "
        "outdoor_cutoff_outdoor: the outdoor cut-off's status now — holding, below, "
        "no_live_reading, invalid or off — and the outdoor value it reads; "
        "valve_guard_status and valve_guard_sum: the limit of open valves — its status now: "
        "free, opening, held, locked, small_rooms, invalid or off — and the sum of the valves' "
        "openings in percent; least_pause_ends_at: when the least pause after heating ends, ISO "
        "time, none while it does not run). The setting control.valve_guard reads false for the "
        "low-flow alarm only, true where the limit of open valves holds heating too; under "
        "'Rooms and limits', control.valve_guard_small_rooms, the rooms too small to heat alone, "
        "and control.valve_guard_frost_kept, the rooms that keep the limits near freezing (a room "
        "not listed ignores them below 7 °C while it asks for heat: all rooms at first), act only "
        "then; the limit of open valves, its numbers and the least pause after heating are left "
        "out as defaults where Versatile Thermostat is older than 14, which does not offer them, "
        "unless the user has stored them on; "
        "control.hold_last_valves does something only where the status tool's "
        "hold_last_valves says can_act. An entity is named "
        "only where it is "
        "exposed to this assistant, a list of rooms with their names beside (value_names, in the "
        "same order, null for a room not exposed); the MQTT "
        "top topic and node say only set or empty. Use it for 'how is the boiler set up?', "
        "'what is the lowest water temperature?'. Give group to tell one group only. "
        "Temperatures in temperature_unit."
    )
    parameters = probatio.Schema(
        {
            probatio.Optional(
                "group", description="One group only, by its code (as the answer names it)."
            ): probatio.All(
                str, probatio.In([*SETTING_GROUPS, GROUP_OTHER, GROUP_BUILDING, GROUP_WORKED_OUT])
            ),
        }
    )
    settings_texts = True

    def answer(self, ask: Ask, args: dict[str, Any]) -> dict[str, Any]:
        from .coordinator import _plugin_version

        entry = ask.coordinator.config_entry
        options = entry.options if isinstance(entry.options, Mapping) else {}
        wanted = args.get("group")
        told: dict[str, Any] = {
            "temperature_unit": ask.system,
            "plugin_version": _plugin_version(ask.hass),
            "options_version": f"{entry.version}.{entry.minor_version}",
        }
        groups = _setting_groups(ask, options)
        told["groups"] = [g for g in groups if wanted in (None, g["group"])]
        if wanted in (None, GROUP_BUILDING):
            told["building"] = _building(ask)
        if wanted in (None, GROUP_WORKED_OUT):
            told["worked_out"] = _worked_out(ask, options)
        if wanted in (None, INTERFACE):
            told["mqtt"] = _mqtt(ask, options)
        return told


# The building's values (P-90): measured from the history where they can be, the user's where
# entered; the boiler's own values are settings of "Heating" and "Gas and power".
BUILDING_KEYS = (
    ParameterKey.LOSS_COEFFICIENT,
    ParameterKey.HEATING_THRESHOLD,
    ParameterKey.DESIGN_OUTDOOR,
    ParameterKey.INDOOR_REFERENCE,
    ParameterKey.WATER_VOLUME,
    ParameterKey.CH_HYSTERESIS,
)
EARLY_KEYS = (ParameterKey.LOSS_COEFFICIENT, ParameterKey.HEATING_THRESHOLD)
_SOURCES = {
    Source.ENTERED: "yours",
    Source.DEFAULT: "default",
    Source.MEASURED: "measured",
    Source.LEARNED: "measured",
    Source.SUGGESTED: "measured",  # read from the boiler's integration, not confirmed yet
}


def _place(name: str) -> int:
    """A circuit field's place in the list; 0 for any other field."""
    return next((int(part) for part in name.split(".") if part.isdigit()), 0)


# F35 (J4 on qas bdc1a78, 2026-12-10): a mixing valve's fields belong to a circuit behind one the
# plugin runs — and of those, each only where its choice uses it: the fixed water for a fixed
# target, the curve's slope and shift for its own curve, each drive's entity for that drive.
_MIXING_FIELDS = frozenset(
    {
        MIXING_TARGET,
        MIXING_TEMPERATURE,
        MIXING_SLOPE,
        MIXING_SHIFT,
        MIXING_DRIVE,
        MIXING_TARGET_ENTITY,
        MIXING_VALVE_ENTITY,
        FLOOR_LIMITER,
    }
)
_MIXING_USES: dict[str, tuple[str, str, str]] = {
    MIXING_TEMPERATURE: (MIXING_TARGET, MixingTarget.CURVE.value, MixingTarget.FIXED.value),
    MIXING_SLOPE: (MIXING_TARGET, MixingTarget.CURVE.value, MixingTarget.CURVE.value),
    MIXING_SHIFT: (MIXING_TARGET, MixingTarget.CURVE.value, MixingTarget.CURVE.value),
    MIXING_TARGET_ENTITY: (MIXING_DRIVE, MixingDrive.TARGET.value, MixingDrive.TARGET.value),
    MIXING_VALVE_ENTITY: (MIXING_DRIVE, MixingDrive.TARGET.value, MixingDrive.POSITION.value),
}


def _circuit_field_in_force(key: str, circuit: Mapping[str, Any]) -> bool:
    """F35: whether a circuit's field is in force for ``circuit`` — a mixing valve's only behind
    one the plugin runs, and only where its target or its drive uses it (each choice its form's
    default where none is stored); a field of a circuit's own water as ``_own_water_in_force``
    says (W32); every other field is."""
    mixing = circuit.get("control") == CircuitControl.MIXING_VALVE.value
    if key in _OWN_WATER_FIELDS and not (mixing and key == WATER_EXCESS):
        return _own_water_in_force(key, circuit)
    if key in _SECOND_FIELDS:
        return _second_in_force(key, circuit)
    if key not in _MIXING_FIELDS:
        return True
    if not mixing:
        return False
    uses = _MIXING_USES.get(key)
    if uses is None:
        return True
    choice, default, wanted = uses
    return bool(circuit.get(choice, default) == wanted)


# W32: the fields of a circuit's own water, of its floor rooms' and of its mixer, and the need
# they take the place of.
_OWN_WATER_FIELDS = frozenset(
    {
        WATER_EXCESS,
        WATER_CHOICE,
        WATER_SLOPE,
        WATER_SHIFT,
        WATER_TEMPERATURE,
        FLOOR_CHOICE,
        FLOOR_SLOPE,
        FLOOR_SHIFT,
        FLOOR_TEMPERATURE,
        HAS_MIXER,
        NEEDED_TEMPERATURE,
    }
)


# W32 (R6.3): the fields of a circuit the boiler mixes itself, beside its water's.
_SECOND_FIELDS = frozenset({BOILER_CONTROLS_CIRCUIT, SECOND_PUMP_WITH_SETPOINT, *SECOND_ENTITIES})


def _second_in_force(key: str, circuit: Mapping[str, Any]) -> bool:
    """W32 (R6.3): whether a field of ``_SECOND_FIELDS`` is in force: for a circuit the boiler
    mixes alone, by whether EMS-ESP's question of a control unit is answered — the module's pump
    only once no unit runs the circuit, what ESPHome alone reads only without that answer."""
    if circuit.get("control") != CircuitControl.THROUGH_BOILER.value:
        return False
    answer = circuit.get(BOILER_CONTROLS_CIRCUIT)
    if key == BOILER_CONTROLS_CIRCUIT:
        return True
    if key == SECOND_PUMP_WITH_SETPOINT:
        return bool(answer == "no")
    if key in (SECOND_SETPOINT, SECOND_SWITCH):
        return bool(answer != "yes")
    return answer in (None, "")


def _own_water_in_force(key: str, circuit: Mapping[str, Any]) -> bool:
    """W32: whether a field of ``_OWN_WATER_FIELDS`` is in force for a circuit without a mixing
    valve the plugin runs: the choice for the kinds that have it, each value only for the choice
    that uses it, the excess only before a mixer with water of its own — before the boiler's own
    only through EMS-ESP, whose question is answered then —; the mixer's question for
    other automation alone, and the need entered there only until both are answered."""
    kind = circuit.get("control", CircuitControl.UNMIXED_SHARED.value)
    straight = kind == CircuitControl.UNMIXED_SHARED.value
    other = bool(kind == CircuitControl.SEPARATE.value)
    fixed_valve = kind == CircuitControl.PASSIVE_FIXED.value
    through = kind == CircuitControl.THROUGH_BOILER.value
    mixer = circuit.get(HAS_MIXER)
    # Compared one by one: a stored value may be anything, a list too.
    answered = mixer in tuple(HAS_MIXER_ANSWERS) and circuit.get(WATER_CHOICE) in tuple(WaterChoice)
    if key == HAS_MIXER:
        return other
    if key == NEEDED_TEMPERATURE:
        return not (other and answered)
    floor = key in (FLOOR_CHOICE, FLOOR_SLOPE, FLOOR_SHIFT, FLOOR_TEMPERATURE)
    if not (straight or (not floor and (other or fixed_valve or through))):
        return False
    choice = circuit.get(FLOOR_CHOICE if floor else WATER_CHOICE)
    if key in (WATER_SLOPE, WATER_SHIFT, FLOOR_SLOPE, FLOOR_SHIFT):
        return bool(choice == WaterChoice.CURVE)
    if key in (WATER_TEMPERATURE, FLOOR_TEMPERATURE):
        return bool(choice == WaterChoice.FIXED)
    if key == WATER_EXCESS:
        module = through and circuit.get(BOILER_CONTROLS_CIRCUIT) == "no"
        mixed = fixed_valve or module or (other and mixer == "yes")
        return bool(mixed and choice in (WaterChoice.CURVE, WaterChoice.FIXED))
    return True


def _key_of(name: str) -> str:
    """A circuit field's key: "circuits.2.mixing_slope" → "mixing_slope"."""
    return name.rsplit(".", 1)[-1]


def _differs(value: Any, default: Any) -> bool | None:
    """Whether a value differs from its default; ``None`` without a default."""
    if default is None:
        return None
    if isinstance(value, bool) or isinstance(default, bool):
        return value is not default
    if isinstance(value, list | tuple) or isinstance(default, list | tuple):
        return list(value) != list(default) if isinstance(value, list | tuple) else True
    return bool(value != default)


def _setting_told(
    ask: Ask, name: str, value: Any, setting: Setting | None, default: Any, source: str
) -> dict[str, Any]:
    """One setting told: its field and label, its value, unit and default in Home Assistant's
    unit, whether it differs, and its source; an entity named only where exposed, rooms with their
    names beside; the MQTT top topic and node only as set or empty."""
    key = name.rsplit(".", 1)[-1]
    told: dict[str, Any] = {"field": name, "name": _label(ask, name)}
    if key in TOLD_ONLY_AS_SET:
        return told | {"value": "set" if value not in (None, "") else "empty", "redacted": True}
    unit = None if setting is None else setting.unit
    told |= {
        "value": _value_told(ask, value, unit, SET_NOT_EXPOSED),
        **_rooms_named(ask, name, value_names=value),
        "unit": _unit_told(ask, unit),
        "default": _value_told(ask, default, unit),
        "differs": _differs(value, default),
        "source": source,
    }
    signal = name.removeprefix(f"{SIGNALS}.")
    data = ask.data
    if name.startswith(f"{SIGNALS}.") and data is not None and signal in Signal:
        health = data.health.get(Signal(signal))
        told["state"] = None if health is None else health.status.value
    return told


# I22 (the owner's decision of 2026-12-08): the comfort correction is not offered in this
# version; its fields are not told, stored or not.
_CORRECTION_FIELDS = frozenset(f"{CONTROL}.{key}" for key in COMFORT_CORRECTION_KEYS)


def _not_offered(options: Mapping[str, Any], name: str) -> bool:
    """Whether ``name`` is one of the comfort correction's fields while it is not offered, or the
    fall's own rate where its form does not ask it (W55)."""
    if name == f"{CONTROL}.{FALL_RATE}":
        return not fall_applies(options)
    return name in _CORRECTION_FIELDS and not comfort_correction_offered()


# W67: the settings of "Control mode" that only a Versatile Thermostat that asks a central boiler
# decider (from version 14) offers: the limit of open valves with its numbers, and the least pause.
_LIMIT_KEYS = frozenset(
    {
        VALVE_GUARD,
        VALVE_GUARD_START,
        VALVE_GUARD_STOP,
        VALVE_GUARD_OPENING_MIN,
        VALVE_GUARD_WAIT_MIN,
    }
)
_PAUSE_KEYS = frozenset({LEAST_PAUSE, LEAST_PAUSE_MIN})


def _applies(options: Mapping[str, Any], setting: Setting, view: GuardView | None = None) -> bool:
    """Whether a setting not stored is in force at its default: its form would show it. I22:
    the comfort correction's fields, not offered, never. W67: with ``view`` — what the running VT
    offers —, the limit of open valves, its numbers and the least pause only where the form offers
    them (``guard_shown``, ``pause_shown``: where VT asks no decider, only when one is stored);
    without it, as before. Raises on options of a shape the forms do not read."""
    key = setting.field.rsplit(".", 1)[-1]
    group = setting.group
    if group == "level":
        return True
    if not section_shown(options, group):
        return False
    if _not_offered(options, setting.field):
        return False
    if group in PANELS:
        return key in panel_fields(options, group)
    if group == INTERFACE:
        return key in interface_fields(options)
    if group == "mode":
        if key == OFF_SETPOINT:
            return off_setpoint_shown(options)
        if view is not None and key in _LIMIT_KEYS:
            return guard_shown(options, None, view)
        if view is not None and key in _PAUSE_KEYS:
            return pause_shown(options, None, view)
        return True
    if setting.step == "control_entity":
        # The form's own fields: a hand-back method's only once it is the method, a tick
        # only where the device file or the topology asks it.
        if control_path(options) != WritePath.ENTITY:
            return False
        shown = {str(marker) for marker in control_entity_schema(dict(options)).schema}
        return key in shown
    if setting.step == "control_relay":
        return control_path(options) == WritePath.RELAY
    if group == "control_alarms":
        shown = {str(marker) for marker in control_alarms_schema(dict(options)).schema}
        return key in shown
    if setting.step == PAGE_STEP:
        return key in page_fields(options)
    return True


def _setting_groups(ask: Ask, options: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every field stored, each under its menu item, then each default in force — a circuit's
    for each circuit stored; a field the catalogue does not list under "other"."""
    stored = option_fields(options)
    found: dict[str, list[tuple[tuple[int, int, str], dict[str, Any]]]] = {}
    order = {setting.field: k for k, setting in enumerate(SETTINGS)}
    # The circuits' defaults only where the circuits are stored as such: in a list of another
    # shape, told as it is, no default is in force.
    circuits = options.get(CIRCUITS)
    shaped = isinstance(circuits, list) and all(isinstance(c, Mapping) for c in circuits)
    listed: list[Mapping[str, Any]] = list(circuits) if shaped and circuits else []
    # W67: whether the running VT offers the limit of open valves and the least pause. The form asks
    # VT for a decision to know it (``vt_asks_decider``); a tool only reads, so it goes by the other
    # thing that VT 14 alone has.
    view = GuardView(offered=vt_holds_valves(ask.hass), rooms=form_rooms(ask.hass, options))

    def default_of(setting: Setting | None, scope: Mapping[str, Any]) -> Any:
        """A setting's default, as its form starts from it: the limit's wait 10 minutes where a
        room has a relay, else 2, which only the rooms tell."""
        if setting is None:
            return None
        if setting.field == f"{CONTROL}.{VALVE_GUARD_WAIT_MIN}":
            return guard_default(VALVE_GUARD_WAIT_MIN, view)
        return setting.default_for(scope)

    all_read = True  # W68: whether each default's form could be asked

    def in_force(setting: Setting) -> bool:
        """Whether the default counts; of options the forms do not read nothing is assumed."""
        nonlocal all_read
        try:
            return _applies(options, setting, view)
        except Exception:
            all_read = False
            text = "Whether the setting %s is in force could not be read"
            read_failed(ask.hass, "settings_defaults", _LOGGER, text, setting.field)
            return False

    def add(name: str, setting: Setting | None, value: Any, default: Any, source: str) -> None:
        group = GROUP_OTHER if setting is None else setting.group
        where = (
            _place(name),
            order.get(setting.field, len(order)) if setting else len(order),
            name,
        )
        found.setdefault(group, []).append(
            (where, _setting_told(ask, name, value, setting, default, source))
        )

    for name, value in stored.items():
        if _not_offered(options, name):  # I22, W55: kept in the options, never told
            continue
        setting = _setting_of(name)
        place = _place(name)
        scope = listed[place - 1] if place and place <= len(listed) else options
        if place and scope is not options and not _circuit_field_in_force(_key_of(name), scope):
            continue  # F35: stored, but not in force for this circuit
        add(name, setting, value, default_of(setting, scope), "yours")
    for setting in SETTINGS:
        if setting.field.startswith(f"{CIRCUITS}."):
            key = setting.field.removeprefix(f"{CIRCUITS}.")
            for place, circuit in enumerate(listed, start=1):
                name = f"{CIRCUITS}.{place}.{key}"
                if not _circuit_field_in_force(key, circuit):
                    continue  # F35: not this circuit's
                default = default_of(setting, circuit)
                if name not in stored and default is not None:
                    add(name, setting, default, default, "default")
        elif setting.field not in stored and in_force(setting):
            default = default_of(setting, options)
            if default is not None:
                add(setting.field, setting, default, default, "default")
    if all_read:
        read_worked(ask.hass, "settings_defaults")
    control = ask.coordinator.control
    if control is not None:  # "Control on": the switch's state, kept in the plugin's store
        on = {
            "field": "control_on",
            "name": ask.settings.get(f"component.{DOMAIN}.options.step.mode.data.control_on"),
            "value": control.enabled,
            "default": False,
            "differs": control.enabled is not False,
            "source": "yours",
        }
        found.setdefault("mode", []).append(((0, -1, "control_on"), on))
    menu = f"component.{DOMAIN}.options.step.init.menu_options"
    return [
        {
            "group": group,
            "name": ask.settings.get(f"{menu}.{group}"),
            "settings": [told for _where, told in sorted(found[group], key=lambda i: i[0])],
        }
        for group in (*SETTING_GROUPS, GROUP_OTHER)
        if found.get(group)
    ]


def _early(ask: Ask, key: ParameterKey) -> dict[str, Any] | None:
    """W34: the early value of the heat loss or the heating threshold — what the days found so
    far, with its accuracy (the loss's a whole per cent, the threshold's a temperature
    difference), its range, the heating days it rests on and what a value that counts still
    waits for. ``used: false``, said in words: it is shown only, nothing decides by it until a
    value counts. ``None`` before the first analysis, or where a value counts."""
    data = ask.data
    early = None if data is None else data.early.get(key)
    effective = ask.coordinator.parameters.get(key).effective()
    if early is None or (effective is not None and effective.source is not Source.DEFAULT):
        return None
    unit = PARAMETER_DEFS[key].unit
    relative = key is ParameterKey.LOSS_COEFFICIENT
    accuracy = early.accuracy
    return {
        "value": _value_told(ask, early.value, unit),
        "accuracy": None
        if accuracy is None
        else round(accuracy * 100.0)
        if relative
        else ask.difference(accuracy, 1),
        "accuracy_unit": "%" if relative else shown_unit("K", ask.system),
        "likely_range": None
        if early.low is None or early.high is None
        else _value_told(ask, [early.low, early.high], unit),
        "heating_days": early.days,
        "heating_days_needed": MIN_KNOWN_DAYS,
        "waits_for": early.waits_for.value,
        "used": False,
        "used_text": ask.text("sensor", key.value, "source", "early"),
    }


def _building(ask: Ask) -> list[dict[str, Any]]:
    """The building's values in force, each with its source — yours, measured or default. W34:
    the heat loss, with no value that counts, is told as its early value with the source
    ``early``, and both values carry what the days found so far (``_early``); the early value is
    shown only, and the settings' own values are never changed by it."""
    told = []
    for key in BUILDING_KEYS:
        definition = PARAMETER_DEFS[key]
        effective = ask.coordinator.parameters.get(key).effective()
        value = None if effective is None else effective.value
        unit = definition.unit
        source = None if effective is None else _SOURCES.get(effective.source, "measured")
        if value is None and definition.default is not None:
            value, source = definition.default, "default"
        early = _early(ask, key) if key in EARLY_KEYS else None
        item: dict[str, Any] = {
            "key": key.value,
            "value": _value_told(ask, value, unit),
            "unit": _unit_told(ask, unit),
            "default": _value_told(ask, definition.default, unit),
            "differs": None if value is None else _differs(value, definition.default),
            "source": source,
        }
        if early is not None:
            item["early"] = early
            if key is ParameterKey.LOSS_COEFFICIENT and early["value"] is not None:
                # The loss has no default: an early value takes the place of nothing.
                item["value"], item["source"] = early["value"], "early"
                item["used"] = False
        told.append(item)
    return told


def _worked_out(ask: Ask, options: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Values the plugin reads or works out, not settings — each with where it comes from. One
    that cannot be read now is unknown."""
    coordinator = ask.coordinator
    told: list[dict[str, Any]] = []

    def add(key: str, value: Any, unit: str | None, source: str) -> None:
        told.append(
            {
                "key": key,
                "value": _value_told(ask, value, unit),
                "unit": _unit_told(ask, unit),
                "from": source,
            }
        )

    picked = picked_vt_thresholds(options) or {}
    try:
        thresholds = read_vt_thresholds(ask.hass, picked.get("devices"), picked.get("power"))
        devices, power = thresholds.devices, thresholds.power_w
        read_worked(ask.hass, "vt_thresholds")
    except Exception:  # VT's entities of a shape the plugin cannot read: unknown
        read_failed(ask.hass, "vt_thresholds", _LOGGER, "VT's thresholds could not be read")
        devices = power = None
    add("vt_device_threshold", devices, None, "vt")
    add("vt_power_threshold", power, "W", "vt")
    add("vt_activation_delay", coordinator.link.activation_delay(), "s", "vt")
    try:
        loop = coordinator.control_now().loop.control
        constant: float | None = loop.outdoor_time_constant_s / 3600.0
        fallback = fallback_setpoint(loop) if stored_curve(options) is not None else None
        read_worked(ask.hass, "control_values")
    except Exception:  # control's options of a shape it cannot read: unknown
        text = "The values control works out could not be read"
        read_failed(ask.hass, "control_values", _LOGGER, text)
        constant = fallback = None
    add("outdoor_time_constant", constant, "h", "house_emitters")
    add("curve_bend", CURVE_BEND, None, "constant")
    add("setpoint_without_outdoor", fallback, "°C", "curve_design_point")
    rooms = coordinator.link.not_counted()
    add("rooms_not_counted_by_vt", rooms, None, "vt")
    # I26.2: the hold of VT's "off" in force — the default, learned from how soon the rooms
    # called again over the last week, or where they seldom did the shortest, or none.
    control = coordinator.control
    hold = None if control is None else control.off_hold
    add(
        "vt_off_hold",
        None if hold is None else hold.hold_s,
        "s",
        "control" if hold is None else f"vt_off_hold_{hold.source.value}",
    )
    if control is not None:
        # W33: the outdoor cut-off's option is a setting; its status now and the outdoor value
        # it reads are worked out (none while control is not set up, which has no cut-off, and
        # not known yet before control's first step).
        cutoff = control.status.cutoff
        add(
            "outdoor_cutoff_status",
            None if cutoff is None else cutoff.status.value,
            None,
            "control",
        )
        add("outdoor_cutoff_outdoor", None if cutoff is None else cutoff.value, "°C", "control")
        # W61: the limit of open valves — its state and the sum of the openings now; none while
        # it is off, or not known yet (before control's first step).
        guard = control.status.guard
        followed = guard is not None and guard.start is not None
        total = guard.told_pct if guard is not None and followed else None
        add(
            "valve_guard_status",
            guard.status.value if guard is not None else None,
            None,
            "control",
        )
        add("valve_guard_sum", shown_sum(total), "%", "control")
        # W4: when the least pause after heating ends; none while it does not run.
        add("least_pause_ends_at", _moment(control.status.pause_until), None, "control")
    return told


def _mqtt(ask: Ask, options: Mapping[str, Any]) -> dict[str, Any]:
    """The owner's decision 2a: the MQTT top topic and node only set or empty — never their
    values — and whether the signals' MQTT entities listen under them (``None``: no such
    entity, or Home Assistant's MQTT integration does not tell)."""
    control = options.get(CONTROL)
    boiler = options.get(BOILER)
    found: dict[str, str | None] = {}
    for key in MQTT_TOPIC_KEYS:
        value = None
        for section in (control, boiler):  # a control section's own topics are the writes'
            if isinstance(section, Mapping) and isinstance(section.get(key), str):
                value = value or section[key].strip() or None
        found[key] = value
    signals = options.get(SIGNALS)
    return {
        "top_topic": "set" if found["mqtt_top"] else "empty",
        "node": "set" if found["mqtt_node"] else "empty",
        "signals_under_these_topics": _under_topics(
            ask.hass,
            signals if isinstance(signals, Mapping) else {},
            found["mqtt_top"],
            found["mqtt_node"],
        ),
    }


def _under_topics(
    hass: HomeAssistant, signals: Mapping[str, Any], top: str | None, node: str | None
) -> bool | None:
    """Whether each mapped signal's MQTT entity subscribes under ``top`` and ``node`` — read
    from the MQTT integration's debug data, the only place Home Assistant keeps an entity's
    topics (not a public interface: anything unexpected there is unknown)."""
    if not top or not node:
        return None
    registry = er.async_get(hass)
    entities = [
        entity
        for entity in signals.values()
        if isinstance(entity, str)
        and (found := registry.async_get(entity)) is not None
        and found.platform == "mqtt"
    ]
    if not entities:
        return None
    try:
        info = hass.data["mqtt"].debug_info_entities
        subscribed = [set(info[e]["subscriptions"]) for e in entities if e in info]
    except Exception:
        return None
    if not subscribed:
        return None
    prefix = f"{top.strip('/')}/"

    def under(topic: object) -> bool:
        return isinstance(topic, str) and topic.startswith(prefix) and node in topic.split("/")

    return all(any(under(topic) for topic in topics) for topics in subscribed)


TOOLS: tuple[Callable[[Any], ReadTool], ...] = (
    BoilerStatusTool,
    AlarmsTool,
    JournalTool,
    BurnerTool,
    AnalysesTool,
    HeatingCurveTool,
    RoomsTool,
    HotWaterTool,
    SettingsTool,
)
