"""I28: a circuit behind a mixing valve the plugin runs (the owner's decisions of 2026-12-09).

The plugin works out the circuit's water — one temperature, or a curve of its own on the
effective outdoor temperature its emitters' time constant gives (``core.curve.update_outdoor``,
the one averaging every curve goes through; ``core.curve.outdoor_time_constant``, the one place
that time constant is chosen) — and drives the valve: **A** writes that target to a controller
that runs the valve itself; **B** runs the valve's position from the mixed water's sensor with a
slow proportional-integral loop. The boiler's water is the highest need among the circuits that
claim it (``core.controller``): a mixed circuit's need is its target plus ``MIXING_MARGIN_K``.

Every drive (I28.4): never above the circuit's maximum; the mixed water above that maximum by
``OVERHEAT_K`` for ``OVERHEAT_S`` closes the valve — A: the target to its lowest — until it has
stayed at or below the maximum for ``OVERHEAT_CLEAR_S``; the mixed water's sensor lost (unknown,
unavailable, not a number, outside its plausible range or past its age limit) closes it at once;
both raise an alarm. None of it rests on the floor's own safety thermostat, which stays. The
hand-back: A puts back the target found before control; B leaves the valve closed — the floor
without heat rather than too hot. Pure logic: the entities' readings come in as values, in °C.
"""

from __future__ import annotations

import math
from collections.abc import Collection
from dataclasses import dataclass, replace
from enum import StrEnum

from .curve import DEFAULT_TIME_CONSTANT_S, HeatingCurve
from .installation import MixingDrive, MixingTarget

# The owner's answer 3 (2026-12-09; provisional, K4): while a mixed circuit claims the boiler's
# water, that water is at least its target plus this — a valve can only mix the boiler's water
# down, and needs some headroom above its target to hold it against the circuit's return.
MIXING_MARGIN_K = 5.0
# I28.4 (the plan, decided 2026-12-09): the mixed water this far above the circuit's maximum for
# this long closes the valve and raises the alarm. 2 K keeps a sensor's resolution and a valve's
# small overshoot from tripping it; 60 s keeps a slug of hot water passing the sensor from it,
# while a floor's screed takes hours to warm — a minute of it is no harm.
OVERHEAT_K = 2.0
OVERHEAT_S = 60.0
# The plugin's choice (provisional, K4): once closed for the heat, the valve opens again only
# after the mixed water has stayed at or below the maximum this long — five times the trip's
# time, so a controller that keeps overheating does not open and close it every minute.
OVERHEAT_CLEAR_S = 300.0
# A: the target written while the valve is closed — the entity's own lowest; where the entity
# tells none, this: a water temperature no floor or radiator heats with.
CLOSED_TARGET_C = 10.0
# A (the plan): a target is written again only on a change of at least this, and at most once
# a minute — a controller's own loop does the rest. A safety close is written at once.
TARGET_STEP_K = 0.5
TARGET_INTERVAL_S = 60.0
# B (provisional, K4): the loop's gain, %/K. A valve's whole travel moves the mixed water from
# the circuit's return to the boiler's flow — with the boiler at the target plus 5 K and a floor's
# return some 5–10 K below its supply, about 10–15 K, so 1 % moves it 0.1–0.15 K: a gain of
# 4 %/K keeps the loop's own gain at 0.4–0.6, well under 1 — no overshoot from it.
VALVE_KP = 4.0
# B: the slow integral — 15 minutes, several times an actuator's run (2–4 minutes) and the mixed
# water's delay (about a minute), so the loop never chases its own lag.
VALVE_TI_S = 900.0
# B: the bounded step — the loop runs every 30 s and moves the valve at most 5 % each time (10 %
# a minute: a fifth of a 2-minute actuator's speed), so each move shows on the sensor before the
# next; a move under 1 % is not written (the loop keeps it until it adds up).
VALVE_INTERVAL_S = 30.0
VALVE_STEP_PCT = 5.0
VALVE_MIN_CHANGE_PCT = 1.0
VALVE_CLOSED = 0.0
VALVE_OPEN = 100.0
# A loop step counts a minute at most: a wall clock jumping forward is no hour of integral.
VALVE_MAX_DT_S = 60.0
_EPSILON = 1e-9


class DriveState(StrEnum):
    """What a mixing circuit's drive does now, as Control state shows it."""

    OFF = "off"  # control does not drive the valve: switched off, blocked or handed back
    RECOGNITION = "recognition"  # nothing new is written in the recognition period
    IDLE = "idle"  # B: no room of the circuit calls — the valve closed
    SAFETY = "safety"  # closed for safety: the mixed water too hot, or its sensor lost
    REGULATING = "regulating"  # A: the target written; B: the loop moves the valve
    HELD = "held"  # B: the boiler does not heat — the valve held where it is
    FULL_OPEN = "full_open"  # B: fully open and still short of the target
    NO_VALUE = "no_value"  # A: the entity takes no value at or below the maximum


class SafetyCause(StrEnum):
    TOO_HOT = "too_hot"
    SENSOR_LOST = "sensor_lost"


@dataclass(frozen=True, slots=True)
class MixingCircuit:
    """A mixing circuit the plugin runs, as control reads it. ``zones``: its rooms (``every_room``:
    the only circuit, every room is its); ``time_constant_s``: its curve's outdoor mean
    (``core.curve.outdoor_time_constant`` of its rooms' emitters)."""

    circuit_id: str
    maximum: float
    target_mode: MixingTarget = MixingTarget.FIXED
    fixed: float | None = None
    curve: HeatingCurve | None = None
    drive: MixingDrive = MixingDrive.TARGET
    zones: frozenset[str] = frozenset()
    every_room: bool = False
    time_constant_s: float = DEFAULT_TIME_CONSTANT_S

    def __post_init__(self) -> None:
        if not math.isfinite(self.maximum):
            raise ValueError("a mixing circuit needs a finite maximum")
        if self.target_mode is MixingTarget.FIXED and (
            self.fixed is None or not math.isfinite(self.fixed)
        ):
            raise ValueError("a fixed target must be a number")
        if self.target_mode is MixingTarget.CURVE and self.curve is None:
            raise ValueError("a curve target needs its curve")

    def calls(self, wanting: Collection[str]) -> bool:
        """One of its rooms calls (VT's decision per room). A room it feeds by some devices only
        calls through it too: ``vtherm_api`` does not tell which devices VT has on (I12.7)."""
        if self.every_room:
            return bool(wanting)
        return any(zone in wanting for zone in self.zones)

    def target(self, outdoor: float | None) -> float:
        """Its water now, never above its maximum: the fixed temperature, or its curve at
        ``outdoor`` — its own effective outdoor temperature. Without one, its curve at its design
        point, as the main curve's fallback (``core.controller.fallback_setpoint``)."""
        if self.target_mode is MixingTarget.FIXED:
            assert self.fixed is not None
            value = self.fixed
        else:
            assert self.curve is not None
            at = self.curve.design_outdoor if outdoor is None else outdoor
            value = self.curve.flow(at)
        return min(value, self.maximum)


def boiler_need(target: float) -> float:
    """The boiler's water a mixed circuit needs while it claims it: its target plus the margin."""
    return target + MIXING_MARGIN_K


# --- safety ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Safety:
    """The mixed water's watch: since when it has been too hot, whether that closed the valve
    (``tripped``) and since when it has been back at or below the maximum, and whether its
    sensor is lost."""

    hot_since: float | None = None
    tripped: bool = False
    cool_since: float | None = None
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
    ``maximum`` + ``OVERHEAT_K`` for ``OVERHEAT_S``; the trip ends once at or below ``maximum``
    for ``OVERHEAT_CLEAR_S`` — a lost reading neither starts nor ends it."""
    reading = usable(mixed)
    if reading is None:
        return replace(safety, lost=True, hot_since=None, cool_since=None)
    if reading > maximum + OVERHEAT_K:
        hot_since = _since(safety.hot_since, now)
        return Safety(hot_since, safety.tripped or now - hot_since >= OVERHEAT_S, None, False)
    if not safety.tripped:
        return Safety()
    if reading > maximum:
        return Safety(None, True, None, False)
    cool_since = _since(safety.cool_since, now)
    if now - cool_since >= OVERHEAT_CLEAR_S:
        return Safety()
    return Safety(None, True, cool_since, False)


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


def target_wanted(
    target: float, maximum: float, limits: EntityLimits, *, closed: bool
) -> float | None:
    """The value A writes: while closed, the entity's lowest (``CLOSED_TARGET_C`` where it tells
    none); else ``target`` within the circuit's maximum and the entity's limits, on its step.
    Never above the maximum: ``None`` where the entity takes no value at or below it."""
    highest = maximum if limits.high is None else min(maximum, limits.high)
    if closed:
        value = CLOSED_TARGET_C if limits.low is None else limits.low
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
    urgent: bool = False,
) -> tuple[TargetDrive, float | None]:
    """What A writes now, and its drive after. The first write takes the entity, keeping
    ``found`` (its target before control) for the hand-back. Then a change of at least
    ``TARGET_STEP_K`` — or the entity's own value (``read_back``) that far from the one written —
    is written at most once every ``TARGET_INTERVAL_S``; ``urgent`` (a safety close, a maximum
    lowered below the value written) goes out at once."""
    if wanted is None:
        return drive, None
    if not drive.holding:
        return TargetDrive(True, found, wanted, now), wanted
    written = drive.written
    changed = written is None or abs(wanted - written) >= TARGET_STEP_K - _EPSILON
    drifted = (
        written is not None
        and read_back is not None
        and abs(read_back - written) >= TARGET_STEP_K - _EPSILON
    )
    if urgent and written is not None and wanted < written - _EPSILON:
        return replace(drive, written=wanted, written_at=now), wanted
    at = drive.written_at
    due = at is None or at > now or now - at >= TARGET_INTERVAL_S
    if due and (changed or drifted):
        return replace(drive, written=wanted, written_at=now), wanted
    return drive, None


def hand_back_target(drive: TargetDrive) -> tuple[TargetDrive, float | None]:
    """A's hand-back: the target found before control put back where one was found; nothing
    where control never held the entity, or found nothing there."""
    if not drive.holding:
        return drive, None
    return TargetDrive(), drive.found


# --- B: a valve that takes a position ----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ValveDrive:
    """B's drive: whether control holds the valve, the loop's position (``output``, %) and its
    integral (%) — the position the valve settles at once the error is gone —, when the loop last
    stepped, and what it last wrote (%), when."""

    holding: bool = False
    output: float = VALVE_CLOSED
    integral: float = VALVE_CLOSED
    loop_at: float | None = None
    position: float | None = None
    written_at: float | None = None
    state: DriveState = DriveState.IDLE


def _closed(drive: ValveDrive, now: float, state: DriveState) -> tuple[ValveDrive, float | None]:
    """The valve closed at once — never delayed — and the loop started afresh."""
    write = not drive.holding or drive.position is None or drive.position > VALVE_CLOSED
    written_at = now if write else drive.written_at
    closed = ValveDrive(True, VALVE_CLOSED, VALVE_CLOSED, None, VALVE_CLOSED, written_at, state)
    return closed, VALVE_CLOSED if write else None


def _bounded(value: float) -> float:
    return max(VALVE_CLOSED, min(VALVE_OPEN, value))


def drive_valve(
    drive: ValveDrive,
    *,
    target: float,
    maximum: float,
    mixed: float | None,
    calling: bool,
    closed: bool,
    heating: bool,
    now: float,
) -> tuple[ValveDrive, float | None]:
    """What B writes now (a position, %), and its drive after. Closed — at once — while the
    safety holds (``closed``), its reading lost, or while no room of the circuit calls
    (``calling`` false). Else, every ``VALVE_INTERVAL_S``, the loop on the mixed water: the
    position it wants is ``VALVE_KP`` times the error plus the integral, within 0–100 % — the
    error the target (never above ``maximum``) less the mixed water —, and the valve moves towards
    it by ``VALVE_STEP_PCT`` at most. The integral grows by ``VALVE_KP`` / ``VALVE_TI_S`` times
    the error times the time, kept within 0–100 %, and only while the step reaches the position
    wanted and that
    position is not at a bound the error pushes against — so nothing winds up behind the bounds.
    While the boiler does not heat (``heating`` false) the valve is held where it is. A position
    is written once it differs by ``VALVE_MIN_CHANGE_PCT`` from the last written."""
    reading = usable(mixed)
    if closed or reading is None:
        return _closed(drive, now, DriveState.SAFETY)
    if not calling:
        return _closed(drive, now, DriveState.IDLE)
    error = min(target, maximum) - reading
    output, integral, loop_at = drive.output, drive.integral, drive.loop_at
    due = loop_at is None or loop_at > now or now - loop_at >= VALVE_INTERVAL_S - _EPSILON
    if due:
        dt = 0.0 if loop_at is None else min(VALVE_MAX_DT_S, max(0.0, now - loop_at))
        if heating:
            raw = VALVE_KP * error + integral
            wanted = _bounded(raw)
            move = wanted - output
            output = _bounded(output + max(-VALVE_STEP_PCT, min(VALVE_STEP_PCT, move)))
            reached = abs(move) <= VALVE_STEP_PCT + _EPSILON
            pushing = (raw >= VALVE_OPEN and error > 0) or (raw <= VALVE_CLOSED and error < 0)
            if reached and not pushing:
                integral = _bounded(integral + VALVE_KP / VALVE_TI_S * error * dt)
        loop_at = now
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
        integral,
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
