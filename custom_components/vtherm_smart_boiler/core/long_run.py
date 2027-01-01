"""A long burn that does not reach the rooms (G11 E, put right in I16.1): information and a
warning, never control.

The case behind it: hours of heat demand with the flame on throughout, the flow holding its
setpoint within about a kelvin, a low flue temperature, and rooms never reaching their setpoints
— the boiler had reserve; the water was simply too cool and nobody raised it.

**A run** is the flame burning, its gaps of up to ``GAP_S`` included while something still asks
for heat (K4, the user's decision of 2026-11-17, J4's F10: a boiler cycling at its minimum under
a standing request while the rooms stay short is the same case — Salford's test house cycled and
lost comfort at a low flow; Bennett: cycling from the minimum output against the demand). A
flame-off while nothing asks for heat ends it, whatever its length (I16.1: many request cycles
were once stitched into one run): VT's central boiler not calling, the CH setpoint no
warmer than the warmest room's target — water that cannot warm a room asks for no heat
(``asks_for_heat``). The flame unknown ends it too. A pause the plugin itself makes while heat is
wanted (W61) ends no run and is not counted in its length; over ``GAP_S`` of such pauses in one run
ends it: rooms that cooled through them must not be told as the water too cool.

**The rooms** the caller counts — heating, known, not warmed by foreign heat — are each judged
over their own window: ``LONG_RUN_S``, ``UNDERFLOOR_RUN_S`` for an underfloor room. For a while a
room is left out (I16.1, the owner's decisions of 2026-12-01):

- its window open, and after it closes until it is back near its temperature before the opening
  (less than ``BACK_K`` under it), at most ``WINDOW_HOLD_S`` — ``UNDERFLOOR_WINDOW_HOLD_S`` for
  an underfloor room;
- its target raised within its window, until it reaches the new target or the window has passed
  since the raise; its rise is then measured from the raise.

"Not warming": a room that rose less than ``NOT_RISING_K`` over its window. Readings meet the
thresholds as read (``READING_TOLERANCE_K``): a rise of 0.2 from 19.0 to 19.2 is 0.2.

**The rule** looks once a run has lasted ``LONG_RUN_S`` and, first that fits:

1. rooms short and not warming, the flame on without a break for ``LONG_RUN_S``, the flow below
   its setpoint by more than ``HOLDING_K`` at a modulation of at least ``HIGH_MODULATION`` → the
   boiler at its power limit (a warning);
2. rooms short and not warming, and the water having reached its setpoint: the flow, at some
   moment of the last ``AVERAGE_S``, under it by at most ``HOLDING_K`` or above it — whether the
   burner stops in that time or not (the user's note, 2026-11-22: the boiler's own hysteresis and
   its delays keep a flow from holding a setpoint within a kelvin; J4's F15, Q2: a boiler at its
   minimum keeps its water above a setpoint too low for the rooms):

   - the shortness spread over the house — more than one such room, or more than half of the
     rooms judged (the comfort correction's share, ``core.controller._most_short``) → the water
     too cool for them (information: the curve too low); paused while a window pauses it;
   - otherwise → one room not warming (information: check its emitter, its valve or its window)
     — never the curve's (the owner's decision 3 of 2026-12-01);

   a room that fell short while another room's window was open or in its hold is tagged "perhaps
   a neighbour's window" and does not count towards the water too cool until that room's hold
   ends; still short then, it is judged as any other;
3. every room over its setpoint by at least ``TOO_HOT_K`` for ``TOO_HOT_S`` → the water too hot,
   lower the curve (information);
4. otherwise nothing — rooms at their setpoints is the aim (scope §3, principle 14); whether the
   boiler then stops is VT's central boiler's decision, which ``core.stops`` shows (I14.15).

**One cause per run** (I20.3): as rooms recover in turn, the rule's class can follow the count of
rooms short — the water too cool, then one room not warming, and back. The class named holds for
the run until the rule has found another class for ``CAUSE_HOLD_S`` without a break — an
off-delay, its timer starting again whenever the class named comes back; then what the rule finds
at that look replaces it. The hold is only between two classes: the rule finding nothing — a
window's pause included — ends the class named at once, as no source gives a delay before an
alarm clears. The first class of a run is named at once. The run's end ends it at once.

**Windows pause "the water too cool"**: a window open longer than ``WINDOW_PAUSE_S`` in any room
counted, and after it closes for its hold, as above. Which rooms affect which the plugin does not
know, so the whole judgement pauses; a short airing does not. Only that information pauses:
heating and control never wait on any of this.

The flow, setpoint and modulation are averaged over the last ``AVERAGE_S`` so the class does not
flicker with the burner's own swings; without them classes 1 and 2 are not judged. Samples taken
while the tank charges, or while the CH setpoint asks for no heat, are left out: the flow then
reads the tank's water, which reaches any setpoint by itself (I16.1). Each class's runs are
counted once per run (``tally``).

**The why** (I16.2): when a class comes on, ``long_run_why`` takes what the rule saw — its
numbers, the water's means, each room and how it stood, the windows pausing — for the journal's
entry; never at any other look. I20.4: a room the class names whose humidity rose by more than
``HUMIDITY_RISE_PCT`` within ``HUMIDITY_RISE_S`` is named in the why, as a hint only — cooking, a
bath, drying or airing may be at play; nothing of the judgement reads it. Every value provisional
(K4); G11's in
``docs/en/development/plans/plan-g11-comfort.md`` E, I16.1's beside them here.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from statistics import fmean

from .critical_zone import BACK_K
from .readings import READING_TOLERANCE_K
from .why import WATER_OF, Fact, Row, Unit, Why, bounded

HOUR = 3600.0
LONG_RUN_S = 3 * HOUR  # a run this long is judged; a radiator room's window
# I16.1: an underfloor room's window — the plugin's own choice: a floor answers slowly (I13.8's
# sources: building time constants of 1.9 to 94 h, Kull et al. 2017).
# A longer window, not a rate test: readings come in steps of 0.1 K, so a rate over a few hours is
# too coarse to read (one step in 3 h is 0.033 K/h, the next doubles it); over 6 h the same 0.2 K
# bar sees a floor rising slowly but steadily.
UNDERFLOOR_RUN_S = 6 * HOUR
GAP_S = 30 * 60.0  # the flame off longer ends a run: a boiler cycling keeps it (K4, F10)
NOT_RISING_K = 0.2  # a room rising less over its window is not warming: above sensor noise
HOLDING_K = 1.0  # the flow this close under its setpoint has reached it; further below on average
# at the burner's top: the power limit
HIGH_MODULATION = 90.0  # percent: the burner near its top
TOO_HOT_K = 0.3  # every room this far over its setpoint ... (``SHORT_K``'s mirror)
TOO_HOT_S = HOUR  # ... this long: the water too hot
AVERAGE_S = 30 * 60.0  # the flow, setpoint and modulation averaged over this long
SAMPLE_S = 5 * 60.0  # a room's temperature kept this often
# I16.1: a window open longer than this pauses "the water too cool" — the plugin's reading of the
# published airing advice: the German Environment Agency (Umweltbundesamt) advises burst airing of
# about 5 min in cold weather, 5–10 min for a bedroom, a kitchen or a bathroom
# (research/2026-12-01-airing-threshold.md); a longer opening is no ordinary airing.
WINDOW_PAUSE_S = 10 * 60.0
# I16.1: how long after a window closes the pause, and the room's own leaving out, hold at most
# while the room is not back — the plugin's own choice: a radiator room is back within the hour.
# A floor answers slowly: a cooled room over a conventional screed floor is back after about 4.6 h
# with water of 35 °C and about 2 h with 55 °C (Klemke, Saeb Gilani, Kriegel, CLIMA 2016, Fig. 4),
# and 6 h covers the slowest of them.
WINDOW_HOLD_S = HOUR
UNDERFLOOR_WINDOW_HOLD_S = 6 * HOUR
# I20.4: a room's humidity rising by more than this, in points of relative humidity, within
# ``HUMIDITY_RISE_S`` is named in the why. No source gives a threshold for a quick rise; this is
# twice the widest accuracy the makers of common room sensors publish (±3 % RH, Aqara's
# WSDCGQ11LM; Sensirion's SHT30 and SHT40, in many Zigbee sensors, ±2 and ±1.8 % RH typical):
# two readings may each be off by that much (the owner's rule of 2026-12-06,
# research/2026-12-06-i20-4-humidity-sensor-accuracy.md).
HUMIDITY_RISE_PCT = 6.0
HUMIDITY_RISE_S = HOUR
# I20.3: the cause named holds for the run until the rule has found another cause for this long
# without a break — an off-delay, its timer starting again whenever the cause named comes back.
# Nothing found ends it at once: no source gives a delay before an alarm clears.
# ASHRAE Guideline 36-2018, addendum y (2021), §5.21.11: a fault condition must persist for its
# AlarmDelay, 30 min by default, before it is reported — "to suppress false alarms"; Siemens,
# "Alarm management" white paper on ISA-18.2 (2021), p. 8: an off-delay turns a chattering alarm
# into one alarm.
CAUSE_HOLD_S = 30 * 60.0

type Samples = tuple[tuple[float, float], ...]  # (time, °C), oldest first
type WaterSample = tuple[float, float | None, float | None, float | None, bool]


class LongRunClass(StrEnum):
    POWER_LIMIT = "power_limit"  # a warning
    WATER_TOO_COOL = "water_too_cool"  # information
    ROOM_NOT_WARMING = "room_not_warming"  # information (I16.1): the room's, not the curve's
    WATER_TOO_HOT = "water_too_hot"  # information


@dataclass(frozen=True, slots=True)
class RoomLook:
    """One room now: its temperature and setpoint; whether it is short — fully open and short by
    the comfort correction's own rule; its window open (VT holding it off for one, VT's automatic
    detection, or the window sensor VT names), and since when where its sensor tells
    (``window_since``: the sensor's last change); whether it is heated by an underfloor loop; and
    whether it is ``judged`` — heating, known and its temperature trusted. A room not judged is
    watched for its window only."""

    zone_id: str
    temperature: float | None
    target: float | None
    short: bool
    window_open: bool = False
    window_since: float | None = None
    underfloor: bool = False
    judged: bool = True
    demand: float | None = None  # how hard its own controller works, 0 to 1: for the why only
    humidity: float | None = None  # I20.4: its relative humidity, %: for the why only


@dataclass(frozen=True, slots=True)
class RoomWatch:
    """What the rule keeps of one room from look to look, across runs (I16.1): its last known
    temperature and target; since when it warms back after its target was raised; its window
    open since ``open_since``, or closed at ``closed_at`` while the room is not back near
    ``before``, its temperature before the opening; whether this opening lasted longer than
    ``WINDOW_PAUSE_S``; whether it is short now, and the other rooms whose window was open or in
    its hold when it fell short, while that lasts (``neighbours``)."""

    temperature: float | None = None
    target: float | None = None
    raised_at: float | None = None
    open_since: float | None = None
    before: float | None = None
    closed_at: float | None = None
    long_open: bool = False
    short: bool = False
    neighbours: tuple[str, ...] = ()

    @property
    def neighbour(self) -> bool:
        """Perhaps a neighbour's window: it fell short while another room's window was open or
        in its hold, and that room's hold has not ended."""
        return bool(self.neighbours)

    @property
    def window(self) -> bool:
        """Its window open, or closed and the room still in its hold."""
        return self.open_since is not None or self.closed_at is not None

    @property
    def pausing(self) -> bool:
        """Its window pauses "the water too cool": open longer than ``WINDOW_PAUSE_S``, or in the
        hold after such an opening."""
        return self.window and self.long_open

    @property
    def left_out(self) -> bool:
        """Not judged for now: its window open or in its hold, or warming back after a raise."""
        return self.window or self.raised_at is not None


@dataclass(frozen=True, slots=True)
class LongRun:
    """A run of burning: since when, since when the flame has been on without a break (``None``
    while it is off), when it was last seen on, each judged room's temperatures every
    ``SAMPLE_S`` over its window, the water's last ``AVERAGE_S`` — (time, flow, setpoint,
    modulation, counted: the flame on for the rooms) — since when every room has been too warm,
    the class named now with the rooms it names, the classes this run has counted, the rooms'
    watch (kept across runs), when the rule last looked, since when the rule has found
    another class than the one named without a break (I20.3), and — I20.4, for the why
    only — each judged room's humidity every ``SAMPLE_S`` over the last ``HUMIDITY_RISE_S``.
    ``group`` (W32): whose water the run is of, where the house has more than one.
    ``held_s`` (W61): how long the plugin itself kept wanted heat back in this run, in all."""

    burning_since: float | None = None
    flame_since: float | None = None
    flame_seen: float | None = None
    rooms: tuple[tuple[str, Samples], ...] = ()
    water: tuple[WaterSample, ...] = ()
    hot_since: float | None = None
    found: LongRunClass | None = None
    rooms_named: tuple[str, ...] = ()
    counted: frozenset[LongRunClass] = frozenset()
    watch: tuple[tuple[str, RoomWatch], ...] = ()
    looked_at: float | None = None
    humidity: tuple[tuple[str, Samples], ...] = ()
    differs_since: float | None = None
    group: str | None = None
    held_s: float = 0.0

    @property
    def burning_s(self) -> float | None:
        """How long this run has lasted, its gaps included, at its last look."""
        if self.burning_since is None or not self.water:
            return None
        return self.water[-1][0] - self.burning_since

    @property
    def paused_by(self) -> tuple[str, ...]:
        """The rooms whose window pauses "the water too cool" now."""
        return tuple(zone for zone, watch in self.watch if watch.pausing)

    @property
    def neighbour_window(self) -> tuple[str, ...]:
        """The rooms named that fell short while another room's window was open or in its hold:
        perhaps a neighbour's window."""
        tagged = {zone for zone, watch in self.watch if watch.neighbour}
        return tuple(zone for zone in self.rooms_named if zone in tagged)


def asks_for_heat(
    vt_called: bool | None, setpoint: float | None, targets: Iterable[float | None]
) -> bool | None:
    """Whether anything asks the boiler for heat for the rooms now (I16.1): ``False`` when VT's
    central boiler does not call (its helper off), or the CH setpoint is no warmer than the
    warmest room's target; ``True`` when one of them is known and neither says so; ``None``
    when neither is known. The boiler's own "CH active" is not read: on many boilers (an
    OpenTherm gateway's) it follows the burner and falls at every flame-off, which would end
    every run at every pause — a boiler cycling under a standing request is the same case
    (F10)."""
    if vt_called is False or _no_request(setpoint, targets):
        return False
    if vt_called is None and (setpoint is None or not _known(targets)):
        return None
    return True


def _known(targets: Iterable[float | None]) -> list[float]:
    return [target for target in targets if target is not None]


def _no_request(setpoint: float | None, targets: Iterable[float | None]) -> bool:
    """The CH setpoint asks for no heat: no warmer than the warmest room's target."""
    known = _known(targets)
    return setpoint is not None and bool(known) and setpoint <= max(known) + READING_TOLERANCE_K


def window_of(room: RoomLook) -> float:
    """The room's judging window: ``UNDERFLOOR_RUN_S`` for an underfloor room."""
    return UNDERFLOOR_RUN_S if room.underfloor else LONG_RUN_S


def follow_long_run(
    state: LongRun,
    now: float,
    flame: bool | None,
    flow: float | None,
    setpoint: float | None,
    modulation: float | None,
    rooms: Sequence[RoomLook],
    asking: bool | None = None,
    hot_water: bool | None = None,
    group: str | None = None,
    held: bool = False,
) -> LongRun:
    """One look. The rooms' windows and targets are followed at every look; the flame unknown
    ends the run, and the flame off while nothing asks for heat (``asking`` false), or for more
    than ``GAP_S`` since it was last seen on; a moment before the last look (the wall clock set
    back) starts it again. ``hot_water``: the tank charging now. ``group`` (W32): whose water is
    judged now, the other rooms not ``judged``; another group's water is another run. ``held``
    (W61): the plugin keeps wanted heat back now — with the flame off, nobody asking does not end
    the run, and the time since the last look is neither part of its length nor of its gap; more
    than ``GAP_S`` of it in one run ends the run."""
    if group != state.group or (state.looked_at is not None and now < state.looked_at):
        state = LongRun(watch=state.watch)
    kept = dict(state.watch)
    watch = _watch_rooms(kept, now, rooms)
    raised = {room.zone_id for room in rooms if _raised(kept.get(room.zone_id), room)}
    watched = tuple(sorted(watch.items()))
    idle = LongRun(watch=watched, looked_at=now, group=group)
    if flame is None:
        return idle
    since = now if state.burning_since is None else state.burning_since
    seen, held_s = state.flame_seen, state.held_s
    if held and not flame and seen is not None and state.looked_at is not None:
        step = now - state.looked_at
        since, seen, held_s = since + step, seen + step, held_s + step
        if held_s > GAP_S:
            return idle
    elif not flame and asking is False:
        return idle
    if not flame and (seen is None or now - seen > GAP_S):
        return idle
    flame_since: float | None = None
    if flame:
        flame_since = now if state.flame_since is None else state.flame_since
        seen = now
    targets = [room.target for room in rooms]
    for_rooms = flame and hot_water is not True and not _no_request(setpoint, targets)
    water = (
        *(w for w in state.water if now - w[0] <= AVERAGE_S),
        (now, flow, setpoint, modulation, for_rooms),
    )
    samples_before = dict(state.rooms)
    samples = {
        room.zone_id: _sampled(
            () if room.zone_id in raised else samples_before.get(room.zone_id, ()),
            now,
            room.temperature,
            window_of(room) + SAMPLE_S,
        )
        for room in rooms
        if room.judged
    }
    judged = [room for room in rooms if room.judged and not watch[room.zone_id].left_out]
    hot = bool(judged) and all(_over(room) for room in judged)
    hot_since = (now if state.hot_since is None else state.hot_since) if hot else None
    found: LongRunClass | None = None
    named: tuple[str, ...] = ()
    differs_since: float | None = None
    if now - since >= LONG_RUN_S:
        unbroken = flame_since is not None and now - flame_since >= LONG_RUN_S
        classed = _classify(now, water, hot_since, judged, samples, unbroken, watch)
        found, named, differs_since = _held(state, now, *classed)
    counted = state.counted if found is None else state.counted | {found}
    return LongRun(
        since,
        flame_since,
        seen,
        tuple(sorted(samples.items())),
        water,
        hot_since,
        found,
        named,
        counted,
        watched,
        now,
        humidity=_humidity_kept(state, now, rooms),
        differs_since=differs_since,
        group=group,
        held_s=held_s,
    )


def _held(
    state: LongRun, now: float, found: LongRunClass | None, named: tuple[str, ...]
) -> tuple[LongRunClass | None, tuple[str, ...], float | None]:
    """I20.3: the class named, its rooms, and since when the rule has found another class.
    Nothing named yet: what the rule finds is named at once. The class named found again: it
    stays, with the rooms it names now. Nothing found: it ends at once. Another class found: the
    class named stays, with its rooms, until the rule has found a class other than it for
    ``CAUSE_HOLD_S`` without a break; then what the rule finds at that look replaces it."""
    shown = state.found
    if shown is None or found is None or found is shown:
        return found, named, None
    since = now if state.differs_since is None else state.differs_since
    if now - since >= CAUSE_HOLD_S:
        return found, named, None
    return shown, state.rooms_named, since


def _raised(watch: RoomWatch | None, room: RoomLook) -> bool:
    """The room's target rose since the last look."""
    return (
        watch is not None
        and watch.target is not None
        and room.target is not None
        and room.target > watch.target + READING_TOLERANCE_K
    )


def _not_after(moment: float | None, now: float) -> float | None:
    """A moment kept, never after now: a clock set back counts from now (C9)."""
    return None if moment is None else min(moment, now)


def _watch_rooms(
    kept: Mapping[str, RoomWatch], now: float, rooms: Sequence[RoomLook]
) -> dict[str, RoomWatch]:
    """Each room's window and target after a look, then whether it fell short while another
    room's window was open or in its hold: a room that falls short now is tagged by the rooms
    whose window is open or held now, and keeps its tag while it stays short and one of them is
    still open or held — a room no longer handed over has ended its hold."""
    own = {room.zone_id: _watch_room(kept.get(room.zone_id), now, room) for room in rooms}
    windows = {zone for zone, watch in own.items() if watch.window}
    result: dict[str, RoomWatch] = {}
    for room in rooms:
        watch = own[room.zone_id]
        if not room.short:
            watch = replace(watch, short=False, neighbours=())
        elif not watch.short:  # it falls short now
            others = tuple(sorted(windows - {room.zone_id}))
            watch = replace(watch, short=True, neighbours=others)
        else:
            still = tuple(zone for zone in watch.neighbours if zone in windows)
            watch = replace(watch, neighbours=still)
        result[room.zone_id] = watch
    return result


def _watch_room(watch: RoomWatch | None, now: float, room: RoomLook) -> RoomWatch:
    """One room's target and window after a look."""
    watch = watch or RoomWatch()
    temperature = room.temperature
    target = room.target if room.target is not None else watch.target
    raised_at = now if _raised(watch, room) else _not_after(watch.raised_at, now)
    if raised_at is not None and (
        now - raised_at >= window_of(room) or _reached(temperature, target)
    ):
        raised_at = None
    open_since = _not_after(watch.open_since, now)
    closed_at = _not_after(watch.closed_at, now)
    before, long_open = watch.before, watch.long_open
    if room.window_open:
        if open_since is None:
            if closed_at is None:  # a new opening: the temperature before it
                before = watch.temperature if watch.temperature is not None else temperature
            open_since = now
        if room.window_since is not None and room.window_since <= now:
            open_since = room.window_since  # the sensor's last change
        closed_at = None
        long_open = long_open or now - open_since > WINDOW_PAUSE_S
    elif open_since is not None:
        open_since, closed_at = None, now
    hold = UNDERFLOOR_WINDOW_HOLD_S if room.underfloor else WINDOW_HOLD_S
    if closed_at is not None and (now - closed_at >= hold or _back(temperature, before)):
        closed_at, before, long_open = None, None, False
    return replace(
        watch,
        temperature=temperature if temperature is not None else watch.temperature,
        target=target,
        raised_at=raised_at,
        open_since=open_since,
        before=before,
        closed_at=closed_at,
        long_open=long_open,
    )


def _reached(temperature: float | None, target: float | None) -> bool:
    """At its target, as read."""
    return (
        temperature is not None
        and target is not None
        and target - temperature <= READING_TOLERANCE_K
    )


def _back(temperature: float | None, before: float | None) -> bool:
    """Back near its temperature before the window opened: less than ``BACK_K`` under it, as
    the window rule reads "back" (``core.critical_zone``)."""
    return (
        temperature is not None
        and before is not None
        and before - temperature < BACK_K - READING_TOLERANCE_K
    )


def _sampled(samples: Samples, now: float, temperature: float | None, keep_s: float) -> Samples:
    kept = tuple(s for s in samples if now - s[0] <= keep_s)
    if temperature is None or (kept and now - kept[-1][0] < SAMPLE_S):
        return kept
    return (*kept, (now, temperature))


def _over(room: RoomLook) -> bool:
    return (
        room.temperature is not None
        and room.target is not None
        and room.temperature - room.target >= TOO_HOT_K - READING_TOLERANCE_K
    )


def _rise(samples: Samples, now: float, room: RoomLook) -> float | None:
    """How much it rose since about its window ago; ``None``: not known."""
    old = [value for t, value in samples if now - t >= window_of(room) - SAMPLE_S]
    if not old or room.temperature is None:
        return None
    return room.temperature - old[0]


def _not_rising(samples: Samples, now: float, room: RoomLook) -> bool | None:
    """Rose less than ``NOT_RISING_K`` since about its window ago; ``None``: not known."""
    rise = _rise(samples, now, room)
    return None if rise is None else rise < NOT_RISING_K - READING_TOLERANCE_K


def _humidity_kept(
    state: LongRun, now: float, rooms: Sequence[RoomLook]
) -> tuple[tuple[str, Samples], ...]:
    """I20.4: each judged room's humidity every ``SAMPLE_S`` over the last ``HUMIDITY_RISE_S``;
    nothing for a room that gives none."""
    before = dict(state.humidity)
    kept = {
        room.zone_id: _sampled(before.get(room.zone_id, ()), now, room.humidity, HUMIDITY_RISE_S)
        for room in rooms
        if room.judged
    }
    return tuple(sorted((zone, samples) for zone, samples in kept.items() if samples))


def _humidity_rise(samples: Samples, now: float, current: float | None) -> float | None:
    """I20.4: the largest rise of a room's humidity, in points, from one reading to a later one
    within the last ``HUMIDITY_RISE_S`` — the reading now (``current``) last; ``None`` with
    fewer than two readings. A rise that falls back (a bath, then airing) still counts."""
    values = [value for t, value in samples if now - t <= HUMIDITY_RISE_S]
    if current is not None:
        values.append(current)
    if len(values) < 2:
        return None
    lowest, largest = values[0], values[1] - values[0]
    for value in values[1:]:
        largest = max(largest, value - lowest)
        lowest = min(lowest, value)
    return largest


def _humidity_facts(run: LongRun, now: float, rooms: Sequence[RoomLook]) -> list[Fact]:
    """I20.4: the rooms the class names whose humidity rose by more than ``HUMIDITY_RISE_PCT``
    within the hour, with the rule's figure; nothing where none did."""
    kept, current = dict(run.humidity), {room.zone_id: room.humidity for room in rooms}
    rose = tuple(
        zone
        for zone in run.rooms_named
        if (rise := _humidity_rise(kept.get(zone, ()), now, current.get(zone))) is not None
        and rise > HUMIDITY_RISE_PCT + READING_TOLERANCE_K  # as read
    )
    if not rose:
        return []
    return [
        Fact("humidity_rose", rose, Unit.ROWS),
        Fact("rule_humidity_rise", HUMIDITY_RISE_PCT, Unit.PERCENT),
    ]


@dataclass(frozen=True, slots=True)
class _Water:
    """The water's last ``AVERAGE_S`` while the flame burnt for the rooms: the setpoint minus the
    flow at each look (``gaps``) and the modulation's."""

    flows: tuple[float, ...]
    setpoints: tuple[float, ...]
    gaps: tuple[float, ...]
    levels: tuple[float, ...]


def _water(water: Sequence[WaterSample]) -> _Water:
    burning = [w for w in water if w[4]]
    return _Water(
        tuple(flow for _t, flow, _sp, _m, _on in burning if flow is not None),
        tuple(sp for _t, _f, sp, _m, _on in burning if sp is not None),
        tuple(
            sp - flow for _t, flow, sp, _m, _on in burning if flow is not None and sp is not None
        ),
        tuple(m for _t, _f, _s, m, _on in burning if m is not None),
    )


def _classify(
    now: float,
    water: Sequence[WaterSample],
    hot_since: float | None,
    judged: Sequence[RoomLook],
    samples: Mapping[str, Samples],
    unbroken: bool,
    watch: Mapping[str, RoomWatch],
) -> tuple[LongRunClass | None, tuple[str, ...]]:
    """``judged``: the rooms judged now, none left out; ``unbroken``: the flame on without a
    break for ``LONG_RUN_S``."""
    rising = {
        room.zone_id: _not_rising(samples.get(room.zone_id, ()), now, room)
        for room in judged
        if room.short
    }
    short = tuple(sorted(zone for zone, not_rising in rising.items() if not_rising))
    told = len(judged) - sum(1 for not_rising in rising.values() if not_rising is None)
    means = _water(water)
    gaps, levels = means.gaps, means.levels
    if short and gaps:
        if unbroken:  # the flame on without a break: the power limit can be told
            level = fmean(levels) if levels else None
            high = level is not None and level >= HIGH_MODULATION
            if fmean(gaps) > HOLDING_K + READING_TOLERANCE_K and high:
                return LongRunClass.POWER_LIMIT, short
        if min(gaps) <= HOLDING_K + READING_TOLERANCE_K:  # having reached its setpoint
            curve = tuple(zone for zone in short if not watch[zone].neighbour)
            if len(curve) > 1 or 2 * len(curve) > told:  # spread over the house
                if any(room.pausing for room in watch.values()):
                    return None, ()  # a window pauses the judgement
                return LongRunClass.WATER_TOO_COOL, curve
            return LongRunClass.ROOM_NOT_WARMING, short
    if hot_since is not None and now - hot_since >= TOO_HOT_S:
        return LongRunClass.WATER_TOO_HOT, tuple(sorted(room.zone_id for room in judged))
    return None, ()


def tally(
    totals: Mapping[str, float], before: LongRun, after: LongRun, step_s: float
) -> dict[str, float]:
    """The kept counts for 0.4's tuning: each class's runs, counted once per run of burning —
    a class that goes and comes back within one run counts once (I16.1) —, and its hours,
    ``step_s`` at a time while it holds."""
    result = dict(totals)
    same_run = after.burning_since is not None and after.burning_since == before.burning_since
    for found in sorted(after.counted - (before.counted if same_run else frozenset())):
        runs = f"{found.value}_runs"
        result[runs] = result.get(runs, 0) + 1
    if after.found is None:
        return result
    hours = f"{after.found.value}_hours"
    result[hours] = result.get(hours, 0.0) + max(0.0, step_s) / HOUR
    return result


class RoomStatus(StrEnum):
    """How a room stood at the judgement (I16.2): counted, or left out and why."""

    SHORT_NOT_WARMING = "short_not_warming"
    SHORT_WARMING = "short_warming"
    SHORT = "short"  # short, its rise not known yet
    NEIGHBOUR_WINDOW = "neighbour_window"  # short while a neighbour's window was open or held
    FINE = "fine"
    TOO_WARM = "too_warm"
    WINDOW = "window"
    WINDOW_PAUSING = "window_pausing"
    WINDOW_HOLD = "window_hold"
    WINDOW_HOLD_PAUSING = "window_hold_pausing"
    RAISED = "raised"
    NOT_TRUSTED = "not_trusted"


def _status(room: RoomLook, watch: RoomWatch, rise: float | None) -> RoomStatus:
    if watch.open_since is not None:
        return RoomStatus.WINDOW_PAUSING if watch.long_open else RoomStatus.WINDOW
    if watch.closed_at is not None:
        return RoomStatus.WINDOW_HOLD_PAUSING if watch.long_open else RoomStatus.WINDOW_HOLD
    if watch.raised_at is not None:
        return RoomStatus.RAISED
    if not room.judged or room.temperature is None:
        return RoomStatus.NOT_TRUSTED
    if room.short:
        if watch.neighbour:
            return RoomStatus.NEIGHBOUR_WINDOW
        if rise is None:
            return RoomStatus.SHORT
        warming = rise >= NOT_RISING_K - READING_TOLERANCE_K
        return RoomStatus.SHORT_WARMING if warming else RoomStatus.SHORT_NOT_WARMING
    return RoomStatus.TOO_WARM if _over(room) else RoomStatus.FINE


_LEFT_OUT = frozenset(
    {
        RoomStatus.WINDOW,
        RoomStatus.WINDOW_PAUSING,
        RoomStatus.WINDOW_HOLD,
        RoomStatus.WINDOW_HOLD_PAUSING,
        RoomStatus.RAISED,
        RoomStatus.NOT_TRUSTED,
    }
)


def long_run_why(
    run: LongRun,
    rooms: Sequence[RoomLook],
    names: Mapping[str, str],
    emitters: Mapping[str, str],
    outdoor: float | None,
    quiet: Mapping[str, float | None] | None = None,
    water_of: str | None = None,
) -> Why | None:
    """The evidence of the class found at the run's last look (I16.2), taken when it comes on:
    the class and the rule's own numbers, the run's start and length, the outdoor, the 30-min
    means of the flow, its setpoint and the modulation the rule used, the windows that pause
    "the water too cool"; and each room of that look (``rooms``) — its name, emitter, deficit,
    demand, rise over its window and how it stood — the rooms the class names first, then those
    counted, then those left out. I20.7: the rooms whose thermometer is quiet (``quiet``, by
    zone: how long ago VT last measured it, ``None`` where that cannot be told —
    ``core.quiet_thermometer``) named, each row with its age. ``water_of`` (W32): whose water it
    was, by name, where the house has more than one. ``None`` while nothing is found."""
    found, now = run.found, run.looked_at
    if found is None or now is None:
        return None
    means = _water(run.water)
    facts = [
        Fact("finding", found.value, Unit.CODE),
        *(() if water_of is None else (Fact(WATER_OF, water_of, Unit.CODE),)),
        Fact("run_start", run.burning_since, Unit.MOMENT),
        Fact("run_length", run.burning_s, Unit.DURATION),
        Fact("flame_on", None if run.flame_since is None else now - run.flame_since, Unit.DURATION),
        Fact("outdoor", outdoor, Unit.TEMPERATURE),
        Fact("flow_mean", _mean(means.flows), Unit.TEMPERATURE),
        Fact("setpoint_mean", _mean(means.setpoints), Unit.TEMPERATURE),
    ]
    if found is LongRunClass.POWER_LIMIT:
        facts.append(Fact("flow_under_mean", _mean(means.gaps), Unit.DIFFERENCE))
    elif found is not LongRunClass.WATER_TOO_HOT:
        closest = min(means.gaps) if means.gaps else None
        facts.append(Fact("flow_under_closest", closest, Unit.DIFFERENCE))
    facts += [
        Fact("modulation_mean", _mean(means.levels), Unit.PERCENT),
        Fact("rule_run", LONG_RUN_S, Unit.DURATION),
    ]
    if found is LongRunClass.WATER_TOO_HOT:
        facts += [
            Fact("hot_since", run.hot_since, Unit.MOMENT),
            Fact("rule_too_hot", TOO_HOT_K, Unit.DIFFERENCE),
            Fact("rule_too_hot_for", TOO_HOT_S, Unit.DURATION),
        ]
    else:
        facts += [
            Fact("rule_rise", NOT_RISING_K, Unit.DIFFERENCE),
            Fact("rule_reached", HOLDING_K, Unit.DIFFERENCE),
        ]
        if found is LongRunClass.POWER_LIMIT:
            facts.append(Fact("rule_modulation", HIGH_MODULATION, Unit.PERCENT))
    if run.paused_by:
        facts.append(Fact("paused_by", run.paused_by, Unit.ROWS))
    facts += _humidity_facts(run, now, rooms)
    quiet = quiet or {}
    rows = _room_rows(run, now, rooms, names, emitters, quiet)
    quiet_rows = tuple(row.key for row in rows if row.key in quiet)
    if quiet_rows:
        facts.append(Fact("quiet_thermometers", quiet_rows, Unit.ROWS))
    return bounded(Why(tuple(facts), rows))


def _room_rows(
    run: LongRun,
    now: float,
    rooms: Sequence[RoomLook],
    names: Mapping[str, str],
    emitters: Mapping[str, str],
    quiet: Mapping[str, float | None],
) -> tuple[Row, ...]:
    samples, watch = dict(run.rooms), dict(run.watch)
    named = {zone: k for k, zone in enumerate(run.rooms_named)}
    rows: list[tuple[tuple[int, int, str], Row]] = []
    for room in rooms:
        rise = _rise(samples.get(room.zone_id, ()), now, room)
        status = _status(room, watch.get(room.zone_id, RoomWatch()), rise)
        label = names.get(room.zone_id, room.zone_id)
        deficit = (
            None
            if room.temperature is None or room.target is None
            else room.target - room.temperature
        )
        told: tuple[Fact, ...] = (
            Fact("emitter", emitters.get(room.zone_id), Unit.CODE),
            Fact("deficit", deficit, Unit.DIFFERENCE),
            Fact("demand", None if room.demand is None else 100.0 * room.demand, Unit.PERCENT),
            Fact("rise", rise, Unit.DIFFERENCE),
            Fact("over", window_of(room), Unit.DURATION),
            Fact("status", status.value, Unit.CODE),
        )
        if room.zone_id in quiet:  # I20.7: its thermometer quiet, and since how long
            told += (Fact("last_measured", quiet[room.zone_id], Unit.DURATION),)
        row = Row(room.zone_id, label, told)
        group = 0 if room.zone_id in named else 2 if status in _LEFT_OUT else 1
        rows.append(((group, named.get(room.zone_id, 0), label), row))
    return tuple(row for _key, row in sorted(rows, key=lambda item: item[0]))


def _mean(values: Sequence[float]) -> float | None:
    return fmean(values) if values else None
