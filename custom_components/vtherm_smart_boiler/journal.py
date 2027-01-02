"""The plugin's journal kept for the Boiler page
(``docs/en/development/plans/plan-i10-boiler-page.md``, I10.6):
each change of control's state or of the monitor's alarms is looked at and journaled by
``core.journal``, with the plugin's starts and stops and each settings save — from the page or
the settings. Kept in a store of its own beside the entry's, written a minute after a change and
at once when the entry unloads; Home Assistant writes what is pending when it stops. The journal
only watches: a failure in it is logged and changes nothing else.

I20.5: the start and the stop carry their cause (``core.journal.Cause``). Home Assistant starting
is its state not yet running as the journal starts following; Home Assistant stopping is its stop
event, or its state at the unload; a settings save is the reload the plugin's options listener
asks for right after noting the save here; the entry disabled is its ``disabled_by`` at the
unload; any other unload while Home Assistant runs is a reload. An update is a start whose
version — the manifest's — differs from the one the store kept at the last run (kept from I20.5
on: the first start after it cannot tell). At the stop each alarm still on is ended; at the
start, each still on is journaled again (``core.journal.on_at_stop``).

W33: the outdoor cut-off beginning to hold heating off, and ending, are journaled
(``core.journal``) from control's status while control holds the boiler; while it does not, the
cut-off only "would hold" and the journal says nothing of it.

W61: the limit of open valves keeping wanted heat back (``valves_held``, ``valves_held_end``),
from control's status: the guard holds — too few valves open, a room too small to heat alone that
waits for others (W66), or a valve that matters cannot be read; a relay still opening is none —
while someone wants the heat (``ControlStatus.heat_wanted``). While control does not set
the boiler's heating by its mode — off, handed back, also after an error in its step — the guard
holds nothing, so the hold ends; while it waits for data, or after a step that failed without a
hand-back, the journal does not know and keeps what it had. A hold is dated when it began, which is
earlier than the look that tells it: it is put in its place by time.

W34: a reset of a measured building value, and its undo, are journaled (``building_reset``,
``building_restored``) with who pressed — the Home Assistant user's ID, none for an automation —
by the coordinator's reset and undo.

I22.19: a settings save — from the settings or the Boiler page, whose save goes through the
settings' own form — lists each field it changed, before → after with its unit, from the options
this run started with to those just stored; the MQTT top topic and node only as changed.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, CoreState, Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import JOURNAL_STORE_VERSION, journal_store_key
from .core.alarms import AlarmKind
from .core.controller import ControlMode, HeldReason
from .core.hot_water_request import Last
from .core.journal import (
    Cause,
    Change,
    Entry,
    JournalState,
    Kind,
    Observed,
    RoomHold,
    ValvesCause,
    ValvesHeld,
    building_reset,
    building_restored,
    entry_from_stored,
    entry_to_stored,
    follow,
    hot_water_request_ended,
    hot_water_requested,
    interface_restarted,
    lowest_water_found,
    off_hold_moved,
    on_at_stop,
    option_changes,
    probe_not_followed,
    prune,
    settings_saved,
    start_cause,
    stopped,
    valve_hold,
    valve_starts,
)
from .core.outdoor_cutoff import CutoffState
from .core.signal_check import OutdoorStatus
from .core.valve_guard import shown_sum
from .core.why import Why
from .failed_reads import count_failed

if TYPE_CHECKING:
    from .control import ControlStatus
    from .coordinator import SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

SAVE_DELAY_S = 60.0
# A save the page started is the one the settings report within this time (I10.4's save drives
# the options flow, whose listener follows at once).
PAGE_SAVE_S = 60.0
# The modes in which control does not hold the boiler (``core.boiler_call``).
NOT_HOLDING = frozenset({ControlMode.DISABLED, ControlMode.NOT_ALLOWED, ControlMode.HANDED_BACK})


def journal_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, JOURNAL_STORE_VERSION, journal_store_key(entry_id), atomic_writes=True)


def observed(coordinator: SmartBoilerCoordinator) -> Observed:
    """One look at control and the alarms, as their entities show them: each alarm by the key of
    its entity, with its level while active, ``None`` while it cannot be judged. I16.2: what the
    long burn found (its class), "rooms keep calling" as an event too, and each event's
    evidence taken as it came on; I16.4: frequent starts' likely cause as what they found."""
    alarms: dict[str, str | None] = {}
    findings: dict[str, str] = {}
    whys: dict[str, Why] = {}
    data = coordinator.data
    if data is not None:
        for kind, alarm in data.alarms.items():
            if alarm.active is None:
                alarms[f"alarm_{kind.value}"] = None
            elif alarm.active:
                level = "alarm" if alarm.level is None else alarm.level.value
                alarms[f"alarm_{kind.value}"] = level
        too_hot = f"alarm_{AlarmKind.CIRCUIT_TOO_HOT.value}"
        circuits = coordinator.circuits_too_hot
        if circuits and too_hot in alarms:  # W32: which circuits, by name
            findings[too_hot] = ", ".join(circuits)
        found = coordinator.long_run.found
        if found is not None:
            alarms["long_burn"] = "warning"
            findings["long_burn"] = found.value
        stops = data.stops
        if stops.stop.since_s is None:  # the flame unknown: as its binary sensor shows it
            alarms["rooms_keep_calling"] = None
        elif stops.rooms_keep_calling:
            alarms["rooms_keep_calling"] = "warning"
        whys = dict(coordinator.whys)
        # I16.4: frequent starts' likely cause, as taken when they came on or changed level.
        findings.update((k, v) for k, v in coordinator.findings.items() if k in alarms)
        check = coordinator.outdoor_check(data.now)
        if check is None or check.status is OutdoorStatus.UNKNOWN:
            alarms["outdoor_sensor_problem"] = None
        elif check.status is not OutdoorStatus.OK:
            alarms["outdoor_sensor_problem"] = "warning"
            # I20.5: what it found — stuck, off the weather, the weather's own value.
            findings["outdoor_sensor_problem"] = check.status.value
    control = coordinator.control
    if control is None:
        return Observed(False, None, None, None, (), alarms, findings, whys)
    status = control.status
    for raised in status.alarms:
        alarms[f"alarm_{raised.value}"] = "alarm"
    second = status.second_circuit
    if second is not None and second.get("fault") and "alarm_second_circuit_lost" in alarms:
        # W32: why the circuit the boiler mixes itself was given back alone.
        findings["alarm_second_circuit_lost"] = str(second["fault"])
    for unknown in status.unknown_alarms:
        alarms.setdefault(f"alarm_{unknown.value}", None)
    controlling = status.mode not in NOT_HOLDING
    valves, valves_known = _valves_told(status, controlling)
    return Observed(
        controlling=controlling,
        called=status.boiler_called,
        call_reason=status.call_reason,
        # The setpoint written, to 0.1 K as its sensor shows it.
        water=None if status.requested is None else round(status.requested, 1),
        reasons=tuple(status.reasons),
        alarms=alarms,
        findings=findings,
        whys=whys,
        # I28.5: each mixing valve's target while control drives it, and its safety closes.
        mixing_targets={
            str(item["circuit"]): float(item["target"])
            for item in status.mixing
            if item.get("state") != "off" and item.get("target") is not None
        },
        mixing_closed={
            str(item["circuit"]): str(item["safety"])
            for item in status.mixing
            if item.get("safety") is not None
        },
        # W33: the outdoor cut-off holds heating off — told only while control holds the boiler,
        # by the rule control's step applied (``ControlStatus.cutoff_holds``), as the binary
        # sensor and the history's series read it.
        cutoff=_cutoff_told(status, controlling),
        valves=valves,
        valves_known=valves_known,
    )


_VALVES_CAUSE = {
    HeldReason.VALVES_TOO_CLOSED: ValvesCause.TOO_CLOSED,
    HeldReason.SMALL_ROOMS_WAIT: ValvesCause.SMALL_ROOMS,
    HeldReason.VALVES_NOT_KNOWN: ValvesCause.NOT_KNOWN,
}


def _valves_told(status: ControlStatus, controlling: bool) -> tuple[ValvesHeld | None, bool]:
    """W61: the limit of open valves as the journal is told it, and whether that is known. While
    control does not set the boiler's heating by its mode (off, handed back — also after an error
    in its step —, not allowed) the guard holds nothing: known, and none, so a hold told ends.
    Held: the guard holds (``ControlStatus.held``: a relay still opening is none) and heat is
    wanted (``heat_wanted``), with the sum and the sum a start needs in whole percent. Not known —
    ``held_known`` false: a step that failed without a hand-back, control waiting for data — or
    heat wanted not known: none is told, and the journal keeps what it had. Otherwise known, and
    none. W66: a hold for the rooms too small to heat alone has no figures: "together 0 %" beside
    an open relay would puzzle."""
    if not controlling:
        return None, True
    if not status.held_known:
        return None, False
    cause = None if status.held is None else _VALVES_CAUSE.get(status.held)
    if cause is None:
        return None, True  # the cut-off's hold and the valves held open have their own entries
    if status.heat_wanted is None:
        return None, False
    if not status.heat_wanted:
        return None, True
    guard = status.guard
    if guard is None or cause is ValvesCause.SMALL_ROOMS:
        return ValvesHeld(cause), True
    total = shown_sum(guard.told_pct)  # as the sensor shows it: rounded down
    return ValvesHeld(cause, None if total is None else float(total), _percent(guard.start)), True


def _percent(value: float | None) -> float | None:
    """A percent as it is journaled: whole; none for a value that is not a finite number."""
    if value is None or not math.isfinite(value):
        return None
    return float(round(value))


def _cutoff_told(status: ControlStatus, controlling: bool) -> CutoffState | None:
    """W33: the outdoor cut-off as the journal is told it. Held: control holds heating off by it
    now. Not held: control holds the boiler and the cut-off itself does not hold, so its end has
    a true cause (below, no live reading, off). Otherwise ``None``, not known, and the journal
    keeps what it had: before control's first step, while control does not hold the boiler (so
    switching control off journals no end), and while the cut-off would hold but control's step
    does not apply it (the recognition period, writes blocked)."""
    cutoff = status.cutoff
    if cutoff is None or not controlling:
        return None
    if status.cutoff_holds:
        return cutoff  # control applies it only where the cut-off holds (``_holds_by_cutoff``)
    return None if cutoff.holding else cutoff


class Journal:
    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self.hass = hass
        self._store = journal_store(hass, entry_id)
        self._entries: list[Entry] = []
        self._state = JournalState()
        self._failing = False
        # The page's save waiting for the settings' report: when, and what it changed.
        self._page_save: tuple[float, tuple[str, ...]] | None = None
        self._coordinator: SmartBoilerCoordinator | None = None
        # I20.5: the plugin's version the store kept at the last run, and this run's.
        self._kept_version: str | None = None
        self._version: str | None = None
        self._settings_saved = False  # I20.5: a settings save reloads the plugin next
        self._room_holds: dict[str, RoomHold] = {}  # W9: the rooms with a valve held open now

    @property
    def entries(self) -> tuple[Entry, ...]:
        return tuple(self._entries)

    def came_on(self, key: str) -> float | None:
        """When the alarm ``key``, on now, came on as the journal saw it — its start, or the last
        run's (I20.5); ``None`` where it is not known or the alarm is not on."""
        return self._state.since.get(key)

    async def async_load(self) -> None:
        """Read what the last runs kept; a store that cannot be read starts an empty journal."""
        try:
            raw = await self._store.async_load()
        except Exception:  # a damaged journal must not stop the plugin
            count_failed(self.hass, "journal")
            _LOGGER.warning("The journal could not be read; it starts empty", exc_info=True)
            raw = None
        stored = raw.get("entries") if isinstance(raw, dict) else None
        read = (entry_from_stored(item) for item in stored) if isinstance(stored, list) else ()
        self._entries = prune((entry for entry in read if entry is not None), self._now())
        kept = raw.get("plugin") if isinstance(raw, dict) else None
        self._kept_version = kept if isinstance(kept, str) else None

    @callback
    def async_follow(self, coordinator: SmartBoilerCoordinator) -> CALLBACK_TYPE:
        """Journal the start with its cause, then every change of the monitor's data and
        control's state, and the stop of Home Assistant; returns what stops following. I20.5:
        the alarms on at the last run's stop are journaled "still on" as the first look finds
        them on."""
        from .coordinator import _plugin_version

        self._coordinator = coordinator
        self._version = _plugin_version(self.hass)
        cause = start_cause(
            self._entries,
            home_assistant_starting=self.hass.state is not CoreState.running,
            kept_version=self._kept_version,
            version=self._version,
        )
        self._state = JournalState(
            was_on=on_at_stop(self._entries),
            valve_starts=valve_starts(self._entries, self._now()),
        )
        self._add([Entry(self._now(), Kind.STARTED, cause=cause)])

        @callback
        def look() -> None:
            try:
                self._state, entries = follow(self._state, observed(coordinator), self._now())
                self._add(entries)
            except Exception:  # the journal never disturbs what it watches
                count_failed(self.hass, "journal")
                if not self._failing:
                    _LOGGER.exception("The journal could not follow a change")
                self._failing = True
            else:
                self._failing = False

        @callback
        def stopping(_event: Event) -> None:
            self._add([*self._handed_back_at_stop(), *self._stop(Cause.HOME_ASSISTANT)])

        unsubs = [
            coordinator.async_add_listener(look),
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stopping),
        ]
        if coordinator.control is not None:
            unsubs.append(coordinator.control.async_add_listener(look))
        look()

        @callback
        def stop_following() -> None:
            for unsub in unsubs:
                unsub()

        return stop_following

    def note_page_save(self, changed: Iterable[str]) -> None:
        """The page is saving the settings: the save the settings report next is the page's."""
        self._page_save = (self._now(), tuple(changed))

    def forget_page_save(self) -> None:
        self._page_save = None

    def settings_saved(
        self,
        changed: Iterable[str],
        before: Mapping[str, Any] | None = None,
        after: Mapping[str, Any] | None = None,
    ) -> None:
        """The settings were saved — from the page when it noted a save just before, naming
        what it changed, else from the settings, naming the sections that changed. I20.5: the
        reload that follows is the settings' — the stop says so. I22.19: with each field it
        changed, before → after (``_changes``)."""
        now = self._now()
        self._settings_saved = True
        page, self._page_save = self._page_save, None
        changes = self._changes(before, after)
        if page is not None and now - page[0] <= PAGE_SAVE_S:
            self._add([settings_saved(now, "page", page[1], changes)])
        else:
            self._add([settings_saved(now, "settings", changed, changes)])

    def _changes(
        self, before: Mapping[str, Any] | None, after: Mapping[str, Any] | None
    ) -> tuple[Change, ...]:
        """I22.19: each field a save changed — ``before`` the options this run started with,
        ``after`` those just stored, each the entry's own where not given (the options listener
        runs before the reload replaces this run) —, with its unit, the MQTT top topic and node
        only as changed. A failure to work them out journals the save without them."""
        from .config_flow import REDACTED_SETTINGS, SETTING_UNITS

        coordinator = self._coordinator
        try:
            if before is None and coordinator is not None:
                before = coordinator.options
            if after is None and coordinator is not None:
                after = coordinator.config_entry.options
            if before is None or after is None:
                return ()
            return option_changes(before, after, units=SETTING_UNITS, redacted=REDACTED_SETTINGS)
        except Exception:  # the save is journaled all the same
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not work out what the settings save changed")
            return ()

    # -- I22.2 (agent A): the hot-water request ------------------------------------------------

    def hot_water_requested(self, at: float) -> None:
        """ "Heat hot water now" pressed: the request is on."""
        self._add([hot_water_requested(at)])

    def hot_water_request_ended(self, last: Last, at: float | None = None) -> None:
        """The request off, with its outcome (``core.journal.hot_water_request_ended``)."""
        self._add([hot_water_request_ended(last, at)])

    # -- end of I22.2 ----------------------------------------------------------------------------
    def interface_restarted(self, at: float, duration: float | None) -> None:
        """I22.19: the boiler's interface restarted at ``at`` (control's restart indicator), and
        ``duration`` the seconds until control's commands went out again — ``None`` where they
        did not while it held the boiler. Journaled once that is known, in its place by time
        (oldest first); nothing once the stop is journaled."""
        if self._state.stopped:
            return
        entry = interface_restarted(at, duration)
        entries = list(self._entries)
        index = len(entries)
        while index > 0 and entries[index - 1].at > entry.at:
            index -= 1
        entries.insert(index, entry)
        self._entries = prune(entries, self._now())
        self._store.async_delay_save(self._stored, SAVE_DELAY_S)

    def off_hold_moved(self, at: float, hold_s: float, previous_s: float, source: str) -> None:
        """I26.2: the hold of VT's "off" moved to ``hold_s`` from ``previous_s`` (seconds),
        following ``source``; nothing once the stop is journaled."""
        if self._state.stopped:
            return
        self._add([off_hold_moved(at, hold_s, previous_s, source)])

    def valve_hold(self, at: float, room_id: str, *, begun: bool, cause: str | None) -> None:
        """W9: a valve of ``room_id`` held open for the boiler's pump (``begun``), or no longer,
        with the ``cause``: one pair of entries for each room's hold, so many a day
        (``core.journal.valve_hold``); nothing once the stop is journaled."""
        if self._state.stopped:
            return
        starts = valve_starts(self._entries, at, Kind.VALVE_HOLD)
        before = self._room_holds.pop(room_id, None)
        after, entry = valve_hold(before, at, room_id, begun=begun, cause=cause, starts=starts)
        if after is not None:
            self._room_holds[room_id] = after
        if entry is not None:
            self._add([entry])

    def lowest_water_found(self, at: float, lowest: float | None, asked: float | None) -> None:
        """W32: a probe found the boiler's own lowest water, ``lowest``, above the ``asked`` one
        (°C); nothing once the stop is journaled."""
        if self._state.stopped:
            return
        self._add([lowest_water_found(at, lowest, asked)])

    def probe_not_followed(self, at: float, shown: float | None, asked: float | None) -> None:
        """W32: the boiler showed ``shown`` and did not follow the warmer ``asked`` (°C); nothing
        once the stop is journaled."""
        if self._state.stopped:
            return
        self._add([probe_not_followed(at, shown, asked)])

    def building_reset(
        self, at: float, parameter: str, value: float | None, user: str | None
    ) -> None:
        """W34: the measured building value ``parameter`` was set aside — ``value`` what it was,
        ``None`` where none was measured —, by the Home Assistant user ``user``, or by an
        automation (``None``); nothing once the stop is journaled."""
        if self._state.stopped:
            return
        self._add([building_reset(at, parameter, value, user)])

    def building_restored(self, at: float, parameter: str, user: str | None) -> None:
        """W34: the reset of ``parameter`` was undone, by ``user`` (``None``: an automation);
        nothing once the stop is journaled."""
        if self._state.stopped:
            return
        self._add([building_restored(at, parameter, user)])

    async def async_stop(self, *, disabled: bool = False) -> None:
        """The entry unloads: the stop is journaled with its cause — Home Assistant stopping, the
        entry ``disabled``, a settings save, else a reload — and everything written at once."""
        if self.hass.is_stopping:
            cause = Cause.HOME_ASSISTANT
        elif disabled:
            cause = Cause.DISABLED
        elif self._settings_saved:
            cause = Cause.SETTINGS
        else:
            cause = Cause.RELOAD
        self._add([*self._handed_back_at_stop(), *self._stop(cause)], save=False)
        await self._store.async_save(self._stored())

    def _stop(self, cause: Cause) -> tuple[Entry, ...]:
        """I20.5: each alarm still on ended, then the stop with its cause — once."""
        self._state, entries = stopped(self._state, self._now(), cause)
        return entries

    def _handed_back_at_stop(self) -> list[Entry]:
        """The stop's own hand-back — an unload, a reload, Home Assistant stopping — which
        control makes before the stop is journaled, without a look of its own: journaled when
        the last look saw control holding the boiler (J4 I10.10, F18). One still owed is never
        said to be made: it is journaled as not confirmed yet — control let go, and the next
        start sends it again — so the stop leaves a trace beside its repair issue."""
        last = self._state.last
        coordinator = self._coordinator
        control = None if coordinator is None else coordinator.control
        if last is None or not last.controlling or control is None:
            return []
        if self._state.stopped:
            return []
        self._state = replace(self._state, last=replace(last, controlling=False), water=None)
        if control.carried_through_save:
            kind = Kind.KEPT_AT_SAVE  # I23.5: kept through the settings save, not handed back
        elif control.hand_back_owed:
            kind = Kind.HAND_BACK_UNCONFIRMED
        else:
            kind = Kind.HANDED_BACK
        return [Entry(self._now(), kind)]

    def _add(self, entries: Iterable[Entry], *, save: bool = True) -> None:
        added = list(entries)
        if not added:
            return
        merged = list(self._entries)
        for entry in added:
            index = len(merged)
            if entry.kind is Kind.VALVES_HELD:
                # W61: a hold is dated when it began, before the look that tells it (oldest first).
                while index > 0 and merged[index - 1].at > entry.at:
                    index -= 1
            merged.insert(index, entry)
        self._entries = prune(merged, self._now())
        if save:
            self._store.async_delay_save(self._stored, SAVE_DELAY_S)

    def _stored(self) -> dict[str, Any]:
        stored: dict[str, Any] = {"entries": [entry_to_stored(entry) for entry in self._entries]}
        version = self._version or self._kept_version
        if version is not None:  # I20.5: the next start tells an update by it
            stored["plugin"] = version
        return stored

    @staticmethod
    def _now() -> float:
        return dt_util.utcnow().timestamp()
