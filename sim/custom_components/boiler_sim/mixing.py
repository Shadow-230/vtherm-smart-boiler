"""A heating circuit behind a mixing valve (I28.6): test-only physics, no Home Assistant imports.

Off unless configured (``MixingSetup``); the plant (``plant.Plant``) runs it in its step. The
circuits that have a pump of their own, and one behind a fixed thermostatic valve, are in
``circuits.py`` and use the same mixing law. Where circuits together ask more flow than the
boiler's pump gives, the plant feeds each only a fraction of the way from its return to the
boiler's flow (a hydraulic separator; the motor-driven circuit alone never needs it).

- **The circuit's water** is one mass at its mean temperature ``T_c`` (``water_l`` litres in its
  pipes and manifold). Its rooms' emitters — an underfloor's screed — take their heat from it by
  the plant's own emitter law and pass it on to their rooms with the plant's own inertia (two
  hours for underfloor heating), so the floor stays slow. Its return reads
  ``T_c − Q / (2 k_c)``, with ``Q`` the heat its emitters take and ``k_c`` its flow times heat
  capacity (``flow_kw_per_k``, at most the boiler pump's).
- **The mixing law:** the mixed water, after the valve, is the boiler's flow and the circuit's
  return mixed by the valve's position — ``T_mix = p · T_flow + (1 − p) · T_return``, 0 % all
  return, 100 % all boiler flow. The circuit draws ``p · k_c · (T_flow − T_return)`` from the
  boiler's water, which takes it as load.
- **No flow without the boiler's pump:** the circuit circulates only while the boiler's pump runs
  (its heating demand, or its overrun; not during a hot-water run, when the circulation goes to
  the tank). Meanwhile its emitters take nothing, it draws nothing, and the mixed water sensor in
  the standing pipe drifts to the circuit's water (``STANDING_TAU_S``; test-only).
- **The valve** moves to its command at 100 % per ``full_stroke_s`` (120 s by default), so a
  command takes time to show; stuck (a fault), it stays where it is and commands still arrive.
- **Its drive** (``MixingDrive``), one per configuration: B, ``position`` — a position written
  from outside (the plugin's own loop); A, ``target`` — a target temperature taken by a simple
  built-in controller, a proportional-integral loop of its own on the mixed water with its own
  limits (``target_min`` … ``target_max``, the valve 0–100 %), which holds while nothing flows
  (no wind-up against a stopped pump). Its probe is its own: a failed mixed water entity in Home
  Assistant does not blind it. Its target may be ignored (a fault): a write then changes nothing
  in the controller.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

HOUR = 3600.0
# The mixed water's probe in a standing pipe drifts to the circuit's water at this time constant
# once nothing flows (test-only value).
STANDING_TAU_S = 600.0
# The circuit's water at the start, °C (test-only value): a floor slightly warmer than its rooms.
START_WATER = 25.0
# The built-in controller (drive A): its gain, % of the valve per kelvin, and its integral time
# (test-only values): on the condensing profiles it reaches its target within ten minutes,
# overshooting it by less than a kelvin (``tests/sim/test_mixing_controller.py``); behind a boiler
# whose flow swings as it cycles, the mixed water swings with it by a kelvin or two.
CONTROLLER_GAIN = 3.0
CONTROLLER_INTEGRAL_S = 90.0


class MixingDrive(StrEnum):
    """How the valve is driven: the plugin's drives A and B."""

    TARGET = "target"  # A: a controller that takes a target temperature
    POSITION = "position"  # B: a valve that takes a position


@dataclass(frozen=True, slots=True)
class MixingSetup:
    """A circuit behind a mixing valve: its rooms (zone IDs of the layout), its drive, the
    valve's full-stroke time and starting position, the controller's starting target and its
    limits, and the circuit's flow and water."""

    zones: tuple[str, ...]
    drive: MixingDrive = MixingDrive.TARGET
    full_stroke_s: float = 120.0
    position: float = 0.0  # %, at the start
    target: float = 30.0  # °C, the controller's at the start (drive A)
    target_min: float = 20.0
    target_max: float = 55.0
    flow_kw_per_k: float = 0.6  # the circuit's pump: its flow times heat capacity, kW/K
    water_l: float = 50.0

    def __post_init__(self) -> None:
        if not self.zones:
            raise ValueError("the mixing circuit needs at least one room")
        if len(set(self.zones)) != len(self.zones):
            raise ValueError("the mixing circuit names a room twice")
        if self.full_stroke_s <= 0:
            raise ValueError("the valve's full-stroke time must be above 0 s")
        if not 0.0 <= self.position <= 100.0:
            raise ValueError("the valve's position must be 0–100 %")
        if self.target_min >= self.target_max:
            raise ValueError("the controller's lowest target must be below its highest")
        if not self.target_min <= self.target <= self.target_max:
            raise ValueError("the controller's target must be within its limits")
        if self.flow_kw_per_k <= 0 or self.water_l <= 0:
            raise ValueError("the circuit's flow and water must be above 0")


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def mixed(position: float, flow: float, return_: float) -> float:
    """The mixing law: the boiler's flow and the circuit's return by the valve's position, %."""
    share = _clamp(position, 0.0, 100.0) / 100.0
    return share * flow + (1.0 - share) * return_


class MixingValve:
    """A valve with a position, %, that moves to its command at 100 % per ``full_stroke_s``."""

    def __init__(self, position: float, full_stroke_s: float) -> None:
        self.position = position
        self.command = position
        self.full_stroke_s = full_stroke_s
        self.stuck = False

    def advance(self, dt: float) -> None:
        if self.stuck or dt <= 0:
            return
        travel = 100.0 * dt / self.full_stroke_s
        gap = self.command - self.position
        self.position += _clamp(gap, -travel, travel)


class MixingController:
    """Drive A's controller: a proportional-integral loop on the mixed water to its target, the
    target within its own limits, its output the valve's command, 0–100 %."""

    def __init__(self, setup: MixingSetup) -> None:
        self.target_min = setup.target_min
        self.target_max = setup.target_max
        self.target = setup.target  # the target in force
        self.integral = setup.position  # %, so the valve starts where it is
        self.output = setup.position
        self.ignored = False  # the target written is ignored (a fault)

    def write(self, value: float) -> bool:
        """A target written: taken within the limits, unless the controller ignores it."""
        if self.ignored or not math.isfinite(value):
            return False
        self.target = _clamp(value, self.target_min, self.target_max)
        return True

    def advance(self, dt: float, mixed_water: float) -> float:
        error = self.target - mixed_water
        self.integral = _clamp(
            self.integral + CONTROLLER_GAIN * error * dt / CONTROLLER_INTEGRAL_S, 0.0, 100.0
        )
        self.output = _clamp(CONTROLLER_GAIN * error + self.integral, 0.0, 100.0)
        return self.output


class MixingCircuit:
    """The circuit's state, stepped by the plant: its water, the mixed water and its return, the
    valve and, for drive A, its controller."""

    def __init__(self, setup: MixingSetup, indices: tuple[int, ...], capacity: float) -> None:
        self.setup = setup
        self.indices = indices  # the plant's zones behind the valve
        self.capacity = capacity  # kWh/K
        self.valve = MixingValve(setup.position, setup.full_stroke_s)
        self.controller = MixingController(setup) if setup.drive is MixingDrive.TARGET else None
        self.water = START_WATER  # the circuit's mean
        self.mixed = START_WATER  # after the valve
        self.return_ = START_WATER
        self.flowing = False
        self.drawn_kw = 0.0  # from the boiler's water
        self.taken_kw = 0.0  # by the circuit's emitters

    # It circulates with the boiler's pump (a circuit with a pump of its own: ``circuits.py``).
    own_pump = False

    @property
    def drive(self) -> MixingDrive:
        return self.setup.drive

    @property
    def share(self) -> float:
        """The share of the boiler's water the valve lets in, 0–1."""
        return self.valve.position / 100.0

    def regulate(self, dt: float) -> None:
        """Before the plant's step: the controller (drive A) on the mixed water it last saw,
        while water flows, then the valve's travel."""
        if self.controller is not None and self.flowing and dt > 0:
            self.valve.command = self.controller.advance(dt, self.mixed)
        self.valve.advance(dt)

    def drawn(self, flow: float, taken: float, fraction: float = 1.0) -> float:
        """The heat the circuit draws from the boiler's water at the boiler's flow ``flow``, kW,
        while its emitters take ``taken``. ``fraction`` below 1 (the plant's hydraulic separator,
        where circuits together ask more than the boiler's pump gives): it is fed only that
        fraction of the way from its return to ``flow``."""
        share = self.valve.position / 100.0
        return_ = self.water - taken / (2.0 * self.setup.flow_kw_per_k)
        if fraction != 1.0:
            flow = return_ + fraction * (flow - return_)
        return share * self.setup.flow_kw_per_k * (flow - return_)

    def advance(
        self, dt: float, flow: float | None, taken: float, drawn: float, fraction: float = 1.0
    ) -> None:
        """After the plant's step: ``flow`` the boiler's flow while water circulates, ``None``
        while nothing flows; ``fraction`` as in ``drawn``."""
        self.flowing = flow is not None
        self.taken_kw, self.drawn_kw = taken, drawn
        self.water += (drawn - taken) * (dt / HOUR) / self.capacity
        if flow is None:
            self.return_ = self.water
            self.mixed += (self.water - self.mixed) * min(1.0, dt / STANDING_TAU_S)
            return
        self.return_ = self.water - taken / (2.0 * self.setup.flow_kw_per_k)
        if fraction != 1.0:
            flow = self.return_ + fraction * (flow - self.return_)
        self.mixed = mixed(self.valve.position, flow, self.return_)

    # --- what a restart keeps (the devices keep their own settings) -------------------------

    def memory(self) -> dict[str, float]:
        kept = {"command": self.valve.command}
        if self.controller is not None:
            kept["target"] = self.controller.target
        return kept

    def restore(self, kept: Mapping[str, object]) -> None:
        """Back from what ``memory`` kept; what it cannot read stays at the start's."""
        command = _number(kept.get("command"))
        if command is not None and 0.0 <= command <= 100.0:
            self.valve.command = self.valve.position = command
            if self.controller is not None:
                self.controller.integral = self.controller.output = command
        target = _number(kept.get("target"))
        if self.controller is not None and target is not None:
            self.controller.target = _clamp(
                target, self.controller.target_min, self.controller.target_max
            )


def _number(value: object) -> float | None:
    """A finite number kept in the memory, else ``None``."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None
