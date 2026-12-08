"""Repair flows: the user settles what the plugin cannot."""

from __future__ import annotations

import logging
import math
from collections.abc import Collection, Mapping, Sequence
from typing import Any, Protocol

# Home Assistant validates with probatio, voluptuous's successor, and types its flows with it
# (2026.10; the developer blog of 2026-09-30): imported by its own name, as core does.
import probatio as vol
from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow, RepairsFlowResult
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .advice import ROOM_CANNOT_CALL
from .const import CONTROL_STORE_MARKER, CONTROL_STORE_VERSION, DOMAIN, UNREADABLE_ISSUE
from .core.advice import Advice
from .core.zone_call import CannotCallRoom, VtThresholds

_LOGGER = logging.getLogger(__name__)


class ReturnedByHandFlow(RepairsFlow):
    """A hand-back is owed that cannot get through — its target replaced or gone for good. The
    user confirms that the boiler runs on its own control again; the plugin then forgets what
    it owed, stops retrying, and lets the options change the target."""

    def __init__(self, entry_id: str) -> None:
        self._entry_id = entry_id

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
            await async_release(self.hass, self._entry_id)
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))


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


async def async_release(hass: HomeAssistant, entry_id: str) -> None:
    """Forget an owed hand-back: in the running unit, or in the stores the last run left."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None:
        return
    # The user stated that the boiler runs on its own: the notice of a lost memory is settled.
    ir.async_delete_issue(hass, DOMAIN, f"{UNREADABLE_ISSUE}_{entry_id}")
    if entry.state is not ConfigEntryState.LOADED:
        await _async_release_stored(hass, entry_id)  # disabled, or its options unreadable
        return
    coordinator = entry.runtime_data
    unit = coordinator.control or coordinator.hand_back_unit
    if unit is not None:
        await unit.async_release_owed_hand_back()  # after an attempt on its way (P-51)
        return
    # No unit: the options that took the boiler are gone; the store keeps what was owed.
    _LOGGER.warning("The owed hand-back is settled by hand, as the user confirmed")
    coordinator.stored_control = {
        **coordinator.stored_control,
        "controlling": False,
        "hand_back_pending": False,
    }
    await coordinator.async_save_control_now()


async def _async_release_stored(hass: HomeAssistant, entry_id: str) -> None:
    """The control store and the entry store's copy say nothing is owed any more. A control
    store that cannot be read is written afresh from what could be read, as the user stated
    that the boiler was returned."""
    from homeassistant.helpers.importlib import async_import_module

    await async_import_module(hass, f"{__package__}.coordinator")
    from .coordinator import async_read_control_state, control_store, main_store

    entry = hass.config_entries.async_get_entry(entry_id)
    options = entry.options if entry is not None else {}
    main = main_store(hass, entry_id)
    control = control_store(hass, entry_id)
    read = await async_read_control_state(hass, entry_id, options, main=main, control=control)
    _LOGGER.warning("The owed hand-back is settled by hand, as the user confirmed")
    state = {**read.state, "controlling": False, "hand_back_pending": False}
    await control.async_save(state)
    if isinstance(read.main, dict):
        await main.async_save(
            {**read.main, "control": state, CONTROL_STORE_MARKER: CONTROL_STORE_VERSION}
        )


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
    entry_id = (data or {}).get("entry_id")
    if issue_id.startswith("hand_back_owed_") and isinstance(entry_id, str):
        return ReturnedByHandFlow(entry_id)
    if issue_id.startswith("vt_reload_once_"):
        return ReloadVtFlow()
    if issue_id.startswith("vt_thermostats_not_counted_") and isinstance(entry_id, str):
        subject = (data or {}).get("subject")
        return OutsideBoilerFlow(entry_id, subject if isinstance(subject, str) else None)
    if issue_id.startswith(f"{TECHNOLOGY_ISSUE}_") and isinstance(entry_id, str):
        return BoilerTechnologyFlow(entry_id)
    review = (data or {}).get("review")
    if issue_id.startswith("changed_default_") and isinstance(entry_id, str) and review:
        return ChangedDefaultFlow(entry_id, str(review))
    return ConfirmRepairFlow()
