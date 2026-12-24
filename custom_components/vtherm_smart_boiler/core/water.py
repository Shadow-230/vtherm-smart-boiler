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
that falls silent is treated as one that has stopped calling.

Nothing in the plugin uses it yet (the plan's step 3). Pure logic; water in °C, times in seconds.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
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


def _number(value: object) -> float | None:
    """A finite number, else ``None``: NaN, infinity and a bool are no numbers."""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return float(value)


@dataclass(frozen=True, slots=True)
class WaterGroup:
    """Those who share one water. ``zones``: its rooms; ``every_room``: every room is its;
    ``rest``: the rooms listed in no group are its too. ``excess``: how much warmer the boiler's
    water must be before its mixer, K. ``highest``: its own highest water, before the excess — a
    mixed circuit's maximum, a fixed valve's setting, an unmixed floor's highest water."""

    group_id: str
    zones: frozenset[str] = frozenset()
    choice: WaterChoice = WaterChoice.MAIN
    fixed: float | None = None
    curve: HeatingCurve | None = None
    mixer: Mixer = Mixer.NONE
    excess: float = EXCESS_DEFAULT_K
    highest: float | None = None
    every_room: bool = False
    rest: bool = False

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

    def lists(self, zone_id: str) -> bool:
        """The room is entered as this group's."""
        return self.every_room or zone_id in self.zones


def _rooms(
    group: WaterGroup, groups: Sequence[WaterGroup], zones: Sequence[ZoneState]
) -> list[ZoneState]:
    """The group's rooms, in the order of ``zones``. A room two groups list is a room of both."""
    return [
        z
        for z in zones
        if group.lists(z.zone_id)
        or (group.rest and not any(other.lists(z.zone_id) for other in groups))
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
    """What is remembered from step to step: when each group last called and by which rooms
    (none where only its circuit's own request asked), and whether the house pauses — no group
    calls or is held. It starts paused: after a restart the holds are gone (R7)."""

    called_at: Mapping[str, float] = field(default_factory=dict)
    called_by: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    paused: bool = True


def _holds(called_at: float | None, rooms: Sequence[ZoneState], now: float) -> bool:
    """The group called within its hold. A call later than now — the clock set back — counts
    from now."""
    if called_at is None:
        return False
    return now - min(called_at, now) < hold_s(z.cycle_s for z in rooms)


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
    are remembered, but they claim no water, so they end no pause. A group no longer in
    ``groups`` is forgotten. A call later than now is moved to now, so that a clock set back
    neither ends a hold nor makes it longer than one hold from now."""
    ids = {group.group_id for group in groups}
    called_at = {key: min(at, now) for key, at in state.called_at.items() if key in ids}
    called_by = {key: by for key, by in state.called_by.items() if key in ids}
    paused = True
    for group in groups:
        key = group.group_id
        rooms = _rooms(group, groups, zones)
        calling = tuple(dict.fromkeys(z.zone_id for z in rooms if z.zone_id in callers))
        if calling or key in asking:
            called_at[key] = now
            called_by[key] = calling
        if key not in closed and _holds(called_at.get(key), rooms, now):
            paused = False
    return WaterState(called_at, called_by, paused)


# --- the water ---------------------------------------------------------------------------------


def excess_now(group: WaterGroup, water: float) -> float:
    """R3.2: how much warmer than the group's ``water`` the boiler's must be now, K. The one place
    that decides it: constant, whatever ``water`` is; whether it grows with the need for heat
    before a fixed valve (Q5) waits for the simulator's comparison."""
    if group.mixer is Mixer.NONE or group.choice is WaterChoice.MAIN:
        return 0.0
    return group.excess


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


@dataclass(frozen=True, slots=True)
class GroupNeed:
    """One group at this step: its water, the excess, and what it needs of the boiler's.
    ``claims``: it calls or is held, and its valve is not closed for safety."""

    group_id: str
    water: float
    excess: float
    boiler: float
    calling: bool
    claims: bool


@dataclass(frozen=True, slots=True)
class WaterDecision:
    """``value``: the boiler's water, before every limit. ``after_pause``: heating starts after a
    pause, so the setpoint may start at ``value`` without the ramp (R5.3)."""

    value: float
    source: WaterSource
    needs: tuple[GroupNeed, ...]
    after_pause: bool


def choose(
    before: WaterState,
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
    """R3: the boiler's water now, and whose it is. ``before`` and ``state``: the state before
    and after this step's ``follow``. ``needs``: the water a circuit's own entity asks the boiler
    for, exact — it stands where it is higher than the group's water with its excess, and nothing
    is added to it; a value that is no finite number counts for nothing. No limit is applied."""
    rooms = {group.group_id: _rooms(group, groups, zones) for group in groups}
    found: list[GroupNeed] = []
    for group in groups:
        key = group.group_id
        water = group_water(group, main_water, outdoor)
        excess = excess_now(group, water)
        exact = _number(needs.get(key))
        boiler = water + excess if exact is None else max(water + excess, exact)
        calling = key in asking or any(z.zone_id in callers for z in rooms[key])
        held = _holds(state.called_at.get(key), rooms[key], now)
        claims = (calling or held) and key not in closed
        found.append(GroupNeed(key, water, excess, boiler, calling, claims))

    unknown = tuple(dict.fromkeys(z.zone_id for z in zones if not z.is_known(now, max_age)))
    claiming = [need for need in found if need.claims]
    if not claiming:
        source = WaterSource(WaterBasis.NOBODY, unknown_rooms=unknown)
        waiting = _waiting_water(groups, found, main_water)
        return WaterDecision(waiting, source, tuple(found), after_pause=False)

    value = max(need.boiler for need in claiming)
    first = [need for need in claiming if value - need.boiler <= _EPSILON]
    basis = WaterBasis.CALLING if any(need.calling for need in first) else WaterBasis.HELD
    named: dict[str, None] = {}  # a room two groups share is named once
    for need in first:
        key = need.group_id
        holding = callers if basis is WaterBasis.CALLING else state.called_by.get(key, ())
        named.update(dict.fromkeys(z.zone_id for z in rooms[key] if z.zone_id in holding))
    source = WaterSource(basis, tuple(need.group_id for need in first), tuple(named), unknown)
    after_pause = before.paused and any(need.calling for need in claiming)
    return WaterDecision(value, source, tuple(found), after_pause)


def _waiting_water(
    groups: Sequence[WaterGroup], needs: Sequence[GroupNeed], main_water: float
) -> float:
    """R3.4: the water while nobody calls or is held — the main curve's where a group takes it, or
    where there is no group; else the highest of the groups' own waters, each with its excess."""
    if any(group.choice is WaterChoice.MAIN for group in groups):
        return main_water
    return max((need.water + need.excess for need in needs), default=main_water)


def direct_cap(groups: Iterable[WaterGroup]) -> float | None:
    """R4.1, R4.5: the lowest ``highest`` among the groups without a mixer, which the boiler's
    water must never pass, whoever calls; ``None`` without one."""
    return min(
        (g.highest for g in groups if g.mixer is Mixer.NONE and g.highest is not None),
        default=None,
    )
