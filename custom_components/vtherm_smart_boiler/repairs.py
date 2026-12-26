"""Repair flows: the user settles what the plugin cannot."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Collection, Mapping, Sequence
from functools import partial
from typing import Any, Protocol

# Home Assistant validates with probatio, voluptuous's successor, and types its flows with it
# (2026.10; the developer blog of 2026-09-30): imported by its own name, as core does.
import probatio as vol
from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow, RepairsFlowResult
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .advice import ROOM_CANNOT_CALL
from .const import (
    CONTROL_STORE_MARKER,
    CONTROL_STORE_VERSION,
    DOMAIN,
    LATCHED_ISSUE,
    UNREADABLE_ISSUE,
    owes_hand_back,
)
from .core.advice import Advice
from .core.zone_call import CannotCallRoom, VtThresholds

_LOGGER = logging.getLogger(__name__)


class ReturnedByHandFlow(RepairsFlow):
    """A hand-back is owed that cannot get through — its target replaced or gone for good. The
    user confirms that the boiler runs on its own control again; the plugin then forgets what
    it owed, stops retrying, and lets the options change the target. ``second`` (W32): the notice
    this dialog was opened from spoke of the circuit the boiler mixes itself, set through these
    setpoints' entities; ``None``: of the boiler. Only that is settled: whatever else is owed by
    the time the user confirms is told next."""

    def __init__(self, entry_id: str, second: Collection[str] | None = None) -> None:
        self._entry_id = entry_id
        self._second = second

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        if user_input is not None:
            if entry_busy(self.hass, self._entry_id):
                # PB-56: the stores written now would be overwritten by the unload's or the
                # setup's own save, and the debt would come back: the user is asked to retry.
                return self.async_abort(reason="entry_busy")
            tell_left = await async_release(self.hass, self._entry_id, self._second)
            if tell_left is not None:
                # Home Assistant removes the notice right after this step, whatever it says by
                # then: what is still owed is told at the next turn of the event loop.
                self.hass.loop.call_soon(tell_left)
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))


class ResumeControlFlow(RepairsFlow):
    """Control stepped aside or stopped, and stays so until the user has seen to the cause (the
    entry's one latch issue). Confirming restores it (the owner, 2026-12-25): what switching
    control off and on does (``ControlUnit.async_resume``) — never a command to heat: every
    condition of control judges the step that follows. Nothing changes while the entry starts,
    stops or reloads, where no control runs, nor while something else keeps control from the
    boiler: the notice stays. Where control was switched off meanwhile, or the latch is gone, it
    just closes."""

    def __init__(self, entry_id: str) -> None:
        self._entry_id = entry_id
        self._shown: dict[str, str] = {}  # the notice's own values, as the dialog names them

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        if user_input is not None:
            if entry_busy(self.hass, self._entry_id):
                return self.async_abort(reason="entry_busy")
            entry = self.hass.config_entries.async_get_entry(self._entry_id)
            loaded = entry is not None and entry.state is ConfigEntryState.LOADED
            unit = getattr(getattr(entry, "runtime_data", None), "control", None)
            if not loaded or unit is None or unit.hand_back_only:
                return self.async_abort(reason="not_running")
            refused = await unit.async_resume()
            if refused is not None:  # "entry_busy" or "blocked": nothing changed, the notice stays
                return self.async_abort(reason=refused)
            # Home Assistant removes the notice right after this step, whatever it says by then:
            # a latch set again by the resume's own step is told at the next turn of the event
            # loop.
            self.hass.loop.call_soon(unit.tell_latch_again)
            return self.async_create_entry(data={})
        issue_id = f"{LATCHED_ISSUE}_{self._entry_id}"
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, issue_id)
        if issue is not None and issue.translation_placeholders:
            self._shown = dict(issue.translation_placeholders)
        return self.async_show_form(
            step_id="confirm", data_schema=vol.Schema({}), description_placeholders=self._shown
        )


class ReloadVtFlow(RepairsFlow):
    """I12.11 (gap 18): the first installation's "reload Versatile Thermostat once". The form
    says how — reload VT's integration once, or restart Home Assistant — and its "done" checks
    again: the issue closes only once VT has handed a thermostat over; until then the form
    stays, saying none has come yet. The issue also goes by itself as soon as one is handed
    over."""

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        return await self.async_step_done()

    async def async_step_done(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        from .vtherm_link import any_handed_over

        errors: dict[str, str] = {}
        if user_input is not None:
            if any_handed_over(self.hass):
                return self.async_create_entry(data={})
            errors["base"] = "no_thermostats_yet"
        return self.async_show_form(step_id="done", data_schema=vol.Schema({}), errors=errors)


class OutsideBoilerFlow(RepairsFlow):
    """I14.8 (N28): a thermostat VT hands over that its central boiler does not count — one
    issue per thermostat (review of I24, finding 1), ``subject`` its registry key. A forgotten
    tick is fixed in VT; a zone left out on purpose — a radiator left open as the circuit's
    bypass, say — is marked here and kept in its circuit's options (``outside_boiler``), where
    its form undoes it. Saving reloads the entry; the other thermostats keep their own issues.
    Picking none says how it is fixed. Without ``subject`` — the one issue for all an earlier
    version raised, until the start deletes it — every thermostat left out is offered."""

    def __init__(self, entry_id: str, subject: str | None = None) -> None:
        self._entry_id = entry_id
        self._subject = subject

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return await self.async_step_choose()

    async def async_step_choose(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        from homeassistant.helpers import selector

        from .advice import room_of_key
        from .config import OUTSIDE_BOILER, circuit_label

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        coordinator = getattr(entry, "runtime_data", None)
        if entry is None or coordinator is None:
            return self.async_abort(reason="not_running")
        link = coordinator.link
        offered = link.not_counted(coordinator.config.installation.outside_zones)
        if self._subject is not None:
            own = room_of_key(self.hass, self._subject)
            offered = [entity for entity in offered if entity == own]
        if not offered:
            return self.async_create_entry(data={})  # ticked in VT meanwhile: nothing left
        circuits = [dict(c) for c in entry.options.get("circuits") or [{"id": "main"}]]
        errors: dict[str, str] = {}
        if user_input is not None:
            picked = [e for e in user_input.get(OUTSIDE_BOILER, []) if e in offered]
            if not picked:
                errors["base"] = "nothing_picked"
            else:
                index = int(user_input.get("circuit", 0)) if len(circuits) > 1 else 0
                circuit = circuits[min(max(index, 0), len(circuits) - 1)]
                stored = [str(z) for z in circuit.get(OUTSIDE_BOILER) or []]
                circuit[OUTSIDE_BOILER] = sorted({*stored, *picked})
                self.hass.config_entries.async_update_entry(
                    entry, options={**entry.options, "circuits": circuits}
                )
                return self.async_create_entry(data={})
        fields: dict[Any, Any] = {
            vol.Required(OUTSIDE_BOILER, default=[]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=e, label=link.zone_name(e)) for e in offered
                    ],
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            )
        }
        if len(circuits) > 1:  # which circuit they belong to
            fields[vol.Required("circuit", default="0")] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=str(i), label=circuit_label(c, i))
                        for i, c in enumerate(circuits)
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        return self.async_show_form(
            step_id="choose",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={
                "zone": ", ".join(link.zone_name(entity) for entity in offered),
                "entity": ", ".join(offered),
            },
        )


class ChangedDefaultFlow(RepairsFlow):
    """The owner's decision of 2026-11-30: the evidence changed a default, and the user's own
    value was kept — two choices. "Keep my value" records it as kept for good; "use the new
    default" drops it so the default applies. Either is stored in the options, which sets the
    entry up again; the issue goes with the answer. A new default that does not fit beside the
    other stored values (a flue-gas alarm limit not above it) is refused: both change in the
    options."""

    def __init__(self, entry_id: str, key: str) -> None:
        self._entry_id = entry_id
        self._key = key

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        from .changed_defaults import by_key

        change = by_key(self._key)
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if change is None or entry is None:
            return self.async_abort(reason="not_running")
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, change.issue_id(self._entry_id))
        shown = dict(issue.translation_placeholders or {}) if issue is not None else {}
        return self.async_show_menu(
            step_id="init", menu_options=["keep", "use_default"], description_placeholders=shown
        )

    async def async_step_keep(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        from .changed_defaults import keep

        return self._store(keep)

    async def async_step_use_default(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        from .changed_defaults import use_default

        return self._store(use_default)

    def _store(self, answer: Any) -> RepairsFlowResult:
        from .changed_defaults import by_key

        change = by_key(self._key)
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if change is None or entry is None:
            return self.async_abort(reason="not_running")
        options = answer(entry.options, change)
        if options is None:
            return self.async_abort(reason="default_does_not_fit")
        self.hass.config_entries.async_update_entry(entry, options=options)
        return self.async_create_entry(data={})


# The owner's decision of 2026-11-30: an entry stored as "not condensing" before the boiler's
# technology was asked — its repair asks which (low-temperature or standard) and the manual's
# lowest water temperature; control waits until then (``control_config.technology_missing``).
# I24.2, live state: control's blocker until the answer is stored.
TECHNOLOGY_ISSUE = "boiler_technology_missing"
NOT_CONDENSING = ("low_temperature", "standard")
# What the answer may not leave: the lowest water at or above the curve, or above a maximum.
_LOWEST_WATER_PROBLEMS = ("hard_min_not_below_design_flow", "hard_min_above_max")


class BoilerTechnologyFlow(RepairsFlow):
    """The boiler's technology and its lowest water temperature, for an entry stored as "not
    condensing" before the question — one form: low-temperature or standard, and the lowest
    water from the boiler's manual, with no default. Shown in Home Assistant's unit, stored in
    °C with the technology it was entered for; the options' save sets the entry up again, which
    lets control go on. A value the curve or a maximum cannot take is refused here, as the
    "Heating curve" item refuses it."""

    def __init__(self, entry_id: str) -> None:
        self._entry_id = entry_id

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return await self.async_step_answer()

    async def async_step_answer(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        from .config import text_placeholders
        from .config_flow import answers_in_own_units, in_system_unit
        from .units import system_unit

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="not_running")
        system = system_unit(self.hass.config.units.temperature_unit)
        schema, shown = in_system_unit(technology_schema(), system)
        errors: dict[str, str] = {}
        if user_input is not None:
            answers = answers_in_own_units(user_input, shown, system)
            options = with_technology(entry.options, answers)
            errors = technology_errors(options)
            if not errors:
                self.hass.config_entries.async_update_entry(entry, options=options)
                return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="answer",
            data_schema=schema,
            errors=errors,
            description_placeholders=text_placeholders(system),
        )


def technology_schema() -> vol.Schema:
    """The repair's form: the technology — low-temperature or standard, the stored answer was
    "not condensing" — and the lowest water temperature, neither with a default."""
    from .config import TECHNOLOGY
    from .config_flow import _number, _select
    from .control_config import CONTROL_BOUNDS

    return vol.Schema(
        {
            vol.Required(TECHNOLOGY): _select(TECHNOLOGY, list(NOT_CONDENSING)),
            vol.Required("hard_min"): _number(*CONTROL_BOUNDS["hard_min"], 0.5, "°C"),
        }
    )


def with_technology(options: Mapping[str, Any], answers: Mapping[str, Any]) -> dict[str, Any]:
    """The options with the answers stored: the technology in the boiler section, "condensing"
    beside it as before; the lowest water in the control section, with the technology it was
    entered for."""
    from .config import TECHNOLOGY
    from .const import BOILER, CONTROL
    from .control_config import HARD_MIN_FOR

    def section(key: str) -> dict[str, Any]:
        value = options.get(key)
        return dict(value) if isinstance(value, Mapping) else {}

    technology = answers[TECHNOLOGY]
    boiler = {**section(BOILER), TECHNOLOGY: technology, "condensing": False}
    control = {**section(CONTROL), "hard_min": answers["hard_min"], HARD_MIN_FOR: technology}
    return {**options, BOILER: boiler, CONTROL: control}


def technology_errors(options: Mapping[str, Any]) -> dict[str, str]:
    """The lowest water the answer leaves at or above the curve, or above a maximum: refused on
    its field, with the curve item's own reason."""
    from .config import EntryConfig
    from .control_config import config_blockers

    config = EntryConfig.from_options(options, strict_control=False)
    blockers = config_blockers(config.control, config.installation)
    found = next((key for key in _LOWEST_WATER_PROBLEMS if key in blockers), None)
    return {} if found is None else {"hard_min": found}


# W32 (the owner, 2026-12-24): a house whose circuits must say which water they get — two or more
# fed straight from the boiler, for which control stays refused until each is answered, or one run
# by other automation, which works as before until then. One issue per entry.
CIRCUIT_WATER_ISSUE = "circuit_water_needed"
# The steps of its form: a circuit fed straight from the boiler, and one run by other automation.
STRAIGHT_STEP = "straight"
OTHER_STEP = "other"
# What a highest water entered, or one that caps the boiler from now on, may not bring about.
_HIGHEST_WATER_PROBLEMS = ("hard_min_above_max", "hand_back_value_above_max")


def circuits_to_answer(options: Mapping[str, Any]) -> dict[str, str]:
    """W32: the circuits whose water the repair asks about, by their internal IDs in the
    settings' order, each with its form's step; none where control does not set the water."""
    from .config_flow import (
        _circuit_list,
        circuit_kind,
        floor_unanswered,
        mixer_answer,
        section_shown,
        water_choice,
    )
    from .core.installation import CircuitControl

    if not section_shown(options, "control_curve"):
        return {}
    circuits = [
        circuit
        for circuit in _circuit_list(options)
        if isinstance(circuit, Mapping) and circuit.get("id") not in (None, "")
    ]
    kinds = [circuit_kind(circuit) for circuit in circuits]
    several = kinds.count(CircuitControl.UNMIXED_SHARED) > 1
    waiting: dict[str, str] = {}
    for circuit, kind in zip(circuits, kinds, strict=True):
        if kind is CircuitControl.UNMIXED_SHARED and several and water_choice(circuit) is None:
            waiting[str(circuit["id"])] = STRAIGHT_STEP
        if kind is CircuitControl.SEPARATE and (
            mixer_answer(circuit) is None
            or water_choice(circuit) is None
            or floor_unanswered(circuit)
        ):  # answered only with both, as control takes it, and without a mixer with its floor
            waiting[str(circuit["id"])] = OTHER_STEP
    return waiting


# The owner, 2026-12-26: a floor that shares a straight circuit with radiators and was never given
# a choice follows the radiators' curve, also while it heats alone. Asked once, control going on
# meanwhile: any answer, the main curve too, ends it. An issue of its own, so that one ignored
# never hides the one control waits for.
FLOOR_WATER_ISSUE = "floor_water_choice"
FLOOR_STEP = "floor"


def _floors_unanswered(options: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The straight circuits with rooms marked underfloor whose water was never chosen, where
    control sets the water; one still asked its own water is left until that is answered."""
    from .config import FLOOR_CHOICE
    from .config_flow import (
        _circuit_list,
        _has_floor,
        circuit_kind,
        section_shown,
        water_asked,
        water_choice,
    )
    from .core.installation import CircuitControl

    if not (section_shown(options, "control_curve") and water_asked(options)):
        return []
    first = circuits_to_answer(options)
    return [
        circuit
        for circuit in _circuit_list(options)
        if isinstance(circuit, Mapping)
        and circuit.get("id") not in (None, "")
        and str(circuit["id"]) not in first
        and circuit_kind(circuit) is CircuitControl.UNMIXED_SHARED
        and _has_floor(circuit)
        and water_choice(circuit, FLOOR_CHOICE) is None
    ]


def floors_to_answer(options: Mapping[str, Any], rooms: Sequence[str]) -> dict[str, str]:
    """The circuits whose floor's water the repair asks about, by their internal IDs, each with
    its form's step: those whose floor shares them with other rooms (``rooms``: the house's)."""
    from .config_flow import _circuit_list, circuit_rooms, floor_among_others

    only = len(_circuit_list(options)) == 1
    return {
        str(circuit["id"]): FLOOR_STEP
        for circuit in _floors_unanswered(options)
        if floor_among_others(circuit, circuit_rooms(circuit, circuit, {}, rooms, every_room=only))
    }


def floor_question_open(options: Mapping[str, Any]) -> bool:
    """Whether a floor's water is still to choose, whatever rooms are known now: at a start VT
    has not handed them over yet, and an issue the user ignored must stay ignored."""
    return bool(_floors_unanswered(options))


def floor_questions(
    options: Mapping[str, Any],
    stored: Mapping[str, Any],
    answers: Mapping[str, Any],
    fed: Collection[str],
) -> set[str]:
    """What the repair asks of a floor sharing a circuit, as answered so far: its water, a fixed
    one's temperature, and the highest water where it is missing or still to confirm."""
    from .config import FLOOR_CHOICE, FLOOR_TEMPERATURE
    from .config_flow import water_choice
    from .core.water import WaterChoice

    asked = {FLOOR_CHOICE} | (water_questions(options, stored, answers, fed) & {"max_flow"})
    if water_choice({**stored, **answers}, FLOOR_CHOICE) is WaterChoice.FIXED:
        asked.add(FLOOR_TEMPERATURE)
    return asked


def water_questions(
    options: Mapping[str, Any],
    stored: Mapping[str, Any],
    answers: Mapping[str, Any],
    fed: Collection[str],
) -> set[str]:
    """W32: what the repair asks of a circuit, as answered so far: whether it has a mixer (one run
    by other automation), its water and a fixed one's temperature, as its form asks them; whether
    it feeds underfloor loops, of a straight one where the settings do not say it yet, of one run
    by other automation without a mixer where no room of it is marked; and the highest water,
    of the latter always, as it caps the boiler's, else of a floor that gets the boiler's water as
    it is, where missing — also one stored above what makers allow a floor, to be confirmed.
    ``fed``: the rooms it feeds."""
    from .config import HAS_MIXER, UNMIXED_UNDERFLOOR, WATER_CHOICE, WATER_TEMPERATURE
    from .config_flow import (
        _feeds_unmixed_floor,
        _has_floor,
        circuit_fields,
        circuit_kind,
        hot_floor_to_confirm,
        mixer_answer,
    )
    from .core.installation import CircuitControl

    given = {**stored, **answers}
    asked = circuit_fields(options, given, fed=fed) & {HAS_MIXER, WATER_CHOICE, WATER_TEMPERATURE}
    straight = circuit_kind(stored) is CircuitControl.UNMIXED_SHARED
    if straight and not _has_floor(stored) and stored.get(UNMIXED_UNDERFLOOR) not in ("yes", "no"):
        asked.add(UNMIXED_UNDERFLOOR)
    if mixer_answer(given) is False:
        # Also where a value stands: it caps the boiler's water for the whole house from now on,
        # and until now only told when its alarm rises.
        asked.add("max_flow")
        if not _has_floor(stored):
            # So too for an answer: one from another kind of circuit was never shown here.
            asked.add(UNMIXED_UNDERFLOOR)
    entered = {**given, "max_flow": stored.get("max_flow")}
    if _feeds_unmixed_floor(entered) and (
        entered["max_flow"] is None or hot_floor_to_confirm(entered)
    ):
        asked.add("max_flow")
    return asked


def circuit_water_schema(questions: Collection[str], circuit: Mapping[str, Any]) -> vol.Schema:
    """W32: the repair's form for one circuit — ``questions``, with ``circuit``'s answers so far
    suggested, none taken for an answer. A floor run by other automation is not offered the main
    curve, which is the radiators'."""
    from .config import (
        CIRCUIT_BOUNDS,
        FLOOR_CHOICE,
        FLOOR_TEMPERATURE,
        HAS_MIXER,
        HAS_MIXER_ANSWERS,
        UNMIXED_UNDERFLOOR,
        WATER_CHOICE,
        WATER_TEMPERATURE,
        water_temperature_bounds,
    )
    from .config_flow import (
        FLOOR_ANSWERS,
        WATER_ANSWERS,
        _number,
        _select,
        circuit_kind,
        mixer_answer,
        other_floor,
        with_need_as_water,
    )
    from .core.water import WaterChoice

    given = with_need_as_water(circuit)
    own_only = mixer_answer(circuit) is not None and other_floor(circuit)
    choices = [c for c in WATER_ANSWERS if not (own_only and c == WaterChoice.MAIN)]

    def required(key: str, answers: Collection[str]) -> vol.Required:
        answer = given.get(key)
        return vol.Required(
            key, description={"suggested_value": answer} if answer in answers else None
        )

    def number(key: str) -> vol.Optional:
        value = given.get(key)
        return vol.Optional(key, description=None if value is None else {"suggested_value": value})

    fields: dict[Any, Any] = {}
    floor = {}
    if UNMIXED_UNDERFLOOR in questions:
        floor[required(UNMIXED_UNDERFLOOR, FLOOR_ANSWERS)] = _select(
            UNMIXED_UNDERFLOOR, list(FLOOR_ANSWERS)
        )
    if HAS_MIXER in questions:  # the floor's question right after the mixer's, which reveals it
        fields[required(HAS_MIXER, HAS_MIXER_ANSWERS)] = _select(HAS_MIXER, list(HAS_MIXER_ANSWERS))
        fields |= floor
    if WATER_CHOICE in questions:
        fields[required(WATER_CHOICE, choices)] = _select(WATER_CHOICE, choices)
    if WATER_TEMPERATURE in questions:
        bounds = water_temperature_bounds(circuit_kind(circuit))
        fields[number(WATER_TEMPERATURE)] = _number(*bounds, 0.5, "°C")
    if HAS_MIXER not in questions:
        fields |= floor
    if FLOOR_CHOICE in questions:
        fields[required(FLOOR_CHOICE, WATER_ANSWERS)] = _select(WATER_CHOICE, list(WATER_ANSWERS))
    if FLOOR_TEMPERATURE in questions:
        fields[number(FLOOR_TEMPERATURE)] = _number(*CIRCUIT_BOUNDS[FLOOR_TEMPERATURE], 0.5, "°C")
    if "max_flow" in questions:
        fields[number("max_flow")] = _number(*CIRCUIT_BOUNDS["max_flow"], 1, "°C")
    return vol.Schema(fields)


class CircuitWaterFlow(RepairsFlow):
    """W32: which water the circuits get, asked of one circuit after another
    (``circuits_to_answer``), each on its own form, which shows again with the fields an answer
    reveals. Each circuit's answer is stored as soon as it is whole, by the options' save, which
    sets the entry up again; the issue stays while a circuit is left. Every answer is judged on
    the options as they are then: a circuit answered, removed or changed meanwhile is asked no
    more, and the next one is. What the settings' form refuses or warns of once is refused and
    warned of here; the answers go into the circuit's own fields, changed in the settings
    later."""

    def __init__(self, entry_id: str) -> None:
        self._entry_id = entry_id
        self._circuit: str | None = None  # the circuit asked about now
        self._answers: dict[str, Any] = {}  # its answers so far, in the plugin's own units
        self._questions: set[str] = set()  # what its form shows
        self._shown: Mapping[str, Any] = {}  # I14.13: the numbers shown in °F
        self._told: dict[str, Any] = {}  # each warning given, with what it was for

    def _waiting(self, options: Mapping[str, Any]) -> dict[str, str]:
        """The circuits still to answer, each with its form's step."""
        return circuits_to_answer(options)

    def _asked(
        self, options: Mapping[str, Any], stored: Mapping[str, Any], fed: Collection[str]
    ) -> set[str]:
        """What the form asks of the circuit, as answered so far."""
        return water_questions(options, stored, self._answers, fed)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return self._next()

    async def async_step_straight(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        return self._answered(STRAIGHT_STEP, user_input)

    async def async_step_other(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return self._answered(OTHER_STEP, user_input)

    def _next(self) -> RepairsFlowResult:
        """The form of the first circuit still to answer; the end where none is left."""
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="not_running")
        waiting = self._waiting(entry.options)
        self._circuit = next(iter(waiting), None)
        self._answers = {}
        self._told = {}
        if self._circuit is None:
            return self.async_create_entry(data={})
        return self._form(entry.options, waiting[self._circuit])

    def _stored(self, options: Mapping[str, Any]) -> tuple[int, dict[str, Any], list[str]]:
        """The circuit asked about as stored now: its place in the list, itself, and the rooms it
        feeds."""
        from .config_flow import _circuit_list, circuit_rooms
        from .vtherm_link import rooms

        circuits = _circuit_list(options)
        index = next(
            k
            for k, circuit in enumerate(circuits)
            if isinstance(circuit, Mapping) and str(circuit.get("id")) == self._circuit
        )
        circuit = dict(circuits[index])
        fed = circuit_rooms(circuit, circuit, {}, rooms(self.hass), every_room=len(circuits) == 1)
        return index, circuit, fed

    def _form(
        self, options: Mapping[str, Any], step: str, errors: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        from .config import NEEDED_TEMPERATURE, circuit_label, text_placeholders
        from .config_flow import (
            _degrees,
            hot_floor_placeholders,
            in_system_unit,
            lowest_water_text,
        )
        from .units import system_unit

        index, stored, fed = self._stored(options)
        self._questions = self._asked(options, stored, fed)
        system = system_unit(self.hass.config.units.temperature_unit)
        schema, self._shown = in_system_unit(
            circuit_water_schema(self._questions, {**stored, **self._answers}), system
        )
        return self.async_show_form(
            step_id=step,
            data_schema=schema,
            errors=errors or {},
            description_placeholders={
                **text_placeholders(system),
                **hot_floor_placeholders(system),
                "name": circuit_label(stored, index),
                "needed": _degrees(stored.get(NEEDED_TEMPERATURE), system),
                "lowest_water": lowest_water_text(options, system),
            },
        )

    def _answered(self, step: str, user_input: dict[str, Any] | None) -> RepairsFlowResult:
        from .config_flow import answers_in_own_units
        from .const import CIRCUITS
        from .units import system_unit

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None:
            return self.async_abort(reason="not_running")
        options = entry.options
        if (
            user_input is None
            or self._circuit is None
            or self._waiting(options).get(self._circuit) != step
        ):
            return self._next()  # answered elsewhere, removed or of another kind meanwhile
        system = system_unit(self.hass.config.units.temperature_unit)
        self._answers |= dict.fromkeys(self._questions)  # one emptied is no answer
        self._answers |= answers_in_own_units(user_input, self._shown, system)
        index, stored, fed = self._stored(options)
        if (asked := self._asked(options, stored, fed)) - self._questions:
            return self._form(options, step)  # an answer revealed a question
        circuit = with_water_answers(options, stored, self._answers, fed, asked)
        circuits = list(options[CIRCUITS])
        circuits[index] = circuit
        changed = {**options, CIRCUITS: circuits}
        if errors := self._errors(options, changed, circuit, stored, fed):
            return self._form(options, step, errors)
        if entry_busy(self.hass, self._entry_id):
            # The entry is being set up again, after the circuit before: a save now would be
            # stored and not followed. Asked again, the answers kept.
            return self._form(options, step, {"base": "entry_busy"})
        circuits[index] = with_hot_floor_kept(circuit)
        self.hass.config_entries.async_update_entry(entry, options={**options, CIRCUITS: circuits})
        return self._next()

    def _errors(
        self,
        options: Mapping[str, Any],
        changed: Mapping[str, Any],
        circuit: dict[str, Any],
        stored: Mapping[str, Any],
        fed: Collection[str],
    ) -> dict[str, str]:
        """What the settings' form would refuse in the circuit as answered, then its warnings, all
        at once, given once for the same answers."""
        from .config_flow import (
            _feeds_unmixed_floor,
            circuit_warnings,
            circuit_water_error,
            options_blockers,
            warnings_new,
        )

        if error := circuit_water_error(options, circuit, fed):
            return error
        if _feeds_unmixed_floor(circuit) and circuit.get("max_flow") is None:
            return {"max_flow": "max_flow_needed_for_underfloor"}
        before = options_blockers(options) or ()
        after = options_blockers(changed) or ()
        for problem in _HIGHEST_WATER_PROBLEMS:
            if problem in after and problem not in before:
                return {"max_flow" if "max_flow" in self._questions else "base": problem}
        warnings, about = circuit_warnings(options, circuit, stored, self._questions)
        if not warnings_new(about, self._told):
            return {}
        self._told |= about
        return warnings


class FloorWaterFlow(CircuitWaterFlow):
    """The owner, 2026-12-26: which water a floor sharing a straight circuit with radiators gets
    while it heats alone (``floors_to_answer``), asked, checked and stored as the circuits' water
    is."""

    def _waiting(self, options: Mapping[str, Any]) -> dict[str, str]:
        """The one asked about stays asked until it is chosen, whatever rooms VT holds meanwhile;
        with none known — VT reloading — every floor not chosen for counts."""
        from .vtherm_link import rooms

        open_now = {str(circuit["id"]): FLOOR_STEP for circuit in _floors_unanswered(options)}
        known = rooms(self.hass)
        waiting = floors_to_answer(options, known) if known else open_now
        if self._circuit in open_now:
            waiting[self._circuit] = FLOOR_STEP
        return waiting

    def _asked(
        self, options: Mapping[str, Any], stored: Mapping[str, Any], fed: Collection[str]
    ) -> set[str]:
        return floor_questions(options, stored, self._answers, fed)

    async def async_step_floor(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return self._answered(FLOOR_STEP, user_input)


def with_water_answers(
    options: Mapping[str, Any],
    stored: Mapping[str, Any],
    answers: Mapping[str, Any],
    fed: Collection[str],
    asked: Collection[str],
) -> dict[str, Any]:
    """W32: the circuit ``stored`` with the repair's answers as its form would store them: only
    what was ``asked``, a curve of its own with the slope it starts from, a highest water entered
    with its too-hot alarm, one emptied without; an excess left from another kind of mixer goes,
    as does an answer the form asks no more with this mixer (``without_other_kinds_answers``)."""
    from .config import WATER_EXCESS
    from .config_flow import (
        MAX_FLOW_ALARM,
        MAX_FLOW_ALARM_MIN,
        circuit_alarm_error,
        circuit_fields,
        mixer_kind,
        with_own_slopes,
        without_other_kinds_answers,
    )
    from .core.alarms import CIRCUIT_ALARM_MIN, CIRCUIT_ALARM_RISE_K

    given = {key: answers[key] for key in asked if answers.get(key) not in (None, "")}
    answered = {**stored, **given}
    shown = {*asked, *circuit_fields(options, answered, fed=fed)}
    kept = without_other_kinds_answers(stored, answered, shown)
    circuit = {key: value for key, value in kept.items() if key not in asked} | given
    if mixer_kind(circuit) != mixer_kind(stored):
        circuit.pop(WATER_EXCESS, None)
    if "max_flow" in given:
        if circuit.get(MAX_FLOW_ALARM) is None or circuit_alarm_error(circuit):
            circuit[MAX_FLOW_ALARM] = given["max_flow"] + CIRCUIT_ALARM_RISE_K
        circuit.setdefault(MAX_FLOW_ALARM_MIN, CIRCUIT_ALARM_MIN)
    elif "max_flow" in asked:  # emptied: no maximum, no alarm above it
        circuit.pop(MAX_FLOW_ALARM, None)
        circuit.pop(MAX_FLOW_ALARM_MIN, None)
    return with_own_slopes(circuit, fed)


def with_hot_floor_kept(circuit: Mapping[str, Any]) -> dict[str, Any]:
    """W32: the circuit as stored: a floor's highest water confirmed above what makers allow is
    kept with the value confirmed, one confirmed for another value goes (I22.18)."""
    from .config_flow import MAX_FLOW_CONFIRMED, hot_floor

    found = {key: value for key, value in circuit.items() if key != MAX_FLOW_CONFIRMED}
    if hot_floor(found):
        found[MAX_FLOW_CONFIRMED] = found["max_flow"]
    return found


def entry_busy(hass: HomeAssistant, entry_id: str) -> bool:
    """The entry is being set up, unloaded or reloaded — Home Assistant holds its setup lock
    for all of these — so its stores are about to be written by the entry itself."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None:
        return False
    if entry.state in (ConfigEntryState.SETUP_IN_PROGRESS, ConfigEntryState.UNLOAD_IN_PROGRESS):
        return True
    lock = getattr(entry, "setup_lock", None)
    return lock is not None and lock.locked()


async def async_release(
    hass: HomeAssistant, entry_id: str, second: Collection[str] | None = None
) -> Callable[[], None] | None:
    """Forget an owed hand-back: in the running unit, or in the stores the last run left — the
    boiler's, or, with ``second``, that of the circuit it mixes itself through these setpoints'
    entities (W32); never the one beside it. What tells of anything still owed then, for the
    caller to run once the notice confirmed is gone."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None:
        return None
    if second is None:
        # The user stated that the boiler runs on its own: the notice of a lost memory is settled.
        ir.async_delete_issue(hass, DOMAIN, f"{UNREADABLE_ISSUE}_{entry_id}")
    if entry.state is not ConfigEntryState.LOADED:
        # Disabled, or its options unreadable.
        return await _async_release_stored(hass, entry_id, second)
    coordinator = entry.runtime_data
    unit = coordinator.control or coordinator.hand_back_unit
    if unit is not None:
        await unit.async_release_owed_hand_back(second)  # after an attempt on its way (P-51)
        tell_again: Callable[[], None] = unit.tell_owed_again
        return tell_again
    # No unit: the options that took the boiler are gone; the store keeps what was owed.
    _LOGGER.warning("The owed hand-back is settled by hand, as the user confirmed")
    state = _settled(coordinator.stored_control, second)
    coordinator.stored_control = state
    await coordinator.async_save_control_now()
    return partial(_report_stored, hass, entry_id, state)


def _settled(state: Mapping[str, Any], second: Collection[str] | None) -> dict[str, Any]:
    """A stored control state once the user confirmed: nothing of the boiler's owed, or — with
    ``second`` — nothing of the circuit it mixes itself through these entities, nor what names
    none (W32). The rest of what is owed stays, and so does that circuit's fault."""
    from .second_drive import without_holds

    if second is None:
        return {**state, "controlling": False, "hand_back_pending": False}
    return {**state, **without_holds(state, second)}


def _report_stored(hass: HomeAssistant, entry_id: str, state: Mapping[str, Any]) -> None:
    """The notice of what a stored control state still owes, the boiler's first; none without."""
    from .control import report_owed_hand_back
    from .second_drive import stored_debts, stored_hold

    if owes_hand_back(state):
        report_owed_hand_back(hass, entry_id, persistent=True)
    elif stored_hold(state):
        report_owed_hand_back(hass, entry_id, persistent=True, second=stored_debts(state))


async def _async_release_stored(
    hass: HomeAssistant, entry_id: str, second: Collection[str] | None
) -> Callable[[], None]:
    """The control store and the entry store's copy say nothing is owed any more of what the user
    spoke of (``_settled``). A control store that cannot be read is written afresh from what could
    be read, as the user stated that the boiler was returned. What else is owed stays stored: the
    next start hands it back (W32)."""
    from homeassistant.helpers.importlib import async_import_module

    await async_import_module(hass, f"{__package__}.coordinator")
    from .coordinator import async_read_control_state, control_store, main_store

    entry = hass.config_entries.async_get_entry(entry_id)
    options = entry.options if entry is not None else {}
    main = main_store(hass, entry_id)
    control = control_store(hass, entry_id)
    read = await async_read_control_state(hass, entry_id, options, main=main, control=control)
    _LOGGER.warning("The owed hand-back is settled by hand, as the user confirmed")
    state = _settled(read.state, second)
    if second is None or state != read.state:
        await control.async_save(state)
        if isinstance(read.main, dict):
            await main.async_save(
                {**read.main, "control": state, CONTROL_STORE_MARKER: CONTROL_STORE_VERSION}
            )
    return partial(_report_stored, hass, entry_id, state)


# I22.17 (the owner, 2026-12-08): the rooms VT's central boiler can never call for on their own,
# raised by the coordinator after its look at them (``check_rooms_cannot_call``). A warning, not
# fixable: what to change is in VT, and the plugin changes nothing there. I24.3: one issue per
# room, its ID ending in the room's stable key (``advice.room_key``), so "Ignore" holds for each
# room and a room added later is shown; an advice issue that lasts (``advice``).
CANNOT_CALL_ISSUE = ROOM_CANNOT_CALL
_NOT_KNOWN = "—"


class RoomNames(Protocol):
    """What names a room: ``VThermLink``'s room and thermostat names."""

    def zone_name(self, entity_id: str) -> str: ...

    def thermostat_name(self, entity_id: str) -> str: ...


def room_label(link: RoomNames, zone_id: str) -> str:
    """A room as the Boiler page names it: its room's name, and a thermostat under a parent by
    both (I14.8)."""
    room, own = link.zone_name(zone_id), link.thermostat_name(zone_id)
    return room if own in (room, zone_id) else f"{room} ({own})"


def room_labels(
    link: RoomNames,
    rooms: Sequence[CannotCallRoom],
    handed_over: Collection[str],
    last: Mapping[str, str],
) -> dict[str, str]:
    """Each named room's name: as the link gives it while VT holds its thermostat
    (``handed_over``), else the name it had — so VT reloading its thermostats leaves the issue's
    text as it is —, else what the link gives."""
    return {
        room.zone_id: last[room.zone_id]
        if room.zone_id not in handed_over and room.zone_id in last
        else room_label(link, room.zone_id)
        for room in rooms
    }


def room_cannot_call_issue(
    room: CannotCallRoom, thresholds: VtThresholds, name: str, key: str
) -> Advice:
    """I24.3: the issue of one room — ``key`` its stable key — with its placeholders: ``room``
    its name, ``entity`` its thermostat's entity (two rooms of one name told apart), ``waited``
    its wait over the last week in hours (to the half hour, so the text changes at most every
    30 minutes), ``power`` and ``devices`` its power and heating devices in VT, ``threshold`` and
    ``device_threshold`` VT's power and device thresholds; "—" where not known. Its state: the
    room's entity and figures, for the rule to go on after a restart."""
    return Advice(
        CANNOT_CALL_ISSUE,
        CANNOT_CALL_ISSUE,
        {
            "room": name or room.zone_id,
            "entity": room.zone_id,
            "waited": _hours(room.waiting_s),
            "power": _watts(room.power_w),
            "devices": _count(room.devices),
            "threshold": _watts(thresholds.power_w),
            "device_threshold": _count(thresholds.devices),
        },
        subject=key,
        state={"zone": room.zone_id, **room.to_state()},
    )


def _finite(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) and value >= 0 else None


def _hours(seconds: object) -> str:
    """Seconds as hours to the half hour: ``"3.5 h"``."""
    found = _finite(seconds)
    return _NOT_KNOWN if found is None else f"{round(found / 1800) / 2:g} h"


def _watts(value: object) -> str:
    """Watts, whole: ``"800 W"``."""
    found = _finite(value)
    return _NOT_KNOWN if found is None else f"{round(found)} W"


def _count(value: object) -> str:
    found = _finite(value)
    return _NOT_KNOWN if found is None else str(int(found))


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    data = data if isinstance(data, dict) else {}
    entry_id = data.get("entry_id")
    if issue_id.startswith("hand_back_owed_") and isinstance(entry_id, str):
        # W32: as the notice stands at this moment, which is what the dialog shows.
        second = data.get("second")
        named = tuple(second.split(",")) if isinstance(second, str) else None
        return ReturnedByHandFlow(entry_id, named)
    if issue_id.startswith(f"{LATCHED_ISSUE}_") and isinstance(entry_id, str):
        return ResumeControlFlow(entry_id)
    if issue_id.startswith("vt_reload_once_"):
        return ReloadVtFlow()
    if issue_id.startswith("vt_thermostats_not_counted_") and isinstance(entry_id, str):
        subject = data.get("subject")
        return OutsideBoilerFlow(entry_id, subject if isinstance(subject, str) else None)
    if issue_id.startswith(f"{TECHNOLOGY_ISSUE}_") and isinstance(entry_id, str):
        return BoilerTechnologyFlow(entry_id)
    if issue_id.startswith(f"{CIRCUIT_WATER_ISSUE}_") and isinstance(entry_id, str):
        return CircuitWaterFlow(entry_id)
    if issue_id.startswith(f"{FLOOR_WATER_ISSUE}_") and isinstance(entry_id, str):
        return FloorWaterFlow(entry_id)
    review = data.get("review")
    if issue_id.startswith("changed_default_") and isinstance(entry_id, str) and review:
        return ChangedDefaultFlow(entry_id, str(review))
    return ConfirmRepairFlow()
