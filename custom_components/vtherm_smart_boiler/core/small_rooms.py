"""Rooms too small to heat alone: whose mark counts at this step (W66).

The limit of open valves (``core.valve_guard``) counts an open relay in full, so one bathroom on a
relay may start the boiler alone. The user may mark such rooms: a marked one counts for the limit
only together with others (S1, in ``core.valve_guard``). Here is judged, at every control step,
which marks count (``docs/en/development/plans/plan-w66-small-rooms.md``, S3): none where no
unmarked room is left to wait for, or where the limit's lock has its cause in the rest of the
house: an open relay of a marked room then still lets the house heat.

A mark only ever holds heat back, and what is judged here only takes marks away: the limit then
counts as with no mark. A room outside the boiler on purpose is never marked. Near freezing the
guard itself leaves every mark out (W67, ``core.near_freezing``).

Pure: no Home Assistant import.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import replace

from .valve_guard import GuardConfig, GuardRoom, locks_heating, option_works, unread_devices


def _no_mark_counts(
    rooms: Sequence[GuardRoom],
    marked: Collection[str],
    unread_ways: Sequence[str],
    settled: bool,
) -> bool:
    """S3: no unmarked room is left to wait for — none that VT has started names a device and tells
    its opening (one disabled in VT never asks again), nor, until things have ``settled`` after a
    start, is there one VT may start yet —, or the lock's own cause stands in the rest of the
    house."""
    others = [room for room in rooms if not room.outside and room.room_id not in marked]
    if not any((room.tells and room.openings) if room.started else not settled for room in others):
        return True
    lost = unread_devices(rooms)
    return bool(unread_ways) or any(locks_heating(room, lost) for room in others)


def follow_small_rooms(
    option: GuardConfig | None,
    rooms: Sequence[GuardRoom],
    *,
    unread_ways: Sequence[str],
    settled: bool,
) -> tuple[GuardRoom, ...]:
    """The rooms with ``GuardRoom.small`` set where their mark counts at this step.

    ``option``: the limit, with the marked rooms; the ``rooms`` as they read now; the circuits whose
    way cannot be read (``unread_ways``); and whether ``READ_ALL_S`` has passed since the guard's
    first step (``settled``): until then an unmarked room VT has not started is one to wait for.
    The limit off or unusable, or no room marked: the rooms as given. Never raises."""
    if option is None or not option_works(option) or not option.small_rooms:
        return tuple(rooms)
    marked = frozenset(option.small_rooms) - {room.room_id for room in rooms if room.outside}
    if _no_mark_counts(rooms, marked, unread_ways, settled):
        marked = frozenset()
    return tuple(replace(room, small=room.room_id in marked) for room in rooms)
