"""The zones that cannot call the boiler by themselves (I16.3, the owner's decision 7 of
2026-12-01). Information only: nothing here decides heating, which stays VT's (principle 12).

VT's rule, as VT 10.6.5 judges it (verified in its source, ``vendor/``):

- VT's central boiler calls when the count of active devices reaches the device threshold
  **or** the summed active power reaches the power threshold
  (``feature_central_boiler_manager.py`` 234); each comparison is ``>=`` (517, 538).
- A threshold of 0 is off: it never lets anything call (514, 523).
- Both thresholds are VT's own ``number`` entities; VT reads each with ``int()`` (491, 508), so a
  power threshold in kW loses its decimals; it is turned into watts by its unit — only kW is
  converted (``const.py`` 678-687). VT 13 keeps the power threshold's fraction (``float()``, VT
  13.0.0 ``feature_central_boiler_manager.py`` 531-534); the device threshold is still ``int()``.
- The count is each counted thermostat's devices that are active now (``sensor.py`` 921-934,
  ``base_thermostat.py`` 1213-1219): a switch while on, a valve open beyond its minimum, a
  climate while it heats. VT spreads a switch zone's devices over its cycle, each starting a
  ``cycle / n`` later (``cycle_scheduler.py``, ``cycle_tick_logic.py`` 15-25), so ``k`` of its
  ``n`` switches are on at once only above ``(k − 1) / n`` of demand. Valves and climates are not
  spread.
- The power is each counted thermostat's mean power over its cycle, skipped where none or 0
  (``sensor.py`` 1080-1096): its configured power times its duty (``on_percent``) where VT runs a
  proportional algorithm — over_switch, over_valve, over_climate regulated by valve —, else all
  of its configured power while its device is active (``feature_power_manager.py`` 389-403). The
  configured power is ``device_power`` in ``power_unit`` (``feature_power_manager.py`` 57-70).
- Once a threshold is reached VT waits its activation delay before it switches the helper on, and
  checks again at the end (255-256, 190): a zone can wait that long whatever its answer.

VT's duty cap (``max_on_percent``, in VT's YAML) can keep a zone below the share found here; it
is not in what VT hands over and is not seen.

So for each zone: "yes" (it calls the boiler whenever it heats), "from X %" of its demand (VT's
``>=``: the power threshold), "above X %" (strictly: spread switches against the device
threshold), "never" (it waits for other rooms) or "unknown", with which threshold decides; at the
same share "from" calls more readily than "above". A threshold not known is
not judged — the answer then rests on the other and says so (``partial``). And the wait: the time
the zone spends at full demand while VT's helper is off, over the last day and week, from the
history the monitor keeps, less VT's activation delay at the start of each wait (the owner,
2026-12-05). Time in which the plugin itself held heating back (W61, W33) tells nothing, as if the
helper were not known (``History.helper_told``): its "off" is the plugin's own word then, and a wait
after it begins anew. I22.17: the rooms a repair issue names — "never" on both thresholds, after a
long enough wait — until they can call (``rooms_cannot_call``). No Home Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from .history import History, ZoneSeries, combine
from .readings import ZONE_SATURATED
from .series import Series, duration_where, known_duration

DAY_S = 24 * 3600.0
WEEK_S = 7 * DAY_S
FULL_DEMAND = ZONE_SATURATED  # one meaning of "full demand" in the plugin: 95 % open or more
DEVICES = "devices"
POWER = "power"


class CallAnswer(StrEnum):
    """Whether a zone calls the boiler by itself."""

    YES = "yes"  # whenever it heats
    FROM = "from"  # from a share of its demand on, that share included (VT's ``>=``)
    ABOVE = "above"  # only above a share of its demand, not at it (spread switches)
    NEVER = "never"  # never: it waits for other rooms
    UNKNOWN = "unknown"  # the threshold or the zone's settings are not known


@dataclass(frozen=True, slots=True)
class VtThresholds:
    """VT's two thresholds as VT judges them: the device count, and the power in watts. 0 is
    off; ``None``: not known (not picked, or not readable now)."""

    devices: int | None = None
    power_w: float | None = None


@dataclass(frozen=True, slots=True)
class ZoneLoad:
    """What VT counts of one zone, from its thermostat's settings: how many devices it drives,
    its configured power in watts (``None`` or 0: none), whether VT spreads its devices over its
    cycle (switches), and whether its power follows its demand (``False``: all of it while
    active, a plain over_climate). ``known``: VT has handed its settings over. I16.4: its cycle
    and its minimal activation (the shortest "on" VT gives it), in seconds, where its settings
    give them — what the why of frequent starts tells of VT's set-up."""

    zone_id: str
    known: bool = False
    devices: int | None = None
    power_w: float | None = None
    staggered: bool = False
    follows_demand: bool = True
    cycle_s: float | None = None
    min_on_s: float | None = None


@dataclass(frozen=True, slots=True)
class ThresholdCall:
    """One threshold's answer for a zone: ``from_demand`` (0 to 1) with ``FROM`` and ``ABOVE``;
    ``off``: the threshold is 0."""

    answer: CallAnswer
    from_demand: float | None = None
    off: bool = False


@dataclass(frozen=True, slots=True)
class ZoneCall:
    """A zone's answer: the best its two thresholds give, the threshold that gives it
    (``decided_by``: ``"devices"`` or ``"power"``; ``None`` where none lets it call), and
    ``partial`` where one threshold is not known and the other does not let it call."""

    answer: CallAnswer
    from_demand: float | None = None
    decided_by: str | None = None
    partial: bool = False
    devices: ThresholdCall = field(default_factory=lambda: ThresholdCall(CallAnswer.UNKNOWN))
    power: ThresholdCall = field(default_factory=lambda: ThresholdCall(CallAnswer.UNKNOWN))


def by_devices(zone: ZoneLoad, threshold: int | None) -> ThresholdCall:
    """The device threshold for one zone: its devices on at once against it."""
    if threshold is None or not zone.known or zone.devices is None:
        return ThresholdCall(CallAnswer.UNKNOWN)
    if threshold <= 0:
        return ThresholdCall(CallAnswer.NEVER, off=True)
    if zone.devices < threshold:
        return ThresholdCall(CallAnswer.NEVER)
    if threshold == 1 or not zone.staggered:
        return ThresholdCall(CallAnswer.YES)
    # Spread switches: ``threshold`` of them are on at once only above this share of demand.
    return ThresholdCall(CallAnswer.ABOVE, (threshold - 1) / zone.devices)


def by_power(zone: ZoneLoad, threshold_w: float | None) -> ThresholdCall:
    """The power threshold for one zone: its power times its demand against it."""
    if threshold_w is None or not zone.known:
        return ThresholdCall(CallAnswer.UNKNOWN)
    if threshold_w <= 0:
        return ThresholdCall(CallAnswer.NEVER, off=True)
    power = zone.power_w
    if power is None or power <= 0 or power < threshold_w:
        return ThresholdCall(CallAnswer.NEVER)
    if not zone.follows_demand:
        return ThresholdCall(CallAnswer.YES)
    return ThresholdCall(CallAnswer.FROM, threshold_w / power)


_CALLING = (CallAnswer.YES, CallAnswer.FROM, CallAnswer.ABOVE)


def _rank(found: ThresholdCall) -> tuple[float, bool]:
    """Of the thresholds that let a zone call, lower calls more readily: yes (at any demand),
    then the lower share — "from" before "above" at the same share."""
    share = 0.0 if found.from_demand is None else found.from_demand
    return share, found.answer is CallAnswer.ABOVE


def zone_call(zone: ZoneLoad, thresholds: VtThresholds) -> ZoneCall:
    """A zone's answer from both thresholds: VT calls when either is reached."""
    devices = by_devices(zone, thresholds.devices)
    power = by_power(zone, thresholds.power_w)
    judged = {DEVICES: devices, POWER: power}
    calling = {name: found for name, found in judged.items() if found.answer in _CALLING}
    unknown = [name for name, found in judged.items() if found.answer is CallAnswer.UNKNOWN]
    if calling:
        name = min(calling, key=lambda key: _rank(calling[key]))
        best = calling[name]
        partial = bool(unknown) and best.answer is not CallAnswer.YES
        return ZoneCall(best.answer, best.from_demand, name, partial, devices, power)
    if len(unknown) == len(judged):
        return ZoneCall(CallAnswer.UNKNOWN, devices=devices, power=power)
    return ZoneCall(CallAnswer.NEVER, partial=bool(unknown), devices=devices, power=power)


@dataclass(frozen=True, slots=True)
class Wait:
    """Over a window: the time the zone's demand and VT's call were both known, the time of it
    at full demand, and of that the time VT did not call the boiler — seconds."""

    known_s: float
    full_s: float
    waiting_s: float

    @property
    def share(self) -> float | None:
        """The share of its full-demand time the zone waited; ``None`` without any."""
        return self.waiting_s / self.full_s if self.full_s > 0 else None


_NOT_FULL, _FULL_CALLED, _FULL_WAITING = 0, 1, 2


def _demand(valve: float | None, on_percent: float | None) -> float | None:
    """A zone's demand as ``ZoneState.demand`` reads it: its valve's opening, else its duty."""
    return valve if valve is not None else on_percent


def _moment(values: Sequence[Any]) -> int | None:
    valve, on_percent, call = values
    demand = _demand(valve, on_percent)
    if demand is None or call is None:
        return None
    if demand < FULL_DEMAND:
        return _NOT_FULL
    return _FULL_CALLED if call else _FULL_WAITING


def _waited_beyond(moments: Series[int], start: float, end: float, grace_s: float) -> float:
    """Seconds within ``[start, end)`` of waiting beyond the first ``grace_s`` of each unbroken
    wait. ``moments`` must reach back ``grace_s`` before ``start``, so a wait begun before the
    window keeps what it already waited. Anything else — called, below full demand, unknown —
    ends a wait: a gap in the data counts less, never more."""
    total = 0.0
    began: float | None = None
    for segment in moments.segments(start - grace_s, end):
        if segment.value == _FULL_WAITING:
            if began is None:
                began = segment.start
            continue
        if began is not None:
            total += max(0.0, min(segment.start, end) - max(began + grace_s, start))
            began = None
    if began is not None:
        total += max(0.0, end - max(began + grace_s, start))
    return total


def wait_at_full_demand(
    zone: ZoneSeries, called: Series[bool], start: float, end: float, grace_s: float = 0.0
) -> Wait | None:
    """How long the zone waited at full demand while VT's helper was off, within ``[start,
    end)``; ``None`` without VT's call (no helper: monitoring only), or with nothing known of
    both. A stretch with either unknown — the plugin not running, the helper unavailable —
    counts nothing. ``grace_s``: VT's activation delay — VT waits it before it switches its
    helper on, so the first ``grace_s`` of each wait is VT's own and is left out (the owner,
    2026-12-05)."""
    if not len(called) or not (len(zone.valve_open) or len(zone.on_percent)):
        return None
    grace_s = max(0.0, grace_s)
    moments = combine([zone.valve_open, zone.on_percent, called], start - grace_s, end, _moment)
    known = known_duration(moments, start, end)
    if known <= 0:
        return None
    full = duration_where(moments, start, end, lambda value: value != _NOT_FULL)
    return Wait(known, full, _waited_beyond(moments, start, end, grace_s))


@dataclass(frozen=True, slots=True)
class ZoneCallView:
    """One zone's answer with its wait over the last day and the last week."""

    zone_id: str
    call: ZoneCall
    day: Wait | None
    week: Wait | None


def zones_call(
    zones: Iterable[ZoneLoad],
    thresholds: VtThresholds,
    history: History,
    now: float,
    grace_s: float = 0.0,
) -> tuple[ZoneCallView, ...]:
    """Each zone's answer and wait, in the order given; ``grace_s``, VT's activation delay, left
    out of each wait. What the plugin itself held back is no wait (``History.helper_told``)."""
    called = history.helper_told()
    found: list[ZoneCallView] = []
    for zone in zones:
        series = history.zones.get(zone.zone_id)
        day = week = None
        if series is not None:
            day = wait_at_full_demand(series, called, now - DAY_S, now, grace_s)
            week = wait_at_full_demand(series, called, now - WEEK_S, now, grace_s)
        found.append(ZoneCallView(zone.zone_id, zone_call(zone, thresholds), day, week))
    return tuple(found)


# I22.17 (the owner, 2026-12-08): a repair issue names the rooms VT's central boiler can never call
# for on their own, once one has waited this long at full demand over the last week, VT's
# activation delay left out. Provisional (K4): the notice leads the user to lower a threshold in
# VT, and a lower threshold brings more starts (at 1 device, a valve held slightly open keeps the
# boiler running); so it rests on a pattern — more than one cold morning's wait — not on one event.
# The page shows every wait meanwhile.
CANNOT_CALL_WAIT_S = 3 * 3600.0


@dataclass(frozen=True, slots=True)
class CannotCallRoom:
    """A room the repair issue names: its wait at full demand over the last week while VT did not
    call the boiler (seconds), and its power in watts and its devices as VT counts them
    (``None``: not known)."""

    zone_id: str
    waiting_s: float
    power_w: float | None
    devices: int | None

    def to_state(self) -> dict[str, float | int | None]:
        """I24.1: what the advice store keeps of it, for its rule to go on after a restart."""
        return {"waiting_s": self.waiting_s, "power_w": self.power_w, "devices": self.devices}


def _amount(value: object) -> float | None:
    """A finite number, 0 or more; ``None`` for anything else (a text, true or false, NaN)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) and value >= 0 else None


def cannot_call_room(zone_id: str, state: Mapping[str, Any]) -> CannotCallRoom | None:
    """I24.1: a room the issue named, back from the advice store (``CannotCallRoom.to_state``)
    as the room ``zone_id`` is now; ``None`` without a wait that is a finite number of seconds,
    0 or more. A power or a count of devices VT could not give reads as not known."""
    waiting = _amount(state.get("waiting_s"))
    if waiting is None:
        return None
    devices = state.get("devices")
    count = devices if isinstance(devices, int) and not isinstance(devices, bool) else None
    return CannotCallRoom(
        zone_id,
        waiting,
        _amount(state.get("power_w")),
        count if count is not None and count >= 0 else None,
    )


def _known_thresholds(thresholds: VtThresholds) -> bool:
    """Both thresholds known and such as VT can hold: a count and a power, finite, 0 or more."""
    devices, power = thresholds.devices, thresholds.power_w
    if devices is None or power is None or isinstance(devices, bool):
        return False
    return devices >= 0 and math.isfinite(power) and power >= 0


def _week_wait(view: ZoneCallView) -> float | None:
    """The room's wait over the last week, in seconds; ``None`` where not known or no finite
    number of seconds."""
    week = view.week
    if week is None:
        return None
    waiting = week.waiting_s
    return waiting if math.isfinite(waiting) and waiting >= 0 else None


def rooms_cannot_call(
    thresholds: VtThresholds,
    zones: Iterable[ZoneLoad],
    views: Iterable[ZoneCallView],
    named: Iterable[CannotCallRoom] = (),
    min_wait_s: float = CANNOT_CALL_WAIT_S,
) -> tuple[CannotCallRoom, ...] | None:
    """I22.17: the rooms the repair issue names now, from each room's answer (``zones_call``)
    and the rooms it named before (``named``); ``None`` where VT's two thresholds are not both
    known — "never" cannot then be told from "calls by the other", so the issue is left as it is
    (a threshold not picked, or VT's entity unavailable while VT reloads).

    Each room given (``zones``, by its first view; a view of no room given is left out):

    - never, judged on both thresholds, and waited ``min_wait_s`` or more over the week: named,
      with what is known of it now;
    - never, judged on both, waited less: named only where it was — the issue goes once they can
      call, not once they wait less — with its figures now, its last wait where none is known;
    - able to call by either threshold (VT calls when either is reached): not named;
    - not judged now (not handed over yet, VT reloading it, or its devices not known): as it
      was — named with its last figures where it was, else not.

    A room no longer given (unticked in VT, removed) goes. Longest wait first. Information only:
    nothing here changes VT or control."""
    if not _known_thresholds(thresholds):
        return None
    before = {room.zone_id: room for room in named}
    by_zone: dict[str, ZoneCallView] = {}
    for given in views:
        by_zone.setdefault(given.zone_id, given)
    rooms: dict[str, CannotCallRoom] = {}
    for zone in zones:
        found = by_zone.get(zone.zone_id)
        if zone.zone_id in rooms or found is None:
            continue
        last = before.get(zone.zone_id)
        call = found.call
        if call.answer in _CALLING:
            continue  # it calls by one threshold, whether or not the other is judged
        if call.answer is not CallAnswer.NEVER or call.partial:
            if last is not None:  # not judged now: as it was
                rooms[zone.zone_id] = last
            continue
        waiting = _week_wait(found)
        if waiting is None:
            if last is not None:
                rooms[zone.zone_id] = last
            continue
        if waiting >= min_wait_s or last is not None:
            rooms[zone.zone_id] = CannotCallRoom(zone.zone_id, waiting, zone.power_w, zone.devices)
    return tuple(sorted(rooms.values(), key=lambda room: -room.waiting_s))
