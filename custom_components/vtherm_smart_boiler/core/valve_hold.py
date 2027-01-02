"""Valves held open until the boiler's pump stops, and then closed by the plugin (W9).

After a burn the boiler's pump runs on for some minutes. Where the rooms' last valves shut just
then, it pumps against shut valves. So the plugin puts off a closing VT asks for, and does it
itself a little later. Off unless the user switches it on. This module only judges; the hook, the
store and the writings are the caller's. The rules, by
``docs/en/development/plans/plan-w61-enough-flow.md`` (the owner's yes of 2027-01-01):

1. The water's run (``follow_run``, ``run_over``): a burn for the rooms and the pump after it. It
   begins once the burner is seen burning while the plugin heats for the rooms and no hot water
   runs. The flame tells; not known, the boiler's own relay; not known either, the pump.
2. The run is over (R37) once the plugin has stopped heating for the rooms and the pump has read
   off for ``PUMP_OFF_S``; where the pump is not known, ``OVERRUN_UNKNOWN_S`` after the later of
   that stop and the burner going out. A pump or a burner that read on within ``PUMP_OFF_S`` and
   is not known now still counts as on. Hot water ends the run at once, and ``AFTER_HEATING_S``
   after that stop it is over whatever reads on. While the plugin heats it is not over: the
   boiler may rest on its own thermostat, its pump running.
3. A closing is put off (``may_begin``; R33) only in such a run, the pump not off, and only where
   VT's regulation asks for it, for a valve that VT was seen to open, that reads open and whose
   last closing is done. What stays open without it, the valves already held counted, must be too
   little: nothing without the guard, less than Y with it.
4. Never begun, and ended at once (``never``; R32, R34): a room or a house that does not fit, or
   does not want the heat; the boiler heating others; nothing known of the boiler.
5. The end (``ended``; R37), whichever comes first: rule 4; the time VT was told is over;
   ``AFTER_HEATING_S`` since the plugin stopped heating for the rooms; the run is over; the other
   valves are open enough. The holds are judged one after the other, the oldest first, so of two
   only as many end as the rest allows; one that ends for a reason of its own counts for none.
6. No hold lasts for ever, whatever is read: its end is set as it begins (``announced_s``; R36),
   and a time that cannot be used is one that has passed.
7. The closing (R38): written at once, again at ``CLOSE_AGAIN_S`` after the first writing and then
   every ``CLOSE_EVERY_S`` (``write_due``), until the valve reads closed a minute after a writing
   or reads wider than it stood (``judge``). Not closed for ``STUCK_S``: the alarm (R39).
8. After a crash (``wanted_shut``) the share VT tells says whether it still wants the valve shut.
9. The boiler does not burn for held valves alone (``only_held``; R40). That ends with rule 7's
   alarm: a valve that did not close in time counts as held no longer, though it is written on.

The valve is never opened, nor written wider: nothing here gives a number to write but the noted
closing (R35). VT opening the valve ends the hold and the closing alike: the caller drops both.

Every time is in seconds of one running clock; a kept time later than now counts as now.

Pure: no Home Assistant import. Nothing here raises on a value that cannot be used.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from .valve_guard import (
    _EPSILON,
    MINUTE,
    OPEN_PCT,
    WAIT_MAX_MIN,
    GuardRoom,
    _finite,
    open_sum,
)

# The plugin's own numbers, provisional (K4); the trials (the plan's fact 39) ran with them.
WARM_K = 1.0  # R34: a room this much above its highest setpoint is still held
SETPOINT_KEPT_S = 1800.0  # R34: the highest setpoint of the last 30 minutes
PUMP_OFF_S = 60.0  # R37: the pump read off this long has stopped
# R37, no believed pump signal: the overrun most makers set from the factory (fact 33).
OVERRUN_UNKNOWN_S = 300.0
# R37: the longest hold after heating. The longest overrun found is about 15 minutes (fact 33).
AFTER_HEATING_S = 1200.0
CLOSE_S = 120.0  # R36: the time VT is told beyond the hold's end, for the closing
TOLERANCE_PCT = 2.0  # R38: a valve reads closed this near to its closed value
READ_BACK_S = 60.0  # R38: a writing is read back after this long
# R38: written again this long after the first writing, and then every ``CLOSE_EVERY_S`` from it.
CLOSE_AGAIN_S = (60.0, 120.0, 300.0, 600.0)
CLOSE_EVERY_S = 1800.0
STUCK_S = 600.0  # R39: not closed this long after the first writing
SHARE_WAIT_S = 300.0  # after a crash: no share told for this long, VT wants the valve shut
# VT tells the share at each cycle's start: a cycle and this much without one says it is not told.
CYCLE_MARGIN_S = 60.0
CYCLE_MAX_S = 14400.0  # a longer cycle counts as this, so that the wait ends
_BEFORE_STOP_MAX_S = WAIT_MAX_MIN * MINUTE  # the longest wait the settings allow
# An entity's greatest beyond this is none of a valve: its tolerance would make all read closed.
_GREATEST_MAX = 10000.0


class Cause(StrEnum):
    """Why a closing is not put off, or why a hold ends."""

    # Neither begun nor gone on with (R32, R34), tested in this order.
    NOT_OFFERED = "not_offered"  # the option off, VT older than 14, a bypass, or not such a room
    NO_CONTROL = "no_control"  # control off, handed back, latched or blocked
    FAULT = "fault"
    STOPPED = "stopped"  # VT's "Stopped"
    HOT_WATER = "hot_water"
    CUTOFF = "cutoff"
    BOILER_UNKNOWN = "boiler_unknown"  # none of pump, flame and relay known
    ROOM_OFF = "room_off"  # not in mode heat
    WINDOW = "window"
    SHED = "shed"
    NOT_TRUSTED = "not_trusted"  # its temperature, or no setpoint known
    TOO_WARM = "too_warm"
    OTHERS_HEATED = "others_heated"  # the boiler heats others
    OTHERS_OPEN = "others_open"  # the other valves are open enough: both, after the above
    # Only not begun.
    NOT_REGULATION = "not_regulation"  # VT closes it for another cause
    NOT_CLOSING = "not_closing"
    STILL_CLOSING = "still_closing"  # the plugin still works off an older closing of it
    FIRST_WRITING = "first_writing"  # VT was not seen to open it since the last start
    NO_READING = "no_reading"
    OUT_OF_RANGE = "out_of_range"  # the closed value is none the entity takes
    NEARLY_SHUT = "nearly_shut"
    NO_RUN = "no_run"  # no burn for the rooms, or its water no longer moves
    NOT_STORED = "not_stored"  # the note the next start closes the valve by could not be written
    # Only the end.
    PUMP_STOPPED = "pump_stopped"
    TIME_UP = "time_up"  # ``AFTER_HEATING_S`` after heating
    ANNOUNCED_OVER = "announced_over"  # the time VT was told
    # Given by the caller; this module gives only ``ROOM_GONE``, for a room it is not told.
    VT_OPENED = "vt_opened"
    VT_CLOSED = "vt_closed"
    ROOM_GONE = "room_gone"
    UNLOADED = "unloaded"


def _told(value: object) -> bool | None:
    """A signal as it reads; ``None`` for anything but a flag."""
    return value if isinstance(value, bool) else None


def _kept(moment: object, now: float) -> float:
    """A kept moment: now where there is none or it cannot be used, or where it is later."""
    number = _finite(moment)
    return now if number is None else min(number, now)


def _passed(since: object, now: object, length: float) -> bool:
    """Whether ``length`` has passed since a moment. One that cannot be used: yes (rule 6)."""
    start, end = _finite(since), _finite(now)
    return start is None or end is None or end - start >= length - _EPSILON


# --- the water's run: a burn for the rooms and the pump after it


@dataclass(frozen=True, slots=True)
class RunSeen:
    """One step's inputs. ``heating``: the plugin asks the boiler for heat for the rooms, not only
    for a circuit that passes the guard. ``None``: not known — the flame, the pump (also while its
    signal is not believed) and the boiler's own relay, on the relay path only."""

    heating: bool
    flame: bool | None = None
    pump: bool | None = None
    relay: bool | None = None
    hot_water: bool = False


@dataclass(frozen=True, slots=True)
class WaterRun:
    """The run after a step (rules 1 and 2). ``known``: any of flame, pump and relay known;
    ``burned``: a burn for the rooms was seen and its water still moves; ``stopped_at``: since when
    the plugin no longer heats for the rooms, ``None`` while it does or if it never did;
    ``out_at``: since when the burner is out, kept while nothing tells, ``None`` once it reads on;
    ``pump_off_since``: since when the pump reads off. ``burner_on_at`` and ``pump_on_at``: when
    the burner (the flame, else the relay) and the pump last read on; ``None`` once that is longer
    ago than ``PUMP_OFF_S``."""

    known: bool = False
    heating: bool = False
    burned: bool = False
    stopped_at: float | None = None
    out_at: float | None = None
    pump_off_since: float | None = None
    burner_on_at: float | None = None
    pump_on_at: float | None = None


def _last_on(previous: float | None, reads: bool | None, now: float) -> float | None:
    """When a signal last read on, for ``PUMP_OFF_S``: a step or two not known end no run."""
    if reads:
        return now
    if previous is None or now - previous > PUMP_OFF_S + _EPSILON:
        return None
    return _kept(previous, now)


def follow_run(previous: WaterRun, seen: RunSeen, now: float) -> WaterRun:
    """The run after this step. Never raises."""
    flame, pump, relay = _told(seen.flame), _told(seen.pump), _told(seen.relay)
    burner = relay if flame is None else flame
    stopped_at: float | None = None
    if not seen.heating:
        if previous.heating:
            stopped_at = now
        elif previous.stopped_at is not None:
            stopped_at = _kept(previous.stopped_at, now)
    burning = burner is True or (burner is None and pump is True)
    burned = not seen.hot_water and (previous.burned or (seen.heating and burning))
    out_at: float | None = None
    if burner is False or (burner is None and previous.out_at is not None):
        out_at = _kept(previous.out_at, now)
    run = WaterRun(
        known=burner is not None or pump is not None,
        heating=seen.heating,
        burned=burned,
        stopped_at=stopped_at,
        out_at=out_at,
        pump_off_since=_kept(previous.pump_off_since, now) if pump is False else None,
        burner_on_at=_last_on(previous.burner_on_at, burner, now),
        pump_on_at=_last_on(previous.pump_on_at, pump, now),
    )
    return replace(run, burned=False) if run_over(run, now) or _time_up(run, now) else run


def run_over(run: WaterRun, now: float) -> bool:
    """Rule 2: whether the water of the last burn for the rooms stands again, or there was none."""
    if not run.burned:
        return True
    if run.heating:
        return False
    if run.pump_off_since is not None:
        return _passed(run.pump_off_since, now, PUMP_OFF_S)
    if run.pump_on_at is not None or (run.burner_on_at is not None and run.out_at is None):
        return False
    burner_out = run.out_at is None or _passed(run.out_at, now, OVERRUN_UNKNOWN_S)
    return burner_out and _passed(run.stopped_at, now, OVERRUN_UNKNOWN_S)


def _time_up(run: WaterRun, now: float) -> bool:
    """R37: ``AFTER_HEATING_S`` since the plugin stopped heating for the rooms; also where no stop
    is known, so that a stuck pump or flame gives no hold without an end."""
    return not run.heating and _passed(run.stopped_at, now, AFTER_HEATING_S)


# --- the rooms' setpoints


def follow_setpoint(
    trail: tuple[tuple[float, float], ...], setpoint: object, now: float
) -> tuple[tuple[float, float], ...]:
    """A room's setpoints of the last ``SETPOINT_KEPT_S``, each with the moment it was last seen in
    force (R34). One that is no finite number adds none."""
    current = _finite(setpoint)
    kept = [
        (value, min(seen, now))
        for value, seen in trail
        if value != current and not _older(seen, now)
    ]
    return tuple(kept) if current is None else (*kept, (current, now))


def _older(seen: object, now: float) -> bool:
    """Whether a setpoint last seen then counts no more."""
    moment = _finite(seen)
    return moment is None or now - moment > SETPOINT_KEPT_S + _EPSILON


def highest_setpoint(trail: tuple[tuple[float, float], ...], now: float) -> float | None:
    """The highest setpoint of the last ``SETPOINT_KEPT_S``; ``None`` where none is known."""
    values = (_finite(value) for value, seen in trail if not _older(seen, now))
    return max((value for value in values if value is not None), default=None)


# --- may it begin, is it over


@dataclass(frozen=True, slots=True)
class HoldRoom:
    """A room as a hold sees it. ``fits`` (R32): VT regulates its valve, and it hangs straight on
    the boiler or behind a fixed valve. ``heats``: in mode heat, not "auto", cooling, asleep or
    off. ``temperature``: ``None`` also where it is not trusted. ``highest``: the highest setpoint
    of its last 30 minutes (``highest_setpoint``)."""

    room_id: str
    fits: bool = False
    heats: bool = False
    window_open: bool = False
    shed: bool = False
    temperature: float | None = None
    highest: float | None = None


@dataclass(frozen=True, slots=True)
class HoldHouse:
    """The house as a hold sees it. ``on``: the option on, VT 14 or newer, no bypass ticked.
    ``guard_stop``: Y while the guard is on and usable, else ``None``. ``calling``: the rooms that
    call. ``others_ask``: without the guard a circuit of other automation asks; with it a circuit
    passes the guard (R8)."""

    on: bool = False
    controls: bool = False
    fault: bool = False
    stopped: bool = False
    hot_water: bool = False
    cutoff: bool = False
    guard_stop: float | None = None
    calling: frozenset[str] = frozenset()
    others_ask: bool = False
    run: WaterRun = WaterRun()


@dataclass(frozen=True, slots=True)
class ClosingAsked:
    """VT's question to write a valve: what it would write, in the entity's units; whether its
    cause is "regulation"; VT's closed position (100 - ``max_closing_degree``); the entity's own
    least, greatest and step (``None``: not told); what it reads now (``None``: cannot be read).
    ``seen_open``: the plugin has seen VT open it since VT's and the plugin's last start.
    ``closing``: the plugin still has an older closing of it to work off."""

    valve: str
    value: float
    regulation: bool
    shut_at: float = 0.0
    least: float | None = None
    greatest: float | None = None
    step: float | None = None
    reading: float | None = None
    seen_open: bool = False
    closing: bool = False


def never(house: HoldHouse, room: HoldRoom, held: Collection[str], now: float) -> Cause | None:
    """Rule 4 (R32, R34): why no valve of this room is held now, or ``None``. ``held``: the rooms
    with a valve held; they are no "others" the boiler heats. Never raises."""
    temperature, highest = _finite(room.temperature), _finite(room.highest)
    against = (
        (not house.on or not room.fits, Cause.NOT_OFFERED),
        (not house.controls, Cause.NO_CONTROL),
        (house.fault, Cause.FAULT),
        (house.stopped, Cause.STOPPED),
        (house.hot_water, Cause.HOT_WATER),
        (house.cutoff, Cause.CUTOFF),
        (not house.run.known, Cause.BOILER_UNKNOWN),
        (not room.heats, Cause.ROOM_OFF),
        (room.window_open, Cause.WINDOW),
        (room.shed, Cause.SHED),
    )
    for applies, cause in against:
        if applies:
            return cause
    if temperature is None or highest is None:
        return Cause.NOT_TRUSTED
    if temperature > highest + WARM_K + _EPSILON:
        return Cause.TOO_WARM
    others_call = _finite(house.guard_stop) is None and any(
        room_id != room.room_id and room_id not in held for room_id in house.calling
    )
    return Cause.OTHERS_HEATED if house.others_ask or others_call else None


def _others_open(others_pct: object, guard_stop: object) -> bool:
    """Rule 3: whether what stays open without this valve is enough. Not known: yes, so nothing is
    held for it."""
    points, stop = _finite(others_pct), _finite(guard_stop)
    if points is None:
        return True
    return points > _EPSILON if stop is None else points >= stop - _EPSILON


def _position(value: object, greatest: object) -> float | None:
    """An opening as an entity reads it; ``None`` for no number and for one it cannot have."""
    number, top = _finite(value), _finite(greatest)
    if number is None or number < 0.0 or (top is not None and number > top + _EPSILON):
        return None
    return number


def tolerance(step: object, greatest: object) -> float:
    """R38: how far from the noted value still counts as it, in the entity's units: the larger of
    its step and ``TOLERANCE_PCT`` of its greatest (100 where that is not told or unusable). A
    step above the greatest is no step."""
    own, top = _finite(step), _finite(greatest)
    if top is None or not 0.0 < top <= _GREATEST_MAX:
        top = OPEN_PCT
    if own is None or own > top:
        own = 0.0
    return max(own, top * TOLERANCE_PCT / 100.0)


def may_begin(
    ask: ClosingAsked,
    house: HoldHouse,
    room: HoldRoom,
    held: Collection[str],
    others_pct: float,
    now: float,
) -> Cause | None:
    """Rule 3 (R33): why VT closes this valve now, or ``None``: the plugin holds it open and closes
    it later. ``others_pct``: ``open_sum`` without this valve, those held counted. Never raises."""
    cause = never(house, room, held, now)
    if cause is not None:
        return cause
    if not ask.regulation:
        return Cause.NOT_REGULATION
    value = _finite(ask.value)
    if value is None or value > (_finite(ask.shut_at) or 0.0) + _EPSILON:
        return Cause.NOT_CLOSING
    if ask.closing:
        return Cause.STILL_CLOSING
    if not ask.seen_open:
        return Cause.FIRST_WRITING
    reading = _position(ask.reading, ask.greatest)
    if reading is None:
        return Cause.NO_READING
    # Below 0 the note could not be kept (``notes_from``), whatever the entity says it takes.
    least, greatest = max(_finite(ask.least) or 0.0, 0.0), _finite(ask.greatest)
    if value < least - _EPSILON or (greatest is not None and value > greatest + _EPSILON):
        return Cause.OUT_OF_RANGE
    if reading <= value + tolerance(ask.step, ask.greatest) + _EPSILON:
        return Cause.NEARLY_SHUT
    run = house.run
    if run.pump_off_since is not None or run_over(run, now) or _time_up(run, now):
        return Cause.NO_RUN
    return Cause.OTHERS_OPEN if _others_open(others_pct, house.guard_stop) else None


@dataclass(frozen=True, slots=True)
class HoldNote:
    """What is stored before the plugin answers VT (R36): the room, the valve, the value to write,
    the opening it stood at — or the last one VT sent where that is wider — and its closing
    entity, where it has one, which gets 100 minus the value."""

    room_id: str
    valve: str
    closed: float
    stood_at: float
    closing_entity: str | None = None


def note_to_dict(note: HoldNote) -> dict[str, Any]:
    """A note as it is stored."""
    return {
        "room_id": note.room_id,
        "valve": note.valve,
        "closed": note.closed,
        "stood_at": note.stood_at,
        "closing_entity": note.closing_entity,
    }


def _entity_id(value: object) -> str | None:
    """An entity's id: a text with one dot, something on both its sides; else ``None``."""
    if not isinstance(value, str):
        return None
    parts = value.split(".")
    return value if len(parts) == 2 and all(part.strip() for part in parts) else None


def _note_from(raw: object) -> HoldNote | None:
    if not isinstance(raw, Mapping):
        return None
    room_id, valve = _entity_id(raw.get("room_id")), _entity_id(raw.get("valve"))
    closed, stood_at = _finite(raw.get("closed")), _finite(raw.get("stood_at"))
    if room_id is None or valve is None or closed is None or stood_at is None:
        return None
    if not 0.0 <= closed < stood_at:
        return None
    told = raw.get("closing_entity")
    closing_entity = _entity_id(told)
    # The valve named as its own closing entity would be opened by the closing.
    if (told is not None and closing_entity is None) or closing_entity == valve:
        return None
    return HoldNote(room_id, valve, closed, stood_at, closing_entity)


def notes_from(raw: object) -> tuple[HoldNote, ...]:
    """The stored notes that can be used; of two for one valve the last. Never raises."""
    if not isinstance(raw, list | tuple):
        return ()
    found = (_note_from(item) for item in raw)
    return tuple({note.valve: note for note in found if note is not None}.values())


@dataclass(frozen=True, slots=True)
class Hold:
    """A valve held open: its note, since when, and when it is over at the latest (R37):
    ``held_at`` and the announced time less ``CLOSE_S``."""

    note: HoldNote
    held_at: float
    until: float


def announced_s(run: WaterRun, now: float, before_stop_s: float) -> float:
    """R36: how long VT is told to leave the valve alone, seconds: as long as the hold may last,
    and ``CLOSE_S`` to close. While the plugin heats: ``before_stop_s`` — how long it may still
    heat with the valves shut: W with the guard, else the hold of VT's "off" — and
    ``AFTER_HEATING_S``; once it has stopped, what is left of that. A ``before_stop_s`` that
    cannot be used is 0, one longer than the settings allow the longest they allow."""
    if run.heating:
        before = min(max(_finite(before_stop_s) or 0.0, 0.0), _BEFORE_STOP_MAX_S)
        return before + AFTER_HEATING_S + CLOSE_S
    if _time_up(run, now):
        return CLOSE_S
    return AFTER_HEATING_S - (now - _kept(run.stopped_at, now)) + CLOSE_S


def _ends_by_itself(
    hold: Hold, house: HoldHouse, room: HoldRoom | None, held: Collection[str], now: float
) -> Cause | None:
    """Rule 5: why this hold ends, whatever the other valves do."""
    if room is None:
        return Cause.ROOM_GONE
    cause = never(house, room, held, now)
    if cause is not None:
        return cause
    until = _finite(hold.until)
    if until is None or not now < until - _EPSILON:
        return Cause.ANNOUNCED_OVER
    if _time_up(house.run, now):
        return Cause.TIME_UP
    return Cause.PUMP_STOPPED if run_over(house.run, now) else None


def ended(
    holds: Sequence[Hold],
    house: HoldHouse,
    rooms: Mapping[str, HoldRoom],
    guard_rooms: Sequence[GuardRoom],
    now: float,
    *,
    guard_now: float,
    relays_on: Iterable[tuple[str, float]] | None = None,
    opening_s: float = 0.0,
    told: Mapping[str, float] | None = None,
) -> tuple[tuple[str, Cause], ...]:
    """Rule 5: the valves whose hold ends now, each with the cause, the oldest hold first.
    ``guard_rooms``, ``relays_on``, ``opening_s`` and ``told`` as in ``open_sum``; ``guard_now``:
    now by the guard's clock, which times the relays: by another every relay would count 0. Never
    raises."""
    oldest_first = sorted(holds, key=lambda hold: (_finite(hold.held_at) or 0.0, hold.note.valve))
    held = frozenset(hold.note.room_id for hold in holds)
    causes: dict[str, Cause] = {}
    for hold in oldest_first:
        cause = _ends_by_itself(hold, house, rooms.get(hold.note.room_id), held, now)
        if cause is not None:
            causes[hold.note.valve] = cause
    # VT was told "closed" for the valves held: they count as they stand.
    valves = frozenset(hold.note.valve for hold in holds)
    others_told = {valve: pct for valve, pct in (told or {}).items() if valve not in valves}
    relays = None if relays_on is None else tuple(relays_on)
    for hold in oldest_first:
        valve = hold.note.valve
        if valve in causes:
            continue
        others_pct = open_sum(
            guard_rooms,
            guard_now,
            # Behind a mixing valve closed as no room claims its water, no water passes: the
            # guard's count for a start (rule 10 there) is no way for the pump now.
            heating=True,
            relays_on=relays,
            opening_s=opening_s,
            without={valve, *causes},
            told=others_told,
        )
        if _others_open(others_pct, house.guard_stop):
            causes[valve] = Cause.OTHERS_OPEN
    order = dict.fromkeys(hold.note.valve for hold in oldest_first)
    return tuple((valve, causes[valve]) for valve in order if valve in causes)


# --- the closing


@dataclass(frozen=True, slots=True)
class Closing:
    """A closing the plugin works off: its note, why the hold ended (``None``: found after a
    start), and the writings made: the first, the last, how many."""

    note: HoldNote
    cause: Cause | None = None
    first_at: float | None = None
    last_at: float | None = None
    writes: int = 0


class ValveReads(StrEnum):
    """What a valve says to a closing (R38). Only the first two end the note."""

    CLOSED = "closed"
    WIDER = "wider"  # than it stood: somebody opened it
    OTHER = "other"  # anything else, unreadable too


def judge(
    note: HoldNote,
    opening: object,
    closing: object = None,
    *,
    step: object = None,
    greatest: object = None,
) -> ValveReads:
    """R38: how a valve reads against its note. ``closing``: its closing entity's reading, which
    must agree where the note has one and it reads a number. Never raises."""
    position = _position(opening, greatest)
    if position is None:
        return ValveReads.OTHER
    slack = tolerance(step, greatest) + _EPSILON
    if position > note.stood_at + slack:
        return ValveReads.WIDER
    shut = _finite(closing) if note.closing_entity is not None else None
    agrees = shut is None or shut >= OPEN_PCT - note.closed - slack
    return ValveReads.CLOSED if position <= note.closed + slack and agrees else ValveReads.OTHER


def _last_moment(elapsed: float) -> float:
    """The last moment for a writing that has passed, counted from the first one (rule 7)."""
    reached = elapsed + _EPSILON
    if reached >= CLOSE_EVERY_S:
        return reached // CLOSE_EVERY_S * CLOSE_EVERY_S
    return max((moment for moment in CLOSE_AGAIN_S if reached >= moment), default=0.0)


def write_due(closing: Closing, now: float) -> bool:
    """R38: whether the closing is to be written now: at once the first time, then one writing for
    each moment passed since the last one, after a gap one, not several."""
    first = _finite(closing.first_at)
    if first is None:
        return True
    first = min(first, now)
    last = first if closing.last_at is None else _kept(closing.last_at, now)
    return _last_moment(now - first) > last - first + _EPSILON


def written(closing: Closing, now: float) -> Closing:
    """The closing after a writing."""
    return replace(
        closing, first_at=_kept(closing.first_at, now), last_at=now, writes=closing.writes + 1
    )


def read_back_due(closing: Closing, now: float) -> bool:
    """R38: whether ``READ_BACK_S`` have passed since the last writing: only then a valve that
    reads closed ends the note."""
    return closing.last_at is not None and _passed(closing.last_at, now, READ_BACK_S)


def stuck(closing: Closing, now: float) -> bool:
    """R39: whether the valve has not closed for ``STUCK_S`` since the first writing."""
    return closing.first_at is not None and _passed(closing.first_at, now, STUCK_S)


def wanted_shut(
    share: object, thresholds: Iterable[object], waited_s: float, cycle_s: object = None
) -> bool | None:
    """Rule 8, a note found after a crash: whether VT still wants the valve shut, by the share
    (0 to 1) it told since the start: the one VT applied, already rounded to whole percent, never
    the one it asked for. ``True``: 0, or under the larger of the room's
    ``thresholds`` (percent; one that cannot be used is 0); ``False``: VT has opened it, the note
    goes. None told: ``None``, wait; ``True`` once ``waited_s`` is ``SHARE_WAIT_S``, or the room's
    cycle (``cycle_s``) and ``CYCLE_MARGIN_S`` where that is longer, as VT tells the share at each
    cycle's start."""
    told = _finite(share)
    if told is None:
        cycle = min(_finite(cycle_s) or 0.0, CYCLE_MAX_S)
        return _passed(0.0, waited_s, max(SHARE_WAIT_S, cycle + CYCLE_MARGIN_S)) or None
    threshold = max((_finite(value) or 0.0 for value in thresholds), default=0.0)
    return told <= _EPSILON or told * 100.0 < threshold - _EPSILON


def only_held(calling: Collection[str], held: Collection[str]) -> bool:
    """R40: whether a valve is held and no room calls but held ones; none calling counts too."""
    return bool(held) and all(room_id in held for room_id in calling)
