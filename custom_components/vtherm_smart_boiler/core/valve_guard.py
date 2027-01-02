"""The guard of open valves: heating starts only once the rooms' valves are open enough together,
and stops when they are nearly shut (W61).

The openings of all valves and relays are added up in percent points. Below the one number heating
does not start, below the other, lower one it stops. Off unless the user switches it on. This
module only works out the guard's state, at every control step, control on or off
(``follow_guard``); control applies it (``core.controller``), and hot water is not touched. The
rules, by ``docs/en/development/plans/plan-w61-enough-flow.md`` (the owner's yes of 2027-01-01):

1. The option off, or none given, holds nothing (``off``); one that cannot be used
   (``guard_problem``) holds nothing either (``invalid``; R9).
2. The sum (R1): every valve at its own opening, 0 to 100. A device two rooms name counts once, at
   the lower of the two readings. At or below ``SHUT_PCT``, or at or below VT's own closed
   position, a valve is shut and counts 0. One the plugin itself holds open counts 0 (R10).
3. A relay (R2) counts 100 once it has been on for the opening time of its actuator
   (``opening_time_s``: the longer of VT's activation delay, at most 5 minutes of it, and the
   plugin's own field), before a start and in a burn alike, and 0 at once when it is off. A relay
   found on counts from the step that first saw it, or from its last change where that is later.
4. An opening that cannot be read counts 0, at once (R4).
5. While the plugin does not heat for the rooms, it starts only with the sum at X or above
   (``free``; R3).
6. While it heats, it goes on down to Y; the sum below Y for the whole wait, without a break, is a
   hold. X is then asked for again, also with a sum between Y and X (R3).
   6b. Everything shut holds after ``SHUT_HOLD_S`` at the latest, where that wait is longer, so a
   hold never comes later than the low-flow warning of a burning boiler (``core.alarms``). Every
   device must be read and shut without a break: a relay that is on, or a valve the plugin holds
   open, is a way for the water; a device its water does not reach (rule 10) is none. A device that
   cannot be read, or a room that names none, may be a way, and a bypass or a low-loss header is
   one (no such warning comes there): rule 6 alone then counts.
7. Short of X, but reached with every relay that is on counted in full: a relay is still opening,
   an ordinary start (``opening``; R5, R12).
8. Else the hold is a lock (``locked``) where a room that asks has an opening that cannot be read,
   can never tell one or names no device at all, or where a circuit's "its way is open" cannot be
   read (R5, R8); it has no time limit, in frost too but for rule 13. Else the valves are too
   closed (``held``).
9. After a start (R6) the waits of rules 6 and 6b begin once every device was read at one step, at
   the latest ``READ_ALL_S`` after the first step: a kept "heat" goes on until then. Rule 5 does
   not wait: what is not read yet is 0. With no device named at all, or a room VT has not started
   that names none (VT has not handed it over), not everything was read yet.
10. Behind a mixing valve (``RoomWay``): closed for safety, its rooms count 0. Closed because no
    room claims its water: 0 while the plugin heats; for a start as they stand where a room of the
    circuit asks, as the hold itself closed that valve, else 0. A room VT has not started asks for
    the lock alone (rule 8), never here: it claims no water.
11. Nothing of the guard's state is stored. A time later than now — the wall clock set back —
    counts from now, so no wait grows longer than set.
12. Rooms the user marked as too small to heat alone (W66; ``GuardRoom.small``, as
    ``core.small_rooms`` judges the marks at each step) count only together with others: their
    openings at most as much as those of the unmarked rooms, and the sum is 0 while one of theirs
    is open and none of the others (``_capped``; S1). So heating does not start for them alone, and
    a burn goes on for the wait, then stops. The rest stands as without a mark: an open marked
    valve is a way for the water (rule 6b), and for W9 (``open_sum``). The hold is the marks' alone
    (``small_rooms``; S2) where the sum without them would reach X and the sum with them would not:
    judged after rule 7 and before rule 8. For that question only, every relay that is on counts in
    full, and a relay of a marked room that asks whether it is on or off (``_as_called``): VT may
    call on through its off part, and without the mark the burn would go on through it.
13. Near freezing (W67): a room that may lift the limits (``may_lift``, from
    ``core.near_freezing``) does so while its own way is not surely shut: its water passes (rule
    10), and one of its own openings counts above 0 (rules 2 to 4), or it cannot tell its opening
    (rule 8) — it has a way —, or a relay of it is on and still within its opening time — its way
    is opening. Then no mark counts (rule 12) and nothing locks or holds: a burn goes on; before a
    start it is ``free`` where such a room has a way or the sum reaches X, else ``opening``. One
    room is enough (``lifted_by``). A way ends the waits of rules 6 and 6b, one that is only
    opening does not: they run as without the lift, hold as it goes without having opened, and
    hold (``opening``) at the latest one opening time after their end, also where another way is
    opening by then. Where none lifts, every rule above stands whole, and the limits count again
    at once as the last one is done.

Pure: no Home Assistant import.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from .readings import ZoneState

MINUTE = 60.0
OPEN_PCT = 100.0
# X, the sum a start needs, and Y, the sum below which heating stops, percent points. 50 and 25
# ended the burning against nearly shut valves in the project's trials (the plan's fact 35); the
# one user found with such a rule has 50 and 35 (VT's discussion 2369). The makers' least flows
# would ask for more, but above 100 a room calling alone could never start the boiler (fact 38):
# hence the top. The bounds, the gap (a small one at a large X added starts) and the form's step
# are the plugin's own, provisional (K4).
START_MIN_PCT, START_MAX_PCT, START_DEFAULT_PCT = 20.0, 100.0, 50.0
STOP_MIN_PCT, STOP_DEFAULT_PCT, GAP_PCT, STEP_PCT = 5.0, 25.0, 10.0, 5.0
# T, the opening time of a relay's actuator, minutes: thermal actuators open in 3 to 4 minutes
# (Danfoss TWA-A about 3), and floor controllers wait mostly 3 (Salus PL07, Rehau; fact 27). The
# top is the plugin's own, provisional (K4).
OPENING_MIN_MIN, OPENING_MAX_MIN, OPENING_DEFAULT_MIN = 0, 10, 3
# W, the wait before the stop, minutes: 2 where all valves are in percent, 10 where a room has a
# relay — in the trials a shorter wait added starts there, up to 93 a day (fact 36). The bounds
# are the plugin's own, provisional (K4).
WAIT_MIN_MIN, WAIT_MAX_MIN, WAIT_DEFAULT_MIN, WAIT_DEFAULT_RELAY_MIN = 1, 15, 2, 10
# Rule 6b: the longest burn with every device read and shut, the low-flow warning's wait while the
# burner burns (``core.alarms.LOW_FLOW_BURNING_S``). A device not read, or a room that names none,
# leaves the wait W alone to count. The owner's, 2027-01-01.
SHUT_HOLD_S = 180.0
# At most this much of VT's activation delay counts as the opening time, where it is longer than
# the plugin's own field (R2). The plugin's own, provisional (K4): about the longest opening time
# found (fact 27).
VT_OPENING_MAX_S = 300.0
# At or below this a valve is shut: the low-flow warning's limit (``core.readings.ZONE_OPEN``).
# The plugin's own, provisional (K4): no source gives one, and some valves let no water through up
# to 18 or 22 % (fact 29).
SHUT_PCT = 5.0
# Rule 9: as long as control's recognition period at most. The plugin's own, provisional (K4).
READ_ALL_S = 600.0
# Equal is equal: sums and times worked out in floating point are compared with this slack.
_EPSILON = 1e-9
# The slack of a sum that is only shown (``shown_sum``): a valve's own reading may carry more.
_SHOWN_SLACK = 1e-6


class GuardProblem(StrEnum):
    """Why a stored option cannot be used (R9): missing, no finite number, or out of bounds."""

    START = "start"
    STOP = "stop"  # also a stop closer to the start than ``GAP_PCT``
    OPENING = "opening"
    WAIT = "wait"


class GuardStatus(StrEnum):
    OFF = "off"  # no option, or the option off
    INVALID = "invalid"  # a stored value cannot be used: holds nothing
    FREE = "free"  # holds nothing: heating goes on, or may start
    OPENING = "opening"  # before a start: only a relay's opening time is missing
    HELD = "held"  # the valves are too closed
    LOCKED = "locked"  # held, and an opening or a way that matters cannot be read
    SMALL_ROOMS = "small_rooms"  # held by the marks alone (rule 12): without them X is reached


class RoomWay(StrEnum):
    """How the circuit before a room's valves lets the water through (rule 10)."""

    OPEN = "open"
    SHUT_SAFETY = "shut_safety"  # behind a mixing valve closed for safety
    SHUT_IDLE = "shut_idle"  # behind a mixing valve closed as no room claims its water


@dataclass(frozen=True, slots=True)
class GuardConfig:
    """The option as control reads it: the sum a start needs (X) and the one heating stops below
    (Y), percent points; the actuators' opening time, which counts where VT's activation delay is
    not longer (``opening_time_s``), and the wait before the stop, minutes. Never raises: a value
    that cannot be used is kept as it is, and ``guard_problem`` names it. W66: the rooms marked as
    too small to heat alone; W67: the rooms that keep the limits near freezing, where every other
    one may lift them (both sorted, once each)."""

    on: bool = True
    start: float | None = START_DEFAULT_PCT
    stop: float | None = STOP_DEFAULT_PCT
    opening_min: float | None = OPENING_DEFAULT_MIN
    wait_min: float | None = WAIT_DEFAULT_MIN
    small_rooms: tuple[str, ...] = ()
    frost_kept: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Opening:
    """One valve or relay as it reads now. ``percent``: a valve's opening, 0 to 100 of its own
    maximum; ``on``: a relay's, "inverted" already respected; ``None``: it cannot be read.
    ``on_since``: since when a relay reads on, where known. ``shut_at``: VT's closed position of a
    valve, percent. ``held``: the plugin holds the valve open (W9)."""

    device_id: str
    relay: bool = False
    percent: float | None = None
    on: bool | None = None
    on_since: float | None = None
    shut_at: float = 0.0
    held: bool = False


@dataclass(frozen=True, slots=True)
class GuardRoom:
    """A room as the guard sees it: its devices; whether its type can tell an opening at all
    (``tells``; a plain over_climate cannot); whether it asks for heat (``room_asks``); the way to
    it, with its circuit, which ``RoomWay.SHUT_IDLE`` looks at; and whether VT has started it. W66:
    whether it is outside the boiler on purpose (``outside``), and whether its mark as too small
    to heat alone counts at this step (``small``, from ``core.small_rooms``; never with
    ``outside``)."""

    room_id: str
    openings: tuple[Opening, ...] = ()
    tells: bool = True
    asks: bool = False
    way: RoomWay = RoomWay.OPEN
    circuit: str | None = None
    started: bool = True
    outside: bool = False
    small: bool = False


@dataclass(frozen=True, slots=True)
class GuardState:
    """The guard after a step: its status and since when (never later than the step); the sum as
    it counts now, and X and Y acted on (``None`` while off or unusable); the devices counted 0
    because they cannot be read, and, while locked, the rooms that ask and cannot tell. W66: the
    rooms whose mark as too small to heat alone counts now, whatever the status, and the sum as it
    would count with no mark (``all_pct``; ``None`` where no mark counts). W67: the rooms near
    freezing that lift the limits now (``lifted_by``; rule 13), empty while the limits count. The
    rest is what the next step needs: since when the sum is below Y in a burn and since when
    everything is shut in it (rule 6b), the first step followed, whether every device was read
    since then (rule 9), and from when each relay that is on counts its opening time."""

    status: GuardStatus = GuardStatus.OFF
    since: float | None = None
    sum_pct: float | None = None
    start: float | None = None
    stop: float | None = None
    not_known: tuple[str, ...] = ()
    lock_rooms: tuple[str, ...] = ()
    below_since: float | None = None
    started_at: float | None = None
    all_read: bool = False
    relays_on: tuple[tuple[str, float], ...] = ()
    shut_since: float | None = None
    small_rooms: tuple[str, ...] = ()
    all_pct: float | None = None
    lifted_by: tuple[str, ...] = ()

    @property
    def told_pct(self) -> float | None:
        """The sum a user is shown; control acts on ``sum_pct``. Where the valves are too closed,
        or an opening cannot be read, with the marks or without (W66), the sum with no mark: else
        an open valve of a marked room would stand beside "0 %"."""
        too_little = self.status in (GuardStatus.HELD, GuardStatus.LOCKED)
        if too_little and self.all_pct is not None:
            return self.all_pct
        return self.sum_pct

    @property
    def holding(self) -> bool:
        """No heat for the rooms: too closed, locked, the marks of rooms too small to heat alone
        (W66), or a relay still opening before a start."""
        return self.status in (
            GuardStatus.OPENING,
            GuardStatus.HELD,
            GuardStatus.LOCKED,
            GuardStatus.SMALL_ROOMS,
        )


def _finite(value: object) -> float | None:
    """``value`` as a finite number; ``None`` for anything else (a flag, NaN, ±inf, text)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:  # an integer too large for a float
        return None
    return number if math.isfinite(number) else None


def shown_sum(sum_pct: object) -> int | None:
    """The sum of the openings as it is shown everywhere: whole percent points, always rounded
    down, so a sum short of a limit never reads as if it had reached it; one a hair below a whole
    number by its floating point is that number. ``None`` for anything but a finite number."""
    number = _finite(sum_pct)
    return None if number is None else math.floor(number + _SHOWN_SLACK)


def _within(value: object, lowest: float, highest: float) -> bool:
    number = _finite(value)
    return number is not None and lowest - _EPSILON <= number <= highest + _EPSILON


def room_asks(zone: ZoneState, *, settled: bool = True) -> bool:
    """Whether a room asks, for the lock: in a mode that heats, with a share above 0; VT's "active"
    is not asked, as it is false where a valve cannot be read. A room that can never tell its
    opening and has no share, or one in "auto" or heat_cool: VT's action is "heating".

    VT starts a thermostat only once all its devices have a known state, so a room whose valve is
    dead since the restart tells nothing: once ``settled`` (``READ_ALL_S`` after the start) it
    counts as asking, unless its last known mode or VT's "Stopped" says it wants no heat."""
    if not zone.started:
        return settled and zone.heating_enabled is not False and not zone.central_off
    if zone.heating_enabled is not True:
        return False
    if zone.auto_mode:
        return zone.calling is True
    share = _finite(zone.on_percent)
    if share is None:
        share = _finite(zone.valve_open)
    if share is not None:
        return share > 0.0
    return not zone.water_path_told and zone.calling is True


def guard_problem(
    start: object, stop: object, opening_min: object, wait_min: object
) -> GuardProblem | None:
    """The first of the four numbers that cannot be used, in this order; ``None`` where all can.
    Only the bounds count, never the step. The form and the stored value's reader share it."""
    if not _within(start, START_MIN_PCT, START_MAX_PCT):
        return GuardProblem.START
    highest_stop = (_finite(start) or 0.0) - GAP_PCT
    if not _within(stop, STOP_MIN_PCT, highest_stop):
        return GuardProblem.STOP
    if not _within(opening_min, OPENING_MIN_MIN, OPENING_MAX_MIN):
        return GuardProblem.OPENING
    if not _within(wait_min, WAIT_MIN_MIN, WAIT_MAX_MIN):
        return GuardProblem.WAIT
    return None


def option_works(config: GuardConfig) -> bool:
    """Whether the option is on, with four numbers that can be used (rule 1)."""
    return config.on and (
        guard_problem(config.start, config.stop, config.opening_min, config.wait_min) is None
    )


def opening_time_s(vt_delay_s: object, own_min: object) -> float:
    """R2: the opening time of a relay's actuator, seconds: the longer of VT's activation delay
    for the boiler, at most ``VT_OPENING_MAX_S`` of it, and the plugin's own field (the owner's
    choice of 2027-01-01). VT's delay not known, 0, negative or no finite number counts 0, so the
    field stands alone; the field missing or unusable is its default; the field at 0 leaves VT's
    delay alone. The field above ``VT_OPENING_MAX_S`` counts whole: the cap is VT's delay's only."""
    vt_delay = _finite(vt_delay_s)
    from_vt = min(vt_delay, VT_OPENING_MAX_S) if vt_delay is not None and vt_delay > 0.0 else 0.0
    own = _finite(own_min)
    if own is None or not _within(own, OPENING_MIN_MIN, OPENING_MAX_MIN):
        own = float(OPENING_DEFAULT_MIN)
    return max(from_vt, own * MINUTE)


def advised_wait_min(opening_s: object) -> int:
    """The wait before the stop the form advises with relays, whole minutes: the opening time that
    counts (``opening_time_s``) and the margin the two start values leave between it and the wait
    (10 and 3 minutes: 7), rounded up, at least ``WAIT_DEFAULT_RELAY_MIN`` and at most
    ``WAIT_MAX_MIN``. A relay switched on again counts 0 for its opening time, so a wait not
    clearly longer cuts burns while VT still calls. An opening time that is no finite number, or
    negative, counts 0. Advice only: nothing is refused."""
    opening = _finite(opening_s)
    minutes = 0.0 if opening is None or opening < 0.0 else opening / MINUTE
    margin = WAIT_DEFAULT_RELAY_MIN - OPENING_DEFAULT_MIN
    wanted = math.ceil(minutes + margin - _EPSILON)
    return max(WAIT_DEFAULT_RELAY_MIN, min(WAIT_MAX_MIN, wanted))


def _readable(opening: Opening) -> bool:
    if opening.relay:
        return isinstance(opening.on, bool)
    percent = _finite(opening.percent)
    return percent is not None and 0.0 <= percent <= OPEN_PCT


def unread_devices(rooms: Sequence[GuardRoom]) -> frozenset[str]:
    """The devices that cannot be read, in one of their readings at least."""
    return frozenset(
        opening.device_id for room in rooms for opening in room.openings if not _readable(opening)
    )


def locks_heating(room: GuardRoom, lost: Collection[str]) -> bool:
    """Rule 8: the room asks and cannot tell how far it is open: its type never tells, it names no
    device, or one of its devices cannot be read (``lost``, from ``unread_devices``)."""
    return room.asks and (
        not room.tells
        or not room.openings
        or any(opening.device_id in lost for opening in room.openings)
    )


def _points(opening: Opening, relay_open: bool) -> float:
    """What a device counts (rules 2 to 4); ``relay_open``: a relay that is on has had its opening
    time, or is counted as if it had."""
    if opening.held or not _readable(opening):
        return 0.0
    if opening.relay:
        return OPEN_PCT if opening.on and relay_open else 0.0
    percent = _finite(opening.percent) or 0.0
    shut = max(SHUT_PCT, _finite(opening.shut_at) or 0.0)
    return percent if percent > shut + _EPSILON else 0.0


def _claims(room: GuardRoom) -> bool:
    """Rule 10: a room that asks and that VT has started."""
    return room.asks and room.started


def _water_passes(room: GuardRoom, heating: bool, asking_circuits: Iterable[str | None]) -> bool:
    """Rule 10: whether the openings of ``room`` count."""
    if room.way is RoomWay.SHUT_SAFETY:
        return False
    if room.way is RoomWay.SHUT_IDLE:
        return not heating and (_claims(room) or room.circuit in asking_circuits)
    return True


# Each device with its readings, and whether the water reaches it in each room naming it.
type _Devices = Mapping[str, Sequence[tuple[Opening, bool]]]


def _asking_circuits(rooms: Sequence[GuardRoom]) -> set[str]:
    """Rule 10: the circuits one of whose rooms claims their water."""
    return {room.circuit for room in rooms if _claims(room) and room.circuit is not None}


def _by_device(rooms: Sequence[GuardRoom], heating: bool) -> _Devices:
    asking_circuits = _asking_circuits(rooms)
    devices: dict[str, list[tuple[Opening, bool]]] = {}
    for room in rooms:
        passes = _water_passes(room, heating, asking_circuits)
        for opening in room.openings:
            devices.setdefault(opening.device_id, []).append((opening, passes))
    return devices


def _opening_time(opening_s: object) -> float:
    """The actuators' opening time as given, seconds; the default where it cannot be used."""
    number = _finite(opening_s)
    return OPENING_DEFAULT_MIN * MINUTE if number is None or number < 0.0 else number


def _total(
    devices: _Devices, relays: Mapping[str, float] | None, now: float, opening_time: float
) -> float:
    """The sum (rules 2 to 4): each device once, at its lower reading. ``relays``: from when each
    relay that is on counts its opening time; ``None``: every one counts in full."""
    points = 0.0
    for device_id, seen in devices.items():
        on_since = None if relays is None else relays.get(device_id)
        relay_open = relays is None or (
            on_since is not None and now - on_since >= opening_time - _EPSILON
        )
        points += min(_points(o, relay_open) if passes else 0.0 for o, passes in seen)
    return points


def _named_by(rooms: Iterable[GuardRoom]) -> set[str]:
    return {opening.device_id for room in rooms for opening in room.openings}


def _unmarked(rooms: Sequence[GuardRoom]) -> set[str]:
    """Rule 12: the devices a room of the boiler names whose mark does not count, or has none."""
    return _named_by(room for room in rooms if not room.outside and not room.small)


def _as_called(rooms: Sequence[GuardRoom], devices: _Devices) -> _Devices:
    """Rule 12, whether heating could start without the marks: the devices, each relay of a marked
    room that asks as if it were on, but for one an unmarked room names too: no mark caps that.
    One that cannot be read, or that the water does not reach, still counts 0."""
    called = _named_by(room for room in rooms if room.small and room.asks) - _unmarked(rooms)
    return {
        key: [
            (replace(o, on=True) if key in called and o.relay and _readable(o) else o, passes)
            for o, passes in seen
        ]
        for key, seen in devices.items()
    }


def _capped(
    rooms: Sequence[GuardRoom],
    devices: _Devices,
    relays: Mapping[str, float] | None,
    now: float,
    opening_time: float,
) -> float:
    """Rule 12: the sum (``_total``, with its ``relays``) where the marks of rooms too small to
    heat alone count. A device an unmarked room names counts as ever. Those only marked rooms name
    count together at most as much as all of these. One that only rooms outside the boiler on
    purpose name counts whole, but lifts no cap: such a room never calls. With a marked device open
    — a relay from the moment it is on — and no unmarked one, the sum is 0."""

    def part(device_ids: Collection[str], on_since: Mapping[str, float] | None) -> float:
        taken = {key: seen for key, seen in devices.items() if key in device_ids}
        return _total(taken, on_since, now, opening_time)

    unmarked = _unmarked(rooms)
    marked = _named_by(room for room in rooms if room.small) - unmarked
    if part(marked, None) <= 0.0:
        return _total(devices, relays, now, opening_time)  # nothing to cap
    others = part(unmarked, relays)
    if others <= 0.0:
        return 0.0
    outside = part(devices.keys() - unmarked - marked, relays)
    return others + min(part(marked, relays), others) + outside


def _own_ways(
    rooms: Sequence[GuardRoom],
    may_lift: Collection[str],
    devices: _Devices,
    relays: Mapping[str, float],
    now: float,
    opening_time: float,
    heating: bool,
) -> tuple[set[str], set[str]]:
    """Rule 13: the rooms of ``may_lift`` that have a way for the water, and those whose way is
    opening, by the sum (``_total``) over their own devices alone. A room that several circuits
    feed needs one of them only."""
    have_way: set[str] = set()
    opening: set[str] = set()
    lost, asking_circuits = unread_devices(rooms), _asking_circuits(rooms)
    for room in rooms:
        if room.room_id not in may_lift or not _water_passes(room, heating, asking_circuits):
            continue
        named = _named_by([room])
        own = {key: seen for key, seen in devices.items() if key in named}
        if locks_heating(room, lost) or _total(own, relays, now, opening_time) > 0.0:
            have_way.add(room.room_id)
        elif _total(own, None, now, opening_time) > 0.0:
            opening.add(room.room_id)
    return have_way, opening


def _all_shut(rooms: Sequence[GuardRoom], devices: _Devices) -> bool:
    """Rule 6b: every device read, and shut in one of its readings at least; no room that names
    none, as its radiator may be open."""
    if not devices or not all(room.tells and room.openings for room in rooms):
        return False
    return all(
        all(_readable(opening) for opening, _ in seen)
        and any(not passes or (not o.held and _points(o, True) <= 0.0) for o, passes in seen)
        for seen in devices.values()
    )


def _relays_on(
    seen_on: Iterable[tuple[str, float]], devices: _Devices, now: float
) -> dict[str, float]:
    """Rule 3: each relay that reads on, and from when it counts its opening time. A last change
    later than now tells nothing: the step that first saw it on counts."""
    seen = dict(seen_on)
    relays: dict[str, float] = {}
    for device_id, readings in devices.items():
        if not all(opening.relay and opening.on is True for opening, _ in readings):
            continue
        since = min(seen.get(device_id, now), now)
        for opening, _ in readings:
            changed = _finite(opening.on_since)
            if changed is not None and changed <= now:
                since = max(since, changed)
        relays[device_id] = since
    return relays


def _kept(moment: float | None, now: float) -> float:
    """A kept moment: now where there is none, or where it is later than now."""
    return now if moment is None else min(moment, now)


def follow_guard(
    previous: GuardState,
    config: GuardConfig | None,
    rooms: Sequence[GuardRoom],
    now: float,
    *,
    heating: bool,
    opening_s: float,
    unread_ways: Sequence[str] = (),
    bypass: bool = False,
    may_lift: Sequence[str] = (),
) -> GuardState:
    """The guard after this step (the module's rules): from the ``previous`` state, the option
    (``config``; ``None``: off), the ``rooms`` as they read now, whether the plugin heated for the
    rooms at the last step (``heating``: not only for a circuit that passes the guard), the
    actuators' opening time (``opening_s``, from ``opening_time_s``), the circuits whose "its way
    is open" cannot be read (``unread_ways``), whether the house has a bypass or a low-loss header
    (``bypass``: rule 6b is left out), and the rooms near freezing that may lift the limits
    (``may_lift``, from ``core.near_freezing.lifting_rooms``; rule 13). Never raises."""

    def since(status: GuardStatus) -> float:
        return _kept(previous.since if status is previous.status else None, now)

    if config is None or not config.on:
        return GuardState(status=GuardStatus.OFF, since=since(GuardStatus.OFF))
    start, stop, wait_min = _finite(config.start), _finite(config.stop), _finite(config.wait_min)
    problem = guard_problem(start, stop, config.opening_min, wait_min)
    if problem is not None or start is None or stop is None or wait_min is None:
        return GuardState(status=GuardStatus.INVALID, since=since(GuardStatus.INVALID))
    opening_time = _opening_time(opening_s)
    devices = _by_device(rooms, heating)
    lost = unread_devices(rooms)
    not_known = tuple(sorted(lost))
    relays = _relays_on(previous.relays_on, devices, now)
    # Each sum as the openings count now, and with every relay that is on counted in full.
    counted = with_no_mark = _total(devices, relays, now, opening_time)
    in_full = _total(devices, None, now, opening_time)
    have_way, way_opens = _own_ways(rooms, may_lift, devices, relays, now, opening_time, heating)
    lifted_by = tuple(sorted(have_way | way_opens))
    small_rooms: tuple[str, ...] = ()
    if not lifted_by:
        small_rooms = tuple(sorted({room.room_id for room in rooms if room.small}))
    by_marks_alone = False
    if small_rooms:
        called = _as_called(rooms, devices)
        by_marks_alone = (
            _total(called, None, now, opening_time) >= start - _EPSILON
            and _capped(rooms, called, None, now, opening_time) < start - _EPSILON
        )
        counted = _capped(rooms, devices, relays, now, opening_time)
        in_full = _capped(rooms, devices, None, now, opening_time)
    started_at = _kept(previous.started_at, now)
    handed_over = all(room.started or room.openings for room in rooms)
    all_read = (
        previous.all_read
        or (bool(devices) and not not_known and handed_over)
        or now - started_at >= READ_ALL_S - _EPSILON
    )

    below_since: float | None = None
    shut_since: float | None = None
    # Rule 13: a way that is only opening stops neither wait, or a relay on for less than its
    # opening time at every cycle would put the hold off for ever, with no water let through.
    if heating and not have_way and all_read:
        if counted < stop - _EPSILON:
            below_since = _kept(previous.below_since, now)
        if not bypass and _all_shut(rooms, devices):
            shut_since = _kept(previous.shut_since, now)
    if have_way:
        free = True
    elif heating:
        # Rule 13: a way that is opening has one opening time more, or relays that take turns, none
        # of them on for long enough, would keep the burn for ever.
        more = opening_time if way_opens else 0.0
        # Both kept through the step that ends the burn: a caller that heats on stays held.
        free = (
            below_since is None or now - below_since < wait_min * MINUTE + more - _EPSILON
        ) and (shut_since is None or now - shut_since < SHUT_HOLD_S + more - _EPSILON)
    else:
        free = counted >= start - _EPSILON

    lock_rooms: tuple[str, ...] = ()
    if free:
        status = GuardStatus.FREE
    elif lifted_by or in_full >= start - _EPSILON:
        status = GuardStatus.OPENING
    elif by_marks_alone:
        status = GuardStatus.SMALL_ROOMS
    else:
        lock_rooms = tuple(sorted({room.room_id for room in rooms if locks_heating(room, lost)}))
        status = GuardStatus.LOCKED if lock_rooms or unread_ways else GuardStatus.HELD
    return GuardState(
        status=status,
        since=since(status),
        sum_pct=counted,
        start=start,
        stop=stop,
        not_known=not_known,
        lock_rooms=lock_rooms,
        below_since=below_since,
        started_at=started_at,
        all_read=all_read,
        relays_on=tuple(sorted(relays.items())),
        shut_since=shut_since,
        small_rooms=small_rooms,
        all_pct=with_no_mark if small_rooms else None,
        lifted_by=lifted_by,
    )


def _as_it_stands(opening: Opening, told: Mapping[str, float]) -> Opening:
    """A device for ``open_sum``: one the plugin holds as any other, and a valve at the opening VT
    last told where that is lower than its reading."""
    percent, number = _finite(opening.percent), _finite(told.get(opening.device_id))
    if opening.relay or percent is None or number is None or not _readable(opening):
        return replace(opening, held=False)
    return replace(opening, held=False, percent=min(percent, number))


def open_sum(
    rooms: Sequence[GuardRoom],
    now: float,
    *,
    heating: bool,
    relays_on: Iterable[tuple[str, float]] | None,
    opening_s: float = 0.0,
    without: Collection[str] = (),
    told: Mapping[str, float] | None = None,
) -> float:
    """The sum of the openings for W9 (``core.valve_hold``): how far the valves would stay open.
    Counted as ``follow_guard`` counts it, but for three things. A valve the plugin holds open
    counts as it stands: R10 keeps it from the guard alone. A device in ``without`` counts nothing.
    A valve in ``told`` — what VT last wrote to it, or is about to, percent points — counts at the
    lower of that and its reading, as a slow head still reads open. For a valve held open VT's
    "closed" is no such number: the caller leaves it out of ``told``.

    ``relays_on``: ``GuardState.relays_on``, with ``now`` by the clock of the guard's step;
    ``None``, the guard off: every relay that is on counts in full. Never raises."""
    taken = [
        replace(
            room,
            openings=tuple(
                _as_it_stands(opening, told or {})
                for opening in room.openings
                if opening.device_id not in without
            ),
        )
        for room in rooms
    ]
    devices = _by_device(taken, heating)
    relays: dict[str, float] | None = None
    if relays_on is not None:
        known = [(device_id, at) for device_id, at in relays_on if _finite(at) is not None]
        relays = _relays_on(known, devices, now)
    return _total(devices, relays, now, _opening_time(opening_s))
