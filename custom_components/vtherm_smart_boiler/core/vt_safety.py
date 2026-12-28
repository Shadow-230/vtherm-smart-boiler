"""W21, first part: a warning about the outdoor sensor before VT's safety mode.

VT puts a thermostat over switches or valves into safety mode once its room clock **or** its
outdoor clock is older than its safety delay (60 minutes by default) and its algorithm asks for at
least its safety minimum; it then heats the room at a fixed low share (10 % by default; at 0 it
switches the room off). The rooms usually share one outdoor sensor, so when that one goes silent
every room that wants much heat drops to the low share at once. One over climates is never put
into safety mode, a valve-regulated one included. VT sends ``start`` when it cuts a room; it
sends nothing for an outdoor clock that runs out while the room is cut already
(``plan-w21-vt-safety-warning.md``, facts 1 to 4).

The rule (W21-D1), per room, by its own outdoor clock. The room counts as one of:

1. **Cut.** VT's ``start`` came for it since the sensor's last value — or it is off with VT's
   safety reason — and its outdoor clock is past its delay; where the sensor still reads, past
   ``STILL_SHARE`` times its delay (a healthy hourly weather service must not warn night after
   night). Not while it is off for another reason than VT's safety.
2. **Early**, only where the sensor is gone (unavailable, unknown or missing): gone for
   ``EARLY_SHARE`` of the delay, its outdoor clock between that and the delay plus two of the
   room's cycles, and the room heats with a duty above 0 and at or above its safety minimum — VT
   will cut it at its next check.

VT's ``end`` is not used (at a rate of 0 it comes every other check), and the room's own
thermometer plays no part: an old outdoor clock is enough for VT by itself. A clock or a delay that
cannot be read leaves its room out. Information only: nothing here reaches control.

No Home Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace

# Provisional (W21-D4): no publication gives a share. Half of VT's default delay is 30 minutes,
# as ASHRAE Guideline 36 waits before an alarm; 1.5 times keeps an hourly weather service quiet.
EARLY_SHARE = 0.5
STILL_SHARE = 1.5
# VT's own minimum where a thermostat's settings give none (``DEFAULT_SAFETY_MIN_ON_PERCENT``).
DEFAULT_MINIMUM = 0.5


@dataclass(frozen=True, slots=True)
class SafetyRoom:
    """One room as the rule reads it, from its thermostat's settings and live values."""

    entity_id: str
    thermostat: int  # tells VT's thermostats apart: another number once VT hands over a new one
    judged: bool  # over switches or valves; never over climates (regulated by valve included)
    sensor: str | None  # the outdoor sensor VT names; ``None``: not named, or not a text
    sensor_gone: bool  # its state is unavailable, unknown or missing now
    outdoor_at: float | None  # VT's outdoor clock, epoch seconds; ``None``: cannot be read
    delay_s: float | None  # VT's safety delay; ``None``: not a finite number above 0: left out
    minimum: float  # VT's safety minimum; above 1 is kept (never met)
    cycle_s: float | None  # ``None`` counts as 0 in "the delay plus two cycles"
    duty: float | None  # the share VT last applied, 0 to 1
    heating: bool  # on, and not cooling
    off_by_safety: bool  # off with VT's reason ``hvac_off_safety_detection``


@dataclass(frozen=True, slots=True)
class CutMark:
    """VT's ``start`` as it came: for which thermostat, and the room's outdoor clock then."""

    thermostat: int
    outdoor_at: float


@dataclass(frozen=True, slots=True)
class SafetyWatch:
    """What the rule keeps between looks: VT's ``start`` by room, and since when a sensor has
    been gone by sensor."""

    cuts: Mapping[str, CutMark] = field(default_factory=dict)
    gone_since: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class OutdoorSilence:
    """The finding of one look."""

    judged: bool  # ``False``: no room's outdoor clock can be read: the alarm cannot be judged
    rooms: tuple[str, ...] = ()  # every room that counts, sorted
    held: tuple[str, ...] = ()  # those cut, sorted
    sensors: tuple[str, ...] = ()  # theirs, sorted
    since: float | None = None  # the oldest outdoor clock among the rooms that count


def _finite(value: object) -> float | None:
    """A finite number as a float; ``None`` for anything else — a truth value, a text, NaN."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _delay(value: object) -> float | None:
    number = _finite(value)
    return number if number is not None and number > 0 else None


def cut_started(watch: SafetyWatch, room: SafetyRoom) -> SafetyWatch:
    """VT's ``start`` for this room: its thermostat and outdoor clock kept. Without a readable
    outdoor clock nothing can be kept — the room's own off-by-safety state still tells."""
    at = _finite(room.outdoor_at)
    if at is None:
        return watch
    return replace(watch, cuts={**watch.cuts, room.entity_id: CutMark(room.thermostat, at)})


def _gone_since(kept: Mapping[str, float], rooms: list[SafetyRoom], now: float) -> dict[str, float]:
    """Since when each named sensor has been gone: the first look that saw it so, kept while it
    stays; forgotten once every room that names it reads it again. A moment later than now (the
    clock set back) begins again now."""
    gone: dict[str, bool] = {}
    for room in rooms:
        if room.sensor is not None:
            gone[room.sensor] = gone.get(room.sensor, False) or room.sensor_gone
    found: dict[str, float] = {}
    for sensor, is_gone in gone.items():
        if not is_gone:
            continue
        since = _finite(kept.get(sensor))
        found[sensor] = now if since is None or since > now else since
    return found


def _cut_valid(mark: CutMark | None, room: SafetyRoom, at: float | None) -> bool:
    """VT's ``start`` still holds for the room: for this thermostat, with the outdoor clock
    unmoved since — a new value forgets it."""
    return (
        mark is not None
        and at is not None
        and mark.thermostat == room.thermostat
        and (mark.outdoor_at == at)
    )


def follow(
    watch: SafetyWatch, rooms: Iterable[SafetyRoom], now: float
) -> tuple[SafetyWatch, OutdoorSilence]:
    """One look: the new watch and the finding — the rooms that count, those cut, their sensors
    and the oldest outdoor clock among them. An outdoor clock later than ``now`` (the clock set
    back) counts as now. A moment not finite judges nothing and keeps the watch."""
    listed = list(rooms)
    if not math.isfinite(now):
        return watch, OutdoorSilence(judged=False)
    gone = _gone_since(watch.gone_since, listed, now)
    cuts: dict[str, CutMark] = {}
    counting: list[str] = []
    held: list[str] = []
    sensors: set[str] = set()
    clocks: list[float] = []
    judged = False
    for room in listed:
        at = _finite(room.outdoor_at)
        mark = watch.cuts.get(room.entity_id)
        valid = _cut_valid(mark, room, at)
        # Kept while valid, or while the clock cannot be read now (a failed read is no new
        # value); a room no longer listed, one VT handed over anew, one with a new value: gone.
        if mark is not None and (valid or at is None):
            cuts[room.entity_id] = mark
        if at is None:
            continue
        judged = True
        delay = _delay(room.delay_s)
        if not room.judged or delay is None:
            continue
        age = max(0.0, now - at)
        cut = _is_cut(room, valid, age, delay)
        if not cut and not _is_early(room, age, delay, now, gone):
            continue
        counting.append(room.entity_id)
        if cut:
            held.append(room.entity_id)
        if room.sensor is not None:
            sensors.add(room.sensor)
        clocks.append(min(at, now))
    found = OutdoorSilence(
        judged=judged,
        rooms=tuple(sorted(counting)),
        held=tuple(sorted(held)),
        sensors=tuple(sorted(sensors)),
        since=min(clocks) if clocks else None,
    )
    return SafetyWatch(cuts=cuts, gone_since=gone), found


def _is_cut(room: SafetyRoom, valid: bool, age: float, delay: float) -> bool:
    """Rule 1: cut by VT, and the outdoor clock past its delay — past ``STILL_SHARE`` times it
    where the sensor still reads. A room off for another reason than VT's safety does not count;
    one off with VT's safety reason is cut, with ``start`` or without (the plugin's reload may
    have missed it)."""
    if not (valid or room.off_by_safety):
        return False
    if not (room.heating or room.off_by_safety):
        return False
    return age > (delay if room.sensor_gone else STILL_SHARE * delay)


def _is_early(
    room: SafetyRoom, age: float, delay: float, now: float, gone: Mapping[str, float]
) -> bool:
    """Rule 2: the sensor is gone for ``EARLY_SHARE`` of the delay, the outdoor clock too old to
    be fresh yet not so old that VT must have checked, and the room heats with a duty VT cuts —
    above 0 and at its minimum."""
    if not (room.sensor_gone and room.heating) or room.off_by_safety or room.sensor is None:
        return False
    since = gone.get(room.sensor)
    if since is None or now - since < EARLY_SHARE * delay:
        return False
    cycle = _finite(room.cycle_s)
    limit = delay + 2.0 * (cycle if cycle is not None and cycle > 0 else 0.0)
    if not EARLY_SHARE * delay <= age < limit:
        return False
    duty = _finite(room.duty)
    minimum = _finite(room.minimum)
    if minimum is None or minimum < 0:
        minimum = DEFAULT_MINIMUM
    return duty is not None and duty > 0 and duty >= minimum
