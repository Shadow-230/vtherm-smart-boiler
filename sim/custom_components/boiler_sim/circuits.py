"""Heating circuits with water of their own (W32): test-only physics, no Home Assistant imports.

Off unless configured; the plant (``plant.Plant``) runs them in its step beside the motor-driven
mixing circuit (``mixing.py``), whose mixing law they share.

- **A pumped circuit** (``PumpedSetup``) is fed straight from the boiler by a pump of its own
  (layouts 2, 12, 13 of the W32 plan): its share of the boiler's water is always 1.
- **A circuit behind a fixed thermostatic valve** (``FixedValveSetup``, layout 4): the valve has
  one setting, the mixed water it aims at. Its share follows, first order with ``tau_s`` (an
  exact exponential step, stable for any step), the share that would bring the mixed water to
  the setting, ``(setting − return) / (flow − return)``, within 0 … ``max_share``; where the
  boiler's flow is not warmer than the return it goes to ``max_share``. It is not perfect: its
  share is capped by ``max_share`` and lags by ``tau_s``, so with the boiler's water too cool the
  mixed water stays below the setting. It starts at ``max_share`` (a cold element is open).
  Simplified: the share follows the flow and return seen in the step before.
- **A hydraulic separator** is assumed where the circuits together ask more flow than the boiler's
  pump gives: the plant then feeds each running circuit only a fraction of the way from its own
  return to the boiler's flow (the fraction is the pump's flow over the sum of share times flow),
  for what it draws, its mixed water and what a fixed valve's element sees. Simplified: rooms on no
  circuit are left out of that sum.
- **The circuit's water** is one mass at its mean temperature, as in ``mixing.py``; its rooms'
  emitters take their heat from it by the plant's own emitter law, its return reads
  ``T_c − Q / (2 k_c)``, and the circuit draws ``share · k_c · (T_flow − T_return)`` from the
  boiler's water, which takes it as load.
- **Own pump:** such a circuit circulates only while the boiler's pump runs **and** at least one
  of its rooms' valves is open (opening above 0). Otherwise its emitters take nothing, it draws
  nothing, and its water stands (the mixed-water probe drifts to it, ``STANDING_TAU_S``).
  A motor-driven circuit keeps its own rule: it circulates with the boiler's pump.

All values are test-only; no particular device is modelled.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .mixing import HOUR, STANDING_TAU_S, START_WATER


def _check_circuit(
    circuit_id: str, zones: tuple[str, ...], flow_kw_per_k: float, water_l: float
) -> None:
    if not circuit_id:
        raise ValueError("the circuit needs an ID")
    if not zones:
        raise ValueError("the circuit needs at least one room")
    if len(set(zones)) != len(zones):
        raise ValueError("the circuit names a room twice")
    for name, value in (("flow", flow_kw_per_k), ("water", water_l)):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"the circuit's {name} must be a finite number above 0")


@dataclass(frozen=True, slots=True)
class PumpedSetup:
    """A circuit fed straight from the boiler by a pump of its own: its rooms (zone IDs of the
    layout), the circuit's pump (flow times heat capacity, kW/K) and its water."""

    circuit_id: str
    zones: tuple[str, ...]
    flow_kw_per_k: float = 0.6
    water_l: float = 30.0

    def __post_init__(self) -> None:
        _check_circuit(self.circuit_id, self.zones, self.flow_kw_per_k, self.water_l)


@dataclass(frozen=True, slots=True)
class FixedValveSetup:
    """A circuit behind a fixed thermostatic mixing valve: ``setting`` the mixed water it aims
    at, ``max_share`` the largest share of the boiler's water it can let in, ``tau_s`` how fast
    its element follows."""

    circuit_id: str
    zones: tuple[str, ...]
    setting: float  # °C
    max_share: float = 0.6  # (0, 1]
    tau_s: float = 60.0
    flow_kw_per_k: float = 0.6
    water_l: float = 50.0

    def __post_init__(self) -> None:
        _check_circuit(self.circuit_id, self.zones, self.flow_kw_per_k, self.water_l)
        if not math.isfinite(self.setting):
            raise ValueError("the valve's setting must be a finite number")
        if not math.isfinite(self.max_share) or not 0.0 < self.max_share <= 1.0:
            raise ValueError("the valve's largest share must be above 0 and at most 1")
        if not math.isfinite(self.tau_s) or self.tau_s <= 0:
            raise ValueError("the valve's time constant must be a finite number above 0")


class PumpedCircuit:
    """A circuit with a pump of its own, stepped by the plant; the interface of
    ``mixing.MixingCircuit``. Its share is always 1."""

    own_pump = True

    def __init__(
        self,
        setup: PumpedSetup | FixedValveSetup,
        indices: tuple[int, ...],
        capacity: float,
        share: float = 1.0,
    ) -> None:
        self.setup = setup
        self.indices = indices  # the plant's zones on it
        self.capacity = capacity  # kWh/K
        self.share = share  # of the boiler's water, 0–1
        self.water = START_WATER  # the circuit's mean
        self.mixed = START_WATER  # after the valve
        self.return_ = START_WATER
        self.flowing = False
        self.drawn_kw = 0.0  # from the boiler's water
        self.taken_kw = 0.0  # by the circuit's emitters

    def regulate(self, dt: float) -> None:
        """Before the plant's step: nothing to regulate."""

    def drawn(self, flow: float, taken: float, fraction: float = 1.0) -> float:
        """The heat the circuit draws from the boiler's water at the boiler's flow ``flow``, kW,
        while its emitters take ``taken``. ``fraction`` below 1 (a hydraulic separator, when the
        circuits together ask more than the boiler's pump gives): it is fed only that fraction of
        the way from its return to ``flow``."""
        return_ = self.water - taken / (2.0 * self.setup.flow_kw_per_k)
        if fraction != 1.0:
            flow = return_ + fraction * (flow - return_)
        return self.share * self.setup.flow_kw_per_k * (flow - return_)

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
        self.mixed = self.share * flow + (1.0 - self.share) * self.return_
        self._fed(flow)

    def _fed(self, flow: float) -> None:
        """The flow this circuit was fed in the step (the fixed valve's element sees it)."""


class FixedValveCircuit(PumpedCircuit):
    """A circuit behind a fixed thermostatic valve (``FixedValveSetup``)."""

    def __init__(self, setup: FixedValveSetup, indices: tuple[int, ...], capacity: float) -> None:
        super().__init__(setup, indices, capacity, share=setup.max_share)
        self.fixed = setup
        self._seen: tuple[float, float] | None = None  # the boiler's flow and the return

    def regulate(self, dt: float) -> None:
        """Before the plant's step: the element's share moves toward the one that brings the
        mixed water to the setting, by the flow and return of the last step that flowed; while
        nothing flows it stays."""
        if not self.flowing or self._seen is None or dt <= 0:
            return
        flow, return_ = self._seen
        valve = self.fixed
        if flow > return_:
            wanted = min(valve.max_share, max(0.0, (valve.setting - return_) / (flow - return_)))
        else:
            wanted = valve.max_share
        self.share += (wanted - self.share) * (1.0 - math.exp(-dt / valve.tau_s))

    def _fed(self, flow: float) -> None:
        self._seen = (flow, self.return_)


type Setup = PumpedSetup | FixedValveSetup


def build(setup: Setup, indices: tuple[int, ...], capacity: float) -> PumpedCircuit:
    """The runtime circuit of a setup."""
    if isinstance(setup, FixedValveSetup):
        return FixedValveCircuit(setup, indices, capacity)
    return PumpedCircuit(setup, indices, capacity)
