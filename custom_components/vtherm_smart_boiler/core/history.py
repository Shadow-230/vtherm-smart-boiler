"""Recorded history of one installation: boiler signals, VT's call, the rooms and weather as
series.

Exported history, the simulator and live Home Assistant all produce this one container, so the
same core code analyses all three.

The rooms' history is the plugin's own (I12.7b, the user's decision of 2026-11-25): what it read
of each room through ``vtherm_api``, kept about eight days in a store of its own — never rebuilt
from the recorder's records of VT's climates. "Was the boiler called for heating" is VT's own
decision where the helper VT's central boiler switches is known (``vt_called``, the user's
entity, its recorder history allowed), the rooms elsewhere; a circuit run by other automation
asking for heat counts as a call too (I12.18, ``circuits_asking``). Where the outdoor cut-off held
heating off while VT called (W33, ``outdoor_cutoff``), VT's call was not heat asked of the boiler:
``History.heat_asked`` is the one place that says so, and the analyses of the boiler's pauses,
stops, starts and breaks read the call through it.

Where the plugin holds heating back it also tells VT "no" (W61), and VT's helper goes off by the
plugin's own word: "off" is then not "VT does not call". So the history keeps the holds
themselves, as ``held`` (``HoldKind``), the cut-off's among them, and ``heat_asked`` reads it too;
what a hold was, and whether it ended a burn, is told here for every analysis. Without the series,
or with nothing known in it, each analysis reads as it did before W61. ``rooms_to_stored`` and
``rooms_from_stored`` turn the rooms into the store's data and back: each series one line of
text, as Home Assistant writes its stores indented, one number per line otherwise.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import groupby, pairwise
from typing import Any

from .readings import ZONE_OPEN, ZoneState
from .series import Sample, Series, duration_where
from .signals import Signal

# The rooms' series in the store, in ``ZoneSeries.series`` order; the flags among them.
STORED_SERIES = ("temperature", "target", "heating_enabled", "calling", "on_percent", "valve_open")
_FLAGS = frozenset({"heating_enabled", "calling"})
STORED_DECIMALS = 3  # a temperature to a thousandth of a degree, an opening to 0.1 %
# W61: a burn was ended by the plugin's own hold where one began in it this long before the flame
# went out — the command's way and the boiler's own stop —, or this long after: the flame's report
# and the step that recorded the hold come in any order (ours, provisional).
HOLD_STOP_BEFORE_S = 120.0
HOLD_STOP_AFTER_S = 10.0
# W61: a hold beside the outdoor cut-off's shorter than this is none: read from the recorder, the
# edges of "Heating held" and of "Outdoor cut-off" lie a fraction of a second apart, in any order.
OWN_HOLD_LEAST_S = 1.0
# W61: neither heating nor keeping wanted heat back this long, and a hold after it is a new call:
# three of control's steps (10 s), as a hold that follows a burn's end comes within one or two.
QUIET_LEAST_S = 30.0
# Control's state with the boiler told not to heat: ``core.controller.ControlMode.IDLE``, which
# cannot be imported here (the controller reads ``core.off_hold``, and that this module).
CONTROL_IDLE = "idle"


class HoldKind(StrEnum):
    """What the plugin held back at a moment (W61, W33), as ``History.held`` keeps it."""

    NONE = "none"  # nothing held
    IDLE = "idle"  # held, and nobody wanted heat
    HELD = "held"  # held while heat was wanted
    OPENING = "opening"  # only a relay's opening is waited for (R12), heat wanted
    PAUSE = "pause"  # the least pause after heating kept wanted heat waiting (W4), to its end
    # W66: held while heat was wanted, by the marks of rooms too small to heat alone.
    SMALL = "small"
    # Held, as the recorder shows the sensor "Heating held": who wanted heat is not told there.
    SHOWN = "shown"
    SHOWN_PAUSE = "shown_pause"  # likewise, and its reason was the least pause (W4)
    SHOWN_SMALL = "shown_small"  # likewise, a room too small to heat alone waiting (W66)


# The holds as the recorder shows them, each with what it is where heat was wanted.
_SHOWN = {
    HoldKind.SHOWN: HoldKind.HELD,
    HoldKind.SHOWN_PAUSE: HoldKind.PAUSE,
    HoldKind.SHOWN_SMALL: HoldKind.SMALL,
}
# The holds of wanted heat that are no least pause: by the limit of open valves or the cut-off. Only
# what makes the next start tells the two apart (``core.starts``).
HELD_BY_LIMIT = frozenset({HoldKind.HELD, HoldKind.SMALL})
# The holds of wanted heat: the plugin's word against the call, not a part of every start.
HELD_WANTED = HELD_BY_LIMIT | {HoldKind.PAUSE}
# The kinds that kept wanted heat from the rooms. "Idle" kept none: nothing stopped for it.
KEPT_BACK = HELD_WANTED | {HoldKind.OPENING}


def hold_kind(
    held: bool | None, wanted: bool, opening: bool, pausing: bool = False, small: bool = False
) -> HoldKind | None:
    """The kind of one control step, the one place that makes it: ``held``, as "Heating held"
    shows it (``None``: not known); ``wanted``, whether anyone wanted heat
    (``ControlDecision.heat_wanted``); ``opening``, whether a relay's opening is waited for;
    ``pausing``, whether the least pause after heating runs — to its end, also in its last
    moments, when "Heating held" no longer shows it (R13). It comes before any other hold.
    ``small``, whether what holds is the marks of rooms too small to heat alone (W66)."""
    if held is None:
        return None
    if pausing:
        return HoldKind.PAUSE if wanted else HoldKind.IDLE
    if held and wanted:
        return HoldKind.SMALL if small else HoldKind.HELD
    if held:
        return HoldKind.IDLE
    return HoldKind.OPENING if opening and wanted else HoldKind.NONE


def _kind(value: object) -> HoldKind | None:
    """A value of ``History.held``; an unknown or foreign one is not known."""
    try:
        return HoldKind(value) if isinstance(value, str) else None
    except ValueError:
        return None


def holds_any(value: object) -> bool:
    """Whether a value of ``History.held`` is any hold, whoever wanted heat."""
    return _kind(value) not in (None, HoldKind.NONE)


def _keeps_back(value: object) -> bool:
    return _kind(value) in KEPT_BACK


def _is_true(value: object) -> bool:
    return value is True


def _stops_heat(before: object, after: object) -> bool:
    """Whether a hold of wanted heat that can end a burn begins as ``after`` follows ``before``.
    Never the least pause after heating (W4): it only follows a burn that something else ended,
    and the step that ended it is kept as that, the limit's hold among them."""
    return _keeps_back(after) and not _keeps_back(before) and _kind(after) is not HoldKind.PAUSE


def _without_slivers(holds: Series[str], start: float, end: float) -> Series[str]:
    """``holds`` over ``[start, end)``, each hold — any kinds, one right after the other — shorter
    than ``OWN_HOLD_LEAST_S`` as ``NONE``."""
    found: Series[str] = Series()
    for held, group in groupby(holds.segments(start, end), lambda part: holds_any(part.value)):
        parts = list(group)
        sliver = held and parts[-1].end - parts[0].start < OWN_HOLD_LEAST_S
        for part in parts:
            found.append(part.start, HoldKind.NONE if sliver else part.value)
    return found


@dataclass
class ZoneSeries:
    """One room over time, as the plugin read it from VT (fractions from 0 to 1 for on-percent
    and valve opening)."""

    zone_id: str
    temperature: Series[float] = field(default_factory=Series)
    target: Series[float] = field(default_factory=Series)
    heating_enabled: Series[bool] = field(default_factory=Series)
    calling: Series[bool] = field(default_factory=Series)
    on_percent: Series[float] = field(default_factory=Series)
    valve_open: Series[float] = field(default_factory=Series)

    def record(self, state: ZoneState, t: float) -> bool:
        """A room as read at ``t`` (I12.7b): each value into its series, changes only; a moment
        earlier than a series' last sample takes that sample's time. Whether anything changed."""
        changed = False
        values = (
            state.temperature,
            state.target,
            state.heating_enabled,
            state.calling,
            state.on_percent,
            state.valve_open,
        )
        for series, value in zip(self.series(), values, strict=True):
            last = series.last
            series.append(t if last is None else max(t, last.t), value)
            changed = changed or series.last != last
        return changed

    def state_at(self, t: float) -> ZoneState:
        """The zone at ``t``, treated as freshly reported (history keeps only changes)."""
        return ZoneState(
            self.zone_id,
            temperature=self.temperature.value_at(t),
            target=self.target.value_at(t),
            heating_enabled=self.heating_enabled.value_at(t),
            calling=self.calling.value_at(t),
            on_percent=self.on_percent.value_at(t),
            valve_open=self.valve_open.value_at(t),
            reported_at=t,
        )

    def calling_between(self, start: float, end: float) -> Series[bool]:
        """True while the zone asks for heat: its "calling" flag, and its opening only where the
        flag is not known (as ``History.zone_calling`` counts it)."""
        return combine([self.calling, self.valve_open, self.on_percent], start, end, _zone_calls)

    def asks_at(self, t: float) -> bool:
        """Whether the room asked for heat at ``t``, as ``core.valve_guard.room_asks`` tells it
        live: a share above 0 in a mode that heats, VT's action only where no share is known."""
        if self.heating_enabled.value_at(t) is False:
            return False
        for share in (self.on_percent.value_at(t), self.valve_open.value_at(t)):
            if share is not None:
                return share > 0.0
        return self.calling.value_at(t) is True

    def series(self) -> tuple[Series[Any], ...]:
        return (
            self.temperature,
            self.target,
            self.heating_enabled,
            self.calling,
            self.on_percent,
            self.valve_open,
        )


@dataclass
class History:
    """Boiler signals (only the mapped ones), VT's call, the rooms and the weather entity's
    temperature."""

    signals: dict[Signal, Series[Any]] = field(default_factory=dict)
    zones: dict[str, ZoneSeries] = field(default_factory=dict)
    weather: Series[float] = field(default_factory=Series)
    # VT's call for heat (I12.7b): the helper VT's central boiler switches, on or off — VT's own
    # decision, from the recorder and live. Empty where no helper is set (monitoring only).
    vt_called: Series[bool] = field(default_factory=Series)
    # W33-D14: when the outdoor cut-off held heating off (``True``; ``False`` while it did not),
    # as the plugin's own control state recorded it, beside ``vt_called``. Where it held while VT
    # called, the call was not heat asked of the boiler (``heat_asked``). Empty without it: the
    # call stands as VT made it. Only ``True`` counts as holding; anything else does not.
    outdoor_cutoff: Series[bool] = field(default_factory=Series)
    # I12.18: each circuit run by other automation asking for heat, by its request entity (the
    # user's, from the recorder and live): a burn while one asks is heating, whatever VT's call.
    circuits_asking: dict[str, Series[bool]] = field(default_factory=dict)
    # Under control without a CH setpoint signal: the control's setpoint read-back, the source
    # of the lowest water temperature's evidence (X6). Empty elsewhere.
    setpoint_read_back: Series[float] = field(default_factory=Series)
    # The plugin's own control state (its control-state sensor's states): the time under
    # control each day is told from it (P-96). Empty where control never ran.
    control_state: Series[str] = field(default_factory=Series)
    # I22.19: when the boiler's interface restarted, as control's restart indicator showed it
    # (``core.interface_restart``), oldest first: the breaks and the starts count the stop it
    # made and the start after it as that restart. Empty without the indicator.
    interface_restarts: tuple[float, ...] = ()
    # W32 (R8): whose water the boiler gave — the ids of the groups that set it, none while nobody
    # called, ``DEVICE_WATER`` while control did not hold the boiler; unknown where control did not
    # say. Kept only where the house has a group beyond the main one (``HouseWaters.given``).
    water: Series[tuple[str, ...]] = field(default_factory=Series)
    # W61: what the plugin held back (``HoldKind``), as its own control recorded it, the cut-off's
    # holds included: ``outdoor_cutoff`` says which those are, and where both hold at a moment the
    # cut-off's rules stand. Empty without control or before W61; a foreign text is not known.
    held: Series[str] = field(default_factory=Series)

    def signal(self, signal: Signal) -> Series[Any]:
        """The series of a signal; empty (always unknown) when not mapped."""
        return self.signals.get(signal, Series())

    def is_mapped(self, signal: Signal) -> bool:
        return signal in self.signals

    def outdoor(self) -> Series[float]:
        """The boiler's outdoor sensor where it is known, the weather entity elsewhere: a mapped
        sensor that is unavailable no longer blocks the weather (P46)."""
        sensor = self.signals.get(Signal.OUTDOOR)
        if sensor is None or not len(sensor):
            return self.weather
        if not len(self.weather):
            return sensor
        times = sorted({s.t for s in sensor} | {s.t for s in self.weather})
        merged: Series[float] = Series()
        for t in times:
            value = sensor.value_at(t)
            merged.append(t, value if value is not None else self.weather.value_at(t))
        return merged

    def heat_asked(self) -> Series[bool]:
        """W33-D14: VT's call less the cut-off's spans — ``True`` while VT called and the
        cut-off did not hold; ``False`` where VT did not call or the cut-off held while it did;
        ``None`` where VT's call is not known (the cut-off acts only where VT calls, so a held
        cut-off tells nothing then). VT's own series where no cut-off is kept: the call as it
        stood before the cut-off. W61: ``False`` too in any other hold of the plugin's
        (``own_holds``), whatever VT's helper says, unknown too — the plugin's own "no" turns it
        off. Under the cut-off its own rule stands, so a house with it alone reads as before."""
        called, cutoff = self.vt_called, self.outdoor_cutoff
        first = called.first_time
        if not self.holds_told:
            if first is None or not len(cutoff):
                return called
            times = sorted({s.t for s in called} | {s.t for s in cutoff if s.t >= first})
            return Series((t, _heat_asked(called.value_at(t), cutoff.value_at(t))) for t in times)
        since = math.inf if first is None else first
        asked: Series[bool] = Series()
        own = self.own_holds(-math.inf, math.inf)
        moments = {s.t for s in called} | {s.t for s in own}
        for t in sorted(moments | {s.t for s in cutoff if s.t >= since}):
            value = _heat_asked(called.value_at(t), cutoff.value_at(t))
            if holds_any(own.value_at(t)):
                value = False
            if value is not None or t >= since or len(asked):
                asked.append(t, value)
        return asked

    def cutoff_held_while_called(self, start: float, end: float) -> bool:
        """W33-D14: whether the cut-off held while VT called at any moment of ``[start, end)`` —
        a day the heating threshold's fit leaves out whole (``core.building``). W61: or while it
        kept wanted heat back, as VT's helper is off then — as the plugin recorded it itself: for a
        hold read back from the recorder (``SHOWN``) only the helper tells, as a room asking is no
        call of VT's. The least pause (W4) is none of the cut-off's: where both hold, the cut-off's
        is kept. ``False`` without the cut-off's series, or with neither of the others."""
        called, cutoff = self.vt_called, self.outdoor_cutoff
        if end <= start or not len(cutoff):
            return False
        inputs: tuple[Series[Any], ...] = (called, cutoff, self.held)
        return any(
            cutoff.value_at(t) is True
            and (called.value_at(t) is True or _kind(self.held.value_at(t)) in HELD_BY_LIMIT)
            for t in {start, *_times_within(inputs, start, end)}
        )

    # --- W61: the plugin's own holds ---------------------------------------------------------

    @property
    def holds_told(self) -> bool:
        """Whether ``held`` says anything at all; without it every analysis reads as before."""
        return any(_kind(sample.value) is not None for sample in self.held)

    def hold_at(self, t: float) -> HoldKind | None:
        """The hold at ``t``; ``None`` where not known. One read back from the recorder
        (``SHOWN`` and its like) kept wanted heat back where VT's helper was on, or a room or a
        circuit asked — not a circuit beside the outdoor cut-off, which heats on top of it."""
        kind = _kind(self.held.value_at(t))
        if kind is None or kind not in _SHOWN:
            return kind
        wanted = (
            self.vt_called.value_at(t) is True
            or any(zone.asks_at(t) for zone in self.zones.values())
            or (
                self.outdoor_cutoff.value_at(t) is not True
                and any(asks.value_at(t) is True for asks in self.circuits_asking.values())
            )
        )
        return _SHOWN[kind] if wanted else HoldKind.IDLE

    def holds(self, start: float, end: float) -> Series[str]:
        """``hold_at`` over ``[start, end)``, ``None`` where not known."""
        found: Series[str] = Series()
        if not len(self.held):
            return found
        for part in self.held.segments(start, end):
            moments = {part.start}
            if _kind(part.value) in _SHOWN:
                moments |= _times_within(self._who_asks(), part.start, part.end)
            for t in sorted(moments):
                found.append(t, self.hold_at(t))
        return found

    def own_holds(self, start: float, end: float) -> Series[str]:
        """``holds`` without the outdoor cut-off's: ``NONE`` wherever that held, as its own rules
        (W33) stand there — and for a hold shorter than ``OWN_HOLD_LEAST_S``."""
        if not self.holds_told:
            return Series()

        def but_cutoff(values: Sequence[Any]) -> str | None:
            kind, cutoff = values
            return HoldKind.NONE if cutoff is True else kind

        # A little beyond the window, so a hold cut by its edge is not taken for a short one.
        low, high = start - OWN_HOLD_LEAST_S, end + OWN_HOLD_LEAST_S
        told = combine([self.holds(low, high), self.outdoor_cutoff], low, high, but_cutoff)
        return _without_slivers(told, low, high).window(start, end)

    def held_back(self, t: float) -> bool:
        """Whether the plugin held heating back at ``t``: by the cut-off or any other hold,
        whoever wanted heat."""
        return self.outdoor_cutoff.value_at(t) is True or holds_any(self.held.value_at(t))

    def held_wanted_s(self, start: float, end: float) -> float:
        """The seconds of ``[start, end)`` in which wanted heat was held back, the cut-off's own
        and a relay's opening left out, and so the least pause after heating (W4): a part of each
        start, whose minutes over a day take no heat from it. Of a hold read back from the
        recorder (``SHOWN``) only while VT's helper was on: this leaves whole days out, and a room
        asking is no call of VT's."""

        def wanted(values: Sequence[Any]) -> bool:
            own, held, called = values
            return own in HELD_BY_LIMIT and (_kind(held) not in _SHOWN or called is True)

        inputs: list[Series[Any]] = [self.own_holds(start, end), self.held, self.vt_called]
        return duration_where(combine(inputs, start, end, wanted), start, end, _is_true)

    def kept_back_within(self, start: float, end: float) -> bool:
        """Whether wanted heat was kept back at any moment of ``[start, end)``: by a hold, a
        relay's opening or the cut-off. ``False`` where no hold is told (``holds_told``)."""
        if not self.holds_told:
            return False
        kept = duration_where(self.holds(start, end), start, end, _keeps_back)
        return kept > 0.0 or duration_where(self.outdoor_cutoff, start, end, _is_true) > 0.0

    def wanted_held_again(self, start: float, end: float) -> float | None:
        """The first moment of ``[start, end)`` at which the plugin began to keep wanted heat back
        — by a hold, a relay's opening or the cut-off — after a quiet of ``QUIET_LEAST_S`` or more
        within it: control did not heat (``control_state``) and kept no wanted heat back. Within
        the least pause after heating (W4) after any step of it with nobody wanting heat
        (``IDLE``), however short: that step proves the call had ended — also where the limit held
        between the two —; and there only heat a room or VT wants (``_called_in_pause``). ``None``
        where there was none — a hold as the burn ends only goes on with a call that never ended
        —, no hold is told, or control's state is not known."""
        if not self.holds_told:
            return None

        def told(values: Sequence[Any]) -> str | None:
            """The kind that held: one of ``KEPT_BACK``, or a quiet's; ``None`` in neither."""
            own, every, cutoff, control = values
            kind = _kind(every if cutoff is True else own)
            if kind in KEPT_BACK or control == CONTROL_IDLE:
                return kind
            return None

        inputs: list[Series[Any]] = [self.own_holds(start, end), self.holds(start, end)]
        inputs += [self.outdoor_cutoff, self.control_state]
        quiet_from: float | None = None
        nobody = False
        kept_from: float | None = None  # wanted heat kept back since, right after an idle step
        for part in combine(inputs, start, end, told).segments(start, end):
            if part.value in KEPT_BACK:
                waited = quiet_from is not None and part.start - quiet_from >= QUIET_LEAST_S
                if nobody:
                    kept_from = part.start
                if part.value != HoldKind.PAUSE:
                    if waited:
                        return part.start
                elif waited or kept_from is not None:
                    since = part.start if kept_from is None else kept_from
                    called = self._called_in_pause(since, part.end)
                    if called is not None:
                        return called
                quiet_from = None
            else:
                kept_from = None
                if part.value is None:
                    quiet_from = None
                elif quiet_from is None:
                    quiet_from = part.start
            nobody = part.value == HoldKind.IDLE
        return None

    def _called_in_pause(self, start: float, end: float) -> float | None:
        """The first moment of ``[start, end)``, wanted heat kept back in the least pause (W4) from
        ``start`` on, at which a room or VT wanted it: ``start`` itself unless a circuit run by
        other automation asked then; else once VT's helper is on, or a room asks that did not just
        before — one that did had not made VT call. ``None`` where the series tell neither."""
        if not any(asks.value_at(start) is True for asks in self.circuits_asking.values()):
            return start
        before = math.nextafter(start, -math.inf)
        rooms = [zone for zone in self.zones.values() if not zone.asks_at(before)]
        for t in sorted({start, *_times_within(self._who_asks(), start, end)}):
            if self.vt_called.value_at(t) is True or any(zone.asks_at(t) for zone in rooms):
                return t
        return None

    def ended_by_hold(self, start: float, end: float) -> bool:
        """Whether the plugin's own hold ended the burn ``[start, end)``: one of wanted heat began
        after the burn's start, within ``HOLD_STOP_BEFORE_S`` before its end or
        ``HOLD_STOP_AFTER_S`` after it — one from before the burn, a relay's opening it waited for
        say, tells nothing of its end. Not an idle hold: it follows every burn VT's own "off" ends,
        and stops none — nor the least pause after heating (W4), whoever wants heat in it
        (``_stops_heat``). Nor the cut-off's: no heat was asked from there on (``heat_asked``),
        which each analysis reads already."""
        low = max(start, math.nextafter(end - HOLD_STOP_BEFORE_S, -math.inf))
        high = math.nextafter(end + HOLD_STOP_AFTER_S, math.inf)
        return any(_stops_heat(a.value, b.value) for a, b in pairwise(self.own_holds(low, high)))

    def tells_ended(self) -> Callable[[float, float], bool] | None:
        """``ended_by_hold`` for an analysis that leaves such burns out; ``None``, nothing left
        out, where no hold is told."""
        return self.ended_by_hold if self.holds_told else None

    def helper_told(self) -> Series[bool]:
        """VT's helper, not known where the plugin held heating back (``held_back``): its "off" may
        be the plugin's own word. VT's own series where no hold is told."""
        if not self.holds_told:
            return self.vt_called
        told: Series[bool] = Series()
        inputs: tuple[Series[Any], ...] = (self.vt_called, self.outdoor_cutoff, self.held)
        for t in sorted({s.t for series in inputs for s in series}):
            told.append(t, None if self.held_back(t) else self.vt_called.value_at(t))
        return told

    def _who_asks(self) -> list[Series[Any]]:
        """Every series a hold read back from the recorder is judged by (``hold_at``)."""
        found: list[Series[Any]] = [self.vt_called, self.outdoor_cutoff]
        found += self.circuits_asking.values()
        for zone in self.zones.values():
            found += (zone.heating_enabled, zone.on_percent, zone.valve_open, zone.calling)
        return found

    def zone_demand(self, start: float, end: float) -> Series[bool] | None:
        """True while the boiler was called for heat; ``None`` without VT's call or room data.

        VT's call decides wherever its helper's state is known (I12.7b: VT's own decision, with
        its thresholds); elsewhere the rooms: one wants heat when its valve opening or duty cycle
        is above a few percent; only without those does its "calling" flag decide (a relay's flag
        flips within its cycle).
        """
        per_zone = [
            combine([z.valve_open, z.on_percent, z.calling], start, end, _zone_wants_heat)
            for z in self._reporting()
        ]
        call = self._vt_call_or(_any_room(per_zone, start, end), start, end)
        return self._with_circuits(call, start, end)

    def zone_calling(self, start: float, end: float) -> Series[bool] | None:
        """True while the boiler was called for heat at that moment; ``None`` without VT's call
        or room data.

        VT's call decides wherever its helper's state is known (I12.7b); elsewhere the rooms: a
        room's "calling" flag decides — its heater or valve active now, VT's action — and its
        opening only where the flag is not known: a TPI zone's duty cycle stays the same through
        its cycle while its relay pulses, and the burns follow the relay (R6, A2).
        """
        per_zone = [z.calling_between(start, end) for z in self._reporting()]
        call = self._vt_call_or(_any_room(per_zone, start, end), start, end)
        return self._with_circuits(call, start, end)

    def _reporting(self) -> list[ZoneSeries]:
        """The rooms with anything recorded of whether they ask for heat."""
        return [
            z
            for z in self.zones.values()
            if len(z.valve_open) or len(z.on_percent) or len(z.calling)
        ]

    def _vt_call_or(
        self, rooms: Series[bool] | None, start: float, end: float
    ) -> Series[bool] | None:
        """The heat asked (``heat_asked``: VT's call less the plugin's holds) where VT's helper's
        state or a hold is known, ``rooms`` where neither is."""
        asked = self.heat_asked()
        if not len(asked):
            return rooms
        inputs = [asked] if rooms is None else [asked, rooms]
        return combine(inputs, start, end, _first_known)

    def _with_circuits(
        self, call: Series[bool] | None, start: float, end: float
    ) -> Series[bool] | None:
        """I12.18: true while a circuit run by other automation asks for heat, whatever VT's
        call; ``call`` otherwise — a circuit not asking tells nothing of VT's call."""
        asking = [series for series in self.circuits_asking.values() if len(series)]
        if not asking:
            return call
        count = len(asking)

        def merged(values: Sequence[bool | None]) -> bool | None:
            if any(value is True for value in values[:count]):
                return True
            return values[count] if call is not None else None

        return combine([*asking] if call is None else [*asking, call], start, end, merged)

    def copy_window(self, start: float, end: float) -> History:
        """An independent copy of ``[start, end)``, safe to analyse in another thread."""
        return History(
            signals={s: series.window(start, end) for s, series in self.signals.items()},
            zones={
                zid: ZoneSeries(zid, *(series.window(start, end) for series in zone.series()))
                for zid, zone in self.zones.items()
            },
            weather=self.weather.window(start, end),
            vt_called=self.vt_called.window(start, end),
            outdoor_cutoff=self.outdoor_cutoff.window(start, end),
            circuits_asking={
                entity: series.window(start, end) for entity, series in self.circuits_asking.items()
            },
            setpoint_read_back=self.setpoint_read_back.window(start, end),
            control_state=self.control_state.window(start, end),
            interface_restarts=tuple(t for t in self.interface_restarts if start <= t <= end),
            water=self.water.window(start, end),
            held=self.held.window(start, end),
        )

    def prepend(self, older: History) -> None:
        """Put an older history in front of this one, series by series (a backfill)."""
        for signal, series in self.signals.items():
            if signal in older.signals:
                series.prepend(older.signals[signal])
        for zone_id, zone in self.zones.items():
            if zone_id in older.zones:
                for series, earlier in zip(
                    zone.series(), older.zones[zone_id].series(), strict=True
                ):
                    series.prepend(earlier)
        self.weather.prepend(older.weather)
        self.vt_called.prepend(older.vt_called)
        self.outdoor_cutoff.prepend(older.outdoor_cutoff)
        for entity, earlier in older.circuits_asking.items():
            self.circuits_asking.setdefault(entity, Series()).prepend(earlier)
        self.setpoint_read_back.prepend(older.setpoint_read_back)
        self.control_state.prepend(older.control_state)
        self.water.prepend(older.water)
        self.held.prepend(older.held)
        self.interface_restarts = tuple(
            sorted({*older.interface_restarts, *self.interface_restarts})
        )

    def drop_before(self, t: float) -> None:
        for series in self.signals.values():
            series.drop_before(t)
        for zone in self.zones.values():
            for series in zone.series():
                series.drop_before(t)
        self.weather.drop_before(t)
        self.vt_called.drop_before(t)
        self.outdoor_cutoff.drop_before(t)
        for series in self.circuits_asking.values():
            series.drop_before(t)
        self.setpoint_read_back.drop_before(t)
        self.control_state.drop_before(t)
        self.water.drop_before(t)
        self.held.drop_before(t)
        self.interface_restarts = tuple(m for m in self.interface_restarts if m >= t)


def with_downtime[X](
    rows: Iterable[tuple[float, X]],
    down: Sequence[tuple[float, float]],
    start: float,
    end: float,
) -> Iterator[tuple[float, X | None]]:
    """One entity's recorded rows, in time order, with its downtime unknown (P-95, A11).

    ``down`` holds the ``[from, to)`` intervals the plugin was not running — Home Assistant
    stopped or crashed (PB-65: a reload is not recorded, the recorder ran through it). Over each
    one that overlaps ``[start, end)``, the value is unknown from ``from`` on: a ``None`` row
    there, and the rows inside dropped — one may be from before a crash the last sign of life
    (``from``) came minutes earlier than, and none says how long its value held. At ``to`` — the
    plugin's setup — the latest row inside is the entity's state then (Home Assistant writes
    every state at its start, before the plugin's setup): known again from ``to`` (PB-65);
    without a row inside, from the first row after ``to``. An interval that began before
    ``start``, or at it, makes ``start`` itself unknown, as the recorder's state for it is the
    one from before — that row is not the state at ``to`` either."""
    marks: list[tuple[float, float, bool]] = []  # from, to, began at or before ``start``
    for a, b in sorted((a, b) for a, b in down if a < b and b > start and a < end):
        low = max(a, start)
        if marks and low <= marks[-1][1]:
            marks[-1] = (marks[-1][0], max(marks[-1][1], b), marks[-1][2])  # one downtime
        else:
            marks.append((low, b, a <= start))
    index = 0
    marked = False  # the current interval's ``None`` is out
    last: list[X] = []  # the latest row inside the current interval: its state at ``to``
    for t, value in rows:
        while index < len(marks) and marks[index][1] <= t:
            low, high, _before = marks[index]
            if not marked:
                yield low, None
            if last and high < t:
                yield high, last[0]
            index += 1
            marked = False
            last = []
        if index < len(marks) and marks[index][0] <= t:
            if not marked:
                yield marks[index][0], None
                marked = True
            if t > start or not marks[index][2]:
                last = [value]
            continue  # inside the downtime: its value is not known to hold before ``to``
        yield t, value
    for low, high, _before in marks[index:]:
        if not marked:
            yield low, None
        if last and high < end:
            yield high, last[0]
        marked = False
        last = []


@dataclass(frozen=True, slots=True)
class UnitsSeen:
    """One entity's unit over time, as the plugin saw it on its live states (I17.2, F29: J4 on
    qas 9924a54, Home Assistant switched to US customary units and back): each change as (from
    when, the unit its states stated — ``None`` where it is not known).

    Home Assistant shows a sensor's measurement in its own unit system — °F, psi, ft³ under US
    customary units — and a user may set an entity's unit, so a state recorded under another
    unit than now's is in that unit, which a state read back without its attributes (I14.19) no
    longer says. Before the first change seen, the first unit seen is taken: nothing older is
    known, and the plugin read the recorder in the entity's unit now before I17.2."""

    changes: tuple[tuple[float, str | None], ...] = ()

    def note(self, t: float, unit: str | None) -> UnitsSeen:
        """The unit ``unit`` from ``t`` on, where it is not the last one seen; never before the
        last change (a clock set back). Two changes at one moment both stay: the earlier still
        says what held before it."""
        if self.changes and self.changes[-1][1] == unit:
            return self
        since = t if not self.changes else max(t, self.changes[-1][0])
        return UnitsSeen((*self.changes, (since, unit)))

    def resumed(self, seen_at: float | None, now: float, unit: str) -> UnitsSeen:
        """At a start: the entity's unit now ``unit``. Where it is not the last one seen, it
        changed while the plugin did not run — when is not known, so not known from the last
        moment the plugin saw the old one (``seen_at``; else that one's own change) to ``now``."""
        if not self.changes:
            return self.note(now, unit)
        if self.changes[-1][1] == unit:
            return self
        since = self.changes[-1][0] if seen_at is None else seen_at
        return self.note(since, None).note(now, unit)

    def unit_at(self, t: float) -> str | None:
        """The unit in force at ``t`` — before the first change seen, that one's —; ``None``
        where it is not known."""
        found: str | None = None
        for index, (since, unit) in enumerate(self.changes):
            if since > t and index > 0:
                break
            found = unit
        return found

    def kept_from(self, start: float) -> UnitsSeen:
        """What still matters for the states from ``start`` on: the change in force then and every
        later one."""
        before = [change for change in self.changes if change[0] <= start]
        later = [change for change in self.changes if change[0] > start]
        return UnitsSeen((*before[-1:], *later))

    def to_stored(self) -> list[list[Any]]:
        return [[since, unit] for since, unit in self.changes]

    @classmethod
    def from_stored(cls, raw: object) -> UnitsSeen:
        """The changes as ``to_stored`` wrote them, in time order; anything else is nothing
        seen."""
        if not isinstance(raw, list):
            return cls()
        changes: list[tuple[float, str | None]] = []
        for item in raw:
            if not isinstance(item, list) or len(item) != 2:
                return cls()
            since, unit = item
            if isinstance(since, bool) or not isinstance(since, int | float):
                return cls()
            if not math.isfinite(since) or (unit is not None and not isinstance(unit, str)):
                return cls()
            if changes and since < changes[-1][0]:
                return cls()
            changes.append((float(since), unit))
        return cls(tuple(changes))


def _heat_asked(called: bool | None, held: object) -> bool | None:
    """VT's call, unless the cut-off held while it called: then no heat was asked. A malformed
    value of the cut-off (anything but ``True``) holds nothing."""
    if called is True and held is True:
        return False
    return called


def _zone_wants_heat(values: Sequence[object]) -> bool | None:
    valve, on_percent, calling = values
    for opening in (valve, on_percent):
        if isinstance(opening, int | float) and not isinstance(opening, bool):
            return opening > ZONE_OPEN
    return calling if isinstance(calling, bool) else None


def _zone_calls(values: Sequence[object]) -> bool | None:
    calling, valve, on_percent = values
    if isinstance(calling, bool):
        return calling
    return _zone_wants_heat((valve, on_percent, None))


def _any_room(per_zone: Sequence[Series[bool]], start: float, end: float) -> Series[bool] | None:
    """True while any room asks for heat; ``None`` without any room's data."""
    if not per_zone:
        return None
    return combine(per_zone, start, end, _any_known)


def _first_known(values: Sequence[bool | None]) -> bool | None:
    """The first value known: VT's call over the rooms."""
    return next((value for value in values if value is not None), None)


def _any_known(values: Sequence[bool | None]) -> bool | None:
    """True when any zone calls; False only when every zone is known not to (an unknown zone
    may be calling)."""
    if any(v is True for v in values):
        return True
    if any(v is None for v in values):
        return None
    return False


def combine[R](
    inputs: Sequence[Series[Any]],
    start: float,
    end: float,
    fn: Callable[[Sequence[Any]], R | None],
) -> Series[R]:
    """A series of ``fn`` applied to the inputs' values at every change in ``[start, end)``."""
    times = sorted({start, *_times_within(inputs, start, end)})
    return Series((t, fn([s.value_at(t) for s in inputs])) for t in times)


def _times_within(inputs: Iterable[Series[Any]], start: float, end: float) -> set[float]:
    return {t for series in inputs for t in series.times_between(start, end)}


# --- the rooms' store (I12.7b) ---------------------------------------------------------------


def rooms_to_stored(
    zones: Mapping[str, ZoneSeries], since: float, max_points: int
) -> dict[str, dict[str, str]]:
    """Each room's series as the store keeps them: from ``since`` on — the value holding then
    included —, at most the ``max_points`` newest samples of each, as text
    (``series_to_text``). A series with nothing recorded is left out."""
    stored: dict[str, dict[str, str]] = {}
    for zone_id, zone in zones.items():
        texts: dict[str, str] = {}
        for name, series in zip(STORED_SERIES, zone.series(), strict=True):
            samples = list(series)
            if not samples:
                continue
            first = max(0, bisect_right([s.t for s in samples], since) - 1)
            texts[name] = series_to_text(samples[first:][-max_points:], flag=name in _FLAGS)
        if texts:
            stored[zone_id] = texts
    return stored


def rooms_from_stored(
    raw: object, zone_ids: Iterable[str], since: float, unknown_from: float
) -> tuple[dict[str, ZoneSeries], int]:
    """The rooms ``rooms_to_stored`` kept, for the rooms in ``zone_ids`` only: each series from
    ``since`` on, and unknown from ``unknown_from`` — the store's last write: what came after it
    was not kept. A series that cannot be read is left empty; how many were is returned too."""
    found: dict[str, ZoneSeries] = {}
    damaged = 0
    rooms = raw if isinstance(raw, Mapping) else {}
    for zone_id in zone_ids:
        texts = rooms.get(zone_id)
        if not isinstance(texts, Mapping):
            continue
        zone = ZoneSeries(zone_id)
        for name, series in zip(STORED_SERIES, zone.series(), strict=True):
            if name not in texts:
                continue
            read = series_from_text(texts[name], flag=name in _FLAGS)
            if read is None:
                damaged += 1
                continue
            read.drop_before(since)
            last = read.last
            if last is None:
                continue
            read.append(max(unknown_from, last.t), None)
            series.prepend(read)
        found[zone_id] = zone
    return found, damaged


def water_to_stored(
    water: Series[tuple[str, ...]], since: float, max_points: int
) -> dict[str, Any] | None:
    """W32: whose water it was, as the rooms' store keeps it beside the rooms — each set of groups
    once, and the moments as one line of text (``series_to_text``) with a set's place among them;
    from ``since`` on, at most the ``max_points`` newest. ``None`` where nothing is known."""
    samples = list(water)
    first = max(0, bisect_right([s.t for s in samples], since) - 1)
    kept = samples[first:][-max_points:]
    sets = list(dict.fromkeys(s.value for s in kept if s.value is not None))
    if not sets:
        return None
    places = [Sample(s.t, None if s.value is None else sets.index(s.value)) for s in kept]
    return {"groups": [list(groups) for groups in sets], "at": series_to_text(places, flag=False)}


def water_from_stored(
    raw: object, since: float, unknown_from: float
) -> Series[tuple[str, ...]] | None:
    """What ``water_to_stored`` kept, from ``since`` on and unknown from ``unknown_from``, as the
    rooms' series. A moment that names no set of groups is not known; ``None`` where the whole
    cannot be read."""
    if not isinstance(raw, Mapping):
        return None
    sets, places = raw.get("groups"), series_from_text(raw.get("at"), flag=False)
    if not isinstance(sets, list) or places is None:
        return None

    def groups_at(place: float | None) -> tuple[str, ...] | None:
        if place is None or not place.is_integer() or not 0 <= place < len(sets):
            return None
        groups = sets[int(place)]
        if not isinstance(groups, list) or not all(isinstance(group, str) for group in groups):
            return None
        return tuple(groups)

    water: Series[tuple[str, ...]] = Series((s.t, groups_at(s.value)) for s in places)
    water.drop_before(since)
    last = water.last
    if last is not None:
        water.append(max(unknown_from, last.t), None)
    return water


def series_to_text(samples: Iterable[Sample[Any]], *, flag: bool) -> str:
    """Samples as one line: ``seconds:value`` pairs joined by commas — the first moment in whole
    seconds since the epoch, each later one as the seconds since the one before; a flag as ``1``
    or ``0``, a number to ``STORED_DECIMALS`` decimals, nothing where unknown."""
    parts: list[str] = []
    previous: int | None = None
    for sample in samples:
        t = round(sample.t)
        parts.append(f"{t if previous is None else t - previous}:{_text(sample.value, flag)}")
        previous = t
    return ",".join(parts)


def series_from_text(text: object, *, flag: bool) -> Series[Any] | None:
    """The samples ``series_to_text`` wrote, as a series; ``None`` where anything in it cannot be
    read (a step back in time included)."""
    if not isinstance(text, str):
        return None
    series: Series[Any] = Series()
    if not text:
        return series
    t = 0
    for index, part in enumerate(text.split(",")):
        step, colon, raw = part.partition(":")
        try:
            seconds = int(step)
        except ValueError:
            return None
        value = _from_text(raw, flag)
        if not colon or (seconds < 0 and index > 0) or value is _DAMAGED:
            return None
        t = seconds if index == 0 else t + seconds
        series.append(float(t), value)
    return series


_DAMAGED = object()


def _text(value: object, flag: bool) -> str:
    if flag:
        return {True: "1", False: "0"}.get(value, "") if isinstance(value, bool) else ""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return ""
    return repr(round(float(value), STORED_DECIMALS))


def _from_text(raw: str, flag: bool) -> object:
    if not raw:
        return None
    if flag:
        return {"1": True, "0": False}.get(raw, _DAMAGED)
    try:
        number = float(raw)
    except ValueError:
        return _DAMAGED
    return number if math.isfinite(number) else _DAMAGED


def history_size(history: History) -> int:
    """I14.19: how many samples the history holds in all — what its memory follows."""
    found = sum(len(series) for series in history.signals.values())
    found += sum(len(series) for zone in history.zones.values() for series in zone.series())
    found += len(history.weather) + len(history.vt_called) + len(history.control_state)
    found += len(history.setpoint_read_back) + len(history.outdoor_cutoff) + len(history.water)
    found += len(history.held)
    return found + sum(len(series) for series in history.circuits_asking.values())
