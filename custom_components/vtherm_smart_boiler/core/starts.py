"""Each heating start by its trigger, and the likely cause of frequent starts (I16.4, the owner's
decision 5 of 2026-12-01: "frequent starts can also come from a bad threshold set in VT; the
analyses and the alarms or warnings must take it into account"). Information only: nothing here
decides heating, which stays VT's (principle 12).

From the history the monitor keeps — the flame's burns, hot water (its own signal and the burns
found to heat it), the call for heat (VT's helper where its state is known, the rooms VT hands
over elsewhere: ``History.zone_calling``) and each room's demand — each heating start seen is:

- **VT called** (``CALL``): the call came on at most ``link_s`` before the flame (VT's activation
  delay more for the rooms' call, below), with no burn
  between — the call's first start. Kept: when the call came, how long it lasted, and the rooms
  calling from the call to the flame (a relay's room may pulse off again before the flame), each
  with its demand.
- **burner restart** (``RESTART``): the flame came back while the call held through the whole
  pause since the burn before — the boiler stopped on its own and lit again. Kept: the pause,
  and as the burn before stopped (a heating burn's), the flow over its setpoint and the
  modulation.
- **after hot water** (``HOT_WATER``): hot water ran — a tank charge, a draw — at most ``link_s``
  before the start, and the call did not come after it ended: heating took over from hot water.
- **not told** (``UNKNOWN``): none of these — the call or its start not known, a start without a
  call (the boiler's own frost protection, say), or a call that came longer before its first start
  than ``link_s``: the boiler waited for a reason of its own the plugin does not see.
- **after the interface's restart** (``INTERFACE_RESTART``, I22.19): the burn before was stopped
  by a restart of the boiler's interface, as control's restart indicator showed it
  (``core.interface_restart.made_the_stop``) — and VT's call did not come after it: the start
  that ends the stop it made, once control's commands went out again, whatever else would have
  been told. Kept: the pause. Home Assistant's own restarts are not looked at here.
- **after the plugin's hold** (``HOLD``, W61): the plugin kept wanted heat back for at least
  ``HOLD_TOLD_S`` without a break, let go after the burn before, and the flame came within
  ``link_s`` and VT's activation delay of that — VT waits its delay anew after the plugin's "no".
  The call seen then is the plugin's own doing, not VT's setting. Kept: the pause. A relay's
  opening right after such a hold belongs to it, however long: the hold lets go at its end. A
  shorter hold, with an opening after it or not, an idle one, or only a relay's opening tells
  nothing: the morning's first room, whose valve opens past the limit within two minutes, stays
  VT's call. The cut-off's holds are not meant (below).
- **after the least pause** (``PAUSE``, W4): the same, where the least pause after heating alone
  kept wanted heat waiting: something else than the plugin's limit had ended the burn before, and
  the rooms soon called again. Where the limit of open valves held in it too — ended the burn the
  pause follows, or went on after it — the start is ``HOLD``'s. Kept: the pause.

Where only rooms the user marked as too small to heat alone waited (W66), the start after it is the
other room's call, which ended the wait, not the limit letting go: it is told as with no hold.

Where the outdoor cut-off held heating off while VT called (W33-D14), no heat was asked: the call
is ``History.zone_calling``'s, which reads VT's call through ``History.heat_asked``, so those
spans start nothing and break no call held — the call comes back, and a start after it is VT's,
when the cut-off lets go.

Hot water is looked at first: a combi's heating start after a draw comes with the call held all
along, and the draw is what stopped the burner — after a hold of the plugin's only where hot water
ended after it. The interface's restart is looked at last: only VT's call, or the plugin's hold,
coming after the stop it made, keeps the start its own.

While control ran and heated (its recorded state ``heating`` or ``fallback``), VT's "off" shorter
than the hold control gives it (``core.controller.VT_OFF_HOLD_S``, I12.23, I17.1) did not end
the boiler's call — the boiler was never told to stop — so it does not break the call here either:
the flame coming back inside such an off, or after it, is the burner's own restart. Where control
did not run or did not heat, or its state is not recorded, every "off" ends the call. So does one
the plugin's own hold made or stood through: the boiler was told to stop.

``link_s`` — "shortly before" and "right after" — is the plugin's own choice: ``LINK_S``, 5 min.
A boiler waits out its anti-cycling time after a burn before it lights again — 3 min with most
makers, the frequent-starts alarm's own figure (``core.alarms``) — then needs the control's write,
its fan's purge and its ignition: 2 min for those (``LINK_MARGIN_S``). Where the user gives the
boiler's own anti-cycling time, that time and the same 2 min, never under 5 min. VT waits its
activation delay between the rooms reaching its threshold and its command, which switches its
helper (VT 10.6.5 ``feature_central_boiler_manager.py`` 255-256): where the rooms' call stands in
for the helper, "shortly before" is that delay (``delay_s``, where known; else 0) and ``link_s``;
the helper itself comes on once the delay is over, and is judged by ``link_s`` alone.

**The cause**, over a window (the alarm's hour or 3 h, the diagnosis's days): the trigger with
more than half of the starts (``DOMINANT_SHARE``: a majority, the plugin's choice) dominates;
none — ``MIXED``.

- VT's calls dominating: ``VT_SETUP`` where more than half of them were short calls from one or
  few rooms — a call shorter than the monitor's short burn (10 min: a start a call makes cannot
  burn longer than the call), from at most ``FEW_ROOMS`` rooms (2: "one or few", in the owner's
  words; the plugin's choice) — VT's thresholds let one or two rooms start the boiler for a few
  minutes; else ``VT_CALLS``: VT calls often, with more rooms or for longer.
- The burner's own restarts dominating: ``BOILER_MINIMUM`` where the boiler's lowest output is
  above what the house needs (the diagnosis's load figures: the outdoor above the temperature
  from which the house needs less than that output); ``WATER`` where it is not — the boiler could
  come down to the load, so the water gets above what the rooms take; ``RESTARTS`` where the load
  is not known: both. In a house with more than one water (W32) ``WATER`` says whose:
  ``WATER_MAIN_CURVE`` or ``WATER_OTHER`` (``whose_water``).
- Hot water dominating: ``HOT_WATER`` — nothing to change for heating. Not told: ``UNKNOWN``.
- The interface's restarts dominating (I22.19): ``INTERFACE_RESTARTS`` — the boiler's interface
  restarting again and again; nothing to change in VT or the boiler.
- The plugin's holds dominating (W61): ``HOLDS`` — the limit of open valves makes the starts, not
  VT and not the boiler. The least pause's (W4): ``PAUSES`` — heat is wanted again within the
  pause after most burns: the pause spreads the starts, it does not make them.

**The why** (I16.2): when the frequent-starts warning or alarm comes on, ``starts_why`` keeps the
window's starts with their triggers, the split and the cause, and what is known of it — for VT's
set-up its two thresholds as read (I16.3), its activation delay, and each room in the calls or
unable to call alone with its answer, its cycle and its minimal activation; for the restarts the
boiler's lowest output against the load and the water at the stops. Every value provisional (K4).
No Home Assistant imports.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from itertools import groupby
from statistics import fmean
from typing import Any

from .alarms import HOUR, SUSTAINED_S, Level
from .controller import VT_OFF_HOLD_S, ControlMode
from .cycles import ClassifiedBurn
from .history import HELD_WANTED, KEPT_BACK, History, HoldKind, holds_any
from .interface_restart import made_the_stop
from .metrics import CH_KINDS, DEFAULT_SHORT_BURN_S, DHW_KINDS
from .series import Segment, Series
from .signals import Signal
from .valve_guard import OPENING_MAX_MIN
from .water_source import DEVICE_WATER, MAIN_GROUP, ONE_WATER, HouseWaters
from .why import Fact, Row, Unit, Why, bounded
from .zone_call import CallAnswer, VtThresholds, ZoneCall, ZoneLoad

MIN = 60.0
LINK_S = 5 * MIN  # "shortly before" and "right after": the plugin's choice (above)
LINK_MARGIN_S = 2 * MIN  # the control's write, the fan's purge and the ignition
FEW_ROOMS = 2  # "one or few" rooms: the plugin's choice
# Control's states in which it holds VT's "off" (``core.controller.follow_vt``: the last step
# heated).
HOLDING = frozenset({ControlMode.HEATING, ControlMode.FALLBACK})
DOMINANT_SHARE = 0.5  # a trigger with more than this share of the starts dominates
HOLD_TOLD_S = 2 * MIN  # W61: wanted heat kept back this long makes the start after it (ours)


def link_window(anti_cycling_min: float | None) -> float:
    """``link_s``: ``LINK_S``, or with the boiler's own anti-cycling time given, that time and
    ``LINK_MARGIN_S`` — never under ``LINK_S``."""
    if anti_cycling_min is None:
        return LINK_S
    return max(LINK_S, max(0.0, anti_cycling_min) * MIN + LINK_MARGIN_S)


def alarm_window(level: Level | None) -> float | None:
    """The window the frequent-starts alarm judged at ``level``: the last hour for the alarm, the
    last 3 h for the warning; ``None`` while it is not raised."""
    if level is Level.ALARM:
        return HOUR
    if level is Level.WARNING:
        return SUSTAINED_S
    return None


class Trigger(StrEnum):
    CALL = "call"  # VT called the boiler shortly before
    RESTART = "restart"  # the burner lit again while VT kept calling
    HOT_WATER = "hot_water"  # right after hot water
    UNKNOWN = "unknown"  # not told
    INTERFACE_RESTART = "interface_restart"  # I22.19: after the boiler's interface restarted
    HOLD = "hold"  # W61: the plugin let go of wanted heat it had kept back
    PAUSE = "pause"  # W4: the least pause after heating, which kept wanted heat waiting, ended


@dataclass(frozen=True, slots=True)
class RoomAtCall:
    """A room calling as VT's call came, with its demand then (0 to 1; ``None``: not known)."""

    zone_id: str
    demand: float | None = None


@dataclass(frozen=True, slots=True)
class Start:
    """One heating start and its trigger, with what is kept of it (see the module)."""

    at: float
    trigger: Trigger
    call_at: float | None = None  # CALL: when the call came
    call_s: float | None = None  # CALL: how long it lasted; ``None`` while it lasts, or not known
    rooms: tuple[RoomAtCall, ...] = ()  # CALL: the rooms calling as it came
    pause_s: float | None = None  # RESTART, INTERFACE_RESTART, HOLD, PAUSE: since the burn
    flow_over_k: float | None = None  # RESTART: the flow over its setpoint as that burn stopped
    modulation: float | None = None  # RESTART: the modulation as it stopped, %
    hot_water_at: float | None = None  # HOT_WATER: when hot water ended

    @property
    def demand(self) -> float | None:
        """The calling rooms' mean demand, where any is known."""
        known = [room.demand for room in self.rooms if room.demand is not None]
        return fmean(known) if known else None

    def short_call(self, short_s: float = DEFAULT_SHORT_BURN_S, few: int = FEW_ROOMS) -> bool:
        """A call that ended within ``short_s``, from one to ``few`` rooms."""
        return (
            self.trigger is Trigger.CALL
            and self.call_s is not None
            and self.call_s < short_s
            and 1 <= len(self.rooms) <= few
        )


# --- the triggers -----------------------------------------------------------------------------


def classify_starts(
    history: History,
    burns: Sequence[ClassifiedBurn],
    start: float,
    end: float,
    link_s: float = LINK_S,
    until: float | None = None,
    delay_s: float | None = None,
) -> tuple[Start, ...]:
    """Each heating burn seen to start within ``[start, end)``, by its trigger; ``burns`` all the
    burns found around it — of every kind — so the burn before a start is known. ``until``: how
    far the history reaches (now; ``end`` by default): a call still on then has no length yet.
    ``delay_s``: VT's activation delay, where known — added to ``link_s`` for the rooms' call and
    after a hold of the plugin's."""
    horizon = max(end, end if until is None else until)
    ordered = sorted(burns, key=lambda b: b.burn.start)
    picked = [
        (index, b)
        for index, b in enumerate(ordered)
        if b.kind in CH_KINDS and b.burn.start_seen and start <= b.burn.start < end
    ]
    if not picked:
        return ()
    first = picked[0][0]
    delay = max(0.0, delay_s or 0.0)
    low = min(start, ordered[first - 1].burn.end if first > 0 else start) - link_s - delay
    context = _Context(history, ordered, low, horizon, link_s, delay)
    return tuple(context.start(index, b.burn.start) for index, b in picked)


def _hold_ends(parts: Iterable[Segment[str]]) -> list[tuple[float, Trigger]]:
    """W61: when each hold that tells the start after it let go, and as what: wanted heat kept
    back without a break, ``HELD_WANTED`` for ``HOLD_TOLD_S`` or more of it, a relay's opening
    after it its last part. ``PAUSE`` where it was the least pause after heating (W4) alone: no
    ``HELD`` in it, nor before it since the plugin last held nothing — the step at which the limit
    of open valves ended the burn, say, nobody wanting heat for a while after it.

    W66: the time rooms too small to heat alone waited (``SMALL``) never counts. A hold with such a
    wait in it is the limit's only where its ``HELD`` parts alone last ``HOLD_TOLD_S``: a step or
    two of it, as another room's valve opens, is that room's call. Else it is the least pause's
    where it ends in that, by the pause's own time, and tells nothing otherwise."""
    ends = []
    limit = False
    for kept, group in groupby(parts, lambda part: part.value in KEPT_BACK):
        hold = list(group)
        held = [part for part in hold if part.value in HELD_WANTED]
        if not kept:
            limit = limit and all(holds_any(part.value) for part in hold)
            continue
        of_limit = [part for part in held if part.value == HoldKind.HELD]
        by_limit = bool(of_limit)
        if any(part.value == HoldKind.SMALL for part in held):
            by_limit = sum(part.duration for part in of_limit) >= HOLD_TOLD_S
            if by_limit:
                held = of_limit
            elif held[-1].value == HoldKind.PAUSE:
                held = [part for part in held if part.value == HoldKind.PAUSE]
            else:
                continue
        limit = limit or by_limit
        if sum(part.duration for part in held) >= HOLD_TOLD_S:
            ends.append((hold[-1].end, Trigger.HOLD if limit else Trigger.PAUSE))
    return ends


class _Context:
    """What the triggers are read from, over ``[low, end)``: the call, hot water, the rooms."""

    def __init__(
        self,
        history: History,
        burns: Sequence[ClassifiedBurn],
        low: float,
        end: float,
        link_s: float,
        delay_s: float = 0.0,
    ) -> None:
        self.history = history
        self.delay_s = delay_s
        self.burns = burns
        self.low = low
        self.end = end
        self.link_s = link_s
        call = history.zone_calling(low, end)
        self.call = (
            None
            if call is None
            else held_through(
                call, history.control_state, low, end, history.outdoor_cutoff, history.held
            )
        )
        # From twice ``HOLD_TOLD_S`` and a relay's longest opening before ``low``: of a hold that
        # ended there enough is seen.
        reach = low - 2 * HOLD_TOLD_S - OPENING_MAX_MIN * MIN
        self.hold_ends = _hold_ends(history.own_holds(reach, end).segments(reach, end))
        self.dhw = history.signals.get(Signal.DHW_ACTIVE)
        self.flow = history.signals.get(Signal.FLOW)
        setpoint = history.signals.get(Signal.CH_SETPOINT)
        if setpoint is None and len(history.setpoint_read_back):
            setpoint = history.setpoint_read_back  # under control without the boiler's own
        self.setpoint = setpoint
        self.modulation = history.signals.get(Signal.MODULATION)
        self._rooms: dict[str, Series[bool]] | None = None

    def start(self, index: int, t: float) -> Start:
        before = self.burns[index - 1] if index > 0 else None
        told = self._told(t, before)
        if (
            told.trigger not in (Trigger.CALL, Trigger.HOLD, Trigger.PAUSE)
            and before is not None
            and made_the_stop(self.history.interface_restarts, before.burn.end)
        ):
            # I22.19: the start that ends the stop the interface's restart made.
            return Start(t, Trigger.INTERFACE_RESTART, pause_s=t - before.burn.end)
        return told

    def _told(self, t: float, before: ClassifiedBurn | None) -> Start:
        pause_from = None if before is None else before.burn.end
        hot = self._hot_water_end(t)
        let_go = self._hold_end(t, pause_from)
        if let_go is not None:
            ended, trigger = let_go
            if hot is not None and hot >= ended:
                return Start(t, Trigger.HOT_WATER, hot_water_at=hot)
            return Start(t, trigger, pause_s=None if pause_from is None else t - pause_from)
        call = self.call
        # VT's own helper comes on after VT's delay; the rooms' call, before it.
        helper = self.history.vt_called.value_at(t) is not None
        window = self.link_s + (0.0 if helper else self.delay_s)
        since = None if call is None else _on_since(call, t, pause_from, window)
        came = None if since is None or not since[1] else since[0]
        if hot is not None and (came is None or came <= hot):
            return Start(t, Trigger.HOT_WATER, hot_water_at=hot)
        if call is None or since is None:
            return Start(t, Trigger.UNKNOWN)
        on_from, seen = since
        if seen and t - on_from <= window and (pause_from is None or on_from >= pause_from):
            return self._called(call, t, on_from)
        if before is not None and on_from <= before.burn.end:
            return self._restarted(t, before)
        return Start(t, Trigger.UNKNOWN)

    def _hold_end(self, t: float, pause_from: float | None) -> tuple[float, Trigger] | None:
        """W61: when the plugin last let go of wanted heat it had kept back for ``HOLD_TOLD_S`` or
        more, and what held it last, within ``link_s`` and VT's activation delay before ``t`` and
        not before the burn before ended; ``None`` where it did not."""
        since = t - self.link_s - self.delay_s
        if pause_from is not None:
            since = max(since, pause_from)
        return max((hold for hold in self.hold_ends if since <= hold[0] <= t), default=None)

    def _called(self, call: Series[bool], t: float, came: float) -> Start:
        ended = _off_at(call, t, self.end)
        rooms = tuple(
            RoomAtCall(zone_id, self._demand(zone_id, moment))
            for zone_id, calling in self._calling().items()
            if (moment := _first_on(calling, came, t)) is not None
        )
        return Start(
            t,
            Trigger.CALL,
            call_at=came,
            call_s=None if ended is None else ended - came,
            rooms=rooms,
        )

    def _restarted(self, t: float, before: ClassifiedBurn) -> Start:
        stop = before.burn.end
        over = modulation = None
        if before.kind in CH_KINDS:
            flow = _just_before(self.flow, stop)
            setpoint = _just_before(self.setpoint, stop)
            over = None if flow is None or setpoint is None else flow - setpoint
            modulation = _just_before(self.modulation, stop)
        return Start(t, Trigger.RESTART, pause_s=t - stop, flow_over_k=over, modulation=modulation)

    def _hot_water_end(self, t: float) -> float | None:
        """When hot water last ran within ``link_s`` before ``t``: its signal, or a burn found to
        heat it; ``None`` where it did not."""
        low = t - self.link_s
        found: float | None = None
        if self.dhw is not None:
            if self.dhw.value_at(t) is True:
                return t
            for segment in self.dhw.segments(low, t):
                if segment.value is True:
                    found = segment.end
        for b in self.burns:
            if b.kind in DHW_KINDS and low <= b.burn.end <= t:
                found = b.burn.end if found is None else max(found, b.burn.end)
        return found

    def _calling(self) -> dict[str, Series[bool]]:
        if self._rooms is None:
            self._rooms = {
                zone_id: zone.calling_between(self.low, self.end)
                for zone_id, zone in sorted(self.history.zones.items())
                if len(zone.calling) or len(zone.valve_open) or len(zone.on_percent)
            }
        return self._rooms

    def _demand(self, zone_id: str, t: float) -> float | None:
        zone = self.history.zones[zone_id]
        valve = zone.valve_open.value_at(t)
        return valve if valve is not None else zone.on_percent.value_at(t)


def held_through(
    call: Series[bool],
    control: Series[str],
    start: float,
    end: float,
    cutoff: Series[bool] | None = None,
    holds: Series[str] | None = None,
) -> Series[bool]:
    """The call over ``[start, end)`` as the boiler got it (I17.1): an "off" between two "on"s,
    shorter than ``VT_OFF_HOLD_S``, that began while control's recorded state was one that holds
    it (``HOLDING``) did not end the call — it stays on through it. Every other stretch as it
    was; without control's state recorded, the call itself. W33-D14: not an "off" the outdoor
    cut-off (``cutoff``, true while it held) made — control did tell the boiler to stop then, and
    that "off" ends the call. W61: nor one that any hold of the plugin's (``holds``,
    ``History.held``) made or stood in."""
    if not len(control):
        return call
    parts = list(call.segments(start, end))
    held: Series[bool] = Series()
    for index, part in enumerate(parts):
        value = part.value
        if (
            value is False
            and 0 < index < len(parts) - 1
            and parts[index - 1].value is True
            and parts[index + 1].value is True
            and part.duration < VT_OFF_HOLD_S
            and control.value_before(part.start) in HOLDING
            and not _within(cutoff, part.start, part.end, lambda held: held is True)
            and not _within(holds, part.start, part.end, holds_any)
        ):
            value = True
        held.append(part.start, value)
    return held


def _within(
    series: Series[Any] | None, start: float, end: float, holds: Callable[[object], bool]
) -> bool:
    """Whether ``holds`` is true of the series at any moment of ``[start, end)``."""
    if series is None or not len(series):
        return False
    return any(holds(series.value_at(t)) for t in (start, *series.times_between(start, end)))


def _on_since(
    call: Series[bool], t: float, pause_from: float | None, link_s: float
) -> tuple[float, bool] | None:
    """The call on at ``t``: since when without a break, looked for back to the burn before or
    ``link_s`` (the window), whichever is earlier — and whether it was seen to come on then (off
    right before) rather than held from before that reach or after an unknown stretch. ``None``
    while the call is not on at ``t``."""
    if call.value_at(t) is not True:
        return None
    reach = t - link_s if pause_from is None else min(pause_from, t - link_s)
    since = t
    for segment in reversed(list(call.segments(reach, t))):
        if segment.value is not True:
            return since, segment.value is False
        since = segment.start
    return since, False


def _off_at(call: Series[bool], t: float, end: float) -> float | None:
    """When the call on at ``t`` went off; ``None`` while it lasts, or where it turned unknown."""
    for segment in call.segments(t, end):
        if segment.value is not True:
            return segment.start if segment.value is False else None
    return None


def _first_on(series: Series[bool], start: float, end: float) -> float | None:
    """The first moment within ``[start, end]`` the series is on; ``None`` where it never is."""
    for segment in series.segments(start, end):
        if segment.value is True:
            return segment.start
    return end if series.value_at(end) is True else None


def _just_before(series: Series[float] | None, t: float) -> float | None:
    """The value that held just before ``t``: as the flame went off, not after."""
    return None if series is None else series.value_before(t)


# --- the split and the cause ------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StartSplit:
    """The starts of a window by trigger, and of VT's calls the short ones from one or few
    rooms (``Start.short_call``); they add up across windows (a day's are kept)."""

    call: int = 0
    restart: int = 0
    hot_water: int = 0
    unknown: int = 0
    short_calls: int = 0
    interface_restart: int = 0  # I22.19: last, so a split built in order reads as before
    hold: int = 0  # W61: after the plugin's own holds; last, likewise
    pause: int = 0  # W4: after the least pause after heating; last, likewise

    @property
    def total(self) -> int:
        return (
            self.call
            + self.restart
            + self.hot_water
            + self.unknown
            + self.interface_restart
            + self.hold
            + self.pause
        )

    def __add__(self, other: StartSplit) -> StartSplit:
        return StartSplit(
            self.call + other.call,
            self.restart + other.restart,
            self.hot_water + other.hot_water,
            self.unknown + other.unknown,
            self.short_calls + other.short_calls,
            self.interface_restart + other.interface_restart,
            self.hold + other.hold,
            self.pause + other.pause,
        )

    def to_dict(self) -> dict[str, int]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StartSplit:
        """A kept split; raises ``KeyError``, ``TypeError`` or ``ValueError`` when broken. One
        kept before I22.19 has no interface restarts, one before W61 no holds, W4 no pauses."""
        return cls(
            int(data["call"]),
            int(data["restart"]),
            int(data["hot_water"]),
            int(data["unknown"]),
            int(data["short_calls"]),
            int(data.get("interface_restart", 0)),
            int(data.get("hold", 0)),
            int(data.get("pause", 0)),
        )


def split_starts(
    starts: Iterable[Start], short_s: float = DEFAULT_SHORT_BURN_S, few: int = FEW_ROOMS
) -> StartSplit:
    counts = dict.fromkeys(Trigger, 0)
    short = 0
    for found in starts:
        counts[found.trigger] += 1
        short += found.short_call(short_s, few)
    return StartSplit(
        counts[Trigger.CALL],
        counts[Trigger.RESTART],
        counts[Trigger.HOT_WATER],
        counts[Trigger.UNKNOWN],
        short,
        counts[Trigger.INTERFACE_RESTART],
        counts[Trigger.HOLD],
        counts[Trigger.PAUSE],
    )


class Cause(StrEnum):
    VT_SETUP = "vt_setup"  # short calls from one or few rooms: VT's thresholds, delay, cycle
    VT_CALLS = "vt_calls"  # VT calls often, with more rooms or for longer
    BOILER_MINIMUM = "boiler_minimum"  # the boiler's lowest output above the house's load
    WATER = "water"  # the water above what the rooms take
    # W32: the same in a house with more than one water: the main curve's, or not known to be.
    WATER_MAIN_CURVE = "water_main_curve"
    WATER_OTHER = "water_other"
    RESTARTS = "restarts"  # the burner's restarts, the load not known: either
    HOT_WATER = "hot_water"  # hot water: nothing to change for heating
    UNKNOWN = "unknown"  # the triggers not told
    MIXED = "mixed"  # no trigger dominates
    INTERFACE_RESTARTS = "interface_restarts"  # I22.19: the boiler's interface restarting
    HOLDS = "holds"  # W61: the plugin's own holds of wanted heat
    PAUSES = "pauses"  # W4: the least pause after heating, heat wanted again in it


def starts_cause(split: StartSplit, minimum_above_load: bool | None) -> Cause | None:
    """The likely cause of a window's starts (see the module); ``minimum_above_load``: whether
    the boiler's lowest output is above what the house needs — ``None`` where not known.
    ``None`` without starts."""
    total = split.total
    if total == 0:
        return None

    def dominates(count: int, of: int = total) -> bool:
        return count > DOMINANT_SHARE * of

    if dominates(split.call):
        return Cause.VT_SETUP if dominates(split.short_calls, split.call) else Cause.VT_CALLS
    if dominates(split.restart):
        if minimum_above_load is None:
            return Cause.RESTARTS
        return Cause.BOILER_MINIMUM if minimum_above_load else Cause.WATER
    if dominates(split.hot_water):
        return Cause.HOT_WATER
    if dominates(split.unknown):
        return Cause.UNKNOWN
    if dominates(split.interface_restart):
        return Cause.INTERFACE_RESTARTS
    if dominates(split.hold):
        return Cause.HOLDS
    if dominates(split.pause):
        return Cause.PAUSES
    return Cause.MIXED


def without_thresholds(cause: Cause | None) -> Cause | None:
    """The cause where VT's thresholds do not decide (Zone Boiler Demand is set up): ``VT_SETUP``,
    whose advice is to raise them, reads as ``VT_CALLS``; any other as it is."""
    return Cause.VT_CALLS if cause is Cause.VT_SETUP else cause


def whose_water(
    cause: Cause | None,
    starts: Sequence[Start],
    water: Series[tuple[str, ...]],
    waters: HouseWaters,
) -> Cause | None:
    """W32: ``WATER`` blames the curve, so it stands only where more than half of the ``starts``
    are restarts after a burn on one water, by whose it was as that burn stopped (``water``, the
    history's): the main curve's by its own cause in a house with more than one, the device's (or
    the house's one) as it is; ``WATER_OTHER`` elsewhere. Any other cause as it is."""
    if cause is not Cause.WATER:
        return cause
    stops = [s.at - (s.pause_s or 0.0) for s in starts if s.trigger is Trigger.RESTART]

    def dominates(holder: str) -> bool:
        given = sum(waters.given(water, holder, stop - 1.0, stop) for stop in stops)
        return given > DOMINANT_SHARE * len(starts)

    if dominates(MAIN_GROUP):
        return Cause.WATER_MAIN_CURVE if waters.several else Cause.WATER
    return Cause.WATER if waters.several and dominates(DEVICE_WATER) else Cause.WATER_OTHER


VT_CAUSES = frozenset({Cause.VT_SETUP, Cause.VT_CALLS})
RESTART_CAUSES = frozenset(
    {
        Cause.BOILER_MINIMUM,
        Cause.WATER,
        Cause.WATER_MAIN_CURVE,
        Cause.WATER_OTHER,
        Cause.RESTARTS,
    }
)


@dataclass(frozen=True, slots=True)
class BoilerLoad:
    """The boiler's lowest output (kW) against the house's load now: the outdoor temperature
    above which the house needs less than it (the diagnosis's crossover, from a trusted building
    model), and the outdoor temperature now — each where known."""

    min_power_kw: float | None = None
    crossover: float | None = None
    outdoor: float | None = None

    @property
    def minimum_above_load(self) -> bool | None:
        if self.crossover is None or self.outdoor is None:
            return None
        return self.outdoor > self.crossover


@dataclass(frozen=True, slots=True)
class StartsLook:
    """The starts of a window (the alarm's), split by trigger, with their cause."""

    window_s: float
    starts: tuple[Start, ...] = ()
    split: StartSplit = field(default_factory=StartSplit)
    cause: Cause | None = None


def look_at_starts(
    starts: Iterable[Start],
    now: float,
    window_s: float,
    minimum_above_load: bool | None,
    short_s: float = DEFAULT_SHORT_BURN_S,
    water: Series[tuple[str, ...]] | None = None,
    waters: HouseWaters = ONE_WATER,
) -> StartsLook:
    """The starts of the last ``window_s``; ``water``, ``waters``: whose water it was, and the
    house's (``whose_water``)."""
    within = tuple(found for found in starts if now - window_s <= found.at < now)
    split = split_starts(within, short_s)
    cause = starts_cause(split, minimum_above_load)
    cause = whose_water(cause, within, Series() if water is None else water, waters)
    return StartsLook(window_s, within, split, cause)


# --- the why ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class VtSetup:
    """What is known of VT's set-up: its two thresholds as read (I16.3), its activation delay in
    seconds, and each room's load (its cycle, its minimal activation) with its answer — can it
    call the boiler by itself — by its zone."""

    thresholds: VtThresholds = field(default_factory=VtThresholds)
    delay_s: float | None = None
    rooms: Mapping[str, tuple[ZoneLoad, ZoneCall]] = field(default_factory=dict)


def starts_why(
    starts: Sequence[Start],
    window_s: float,
    *,
    setup: VtSetup,
    load: BoilerLoad,
    names: Mapping[str, str],
    link_s: float = LINK_S,
    short_s: float = DEFAULT_SHORT_BURN_S,
    cause: Cause | None = None,
) -> Why | None:
    """The evidence when the frequent-starts warning or alarm comes on: ``starts`` — the starts of
    its ``window_s`` — split, their cause (``cause``, as the look named it, else the split's) and
    what is known of it, a row per room for VT's set-up, a row per start. ``None`` without
    starts."""
    split = split_starts(starts, short_s)
    if cause is None:
        cause = starts_cause(split, load.minimum_above_load)
    if cause is None:
        return None
    facts = [
        Fact("finding", cause.value, Unit.CODE),
        Fact("advice", cause.value, Unit.CODE),
        Fact("window", window_s, Unit.DURATION),
        Fact("starts", float(split.total), Unit.COUNT),
        Fact("by_call", float(split.call), Unit.COUNT),
        Fact("by_restart", float(split.restart), Unit.COUNT),
        Fact("by_hot_water", float(split.hot_water), Unit.COUNT),
        Fact("by_unknown", float(split.unknown), Unit.COUNT),
        Fact("by_interface_restart", float(split.interface_restart), Unit.COUNT),
        Fact("short_calls", float(split.short_calls), Unit.COUNT),
    ]
    if split.hold:  # W61: told only where there was one
        facts.append(Fact("by_hold", float(split.hold), Unit.COUNT))
    if split.pause:  # W4: likewise
        facts.append(Fact("by_pause", float(split.pause), Unit.COUNT))
    rows: tuple[Row, ...] = ()
    if cause in VT_CAUSES:
        thresholds = setup.thresholds
        devices = thresholds.devices
        facts += [
            Fact("vt_devices", None if devices is None else float(devices), Unit.COUNT),
            Fact("vt_power", thresholds.power_w, Unit.POWER),
            Fact("vt_delay", setup.delay_s, Unit.DURATION),
        ]
        rows = _room_rows(starts, setup, names, short_s)
    elif cause in RESTART_CAUSES:
        restarts = [found for found in starts if found.trigger is Trigger.RESTART]
        power = load.min_power_kw
        facts += [
            Fact("min_power", None if power is None else 1000.0 * power, Unit.POWER),
            Fact("crossover", load.crossover, Unit.TEMPERATURE),
            Fact("outdoor", load.outdoor, Unit.TEMPERATURE),
            Fact("stop_flow_over", _mean(r.flow_over_k for r in restarts), Unit.DIFFERENCE),
            Fact("stop_modulation", _mean(r.modulation for r in restarts), Unit.PERCENT),
        ]
    facts += [
        Fact("rule_link", link_s, Unit.DURATION),
        Fact("rule_short_call", short_s, Unit.DURATION),
        Fact("rule_few_rooms", float(FEW_ROOMS), Unit.COUNT),
        Fact("rule_dominant", 100.0 * DOMINANT_SHARE, Unit.PERCENT),
    ]
    return bounded(Why(tuple(facts), rows, starts=tuple(_start_row(s) for s in starts)))


def _mean(values: Iterable[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return fmean(known) if known else None


def _percent(share: float | None) -> float | None:
    return None if share is None else 100.0 * share


def _room_rows(
    starts: Sequence[Start], setup: VtSetup, names: Mapping[str, str], short_s: float
) -> tuple[Row, ...]:
    """A row per room in the window's calls, by how many it took part in, then per room that
    cannot call the boiler alone: how many calls, how many alone, its mean demand in them, its
    answer (I16.3), its cycle and its minimal activation."""
    calls: dict[str, list[float | None]] = {}
    alone: dict[str, int] = {}
    for found in starts:
        if found.trigger is not Trigger.CALL:
            continue
        for room in found.rooms:
            calls.setdefault(room.zone_id, []).append(room.demand)
            alone[room.zone_id] = alone.get(room.zone_id, 0) + (len(found.rooms) == 1)
    order = sorted(calls, key=lambda zone_id: (-len(calls[zone_id]), zone_id))
    order += sorted(
        zone_id
        for zone_id, (_load, call) in setup.rooms.items()
        if zone_id not in calls and call.answer is CallAnswer.NEVER
    )
    rows: list[Row] = []
    for zone_id in order:
        load, call = setup.rooms.get(zone_id, (None, None))
        rows.append(
            Row(
                zone_id,
                names.get(zone_id, zone_id),
                (
                    Fact("calls", float(len(calls.get(zone_id, ()))), Unit.COUNT),
                    Fact("alone", float(alone.get(zone_id, 0)), Unit.COUNT),
                    Fact("demand", _percent(_mean(calls.get(zone_id, ()))), Unit.PERCENT),
                    Fact("answer", None if call is None else call.answer.value, Unit.CODE),
                    Fact(
                        "from", None if call is None else _percent(call.from_demand), Unit.PERCENT
                    ),
                    Fact("cycle", None if load is None else load.cycle_s, Unit.DURATION),
                    Fact("min_on", None if load is None else load.min_on_s, Unit.DURATION),
                ),
            )
        )
    return tuple(rows)


_START_FACTS: Mapping[Trigger, Callable[[Start], tuple[Fact, ...]]] = {
    Trigger.CALL: lambda s: (
        Fact("call", s.call_s, Unit.DURATION),
        Fact("rooms", float(len(s.rooms)), Unit.COUNT),
        Fact("demand", _percent(s.demand), Unit.PERCENT),
    ),
    Trigger.RESTART: lambda s: (
        Fact("pause", s.pause_s, Unit.DURATION),
        Fact("flow_over", s.flow_over_k, Unit.DIFFERENCE),
        Fact("modulation", s.modulation, Unit.PERCENT),
    ),
    Trigger.HOT_WATER: lambda s: (
        Fact("after", None if s.hot_water_at is None else s.at - s.hot_water_at, Unit.DURATION),
    ),
    Trigger.UNKNOWN: lambda s: (),
    Trigger.INTERFACE_RESTART: lambda s: (Fact("pause", s.pause_s, Unit.DURATION),),
    Trigger.HOLD: lambda s: (Fact("pause", s.pause_s, Unit.DURATION),),
    Trigger.PAUSE: lambda s: (Fact("pause", s.pause_s, Unit.DURATION),),
}


def _start_row(found: Start) -> Row:
    """A start's row: its moment as its key; its trigger and what is kept of it."""
    head = (Fact("at", found.at, Unit.MOMENT), Fact("trigger", found.trigger.value, Unit.CODE))
    return Row(str(round(found.at)), "", head + _START_FACTS[found.trigger](found))
