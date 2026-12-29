"""I28: a circuit behind a mixing valve the plugin runs (the owner's decisions of 2026-12-09, the
values from the literature the owner asked for).

The plugin works out the circuit's water — one temperature, or a curve of its own on the house's
one effective outdoor temperature (I28.2: the makers damp the outdoor temperature once, for the
building — ``core.curve.outdoor_time_constant``; every curve reads the same value) — and drives
the valve: **A** writes that target to a controller that runs the valve itself; **B** runs the
valve's position from the mixed water's sensor with an incremental proportional-integral loop. The
boiler's water is the highest need among the circuits that heat (``core.water``): a mixed circuit's
need is its target plus its own excess (``MixingCircuit.excess``, W32).

Every drive (I28.4): never above the circuit's maximum; the mixed water above that maximum by
``OVERHEAT_K`` for ``OVERHEAT_S`` closes the valve — A: the target to its lowest — until it is back
at or below the maximum; still that hot ``STUCK_S`` after the close, the valve does not close: the
boiler's water is capped at the circuit's maximum until the mixed water is back at or below it
(Wolf locks the boiler when its mixer does not close). The mixed water's sensor lost (unknown,
unavailable, not a number, outside its plausible range or past its age limit) closes the valve at
once. B sends its close whatever it wrote last — somebody may have opened the valve since — and
again every ``CLOSE_REPEAT_S`` while the close lasts (W60). Each raises an alarm. None of it
replaces the floor's own safety limiter, which control requires to be confirmed (EN 1264-4
§4.2.2.5.1).

Where the close cannot be made (W41), the boiler's water is held at the circuit's maximum without
a hot reading's wait (``WaterHold``). A: a controller whose lowest is above the maximum cannot be
told to close (``cannot_close``) — held at once when the water is too hot, or its sensor is lost
while the controller shows a target above the maximum or has never shown one; a hold too hot water
began goes on through a lost sensor, whatever the target. Its lowest is still written where it
shows a higher target, never where it shows a lower one or none, so a "close" never opens the
valve. B, while the sensor is lost: a close that has not gone out for ``STUCK_S``, or a valve whose
last known position is still open so long after it (W60); a repeat that fails starts nothing.

W58, where the boiler's setpoint goes up at once (``WaterStep``: a group joins the water): a valve
B already regulates goes in that very step to X, a position narrower by as much as the water will
be warmer (``position_for``), and stands there for ``X_HOLD_S`` of heating. For a while after it
the loop reopens more quickly. Beside such a valve the setpoint goes up at once only where the
valve can take X (``can_take``).

W58, while hot water takes the heat from the rooms: B's valve only closes, and stands no wider than
the boiler's measured water allows (``wide_open``), so that the hot water left in the pipes meets no
wide-open valve. Hot water that lasts longer is believed less: the valve may open then, up to
``HOT_WATER_WIDER`` times that limit, and in the end is free. After it the loop reopens more
quickly for a while. With or without hot water, mixed water far above its target closes the valve
by a share of its position (``_in_proportion``). ``ValveRule`` tells which rule holds the valve.

The hand-back: A puts back the target found before control, never above the circuit's maximum and
inside the controller's range; B leaves the valve closed — the floor without heat rather than too
hot. Pure logic: the entities' readings come in as values, in °C.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType

from .curve import HeatingCurve
from .guards import HELD_REFRESH_S
from .installation import Circuit, CircuitControl, MixingDrive, MixingTarget
from .water import EXCESS_BOUNDS_K, EXCESS_DEFAULT_K

# W32 (the owner, 2026-12-24): the kinds of circuit with a mixer whose settings ask how much
# warmer than its own water the boiler's must be, each with its first value, K — the one that holds
# where none, or a wrong one, is stored. The one list: a kind added here has the field; of the
# circuits run by other automation only those the user said have a mixer (``excess_first``).
EXCESS_FIRST_K: Mapping[CircuitControl, float] = MappingProxyType(
    {
        CircuitControl.MIXING_VALVE: EXCESS_DEFAULT_K,
        CircuitControl.PASSIVE_FIXED: 10.0,
        CircuitControl.SEPARATE: EXCESS_DEFAULT_K,
        # The boiler's own module: in force on EMS-ESP only; over ESPHome the boiler adds its own.
        CircuitControl.THROUGH_BOILER: EXCESS_DEFAULT_K,
    }
)

# The floor's protection (the plan, confirmed by the literature): the mixed water this far above
# the circuit's maximum for this long closes the valve and raises the alarm; it opens again once
# the water is back at or below the maximum. 2 K keeps a sensor's resolution and a valve's small
# overshoot from tripping it; 60 s keeps a slug of hot water passing the sensor from it.
OVERHEAT_K = 2.0
OVERHEAT_S = 60.0
# The second stage (Wolf's mixer module locks the boiler when the mixer does not close): still
# above the maximum + ``OVERHEAT_K`` one valve run time plus ``OVERHEAT_S`` after the close, the
# valve does not close — the boiler's water is capped at the circuit's maximum, with its alarm.
# A valve's run time: 120 s by default in the makers' mixing modules (Siemens RVS46, 30–873 s;
# Buderus, 10–600 s), as the I28 literature note reads them.
VALVE_RUN_S = 120.0
STUCK_S = VALVE_RUN_S + OVERHEAT_S
# A: the target written while the valve is closed — the entity's own lowest; where the entity
# tells none, this: a water temperature no floor or radiator heats with.
CLOSED_TARGET_C = 10.0
# A (the literature): a target is written again only on a change of at least this — or the
# entity's own step where that is larger —, ordinary writes at most once a minute; a safety write
# goes at once. The controller's own loop does the rest. A held target is sent again every
# ``HELD_REFRESH_S`` (``core.guards``: every 5 minutes), as the boiler's held writes are.
TARGET_STEP_K = 0.5
TARGET_INTERVAL_S = 60.0
TARGET_REFRESH_S = HELD_REFRESH_S
# B (the literature): an incremental — velocity — PI loop sampled every 30 s, a choice of ours
# between the makers' (Kromschröder Lago samples every 100 s with 10-s pulses; ESBE updates once a
# minute) — medium confidence, to be checked in the simulator. Its gain 2.5 % per K (Siemens
# RVL470: proportional band Xp 32 K, about 3 %/K;
# Danfoss ECL alike), its integral time 240 s (Siemens: Tn 120 s, Danfoss 50 s — slower is the
# cautious side; much slower would keep the floor off its target). A neutral zone of ±0.5 K: the
# valve does not hunt around its target.
VALVE_INTERVAL_S = 30.0
VALVE_KP = 2.5
VALVE_TI_S = 240.0
VALVE_DEADBAND_K = 0.5
# B: each loop step opens the valve by 5 % at most and closes it by 20 % at most — closing, the
# cautious way, goes faster; a safety close goes to 0 % at once. A move under 1 % is not written:
# the loop keeps it until it adds up.
VALVE_OPEN_STEP_PCT = 5.0
VALVE_CLOSE_STEP_PCT = 20.0
VALVE_MIN_CHANGE_PCT = 1.0
VALVE_CLOSED = 0.0
VALVE_OPEN = 100.0
# B, W60: a close for safety is sent again this often while it lasts, and a valve that reports more
# than this counts as open: many report a percent or three when closed (assumed).
CLOSE_REPEAT_S = 60.0
VALVE_OPEN_READ_PCT = 5.0
# A loop step counts a minute at most: a wall clock jumping forward is no hour of integral.
VALVE_MAX_DT_S = 60.0
# B, W58 (``plan-w55-water-rise.md``, "First part"; the figures from its simulation): X is taken
# where the setpoint goes up at once by at least this, and stands for this time of heating.
X_MIN_RISE_K = 3.0
X_HOLD_S = 120.0
# X is worked out with the circuit's return this far below its target — assumed: no sensor is asked
# for — and no water counted as less than this far above the target. The boiler's reading counts as
# this far above the setpoint before at most: one stuck high still closes the valve.
X_RETURN_BELOW_K = 5.0
X_WATER_ABOVE_K = 1.0
X_FLOW_RISE_K = 3.0
# The boiler's reading must leave X something to do, more than this far below the new setpoint, and
# be no more than this cooler than the mixed water: nothing cooler can feed that.
X_FLOW_MARGIN_K = 1.0
# After X, and after hot water, the loop's integral time is this short for this long, while the
# mixed water is more than this far below its target and the boiler's water has come: X often
# closes a little too far, and hot water leaves the circuit cool. No maker reopens a valve more
# quickly after hot water: the owner's decision of 2026-12-29, on the simulation.
REOPEN_S = 600.0
REOPEN_TI_S = 48.0
REOPEN_SHORT_K = 1.0
# While hot water takes the heat, and for the tail after it, the valve does not open: no heat comes
# then, and the hot water left in the pipes would meet a valve opened wide (Viessmann, Sorel, TECH
# and Buderus let no mixer open for it).
HOT_WATER_TAIL_S = 120.0
# Nor does it stand wider than the boiler's water allows (``wide_open``) once that water is more
# than this far above the setpoint. The mixing law is textbook; that it limits a valve is ours.
HOT_WATER_RISE_K = 5.0
# Hot water is believed for so long, and its tail: a signal may lie. Then the valve may open, up to
# this many times the limit, at any water; after the most it is free. Makers believe it for 20 to
# 60 minutes, but their boilers go over to heating then and cool: here the limit is what makes
# 20 minutes safe. The factor is from the simulation alone (``plan-w58-calm-valve.md``).
HOT_WATER_BELIEVED_S = 1200.0
HOT_WATER_WIDER = 1.5
HOT_WATER_MOST_S = 7200.0
# A valve's position goes with the share of hot water it lets in to this power: one maker's valve,
# read off its chart (ESBE VRG130). For the limit and the closing below, not for X.
WATER_SHARE_POWER = 0.6
# Mixed water more than this far above its target — or more than the neutral zone above the
# circuit's maximum, where that is nearer — closes the valve by a share of its position, by this
# many % a step at most. Makers sell closing faster than opening; that the step grows with the
# position is ours, from the simulation.
CLOSE_IN_PROPORTION_K = 3.0
CLOSE_IN_PROPORTION_STEP_PCT = 10.0
# A valve whose circuit claims nothing counts as closed once written closed for so long.
IDLE_CLOSED_S = 240.0
_EPSILON = 1e-9
# What the options form takes for a circuit's maximum, °C (``config.CIRCUIT_BOUNDS["max_flow"]``
# reads it here). W42: a stored maximum outside it is not trusted to cap what a notice names.
CIRCUIT_MAXIMUM_BOUNDS_C: tuple[float, float] = (20.0, 90.0)


class DriveState(StrEnum):
    """What a mixing circuit's drive does now, as Control state shows it."""

    OFF = "off"  # control does not drive the valve: switched off, blocked or handed back
    RECOGNITION = "recognition"  # nothing new is written in the recognition period
    IDLE = "idle"  # B: the circuit claims nothing of the boiler's water — the valve closed
    SAFETY = "safety"  # closed for safety: the mixed water too hot, or its sensor lost
    REGULATING = "regulating"  # A: the target written; B: the loop moves the valve
    HELD = "held"  # B: the boiler does not heat — the valve held where it is
    FULL_OPEN = "full_open"  # B: fully open and still short of the target
    NO_VALUE = "no_value"  # A: the entity takes no value at or below the maximum


class ValveRule(StrEnum):
    """B, W58: which rule holds the valve now, as Control state shows it: the first that is true."""

    STEP = "step"  # X stands
    HOT_WATER_LIMIT = "hot_water_limit"  # at the limit the boiler's water sets in hot water
    HOT_WATER = "hot_water"  # hot water heats: the valve only closes
    PROPORTION = "proportion"  # the mixed water far too warm: closed by a share of the position
    REOPENING = "reopening"  # opening more quickly, after X or hot water
    LOOP = "loop"  # the ordinary loop


class SafetyCause(StrEnum):
    TOO_HOT = "too_hot"
    SENSOR_LOST = "sensor_lost"


def excess_first(control: CircuitControl, has_mixer: bool | None = None) -> float | None:
    """W32: the excess a circuit of this kind starts with, K; ``None`` for one without a mixer. A
    circuit run by other automation has one only once the user said it has a mixer
    (``has_mixer``, which no other kind reads)."""
    if control is CircuitControl.SEPARATE and has_mixer is not True:
        return None
    return EXCESS_FIRST_K.get(control)


def excess_of(circuit: Circuit) -> float | None:
    """W32: a circuit's excess in force, K — the user's, else its kind's first value; ``None`` for
    a circuit without one (``excess_first``)."""
    first = excess_first(circuit.control, circuit.has_mixer)
    return first if first is None or circuit.water_excess is None else circuit.water_excess


@dataclass(frozen=True, slots=True)
class MixingCircuit:
    """A mixing circuit the plugin runs, as control reads it. ``zones``: its rooms (``every_room``:
    the only circuit, every room is its). Its curve reads the house's effective outdoor
    temperature, as every curve does (I28.2). ``excess``: how much warmer than its target — not its
    maximum — the boiler's water must be while the circuit heats, K (W32, the user's field): a
    valve only mixes the boiler's water down, and needs it warmer to hold its target against the
    circuit's return. 5 K at first, as Siemens RVS46 and Buderus RC310 have it."""

    circuit_id: str
    maximum: float
    target_mode: MixingTarget = MixingTarget.FIXED
    fixed: float | None = None
    curve: HeatingCurve | None = None
    drive: MixingDrive = MixingDrive.TARGET
    zones: frozenset[str] = frozenset()
    every_room: bool = False
    excess: float = EXCESS_DEFAULT_K

    def __post_init__(self) -> None:
        if not math.isfinite(self.maximum):
            raise ValueError("a mixing circuit needs a finite maximum")
        if self.target_mode is MixingTarget.FIXED and (
            self.fixed is None or not math.isfinite(self.fixed)
        ):
            raise ValueError("a fixed target must be a number")
        if self.target_mode is MixingTarget.CURVE and self.curve is None:
            raise ValueError("a curve target needs its curve")
        excess = _finite(self.excess)
        if excess is None or not EXCESS_BOUNDS_K[0] <= excess <= EXCESS_BOUNDS_K[1]:
            raise ValueError("the excess must be a number within its bounds")

    def target(self, outdoor: float | None) -> float:
        """Its water now, never above its maximum: the fixed temperature, or its curve at
        ``outdoor`` — the house's effective outdoor temperature. Without one, its curve at its
        design point, as the main curve's fallback (``core.controller.fallback_setpoint``)."""
        if self.target_mode is MixingTarget.FIXED:
            assert self.fixed is not None
            value = self.fixed
        else:
            assert self.curve is not None
            at = self.curve.design_outdoor if outdoor is None else outdoor
            value = self.curve.flow(at)
        return min(value, self.maximum)


# --- safety ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Safety:
    """The mixed water's watch: since when it has been too hot, whether that closed the valve
    (``tripped``) and when, whether the valve does not close (``stuck``: the boiler's water capped
    at the circuit's maximum), and whether its sensor is lost."""

    hot_since: float | None = None
    tripped: bool = False
    tripped_at: float | None = None
    stuck: bool = False
    lost: bool = False

    @property
    def closes(self) -> bool:
        return self.tripped or self.lost

    @property
    def cause(self) -> SafetyCause | None:
        if self.tripped:
            return SafetyCause.TOO_HOT
        return SafetyCause.SENSOR_LOST if self.lost else None


def _since(at: float | None, now: float) -> float:
    """When a wait began; one later than now — the clock set back — starts again now."""
    return now if at is None or at > now else at


def usable(mixed: float | None) -> float | None:
    """A reading the drives may use: a finite number, else ``None`` (lost)."""
    if mixed is None or isinstance(mixed, bool) or not math.isfinite(mixed):
        return None
    return float(mixed)


def follow_safety(safety: Safety, mixed: float | None, maximum: float, now: float) -> Safety:
    """The watch after this step. ``mixed``: the mixed water's fresh reading in °C, ``None``
    where unknown, unavailable or stale. Lost at once without a reading; too hot once above
    ``maximum`` + ``OVERHEAT_K`` for ``OVERHEAT_S``, and the valve not closing once still that hot
    ``STUCK_S`` after; both end once the water is back at or below ``maximum`` — a lost reading
    neither starts nor ends them."""
    reading = usable(mixed)
    if reading is None:
        return replace(safety, lost=True, hot_since=None)
    if reading > maximum + OVERHEAT_K:
        hot_since = _since(safety.hot_since, now)
        if not safety.tripped:
            tripped = now - hot_since >= OVERHEAT_S
            return Safety(hot_since, tripped, now if tripped else None)
        tripped_at = _since(safety.tripped_at, now)
        stuck = safety.stuck or now - tripped_at >= STUCK_S
        return Safety(hot_since, True, tripped_at, stuck)
    if reading > maximum and safety.tripped:
        return Safety(None, True, _since(safety.tripped_at, now), safety.stuck)
    return Safety()


# --- A: a controller that takes a target -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EntityLimits:
    """What a target entity takes: its lowest, its highest and its step, where it tells them."""

    low: float | None = None
    high: float | None = None
    step: float | None = None


@dataclass(frozen=True, slots=True)
class TargetDrive:
    """A's drive: whether control holds the entity, the target found there before it took it —
    put back at the hand-back —, and what it last wrote, when."""

    holding: bool = False
    found: float | None = None
    written: float | None = None
    written_at: float | None = None


def _on_step(value: float, limits: EntityLimits, highest: float) -> float | None:
    """``value`` on the entity's step from its lowest, inside its limits and never above
    ``highest``; rounded down where a step up would pass ``highest``."""
    low, step = limits.low, limits.step
    if step is None or step <= 0:
        return value
    base = 0.0 if low is None else low
    n = round((value - base) / step)
    if base + n * step > highest + _EPSILON:
        n = math.floor((highest - base) / step + _EPSILON)
    if low is not None and base + n * step < low - _EPSILON:
        return None
    return round(base + n * step, 6)


_UNKNOWN_LIMITS = EntityLimits()


def _mixed_up(limits: EntityLimits) -> bool:
    """A lowest above the highest: such a range tells nothing to rely on."""
    return limits.low is not None and limits.high is not None and limits.low > limits.high


def cannot_close(limits: EntityLimits, maximum: float) -> bool:
    """W41: the controller cannot be told to close the valve — its lowest is known and above the
    circuit's maximum. An unknown lowest does not count, nor one above the entity's own highest:
    there ``Safety.stuck`` protects after its wait, as for any valve."""
    low = usable(limits.low)
    return low is not None and low > maximum + _EPSILON and not _mixed_up(limits)


def target_wanted(
    target: float,
    maximum: float,
    limits: EntityLimits,
    *,
    closed: bool,
    shown: float | None = None,
) -> float | None:
    """The value A writes: while closed, the entity's lowest (``CLOSED_TARGET_C`` where it tells
    none); else ``target`` within the circuit's maximum and the entity's limits, on its step.
    Never above the maximum: ``None`` where the entity takes no value at or below it — but for a
    close the controller cannot make (``cannot_close``): its lowest, only where the target it
    shows (``shown``) is above that, so a close never opens the valve."""
    highest = maximum if limits.high is None else min(maximum, limits.high)
    if closed:
        low = usable(limits.low)
        if low is not None and cannot_close(limits, maximum):
            now_shown = usable(shown)
            return low if now_shown is not None and now_shown > low + _EPSILON else None
        value = CLOSED_TARGET_C if low is None else low
        return value if value <= maximum + _EPSILON else None
    if limits.low is not None and limits.low > highest + _EPSILON:
        return None
    value = min(target, highest)
    if limits.low is not None:
        value = max(value, limits.low)
    return _on_step(value, limits, highest)


def drive_target(
    drive: TargetDrive,
    wanted: float | None,
    now: float,
    *,
    found: float | None = None,
    read_back: float | None = None,
    step: float | None = None,
    urgent: bool = False,
) -> tuple[TargetDrive, float | None]:
    """What A writes now, and its drive after. The first write takes the entity, keeping
    ``found`` (its target before control) for the hand-back. Then, at most once every
    ``TARGET_INTERVAL_S``, a change of at least ``TARGET_STEP_K`` — or the entity's ``step`` where
    larger —, the entity's own value (``read_back``) that far from the one written, or the held
    target again once ``TARGET_REFRESH_S`` has passed. ``urgent`` (a safety close, a maximum
    lowered below the value written) goes out at once where it is below the value written, or
    below the one the entity shows; the value already written, not shown yet, waits as any."""
    if wanted is None:
        return drive, None
    if not drive.holding:
        return TargetDrive(True, found, wanted, now), wanted
    written = drive.written
    least = max(TARGET_STEP_K, step or 0.0) - _EPSILON
    changed = written is None or abs(wanted - written) >= least
    drifted = written is not None and read_back is not None and abs(read_back - written) >= least
    if urgent and written is not None:
        below_shown = read_back is not None and wanted < read_back - _EPSILON
        if wanted < written - _EPSILON or (below_shown and wanted > written + _EPSILON):
            return replace(drive, written=wanted, written_at=now), wanted
    at = drive.written_at
    due = at is None or at > now or now - at >= TARGET_INTERVAL_S
    stale = at is None or at > now or now - at >= TARGET_REFRESH_S
    if due and (changed or drifted):
        return replace(drive, written=wanted, written_at=now), wanted
    if stale and written is not None:
        return replace(drive, written_at=now), written
    return drive, None


def hand_back_target(
    drive: TargetDrive,
    maximum: float,
    limits: EntityLimits = _UNKNOWN_LIMITS,
    *,
    shown: float | None = None,
) -> tuple[TargetDrive, float | None]:
    """A's hand-back: the target found before control put back, never above the circuit's
    ``maximum`` and moved into the entity's range (W41), which would refuse it otherwise; nothing
    where control never held the entity, or found nothing there. A controller that takes nothing
    at or below the maximum (``cannot_close``) gets its lowest where it shows a higher target
    (``shown``), else nothing. The drive lets go in every case."""
    if not drive.holding:
        return drive, None
    found = drive.found
    if found is None:
        return TargetDrive(), None
    if cannot_close(limits, maximum):
        return TargetDrive(), target_wanted(found, maximum, limits, closed=True, shown=shown)
    value = min(found, maximum)
    if not _mixed_up(limits):
        if limits.high is not None:
            value = min(value, limits.high)
        if limits.low is not None:
            value = max(value, limits.low)
    return TargetDrive(), value


def _finite(value: object) -> float | None:
    """A finite number, else ``None``: a boolean, text, NaN or an infinity is none."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def told_temperature(
    found: object,
    maximum: object,
    bounds: tuple[float, float] = CIRCUIT_MAXIMUM_BOUNDS_C,
) -> float | None:
    """W42: the temperature a notice may tell the user to set a controller left held to: the
    target found before control (``found``), never above the circuit's maximum stored with it
    (``maximum``). Not known (``None``) where either is no finite number, or the maximum lies
    outside what the form takes for one (``bounds``, °C): a notice never names a temperature
    that may be above the floor's limit."""
    before = _finite(found)
    highest = _finite(maximum)
    if before is None or highest is None:
        return None
    low, high = bounds
    if not low <= highest <= high:
        return None
    return min(before, highest)


# --- W41: the boiler's water held where the valve cannot be closed -----------------------------


@dataclass(frozen=True, slots=True)
class WaterHold:
    """W41: whether the boiler's water is held at the circuit's maximum because its valve could
    not be closed, beside ``Safety.stuck``. ``hot``: too hot water was among its reasons.
    ``shown``: A, the last target the controller showed, °C. ``unsent_since``: B, since when a
    safety close has not gone out, or the valve has counted as open in spite of it. ``seen_open``:
    B, whether the last position the valve reported, while the drive holds it, was open."""

    held: bool = False
    hot: bool = False
    shown: float | None = None
    unsent_since: float | None = None
    seen_open: bool = False


def follow_target_hold(
    hold: WaterHold,
    safety: Safety,
    *,
    mixed: float | None,
    shown: float | None,
    maximum: float,
    blocked: bool,
) -> WaterHold:
    """A's hold after this step. ``blocked``: the controller cannot close now (``cannot_close``);
    ``shown``: the target it shows, ``None`` where it shows none now — the last one counts then.
    It starts at once where the controller cannot close and the water is too hot (the safety has
    tripped), or the sensor is lost while the target is above the maximum or was never shown.
    A lost sensor with a target at or below the maximum starts nothing and ends a hold a lost
    sensor began: the controller goes on with its own loop. After too hot water it ends none, and
    starts one where the safety is still tripped: the water ran too hot with that target, so the
    controller was not regulating. With a reading, a hold goes on while the water is above the
    maximum — after too hot water also until the target is at or below it."""
    shown_now = usable(shown)
    last = hold.shown if shown_now is None else shown_now
    above = last is None or last > maximum + _EPSILON
    reading = usable(mixed)
    hot = safety.tripped or (hold.held and hold.hot)
    if reading is None:
        held = (hold.held or blocked) and (hot or above)
    elif hold.held:
        held = reading > maximum or (hot and above)
    else:
        held = blocked and safety.tripped
    return WaterHold(held, held and hot, last)


def follow_valve_hold(
    hold: WaterHold,
    safety: Safety,
    *,
    unsent: bool,
    shown: float | None = None,
    now: float,
) -> WaterHold:
    """B's hold after this step. ``unsent``: a safety close was tried and has not gone out, the
    last position written still an open one — a failed repeat of a close that did is not meant.
    ``shown``: the position the valve reports as the step begins, %, ``None`` where it reports none
    or the drive does not hold it. Held once the close has not gone out, or the valve has been open
    while the sensor is lost (W60), for ``STUCK_S`` together — a valve that only travels is closed
    by then — and the sensor is lost: with a reading ``Safety.stuck`` protects. Until the close is
    out and the valve is not open, or the sensor is back. Open is a valve that reports more than
    ``VALVE_OPEN_READ_PCT``, and one that reports nothing usable now and did so last, before the
    close or during it; one that has never reported a position is not."""
    position = usable(shown)
    seen_open = hold.seen_open
    if position is not None:
        seen_open = position > VALVE_OPEN_READ_PCT + _EPSILON
    if not unsent and not (safety.lost and seen_open):
        return WaterHold(seen_open=seen_open)
    since = _since(hold.unsent_since, now)
    held = safety.lost and (hold.held or now - since >= STUCK_S)
    return WaterHold(held, unsent_since=since, seen_open=seen_open)


# --- B: a valve that takes a position ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class WaterStep:
    """W58: the boiler's setpoint going up at once, °C: the one commanded in the step before, and
    the one this step commands."""

    previous: float
    setpoint: float


@dataclass(frozen=True, slots=True)
class ValveDrive:
    """B's drive: whether control holds the valve, the loop's position (``output``, %), its last
    error past the neutral zone (K; ``None`` before its first step since closed), when it last
    stepped, and what it last wrote (%), when. ``closed_since``: since when it has been written
    closed, as this session knows it — from the last close sent.

    W58: ``output`` is X while ``x_left_s``, the heating time X still has to stand, is above 0;
    ``x_seen_at``: the step that time is counted up to. ``x_over_at``: when X's time ended, or the
    last step with hot water (for ``REOPEN_S``; ``None`` once that is over). ``x_setpoint``: the
    setpoint X was taken for, or that step's. ``rule``: which rule holds the valve, ``None`` where
    closed, held or handed back; it is only shown, so two drives alike but for it are equal."""

    holding: bool = False
    output: float = VALVE_CLOSED
    error: float | None = None
    loop_at: float | None = None
    position: float | None = None
    written_at: float | None = None
    state: DriveState = DriveState.IDLE
    closed_since: float | None = None
    x_left_s: float = 0.0
    x_seen_at: float | None = None
    x_over_at: float | None = None
    x_setpoint: float | None = None
    rule: ValveRule | None = field(default=None, compare=False)

    @property
    def at_x(self) -> bool:
        """X stands now: the loop moves nothing."""
        return self.x_left_s > 0


def _close_due(written_at: float | None, now: float) -> bool:
    """W60: whether a close for safety that lasts is sent again: ``CLOSE_REPEAT_S`` after the last
    write, or where that is not known or lies ahead (the clock set back)."""
    if written_at is None or written_at > now:
        return True
    return now - written_at >= CLOSE_REPEAT_S - _EPSILON


def _closed(
    drive: ValveDrive, now: float, state: DriveState, owed: bool = False
) -> tuple[ValveDrive, float | None]:
    """The valve closed at once — never delayed — and the loop started afresh from closed, X and
    its marks gone. Written where the last write was no close, or a write is ``owed``; for safety
    also where the close begins at this step, and every ``CLOSE_REPEAT_S`` while it lasts (W60):
    the valve may stand open though the last write closed it."""
    write = owed or not drive.holding or drive.position is None or drive.position > VALVE_CLOSED
    if state is DriveState.SAFETY:
        write = write or drive.state is not DriveState.SAFETY or _close_due(drive.written_at, now)
    written_at = now if write else drive.written_at
    since = now if write else _since(drive.closed_since, now)
    closed = ValveDrive(
        True, VALVE_CLOSED, None, None, VALVE_CLOSED, written_at, state, closed_since=since
    )
    return closed, VALVE_CLOSED if write else None


def _outside_band(error: float) -> float:
    """The error the loop acts on: none within the neutral zone, ``VALVE_DEADBAND_K``."""
    return 0.0 if abs(error) <= VALVE_DEADBAND_K + _EPSILON else error


def position_for(position: float, *, target: float, flow: float, step: WaterStep) -> float:
    """W58: X. ``position`` serves the boiler's water as it is (``flow``); X serves the water of
    the new setpoint: ``position`` times the one's height above the circuit's return, assumed
    ``X_RETURN_BELOW_K`` below ``target``, over the other's. The flow counts as ``X_FLOW_RISE_K``
    above the setpoint before at most, neither as less than ``X_WATER_ABOVE_K`` above the target.
    Never wider than ``position``."""
    returning = target - X_RETURN_BELOW_K
    least = target + X_WATER_ABOVE_K
    now = max(min(flow, step.previous + X_FLOW_RISE_K), least) - returning
    then = max(step.setpoint, least) - returning
    return max(VALVE_CLOSED, min(position, position * now / then))


def can_take(
    drive: ValveDrive,
    *,
    target: float,
    mixed: float | None,
    flow: float | None,
    claims: bool,
    now: float,
) -> bool:
    """W58: whether this valve is ready for the boiler's setpoint to go up at once, but for what
    the caller knows: its entity there, its last write good, not closed for safety, no hot water.
    Control holds it and it stands at no X. While its circuit claims water: the boiler's water
    (``flow``) and the mixed water known, the boiler's no more than ``X_FLOW_MARGIN_K`` the cooler
    — else the reading is not of the water that feeds the valve. Else: written closed for
    ``IDLE_CLOSED_S`` in this session."""
    if not drive.holding or drive.at_x:
        return False
    if not claims:
        since = drive.closed_since
        return since is not None and now - since >= IDLE_CLOSED_S - _EPSILON
    reading, supply = usable(mixed), usable(flow)
    if reading is None or supply is None or usable(target) is None:
        return False
    return supply >= reading - X_FLOW_MARGIN_K - _EPSILON


def _running(since: float | None, now: float, lasts_s: float) -> float | None:
    """When a time of ``lasts_s`` began, while it runs; ``None`` once it is over. A start later
    than now — the clock set back — ends it."""
    return since if since is not None and 0.0 <= now - since < lasts_s else None


def _x_went_out(drive: ValveDrive) -> bool:
    """Whether the valve was told X: the position last written is X, or too near it to write."""
    position = drive.position
    return position is not None and abs(drive.output - position) < VALVE_MIN_CHANGE_PCT - _EPSILON


def _without_x(drive: ValveDrive) -> ValveDrive:
    """The drive once X stands no more: the loop goes on from X — from the position last written
    where X never went out."""
    output = drive.output
    if drive.at_x and drive.position is not None and not _x_went_out(drive):
        output = drive.position
    return replace(drive, output=output, x_left_s=0.0, x_seen_at=None)


def _follow_x(drive: ValveDrive, now: float) -> ValveDrive:
    """X's time and the mark after it at this step, before the loop's. The time counts from a step
    that commanded heating, ``VALVE_MAX_DT_S`` a step at most; a clock set back ends it, and no
    mark outlives that. An X that never went out leaves none either."""
    if not drive.at_x:
        return replace(drive, x_over_at=_running(drive.x_over_at, now, REOPEN_S))
    passed = 0.0 if drive.x_seen_at is None else now - drive.x_seen_at
    heated = 0.0 if drive.state is DriveState.HELD else min(VALVE_MAX_DT_S, passed)
    left = drive.x_left_s - heated
    if passed >= 0 and left > _EPSILON:
        return replace(drive, x_left_s=left, x_seen_at=now)
    out = passed >= 0 and _x_went_out(drive)
    return replace(_without_x(drive), x_over_at=now if out else None)


def _take_x(
    drive: ValveDrive, target: float, step: WaterStep | None, flow: float | None, now: float
) -> ValveDrive:
    """The drive at X, where the setpoint goes up at once by ``X_MIN_RISE_K`` or more and the
    boiler's water is known. Only a valve that already regulates takes it: one that starts from
    closed at this step starts as ever."""
    if step is None or flow is None or not drive.holding or drive.error is None:
        return drive
    if step.setpoint - step.previous < X_MIN_RISE_K - _EPSILON:
        return drive
    stands = drive.output if drive.position is None else min(drive.output, drive.position)
    return replace(
        drive,
        output=position_for(stands, target=target, flow=flow, step=step),
        x_left_s=X_HOLD_S,
        x_seen_at=now,
        x_over_at=None,
        x_setpoint=step.setpoint,
    )


def wide_open(target: float, flow: float) -> float:
    """W58: the position, %, at which boiler water of ``flow`` gives what a wide-open valve gives
    with water ``X_WATER_ABOVE_K`` above ``target``, the circuit's return assumed
    ``X_RETURN_BELOW_K`` below it as for X. The hotter the water, the narrower; 100 % where it is
    no hotter than that."""
    least = X_RETURN_BELOW_K + X_WATER_ABOVE_K
    above = max(flow, target + X_WATER_ABOVE_K) - target + X_RETURN_BELOW_K
    return VALVE_OPEN * math.pow(least / above, WATER_SHARE_POWER)


@dataclass(frozen=True, slots=True)
class _HotWater:
    """W58: what hot water asks of the valve at this step. ``only_closes``: it opens nothing.
    ``limit``: the widest it may stand, %; ``None``: any. ``reopens``: the quicker reopening may
    hold at this step."""

    only_closes: bool
    limit: float | None
    reopens: bool


def _hot_water(
    target: float, flow: float | None, setpoint: float | None, *, lasts: bool, believed: bool
) -> _HotWater:
    """``lasts``: hot water takes the heat, or did a moment ago; ``believed``: it has not lasted
    too long. Told — both —, the limit holds only where the boiler's water is well above the
    setpoint; after that at any water, and wider. With the boiler's water unknown there is none,
    and the valve only closes."""
    told = lasts and believed
    limit = None
    if lasts and flow is not None:
        well_above = setpoint is not None and flow > setpoint + HOT_WATER_RISE_K + _EPSILON
        if not told:
            limit = HOT_WATER_WIDER * wide_open(target, flow)
        elif well_above:
            limit = wide_open(target, flow)
    return _HotWater(
        only_closes=told or (lasts and flow is None),
        limit=None if limit is None or limit > VALVE_OPEN else limit,
        reopens=not told,  # the one condition of the quicker reopening while hot water lasts
    )


def _in_proportion(position: float, over: float, room: float) -> float | None:
    """W58: the least the valve closes, as a move of 0 % or less, with the mixed water ``over`` K
    above its target; ``None`` where that is not too far. ``room``: how far the circuit's maximum
    is above the target. It aims at the place where this water would be the target again, the
    circuit's return assumed ``X_RETURN_BELOW_K`` below it, ``CLOSE_IN_PROPORTION_STEP_PCT`` a step
    at most."""
    if over <= min(CLOSE_IN_PROPORTION_K, max(0.0, room) + VALVE_DEADBAND_K) + _EPSILON:
        return None
    place = position * math.pow(X_RETURN_BELOW_K / (X_RETURN_BELOW_K + over), WATER_SHARE_POWER)
    return max(place - position, -CLOSE_IN_PROPORTION_STEP_PCT)


def _integral_s(drive: ValveDrive, short: float, flow: float | None, hot_water: _HotWater) -> float:
    """The loop's integral time: ``REOPEN_TI_S`` for ``REOPEN_S`` after X or hot water, while the
    mixed water is more than ``REOPEN_SHORT_K`` below its target (``short``) and the boiler's water
    is there."""
    if drive.x_over_at is None or drive.x_setpoint is None or flow is None:
        return VALVE_TI_S
    there = flow >= drive.x_setpoint - X_FLOW_MARGIN_K - _EPSILON
    quick = hot_water.reopens and there and short > REOPEN_SHORT_K + _EPSILON
    return REOPEN_TI_S if quick else VALVE_TI_S


def _loop_output(
    drive: ValveDrive,
    short: float,
    room: float,
    dt: float,
    flow: float | None,
    hot_water: _HotWater,
) -> float:
    """The loop's position, %, at a step ``dt`` after the last; ``short``: how far the mixed water
    is below its target, K; ``room``: how far the circuit's maximum is above it. In this order: the
    loop's move; in hot water only closing, and only where the mixed water is above the neutral
    zone; the closing in proportion; the bounds of a step and of the valve; and last hot water's
    limit, at once and whole, past a step's bound too."""
    error = _outside_band(short)
    last = 0.0 if drive.error is None else drive.error  # from closed: the first move is the error's
    integral_s = _integral_s(drive, short, flow, hot_water)
    move = VALVE_KP * (error - last) + VALVE_KP / integral_s * error * dt
    if hot_water.only_closes:
        move = min(0.0, move) if error < 0 else 0.0
    closing = _in_proportion(drive.output, -short, room)
    if closing is not None:
        move = min(move, closing)
    move = max(-VALVE_CLOSE_STEP_PCT, min(VALVE_OPEN_STEP_PCT, move))
    output = max(VALVE_CLOSED, min(VALVE_OPEN, drive.output + move))
    return output if hot_water.limit is None else min(output, hot_water.limit)


def _rule(
    drive: ValveDrive, short: float, room: float, flow: float | None, hot_water: _HotWater
) -> ValveRule:
    """Which rule holds a valve that heats, at a loop step or between two, in ``ValveRule``'s
    order; ``drive`` as this step leaves it. A position less than ``VALVE_MIN_CHANGE_PCT`` below
    hot water's limit, or still wider than it, counts as held by it."""
    limit = hot_water.limit
    if drive.at_x:
        return ValveRule.STEP
    if limit is not None and drive.output >= limit - VALVE_MIN_CHANGE_PCT - _EPSILON:
        return ValveRule.HOT_WATER_LIMIT
    if hot_water.only_closes:
        return ValveRule.HOT_WATER
    if _in_proportion(drive.output, -short, room) is not None:
        return ValveRule.PROPORTION
    if _integral_s(drive, short, flow, hot_water) < VALVE_TI_S:
        return ValveRule.REOPENING
    return ValveRule.LOOP


def drive_valve(
    drive: ValveDrive,
    *,
    target: float,
    maximum: float,
    mixed: float | None,
    claims: bool,
    closed: bool,
    heating: bool,
    now: float,
    step: WaterStep | None = None,
    flow: float | None = None,
    hot_water: bool = False,
    owed: bool = False,
    setpoint: float | None = None,
    hot_water_believed: bool = True,
) -> tuple[ValveDrive, float | None]:
    """What B writes now (a position, %), and its drive after. Closed — at once — while the
    safety holds (``closed``), its reading lost, or once the circuit no longer counts as heating
    (``claims`` false: no room of it has called for the hold after a call, ``core.water.hold_s``)
    — not at each off part of a TPI cycle, so the valve keeps regulating while the hold runs;
    makers close the valve while the circuit has no demand (Vaillant, Wolf, Kromschröder). Else,
    every ``VALVE_INTERVAL_S``, the incremental loop on the
    mixed water: a move of ``VALVE_KP`` times the error's change plus ``VALVE_KP`` /
    ``VALVE_TI_S`` times the error times the time — the error the target (never above
    ``maximum``) less the mixed water, nothing within ``VALVE_DEADBAND_K`` —, opening by
    ``VALVE_OPEN_STEP_PCT`` and closing by ``VALVE_CLOSE_STEP_PCT`` at most, the position within
    0–100 %; a move the bounds cut is lost, so nothing integrates while clamped. A new call starts
    from closed. While the boiler does not heat (``heating`` false) the valve is held. A position
    is written once it differs by ``VALVE_MIN_CHANGE_PCT`` from the last written; a close for safety
    always, and again while it lasts (``_closed``). ``owed``: the last write failed and the valve is
    there again — a circuit that calls for nothing then closes it once more, whatever was written
    last, for a safety close may be what did not go out (W60).

    W58: ``step``, the setpoint going up at once at this step, takes a valve that regulates to X
    (``position_for``), also while the boiler does not heat. While X stands the loop moves nothing,
    its error and its time kept up to date, and X is written at any step where the last write
    differs from it. After it the loop reopens more quickly (``REOPEN_S``). ``flow``: the boiler's
    measured water, fresh; ``setpoint``: the one this step commands.

    While hot water takes the heat from the rooms, now or within ``HOT_WATER_TAIL_S`` before
    (``hot_water``; the caller ends it after ``HOT_WATER_MOST_S``), the valve only closes and stands
    no wider than the boiler's water allows. Once hot water has lasted too long to be believed
    (``hot_water_believed`` false) it opens again, up to ``HOT_WATER_WIDER`` times that; after hot
    water the loop reopens more quickly, as after X. Mixed water far too warm closes the valve in
    proportion, hot water or not. None of it while X stands or the boiler does not heat."""
    reading = usable(mixed)
    if closed or reading is None:
        return _closed(drive, now, DriveState.SAFETY)
    if not claims:
        return _closed(drive, now, DriveState.IDLE, owed)
    supply, commanded = usable(flow), usable(setpoint)
    aim = min(target, maximum)
    drive = _take_x(_follow_x(drive, now), aim, step, supply, now)
    if hot_water and heating and not drive.at_x and commanded is not None:
        drive = replace(drive, x_over_at=now, x_setpoint=commanded)
    draw = _hot_water(aim, supply, commanded, lasts=hot_water, believed=hot_water_believed)
    raw, room = aim - reading, maximum - aim
    error = _outside_band(raw)
    output, last, loop_at = drive.output, drive.error, drive.loop_at
    due = loop_at is None or loop_at > now or now - loop_at >= VALVE_INTERVAL_S - _EPSILON
    if due:
        dt = 0.0 if loop_at is None else min(VALVE_MAX_DT_S, max(0.0, now - loop_at))
        if heating and not drive.at_x:
            output = _loop_output(drive, raw, room, dt, supply, draw)
        last, loop_at = error, now
    if not heating:
        state = DriveState.HELD
    elif output >= VALVE_OPEN - _EPSILON and error > 0:
        state = DriveState.FULL_OPEN
    else:
        state = DriveState.REGULATING
    position = drive.position
    write = (
        not drive.holding
        or position is None
        or ((due or drive.at_x) and abs(output - position) >= VALVE_MIN_CHANGE_PCT - _EPSILON)
    )
    after = replace(
        drive,
        holding=True,
        output=output,
        error=last,
        loop_at=loop_at,
        position=output if write else position,
        written_at=now if write else drive.written_at,
        state=state,
        closed_since=None,
    )
    rule = _rule(after, raw, room, supply, draw) if heating else None
    return replace(after, rule=rule), output if write else None


def unwritten_valve(before: ValveDrive, after: ValveDrive) -> ValveDrive:
    """The drive to go on with where the position ``after`` gave did not go out: ``before``, whose
    next step works its move, and hot water's limit, out again. W58: X is kept, with its time, and
    tried again while it stands; and an X that ended at this step — by its time, a close or a
    hand-back — has ended all the same. The marks of the quicker reopening, and the rule shown, are
    ``after``'s."""
    if after.at_x:
        return replace(after, position=before.position, written_at=before.written_at)
    return replace(
        _without_x(before),
        x_over_at=after.x_over_at,
        x_setpoint=after.x_setpoint,
        rule=after.rule,
    )


def hand_back_valve(drive: ValveDrive) -> tuple[ValveDrive, float | None]:
    """B's hand-back: the valve left closed — the floor without heat rather than too hot; nothing
    where control never held it."""
    if not drive.holding:
        return drive, None
    return ValveDrive(), VALVE_CLOSED
