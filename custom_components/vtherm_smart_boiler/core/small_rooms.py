"""Rooms too small to heat alone: whose mark counts at this step (W66).

The limit of open valves (``core.valve_guard``) counts an open relay in full, so one bathroom on a
relay may start the boiler alone. The user may mark such rooms: a marked one counts for the limit
only together with others (S1, in ``core.valve_guard``). Here is judged, at every control step,
which marks count (``docs/en/development/plans/plan-w66-small-rooms.md``, S3 and S4):

- No mark counts where no unmarked room is left to wait for, or where the limit's lock has its
  cause in the rest of the house: an open relay of a marked room then still lets the house heat.
- With the option "Ignore the mark near freezing", the mark of a room near freezing does not count:
  below 7 °C, until it is 9 °C, and after an hour with no reading that tells. Without the option a
  mark always holds. Frost protection stays VT's either way: nothing heats unless VT calls.

A mark only ever holds heat back, and what is judged here only takes marks away: the limit then
counts as with no mark. A room outside the boiler on purpose is never marked. Kept in memory only.

Pure: no Home Assistant import.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from .alarms import UNKNOWN_HOLD_S
from .limits import PLAUSIBLE_ROOM
from .readings import ZoneState
from .valve_guard import GuardConfig, GuardRoom, locks_heating, option_works, unread_devices

# °C; VT's frost preset stands at 7 °C by default: a lower limit would hold its call back.
SMALL_FROST_BELOW = 7.0
SMALL_FROST_RELEASE = 9.0
# Equal is equal, as in ``core.valve_guard``: 44.6 °F is 7 °C.
_EPSILON = 1e-9


@dataclass(frozen=True, slots=True)
class FrostWatch:
    """Whether a marked room is near freezing (S4): ``near``, ``None`` while nothing is known; and
    from when the hour with no reading that tells runs (``unread_since``; ``None``: it does not)."""

    near: bool | None = None
    unread_since: float | None = None


def _finite(value: object) -> float | None:
    """``value`` as a finite number; ``None`` for anything else (a flag, NaN, ±inf, text)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:  # an integer too large for a float
        return None
    return number if math.isfinite(number) else None


def _temperature(zone: ZoneState, now: float, max_age_s: float | None) -> float | None:
    """The room's temperature where it is fresh and can be a room's."""
    number = _finite(zone.temperature)
    low, high = PLAUSIBLE_ROOM
    if number is None or not low <= number <= high or not zone.is_fresh(now, max_age_s):
        return None
    return number


def _follow_frost(
    before: FrostWatch, zone: ZoneState | None, now: float, max_age_s: float | None
) -> FrostWatch:
    """S4 for one room. A reading below ``SMALL_FROST_BELOW`` is believed from a thermometer not
    trusted too; only a trusted one says that the room is not near freezing. Where nothing says
    either, what was known stays, for an hour at most: then the room is taken as near."""
    temperature = None if zone is None else _temperature(zone, now, max_age_s)
    if zone is not None and temperature is not None:
        if temperature < SMALL_FROST_BELOW - _EPSILON:
            return FrostWatch(near=True)
        if temperature < SMALL_FROST_RELEASE - _EPSILON and before.near is not False:
            return FrostWatch(near=True)
        if not zone.room_sensor_lost:
            return FrostWatch(near=False)
    if before.near:
        return FrostWatch(near=True)
    # A moment later than now — the wall clock set back — counts from now.
    since = now if before.unread_since is None else min(before.unread_since, now)
    if now - since >= UNKNOWN_HOLD_S - _EPSILON:
        return FrostWatch(near=True)
    return FrostWatch(before.near, since)


def _no_mark_counts(
    rooms: Sequence[GuardRoom],
    marked: Collection[str],
    unread_ways: Sequence[str],
    settled: bool,
) -> bool:
    """S3: no unmarked room is left to wait for — none that VT has started names a device and tells
    its opening (one disabled in VT never asks again), nor, until things have ``settled`` after a
    start, is there one VT may start yet —, or the lock's own cause stands in the rest of the house.
    By the user's list: a marked room near freezing is no other room to wait for."""
    others = [room for room in rooms if not room.outside and room.room_id not in marked]
    if not any((room.tells and room.openings) if room.started else not settled for room in others):
        return True
    lost = unread_devices(rooms)
    return bool(unread_ways) or any(locks_heating(room, lost) for room in others)


def follow_small_rooms(
    previous: Mapping[str, FrostWatch],
    option: GuardConfig | None,
    rooms: Sequence[GuardRoom],
    zones: Sequence[ZoneState],
    now: float,
    *,
    unread_ways: Sequence[str],
    max_age_s: float | None,
    settled: bool,
) -> tuple[tuple[GuardRoom, ...], dict[str, FrostWatch]]:
    """The rooms with ``GuardRoom.small`` set where their mark counts at this step, and the watch of
    each marked room, for the next step (empty while a room near freezing may not heat alone).

    ``previous``: the watches of the step before; ``option``: the limit, with the marked rooms; the
    ``rooms`` and their ``zones`` as they read now, by ``max_age_s``; the circuits whose way cannot
    be read (``unread_ways``); and whether ``READ_ALL_S`` has passed since the guard's first step
    (``settled``): until then an unmarked room VT has not started is one to wait for. The limit off
    or unusable, or no room marked: the rooms as given, and no watch. The same ``now`` twice
    gives the same answer. Never raises."""
    if option is None or not option_works(option) or not option.small_rooms:
        return tuple(rooms), {}
    marked = frozenset(option.small_rooms) - {room.room_id for room in rooms if room.outside}
    watches: dict[str, FrostWatch] = {}
    if option.small_frost_alone:
        by_id = {zone.zone_id: zone for zone in zones}
        for room_id in sorted(marked):
            before = previous.get(room_id, FrostWatch())
            watches[room_id] = _follow_frost(before, by_id.get(room_id), now, max_age_s)
    counting = marked - {room_id for room_id, watch in watches.items() if watch.near}
    if _no_mark_counts(rooms, marked, unread_ways, settled):
        counting = frozenset()
    return tuple(replace(room, small=room.room_id in counting) for room in rooms), watches
