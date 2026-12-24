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
once. Each raises an alarm. None of it replaces the floor's own safety limiter, which control
requires to be confirmed (EN 1264-4 §4.2.2.5.1).

Where the close cannot be made (W41), the boiler's water is held at the circuit's maximum without
a hot reading's wait (``WaterHold``). A: a controller whose lowest is above the maximum cannot be
told to close (``cannot_close``) — held at once when the water is too hot, or its sensor is lost
while the controller shows a target above the maximum or has never shown one; a hold too hot water
began goes on through a lost sensor, whatever the target. Its lowest is still written where it
shows a higher target, never where it shows a lower one or none, so a "close" never opens the
valve. B: a close that has not gone out for ``STUCK_S`` while the sensor is lost.

The hand-back: A puts back the target found before control, never above the circuit's maximum and
inside the controller's range; B leaves the valve closed — the floor without heat rather than too
hot. Pure logic: the entities' readings come in as values, in °C.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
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
# A loop step counts a minute at most: a wall clock jumping forward is no hour of integral.
VALVE_MAX_DT_S = 60.0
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
    safety close has not gone out."""

    held: bool = False
    hot: bool = False
    shown: float | None = None
    unsent_since: float | None = None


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


def follow_valve_hold(hold: WaterHold, safety: Safety, *, unsent: bool, now: float) -> WaterHold:
    """B's hold after this step. ``unsent``: a safety close was tried and has not gone out. Held
    once that has lasted ``STUCK_S`` while the sensor is lost — with a reading ``Safety.stuck``
    protects —, until the close goes out or the sensor is back."""
    if not unsent:
        return WaterHold()
    since = _since(hold.unsent_since, now)
    held = safety.lost and (hold.held or now - since >= STUCK_S)
    return WaterHold(held, unsent_since=since)


# --- B: a valve that takes a position ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ValveDrive:
    """B's drive: whether control holds the valve, the loop's position (``output``, %), its last
    error past the neutral zone (K; ``None`` before its first step since closed), when it last
    stepped, and what it last wrote (%), when."""

    holding: bool = False
    output: float = VALVE_CLOSED
    error: float | None = None
    loop_at: float | None = None
    position: float | None = None
    written_at: float | None = None
    state: DriveState = DriveState.IDLE


def _closed(drive: ValveDrive, now: float, state: DriveState) -> tuple[ValveDrive, float | None]:
    """The valve closed at once — never delayed — and the loop started afresh from closed."""
    write = not drive.holding or drive.position is None or drive.position > VALVE_CLOSED
    written_at = now if write else drive.written_at
    closed = ValveDrive(True, VALVE_CLOSED, None, None, VALVE_CLOSED, written_at, state)
    return closed, VALVE_CLOSED if write else None


def _outside_band(error: float) -> float:
    """The error the loop acts on: none within the neutral zone, ``VALVE_DEADBAND_K``."""
    return 0.0 if abs(error) <= VALVE_DEADBAND_K + _EPSILON else error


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
    is written once it differs by ``VALVE_MIN_CHANGE_PCT`` from the last written."""
    reading = usable(mixed)
    if closed or reading is None:
        return _closed(drive, now, DriveState.SAFETY)
    if not claims:
        return _closed(drive, now, DriveState.IDLE)
    raw = min(target, maximum) - reading
    error = _outside_band(raw)
    output, last, loop_at = drive.output, drive.error, drive.loop_at
    due = loop_at is None or loop_at > now or now - loop_at >= VALVE_INTERVAL_S - _EPSILON
    if due:
        dt = 0.0 if loop_at is None else min(VALVE_MAX_DT_S, max(0.0, now - loop_at))
        if heating:
            previous = 0.0 if last is None else last  # from closed: the first move is the error's
            move = VALVE_KP * (error - previous) + VALVE_KP / VALVE_TI_S * error * dt
            move = max(-VALVE_CLOSE_STEP_PCT, min(VALVE_OPEN_STEP_PCT, move))
            output = max(VALVE_CLOSED, min(VALVE_OPEN, output + move))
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
        or (due and abs(output - position) >= VALVE_MIN_CHANGE_PCT - _EPSILON)
    )
    after = ValveDrive(
        True,
        output,
        last,
        loop_at,
        output if write else position,
        now if write else drive.written_at,
        state,
    )
    return after, output if write else None


def hand_back_valve(drive: ValveDrive) -> tuple[ValveDrive, float | None]:
    """B's hand-back: the valve left closed — the floor without heat rather than too hot; nothing
    where control never held it."""
    if not drive.holding:
        return drive, None
    return ValveDrive(), VALVE_CLOSED
