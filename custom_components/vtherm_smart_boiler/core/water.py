"""W32: whose water the boiler gives — the rules that choose it (``plan-w32-water-by-callers.md``).

The rooms that share one water are a group. A group heats while one of its rooms calls (R1,
``water_callers``) or its circuit's own request is on, and counts as heating for a hold after its
last call (R5.1, ``hold_s``, ``follow``), which bridges the gaps in any room's calls. Its water is
the main curve's, a curve of its own or a fixed temperature (R2, ``group_water``); before a mixer
the boiler's must be warmer by an excess (R3.2, ``excess_now``). Of the groups that heat, the one
that needs the warmest water sets the boiler's; with none, the water waits (R3.1, R3.4,
``choose``). The highest water of a group without a mixer caps the boiler's (R4.1, R4.5,
``direct_cap``): that cap, the boiler's own limits and the ramp are the caller's to apply.

A room of which VT gives nothing never calls (Q1). The hold is its group's, not the room's: a room
that falls silent is treated as one that has stopped calling, and the hold it began runs on.

Each step the caller runs ``follow``, then ``choose``, then ``started`` where a setpoint was
decided while a group that claims the water calls. Where heating is stopped it puts in a new
``WaterState()``: every hold ends.

``core.controller`` uses it in every house where anyone has water other than the main curve's:
beside a mixing valve the plugin runs, and where the user gave a circuit, or its floor rooms, water
of their own. Pure logic; water in °C, times in
seconds.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum

from .curve import HeatingCurve
from .demand import zone_wants_heat
from .readings import ZoneState
from .water_source import WaterBasis, WaterSource

# R5.1, Q3 (the owner, 2026-12-24): a group counts as heating this long after its last call, or
# for this many cycles of its slowest room where that is longer. No source gives a length.
HOLD_S = 900.0
HOLD_CYCLES = 1
# R3.2: the excess before a mixer, a field of the circuit, in K. The makers' factory values for a
# motor-driven mixer are 0 to 10 K, for a fixed valve 10 to 15 K.
EXCESS_DEFAULT_K = 5.0
EXCESS_BOUNDS_K = (0.0, 20.0)
# Needs closer than this are the same: both groups are named.
_EPSILON = 1e-9


class WaterChoice(StrEnum):
    """Where a group's water comes from (R2)."""

    MAIN = "main_curve"
    CURVE = "own_curve"
    FIXED = "fixed"


class Mixer(StrEnum):
    """What cools the boiler's water down for the group."""

    NONE = "none"  # the group gets the boiler's water as it is
    MOTOR = "motor"
    FIXED_VALVE = "fixed_valve"
    BOILER = "boiler"  # the boiler, or its own module, mixes the circuit's water (R6.3)


def _number(value: object) -> float | None:
    """A finite number, else ``None``: NaN, infinity and a bool are no numbers."""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return float(value)


@dataclass(frozen=True, slots=True)
class WaterGroup:
    """Those who share one water. ``zones``: its rooms; ``rest``: the rooms no other group lists
    are its too — a house's only circuit is ``rest``. ``excess``: how much warmer the boiler's
    water must be before its mixer, K. ``highest``: its own highest water, before the excess — a
    mixed circuit's maximum, a fixed valve's setting, an unmixed floor's highest water.
    ``own_setpoint`` (R6.3, over ESPHome): its water is written to the boiler as the second
    circuit's own value, so it claims and is held, but needs nothing of the first one's water."""

    group_id: str
    zones: frozenset[str] = frozenset()
    choice: WaterChoice = WaterChoice.MAIN
    fixed: float | None = None
    curve: HeatingCurve | None = None
    mixer: Mixer = Mixer.NONE
    excess: float = EXCESS_DEFAULT_K
    highest: float | None = None
    rest: bool = False
    own_setpoint: bool = False

    def __post_init__(self) -> None:
        if self.choice is WaterChoice.FIXED and _number(self.fixed) is None:
            raise ValueError("a fixed water temperature must be a number")
        if self.choice is WaterChoice.CURVE and self.curve is None:
            raise ValueError("water by an own curve needs that curve")
        excess = _number(self.excess)
        if excess is None or not EXCESS_BOUNDS_K[0] <= excess <= EXCESS_BOUNDS_K[1]:
            raise ValueError("the excess must be a number within its bounds")
        if self.highest is not None and _number(self.highest) is None:
            raise ValueError("a group's highest water must be a number")

    @property
    def takes_excess(self) -> bool:
        """Whether its excess is in force: before a mixer, and not on the main curve's water, nor
        where its water is a value of its own (``own_setpoint``)."""
        mixed = self.mixer is not Mixer.NONE and not self.own_setpoint
        return mixed and self.choice is not WaterChoice.MAIN


def group_rooms(
    group: WaterGroup, groups: Sequence[WaterGroup], zones: Sequence[ZoneState]
) -> list[ZoneState]:
    """The group's rooms, in the order of ``zones``. A room two groups list is a room of both."""
    return [
        z
        for z in zones
        if z.zone_id in group.zones
        or (group.rest and not any(z.zone_id in other.zones for other in groups))
    ]


# --- who heats, and for how long ---------------------------------------------------------------


def _calls_for_water(zone: ZoneState) -> bool:
    """R1, for a known room. Under VT's direct valve control: VT's action "heating", which looks
    at the valve, or VT's own view of the device where the mode is not automatic (there it may be
    cooling); never the share or the opening last applied, which stays above 0 when the head is
    lost. Any other room as for the boiler's call."""
    if not zone.valve_regulated:
        return zone_wants_heat(zone)
    if zone.heating_enabled is not True:
        return False
    return zone.calling is True or (not zone.auto_mode and zone.device_active is True)


def water_callers(zones: Sequence[ZoneState], now: float, max_age: float | None) -> frozenset[str]:
    """R1: the rooms that call, for the choice of the water alone; whether the boiler heats is
    decided elsewhere (``core.demand``). A room not known now never calls."""
    return frozenset(z.zone_id for z in zones if z.is_known(now, max_age) and _calls_for_water(z))


def hold_s(cycles: Iterable[float | None]) -> float:
    """R5.1: how long a group counts as heating after its last call, by its rooms' cycles in
    seconds. A cycle that is no positive finite number counts for nothing."""
    known = [c for c in map(_number, cycles) if c is not None and c > 0]
    return max(HOLD_S, HOLD_CYCLES * max(known, default=0.0))


@dataclass(frozen=True, slots=True)
class WaterState:
    """What is remembered from step to step: when each group last called, by which rooms (none
    where only its circuit's own request asked) and how long its hold is, worked out at that call:
    a room that falls silent later, or VT reloaded, does not shorten a running hold.
    ``start_pending``: the house has paused — no group called or was held — and no setpoint was
    decided while one called since (``started``). It is so at first: after a restart the holds
    are gone (R7)."""

    called_at: Mapping[str, float] = field(default_factory=dict)
    called_by: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    hold_for: Mapping[str, float] = field(default_factory=dict)
    start_pending: bool = True


def started(state: WaterState) -> WaterState:
    """The state once a setpoint was decided while a group that claims the water calls: the start
    after a pause (R5.3) is made."""
    return replace(state, start_pending=False)


def _holds(state: WaterState, group_id: str, now: float) -> bool:
    """The group called within its hold; at exactly the hold's length it is over. A call later
    than now — the clock set back — counts from now."""
    called_at = state.called_at.get(group_id)
    if called_at is None:
        return False
    return now - min(called_at, now) < state.hold_for.get(group_id, HOLD_S)


def follow(
    state: WaterState,
    groups: Sequence[WaterGroup],
    zones: Sequence[ZoneState],
    callers: Collection[str],
    now: float,
    *,
    asking: Collection[str] = (),
    closed: Collection[str] = (),
) -> WaterState:
    """The state after this step. ``callers``: ``water_callers``; ``asking``: the groups whose
    circuit's own request is on; ``closed``: those whose valve is closed for safety — their calls
    are remembered, but they claim no water, so the house pauses beside them. A group no longer
    in ``groups`` is forgotten. A call later than now is moved to now, so that a clock set back
    neither ends a hold nor makes it longer than one hold from now. Beside a group whose water is
    a value of its own (``own_setpoint``) the house pauses too: it asks nothing of this water."""
    ids = {group.group_id for group in groups}
    apart = {group.group_id for group in groups if group.own_setpoint}
    called_at = {key: min(at, now) for key, at in state.called_at.items() if key in ids}
    called_by = {key: by for key, by in state.called_by.items() if key in ids}
    hold_for = {key: hold for key, hold in state.hold_for.items() if key in ids}
    for group in groups:
        key = group.group_id
        rooms = group_rooms(group, groups, zones)
        calling = tuple(dict.fromkeys(z.zone_id for z in rooms if z.zone_id in callers))
        if calling or key in asking:
            called_at[key] = now
            called_by[key] = calling
            hold_for[key] = hold_s(z.cycle_s for z in rooms)
    after = WaterState(called_at, called_by, hold_for, state.start_pending)
    if any(_holds(after, key, now) for key in ids - apart if key not in closed):
        return after
    return replace(after, start_pending=True)


# --- the water ---------------------------------------------------------------------------------


def excess_now(group: WaterGroup, water: float) -> float:
    """R3.2: how much warmer than the group's ``water`` the boiler's must be now, K. The one place
    that decides it: constant, whatever ``water`` is; whether it grows with the need for heat
    before a fixed valve (Q5) waits for the simulator's comparison."""
    return group.excess if group.takes_excess else 0.0


def group_water(group: WaterGroup, main_water: float, outdoor: float | None) -> float:
    """R2: the group's water now, before the excess. ``main_water``: what the main curve gives;
    ``outdoor``: the house's effective outdoor temperature — without one, an own curve is read at
    its design point, as the main one is. Water of its own is never above ``highest``."""
    if group.choice is WaterChoice.MAIN:
        return main_water
    if group.choice is WaterChoice.FIXED:
        assert group.fixed is not None
        water = group.fixed
    else:
        assert group.curve is not None
        at = _number(outdoor)
        water = group.curve.flow(group.curve.design_outdoor if at is None else at)
    return water if group.highest is None else min(water, group.highest)


def module_water(water: float) -> float:
    """R6.3: the water as the boiler's mixing module takes it: whole degrees."""
    return float(round(water))


def _boiler_water(group: WaterGroup, water: float, excess: float) -> float:
    """What the group needs of the boiler's water: its own with the excess — over the boiler's own
    module never less than the whole degrees written to it need."""
    if group.mixer is Mixer.BOILER and not group.own_setpoint:
        water = max(water, module_water(water))
    return water + excess


@dataclass(frozen=True, slots=True)
class GroupNeed:
    """One group at this step: its water, the excess, and what it needs of the boiler's.
    ``claims``: its hold runs — a call begins it in ``follow`` — and its valve is not closed for
    safety; ``calling`` alone claims nothing. ``own_setpoint``: its water is a value of its own
    (``WaterGroup``), so its claim sets nothing here."""

    group_id: str
    water: float
    excess: float
    boiler: float
    calling: bool
    claims: bool
    own_setpoint: bool = False


@dataclass(frozen=True, slots=True)
class WaterDecision:
    """``value``: the boiler's water, before every limit. ``after_pause``: a group calls and no
    setpoint was decided since the last pause, so the setpoint may start at ``value`` without the
    ramp (R5.3)."""

    value: float
    source: WaterSource
    needs: tuple[GroupNeed, ...]
    after_pause: bool


def choose(
    state: WaterState,
    groups: Sequence[WaterGroup],
    zones: Sequence[ZoneState],
    callers: Collection[str],
    *,
    main_water: float,
    outdoor: float | None,
    now: float,
    max_age: float | None,
    needs: Mapping[str, float | None] = {},
    asking: Collection[str] = (),
    closed: Collection[str] = (),
) -> WaterDecision:
    """R3: the boiler's water now, and whose it is. ``state``: after this step's ``follow``; a new
    ``WaterState()`` instead lets no group claim, whoever calls. ``needs``: the water a circuit's
    own entity asks the boiler for, exact — it stands where it is higher than the group's water
    with its excess, and nothing is added to it; a value that is no finite number counts for
    nothing. No limit is applied. A group whose water is a value of its own (``own_setpoint``) is
    told with its claim, but this water is never its: where it alone claims, the water waits."""
    rooms = [group_rooms(group, groups, zones) for group in groups]
    found: list[GroupNeed] = []
    for group, own in zip(groups, rooms, strict=True):
        key = group.group_id
        water = group_water(group, main_water, outdoor)
        excess = excess_now(group, water)
        exact = _number(needs.get(key))
        boiler = _boiler_water(group, water, excess)
        if exact is not None:
            boiler = max(boiler, exact)
        calling = key in asking or any(z.zone_id in callers for z in own)
        claims = _holds(state, key, now) and key not in closed
        apart = group.own_setpoint
        found.append(GroupNeed(key, water, excess, boiler, calling, claims, apart))

    unknown = tuple(dict.fromkeys(z.zone_id for z in zones if not z.is_known(now, max_age)))
    claiming = [need for need in found if need.claims and not need.own_setpoint]
    if not claiming:
        source = WaterSource(WaterBasis.NOBODY, unknown_rooms=unknown)
        waiting = _waiting_water(groups, rooms, found, main_water)
        return WaterDecision(waiting, source, tuple(found), after_pause=False)

    value = max(need.boiler for need in claiming)
    first = [
        (need, own)
        for need, own in zip(found, rooms, strict=True)
        if need.claims and not need.own_setpoint and value - need.boiler <= _EPSILON
    ]
    basis = WaterBasis.CALLING if any(need.calling for need, _ in first) else WaterBasis.HELD
    named: dict[str, None] = {}  # a room two groups share is named once
    for need, own in first:
        last = state.called_by.get(need.group_id, ())
        holding = callers if basis is WaterBasis.CALLING else last
        named.update(dict.fromkeys(z.zone_id for z in own if z.zone_id in holding))
    source = WaterSource(basis, tuple(need.group_id for need, _ in first), tuple(named), unknown)
    after_pause = state.start_pending and any(need.calling for need in claiming)
    return WaterDecision(value, source, tuple(found), after_pause)


def _waiting_water(
    groups: Sequence[WaterGroup],
    rooms: Sequence[Sequence[ZoneState]],
    needs: Sequence[GroupNeed],
    main_water: float,
) -> float:
    """R3.4: the water while nobody calls or is held — the main curve's where a group takes it;
    else the highest of the groups' own waters, each with its excess. A ``rest`` group without a
    single room now takes nothing of the main curve. Without any own water, the main curve's. One
    whose water is a value of its own (``own_setpoint``) counts for nothing here."""
    own_waters: list[float] = []
    for group, own, need in zip(groups, rooms, needs, strict=True):
        if group.own_setpoint:
            continue
        if group.choice is not WaterChoice.MAIN:
            own_waters.append(_boiler_water(group, need.water, need.excess))
        elif own or not group.rest:
            return main_water
    return max(own_waters, default=main_water)


def direct_cap(groups: Iterable[WaterGroup]) -> float | None:
    """R4.1, R4.5: the lowest ``highest`` among the groups without a mixer, which the boiler's
    water must never pass, whoever calls; ``None`` without one."""
    return min(
        (g.highest for g in groups if g.mixer is Mixer.NONE and g.highest is not None),
        default=None,
    )
