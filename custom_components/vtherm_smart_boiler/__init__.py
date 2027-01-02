"""Smart Boiler for Versatile Thermostat — a Versatile Thermostat plugin that runs a heating boiler.

Home Assistant is imported inside functions only, so the pure logic in ``core`` can be
imported and tested on its own.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from .const import (
    CAP_NOT_RELEASED_DEVICE,
    CAP_NOT_RELEASED_ISSUE,
    CONTROL,
    DOMAIN,
    ROOMS_HELD_LONG_ISSUE,
    UNREADABLE_ISSUE,
    VALVE_NOT_CLOSED_ISSUE,
    VALVE_OPENING_LOST_ISSUE,
    VALVE_SHUT_LATE_ISSUE,
    VALVES_NOT_KNOWN_ISSUE,
    has_control_section,
    owes_hand_back,
    stored_flag,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .config import EntryConfig
    from .control import ControlUnit
    from .coordinator import SmartBoilerConfigEntry, SmartBoilerCoordinator
    from .core.reload_carry import ReloadCarry
    from .mixing_drive import LeftValve

PLATFORMS = ("sensor", "binary_sensor", "button")
# The platforms gone, whose entities the setup removes: the switch, with its last switch — the
# Boiler page's, a setting since 2026-12-05. (Beta.2's hot-water number is left for the user to
# delete, as its upgrade note says.)
RETIRED_PLATFORMS = ("switch",)
# The repair issues no version raises any more, each ``<key>_<entry>_<…>``: one an earlier version
# left open goes as the entry starts. I20.7: a quiet thermometer is named where the plugin judges
# its room, no longer an issue of its own (the owner's decision of 2026-12-06).
RETIRED_ISSUES = ("thermometer_quiet",)
# I11.2: the action an automation switches control with (the user's decisions of 2026-11-22).
SET_CONTROL = "set_control"
# The notice asking what is wired to the gateway's thermostat terminals (answer K, X6). I24.2, live
# state: control's blocker until the answer is stored.
KIND_ISSUE = "thermostat_kind_missing"
# An entity the options name that Home Assistant removed: one repair issue per entity (P-19).
# I24.2, live state: the input is gone now; persistent already, it goes once it is back or no
# longer named.
REMOVED_ISSUE = "entity_removed"
# W42-D1 (a): a mixing valve the last run still held and the plugin no longer drives — its
# hand-back failed, or was never made — told lastingly, one issue per entity: persistent and
# fixable (Home Assistant's own confirm flow, which calls nothing of the plugin). Its hold stays
# stored, so each setup tells it again, until the notice goes: on the user's confirmation (the
# plugin follows Home Assistant's removal of it), or once a circuit drives the entity again. It
# outlives the entry.
MIXING_LEFT_ISSUE = "mixing_left"
# Y1's migration: stored alarm reactions decision 7 no longer offers were removed (a warning).
# I24.2: a notice of an update — persistent already, told once, kept until the entry goes; neither
# kind's rule changes it.
REACTIONS_REMOVED_ISSUE = "reactions_removed"
# I12's migration: demand settings VT's central boiler must be given now were set (a warning).
# I24.2: a notice of an update, as above.
VT_SETTINGS_ISSUE = "vt_settings_moved"
# I12.10: the plugin's frost protection gone at migration 24, told once where control was set up.
# I24.2: a notice of an update, as above.
FROST_ISSUE = "frost_moved_to_vt"
# W33-D2: the outdoor cut-off on by default after the upgrade (minor version 35), told once where
# control was set up — persistent and fixable (Home Assistant's confirm flow): acknowledged, it
# goes; it goes too once the stored cut-off differs from its defaults, or the entry is
# monitoring only (checked at each setup). Never raised again.
CUTOFF_ON_ISSUE = "outdoor_cutoff_on"
# W33-D13: the stored outdoor cut-off cannot be used, so it is off and control runs. Live state,
# as ``control_options_invalid``: raised or deleted at each setup from the stored value.
CUTOFF_INVALID_ISSUE = "outdoor_cutoff_invalid"
# W61 (R9): the stored guard of open valves cannot be used, so it holds nothing and control runs.
# Live state as above: raised or deleted at each setup from the stored value.
VALVE_GUARD_INVALID_ISSUE = "valve_guard_invalid"
# W4: the stored least pause after heating cannot be used, so there is none and control runs.
# Live state as above.
LEAST_PAUSE_INVALID_ISSUE = "least_pause_invalid"
# The issues a control unit raises for a hand-back without a latch (decision 7, Y1).
HAND_BACK_ISSUES = ("hand_back_boiler_link_lost", "hand_back_control_error")
# I22.2: "heat hot water now" as a request, for automations and administrators.
HEAT_HOT_WATER_NOW = "heat_hot_water_now"
# SB-10 (decision 12): a setup that failed where the house goes unheated — one issue per entry,
# its translation key saying whether that is known or only possible. I24.2, live state.
NOT_HEATED_ISSUE = "setup_failed_not_heated"
# I23.5: a settings save's reload carries control without a hand-back — the options listener's
# request, by entry: the task that awaits that reload; and what the unloading run carried, by
# entry, for the next run. In memory only: a restart or a crash never sees either.
CARRY_REQUEST_KEY = f"{DOMAIN}_carry_request"
CARRY_KEY = f"{DOMAIN}_reload_carry"
# I23.5 (R4.1): by entry, the timer at a passed carry's window end that drops it where no setup
# took it, and tells of the hand-back owed; cancelled by the setup that takes it.
CARRY_EXPIRY_KEY = f"{DOMAIN}_reload_carry_expiry"


# Loaded through Home Assistant's import executor before first use: importing them in the event
# loop would read them from disk there.
_RUNTIME_MODULES = (
    "boiler_decider",
    "config",
    "coordinator",
    "control",
    "dashboard",
    "device_template_loader",
    "feature_manager",
    "entity",
    "heat_now_return",
    "hot_water_request",
    "journal",
    "panel",
    "valve_writer",
    "websocket_api",
)


def _count_failed(hass: HomeAssistant, place: str) -> None:
    """W68: the error being caught now among the plugin's failed reads."""
    from .failed_reads import count_failed

    count_failed(hass, place)


async def async_setup_entry(hass: HomeAssistant, entry: SmartBoilerConfigEntry) -> bool:
    # I23.5 (R3.1): what the last run carried through a settings save is taken first, whatever
    # follows — a setup that fails, now or later, never leaves it for another setup to use.
    carry: ReloadCarry | None = hass.data.get(CARRY_KEY, {}).pop(entry.entry_id, None)
    _cancel_carry_expiry(hass, entry.entry_id)  # a setup follows: its own rules hold
    from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
    from homeassistant.helpers.importlib import async_import_module

    for module in _RUNTIME_MODULES:
        await async_import_module(hass, f"{__package__}.{module}")

    from homeassistant.util import dt as dt_util

    from . import dashboard, feature_manager
    from .boiler_decider import BoilerDecider
    from .config import ConfigError, EntryConfig
    from .control import ControlUnit
    from .coordinator import SmartBoilerCoordinator
    from .heat_now_return import HeatNowReturn, carry_over_issues
    from .hot_water_request import HotWaterRequest
    from .journal import Journal
    from .panel import (
        async_add_cards,
        async_apply_setting,
        async_remove_cards,
    )
    from .valve_writer import async_tell_left
    from .websocket_api import async_setup_websocket

    try:
        async_setup_websocket(hass)  # the Boiler page's commands (I10.2), once per run
    except Exception:  # the page's matter: the monitor, control and a hand-back owed go on
        _count_failed(hass, "page")
        logging.getLogger(__name__).exception(
            "The Smart Boiler page's commands could not be registered"
        )
    _delete_retired_issues(hass, entry)
    # The device files read and checked once per run, a broken one told (T3), before the options
    # are read: what each connection can do comes from them (T4). A connection no checked file
    # gives monitors only; the monitor, and a hand-back owed, go on.
    from .device_template_loader import async_read_device_files

    await async_read_device_files(hass)
    try:
        # A control section that cannot be used leaves control out, not the whole entry: the
        # monitor keeps running, and a hand-back still owed goes out.
        config = EntryConfig.from_options(entry.options, strict_control=False)
    except (AttributeError, ConfigError, KeyError, TypeError, ValueError) as err:
        # Options this version cannot read — an option a later check refuses, a hand edit, a
        # section of another shape (PB-06) — stop the entry with a reason, and a boiler the last
        # run held is not forgotten.
        await _async_report_owed_from_store(hass, entry)
        await async_tell_left(hass, entry.entry_id)  # W9: nor a valve it held open
        if isinstance(err, ConfigError):
            code, subject = err.code, err.subject or "-"
        else:
            logging.getLogger(__name__).error("The options cannot be read: %s", err)
            code, subject = "unreadable_options", "-"
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="invalid_options",
            # P-74: the reason in the user's language, as the options form shows it.
            translation_placeholders={
                "reason": await _async_options_error_text(hass, code),
                "subject": subject,
            },
        ) from err
    # PB-55: the registry entry of every entity the options name, as setup starts — the follower
    # is registered last, so a rename or removal during setup is found by these at its end.
    registered = _registry_ids(hass, entry)
    coordinator = SmartBoilerCoordinator(hass, entry, config)
    forwarded = False
    try:
        # What the last run left, first: a hand-back it owed is made before anything else can
        # fail, and the unit that makes it is the one that runs (P-05, C14).
        await coordinator.async_load()
        # W9: the rooms' valves it held open, whatever the settings are now; never raises.
        await coordinator.valve_writer.async_load()
        coordinator.journal = Journal(hass, entry.entry_id)
        await coordinator.journal.async_load()
        # I22: the hot-water request, and what the removed built-in "heat now" still owes —
        # a setpoint it left raised, put back once the entry runs (I22.4).
        coordinator.hot_water_request = HotWaterRequest(hass, coordinator)
        await coordinator.hot_water_request.async_load()
        coordinator.heat_now_return = HeatNowReturn(hass, coordinator)
        await coordinator.heat_now_return.async_load()
        # W42: before any unit is made, whatever the settings are now — the mixing valves the last
        # run still held and no circuit takes back. The boiler's own hand-back, below, waits for
        # none of it: the state without those no longer left is saved after it.
        dropped = _tell_left_valves(coordinator, config)
        if config.control.configured:
            raw = control_as_run(entry.options)
            control = ControlUnit(hass, coordinator, config.control, raw=raw)
            control.restore(coordinator.stored_control, carry)
            coordinator.control = control
            # W61: what VT asks before its boiler's command; it registers at the setup's end, and
            # only with something to answer: VT has one place, which another plugin may need.
            coordinator.boiler_decider = BoilerDecider(
                hass,
                wanted=_holds_heating_back(config) or control.may_hold_valves,
                vt_heat=control._vt_heat,
            )
        else:
            coordinator.hand_back_unit = _hand_back_unit(
                hass, coordinator, config, coordinator.stored_control, carry
            )
            if coordinator.hand_back_unit is None:
                # No unit's restore reads the store: the cap's flag is told here, once (W18).
                await _async_warn_cap_left(coordinator, config)
            await _async_forget_control_session(coordinator)
            _forget_latch_issue(hass, entry)
        # W42: from here, with the units made and the setup's own notices cleared, a notice the
        # user confirms takes its hold away.
        entry.async_on_unload(_follow_confirmed_valves(hass, coordinator))
        for unit in _units(coordinator):
            await unit.async_hand_back_owed(dt_util.utcnow().timestamp())
        if dropped:
            await _async_save_told_valves(coordinator)
        _report_control_problem(hass, entry, config)
        _report_outdoor_cutoff(hass, entry, config)
        _report_valve_guard(hass, entry, config)
        _report_least_pause(hass, entry, config)
        _report_thermostat_kind(hass, entry, config)
        _report_technology(hass, entry, config)
        _report_circuit_water(hass, entry, config)
        _report_changed_defaults(hass, entry)
        entry.async_on_unload(
            coordinator.async_add_listener(lambda: _report_floor_water(hass, entry, config))
        )
        entry.async_on_unload(
            coordinator.async_add_listener(lambda: _report_floor_limit(hass, entry, config))
        )
        await coordinator.async_start()
        await coordinator.async_config_entry_first_refresh()
        for unit in _units(coordinator):
            await unit.async_start()
        entry.runtime_data = coordinator
        # O1 (I17.3): from here an "off" reaches this run; one handed over since its stores were
        # read is taken now, before anything can wait — never left for the run after it.
        coordinator.take_handed_wish()
        await coordinator.async_load_texts()  # the coded lists' texts (P-39)
        forwarded = True  # before: a forward that fails part-way leaves platforms set up
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        if coordinator.control is not None:
            # I11.3: the wish the control store kept comes back at once, where the control
            # switch gave it back when added (P-11); with none stored, control is off.
            await coordinator.control.async_restore_enabled(coordinator.control.stored_wish is True)
        feature_manager.async_attach(hass, coordinator)
        # W9: with the option off, or no control, too: what the last run left is closed.
        coordinator.valve_writer.start()
        entry.async_on_unload(entry.add_update_listener(_async_options_updated))
        # The journal (I10.6) follows from here: the start, then each change.
        entry.async_on_unload(coordinator.journal.async_follow(coordinator))
        _register_set_control(hass, entry)
        coordinator.async_start_background()
        coordinator.hot_water_request.async_start()
        if coordinator.hot_water_request.available:
            _register_hot_water_request(hass, entry)
        carry_over_issues(hass)
        coordinator.heat_now_return.async_start()
        # Renames and removals are followed only for an entry that runs (P-19).
        entry.async_on_unload(_follow_entities(hass, entry, coordinator, registered))
        _forget_not_heated(hass, entry)  # the plugin runs: a failed setup's issue goes (SB-10)
        # Last, once nothing can fail: a failed setup removes nothing from the registry (PB-07).
        _remove_stale_entities(hass, entry, coordinator)
        # The Boiler page in the sidebar as the setting says, and its cards in the card picker
        # while the entry runs (I10.8) — a display's matter: failing, they leave the entry
        # running.
        try:
            await async_apply_setting(hass, entry)
        except Exception:
            _count_failed(hass, "page")
            logging.getLogger(__name__).exception("The Smart Boiler page could not be put in place")
        try:
            cards = await async_add_cards(hass)
        except Exception:
            _count_failed(hass, "page")
            logging.getLogger(__name__).exception(
                "The Smart Boiler page's cards could not be loaded"
            )
        else:
            if cards:
                entry.async_on_unload(lambda: async_remove_cards(hass))
        # The plugin in the VTherm Dashboard, where it is installed (plan-vd-vtherm-dashboard.md,
        # VD1) — a display's matter too: failing, it leaves the entry running.
        try:
            withdraw = await dashboard.async_start(hass)
        except Exception:
            _count_failed(hass, "page")
            logging.getLogger(__name__).exception(
                "The plugin could not be declared to the VTherm Dashboard"
            )
        else:
            if withdraw is not None:
                entry.async_on_unload(withdraw)
        if coordinator.boiler_decider is not None:
            # W61 (R21): the very last, after everything that can fail or wait: VT decides anew
            # at the registration, and again once it goes. It never raises.
            entry.async_on_unload(coordinator.boiler_decider.start())
    except Exception as err:
        retried = isinstance(err, ConfigEntryNotReady)  # by Home Assistant itself, again and again
        await _async_setup_failed(hass, entry, coordinator, forwarded=forwarded, retried=retried)
        raise
    return True


def _register_set_control(hass: HomeAssistant, entry: SmartBoilerConfigEntry) -> None:
    """I11.2: the action an automation switches control with, while the entry runs — with the
    checks the settings make (on refused while a blocker that needs the user remains, off with
    the safe hand-back). A person calling it — from a dashboard, a script they start, the
    developer tools — is sent to the settings, where an administrator switches control (the
    user's decisions of 2026-11-22): only an automation's call carries no user. An automation
    started by hand ("Run", ``automation.trigger``) carries none either — Home Assistant gives
    its run a context of its own — so anyone who may run it switches control: the
    administrator's choice in writing it, said in the user guide (the user's decision of
    2026-11-22, after the test session's review)."""
    import probatio as vol
    from homeassistant.core import ServiceCall
    from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
    from homeassistant.helpers import config_validation as cv

    from .config import text_placeholders
    from .control import entry_config_of
    from .units import system_unit

    async def set_control(call: ServiceCall) -> None:
        if call.context.user_id is not None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="control_in_settings"
            )
        coordinator = getattr(entry, "runtime_data", None)
        unit = None if coordinator is None else coordinator.control
        if coordinator is None or unit is None or unit.hand_back_only:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="control_not_running"
            )
        if call.data["enabled"]:
            # O1 (I17.3): judged against the options stored, which a reload still to come
            # runs with where this run does not.
            refused = await unit.async_switch_on(entry.options)
            if refused:
                config = entry_config_of(entry.options) or coordinator.config
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=f"blocked_{refused[0]}",
                    # I14.13: each degree the text names in Home Assistant's unit.
                    translation_placeholders={
                        **text_placeholders(system_unit(hass.config.units.temperature_unit)),
                        "count": str(len(refused) - 1),
                        # W32: the circuits the reason concerns, where its text names them.
                        "circuits": config.blocker_circuits(refused[0]),
                    },
                )
        elif not await unit.async_set_enabled(False):
            # PB-39: control is off, but the boiler did not take the hand-back.
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="hand_back_failed")

    hass.services.async_register(
        DOMAIN, SET_CONTROL, set_control, schema=vol.Schema({vol.Required("enabled"): cv.boolean})
    )
    entry.async_on_unload(lambda: hass.services.async_remove(DOMAIN, SET_CONTROL))


def _register_hot_water_request(hass: HomeAssistant, entry: SmartBoilerConfigEntry) -> None:
    """I22.2: "heat hot water now" as a request, for automations and administrators — Home
    Assistant's admin action, refused to any other person. It takes no field: the one running
    entry's request (P-125). A press that is refused says why in the user's language; nothing is
    written to the boiler."""
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.core import ServiceCall
    from homeassistant.exceptions import ServiceValidationError
    from homeassistant.helpers.service import async_register_admin_service

    async def heat_hot_water_now(call: ServiceCall) -> None:
        running = entry.state is ConfigEntryState.LOADED
        coordinator = getattr(entry, "runtime_data", None) if running else None
        runner = None if coordinator is None else coordinator.hot_water_request
        refused = "not_running" if runner is None else await runner.async_request()
        if refused is not None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=f"hot_water_request_{refused}"
            )

    # Home Assistant's default schema for an admin action: no field, any refused.
    async_register_admin_service(hass, DOMAIN, HEAT_HOT_WATER_NOW, heat_hot_water_now)
    entry.async_on_unload(lambda: hass.services.async_remove(DOMAIN, HEAT_HOT_WATER_NOW))


async def _async_stop_hot_water(coordinator: SmartBoilerCoordinator) -> None:
    """The hot-water request ends, cut short by the stop and journaled; what the removed
    built-in "heat now" still owes is left in its store for the next start. Never raises."""
    if coordinator.hot_water_request is not None:
        await coordinator.hot_water_request.async_stop()
    if coordinator.heat_now_return is not None:
        await coordinator.heat_now_return.async_stop()


async def _async_options_error_text(hass: HomeAssistant, code: str) -> str:
    """P-74: an options error's text in Home Assistant's language — English where it has none,
    the code itself where no text exists."""
    from homeassistant.helpers.translation import async_get_translations

    try:
        texts = await async_get_translations(hass, hass.config.language, "options", {DOMAIN})
    except Exception:  # the entry stops with its reason all the same
        return code
    return texts.get(f"component.{DOMAIN}.options.error.{code}", code)


async def _async_setup_failed(
    hass: HomeAssistant,
    entry: SmartBoilerConfigEntry,
    coordinator: SmartBoilerCoordinator,
    *,
    forwarded: bool = False,
    retried: bool = False,
) -> None:
    """Nothing of a failed setup keeps running: the units hand back again if still owed (a
    persistent issue tells of one that did not get through), the platforms forwarded are
    unloaded — their entities go, their registry entries stay — so the next setup sets them up
    again (PB-07), then every clock, listener and task stops. Home Assistant retries a setup
    that is not ready, which hands back first again; after an error, the issue stays until a
    reload or an options change. Then, where the house is left unheated, SB-10's issue says so
    (``_report_not_heated``). Last, a mixing valve still held is told (W42), and a room's valve the
    plugin held open (W9) — not where Home Assistant tries the setup again by itself
    (``retried``): each try hands it back again, and its notice would come and go with every one."""
    from . import feature_manager
    from .control import report_owed_hand_back
    from .second_drive import stored_debts, stored_hold
    from .valve_writer import async_tell_left

    logger = logging.getLogger(__name__)
    for unit in _units(coordinator):
        await unit.async_stop()  # hands back again if still owed; never raises
    # W9: while it closes valves it must still hear VT open one, so VT is let go of after it.
    await coordinator.valve_writer.async_stop()
    try:
        feature_manager.async_detach(hass, coordinator)
    except Exception:
        _count_failed(hass, "setup")
        logger.exception("Could not let go of VT after a failed setup")
    await _async_stop_hot_water(coordinator)
    if forwarded:
        try:
            await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
        except Exception:
            _count_failed(hass, "setup")
            logger.exception("Could not unload the platforms after a failed setup")
    try:
        await coordinator.async_stop()
    except Exception:
        _count_failed(hass, "setup")
        logger.exception("Could not stop cleanly after a failed setup")
    if not coordinator.loaded:
        # The stores could not even be read: what they owe is reported from them, cautiously.
        await _async_report_owed_from_store(hass, entry)
    else:
        if not _units(coordinator) and owes_hand_back(coordinator.stored_control):
            # Owed with nothing to make it (the options that took the boiler are gone).
            report_owed_hand_back(hass, entry.entry_id, persistent=True)
        elif not _units(coordinator) and stored_hold(coordinator.stored_control):
            # The same, of the circuit the boiler mixes itself alone (W32).
            debts = stored_debts(coordinator.stored_control)
            report_owed_hand_back(hass, entry.entry_id, persistent=True, second=debts)
        _report_not_heated(hass, entry, coordinator.stored_control)
        if not retried:
            _tell_held_valves(coordinator)
    if not retried:
        await async_tell_left(hass, entry.entry_id)
    if hasattr(entry, "runtime_data"):
        # Not left for the options flow or a listener to take for a running entry.
        object.__delattr__(entry, "runtime_data")


def _holds_heating_back(config: EntryConfig) -> bool:
    """W61 (R21): whether control, as configured, can hold heating back from VT's call: the guard
    of open valves, the outdoor cut-off or the least pause after heating (W4) on. One that cannot
    be used holds nothing, so there is nothing to tell VT of it."""
    from .core.least_times import pause_problem

    options = config.control
    guard, cutoff = options.loop.control.valve_guard, options.loop.control.outdoor_cutoff
    pause = options.loop.control.least_pause
    return (
        (guard is not None and guard.on and options.valve_guard_problem is None)
        or (cutoff is not None and cutoff.on and options.outdoor_cutoff_problem is None)
        or (pause is not None and pause.on and not pause_problem(pause.minutes))
    )


def _units(coordinator: SmartBoilerCoordinator) -> list[ControlUnit]:
    return [unit for unit in (coordinator.control, coordinator.hand_back_unit) if unit is not None]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Bring an entry stored by an earlier version to this one's options."""
    from .const import REMOVED_CONTROL_OPTIONS
    from .control_config import MIGRATED_HARD_MIN

    if entry.version > 1:
        return False  # from a newer version: nothing here can read it
    # T4: the device files read first, as the setup reads them — what a connection can do
    # comes from them.
    from homeassistant.helpers.importlib import async_import_module

    await async_import_module(hass, f"{__package__}.device_template_loader")
    from .device_template_loader import async_read_device_files

    await async_read_device_files(hass)
    if entry.minor_version < 2:
        options = dict(entry.options)
        boiler = options.get("boiler")
        if isinstance(boiler, dict) and "shared_return" in boiler:
            options["boiler"] = {k: v for k, v in boiler.items() if k != "shared_return"}
        control = options.get(CONTROL)
        if isinstance(control, dict):
            options[CONTROL] = {
                key: value for key, value in control.items() if key not in REMOVED_CONTROL_OPTIONS
            }
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    if entry.minor_version < 3:
        # X6 (decision 2): the lowest water temperature's default became 20 °C; a control
        # section stored without one keeps 0.2.1's 25 °C, so no floor drops silently
        # (provisional, K4).
        options = dict(entry.options)
        control = options.get(CONTROL)
        if (
            has_control_section(options)
            and isinstance(control, Mapping)
            and control.get("hard_min") in (None, "")
        ):
            options[CONTROL] = {**control, "hard_min": MIGRATED_HARD_MIN}
        hass.config_entries.async_update_entry(entry, options=options, minor_version=3)
    if entry.minor_version < 4:
        _migrate_alarms(hass, entry)
    if entry.minor_version < 5:
        _migrate_pressure_high(hass, entry)
    if entry.minor_version < 6:
        _migrate_design_outdoor(hass, entry)
    if entry.minor_version < 7:
        _migrate_comfort_correction(hass, entry)
    if entry.minor_version < 8:
        _migrate_room_mode(hass, entry)
    if entry.minor_version < 9:
        _migrate_reference_room(hass, entry)
    if entry.minor_version < 10:
        _migrate_foreign_heat(hass, entry)
    if entry.minor_version < 11:
        _migrate_zone_values(hass, entry)
    if entry.minor_version < 12:
        _migrate_correction_range(hass, entry)
    if entry.minor_version < 13:
        _migrate_building(hass, entry)
    if entry.minor_version < 14:
        _migrate_room_values(hass, entry)
    if entry.minor_version < 15:
        _migrate_topics(hass, entry)
    if entry.minor_version < 16:
        _migrate_monitor_mode(hass, entry)
    if entry.minor_version < 17:
        _migrate_relay_reads(hass, entry)
    if entry.minor_version < 18:
        _migrate_read_backs(hass, entry)
    if entry.minor_version < 19:
        _migrate_highest_water(hass, entry)
    if entry.minor_version < 20:
        _migrate_circuit_zones(hass, entry)
    if entry.minor_version < 21:
        # The count by zones written here once went with I12's demand settings (22).
        hass.config_entries.async_update_entry(entry, minor_version=21)
    if entry.minor_version < 22:
        _migrate_vt_decides(hass, entry)
    if entry.minor_version < 23:
        _migrate_learning_pauses(hass, entry)
    if entry.minor_version < 24:
        _migrate_frost(hass, entry)
    if entry.minor_version < 25:
        _migrate_rooms_from_vt(hass, entry)
    if entry.minor_version < 26:
        _migrate_modulation_cap(hass, entry)
    if entry.minor_version < 27:
        _migrate_monitor_values(hass, entry)
    if entry.minor_version < 28:
        _migrate_curve_slope(hass, entry)
    if entry.minor_version < 29:
        _migrate_default_slope(hass, entry)
    if entry.minor_version < 30:
        _migrate_changed_defaults(hass, entry)
    if entry.minor_version < 31:
        _migrate_settings_rework(hass, entry)
    if entry.minor_version < 32:
        _migrate_sidebar_switch(hass, entry)
    if entry.minor_version < 33:
        _migrate_heat_now_option(hass, entry)
    if entry.minor_version < 34:
        _migrate_correction_not_offered(hass, entry)
    if entry.minor_version < 35:
        _migrate_outdoor_cutoff(hass, entry)
    if entry.minor_version < 36:
        _migrate_return_by_itself(hass, entry)
    return True


def _migrate_return_by_itself(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Minor version 36 (the owner, 2026-12-25): control no longer returns by itself after another
    controller — the latch's repair issue restores it instead —, so both options go from the
    control section, whatever they held; every other stored value stays. A control section of
    another shape is left for the reader, which names it."""
    from .control_config import without_return

    options = dict(entry.options)
    if CONTROL in options:
        options[CONTROL] = without_return(options[CONTROL])
    hass.config_entries.async_update_entry(entry, options=options, minor_version=36)


def _migrate_outdoor_cutoff(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Minor version 35 (W33, the owner's decisions of 2026-12-18): the outdoor cut-off is on by
    default at 20 °C with a 1 K band — for existing entries too. Nothing is written into the
    options: its missing keys read as their defaults, so the section control runs on stays the
    one stored. Where a write path is stored (control set up, switched on or not), one repair
    issue says so, once — persistent, and fixable with Home Assistant's confirm flow; monitoring
    only gets none (the cut-off does not act there)."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import (
        CUTOFF_DEFAULTS,
        OUTDOOR_CUTOFF_BAND,
        OUTDOOR_CUTOFF_TEMPERATURE,
        cutoff_controlled,
    )
    from .units import format_difference, format_temperature, system_unit

    tell = cutoff_controlled(entry.options)
    hass.config_entries.async_update_entry(entry, minor_version=35)
    if not tell:
        return
    system = system_unit(hass.config.units.temperature_unit)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{CUTOFF_ON_ISSUE}_{entry.entry_id}",
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=CUTOFF_ON_ISSUE,
        translation_placeholders={
            "threshold": format_temperature(
                float(CUTOFF_DEFAULTS[OUTDOOR_CUTOFF_TEMPERATURE]), system
            ),
            "band": format_difference(float(CUTOFF_DEFAULTS[OUTDOOR_CUTOFF_BAND]), system),
            # The link to the plugin's settings, where "Control mode" holds the cut-off.
            "settings": f"/config/integrations/integration/{DOMAIN}",
        },
    )


def _migrate_correction_not_offered(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Minor version 34 (I22, the owner's decision of 2026-12-08): the comfort correction is not
    offered in this version — a control section that stored it on stores it off, so the stored
    options say what runs; its limit stays as stored, for a later re-enable. Every other stored
    value stays; a control section of another shape is left for the reader, which names it."""
    from .control_config import with_correction_off

    options = dict(entry.options)
    control = options.get(CONTROL)
    if isinstance(control, Mapping):
        options[CONTROL] = with_correction_off(control)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=34)


# The option the removed "your heat hot water now script or button" field stored (I14.20).
RETIRED_HEAT_NOW_OPTION = "dhw_heat_now"


def _migrate_heat_now_option(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Minor version 33 (I22.4, the owner's decision 3 of 2026-12-08): the field "Your 'heat hot
    water now' script or button" goes with the built-in run — a script picked there is started
    from an automation on the hot-water request instead, as the upgrade note says. Its option
    goes from the stored signals; every other stored value stays. A signals section of another
    shape is left for the reader, which names it."""
    options = dict(entry.options)
    signals = options.get("signals")
    if isinstance(signals, Mapping) and RETIRED_HEAT_NOW_OPTION in signals:
        options["signals"] = {k: v for k, v in signals.items() if k != RETIRED_HEAT_NOW_OPTION}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=33)


def _migrate_sidebar_switch(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Minor version 32 (the owner's request of 2026-12-05): the Boiler page's switch became the
    setting "Boiler page in the sidebar", and the choice it held is kept — off where the switch
    was last off or is disabled, on otherwise (a switch never created too). Its last state is
    the one Home Assistant knows now, else the one it kept from the last run. The switch's
    registry entry goes at the setup, with its platform (``RETIRED_PLATFORMS``)."""
    from homeassistant.const import STATE_OFF, STATE_ON
    from homeassistant.helpers import entity_registry as er
    from homeassistant.helpers import restore_state

    from .const import SIDEBAR_PAGE

    registry = er.async_get(hass)
    found = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_{SIDEBAR_PAGE}")
    registered = registry.async_get(found) if found is not None else None
    on = True
    if registered is not None:
        state = hass.states.get(registered.entity_id)
        last = state.state if state is not None else None
        if last not in (STATE_ON, STATE_OFF):
            data = restore_state.async_get(hass)
            # Home Assistant 2026.11 keeps it by the registry entry; 2026.10, by the entity ID.
            if (stored_state := getattr(data, "async_get_stored_state", None)) is not None:
                stored = stored_state(registered.entity_id)
            else:
                stored = getattr(data, "last_states", {}).get(registered.entity_id)
            last = stored.state.state if stored is not None else None
        on = not registered.disabled and last != STATE_OFF
    options = {**entry.options, SIDEBAR_PAGE: on}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=32)


def _migrate_settings_rework(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I15.4 (minor version 31, the owner's decisions 4 and 7 of 2026-11-30): the freshness limits
    the user set go — the plugin's automatic limits judge every signal —, and so do the Boiler
    page's sidebar settings: the page keeps its own name and icon, for everyone, shown or hidden
    by its switch. Every other stored value stays where it is."""
    from .const import FRESHNESS, SIDEBAR

    options = {
        key: value for key, value in entry.options.items() if key not in (FRESHNESS, SIDEBAR)
    }
    hass.config_entries.async_update_entry(entry, options=options, minor_version=31)


def _migrate_changed_defaults(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Minor version 30 (the owner's decision of 2026-11-30): each default the evidence
    changed — the flue-gas warning, 85 °C to 90 °C — moves where the entry kept the old one; a
    value the user chose stays and is marked for review (``changed_defaults.migrate``), which a
    repair issue asks for at setup."""
    from .changed_defaults import migrate

    options = migrate(entry.options)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=30)


def _migrate_default_slope(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I14.12 (minor version 29, the owner's decision of 2026-11-30): the curve has a default. A
    control section that sets the water and holds no slope — its curve never entered — gets the
    default its rooms give, stored now (``config.with_default_curve``), so it never moves later;
    an entry that holds a slope keeps it."""
    from .config import with_default_curve
    from .vtherm_link import rooms

    options = with_default_curve(entry.options, rooms(hass))
    hass.config_entries.async_update_entry(entry, options=options, minor_version=29)


def _migrate_monitor_values(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I14.14 (minor version 27): the monitor's judgements have no fields now — the condensing
    return, the short burn, the days of data, the diagnosis's window, the start and ignition
    limits go from the monitor section; the flue-gas and pressure limits stay. A section of
    another shape is left for the reader, which names it."""
    from .config import MONITOR_REMOVED

    options = dict(entry.options)
    monitor = options.get("monitor")
    if isinstance(monitor, Mapping):
        options["monitor"] = {k: v for k, v in monitor.items() if k not in MONITOR_REMOVED}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=27)


def _migrate_curve_slope(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I14.11 (minor version 28): the curve is its slope and shift from the 20 °C reference
    (``control_config.curve_as_slope``, the exponent its rooms gave it where none was entered);
    its room temperature, Auto or Manual, the rooms Auto left out, its exponent and the fallback
    setpoint go. The building goes: its design load and design outdoor temperature, and the
    heating threshold entered — they are measured, or not asked (the owner's note 8)."""
    from .config import curve_exponent_before
    from .const import BUILDING, PARAMETERS
    from .control_config import with_slope_curve

    options = dict(entry.options)
    raw = options.get(PARAMETERS)
    params: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    if CONTROL in options:  # a section not set up yet too: its curve is read once it is
        exponent = curve_exponent_before(options)
        options[CONTROL] = with_slope_curve(options[CONTROL], params, exponent)
    if isinstance(raw, Mapping):
        options[PARAMETERS] = {
            key: value
            for key, value in raw.items()
            if key not in ("design_outdoor", "heating_threshold")
        }
    options.pop(BUILDING, None)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=28)


def _migrate_modulation_cap(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I14.3 (minor version 26): the modulation cap is gone for good. Its tick and value go; on
    the entity path its number entity stays in the options, read by nothing since W18, which no
    longer releases a cap an earlier version left (W18-D1 a): the control store's flag raises a
    warning instead (``ControlUnit.restore``)."""
    from .control_config import MODULATION_CAP_REMOVED

    options = dict(entry.options)
    if has_control_section(options):
        control = dict(options[CONTROL])
        for key in MODULATION_CAP_REMOVED:
            control.pop(key, None)
        options[CONTROL] = control
    hass.config_entries.async_update_entry(entry, options=options, minor_version=26)


def _migrate_comfort_correction(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """G11 B (minor version 7): the comfort correction was on by default in full control (until
    K4, 2026-11-17, where it is off again). A
    control section that never stored an answer ran with it off (its default since K4.1), and
    keeps that: "off" is written into it. A stored answer stays; an entry without control gets
    the new default once control is set up."""
    from .control_config import with_correction_answer

    options = dict(entry.options)
    if has_control_section(options):
        options[CONTROL] = with_correction_answer(options[CONTROL])
    hass.config_entries.async_update_entry(entry, options=options, minor_version=7)


def _migrate_room_mode(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """G11 D (minor version 8): the curve's room temperature is Auto by default now. A control
    section's curve that stored no mode ran on the value entered, and keeps that: "Manual" is
    written into it, its stored room temperature kept (none stored: 20 °C, as it ran)."""
    from .control_config import with_room_mode

    options = dict(entry.options)
    if has_control_section(options):
        options[CONTROL] = with_room_mode(options[CONTROL])
    hass.config_entries.async_update_entry(entry, options=options, minor_version=8)


def _migrate_reference_room(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.1 (minor version 9): the reference room is gone
    (`docs/en/development/plans/plan-i8-boiler-forms.md` B1)
    — the plugin is for the boiler; its stored settings go with it. Its three sensors leave the
    registry at the next setup, as entities the options no longer create."""
    from .const import REFERENCE_ROOM

    options = {key: value for key, value in entry.options.items() if key != REFERENCE_ROOM}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=9)


def _migrate_foreign_heat(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.1c (minor version 10): foreign heat is gone
    (`docs/en/development/plans/plan-i8-boiler-forms.md` B3)
    — a room warmed by something else is VT's and SmartPI's to handle; the zones' sources and
    the monitor's hold time go. Their binary sensors leave the registry at the next setup."""
    from .const import MONITOR, ZONES

    options = dict(entry.options)
    zones = options.get(ZONES)
    if isinstance(zones, list):
        options[ZONES] = [
            {key: value for key, value in zone.items() if key != "foreign_heat"}
            if isinstance(zone, Mapping)
            else zone
            for zone in zones
        ]
    monitor = options.get(MONITOR)
    if isinstance(monitor, Mapping) and "foreign_heat_hold_min" in monitor:
        options[MONITOR] = {k: v for k, v in monitor.items() if k != "foreign_heat_hold_min"}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=10)


def _migrate_zone_values(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.1d (minor version 11): the per-zone values are gone
    (`docs/en/development/plans/plan-i8-boiler-forms.md` B4)
    — the zones' emitter output and exponent, which only a per-zone sensor used, and the
    monitor's "near room temperature". Their entities leave the registry at the next setup."""
    from .const import MONITOR, ZONES

    options = dict(entry.options)
    zones = options.get(ZONES)
    if isinstance(zones, list):
        options[ZONES] = [
            {k: v for k, v in zone.items() if k not in ("reference_output_w", "exponent")}
            if isinstance(zone, Mapping)
            else zone
            for zone in zones
        ]
    monitor = options.get(MONITOR)
    if isinstance(monitor, Mapping) and "near_room_k" in monitor:
        options[MONITOR] = {k: v for k, v in monitor.items() if k != "near_room_k"}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=11)


def _migrate_correction_range(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.3 (minor version 12): the curve's "correction range" is gone
    (`docs/en/development/plans/plan-i8-boiler-forms.md` B6);
    the comfort correction's own limit is the only bound above the curve. A narrower stored range
    becomes that limit, and one too small to let any correction through switches the correction
    off — control runs as it did."""
    from .control_config import without_correction_range

    options = dict(entry.options)
    if CONTROL in options:  # any section, set up or not: the key goes everywhere
        options[CONTROL] = without_correction_range(options[CONTROL])
    hass.config_entries.async_update_entry(entry, options=options, minor_version=12)


# The design load the form takes, in kW (I8.3b): a converted loss coefficient is kept within it.
DESIGN_LOAD_BOUNDS = (0.5, 200.0)


def _migrate_building(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.3b (minor version 13): the floor area, the insulation and the thermal mass are gone
    (`docs/en/development/plans/plan-i8-boiler-forms.md` B5)
    — they gave only rules of thumb no function needed. An entered loss coefficient becomes the
    design load it gives at the stored design outdoor temperature and the indoor reference (20 °C
    unless stored), to 0.1 kW, so the heat loss stays as entered; it replaced a stored design
    load before, and does so now (logged). A value outside the form's range is brought into it
    (logged); one that is no positive number is dropped."""
    import math

    from .const import BUILDING, PARAMETERS

    log = logging.getLogger(__name__)
    options = dict(entry.options)
    building = options.get(BUILDING)
    if isinstance(building, Mapping):
        gone = ("floor_area", "insulation", "thermal_mass")
        building = {k: v for k, v in building.items() if k not in gone}
        options[BUILDING] = building
    params = options.get(PARAMETERS)
    if isinstance(params, Mapping) and "loss_coefficient" in params:
        raw = params["loss_coefficient"]
        options[PARAMETERS] = {k: v for k, v in params.items() if k != "loss_coefficient"}
        loss = raw if isinstance(raw, int | float) and not isinstance(raw, bool) else None
        if loss is not None and math.isfinite(loss) and loss > 0:
            design_outdoor = _stored_float(params.get("design_outdoor"), -15.0)
            indoor = _stored_float(params.get("indoor_reference"), 20.0)
            exact = loss * (indoor - design_outdoor)
            low, high = DESIGN_LOAD_BOUNDS
            load = round(min(max(exact, low), high), 1)
            if not low <= exact <= high:
                log.warning(
                    "The entered loss coefficient %s kW/K gives a design load of %.1f kW, outside "
                    "the form's %s to %s kW: %s kW is kept",
                    raw, exact, low, high, load,
                )  # fmt: skip
            target = dict(building) if isinstance(building, Mapping) else {}
            before = target.get("design_load_kw")
            if before not in (None, "") and before != load:
                log.info(
                    "The entered loss coefficient replaces the design load %s kW: %s kW",
                    before,
                    load,
                )
            target["design_load_kw"] = load
            options[BUILDING] = target
    hass.config_entries.async_update_entry(entry, options=options, minor_version=13)


def _migrate_room_values(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.4 (minor version 14): "room temperature only" left the mode panel until it works
    (`docs/en/development/plans/plan-i8-boiler-forms.md` C2);
    an entry with it reads as monitoring only — what it did. The boiler class stays: both keep
    control off, and the class follows the connection alike."""
    from .const import BOILER
    from .control_config import ROOM_VALUES_FROM_BEFORE, ControlMode

    options = dict(entry.options)
    boiler = options.get(BOILER)
    if isinstance(boiler, Mapping) and boiler.get("control_mode") == ROOM_VALUES_FROM_BEFORE:
        options[BOILER] = {**boiler, "control_mode": ControlMode.MONITOR.value}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=14)


def _migrate_topics(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.4b (minor version 15): the OTGW firmware's MQTT topics were stored twice — with the
    connection, for the repeats, and in the control section, for the writes; they are stored
    once now, with the connection
    (`docs/en/development/plans/plan-i8-boiler-forms.md` D2). Where the two differ, the control
    section's go there — what the writes used (Claude's call), logged."""
    from .const import BOILER
    from .control_config import MQTT_TOPIC_KEYS

    options = dict(entry.options)
    control = options.get(CONTROL)
    if isinstance(control, Mapping) and any(key in control for key in MQTT_TOPIC_KEYS):
        boiler = dict(options.get(BOILER) or {}) if isinstance(options.get(BOILER), Mapping) else {}
        for key in MQTT_TOPIC_KEYS:
            value = control.get(key)
            if value in (None, ""):
                continue
            if boiler.get(key) not in (None, "", value):
                logging.getLogger(__name__).info(
                    "The connection's MQTT %s %r is replaced by the control's %r, which the "
                    "writes used",
                    key,
                    boiler[key],
                    value,
                )
            boiler[key] = value
        options[BOILER] = boiler
        options[CONTROL] = {k: v for k, v in control.items() if k not in MQTT_TOPIC_KEYS}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=15)


def _migrate_monitor_mode(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.4c (minor version 16): a gateway that only listens ("monitor mode") was a topology;
    it is the control mode "monitoring only" now
    (`docs/en/development/plans/plan-i8-boiler-forms.md` B7, Claude's call). The control section is
    kept, without the topology, which allowed no control; the class follows the connection where
    one is stored, as its device file gives it — where no checked file gives it, the class stored
    stays (T4)."""
    from .const import BOILER
    from .control_config import MONITOR_MODE_FROM_BEFORE, ControlMode, boiler_class_for
    from .core.device_template import is_route_id

    options = dict(entry.options)
    control = options.get(CONTROL)
    if isinstance(control, Mapping) and control.get("topology") == MONITOR_MODE_FROM_BEFORE:
        options[CONTROL] = {k: v for k, v in control.items() if k != "topology"}
        stored = options.get(BOILER)
        boiler = dict(stored) if isinstance(stored, Mapping) else {}
        boiler["control_mode"] = ControlMode.MONITOR.value
        connection = boiler.get("connection")
        boiler_class = (
            # Made before the question, or no route at all: its class stays (T10: any route's).
            boiler_class_for(connection, ControlMode.MONITOR) if is_route_id(connection) else None
        )
        if boiler_class is not None:
            boiler["class"] = boiler_class.value
        options[BOILER] = boiler
    hass.config_entries.async_update_entry(entry, options=options, minor_version=16)


def _migrate_relay_reads(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.5a (minor version 17): a relay asks whether the boiler is read through another
    integration too
    (`docs/en/development/plans/plan-i8-boiler-forms.md` D4); an entry with a boiler signal mapped
    beyond what a relay reads answers Yes, so none of them goes at the next save. An age limit
    stored for a signal not mapped (or for a weather entity not set) judged nothing and goes
    (D7)."""
    from .const import BOILER, FRESHNESS, RELAY_READS, RELAY_SIGNALS, SIGNALS, WEATHER
    from .control_config import Connection

    options = dict(entry.options)
    stored = options.get(SIGNALS)
    signals = stored if isinstance(stored, Mapping) else {}
    stored = options.get(BOILER)
    boiler = dict(stored) if isinstance(stored, Mapping) else {}
    if (
        boiler.get("connection") == Connection.RELAY.value
        and not isinstance(boiler.get(RELAY_READS), bool)
        and any(key not in RELAY_SIGNALS for key in signals)
    ):
        options[BOILER] = {**boiler, RELAY_READS: True}
    freshness = options.get(FRESHNESS)
    if isinstance(freshness, Mapping):
        mapped = set(signals) | ({WEATHER} if options.get(WEATHER) else set())
        options[FRESHNESS] = {k: v for k, v in freshness.items() if k in mapped}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=17)


def _migrate_read_backs(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.5b (minor version 18): control's read-backs are boiler signals
    (`docs/en/development/plans/plan-i8-boiler-forms.md` D3)
    — the setpoint read-back the "CH setpoint" signal, the heating on/off read-back a signal field
    of its own; the control section keeps neither. Where the setpoint read-back and the signal
    were set and differ, the read-back's entity, which control was judged with, replaces the
    signal's — logged. Signals of another shape are left as stored, with the read-backs where they
    were, for the options' check to report."""
    from .const import READ_BACK_SIGNALS, SIGNALS

    options = dict(entry.options)
    control = options.get(CONTROL)
    stored = options.get(SIGNALS)
    if (
        isinstance(control, Mapping)
        and any(key in control for key in READ_BACK_SIGNALS.values())
        and (stored is None or isinstance(stored, Mapping))  # another shape: left for the check
    ):
        signals = dict(stored or {})
        for signal, key in READ_BACK_SIGNALS.items():
            value = control.get(key)
            if value in (None, ""):
                continue
            if signals.get(signal) not in (None, "", value):
                logging.getLogger(__name__).info(
                    "The signal %s %r is replaced by the control's read-back %r, which control "
                    "was judged with",
                    signal,
                    signals[signal],
                    value,
                )
            signals[signal] = value
        options[SIGNALS] = signals
        kept = READ_BACK_SIGNALS.values()
        options[CONTROL] = {k: v for k, v in control.items() if k not in kept}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=18)


def _migrate_highest_water(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.7a (minor version 19): the curve's highest water temperature is merged into the
    circuits'
    (`docs/en/development/plans/plan-i8-boiler-forms.md` F2). Each circuit's maximum becomes the
    lower of its own and the control section's — the boiler's water never went above that — and
    the section keeps none. A section that writes and stores none ran with the default, which
    counts as its; one that is no number in the circuits' range is the default too. The default is
    what a circuit without a maximum gets now, so only another value is written there (no too-hot
    alarm the user never set); where no circuit is stored, the one the options imply (``main``, fed
    straight) gets it. Circuits of another shape are left as stored, and the section's value with
    them, as is a circuit maximum that is no number in the circuits' range, for the options' check
    to report."""
    from .config import CIRCUIT_BOUNDS
    from .const import CIRCUITS
    from .control_config import CONTROL_DEFAULTS, HARD_MAX_FROM_BEFORE

    options = dict(entry.options)
    control = options.get(CONTROL)
    circuits = options.get(CIRCUITS)
    writes = isinstance(control, Mapping) and control.get("write_path") not in (None, "", "none")
    if (
        isinstance(control, Mapping)
        and (HARD_MAX_FROM_BEFORE in control or writes)
        and (circuits is None or isinstance(circuits, list))
    ):
        default = float(CONTROL_DEFAULTS["hard_max"])
        low, high = CIRCUIT_BOUNDS["max_flow"]
        highest = _stored_float(control.get(HARD_MAX_FROM_BEFORE), default)
        if not low <= highest <= high:
            highest = default
        # The default is what a circuit without a maximum gets now: only another is written,
        # so no circuit gains a too-hot alarm its user never set.
        stored = circuits or (
            [{"id": "main", "control": "unmixed_shared"}] if highest != default else []
        )
        merged: list[Any] = []
        for item in stored:
            raw = item.get("max_flow") if isinstance(item, Mapping) else None
            # One that is no number in the circuits' range is left for the check to report.
            readable = raw is None or low <= _stored_float(raw, high + 1.0) <= high
            if isinstance(item, Mapping) and readable and (raw is not None or highest != default):
                own = _stored_float(raw, highest)
                item = {**item, "max_flow": min(own, highest)}
            merged.append(item)
        if merged or circuits is not None:
            options[CIRCUITS] = merged
        options[CONTROL] = {k: v for k, v in control.items() if k != HARD_MAX_FROM_BEFORE}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=19)


def _migrate_circuit_zones(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I8.7c (minor version 20): the zones are the circuits'
    (`docs/en/development/plans/plan-i8-boiler-forms.md` F4)
    — each circuit lists the zones it feeds, and of them those with underfloor heating and those
    with convectors (F2); the zones' section keeps whether a zone's valves close when it is off
    (``zones_on_circuits``). What cannot move safely is left as stored, for the options' check to
    report."""
    from .config import zones_on_circuits

    options = dict(entry.options)
    moved = zones_on_circuits(options)
    if moved is not None:
        options.update(moved)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=20)


def _migrate_vt_decides(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I12 (minor version 22, the user's decision of 2026-11-25): VT's central boiler decides
    whether the boiler heats, with its own thresholds and activation delay; the plugin's demand
    settings go from the control section. Where one was set that VT's central boiler must now be
    given — a power or opening threshold, a count above 1, an activation delay above 0 — one
    warning issue says so, with the values."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import vt_settings_set, without_vt_settings

    options = dict(entry.options)
    control = options.get(CONTROL)
    moved = vt_settings_set(control) if has_control_section(options) else {}
    if isinstance(control, Mapping):
        options[CONTROL] = without_vt_settings(control)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=22)
    if moved:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{VT_SETTINGS_ISSUE}_{entry.entry_id}",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=VT_SETTINGS_ISSUE,
            translation_placeholders=moved,
        )


def _migrate_learning_pauses(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I12.9 (minor version 23, the user's decision of 2026-11-25): the plugin pauses no zone's
    learning any more — that is the user's, through SmartPI 1.0's "heating unavailable" input or
    an automation on the "boiler gives no heat" sensor — so the setting goes from the control
    section."""
    from .control_config import without_learning_pauses

    options = dict(entry.options)
    control = options.get(CONTROL)
    if isinstance(control, Mapping):
        options[CONTROL] = without_learning_pauses(control)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=23)


def _migrate_frost(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I12.10 (minor version 24, the user's decision of 2026-11-25): the plugin's own frost
    protection goes — VT's frost preset and central mode make the rooms call — so its settings go
    from the control section. Where control was set up, one warning issue says that frost
    protection is VT's alone now: a house that relied on the plugin's is otherwise unprotected."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import without_frost

    options = dict(entry.options)
    control = options.get(CONTROL)
    tell = has_control_section(options)
    if isinstance(control, Mapping):
        options[CONTROL] = without_frost(control)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=24)
    if tell:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{FROST_ISSUE}_{entry.entry_id}",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=FROST_ISSUE,
        )


def _migrate_rooms_from_vt(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I12.11 (minor version 25, the user's decision of 2026-11-25): the rooms are VT's — the
    thermostats VT hands over and counts for its central boiler — so the zones' section goes,
    "valves close when off" with it; the only circuit takes every room, its list of rooms (and
    the devices it fed of them) going; several circuits keep theirs, the mapping of rooms to
    circuits (``config.rooms_from_vt``)."""
    from .config import rooms_from_vt

    options = rooms_from_vt(entry.options)
    hass.config_entries.async_update_entry(entry, options=options, minor_version=25)


def _stored_float(raw: Any, default: float) -> float:
    """A stored number, or ``default`` where none (or no finite number) is stored."""
    import math

    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return default
    return float(raw)


def control_as_run(options: Mapping[str, Any]) -> Any:
    """The control section as control runs it, kept with what took the boiler and compared with
    it at a restart: the connection's MQTT topics where it writes over MQTT (I8.4b) and the
    signals' read-backs where it writes water temperatures (I8.5b) — so the section compares as
    before the values moved, and a change to them is a change to control's options. The curve
    holds all it runs on since I14.11."""
    from .const import BOILER, SIGNALS
    from .control_config import with_boiler_inputs

    return with_boiler_inputs(options.get(CONTROL), options.get(BOILER), options.get(SIGNALS))


def _migrate_design_outdoor(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """I6 (minor version 6): the design outdoor temperature is one value, the building's, which
    the curve uses and edits. A curve's own value moves there and replaces the building's, so
    control's curve stays as it ran; the heat-loss estimate from the design load then uses it
    too, and a value it replaces is logged. A value the building could not take (not a number,
    or outside −45 to 10 °C: a hand edit) stays in the curve, which control reads first."""
    import math

    from .const import PARAMETERS
    from .control_config import DESIGN_OUTDOOR_BOUNDS

    low, high = DESIGN_OUTDOOR_BOUNDS
    options = dict(entry.options)
    control = options.get(CONTROL)
    curve = control.get("curve") if isinstance(control, Mapping) else None
    params = options.get(PARAMETERS, {})
    value = curve.get("design_outdoor") if isinstance(curve, Mapping) else None
    if (
        isinstance(control, Mapping)
        and isinstance(curve, Mapping)
        and isinstance(params, Mapping)
        and isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and low <= value <= high
    ):
        replaced = params.get("design_outdoor")
        if replaced not in (None, "", value):
            logging.getLogger(__name__).warning(
                "The design outdoor temperature is now one value: the heating curve's %s °C "
                "replaces the building's %s °C",
                value,
                replaced,
            )
        options[PARAMETERS] = {**params, "design_outdoor": value}
        options[CONTROL] = {
            **control,
            "curve": {k: v for k, v in curve.items() if k != "design_outdoor"},
        }
    hass.config_entries.async_update_entry(entry, options=options, minor_version=6)


def _migrate_pressure_high(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Decision 13 of 0.2.3 (SB-18, minor version 5): the high-pressure limits have no default
    any more; an entry from before with the water pressure mapped keeps the 2.5 / 2.8 bar it ran
    with — written into its options, shown and editable in the form — so no alarm drops
    silently; a stored limit stays as stored."""
    from .config import migrated_pressure_high
    from .const import MONITOR

    options = dict(entry.options)
    monitor = migrated_pressure_high(options)
    if monitor is not None:
        options[MONITOR] = monitor
    hass.config_entries.async_update_entry(entry, options=options, minor_version=5)


def _migrate_alarms(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Y1 (minor version 4): 0.2.1's two low-pressure limits give way to the one "add water"
    threshold — none by default; a stored value other than the old default carries over — and
    the stored alarm reactions decision 7 no longer offers go; one warning issue names those
    that were set to hand back and now only inform. No version with stored options was ever
    released: this serves development entries and hand-edited options."""
    from homeassistant.helpers import issue_registry as ir

    from .config import migrated_monitor
    from .const import MONITOR
    from .control_config import migrated_reactions

    options = dict(entry.options)
    monitor = options.get(MONITOR)
    if isinstance(monitor, Mapping):
        options[MONITOR] = migrated_monitor(monitor)
    removed: list[str] = []
    control = options.get(CONTROL)
    if isinstance(control, Mapping) and "alarm_reactions" in control:
        kept, removed = migrated_reactions(control)
        options[CONTROL] = {**control, "alarm_reactions": kept}
    hass.config_entries.async_update_entry(entry, options=options, minor_version=4)
    if removed:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{REACTIONS_REMOVED_ISSUE}_{entry.entry_id}",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=REACTIONS_REMOVED_ISSUE,
            translation_placeholders={"alarms": ", ".join(removed)},
        )


async def async_unload_entry(hass: HomeAssistant, entry: SmartBoilerConfigEntry) -> bool:
    from . import feature_manager
    from .valve_writer import async_tell_left

    coordinator = entry.runtime_data
    control = coordinator.control
    # I23.5 (R1.8): the reload a settings save asked for, and only that one, may carry control.
    carry = _carry_asked(hass, entry)
    try:
        for unit in _units(coordinator):
            # Hand back before anything else goes — unless the settings save carries control.
            await unit.async_stop(carry=carry and unit is control)
    finally:
        if coordinator.boiler_decider is not None:
            # W61: no step follows that would change what VT is told. Here, not by the entry's
            # own list alone: Home Assistant skips that one where the rest of the unload fails,
            # and VT would be told "no heat" until a restart.
            coordinator.boiler_decider.stop()
        # W9: the rooms' valves held open are closed, after the boiler's hand-back, before the
        # journal's stop and while VT's questions are still heard. Never raises.
        await coordinator.valve_writer.async_stop()
    carried = None if control is None else control.carried
    unloaded = False
    try:
        await _async_stop_hot_water(coordinator)  # before the journal's stop: a request it ends
        if coordinator.journal is not None:
            try:
                # After the hand-back, which it journals; the stop says why (I20.5).
                await coordinator.journal.async_stop(disabled=entry.disabled_by is not None)
            except Exception:  # the unload goes on: the platforms, the timers, the listeners
                _count_failed(hass, "journal")
                logging.getLogger(__name__).exception(
                    "The journal could not be written at the unload"
                )
        feature_manager.async_detach(hass, coordinator)
        if entry.disabled_by is not None:
            from .panel import async_hide_panel

            async_hide_panel(hass)  # the page goes with the entry disabled (a reload keeps it: F17)
        try:
            unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
        finally:
            # PB-59: the units have handed back; a platform that failed to unload must not leave
            # the timers, listeners, store writes and notices running until a restart.
            await coordinator.async_stop()
    finally:
        if entry.disabled_by is not None:
            # W42: the units have stopped, and no run follows to hand back a mixing valve that did
            # not take it — also where the entry was disabled during this very unload.
            _tell_held_valves(coordinator)
            await async_tell_left(hass, entry.entry_id)  # W9: nor to close a room's valve
        if control is not None and carried is not None:
            await _async_pass_carry(hass, entry, carried, unloaded is True, control.shutdown_begun)
    return unloaded


def _carry_asked(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """I23.5 (R1.8): this unload is the reload a settings save asked for — the options listener's
    request for this entry, made from the very task this unload runs in (a disable, a removal or
    another reload runs in a task of its own) —, the entry not disabled and Home Assistant
    running. The request is used once."""
    from homeassistant.core import CoreState

    requested = hass.data.get(CARRY_REQUEST_KEY, {}).pop(entry.entry_id, None)
    task = asyncio.current_task()
    return (
        requested is not None
        and task is not None
        and requested is task
        and entry.disabled_by is None
        and hass.state is CoreState.running
    )


async def _async_pass_carry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    carried: ReloadCarry,
    unloaded: bool,
    shutdown_begun: bool,
) -> None:
    """I23.5: what the stop carried through a settings save goes to the next run, in memory —
    only where the unload ended well, the entry is still enabled and Home Assistant runs, its
    shutdown not begun (its state reads "running" while its shutdown jobs run): the reload's
    setup follows. Otherwise none follows (R4.1): nothing more is written (the writer is gone),
    the boiler's device lets go by itself within its lapse, and where Home Assistant still runs
    the persistent "hand-back owed" issue is raised from the store; the next start follows the
    rules after a restart (R4.4). A carry passed that no setup takes within its window — a
    disable landing between the unload and the setup, which then never comes — is dropped at
    the window's end, as R4.1 says (``_expire_carry``). Never raises."""
    from homeassistant.core import CoreState

    logger = logging.getLogger(__name__)
    running = hass.state is CoreState.running and not shutdown_begun
    if unloaded and entry.disabled_by is None and running:
        hass.data.setdefault(CARRY_KEY, {})[entry.entry_id] = carried
        try:
            _schedule_carry_expiry(hass, entry, carried)
        except Exception:  # the reload's setup follows in this very task and takes it
            _count_failed(hass, "carry")
            logger.exception("Could not time the end of the carry's window")
        return
    logger.warning(
        "Control was carried through the settings save, but no new run follows: the boiler's "
        "setpoint lapses by itself within a minute, and the hand-back stays owed"
    )
    if not running:
        return  # Home Assistant stops: the next start makes the owed hand-back (R4.4)
    await _async_report_unclaimed(hass, entry)


async def _async_report_unclaimed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """R4.1: a carry no run takes up — the persistent "hand-back owed" issue from the store.
    Never raises."""
    try:
        await _async_report_owed_stored(hass, entry)
    except Exception:  # the unload's own outcome stands
        _count_failed(hass, "stored_data")
        logging.getLogger(__name__).exception(
            "Could not report the owed hand-back after the unload"
        )


def _schedule_carry_expiry(hass: HomeAssistant, entry: ConfigEntry, carried: ReloadCarry) -> None:
    """At the end of a passed carry's window (the monotonic clock), ``_expire_carry`` — unless
    the setup takes the carry first, which cancels the timer (``_cancel_carry_expiry``)."""
    import math

    from homeassistant.core import HassJob, callback
    from homeassistant.helpers.event import async_call_later

    _cancel_carry_expiry(hass, entry.entry_id)
    end = carried.t0 + carried.window_s
    delay = max(0.0, end - hass.loop.time()) if math.isfinite(end) else 0.0

    @callback
    def expire(_now: Any) -> None:
        timers = hass.data.get(CARRY_EXPIRY_KEY, {})
        if timers.get(entry.entry_id) is cancel:
            del timers[entry.entry_id]
        _expire_carry(hass, entry, carried)

    cancel = async_call_later(
        hass, delay, HassJob(expire, "Smart Boiler carry window end", cancel_on_shutdown=True)
    )
    hass.data.setdefault(CARRY_EXPIRY_KEY, {})[entry.entry_id] = cancel


def _cancel_carry_expiry(hass: HomeAssistant, entry_id: str) -> None:
    """An entry's carry window-end timer let go: a setup takes the carry, or the entry goes."""
    cancel: Callable[[], None] | None = hass.data.get(CARRY_EXPIRY_KEY, {}).pop(entry_id, None)
    if cancel is not None:
        cancel()


def _expire_carry(hass: HomeAssistant, entry: ConfigEntry, carried: ReloadCarry) -> None:
    """I23.5 (R4.1): a carry's window ended and no setup took it. It is dropped from memory;
    nothing is written (the writer is gone) — the boiler's device has let go by itself. Where
    Home Assistant runs, the entry is still there and no setup is under way, the persistent
    "hand-back owed" issue is raised from the store, which says the boiler is held; the next
    start follows the rules after a restart. Nothing more while Home Assistant stops (R4.4), and
    nothing where a setup is under way: it finds no carry and follows those rules itself."""
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.core import CoreState

    carries = hass.data.get(CARRY_KEY, {})
    if carries.get(entry.entry_id) is not carried:
        return  # taken by a setup, or gone
    del carries[entry.entry_id]
    if hass.state is not CoreState.running:
        return
    if hass.config_entries.async_get_entry(entry.entry_id) is not entry:
        return  # removed: its removal told of a hand-back owed
    if entry.state is ConfigEntryState.SETUP_IN_PROGRESS:
        return
    logging.getLogger(__name__).warning(
        "Control was carried through the settings save, but no new run took it up within its "
        "window: the boiler's setpoint has lapsed by itself, and the hand-back stays owed"
    )
    hass.async_create_task(
        _async_report_unclaimed(hass, entry), "Smart Boiler unclaimed carry", eager_start=True
    )


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The entry is gone: a hand-back it still owed can no longer be retried — the boiler's, a
    mixing valve's (W42) —, so the user is told, with a repair issue that outlives the entry. A
    control state that cannot be read counts as owed wherever control was configured."""
    from pathlib import Path

    from homeassistant.helpers import issue_registry as ir
    from homeassistant.helpers.importlib import async_import_module

    await async_import_module(hass, f"{__package__}.coordinator")
    await async_import_module(hass, f"{__package__}.journal")
    await async_import_module(hass, f"{__package__}.heat_now_return")
    await async_import_module(hass, f"{__package__}.hot_water_request")
    await async_import_module(hass, f"{__package__}.mixing_drive")
    from .advice import advice_store, delete_entry_advice
    from .changed_defaults import CHANGED_DEFAULTS
    from .coordinator import (
        INSTALLATION_ISSUE,
        INSTALLATION_WARNINGS,
        SETUP_LEFT_ISSUE,
        alive_store,
        async_read_control_state,
        control_store,
        history_store,
        main_store,
        rooms_store,
    )
    from .forecasts import remove_partition_files
    from .heat_now_return import async_return_at_removal
    from .hot_water_request import request_store
    from .journal import journal_store
    from .panel import async_hide_panel
    from .valve_writer import async_remove_store, async_tell_left

    async_hide_panel(hass)  # the page goes with the entry (a reload keeps it: F17)
    # I23.5: a carry no setup took goes with the entry; its owed hand-back is told below.
    hass.data.get(CARRY_KEY, {}).pop(entry.entry_id, None)
    _cancel_carry_expiry(hass, entry.entry_id)
    _delete_removed_issues(hass, entry.entry_id)
    # I24.1: the advice issues outlive reloads and restarts, not the entry.
    delete_entry_advice(hass, entry.entry_id)
    for key in (
        "hand_back_owed",
        "hand_back_taken_by_other",
        "monitor_failed",  # the monitor's issue, or its note (V6)
        "control_stopped_heating",  # a blocker stopped heating (V7)
        "control_state_not_saved",  # the control store cannot be written (PB-16)
        "control_latched",  # the entry's one latch issue (V7)
        "no_zone_known",  # every zone unknown (decision 3, X3)
        "rooms_silent",  # rooms VT gives nothing of, another known (W32, Q1)
        KIND_ISSUE,  # the thermostat-terminals question not answered (X6)
        "boiler_technology_missing",  # stored as "not condensing" before the question (2026-11-30)
        "circuit_water_needed",  # circuits that have not said which water they get (W32)
        "floor_water_choice",  # a floor beside radiators whose water was never chosen
        "floor_limit_high",  # a floor's highest water above 55 °C never confirmed
        "wall_thermostat_fallback",  # the wall thermostat on a gateway set low (X6)
        "lowest_water_suggestion",  # the lowest water temperature's suggestion (X6)
        "control_options_invalid",
        "zone_cycle_short",  # VT zones cycling under 10 min while controlling (K4)
        "vt_command_not_helper",  # VT's central boiler commands switch anything else (I12)
        UNREADABLE_ISSUE,
        NOT_HEATED_ISSUE,  # a failed setup left the house unheated (SB-10)
        # Y1: the notifications (a reload keeps them), the hand-back issues, the migration's.
        "add_water",
        "pressure_high",
        "flue_gas_high",
        "pressure_falling",
        "boiler_fault",
        *HAND_BACK_ISSUES,
        REACTIONS_REMOVED_ISSUE,
        VT_SETTINGS_ISSUE,
        FROST_ISSUE,
        CUTOFF_ON_ISSUE,  # W33: the outdoor cut-off on by default after the upgrade
        CUTOFF_INVALID_ISSUE,  # W33: the stored outdoor cut-off cannot be used
        VALVE_GUARD_INVALID_ISSUE,  # W61: the stored guard of open valves cannot be used
        LEAST_PAUSE_INVALID_ISSUE,  # W4: the stored least pause after heating cannot be used
        # W61 (R11): its lock for an opening not read, an opening lost, rooms held for an hour.
        VALVES_NOT_KNOWN_ISSUE,
        VALVE_OPENING_LOST_ISSUE,
        ROOMS_HELD_LONG_ISSUE,
        # W9 (R39): a valve held open that has not closed, one shut after VT had opened it.
        VALVE_NOT_CLOSED_ISSUE,
        VALVE_SHUT_LATE_ISSUE,
        CAP_NOT_RELEASED_ISSUE,  # a modulation cap an earlier version may have left (W18)
        # P-94: the installation's warnings (Y3), and the setup left unfinished (I14.4).
        *(f"{INSTALLATION_ISSUE}_{code.value}" for code in INSTALLATION_WARNINGS),
        SETUP_LEFT_ISSUE,
        # The reviews of a changed default (2026-11-30).
        *(change.translation_key for change in CHANGED_DEFAULTS),
    ):
        ir.async_delete_issue(hass, DOMAIN, f"{key}_{entry.entry_id}")
    # The one entry (P-125) is gone: VT's feature-manager issue goes with it (PB-50).
    await async_import_module(hass, f"{__package__}.feature_manager")
    from .feature_manager import async_remove_issue

    async_remove_issue(hass)
    store = main_store(hass, entry.entry_id)
    control = control_store(hass, entry.entry_id)
    read = await async_read_control_state(
        hass, entry.entry_id, entry.options, main=store, control=control
    )
    if read.owed:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"hand_back_owed_after_removal_{entry.entry_id}",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.ERROR,
            translation_key="hand_back_owed_after_removal",
        )
    _tell_stored_valves(hass, read.state)  # W42: each outlives the entry, as those already up
    # W9: a room's valve the plugin held open and did not see closed, likewise.
    await async_tell_left(hass, entry.entry_id)
    await async_remove_store(hass, entry.entry_id)
    # Nothing of the entry stays behind: its stores — the last-run record, the rooms' history
    # and the history's copy too — and its forecast weeks.
    # I22.4: a hot-water setpoint the removed built-in "heat now" still leaves raised is put
    # back once more, or named by an issue that outlives the entry.
    await async_return_at_removal(hass, entry.entry_id)
    await request_store(hass, entry.entry_id).async_remove()
    await control.async_remove()
    await alive_store(hass, entry.entry_id).async_remove()
    await journal_store(hass, entry.entry_id).async_remove()
    await advice_store(hass, entry.entry_id).async_remove()
    await rooms_store(hass, entry.entry_id).async_remove()
    await history_store(hass, entry.entry_id).async_remove()
    await store.async_remove()
    await hass.async_add_executor_job(
        remove_partition_files, Path(hass.config.path(".storage")), entry.entry_id
    )


def _report_control_problem(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """The control options cannot be used, so control is off — I24.2, live state: raised at each
    setup while they cannot be used."""
    from homeassistant.helpers import issue_registry as ir

    issue_id = f"control_options_invalid_{entry.entry_id}"
    if config.control_problem is None:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    # The raw reason goes to the log, not into a translated text (U9).
    logging.getLogger(__name__).warning(
        "The control options cannot be used, so control is off: %s", config.control_problem
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="control_options_invalid",
    )


def _report_outdoor_cutoff(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """W33, at each setup. The stored cut-off that cannot be used (W33-D13): its issue raised
    while it cannot, where control is set up and not monitoring only — the cut-off is off and
    control runs —, else deleted, so a value fixed and saved clears it at the save's reload. The
    upgrade's notice (W33-D2): deleted once the stored cut-off differs from its defaults or the
    entry is monitoring only; never raised here."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import CUTOFF_KEYS, cutoff_at_defaults, cutoff_controlled

    controlled = cutoff_controlled(entry.options)
    if not controlled or not cutoff_at_defaults(entry.options.get(CONTROL)):
        ir.async_delete_issue(hass, DOMAIN, f"{CUTOFF_ON_ISSUE}_{entry.entry_id}")
    issue_id = f"{CUTOFF_INVALID_ISSUE}_{entry.entry_id}"
    problem = config.control.outdoor_cutoff_problem
    if not controlled or not config.control.configured or problem is None:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    # The raw reason goes to the log, not into a translated text (U9); the issue names the three
    # values as stored.
    logging.getLogger(__name__).warning(
        "The stored outdoor cut-off cannot be used (%s), so it is off; control runs", problem
    )
    section = entry.options.get(CONTROL)
    stored = section if isinstance(section, Mapping) else {}
    switch, threshold, band = (
        "-" if stored.get(key) is None else str(stored.get(key)) for key in CUTOFF_KEYS
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=CUTOFF_INVALID_ISSUE,
        translation_placeholders={"switch": switch, "threshold": threshold, "band": band},
    )


def _report_valve_guard(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """W61 (R9), at each setup: the stored guard of open valves that cannot be used — its issue
    raised while it cannot, where control is set up and not monitoring only; the guard holds
    nothing meanwhile and control runs —, else deleted, so a value fixed and saved clears it at
    the save's reload. Nothing is raised for a guard that is off: its numbers are not judged.
    W66 (S5), W67 (F7): what a list of rooms holds that names no room is left out and only
    logged."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import (
        GUARD_KEYS,
        VALVE_GUARD_FROST_KEPT,
        VALVE_GUARD_SMALL_ROOMS,
        cutoff_controlled,
        unusable_small_rooms,
    )

    issue_id = f"{VALVE_GUARD_INVALID_ISSUE}_{entry.entry_id}"
    problem = config.control.valve_guard_problem
    controls = cutoff_controlled(entry.options) and config.control.configured
    section = entry.options.get(CONTROL)
    stored = section if isinstance(section, Mapping) else {}
    lists = {
        VALVE_GUARD_SMALL_ROOMS: "too small to heat alone",
        VALVE_GUARD_FROST_KEPT: "that keep the limits near freezing",
    }
    for key, rooms in lists.items():
        if controls and unusable_small_rooms(stored, (key,)):
            logging.getLogger(__name__).warning(
                "The stored list of rooms %s holds something that names no room; it is left out, "
                "and the limit of open valves goes on",
                rooms,
            )
    if not controls or problem is None:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    # The raw reason goes to the log, not into a translated text (U9); the issue names the values
    # as stored.
    logging.getLogger(__name__).warning(
        "The stored guard of open valves cannot be used (%s), so it holds nothing; control runs",
        problem,
    )
    switch, start, stop, opening, wait = (
        "-" if stored.get(key) is None else str(stored.get(key)) for key in GUARD_KEYS
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=VALVE_GUARD_INVALID_ISSUE,
        translation_placeholders={
            "switch": switch,
            "start": start,
            "stop": stop,
            "opening": opening,
            "wait": wait,
        },
    )


def _report_least_pause(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """W4, at each setup: the stored least pause after heating that cannot be used — its issue
    raised while it cannot, where control is set up and not monitoring only; there is no pause
    meanwhile and control runs —, else deleted, so a value fixed and saved clears it at the
    save's reload. Nothing is raised for a pause that is off."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import LEAST_PAUSE, LEAST_PAUSE_MIN, cutoff_controlled
    from .core.least_times import pause_problem

    issue_id = f"{LEAST_PAUSE_INVALID_ISSUE}_{entry.entry_id}"
    pause = config.control.loop.control.least_pause
    usable = pause is None or not pause.on or not pause_problem(pause.minutes)
    if not cutoff_controlled(entry.options) or not config.control.configured or usable:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    section = entry.options.get(CONTROL)
    stored = section if isinstance(section, Mapping) else {}
    switch, minutes = (
        "-" if stored.get(key) is None else str(stored.get(key))
        for key in (LEAST_PAUSE, LEAST_PAUSE_MIN)
    )
    logging.getLogger(__name__).warning(
        "The stored least pause after heating cannot be used (switch: %s, minutes: %s), so there "
        "is none; control runs",
        switch,
        minutes,
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=LEAST_PAUSE_INVALID_ISSUE,
        translation_placeholders={"switch": switch, "minutes": minutes},
    )


def _report_thermostat_kind(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """Answer K: a gateway entry without an answer to the thermostat-terminals question keeps
    control stopped (its blocker), and this repair issue asks for the answer; it goes at the
    setup after the answer is stored (every options save sets the entry up again)."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import thermostat_kind_missing

    issue_id = f"{KIND_ISSUE}_{entry.entry_id}"
    if not thermostat_kind_missing(config.control):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=KIND_ISSUE,
    )


def _report_technology(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """The owner's decision of 2026-11-30: water-temperature control for an entry stored as "not
    condensing" before the boiler's technology was asked waits (its blocker), and this fixable
    repair issue asks which — low-temperature or standard — with the manual's lowest water; it
    goes at the setup after the answer is stored (the repair's save sets the entry up again)."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import technology_missing
    from .repairs import TECHNOLOGY_ISSUE

    issue_id = f"{TECHNOLOGY_ISSUE}_{entry.entry_id}"
    if not technology_missing(config.control):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key=TECHNOLOGY_ISSUE,
        data={"entry_id": entry.entry_id},
    )


def _report_circuit_water(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """W32 (the owner, 2026-12-24): where control sets the water and circuits have not said which
    water they get, one fixable repair issue asks for all of them (``repairs.CircuitWaterFlow``).
    An error where control stays refused until then — two or more circuits fed straight from the
    boiler, or one of other automation without a mixer that has not said whether it feeds a floor
    —, a warning where all goes on as before. It goes at the setup after the last answer, from the
    repair or the settings."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import circuit_blockers
    from .repairs import CIRCUIT_WATER_ISSUE, STRAIGHT_STEP, circuits_to_answer

    issue_id = f"{CIRCUIT_WATER_ISSUE}_{entry.entry_id}"
    waiting = circuits_to_answer(entry.options) if config.control.configured else {}
    if not waiting:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    unanswered = circuit_blockers(config.installation).get("underfloor_not_answered", ())
    refused = STRAIGHT_STEP in waiting.values() or not waiting.keys().isdisjoint(unanswered)
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=True,
        severity=ir.IssueSeverity.ERROR if refused else ir.IssueSeverity.WARNING,
        translation_key=CIRCUIT_WATER_ISSUE,
        data={"entry_id": entry.entry_id},
    )


def _report_floor_water(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """The owner, 2026-12-26: a floor that shares a straight circuit with radiators and was given
    no water of its own choice follows the radiators' curve, also while it heats alone: one
    fixable warning asks once which water it gets, control going on meanwhile. Judged at each
    refresh, as VT hands its rooms over after a start, one after another: none known, the issue
    stays as it is, and one the user ignored stays for as long as no water is chosen, so that it is
    not raised anew. Any answer ends it, as does a circuit with nothing left to choose."""
    from homeassistant.helpers import issue_registry as ir

    from .repairs import FLOOR_WATER_ISSUE, floor_question_open, floors_to_answer
    from .vtherm_link import rooms

    issue_id = f"{FLOOR_WATER_ISSUE}_{entry.entry_id}"
    if not (config.control.configured and floor_question_open(entry.options)):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
    elif floors_to_answer(entry.options, rooms(hass)):
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=FLOOR_WATER_ISSUE,
            data={"entry_id": entry.entry_id},
        )
    elif rooms(hass):
        issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
        if issue is not None and issue.dismissed_version is None:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


def _report_floor_limit(hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
    """The owner, 2026-12-27: a floor's highest water above 55 °C stored before it was asked to be
    confirmed: one fixable warning asks to keep or change it, control going on meanwhile, also for
    a floor alone on its circuit. Judged and kept as ``_report_floor_water`` is, whose question,
    where it is open, asks this too."""
    from homeassistant.helpers import issue_registry as ir

    from .config_flow import _circuit_list, _degrees
    from .repairs import FLOOR_LIMIT_ISSUE, floor_limits_open, floor_limits_to_answer
    from .units import system_unit
    from .vtherm_link import rooms

    issue_id = f"{FLOOR_LIMIT_ISSUE}_{entry.entry_id}"
    if not (config.control.configured and floor_limits_open(entry.options)):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
    elif waiting := floor_limits_to_answer(entry.options, rooms(hass)):
        first = next(iter(waiting))
        maximum = next(
            circuit.get("max_flow")
            for circuit in _circuit_list(entry.options)
            if isinstance(circuit, Mapping) and str(circuit.get("id")) == first
        )
        system = system_unit(hass.config.units.temperature_unit)
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=FLOOR_LIMIT_ISSUE,
            translation_placeholders={"maximum": _degrees(maximum, system)},
            data={"entry_id": entry.entry_id},
        )
    elif rooms(hass):
        issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
        if issue is not None and issue.dismissed_version is None:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


def _report_changed_defaults(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The owner's decision of 2026-11-30: a value the user chose for an option whose default
    the evidence changed is reviewed — a repair issue for each review still waiting
    (``changed_defaults.pending``), its fix flow "keep my value" or "use the new default". It
    goes at the setup after an answer or a change in the options (every options save sets the
    entry up again)."""
    from homeassistant.helpers import issue_registry as ir

    from .advice import create_lasting_issue
    from .changed_defaults import CHANGED_DEFAULTS, pending, placeholders
    from .units import format_difference, format_temperature, system_unit

    system = system_unit(hass.config.units.temperature_unit)

    def shown(unit: str, value: float) -> str:
        if unit == "K":
            return format_difference(value, system)
        return format_temperature(value, system)

    waiting = {change.key: value for change, value in pending(entry.options)}
    for change in CHANGED_DEFAULTS:
        issue_id = change.issue_id(entry.entry_id)
        value = waiting.get(change.key)
        if value is None:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
            continue
        # I24.2, advice: a check of the settings — persistent, raised again from the options
        # at every setup (the options are its list).
        create_lasting_issue(
            hass,
            entry.entry_id,
            issue_id,
            translation_key=change.translation_key,
            placeholders=placeholders(change, value, shown),
            fixable=True,
            data={"entry_id": entry.entry_id, "review": change.key},
        )


async def _async_report_owed_from_store(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The options cannot be read, so no unit can hand back: if the last run left the boiler
    held — or its control state cannot be read while the options hold a control section — the
    user is told, for good, and can settle it by hand. Then SB-10's issue, from the same read."""
    _report_not_heated(hass, entry, await _async_report_owed_stored(hass, entry))


async def _async_report_owed_stored(
    hass: HomeAssistant, entry: ConfigEntry
) -> Mapping[str, Any] | None:
    """The persistent "hand-back owed" issue where the stored control state says the boiler may
    hold a value of ours — or cannot be read while the options hold a control section —, and the
    mixing valves it holds (W42). The state as read; ``None`` where it could not be."""
    from .control import report_owed_hand_back
    from .coordinator import async_read_control_state
    from .second_drive import stored_debts, stored_hold

    state: Mapping[str, Any] | None = None
    try:
        read = await async_read_control_state(hass, entry.entry_id, entry.options)
    except Exception:  # an unexpected failure: the cautious answer
        _count_failed(hass, "stored_data")
        logging.getLogger(__name__).exception("Could not read the stored control state")
        owed = has_control_section(entry.options)
    else:
        owed, state = read.owed, read.state
    if owed:
        report_owed_hand_back(hass, entry.entry_id, persistent=True)
    elif state is not None and stored_hold(state):  # W32: the circuit the boiler mixes itself alone
        debts = stored_debts(state)
        report_owed_hand_back(hass, entry.entry_id, persistent=True, second=debts)
    if state is not None:
        # W42: the holds stay stored; the next setup that reads the settings decides.
        _tell_stored_valves(hass, state)
    return state


def _report_not_heated(
    hass: HomeAssistant, entry: ConfigEntry, state: Mapping[str, Any] | None
) -> None:
    """SB-10 (decision 12): a setup that failed — after its owed hand-back — where a hand-back
    stops heating and the stored wish (``state``, the control state as read; ``None`` where it
    could not be read) is not a clear "off" raises at once a persistent error-level issue: the
    plugin did not start and the house is not heated, or may not be where no options tell what a
    hand-back does (``failed_setup_report``). The alarms that would tell of it live in the
    control unit, which does not run. Otherwise an earlier one goes; a setup that works, or the
    entry's removal, removes it."""
    from homeassistant.helpers import issue_registry as ir

    from .control_config import failed_setup_report

    report = failed_setup_report(entry.options, state)
    if report is None:
        _forget_not_heated(hass, entry)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{NOT_HEATED_ISSUE}_{entry.entry_id}",
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key=report.value,
    )


def _delete_retired_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The repair issues of this entry that no version raises any more (``RETIRED_ISSUES``)."""
    from homeassistant.helpers import issue_registry as ir

    prefixes = tuple(f"{key}_{entry.entry_id}_" for key in RETIRED_ISSUES)
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and issue_id.startswith(prefixes):
            ir.async_delete_issue(hass, DOMAIN, issue_id)


def _forget_not_heated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    from homeassistant.helpers import issue_registry as ir

    ir.async_delete_issue(hass, DOMAIN, f"{NOT_HEATED_ISSUE}_{entry.entry_id}")


def _hand_back_unit(
    hass: HomeAssistant,
    coordinator: SmartBoilerCoordinator,
    config: EntryConfig,
    stored: Mapping[str, Any],
    carry: ReloadCarry | None = None,
) -> ControlUnit | None:
    """Control is not in the options, but the last run left a hand-back owed (``stored``, the
    control state read at setup): a unit built from the options that took the boiler makes it —
    their write path and targets, with the device file's safety and writing for that path where
    the connection's file writes through it (``options_taken_with``) — and does nothing else;
    whole, where the last run's stop skipped it at a settings save and the carry is fresh
    (I23.5, R3.5)."""
    from .control import ControlUnit, report_owed_hand_back
    from .control_config import options_taken_with
    from .second_drive import stored_debts, stored_hold

    # W32: the circuit the boiler mixes itself too, where that hold alone was left.
    if not owes_hand_back(stored) and not stored_hold(stored):
        return None
    taken_with = stored.get("taken_with")
    # Whatever cannot be read: the user is asked to hand back by hand.
    options = options_taken_with(taken_with, config.installation, coordinator.options)
    if options is None:
        logging.getLogger(__name__).error(
            "A hand-back is owed, but the options that took the boiler are gone: return the "
            "boiler to its own control by hand"
        )
        debts = None if owes_hand_back(stored) else stored_debts(stored)
        report_owed_hand_back(hass, coordinator.config_entry.entry_id, second=debts)
        return None
    unit = ControlUnit(hass, coordinator, options, raw=taken_with, hand_back_only=True)
    unit.restore(stored, carry)
    return unit


def _tell_left_valves(coordinator: SmartBoilerCoordinator, config: EntryConfig) -> bool:
    """W42, at each setup: the mixing valves the last run still held, against the circuits control
    drives now — none where control is not in the options, is a relay's, or cannot be used. A hold
    with its circuit stays in the control state for the unit, which hands it back or goes on with
    it, and its notice goes; every other one is told — the same notice again, its ID naming the
    entity: one there stays one, one ignored stays ignored, one lost to a crash comes back — and
    stays in the state until its notice goes (``_follow_confirmed_valves``). An entity control
    will write to now (its stored wish on; one that cannot be read is off) has its notice cleared;
    a left hold naming it, or naming the entity of a hold its circuit takes back (only a damaged
    store has two), is only logged and leaves the state — no notice may name a temperature the
    unit's own hand-back contradicts. A record that names no entity leaves too. Whether the state
    changed, for the caller to save. Never raises."""
    from .mixing_drive import split_stored

    hass, control = coordinator.hass, config.control
    stored = coordinator.stored_control
    running = {m.circuit_id for m in control.loop.control.mixing} if control.configured else set()
    options = tuple(m for m in control.mixing if m.complete and m.circuit_id in running)
    on = stored.get("enabled") is True
    driven = {m.entity for m in options if m.entity} if on else set()
    for entity in sorted(driven):
        _each_valve(_forget_left_valve, hass, entity)
    if "mixing" not in stored:
        return False
    try:
        kept, left = split_stored(stored["mixing"], options)
    except Exception:  # the setup and the boiler's own hand-back go on
        _count_failed(hass, "mixing_valves")
        logging.getLogger(__name__).exception("Could not read the mixing valves the last run held")
        return False
    for record in kept.values():  # its circuit's drive hands it back, or goes on with it
        _each_valve(_forget_left_valve, hass, record["entity"])
    # A left hold on an entity that is driven, or that a circuit takes back, is never told.
    taken = driven | {str(record["entity"]) for record in kept.values()}
    for valve in left:
        if valve.entity in taken:
            _each_valve(_log_taken_valve, hass, valve)
        else:
            _each_valve(_report_left_valve, hass, valve)
    raw = stored["mixing"]
    holds = dict(kept)
    if isinstance(raw, Mapping):
        for key, record in raw.items():
            named = record.get("entity") if isinstance(record, Mapping) else None
            if str(key) in kept or not isinstance(named, str) or not named or named in taken:
                continue  # taken back, naming nothing, or its entity driven or taken: not told
            holds[str(key)] = dict(record)  # told: it stays until its notice goes
    if holds == raw:
        return False
    state = {name: value for name, value in stored.items() if name != "mixing"}
    coordinator.stored_control = {**state, "mixing": holds} if holds else state
    return True


def _each_valve[T](act: Callable[[HomeAssistant, T], None], hass: HomeAssistant, what: T) -> bool:
    """One mixing valve's notice raised or cleared (``act``) apart from the others': one that
    fails is logged and hides no other's (W42). Whether it went through. Never raises: the setup
    and the boiler's own hand-back go on."""
    try:
        act(hass, what)
    except Exception:
        _count_failed(hass, "mixing_valves")
        logging.getLogger(__name__).exception(
            "Could not tell of a mixing valve the last run left held"
        )
        return False
    return True


async def _async_save_told_valves(coordinator: SmartBoilerCoordinator) -> None:
    """The control state without the mixing valves whose notice went — cleared by the setup
    (``_tell_left_valves``) or confirmed by the user (``_follow_confirmed_valves``) —, in both
    stores at once. Never raises: a save that fails tells again at the next start, as the same
    issue."""
    try:
        await coordinator.async_save_control_now()
        # The entry store's copy at once too, not with the slow save 15 minutes on.
        await coordinator.async_save_now()
    except Exception:  # the setup, or the run, goes on
        _count_failed(coordinator.hass, "mixing_valves")
        logging.getLogger(__name__).exception(
            "Could not save the control state without the mixing valves whose notice went"
        )


def _follow_confirmed_valves(
    hass: HomeAssistant, coordinator: SmartBoilerCoordinator
) -> Callable[[], None]:
    """W42, while the entry is loaded: the user confirmed the notice of a mixing valve left held
    (Home Assistant removed ``mixing_left_<entity>`` of this domain) — every left hold naming
    that entity leaves the control state, the units' own copies too, and both stores are saved
    at once. Another domain, another issue, a creation or an update, an ID whose rest is no
    entity ID change nothing. The remover is returned. The listener never raises."""
    from homeassistant.core import Event, callback, valid_entity_id
    from homeassistant.helpers.issue_registry import (
        EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED,
        EventIssueRegistryUpdatedData,
    )

    prefix = f"{MIXING_LEFT_ISSUE}_"

    @callback
    def confirmed(event: Event[EventIssueRegistryUpdatedData]) -> None:
        try:
            data = event.data
            issue_id = data.get("issue_id")
            if data.get("action") != "remove" or data.get("domain") != DOMAIN:
                return
            if not isinstance(issue_id, str) or not issue_id.startswith(prefix):
                return
            entity = issue_id.removeprefix(prefix)
            if not valid_entity_id(entity) or not _forget_confirmed_valve(coordinator, entity):
                return
            coordinator.config_entry.async_create_task(
                hass, _async_save_told_valves(coordinator), "Smart Boiler confirmed mixing valve"
            )
        except Exception:  # the run goes on: the hold stays, told again at the next start
            _count_failed(hass, "mixing_valves")
            logging.getLogger(__name__).exception(
                "Could not let go of a mixing valve whose notice was confirmed"
            )

    return hass.bus.async_listen(EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, confirmed)


def _forget_confirmed_valve(coordinator: SmartBoilerCoordinator, entity: str) -> bool:
    """The left holds naming ``entity`` leave the control state: each running unit's own copy,
    from which the stores are written — a drive holding the entity now keeps its hold —; with
    no unit, what the last run left. Whether one did."""
    units = _units(coordinator)
    if units:
        gone = [unit.forget_left_valve(entity) for unit in units]
        return any(gone)
    stored = coordinator.stored_control
    raw = stored.get("mixing")
    if not isinstance(raw, Mapping):
        return False
    holds = {
        key: record
        for key, record in raw.items()
        if not isinstance(record, Mapping) or record.get("entity") != entity
    }
    if len(holds) == len(raw):
        return False
    state = {name: value for name, value in stored.items() if name != "mixing"}
    coordinator.stored_control = {**state, "mixing": holds} if holds else state
    return True


def _tell_stored_valves(hass: HomeAssistant, state: Mapping[str, Any]) -> None:
    """W42, where nothing takes a hold back now — the options cannot be read, the setup failed, the
    entry is disabled or gone: every mixing valve the control state (``state``) holds is told; the
    state stays as it is. Never raises."""
    from .mixing_drive import split_stored

    try:
        left = split_stored(state.get("mixing"), ())[1]
    except Exception:  # the boiler's own report, and what follows it, go on
        _count_failed(hass, "mixing_valves")
        logging.getLogger(__name__).exception("Could not read the mixing valves the last run held")
        return
    for valve in left:
        _each_valve(_report_left_valve, hass, valve)


def _tell_held_valves(coordinator: SmartBoilerCoordinator) -> None:
    """W42, once an entry's units have stopped and no run follows by itself — the entry disabled,
    or its setup failed for good: every mixing valve still held is told. The record stays, and the
    next setup decides (``_tell_left_valves``). Never raises."""
    try:
        state = coordinator.control_state
    except Exception:  # the unload, or the failed setup, goes on to its end
        _count_failed(coordinator.hass, "mixing_valves")
        logging.getLogger(__name__).exception("Could not read the mixing valves still held")
        return
    _tell_stored_valves(coordinator.hass, state)


def _log_taken_valve(hass: HomeAssistant, valve: LeftValve) -> None:
    """A hold whose entity another circuit, or another kind of drive, has now: the plugin writes
    there again, so only the log keeps what the entity was set to before control."""
    from .units import format_temperature, system_unit

    before = "not known"
    if valve.found is not None:
        before = format_temperature(valve.found, system_unit(hass.config.units.temperature_unit))
    logging.getLogger(__name__).warning(
        "The mixing valve %s was not handed back, and the settings drive it otherwise now: its "
        "earlier hold is dropped. Its temperature before control: %s",
        valve.entity,
        before,
    )


def _report_left_valve(hass: HomeAssistant, valve: LeftValve) -> None:
    """The repair issue of a mixing valve left as the plugin set it: what to set by hand — a
    controller its target before control, where known; a position valve closed."""
    from homeassistant.helpers import issue_registry as ir

    from .core.installation import MixingDrive
    from .units import format_temperature, system_unit

    placeholders = {"entity": valve.entity}
    position = valve.drive is MixingDrive.POSITION or (
        valve.drive is None and valve.entity.startswith("valve.")
    )
    if position:
        key = f"{MIXING_LEFT_ISSUE}_valve"
    elif valve.drive is None or valve.found is None:
        key = f"{MIXING_LEFT_ISSUE}_target_unknown"
    else:
        key = f"{MIXING_LEFT_ISSUE}_target"
        system = system_unit(hass.config.units.temperature_unit)
        placeholders["temperature"] = format_temperature(valve.found, system)
    logging.getLogger(__name__).warning(
        "The mixing valve %s stays as the plugin last set it: it was not handed back, and the "
        "plugin no longer drives it",
        valve.entity,
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{MIXING_LEFT_ISSUE}_{valve.entity}",
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=key,
        translation_placeholders=placeholders,
    )


def _forget_left_valve(hass: HomeAssistant, entity: str) -> None:
    """A circuit drives the entity again: nothing is left to be done by hand."""
    from homeassistant.helpers import issue_registry as ir

    ir.async_delete_issue(hass, DOMAIN, f"{MIXING_LEFT_ISSUE}_{entity}")


async def _async_warn_cap_left(coordinator: SmartBoilerCoordinator, config: EntryConfig) -> None:
    """W18 (W18-D2 b), where no control unit restores the store — control not in the options, or
    a hand-back owed through options that cannot be read: a set ``modulation_cap_in_force``
    (read cautiously) raises the same one-time warning as a unit's restore, its text by the
    options the boiler was taken with where they can be read, else any device's. Nothing is
    written to the boiler. Once read and told, the flag goes from the control data of both
    stores, every other key kept as it was (an owed hand-back stays owed), so the next start
    finds none; a save that fails is logged, and the warning then comes again at the next
    start."""
    from .control import cap_left_key, warn_cap_left
    from .control_config import options_taken_with

    stored = coordinator.stored_control
    if "modulation_cap_in_force" not in stored:
        return
    if stored_flag(stored.get("modulation_cap_in_force")):
        taken = options_taken_with(
            stored.get("taken_with"), config.installation, coordinator.options
        )
        key = CAP_NOT_RELEASED_DEVICE if taken is None else cap_left_key(taken)
        warn_cap_left(coordinator.hass, coordinator.config_entry.entry_id, key)
    coordinator.stored_control = {
        name: value for name, value in stored.items() if name != "modulation_cap_in_force"
    }
    try:
        await coordinator.async_save_control_now()
        # The entry store's copy at once too, not with the slow save 15 minutes on.
        await coordinator.async_save_now()
    except Exception:  # the setup goes on: the flag is read and told again at the next start
        _count_failed(coordinator.hass, "stored_data")
        logging.getLogger(__name__).exception(
            "Could not save the control state without the modulation cap's flag"
        )


async def _async_forget_control_session(coordinator: SmartBoilerCoordinator) -> None:
    """Control is not in the options: the wish and the last command the last run stored go at
    once, so control added back later starts off, with nothing to give again. A unit that only
    hands back stores them so itself."""
    stored = coordinator.stored_control
    if not stored.get("enabled") and stored.get("last_command") is None:
        return
    coordinator.stored_control = {**stored, "enabled": False, "last_command": None}
    await coordinator.async_save_control_now()


def _forget_latch_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Control is not in the options: no control switch is left to clear the latch its issue
    tells of (V7), nor a hand-back without a latch to resume (Y1), so their issues go."""
    from homeassistant.helpers import issue_registry as ir

    for key in ("control_latched", *HAND_BACK_ISSUES):
        ir.async_delete_issue(hass, DOMAIN, f"{key}_{entry.entry_id}")


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload for a change of the options only: a reload hands control back and starts a new
    session, which a new title or preference — the options' level of detail, which changes only
    what they show, and the Boiler page in the sidebar, shown or hidden at once — must not
    cause. I23.5: where the write path lapses by itself and the saved options keep control with
    the same route, the reload carries control instead (``_request_carry``)."""
    from .const import reloaded_options

    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is not None and reloaded_options(entry.options) == reloaded_options(
        coordinator.options
    ):
        from .panel import async_setting_saved

        try:
            await async_setting_saved(hass, entry)
        except Exception:  # a display's matter: the save is made all the same
            _count_failed(hass, "page")
            logging.getLogger(__name__).exception(
                "The Smart Boiler page could not be shown or hidden"
            )
        return
    if coordinator is not None and coordinator.journal is not None:
        # The journal names the sections saved changed (I10.6), before the reload.
        old, new = reloaded_options(coordinator.options), reloaded_options(entry.options)
        changed = sorted(key for key in old.keys() | new.keys() if old.get(key) != new.get(key))
        try:
            coordinator.journal.settings_saved(changed)
        except Exception:  # the save is made all the same
            _count_failed(hass, "journal")
            logging.getLogger(__name__).exception("The journal could not note the settings save")
    # I23.5: where the saved options keep control on a route that lapses by itself, the reload's
    # stop may carry control instead of handing back — asked for here, used only by this very
    # task's unload, and gone once the reload is over.
    task = asyncio.current_task()
    requested = _request_carry(hass, entry, coordinator, task)
    try:
        # Not running (its setup failed): whatever changed, it is set up again.
        await hass.config_entries.async_reload(entry.entry_id)
    finally:
        if requested:
            requests = hass.data.get(CARRY_REQUEST_KEY, {})
            if requests.get(entry.entry_id) is task:
                del requests[entry.entry_id]


def _request_carry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: SmartBoilerCoordinator | None,
    task: asyncio.Task[Any] | None,
) -> bool:
    """I23.5 (R1.6 to R1.8): ask that the reload this options listener is about to await carry
    control: only with a current task, the entry's ``setup_lock`` there and free — nothing else
    is reloading, disabling or removing it now —, a run whose control holds the boiler, and the
    saved options passing ``ControlUnit.carry_refusal_for``. The stop judges the rest again.
    Whether it was asked; anything that cannot be judged asks nothing — the hand-back."""
    logger = logging.getLogger(__name__)
    lock = getattr(entry, "setup_lock", None)
    if task is None or lock is None or lock.locked():
        logger.debug("The settings save hands the boiler back: the entry is busy")
        return False
    unit = None if coordinator is None else coordinator.control
    if unit is None or unit.hand_back_only or not unit.controlling:
        return False
    try:
        refused = unit.carry_refusal_for(entry.options)
    except Exception:  # cannot be judged: the hand-back
        _count_failed(hass, "carry")
        logger.exception("Could not judge whether the settings save carries control")
        return False
    if refused is not None:
        logger.info("The settings save hands the boiler back (%s)", refused)
        return False
    hass.data.setdefault(CARRY_REQUEST_KEY, {})[entry.entry_id] = task
    return True


def _remove_stale_entities(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: SmartBoilerCoordinator
) -> None:
    """Entities the options no longer create — a circuit taken out, a signal unmapped,
    control removed — go from the registry. Disabled ones the platforms still create stay. Only
    a platform that set itself up in this setup says what is stale: one that failed or did not
    run keeps its registry entries — names, areas, disabled flags (PB-07). A retired platform
    creates nothing: its entities go (``RETIRED_PLATFORMS``)."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    expected = coordinator.expected_entities
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        if registered.domain in RETIRED_PLATFORMS or (
            registered.domain in coordinator.platforms_set_up
            and (registered.domain, registered.unique_id) not in expected
        ):
            registry.async_remove(registered.entity_id)


def _registry_ids(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, str]:
    """Each entity the options name that is in the entity registry, with its registry entry."""
    from homeassistant.helpers import entity_registry as er

    from .config import named_entities

    registry = er.async_get(hass)
    return {
        entity: found.id
        for entity in named_entities(entry.options)
        if (found := registry.async_get(entity)) is not None
    }


def _follow_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: SmartBoilerCoordinator,
    registered: Mapping[str, str] | None = None,
) -> Callable[[], None]:
    """P-19 (follow, provisional, K4): every entity the options name — and, for a unit that
    only hands back, the options the boiler was taken with — is followed in the entity registry.
    A rename is carried into the options, one reload as any options save (X5.13), and into what
    control keeps for it; a removal raises a repair issue naming the fields, and the plugin goes
    on without the entity (the missing-data rules) until it is back or the options no longer
    name it. Any other change of the registry is not the plugin's."""
    from homeassistant.core import Event, callback
    from homeassistant.helpers import entity_registry as er
    from homeassistant.helpers import issue_registry as ir
    from homeassistant.helpers.event import async_track_entity_registry_updated_event

    named = _named_entities(entry, coordinator)
    _clear_removed_issues(hass, entry, named)
    # Renames of one batch — a device renamed renames its entities one after the other — are
    # applied together at the next turn of the event loop: the options' save starts the reload
    # at once, and its unload would stop following before the rest of the batch.
    pending: list[tuple[str, str]] = []

    @callback
    def follow_pending() -> None:
        renames = list(pending)
        pending.clear()
        _follow_renames(hass, entry, coordinator, renames)

    @callback
    def changed(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        data = event.data
        entity = data["entity_id"]
        if data["action"] == "update":
            old = data.get("old_entity_id")
            if isinstance(old, str) and old != entity:
                if not pending:
                    hass.loop.call_soon(follow_pending)
                pending.append((old, entity))
        elif data["action"] == "remove":
            fields = _named_entities(entry, coordinator).get(entity, ())
            _report_removed(hass, entry, entity, fields)
        else:  # registered again: back in Home Assistant
            ir.async_delete_issue(hass, DOMAIN, _removed_issue_id(entry.entry_id, entity))

    # PB-55: what changed while the entry was set up, before this listener — found through the
    # registry entries noted as setup began (``registered``): followed or reported as above.
    registry = er.async_get(hass)
    missed: list[tuple[str, str]] = []
    for entity, registry_id in (registered or {}).items():
        found = registry.entities.get_entry(registry_id)
        if found is None:
            _report_removed(hass, entry, entity, named.get(entity, ()))
        elif found.entity_id != entity:
            missed.append((entity, found.entity_id))
    if missed:
        _follow_once_set_up(hass, entry, coordinator, missed)
    return async_track_entity_registry_updated_event(hass, list(named), changed)


def _follow_once_set_up(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: SmartBoilerCoordinator,
    renames: list[tuple[str, str]],
) -> None:
    """PB-55: renames found at the end of setup are followed — an options save, so a reload —
    only once the setup has returned to whoever started it: a reload begun earlier would unload
    the entry before that caller reads its state, and the setup would read as failed. The last
    step of a setup is the entry's state set to loaded or, while the integration itself is set
    up, the integration's loaded event (Home Assistant 2026.9.3, ``setup.py`` and
    ``config_entries.py``); the caller resumes in the same turn of the event loop, so the
    follow runs at the next turn. An entry unloaded or set up again meanwhile follows nothing:
    its own setup looks again."""
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.const import EVENT_COMPONENT_LOADED
    from homeassistant.core import Event, callback

    done = False

    @callback
    def follow() -> None:
        if entry.state is ConfigEntryState.LOADED and entry.runtime_data is coordinator:
            _follow_renames(hass, entry, coordinator, renames)

    @callback
    def last_step() -> None:
        nonlocal done
        if done:
            return
        done = True
        # Not removed while Home Assistant goes through the listeners: at the next turn, as the
        # follow itself, which so starts after the caller of the setup has resumed.
        hass.loop.call_soon(unsubscribe)
        hass.loop.call_soon(follow)

    if _integration_setting_up(hass):

        @callback
        def component_loaded(event: Event[Any]) -> None:
            if event.data.get("component") == DOMAIN:
                last_step()

        unsubscribe = hass.bus.async_listen(EVENT_COMPONENT_LOADED, component_loaded)
    else:

        @callback
        def state_changed() -> None:
            if entry.state is ConfigEntryState.LOADED:
                last_step()

        unsubscribe = entry.async_on_state_change(state_changed)


def _integration_setting_up(hass: HomeAssistant) -> bool:
    """Whether Home Assistant is still setting the integration itself up — its entries are set
    up within that and its loaded event comes last. Read from the setup's own record (Home
    Assistant 2026.9.3, ``setup.py``: the integration's future is kept under ``setup_tasks``
    until its entries are set up); where that record is not found, false: the follow then
    waits for the entry's own state only."""
    try:
        from homeassistant.setup import _DATA_SETUP
    except ImportError:  # pragma: no cover - an older or newer Home Assistant
        return False
    setting_up = hass.data.get(_DATA_SETUP)
    return isinstance(setting_up, dict) and DOMAIN in setting_up


def _named_entities(
    entry: ConfigEntry, coordinator: SmartBoilerCoordinator
) -> dict[str, tuple[str, ...]]:
    from .config import named_entities

    found = dict(named_entities(entry.options))
    for unit in _units(coordinator):
        for entity, fields in unit.named_entities().items():
            found.setdefault(entity, fields)
    return found


def _follow_renames(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: SmartBoilerCoordinator,
    renames: list[tuple[str, str]],
) -> None:
    """Entities the plugin uses got other IDs: what control keeps for them follows — stored at
    once — and so do the options, whose save reloads the entry as any options save does: one
    reload for the batch. Where only what a unit that hands back keeps named one, the entry is
    reloaded to hand back through the new ID. An entry removed meanwhile is left alone."""
    from .config import rename_entity

    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        return
    options: dict[str, Any] = dict(entry.options)
    kept = False
    for old, new in renames:
        logging.getLogger(__name__).info("%s is now %s: the plugin follows it", old, new)
        for unit in _units(coordinator):
            kept = unit.rename_entity(old, new) or kept
        try:  # W29: the same indicator under a new name keeps its count
            coordinator.rename_interface_watch(old, new)
        except Exception:  # the count never stops the rename
            _count_failed(hass, "interface_restarts")
            logging.getLogger(__name__).exception(
                "The count of the interface's restarts could not follow %s to %s", old, new
            )
        options = rename_entity(options, old, new)
    if kept:
        coordinator.schedule_control_save()
    if options != dict(entry.options):
        hass.config_entries.async_update_entry(entry, options=options)
    elif kept:
        hass.config_entries.async_schedule_reload(entry.entry_id)


def _removed_issue_id(entry_id: str, entity: str) -> str:
    return f"{REMOVED_ISSUE}_{entry_id}_{entity}"


def _told_fields(fields: tuple[str, ...]) -> tuple[str, ...]:
    """The fields a removal is told for. W67: not the list of rooms that keep the limits near
    freezing: an exception for a room that is gone does nothing."""
    from .control_config import VALVE_GUARD_FROST_KEPT

    return tuple(name for name in fields if name != f"{CONTROL}.{VALVE_GUARD_FROST_KEPT}")


def _report_removed(
    hass: HomeAssistant, entry: ConfigEntry, entity: str, fields: tuple[str, ...]
) -> None:
    """The repair issue of an entity the options name that Home Assistant removed: a warning,
    not fixable, kept across restarts (nothing would raise it again). None for an entity only
    fields that need none name (``_told_fields``)."""
    from homeassistant.helpers import issue_registry as ir

    told = _told_fields(fields)
    if fields and not told:
        return
    shown = ", ".join(told) or "-"
    logging.getLogger(__name__).warning(
        "%s is no longer in Home Assistant (%s): the plugin goes on without it", entity, shown
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        _removed_issue_id(entry.entry_id, entity),
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=REMOVED_ISSUE,
        translation_placeholders={"field": shown, "entity": entity},
    )


def _clear_removed_issues(
    hass: HomeAssistant, entry: ConfigEntry, named: Mapping[str, tuple[str, ...]]
) -> None:
    """At setup: an entity's removal issue goes once the options no longer name it in a field it
    is told for (``_told_fields``) or it is back in the registry."""
    from homeassistant.helpers import entity_registry as er
    from homeassistant.helpers import issue_registry as ir

    prefix = _removed_issue_id(entry.entry_id, "")
    registry = er.async_get(hass)
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain != DOMAIN or not issue_id.startswith(prefix):
            continue
        entity = issue_id.removeprefix(prefix)
        if not _told_fields(named.get(entity, ())) or registry.async_get(entity) is not None:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


def _delete_removed_issues(hass: HomeAssistant, entry_id: str) -> None:
    """The entry is gone: so are its removal issues."""
    from homeassistant.helpers import issue_registry as ir

    prefix = _removed_issue_id(entry_id, "")
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and issue_id.startswith(prefix):
            ir.async_delete_issue(hass, DOMAIN, issue_id)
