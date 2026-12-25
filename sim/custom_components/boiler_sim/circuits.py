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
  pump gives (``S``, the sum of share times flow over the running circuits, above the pump's
  ``k``): the plant then feeds every running circuit one common supply, the boiler's flow mixed
  with the circuits' mean return ``R``, weighted by share times flow: ``R + (k / S) · (flow − R)``.
  It is what a circuit draws, what its mixed water is made of and what a fixed valve's element
  sees. Simplified: rooms on no circuit are left out of ``S``.
- **The circuit's water** is one mass at its mean temperature, as in ``mixing.py``; its rooms'
  emitters take their heat from it by the plant's own emitter law, its return reads
  ``T_c − Q / (2 k_c)``, and the circuit draws ``share · k_c · (T_flow − T_return)`` from the
  boiler's water, which takes it as load.
- **Own pump:** such a circuit circulates only while the boiler's pump runs **and** at least one
  of its rooms' valves is open (opening above 0). Otherwise its emitters take nothing, it draws
  nothing, and its water stands (the mixed-water probe drifts to it, ``STANDING_TAU_S``).
  A motor-driven circuit keeps its own rule: it circulates with the boiler's pump.
- **The circuit the boiler mixes itself** (``BoilerMixedSetup``, L74): the motor-driven circuit of
  ``mixing.py`` with its built-in controller, whose target is the setpoint the device holds. Its
  pump runs only while its switch is on. ``boiler`` — a boiler with a second circuit of its own
  (OpenTherm's CH2): switched on, it makes the boiler heat, whether or not the first circuit
  does, to at least its setpoint and ``MIXER_NEED_K``. ``module`` — a mixer module (EMS-ESP): it
  mixes from the water the boiler makes for the first circuit, and asks for none. Its faults: the
  boiler has no such circuit, it never runs, it ignores the setpoints written, or its entities are
  out of reach.

All values are test-only; no particular device is modelled.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from .mixing import HOUR, STANDING_TAU_S, START_WATER, MixingCircuit, MixingSetup

# What a boiler that mixes its second circuit itself makes above that circuit's setpoint, so that
# its mixer has something to mix (test-only value).
MIXER_NEED_K = 5.0
# The setpoints the second circuit takes, °C (test-only values).
SECOND_MIN = 5.0
SECOND_MAX = 90.0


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


class SecondKind(StrEnum):
    """What mixes the second circuit."""

    BOILER = "boiler"  # the boiler itself: it heats for this circuit too
    MODULE = "module"  # a mixer module, from the water made for the first circuit


@dataclass(frozen=True, slots=True)
class BoilerMixedSetup:
    """The second circuit the boiler, or its mixer module, mixes (at most one)."""

    circuit_id: str
    zones: tuple[str, ...]
    device: SecondKind
    flow_kw_per_k: float = 0.6
    water_l: float = 50.0

    def __post_init__(self) -> None:
        _check_circuit(self.circuit_id, self.zones, self.flow_kw_per_k, self.water_l)


class BoilerMixedCircuit(MixingCircuit):
    """The circuit the boiler, or its module, mixes (``BoilerMixedSetup``): a mixing circuit
    driven by a target, the setpoint its device holds, with its switch and its faults."""

    def __init__(self, setup: BoilerMixedSetup, indices: tuple[int, ...], capacity: float) -> None:
        mixing = MixingSetup(
            zones=setup.zones,
            target_min=SECOND_MIN,
            target_max=SECOND_MAX,
            flow_kw_per_k=setup.flow_kw_per_k,
            water_l=setup.water_l,
        )
        super().__init__(mixing, indices, capacity)
        self.device = setup.device
        self.written: float | None = None  # the setpoint last written, taken or not
        self.on = False  # its enable, or the module's pump
        self.present = True  # the boiler has the circuit
        self.runs = True  # False: switched on, it never becomes active (a fault)
        self.available = True  # its entities are in reach

    @property
    def held(self) -> float:
        """The setpoint the boiler or the module holds."""
        assert self.controller is not None
        return self.controller.target

    @property
    def ignores_writes(self) -> bool:
        assert self.controller is not None
        return self.controller.ignored

    @ignores_writes.setter
    def ignores_writes(self, ignored: bool) -> None:
        assert self.controller is not None
        self.controller.ignored = ignored

    def write(self, value: float) -> None:
        """A setpoint written: held from now on, unless the device ignores it."""
        assert self.controller is not None
        self.written = value
        self.controller.write(value)

    @property
    def running(self) -> bool:
        """Its pump's own part: switched on, there, and not failed."""
        return self.on and self.present and self.runs

    @property
    def need(self) -> float | None:
        """The water it makes the boiler heat to; ``None``: it asks the boiler for nothing."""
        if self.device is SecondKind.BOILER and self.running:
            return self.held + MIXER_NEED_K
        return None

    def circulates(self, opened: Sequence[float]) -> bool:
        return self.running


class PumpedCircuit:
    """A circuit with a pump of its own, stepped by the plant; the interface of
    ``mixing.MixingCircuit``. Its share is always 1."""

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

    def circulates(self, opened: Sequence[float]) -> bool:
        """Whether it circulates while the boiler's pump runs: only with a valve of its rooms
        open."""
        return any(opened[i] > 0.0 for i in self.indices)

    def regulate(self, dt: float) -> None:
        """Before the plant's step: nothing to regulate."""

    def return_for(self, taken: float) -> float:
        """The circuit's return while its emitters take ``taken``, °C."""
        return self.water - taken / (2.0 * self.setup.flow_kw_per_k)

    def drawn(self, flow: float, taken: float) -> float:
        """The heat the circuit draws from the boiler's water, kW, fed at ``flow`` (the boiler's
        flow, or the plant's common supply where a hydraulic separator mixes it), while its
        emitters take ``taken``."""
        return self.share * self.setup.flow_kw_per_k * (flow - self.return_for(taken))

    def advance(self, dt: float, flow: float | None, taken: float, drawn: float) -> None:
        """After the plant's step: ``flow`` the water it was fed at (the boiler's flow or the
        common supply) while water circulates, ``None`` while nothing flows."""
        self.flowing = flow is not None
        self.taken_kw, self.drawn_kw = taken, drawn
        self.water += (drawn - taken) * (dt / HOUR) / self.capacity
        if flow is None:
            self.return_ = self.water
            self.mixed += (self.water - self.mixed) * min(1.0, dt / STANDING_TAU_S)
            return
        self.return_ = self.return_for(taken)
        self.mixed = self.share * flow + (1.0 - self.share) * self.return_
        self._fed(flow)

    def _fed(self, flow: float) -> None:
        """The flow this circuit was fed in the step (the fixed valve's element sees it)."""


class FixedValveCircuit(PumpedCircuit):
    """A circuit behind a fixed thermostatic valve (``FixedValveSetup``)."""

    def __init__(self, setup: FixedValveSetup, indices: tuple[int, ...], capacity: float) -> None:
        super().__init__(setup, indices, capacity, share=setup.max_share)
        self.fixed = setup
        self._seen: tuple[float, float] | None = None  # the supply it was fed and the return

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


type Setup = PumpedSetup | FixedValveSetup | BoilerMixedSetup


def build(
    setup: PumpedSetup | FixedValveSetup, indices: tuple[int, ...], capacity: float
) -> PumpedCircuit:
    """The runtime circuit of a setup with a pump of its own."""
    if isinstance(setup, FixedValveSetup):
        return FixedValveCircuit(setup, indices, capacity)
    return PumpedCircuit(setup, indices, capacity)
