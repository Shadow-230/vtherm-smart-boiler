"""What is told about the guard of open valves: the lock's alarm and two warnings (W61, R11).

Pure bookkeeping over the guard's state (``core.valve_guard``), one step at a time, with every
time passed in and nothing kept but what the caller keeps between steps. Nothing here raises on
odd input: ``None``, NaN, a time set back, an empty list, a room named twice.

1. The lock's alarm (``follow_lock``): on once the lock has stood for ``LOCK_TOLD_S`` without a
   break, and not before ``READ_ALL_S`` after the guard's first step. Once on it does not clear
   because the lock went away for a few minutes. It ends when everything it names could be read,
   with no lock, for ``LOCK_TOLD_S`` without a break; or when the lock has been away for
   ``LOCK_GONE_S`` without a break; or with the guard off. So a head or a relay that comes and
   goes with each ten-minute cycle gives one alarm and one end, a new battery ends it in two
   minutes, and a plain thermostat, which never tells an opening, ends it only by the ten
   minutes. It names what the lock was: the rooms that ask, their devices that cannot be read,
   the circuits whose way cannot be read.
2. A lost opening (``follow_lost``, ``lost_openings``): a valve or relay that cannot be read for
   ``OPENING_LOST_S`` in a row, whether or not its room asks; a device that VT stops naming, or
   that reads again, is forgotten at once.
3. A long hold (``follow_long_hold``, ``long_held``): a room that asked and stayed short of its
   setpoint for an hour while nothing heated for it; for a room too small to heat alone (W66),
   whose wait is what its mark means, for ``LONG_HOLD_SMALL_S``.

A time later than now — the wall clock set back — counts from now: no wait grows longer than
set, and none ends early. Nothing of this is stored.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from .valve_guard import READ_ALL_S, GuardRoom, GuardState, GuardStatus

# The plugin's own numbers, provisional (K4; the plan's R11).
LOCK_TOLD_S = 120.0  # the lock has stood this long before it is told
LOCK_GONE_S = 600.0  # the lock has been away this long before the alarm ends
OPENING_LOST_S = 600.0  # a valve or relay not readable this long is a warning
LONG_HOLD_S = 3600.0  # a room held this long is a warning
# W66: ... and one too small to heat alone this long: in the project's trials such a room waited at
# most 7.8 hours, so its usual wait is no warning.
LONG_HOLD_SMALL_S = 12 * 3600.0
LONG_HOLD_K = 1.0  # short of its setpoint by this much or more
# A room whose cycle is not known: a ten-minute one, the usual.
CYCLE_DEFAULT_S = 600.0


def _finite(value: object) -> float | None:
    """``value`` as a finite number; ``None`` for anything else (a flag, NaN, ±inf, text)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _kept(moment: float | None, now: float) -> float:
    """A kept moment: now where there is none or it cannot be used, or where it is later than
    now (the clock was set back)."""
    number = _finite(moment)
    return now if number is None else min(number, now)


# --- the lock's alarm -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LockCause:
    """What a lock is about: the rooms that ask and cannot be served, the devices among theirs
    that cannot be read, and the circuits whose "its way is open" cannot be read."""

    rooms: tuple[str, ...] = ()
    devices: tuple[str, ...] = ()
    circuits: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.rooms or self.devices or self.circuits)


@dataclass(frozen=True, slots=True)
class LockWatch:
    """The alarm's state: ``on``; since when the lock has stood without a break (while on, the
    lock that began the alarm), and since when it has been away while on; the cause last named;
    and, while on, since when everything it names could be read without a break."""

    on: bool = False
    locked_since: float | None = None
    gone_since: float | None = None
    cause: LockCause = field(default_factory=LockCause)
    read_since: float | None = None


def lock_cause(
    guard: GuardState, rooms: Sequence[GuardRoom], unread_ways: Sequence[str]
) -> LockCause:
    """The cause of the guard's lock now; empty where it does not lock. The rooms are the asking
    rooms the guard named (``lock_rooms``), the devices those of their openings that cannot be
    read, the circuits those in ``unread_ways``."""
    if guard.status is not GuardStatus.LOCKED:
        return LockCause()
    lock_rooms = frozenset(guard.lock_rooms)
    lost = frozenset(guard.not_known)
    devices = {
        opening.device_id
        for room in rooms
        if room.room_id in lock_rooms
        for opening in room.openings
        if opening.device_id in lost
    }
    return LockCause(
        rooms=tuple(sorted(lock_rooms)),
        devices=tuple(sorted(devices)),
        circuits=tuple(sorted(set(unread_ways))),
    )


def _union(*groups: Sequence[str]) -> tuple[str, ...]:
    return tuple(sorted({name for group in groups for name in group}))


def _room_read(room: GuardRoom, guard: GuardState) -> bool:
    """A room can be read: it tells an opening, names at least one device, and none of them is
    one the guard cannot read."""
    return (
        room.tells
        and bool(room.openings)
        and all(opening.device_id not in guard.not_known for opening in room.openings)
    )


def _read(
    cause: LockCause, guard: GuardState, rooms: Sequence[GuardRoom], unread_ways: Sequence[str]
) -> bool:
    """Everything ``cause`` names can be read now, with no lock. No rooms at all (VT is
    reloading) is never read; a named room that is no longer among them counts as read."""
    if guard.status is GuardStatus.LOCKED or not rooms:
        return False
    named = frozenset(cause.rooms)
    return all(_room_read(room, guard) for room in rooms if room.room_id in named) and all(
        circuit not in unread_ways for circuit in cause.circuits
    )


def _still_unread(
    cause: LockCause, guard: GuardState, rooms: Sequence[GuardRoom], unread_ways: Sequence[str]
) -> LockCause:
    """What ``cause`` names and cannot be read yet: a room (still among ``rooms``) that cannot
    tell, a device the guard cannot read, a circuit whose way cannot be read."""
    by_id: dict[str, list[GuardRoom]] = {}
    for room in rooms:
        by_id.setdefault(room.room_id, []).append(room)
    return LockCause(
        tuple(
            name
            for name in cause.rooms
            if not all(_room_read(room, guard) for room in by_id.get(name, ()))
        ),
        tuple(device for device in cause.devices if device in guard.not_known),
        tuple(circuit for circuit in cause.circuits if circuit in unread_ways),
    )


def follow_lock(
    previous: LockWatch,
    guard: GuardState,
    rooms: Sequence[GuardRoom],
    unread_ways: Sequence[str],
    now: float,
) -> LockWatch:
    """The lock's alarm after this step: from the ``previous`` state, the guard, its ``rooms`` and
    the circuits whose way cannot be read (``unread_ways``); the cause comes from ``lock_cause``.

    Not yet on: the lock must stand for ``LOCK_TOLD_S`` without a break, and not before
    ``READ_ALL_S`` after the guard's first step; a break starts the count again. On: it stays
    while the lock stands and through a break. It ends once everything it names could be read,
    with no lock, for ``LOCK_TOLD_S`` without a break (``read_since``), or once the lock has been
    away for ``LOCK_GONE_S`` without a break, or with the guard off. While the lock stands the
    cause is what was named that still cannot be read, with each new one. Never raises."""
    if _finite(now) is None:
        return previous
    if guard.status in (GuardStatus.OFF, GuardStatus.INVALID):
        return LockWatch()
    locked = guard.status is GuardStatus.LOCKED
    cause = lock_cause(guard, rooms, unread_ways)
    if not previous.on:
        if not locked:
            return LockWatch()
        locked_since = _kept(previous.locked_since, now)
        started = _kept(guard.started_at, now)
        if now - locked_since >= LOCK_TOLD_S and now - started >= READ_ALL_S:
            return LockWatch(True, locked_since, None, cause)
        return LockWatch(False, locked_since, None, LockCause())
    locked_since = _kept(previous.locked_since, now)
    if locked:
        unread = _still_unread(previous.cause, guard, rooms, unread_ways)
        return LockWatch(
            True,
            locked_since,
            None,
            LockCause(
                _union(unread.rooms, cause.rooms),
                _union(unread.devices, cause.devices),
                _union(unread.circuits, cause.circuits),
            ),
        )
    gone_since = _kept(previous.gone_since, now)
    if now - gone_since >= LOCK_GONE_S:
        return LockWatch()
    read_since: float | None = None
    if _read(previous.cause, guard, rooms, unread_ways):
        read_since = _kept(previous.read_since, now)
        if now - read_since >= LOCK_TOLD_S:
            return LockWatch()
    return LockWatch(True, locked_since, gone_since, previous.cause, read_since)


# --- a lost opening -------------------------------------------------------------------------


def follow_lost(
    previous: Mapping[str, float], not_known: Sequence[str], now: float
) -> dict[str, float]:
    """Each device that cannot be read now, and since when (without a break). One that reads
    again, or that VT no longer names, is gone at once, so a later loss counts anew; a time later
    than now counts from now. Never raises."""
    if _finite(now) is None:
        return dict(previous)
    return {device_id: _kept(previous.get(device_id), now) for device_id in sorted(set(not_known))}


def lost_openings(
    since: Mapping[str, float], now: float, told: Collection[str] = ()
) -> tuple[str, ...]:
    """The devices not read for ``OPENING_LOST_S`` or longer, but for those the lock's alarm
    already names (``told``): they need no second warning."""
    if _finite(now) is None:
        return ()
    return tuple(
        sorted(
            device_id
            for device_id, moment in since.items()
            if device_id not in told
            and (started := _finite(moment)) is not None
            and now - min(started, now) >= OPENING_LOST_S
        )
    )


# --- a long hold ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class WaitingRoom:
    """A room as the long hold sees it: whether it asks for heat, how far it is short of its
    setpoint (``short_k``, setpoint minus room; ``None``: not known), whether its temperature can
    be trusted, and the length of its cycle."""

    room_id: str
    asks: bool
    short_k: float | None
    trusted: bool
    cycle_s: float | None


@dataclass(frozen=True, slots=True)
class LongHold:
    """Per room: since when its hour runs (``since``), when it last asked (``asked_at``), and
    since when VT would not have called either (``would_at``: ``would_call`` False without a
    break; ``None`` otherwise)."""

    since: Mapping[str, float] = field(default_factory=dict)
    asked_at: Mapping[str, float] = field(default_factory=dict)
    would_at: float | None = None


def _merged(rooms: Sequence[WaitingRoom]) -> dict[str, WaitingRoom]:
    """One entry per room. A room named twice: it asks if any says so, its temperature is trusted
    only if all trust it, its shortfall is the larger one, its cycle the longer."""
    merged: dict[str, WaitingRoom] = {}
    for room in rooms:
        short, cycle = _finite(room.short_k), _finite(room.cycle_s)
        seen = merged.get(room.room_id)
        if seen is None:
            merged[room.room_id] = WaitingRoom(
                room.room_id, bool(room.asks), short, bool(room.trusted), cycle
            )
            continue
        merged[room.room_id] = WaitingRoom(
            room.room_id,
            bool(room.asks) or seen.asks,
            _larger(short, seen.short_k),
            bool(room.trusted) and seen.trusted,
            _larger(cycle, seen.cycle_s),
        )
    return merged


def _larger(first: float | None, second: float | None) -> float | None:
    known = [x for x in (first, second) if x is not None]
    return max(known) if known else None


def _cycle(cycle_s: float | None) -> float:
    number = _finite(cycle_s)
    return number if number is not None and number > 0.0 else CYCLE_DEFAULT_S


def follow_long_hold(
    previous: LongHold,
    rooms: Sequence[WaitingRoom],
    now: float,
    *,
    holds: bool,
    heating: bool,
    would_call: bool | None,
) -> LongHold:
    """The long hold after this step: per room, since when its hour has run.

    ``holds``: the guard holds, or the least pause after heating (W4) or VT's delay goes on after
    such a hold. ``heating``: the plugin commands heat for the rooms. A room's hour runs while it
    asks — a break no longer than its cycle is bridged — and is ``LONG_HOLD_K`` or more short, or
    its temperature is not trusted, and nothing heats. Heat, a room no longer short, no ask for
    longer than a cycle, or no hold: the hour is gone. ``would_call`` False (VT would not have
    called either) for longer than a room's cycle starts its hour anew; True or ``None`` does not.
    Never raises."""
    if _finite(now) is None:
        return previous
    would_at = _kept(previous.would_at, now) if would_call is False else None
    if not holds or heating:
        return LongHold({}, {}, would_at)
    by_id = _merged(rooms)
    since: dict[str, float] = {}
    asked_at: dict[str, float] = {}
    for room_id in sorted(set(by_id) | set(previous.since) | set(previous.asked_at)):
        room = by_id.get(room_id)
        cycle = _cycle(room.cycle_s if room is not None else None)
        if room is not None and room.asks:
            short = room.short_k
            held = not room.trusted or (short is not None and short >= LONG_HOLD_K - 1e-9)
            if not held:
                continue
            last = _finite(previous.asked_at.get(room_id))
            if room_id in previous.since and last is not None and now - min(last, now) <= cycle:
                begun = _kept(previous.since.get(room_id), now)
            else:
                begun = now  # no ask for longer than its cycle, or no last ask: anew
            if would_at is not None and now - would_at > cycle:
                begun = now
            since[room_id] = begun
            asked_at[room_id] = now
            continue
        # Not asking now: the hour is bridged for a break no longer than the room's cycle.
        last = _finite(previous.asked_at.get(room_id))
        if last is None or room_id not in previous.since:
            continue
        last = min(last, now)
        if now - last <= cycle:
            since[room_id] = _kept(previous.since.get(room_id), now)
            asked_at[room_id] = last
    return LongHold(since, asked_at, would_at)


def long_held(state: LongHold, now: float, small_rooms: Collection[str] = ()) -> tuple[str, ...]:
    """The rooms whose hour has run for ``LONG_HOLD_S`` or longer; those too small to heat alone
    (``small_rooms``, the rooms whose mark counts now; W66) for ``LONG_HOLD_SMALL_S``."""
    if _finite(now) is None:
        return ()
    return tuple(
        sorted(
            room_id
            for room_id, moment in state.since.items()
            if (started := _finite(moment)) is not None
            and now - min(started, now)
            >= (LONG_HOLD_SMALL_S if room_id in small_rooms else LONG_HOLD_S)
        )
    )
