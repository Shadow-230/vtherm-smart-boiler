"""The only module that writes a room's valve: the last valves held open until the boiler's pump
stops, and then closed by the plugin (W9).

VT asks before it writes a valve it regulates. Where ``core.valve_hold`` says so, the answer is "the
plugin writes it": VT leaves the valve as it stands, remembers it as closed and asks no more. From
then on nobody but the plugin closes that valve. So each such valve has a note, stored before the
answer goes out (R36), which goes only once the valve reads closed, VT opens it, or somebody else
did (R38). A note an earlier run left is worked off too, with the option off as well.

What holds in every race:

- A question or a report that opens a valve takes its note away at once. Every writing looks for the
  note first, and a question waits for the one in flight: VT's word is the last one the valve gets
  (R38a).
- Nothing is awaited between what a closing is judged by and its note, so two questions never pass
  each other unseen and no lock is needed for the judging. The only lock is each valve's own, for
  the plugin's writings.
- VT may ask about a valve again while an older question of its still waits for an answer. The newer
  one rules: the older is answered "written by the plugin", or VT's older value would land last.
- A hold ends by the plugin's own clock, whatever fails: nothing of VT's can be waited for.
- Only a valve VT regulates is written. Once its thermostat is there and regulates it no more, the
  note goes; where the valve does not read closed then, a repair tells the user (``tell_left``).

What is written is the closed value VT asked for, and 100 minus it to the closing entity: never an
opening, never wider than the valve stands (R35).
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections import deque
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal

from homeassistant.core import (
    CALLBACK_TYPE,
    CoreState,
    HassJob,
    HomeAssistant,
    callback,
    split_entity_id,
    valid_entity_id,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .core.demand import zone_calls
from .core.valve_guard import OPEN_PCT, open_sum
from .core.valve_hold import (
    CLOSE_S,
    READ_BACK_S,
    Cause,
    Closing,
    ClosingAsked,
    Hold,
    HoldHouse,
    HoldNote,
    HoldRoom,
    RunSeen,
    ValveReads,
    WaterRun,
    announced_s,
    ended,
    follow_run,
    follow_setpoint,
    highest_setpoint,
    judge,
    may_begin,
    never,
    note_to_dict,
    notes_from,
    read_back_due,
    stuck,
    tolerance,
    wanted_shut,
    write_due,
    written,
)
from .failed_reads import count_failed
from .units import parse_number
from .vtherm_link import (
    HoldTold,
    regulates_valve,
    room_name,
    thermostats_naming,
    valve_entity,
)

if TYPE_CHECKING:
    from .coordinator import SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

STORE_S = 2.0  # R36: the note is stored within this, else VT closes the valve
WRITE_S = 8.0  # R38a: the longest writing, and the longest wait for one; VT waits 10 s
STOP_S = 5.0  # the closing at an unload or at Home Assistant's stop
TICK = timedelta(seconds=10)
# A valve Home Assistant has no state and no registry entry of for this long is gone.
GONE_S = 600.0
SILENT_S = 60.0  # control has told nothing for this long: it knows nothing
LOOK_AGAIN_S = 120.0  # a valve told as left is read again: it may report its closing late
SAVE_S = 1.0
STORE_VERSION = 1
LEFT_ISSUE = "held_valve_left"
HELD_VALVES_PLACE = "held_valves"  # W68: this module's errors among the plugin's failed reads
_VALVE_DOMAINS = frozenset({"number", "input_number"})
_RECALIBRATION = "recalibration"
_REGULATION = "regulation"


@dataclass(frozen=True, slots=True)
class HouseSeen:
    """What control tells the writer after each step. ``house``: its ``calling`` and ``run`` are
    left at their defaults, the writer fills them; ``before_stop_s``: how long the plugin may still
    heat with the valves shut — the limit's wait, else the hold of VT's "off"; ``fitting``: the
    rooms whose circuits let a valve be held (R32); ``heating``: the plugin heats for the rooms;
    ``relays_on`` and ``opening_s``: the guard's relays and its opening time, ``None`` and 0
    without it; ``guard_now``: that step's moment by the guard's clock."""

    house: HoldHouse
    run: RunSeen
    before_stop_s: float
    fitting: frozenset[str]
    heating: bool
    relays_on: tuple[tuple[str, float], ...] | None
    opening_s: float
    guard_now: float


@dataclass(frozen=True, slots=True)
class HeldValve:
    """A valve with a note: held open, being closed, or ``left`` by an earlier run and not judged
    yet. ``since``: wall clock, for showing only; ``cause``: why it is being closed; ``stuck``: not
    closed in time (R39)."""

    room_id: str
    valve: str
    state: Literal["held", "closing", "left"]
    since: float
    cause: Cause | None = None
    stuck: bool = False


@dataclass(frozen=True, slots=True)
class HeldShown:
    """What the sensor, the alarm and the diagnostics show. ``shut_by_us``: room and valve, read
    closed though VT told an opening, after a writing of the plugin's that took too long (R38a)."""

    valves: tuple[HeldValve, ...] = ()
    shut_by_us: tuple[tuple[str, str], ...] = ()

    @property
    def for_pump(self) -> tuple[HeldValve, ...]:
        """The valves that count as held open for the pump: held, or being closed and in time. Not
        one an earlier run left, nor one that did not close: that is the alarm's."""
        return tuple(one for one in self.valves if one.state != "left" and not one.stuck)


@dataclass(frozen=True, slots=True)
class HoldEvent:
    """A hold's start (``begun``) or its end with the cause, for the journal; ``at``: wall clock."""

    room_id: str
    valve: str
    begun: bool
    cause: Cause | None
    at: float


class HeldValvesStore(Store[list[dict[str, Any]]]):
    """The notes, written at once and atomically. Home Assistant's store only logs a write that
    fails, so what did reach the disk is kept here (``on_disk``), as ``ControlStore`` notes its
    writes: a hold counts on nothing else. Were a later Home Assistant to call its method no more,
    no valve would be held any longer."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        super().__init__(
            hass, STORE_VERSION, f"{DOMAIN}.{entry_id}.held_valves", atomic_writes=True
        )
        self.on_disk: list[dict[str, Any]] = []

    async def _async_write_data(self, *args: Any, **kwargs: Any) -> None:
        await super()._async_write_data(*args, **kwargs)
        data = args[0] if args else kwargs.get("data")
        if isinstance(data, dict) and isinstance(data.get("data"), list):
            self.on_disk = data["data"]


async def async_tell_left(hass: HomeAssistant, entry_id: str) -> None:
    """Nobody works the notes off any more — the entry disabled, removed, or not set up for good:
    each valve that does not read closed is told by a repair that outlives the entry, until the
    plugin has the note again. Never raises."""
    try:
        notes = notes_from(await HeldValvesStore(hass, entry_id).async_load())
    except Exception:  # what follows it — an unload, a removal — goes on
        count_failed(hass, HELD_VALVES_PLACE)
        _LOGGER.exception("Could not read which valves the plugin held open")
        return
    for note in notes:
        tell_left(hass, note)


def tell_left(hass: HomeAssistant, note: HoldNote, name: str | None = None) -> None:
    """The repair for a valve the plugin held open and cannot make sure of any more. Where it reads
    closed, or is another room's now, there is nothing to tell, and one already up goes. It
    outlives the entry, and the user dismisses it (Home Assistant's own confirm dialog). Two minutes
    later the valve is read again, and the repair goes where it reads closed by then. ``name``: the
    valve's last known one, for one that is gone. Never raises."""
    try:
        if _reads(hass, note) is ValveReads.CLOSED or _is_another_rooms(hass, note):
            _take_back_left(hass, note.valve)
            return
        entity = valve_entity(hass, note.valve)
        opening = note.stood_at if entity.position is None else entity.position
        _LOGGER.warning(
            "The valve %s was held open by the plugin and does not read closed; it may be left "
            "open",
            note.valve,
        )
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{LEFT_ISSUE}_{note.valve}",
            is_fixable=True,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=LEFT_ISSUE,
            translation_placeholders={
                "room": room_name(hass, note.room_id),
                "valve": entity.name or name or note.valve,
                "opening": f"{opening:g}",
            },
        )

        @callback
        def look_again(_now: datetime) -> None:
            try:
                if _reads(hass, note) is ValveReads.CLOSED:
                    _take_back_left(hass, note.valve)
            except Exception:
                count_failed(hass, HELD_VALVES_PLACE)
                _LOGGER.exception("Could not read the valve %s again", note.valve)

        job = HassJob(look_again, "Smart Boiler valve left open", cancel_on_shutdown=True)
        async_call_later(hass, LOOK_AGAIN_S, job)
    except Exception:  # what follows it, and the other valves, go on
        count_failed(hass, HELD_VALVES_PLACE)
        _LOGGER.exception("Could not tell that the valve %s may be left open", note.valve)


def _is_another_rooms(hass: HomeAssistant, note: HoldNote) -> bool:
    """Whether the noted room has given the valve up and another thermostat drives it now: VT moves
    it there. Where that cannot be read, it is not."""
    try:
        return regulates_valve(hass, note.room_id, note.valve) is False and bool(
            thermostats_naming(hass, note.valve) - {note.room_id}
        )
    except Exception:
        count_failed(hass, HELD_VALVES_PLACE)
        _LOGGER.exception("Could not read which room has the valve %s now", note.valve)
        return False


def _take_back_left(hass: HomeAssistant, valve: str) -> None:
    ir.async_delete_issue(hass, DOMAIN, f"{LEFT_ISSUE}_{valve}")


async def async_remove_store(hass: HomeAssistant, entry_id: str) -> None:
    """The entry is removed: its notes go."""
    await HeldValvesStore(hass, entry_id).async_remove()


def _reads(hass: HomeAssistant, note: HoldNote) -> ValveReads:
    """R38: how the noted valve reads now, with its closing entity where it has one."""
    entity = valve_entity(hass, note.valve)
    shut = None if note.closing_entity is None else valve_entity(hass, note.closing_entity).position
    return judge(note, entity.position, shut, step=entity.step, greatest=entity.greatest)


def _decision(value: float, settle_s: float) -> Any:
    """The answer "the plugin writes the valve, and it will end at ``value``"; ``None`` where
    ``vtherm_api`` is older than the question."""
    try:
        from vtherm_api import ValveWriteDecision
    except ImportError:
        return None
    return ValveWriteDecision(opening_degree=value, handled=True, settle_sec=settle_s)


@dataclass(frozen=True, slots=True)
class _Asked:
    """A question or a report of VT's that could be read."""

    room_id: str
    valve: str
    closing_entity: str | None
    value: float
    cause: str
    told: HoldTold | None

    @property
    def shut_at(self) -> float:
        return 0.0 if self.told is None else self.told.shut_at

    @property
    def opens(self) -> bool:
        return self.value > self.shut_at


@dataclass(frozen=True, slots=True)
class _Told:
    """What VT last said it writes to a valve, in the entity's units and in percent."""

    room_id: str
    value: float
    percent: float
    opens: bool


@dataclass(slots=True, eq=False)
class _Kept:
    """A note with what is done for it: a hold, a closing, or neither yet (an earlier run's).
    ``begun``: VT has the answer, and the journal the start. ``name``: the valve's last known one;
    ``told_left``: the writer itself has told that it does not close."""

    note: HoldNote
    since: float
    hold: Hold | None = None
    closing: Closing | None = None
    begun: bool = False
    gone_at: float | None = None
    complained: bool = False
    name: str | None = None
    told_left: bool = False


@dataclass(slots=True)
class _Lane:
    """One valve's traffic: the lock of the plugin's writings; whether one was given up and may
    still arrive (``slow``), until the valve is read or takes a later one in time; the number of
    VT's questions, and the values asked that VT has not reported yet."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    slow: bool = False
    turn: int = 0
    asked: deque[float] = field(default_factory=lambda: deque(maxlen=4))

    def take_turn(self, value: float) -> int:
        self.turn += 1
        self.asked.append(value)
        return self.turn

    async def free(self) -> bool:
        """Wait for a writing in flight, ``WRITE_S`` at most; whether none can arrive any more."""
        if not self.lock.locked():
            return not self.slow
        try:
            async with asyncio.timeout(WRITE_S), self.lock:
                return not self.slow
        except TimeoutError:
            return False


@dataclass(slots=True)
class _Late:
    """R38a: VT opened a valve while a writing of the plugin's took too long. From ``due`` on it is
    read; ``shut``: it read closed."""

    room_id: str
    closed: float
    due: float
    shut: bool = False


@dataclass(frozen=True, slots=True)
class NotHeld:
    """W68: a valve VT closed itself, and why the plugin did not keep it open. ``at``: when, seconds
    since the epoch."""

    room_id: str
    valve: str
    cause: Cause
    at: float


class ValveWriter:
    """Holds the notes, answers VT before it writes a valve, and closes the valves itself."""

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: SmartBoilerCoordinator,
        noted: Callable[[HoldEvent], None] | None = None,
    ) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self._noted = noted
        self._clock: Callable[[], float] = time.monotonic
        self._store = HeldValvesStore(hass, coordinator.config_entry.entry_id)
        self._notes: dict[str, _Kept] = {}  # by valve
        self._told: dict[str, _Told] = {}  # by valve, since the plugin's and VT's last start
        self._lanes: dict[str, _Lane] = {}
        self._late: dict[str, _Late] = {}
        self._seen: HouseSeen | None = None
        self._seen_at = 0.0
        self._run = WaterRun()
        self._setpoints: dict[str, tuple[tuple[float, float], ...]] = {}
        # Since when VT may have told a share: the plugin's start, and each room's as first seen.
        self._since = self._clock()
        self._rooms_since: dict[str, float] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        self._unsubs: list[CALLBACK_TYPE] = []
        self._at_stop_unsub: CALLBACK_TYPE | None = None
        self._stopping = False  # no hold begins; what is held is being closed
        self._stopped = False  # answers nothing, writes nothing
        self._used = False  # a note was there in this run: the store is written at the stop
        self._failures: set[str] = set()  # the places that have failed in this run
        self._not_held: dict[str, NotHeld] = {}  # by valve: why VT closed it itself last

    # --- lifecycle ------------------------------------------------------------------------

    async def async_load(self) -> None:
        """The notes an earlier run left. A repair that names such a valve stays until its note is
        dropped. Never raises."""
        try:
            found = notes_from(await self._store.async_load())
        except Exception:  # damaged, or of a later version: VT moves those valves at its next need
            count_failed(self.hass, HELD_VALVES_PLACE)
            _LOGGER.exception("Could not read which valves the last run held open")
            return
        now = dt_util.utcnow().timestamp()
        for note in found:
            self._notes[note.valve] = _Kept(note, now)
            self._used = True

    def start(self) -> None:
        """Its own clock, and its closing at Home Assistant's stop."""
        self._since = self._clock()
        self._unsubs.append(async_track_time_interval(self.hass, self._tick, TICK))
        # Beside control's hand-back, in a job of its own, so neither waits for the other.
        self._at_stop_unsub = self.hass.async_add_shutdown_job(
            HassJob(self._async_at_stop, f"{DOMAIN} held valves")
        )

    async def _async_at_stop(self) -> None:
        # Home Assistant goes through its shutdown jobs: one removed now would hide the next.
        self._at_stop_unsub = None
        await self.async_stop()

    async def async_stop(self) -> None:
        """Every hold and closing written once more, in time; then it does nothing more. The notes
        stay stored: the next start reads each valve back. Never raises."""
        if self._stopping:
            return
        self._stopping = True
        while self._unsubs:
            self._unsubs.pop()()
        if self._at_stop_unsub is not None:
            self._at_stop_unsub()
            self._at_stop_unsub = None
        try:
            now = self._clock()
            for record in list(self._notes.values()):
                if record.hold is not None:
                    self._end(record, Cause.UNLOADED, now)
            # While these run a question that opens a valve still takes its note away.
            closings = [record for record in self._notes.values() if record.closing is not None]
            async with asyncio.timeout(STOP_S):
                await asyncio.gather(*map(self._async_write, closings), return_exceptions=True)
        except TimeoutError:
            _LOGGER.warning(
                "A valve held open was not closed within %.0f s of the stop; the next start "
                "closes it",
                STOP_S,
            )
        except Exception:
            self._failed("closing the valves at the stop")
        finally:
            self._stopped = True
            for task in self._tasks:
                task.cancel()
        if self._used:
            await asyncio.wait({self._task(self._async_save())}, timeout=STORE_S)

    def _task(self, job: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        return self.hass.async_create_task(job, "Smart Boiler held valves")

    # --- the store ------------------------------------------------------------------------

    def _raw(self) -> list[dict[str, Any]]:
        return [note_to_dict(record.note) for record in self._notes.values()]

    async def _async_save(self) -> None:
        try:
            await self._store.async_save(self._raw())
        except Exception:
            count_failed(self.hass, HELD_VALVES_PLACE)
            _LOGGER.exception("Could not store which valves are held open")

    async def _async_stored(self, record: _Kept) -> bool:
        """R36: whether the note is on the disk, within ``STORE_S``. A write that takes longer is
        not cancelled: it could land after the next one."""
        await asyncio.wait({self._task(self._async_save())}, timeout=STORE_S)
        return note_to_dict(record.note) in self._store.on_disk

    def _save_soon(self) -> None:
        if not self._stopped:
            self._store.async_delay_save(self._raw, SAVE_S)

    # --- what control tells ---------------------------------------------------------------

    def follow(self, seen: HouseSeen | None, now: float | None = None) -> None:
        """After each control step; ``None``: control knows nothing, so every hold ends. Never
        raises."""
        if self._stopping:
            return
        now = self._clock() if now is None else now
        self._seen, self._seen_at = seen, now
        self._step(now)

    @callback
    def _tick(self, _now: datetime) -> None:
        self._step(self._clock())

    def _house_seen(self, now: float) -> HouseSeen | None:
        """What control last told; ``None`` where that is too long ago, or nothing."""
        if self._stopping or now - self._seen_at > SILENT_S:
            return None
        return self._seen

    # --- VT's question and report ----------------------------------------------------------

    async def async_before_valve_write(self, thermostat: Any, request: Any) -> Any:
        """VT's question before it writes a valve; ``None``: VT writes as ever. Never raises."""
        try:
            asked = None if self._stopped else self._read(thermostat, request)
            if asked is None:
                return None
            return await (self._async_opens(asked) if asked.opens else self._async_closes(asked))
        except Exception:  # never into VT: it writes its own value
            self._failed("answering VT's question about a valve")
            return None

    def _read(self, thermostat: Any, request: Any) -> _Asked | None:
        """What VT asks, or reports. The room is the thermostat's own entity: the request names the
        head's. ``None`` for anything that cannot be a valve of a room."""
        try:
            room_id = thermostat.entity_id
            valve, closing = request.opening_degree_entity_id, request.closing_degree_entity_id
            raw, cause, mode = request.opening_degree, request.cause, request.hvac_mode
        except Exception:  # a member missing, or its property failed
            return None
        value = parse_number(raw) if isinstance(raw, int | float) else None
        if not isinstance(room_id, str) or not room_id or value is None:
            return None
        if not isinstance(cause, str) or not isinstance(mode, str) or not _is_valve(valve):
            return None
        if closing is not None and (not _is_valve(closing) or closing == valve):
            return None
        return _Asked(room_id, valve, closing, value, str(cause), self._told_room(room_id))

    def _told_room(self, room_id: str) -> HoldTold | None:
        """The room as the link has it now; one that cannot be read is as one VT does not hold, so
        that it stops neither an opening, nor a closing, nor another room."""
        try:
            return self.coordinator.link.hold_room(room_id)
        except Exception:
            self._failed("reading a room")
            return None

    async def _async_opens(self, asked: _Asked) -> Any:
        """VT opens the valve: whatever the plugin had to do there is over, now. VT's writing comes
        after the one in flight."""
        lane = self._lane(asked.valve)
        turn = lane.take_turn(asked.value)
        self._opened(asked)
        in_time = await lane.free()
        if lane.turn != turn:
            return _decision(asked.value, 0.0)
        if not in_time:
            self._watch(asked)
        return None

    def _watch(self, asked: _Asked) -> None:
        """R38a: a writing of the plugin's may still shut the valve VT opens: it is read later."""
        due = self._clock() + READ_BACK_S
        self._late[asked.valve] = _Late(asked.room_id, asked.shut_at, due)

    async def _async_closes(self, asked: _Asked) -> Any:
        """VT closes the valve: put off, still put off, or — ``None`` — written by VT."""
        now = self._clock()
        lane = self._lane(asked.valve)
        turn = lane.take_turn(asked.value)
        self._late.pop(asked.valve, None)
        before = self._told.get(asked.valve)
        self._note_told(asked)
        record = self._notes.get(asked.valve)
        if record is None:
            return await self._async_hold(asked, before, lane, turn, now)
        if record.hold is not None:
            cause = self._why_ends(record, record.hold, asked, now)
            if cause is None:
                return _decision(asked.value, record.hold.until + CLOSE_S - now)
            self._end(record, cause, now)
        # VT writes "closed" itself; the plugin sees to it that the valve reads closed (R38).
        if not self._as_asked(record, asked):
            self._drop(asked.valve, Cause.VT_CLOSED)
        else:
            closing = record.closing or Closing(record.note, Cause.VT_CLOSED)
            record.closing = written(closing, now)
        await lane.free()
        return None if lane.turn == turn else _decision(asked.value, 0.0)

    def _as_asked(self, record: _Kept, asked: _Asked) -> bool:
        """The note brought to what VT closes now, where its settings changed since; ``False`` where
        the valve stood no wider than that, so nothing is left to close."""
        if asked.value >= record.note.stood_at:
            return False
        note = replace(
            record.note,
            room_id=asked.room_id,
            closed=asked.value,
            closing_entity=asked.closing_entity,
        )
        if note != record.note:
            record.note = note
            if record.closing is not None:
                record.closing = replace(record.closing, note=note)
            self._save_soon()
        return True

    async def _async_hold(
        self, asked: _Asked, before: _Told | None, lane: _Lane, turn: int, now: float
    ) -> Any:
        """R33, R36: the closing is put off where the rule allows it and the note is stored."""
        seen = self._house_seen(now)
        cause = Cause.NO_CONTROL if seen is None else self._against(asked, before, seen, now)
        if seen is None or cause is not None or _decision(0.0, 0.0) is None:
            _LOGGER.debug("VT closes the valve %s: %s", asked.valve, cause)
            self._note_not_held(asked, before, cause)
            return None
        position = valve_entity(self.hass, asked.valve).position
        stood_at = max(position or 0.0, 0.0 if before is None else before.value)
        note = HoldNote(asked.room_id, asked.valve, asked.value, stood_at, asked.closing_entity)
        told_s = announced_s(self._run, now, seen.before_stop_s)
        record = _Kept(
            note, dt_util.utcnow().timestamp(), hold=Hold(note, now, now + told_s - CLOSE_S)
        )
        # From here on the valve counts as held for the next question.
        self._notes[asked.valve] = record
        self._used = True
        try:
            stored = await self._async_stored(record)
        except asyncio.CancelledError:  # nobody takes the answer: the plugin closes the valve
            if self._notes.get(asked.valve) is record and record.hold is not None:
                self._end(record, Cause.VT_CLOSED, self._clock())
            raise
        overtaken = lane.turn != turn
        if self._notes.get(asked.valve) is not record:  # VT opened the valve meanwhile
            return _decision(asked.value, 0.0) if overtaken else None
        if record.hold is None:  # it ended meanwhile: the plugin is closing it already
            return None
        if not stored:
            if overtaken:  # a newer question was told "held": the plugin closes it itself
                self._end(record, Cause.VT_CLOSED, self._clock())
            else:
                del self._notes[asked.valve]
                self._save_soon()
                self._note_not_held(asked, before, Cause.NOT_STORED)
            return None
        record.begun = True
        self._not_held.pop(asked.valve, None)
        self._tell(record, None)
        return _decision(asked.value, told_s)

    def _note_not_held(self, asked: _Asked, before: _Told | None, cause: Cause | None) -> None:
        """W68: why VT closes the valve itself, kept to be told while the option is on. VT closing
        once more what is closed already, by VT or by the plugin after a hold, says nothing new."""
        if cause is None or not self._wanted or (before is not None and not before.opens):
            return
        at = dt_util.utcnow().timestamp()
        self._not_held[asked.valve] = NotHeld(asked.room_id, asked.valve, cause, at)

    @property
    def _wanted(self) -> bool:
        """Whether the user has the option on, whatever it can do here."""
        control = self.coordinator.control
        return control is not None and control.options.loop.control.hold_last_valves is True

    async def async_after_valve_command(self, thermostat: Any, command: Any) -> None:
        """What VT tells after a valve was written. Never raises."""
        try:
            asked = None if self._stopped else self._read(thermostat, command)
            if asked is None:
                return
            lane = self._lane(asked.valve)
            if asked.cause == _RECALIBRATION:
                # VT moves the valve through its whole stroke and closes it itself.
                self._note_told(asked)
                self._late.pop(asked.valve, None)
                self._drop(asked.valve, Cause.VT_CLOSED)
            elif asked.value in lane.asked:
                # The report of a question, which told it already; a newer one may have come since.
                lane.asked.remove(asked.value)
            elif asked.opens:  # the plugin was not asked: another one before it took the question
                self._opened(asked)
                if lane.slow or lane.lock.locked():
                    self._watch(asked)
            elif getattr(command, "written_by_plugin", False) is not True:
                self._note_told(asked)
        except Exception:  # never into VT
            self._failed("noting a valve VT wrote")

    def thermostat_gone(self, entity_id: str) -> None:
        """VT reloads or removes the room: its valves are closed now, and what VT said of them no
        longer holds."""
        now = self._clock()
        self._rooms_since.pop(entity_id, None)
        for valve in [valve for valve, told in self._told.items() if told.room_id == entity_id]:
            del self._told[valve]
            self._lane(valve).asked.clear()
        for valve in [valve for valve, late in self._late.items() if late.room_id == entity_id]:
            del self._late[valve]
        for valve in [v for v, kept in self._not_held.items() if kept.room_id == entity_id]:
            del self._not_held[valve]
        for record in self._notes.values():
            if record.hold is not None and record.note.room_id == entity_id:
                self._end(record, Cause.ROOM_GONE, now)
        if not self._stopping:
            self._work_off(now)

    def _lane(self, valve: str) -> _Lane:
        return self._lanes.setdefault(valve, _Lane())

    def _note_told(self, asked: _Asked) -> None:
        greatest = valve_entity(self.hass, asked.valve).greatest
        scale = OPEN_PCT if greatest is None or greatest <= 0.0 else greatest
        percent = asked.value / scale * OPEN_PCT
        self._told[asked.valve] = _Told(asked.room_id, asked.value, percent, asked.opens)

    def _opened(self, asked: _Asked) -> None:
        """VT opens the valve: its note goes, before anything else."""
        self._drop(asked.valve, Cause.VT_OPENED)
        self._late.pop(asked.valve, None)
        self._note_told(asked)

    # --- the judging ----------------------------------------------------------------------

    def _house(self, seen: HouseSeen) -> HoldHouse:
        return replace(seen.house, calling=self._calling(), run=self._run)

    def _calling(self) -> frozenset[str]:
        """The rooms that call now; one not known may call. One whose valves VT has told closed
        does not, though its thermostat may still read "heating" for a moment."""
        held = self.held_rooms
        calling: set[str] = set()
        for zone in self.coordinator.link.zones():
            if zone.zone_id in held:
                continue
            known = zone.started and zone.heating_enabled is not None
            if not known or (zone_calls(zone) and not self._told_shut(zone.zone_id)):
                calling.add(zone.zone_id)
        return frozenset(calling)

    def _told_shut(self, room_id: str) -> bool:
        told = self._told_room(room_id)
        if told is None or not told.valves:
            return False
        last = [self._told.get(valve) for valve, _closing in told.valves]
        return all(one is not None and not one.opens for one in last)

    def _room(self, room_id: str, told: HoldTold, seen: HouseSeen, now: float) -> HoldRoom:
        trail = follow_setpoint(self._setpoints.get(room_id, ()), told.target, now)
        self._setpoints[room_id] = trail
        return HoldRoom(
            room_id,
            fits=room_id in seen.fitting,
            heats=told.heats,
            window_open=told.window_open,
            shed=told.shed,
            temperature=told.temperature,
            highest=highest_setpoint(trail, now),
        )

    def _rooms_held(self) -> frozenset[str]:
        return frozenset(r.note.room_id for r in self._notes.values() if r.hold is not None)

    def _told_pct(self) -> dict[str, float]:
        """What VT last wrote, percent, but for the valves held: those stand where they stood."""
        held = {valve for valve, record in self._notes.items() if record.hold is not None}
        return {valve: told.percent for valve, told in self._told.items() if valve not in held}

    def _guard_now(self, seen: HouseSeen, now: float) -> float:
        return seen.guard_now + (now - self._seen_at)

    def _others_pct(self, valve: str, seen: HouseSeen, now: float) -> float:
        """How far the other valves stay open, those held counted; NaN where control cannot tell."""
        control = self.coordinator.control
        if control is None:
            return math.nan
        return open_sum(
            control.hold_rooms(),
            self._guard_now(seen, now),
            # Behind a mixing valve closed as idle no water passes: no way for the pump now.
            heating=True,
            relays_on=seen.relays_on,
            opening_s=seen.opening_s,
            without={valve},
            told=self._told_pct(),
        )

    def _against(
        self, asked: _Asked, before: _Told | None, seen: HouseSeen, now: float
    ) -> Cause | None:
        """R33, R34: why this closing is not put off; everything read now."""
        told = asked.told
        if told is None or asked.valve not in dict(told.valves):
            return Cause.NOT_OFFERED
        if thermostats_naming(self.hass, asked.valve) - {asked.room_id}:
            return Cause.NOT_OFFERED  # another room may want it open, and VT would not say
        entity = valve_entity(self.hass, asked.valve)
        ask = ClosingAsked(
            asked.valve,
            asked.value,
            regulation=asked.cause == _REGULATION,
            shut_at=told.shut_at,
            least=entity.least,
            greatest=entity.greatest,
            step=entity.step,
            reading=entity.position,
            # The last VT told was an opening: after a closing it wrote itself the valve is on its
            # way, whatever it still reads.
            seen_open=before is not None and before.opens,
            closing=False,
        )
        return may_begin(
            ask,
            self._house(seen),
            self._room(asked.room_id, told, seen, now),
            self._rooms_held(),
            self._others_pct(asked.valve, seen, now),
            now,
        )

    def _why_ends(self, record: _Kept, hold: Hold, asked: _Asked, now: float) -> Cause | None:
        """Asked to close a valve that is held: why the hold ends with that, or ``None``."""
        seen, note = self._house_seen(now), record.note
        same = (note.room_id, note.closed, note.closing_entity) == (
            asked.room_id,
            asked.value,
            asked.closing_entity,
        )
        if asked.cause != _REGULATION or not same:
            return Cause.VT_CLOSED
        if seen is None:
            return Cause.NO_CONTROL
        if asked.told is None:
            return Cause.ROOM_GONE
        if now >= hold.until:
            return Cause.ANNOUNCED_OVER
        room = self._room(asked.room_id, asked.told, seen, now)
        return never(self._house(seen), room, self._rooms_held(), now)

    # --- its own clock --------------------------------------------------------------------

    def _step(self, now: float) -> None:
        """One look at everything: the water's run, the holds that end, the closings. Each part
        apart, so that one failing stops no other. Never raises."""
        for part, what in (
            (self._follow_house, "following the boiler"),
            (self._end_holds, "ending a hold"),
            (self._work_off, "closing the valves"),
            (self._look_late, "looking for a valve closed too late"),
        ):
            try:
                part(now)
            except Exception:
                self._failed(what)

    def _follow_house(self, now: float) -> None:
        if self.hass.state is not CoreState.running or self._since > now:
            self._since = now  # VT starts its thermostats only once Home Assistant has started
        seen = self._house_seen(now)
        if seen is None:
            self._run = WaterRun()
            return
        self._run = follow_run(self._run, seen.run, now)
        if not seen.house.on:
            return
        for room_id in seen.fitting:
            told = self._told_room(room_id)
            if told is not None:
                trail = self._setpoints.get(room_id, ())
                self._setpoints[room_id] = follow_setpoint(trail, told.target, now)

    def _end_holds(self, now: float) -> None:
        holds = [record.hold for record in self._notes.values() if record.hold is not None]
        if not holds:
            return
        every = tuple((hold.note.valve, Cause.NO_CONTROL) for hold in holds)
        try:
            causes = self._causes(holds, now)
        except Exception:  # what cannot be judged is not held
            self._failed("judging the valves held open")
            causes = every
        for valve, cause in every if causes is None else causes:
            self._end(self._notes[valve], cause, now)

    def _causes(self, holds: list[Hold], now: float) -> tuple[tuple[str, Cause], ...] | None:
        """R37: the holds that end now; ``None``: all, as control tells nothing."""
        seen, control = self._house_seen(now), self.coordinator.control
        if seen is None or control is None:
            return None
        rooms: dict[str, HoldRoom] = {}
        for room_id in self._rooms_held():
            told = self._told_room(room_id)
            if told is not None:
                rooms[room_id] = self._room(room_id, told, seen, now)
        return ended(
            holds,
            self._house(seen),
            rooms,
            control.hold_rooms(),
            now,
            relays_on=seen.relays_on,
            opening_s=seen.opening_s,
            told=self._told_pct(),
            guard_now=self._guard_now(seen, now),
        )

    def _end(self, record: _Kept, cause: Cause, now: float) -> None:
        """The hold is over: from now on the valve is being closed."""
        record.hold = None
        record.closing = Closing(record.note, cause)
        self._tell(record, cause)

    def _work_off(self, now: float) -> None:
        """R38: every closing, and every note of an earlier run; one failing stops no other."""
        for valve, record in list(self._notes.items()):
            if record.hold is None and not self._lane(valve).lock.locked():
                try:
                    self._work_on(record, now)
                except Exception:
                    self._failed("closing a valve")

    def _work_on(self, record: _Kept, now: float) -> None:
        note = record.note
        if self._regulated(note) is False:
            self._leave(record)
            return
        entity = valve_entity(self.hass, note.valve)
        record.name = entity.name or record.name
        if entity.known or self.hass.state is not CoreState.running:
            record.gone_at = None
        else:
            record.gone_at = now if record.gone_at is None else record.gone_at
            if now - record.gone_at >= GONE_S:
                self._leave(record)
                return
        reads = _reads(self.hass, note)
        if record.closing is None:
            wanted = self._wanted_shut(note, now) if reads is ValveReads.OTHER else False
            if wanted is None:
                return
            if wanted:
                record.closing = Closing(note)
        closing = record.closing
        shut = reads is ValveReads.CLOSED and closing is not None and read_back_due(closing, now)
        if shut:
            self._lane(note.valve).slow = False  # what was given up has arrived
        if closing is None or shut or reads is ValveReads.WIDER or self._opened_unheard(note):
            self._drop(note.valve, Cause.VT_CLOSED)
            return
        if stuck(closing, now) and not record.told_left and now - self._seen_at > SILENT_S:
            # R39's alarm is control's, and none runs that would tell it.
            record.told_left = True
            tell_left(self.hass, note, record.name)
        if write_due(closing, now):
            task = self._task(self._async_write(record))
            if not task.done():
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)

    def _leave(self, record: _Kept) -> None:
        """The plugin can close this valve no more: VT does not regulate it there any longer, or
        Home Assistant has it no more. The note goes, and the user is told."""
        tell_left(self.hass, record.note, record.name)
        del self._notes[record.note.valve]
        self._save_soon()

    def _regulated(self, note: HoldNote) -> bool | None:
        """Whether VT still regulates the noted valve through the noted room; ``None``: not known
        now."""
        try:
            return regulates_valve(self.hass, note.room_id, note.valve)
        except Exception:
            self._failed("reading whether VT regulates a valve")
            return None

    def _naming(self, valve: str) -> set[str]:
        """The thermostats that drive this valve now; none where that cannot be read."""
        try:
            return thermostats_naming(self.hass, valve)
        except Exception:
            self._failed("reading which rooms name a valve")
            return set()

    def _wanted_shut(self, note: HoldNote, now: float) -> bool | None:
        """A note of an earlier run: whether VT still wants the valve shut. What VT last asked to
        write there settles it; without that, the share it applied."""
        room_id, told = self._told_of(note)
        if told is None or not told.started:
            self._rooms_since.pop(room_id, None)
            waited = now - self._since
        else:
            waited = now - max(self._since, self._rooms_since.setdefault(room_id, now))
        if told is None:
            return wanted_shut(None, (), waited)
        if note.valve in dict(told.last_asked):
            return not self._opened_unheard(note)
        return wanted_shut(told.share, told.thresholds, waited, told.cycle_s)

    def _told_of(self, note: HoldNote) -> tuple[str, HoldTold | None]:
        """The noted valve's room as VT has it now: one renamed since names the valve."""
        naming = self._naming(note.valve)
        room_id = note.room_id if not naming or note.room_id in naming else min(naming)
        return room_id, self._told_room(room_id)

    def _opened_unheard(self, note: HoldNote) -> bool:
        """Whether the last VT asked to write there is an opening: asked while no writer was there
        to hear it, as the plugin was being set up. A room that cannot be read: none heard."""
        told = self._told_of(note)[1]
        last = None if told is None else dict(told.last_asked).get(note.valve)
        return told is not None and last is not None and last > told.shut_at

    def _look_late(self, now: float) -> None:
        """R38a: a valve VT opened while a writing of the plugin's took too long, read a minute
        later. Nothing is written: the alarm says that the room may stay cold."""
        for valve, late in list(self._late.items()):
            entity = valve_entity(self.hass, valve)
            if now < late.due or entity.position is None:
                continue
            slack = tolerance(entity.step, entity.greatest)
            late.shut = entity.position <= late.closed + slack
            self._lane(valve).slow = False  # read: an opening from now on needs no such look
            if not late.shut:
                del self._late[valve]

    def _drop(self, valve: str, cause: Cause) -> None:
        """The note goes, as the valve is shut or has been moved by another: nothing more is
        written there, and nothing is left to tell."""
        record = self._notes.pop(valve, None)
        _take_back_left(self.hass, valve)
        if record is None:
            return
        self._save_soon()
        if record.hold is not None:
            self._tell(record, cause)

    # --- the writing ----------------------------------------------------------------------

    def _due(self, record: _Kept) -> bool:
        """Whether this note still is the valve's, and being worked off."""
        return (
            not self._stopped
            and self._notes.get(record.note.valve) is record
            and self._regulated(record.note) is not False
            and not self._opened_unheard(record.note)
        )

    async def _async_write(self, record: _Kept) -> None:
        """R38: the noted value to the opening entity, then 100 minus it to the closing one; not to
        one that reads shut further than that already, so never wider (R35). The note is looked for
        before each."""
        valve = record.note.valve
        lane = self._lane(valve)
        async with lane.lock:
            if not self._due(record) or record.closing is None:
                return
            # Every attempt counts, one that is refused too: else the alarm never comes.
            record.closing = written(record.closing, self._clock())
            note = record.note
            stands = valve_entity(self.hass, valve).position
            if stands is None or stands >= note.closed:
                await self._async_set(record, lane, valve, note.closed)
            if note.closing_entity is None or not self._due(record):
                return
            shut = valve_entity(self.hass, note.closing_entity).position
            if shut is None or shut <= OPEN_PCT - note.closed:
                await self._async_set(record, lane, note.closing_entity, OPEN_PCT - note.closed)

    async def _async_set(self, record: _Kept, lane: _Lane, entity_id: str, value: float) -> None:
        """One writing, ``WRITE_S`` at most; a failure is logged once for each note, and the
        closing is written again by its clock."""
        domain = split_entity_id(entity_id)[0]
        try:
            async with asyncio.timeout(WRITE_S):
                await self.hass.services.async_call(
                    domain, "set_value", {"entity_id": entity_id, "value": value}, blocking=True
                )
        except Exception as err:
            lane.slow = lane.slow or isinstance(err, TimeoutError)
            if not record.complained:
                record.complained = True
                _LOGGER.warning(
                    "The valve %s could not be closed; it is tried again: %s", entity_id, repr(err)
                )
        else:
            if entity_id == record.note.valve:
                lane.slow = False  # taken in time, after any given up before

    # --- what is shown --------------------------------------------------------------------

    @property
    def held_rooms(self) -> frozenset[str]:
        """The rooms with a valve held, or being closed and in time: none calls (R40). Not one in
        which VT has another valve open, nor one whose thermostat regulates the noted valve no
        more: such a room takes heat."""
        now = self._clock()
        taking = {told.room_id for told in self._told.values() if told.opens}
        return frozenset(
            record.note.room_id
            for record in self._notes.values()
            if (record.hold is not None or _closes(record, now))
            and record.note.room_id not in taking
            and self._regulated(record.note) is not False
        )

    @property
    def held_valves(self) -> frozenset[str]:
        """The valves with any note: one of an earlier run too, and one that did not close in time.
        Where they stand is not VT's, so the limit's sum counts none (``Opening.held``)."""
        return frozenset(self._notes)

    @property
    def shown(self) -> HeldShown:
        now = self._clock()
        return HeldShown(
            tuple(_shown(self._notes[valve], now) for valve in sorted(self._notes)),
            tuple(sorted((late.room_id, valve) for valve, late in self._late.items() if late.shut)),
        )

    @property
    def not_held(self) -> tuple[NotHeld, ...]:
        """W68: for each valve VT closed itself while the option is on, why the plugin did not keep
        it open, the last time; none while the option is off."""
        return tuple(self._not_held[v] for v in sorted(self._not_held)) if self._wanted else ()

    def _tell(self, record: _Kept, cause: Cause | None) -> None:
        """The hold's start (no cause), or its end, to the journal; no end of one VT was never
        told of."""
        note, begun = record.note, cause is None
        if self._noted is None or not record.begun:
            return
        record.begun = begun
        at = dt_util.utcnow().timestamp()
        try:
            self._noted(HoldEvent(note.room_id, note.valve, begun, cause, at))
        except Exception:  # the journal's matter: the valve goes on
            self._failed("journaling a valve held open")

    def _failed(self, what: str) -> None:
        """An unexpected error, called where it is caught, with its trace: the first of each place
        as an error, as these come again at every step."""
        count_failed(self.hass, HELD_VALVES_PLACE)  # W68
        log = _LOGGER.debug if what in self._failures else _LOGGER.error
        self._failures.add(what)
        log("The valves held open: an error while %s", what, exc_info=True)


def _closes(record: _Kept, now: float) -> bool:
    """Whether the valve is being closed, and still in time (R39)."""
    return record.closing is not None and not stuck(record.closing, now)


def _shown(record: _Kept, now: float) -> HeldValve:
    note, closing = record.note, record.closing
    if record.hold is not None:
        return HeldValve(note.room_id, note.valve, "held", record.since)
    if closing is None:
        return HeldValve(note.room_id, note.valve, "left", record.since)
    return HeldValve(
        note.room_id, note.valve, "closing", record.since, closing.cause, stuck(closing, now)
    )


def _is_valve(entity_id: object) -> bool:
    return (
        isinstance(entity_id, str)
        and valid_entity_id(entity_id)
        and split_entity_id(entity_id)[0] in _VALVE_DOMAINS
    )
