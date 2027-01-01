"""Rooms near freezing: whose cold may lift the limits on heating (W67).

The limit of open valves (``core.valve_guard``) and the mark "too small to heat alone"
(``core.small_rooms``) may keep the boiler from heating. Each room has a switch, "Ignore the limits
below 7 °C", on at first: a room near freezing that asks for heat then lifts both, by the rules of
``docs/en/development/plans/plan-w67-limits-near-freezing.md`` (F1 and F2). Nothing here starts
heating: Versatile Thermostat or Zone Boiler Demand must still call.

- A room is near freezing from a reading below ``FROST_BELOW`` on, until one of ``FROST_RELEASE``
  or more.
- Only a real reading says either: fresh, one a room can have, and trusted, or measured by VT less
  than an hour ago, so that a restart or a short safety mode does not hide a cold room.
- With no real reading what was known stays, for an hour at most since the last one; then the room
  is not near freezing. So a thermometer that is gone never takes the limits away for long. One
  that hangs and still shows a value is believed for as long as VT believes it.

Followed for every room, those that keep the limits too, and kept in memory only. A kept time later
than now — the wall clock set back — counts as now; a measurement VT dates later than now tells
nothing, or a dead thermometer would count as read until that time. Pure: no Home Assistant import.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .alarms import UNKNOWN_HOLD_S
from .limits import PLAUSIBLE_ROOM
from .readings import ZoneState
from .valve_guard import GuardConfig, GuardRoom, option_works

# °C (the owner, 2027-01-01). VT's frost preset stands at 7 °C by default; 2 °C between the two, so
# that the limits do not come and go with the thermometer's last digit.
FROST_BELOW = 7.0
FROST_RELEASE = 9.0
# Equal is equal, as in ``core.valve_guard``: 44.6 °F is 7 °C.
_EPSILON = 1e-9


@dataclass(frozen=True, slots=True)
class FrostWatch:
    """Whether a room is near freezing, and when its last real reading was (``None``: none yet)."""

    near: bool = False
    read_at: float | None = None


def _finite(value: object) -> float | None:
    """``value`` as a finite number; ``None`` for anything else (a flag, NaN, ±inf, text)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:  # an integer too large for a float
        return None
    return number if math.isfinite(number) else None


def _within_hour(moment: float | None, now: float) -> bool:
    return moment is not None and now - min(moment, now) < UNKNOWN_HOLD_S - _EPSILON


def _real_reading(
    zone: ZoneState, now: float, max_age_s: float | None
) -> tuple[float, float] | None:
    """The room's temperature and the moment it counts from, where the reading is real (the
    module's rules): now where it is trusted, else VT's own measurement of it, so that the hour
    without a reading runs from that one."""
    temperature = _finite(zone.temperature)
    low, high = PLAUSIBLE_ROOM
    if temperature is None or not low <= temperature <= high or not zone.is_fresh(now, max_age_s):
        return None
    if not zone.room_sensor_lost:
        return temperature, now
    measured = _finite(zone.temperature_at)
    if measured is None or measured > now or not _within_hour(measured, now):
        return None
    return temperature, measured


def _follow(
    before: FrostWatch, zone: ZoneState | None, now: float, max_age_s: float | None
) -> FrostWatch:
    """One room's watch after this step."""
    last = _finite(before.read_at)
    last = None if last is None else min(last, now)
    near = before.near and _within_hour(last, now)
    found = None if zone is None else _real_reading(zone, now, max_age_s)
    if found is None:
        return FrostWatch(near, last)
    temperature, read_at = found
    if temperature < FROST_BELOW - _EPSILON:
        near = True
    elif temperature >= FROST_RELEASE - _EPSILON:
        near = False
    return FrostWatch(near, read_at if last is None else max(read_at, last))


def follow_near_freezing(
    previous: Mapping[str, FrostWatch],
    option: GuardConfig | None,
    zones: Sequence[ZoneState],
    now: float,
    *,
    max_age_s: float | None,
) -> dict[str, FrostWatch]:
    """The watch of each room after this step, from the ones of the step before (``previous``) and
    the rooms as they read now (``zones``, by ``max_age_s``). Nothing with the limit (``option``)
    off or unusable. A room no longer among the zones keeps its watch until its hour is over. The
    same ``now`` twice gives the same answer. Never raises."""
    if option is None or not option_works(option):
        return {}
    by_id = {zone.zone_id: zone for zone in zones}
    watches: dict[str, FrostWatch] = {}
    for room_id in sorted(by_id.keys() | previous.keys()):
        watch = _follow(
            previous.get(room_id, FrostWatch()), by_id.get(room_id), now, max_age_s=max_age_s
        )
        if room_id in by_id or _within_hour(watch.read_at, now):
            watches[room_id] = watch
    return watches


def told_near(watches: Mapping[str, FrostWatch], now: float) -> dict[str, bool | None]:
    """Each room of ``watches`` as it is told: near freezing or not by a real reading less than an
    hour ago; ``None``, not known, without one: the limits then count, but the room may be cold."""
    return {
        room_id: watch.near if _within_hour(watch.read_at, now) else None
        for room_id, watch in watches.items()
    }


def lifting_rooms(
    watches: Mapping[str, FrostWatch], option: GuardConfig | None, rooms: Sequence[GuardRoom]
) -> tuple[str, ...]:
    """The rooms that may lift the limits now, sorted, each once: near freezing, asking for heat,
    not outside the boiler on purpose, and not on the list of those that keep the limits
    (``GuardConfig.frost_kept``). Whether their own way is open is ``core.valve_guard``'s to judge.
    None with the limit off or unusable. Never raises."""
    if option is None or not option_works(option):
        return ()
    near = {room_id for room_id, watch in watches.items() if watch.near}
    near.difference_update(option.frost_kept)
    return tuple(
        sorted({r.room_id for r in rooms if r.asks and not r.outside and r.room_id in near})
    )
