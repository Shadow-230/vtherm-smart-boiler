"""Whole scenarios on the simulated plant (``boiler_sim.plant``), producing the core's ``History``.

A scenario sets the plant, the weather, hot water runs, the zone valves — thermostatic heads, or
switches driven by a TPI stand-in for VT (on for ``on_percent`` of each cycle, P-114; each zone's
cycles together, or a zone's begun later — ``Scenario.tpi_phases``), and any zone on SmartPI's
learning from scratch (``LearningZone``) — and optionally an external controller
called every control period with what it would see. The controller's commands reach the boiler
as through a gateway: a setpoint is ``CS`` (lapsing unless repeated), heating on/off is the
gateway's ``CH`` flag (kept until changed), a hand-back is ``CH=1`` then ``CS=0``. Without a
controller the boiler runs on its own regulation — its own curve, heating whenever a zone's valve
is open, as VT's central boiler switches it. The result holds the recorded signals, energy totals
and the daily sums, kept whatever the step (P-112).

Optional, all off by default (W32; test-only values, and with them off a run is what it was):
circuits with water of their own — a motor-driven mixing valve (``Scenario.mixing``, whose
valve a controller may command through ``SimCommand.mixing_target`` or ``mixing_position``),
pumped circuits and circuits behind a fixed thermostatic valve (``Scenario.circuits``); setbacks
(``Scenario.targets``, ``setback``); sun into single rooms (``Scenario.sun``, ``sunny``); a TPI
of a room's own (``Scenario.zone_tpi``, with a minimum on-time or a regulated valve). The boiler's
own lowest water and restart-wait table are on its profile. The result records each circuit
(``SimResult.circuits``) and its stored heat, so that the burner's output can be balanced against
what the emitters took and the water stored. Simplified: the sun and the setbacks are given
functions of the time since the run's start, the same every day for the sun.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from custom_components.boiler_sim.circuits import FixedValveSetup, PumpedCircuit, PumpedSetup
from custom_components.boiler_sim.mixing import MixingCircuit, MixingDrive, MixingSetup
from custom_components.boiler_sim.plant import (
    DEMAND_OPENING,
    HOUR,
    WATER_KWH_PER_L_K,
    Plant,
    WithoutOverride,
    boiler_setpoint,
)
from custom_components.boiler_sim.plant import reference_outputs as _reference_outputs
from custom_components.boiler_sim.profiles import BoilerProfile, HouseProfile, ZoneProfile
from custom_components.boiler_sim.tpi import TpiConfig, TpiZone

from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.parameters import (
    Estimate,
    ParameterKey,
    ParameterSet,
    Source,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal

__all__ = [
    "DAY",
    "DEFAULT_SIGNALS",
    "HOUR",
    "WATER_KWH_PER_L_K",
    "CircuitSeries",
    "DhwSchedule",
    "FixedValveSetup",
    "LearningZone",
    "MixingSetup",
    "PumpedSetup",
    "Scenario",
    "SimCommand",
    "SimResult",
    "SimView",
    "SimZoneView",
    "TpiConfig",
    "WithoutOverride",
    "boiler_setpoint",
    "daily_cycle",
    "entered_parameters",
    "reference_outputs",
    "setback",
    "simulate",
    "sunny",
]

DAY = 86400.0
# PB-92: the plant is stepped explicitly; above this a step gives impossible water temperatures
# with an exact energy balance, and starts that depend on the step. The default resolves every
# profile's starts within a few per cent of a step four times smaller (tests/sim).
MAX_STEP_S = 30.0
DEFAULT_STEP_S = 20.0

DEFAULT_SIGNALS = frozenset(
    {
        Signal.FLAME,
        Signal.FLOW,
        Signal.RETURN,
        Signal.MODULATION,
        Signal.CH_SETPOINT,
        Signal.DHW_ACTIVE,
        Signal.PRESSURE,
        Signal.FLUE_GAS,
        Signal.OUTDOOR,
        Signal.CH_ACTIVE,
        Signal.PUMP_RUNNING,
    }
)

# SmartPI's learning from scratch, as the simulated zone runs it (SmartPI 0.4.0 ``HYST_UPPER_C``,
# ``HYST_LOWER_C``; 0.6.7's documentation as the test session read it on 2026-11-22: 5 cooling and
# 4 or 5 heating phases, each a full swing): on at 0.3 K under the setpoint, off at 0.5 K over it,
# decided at each VT cycle of 5 min. Assumed: SmartPI's own rules beyond the band, and that the
# zone's thermostatic head stands for SmartPI's regulation once it has learned.
LEARNING_BAND = (-0.3, 0.5)
LEARNING_CYCLE_S = 300.0
LEARNING_PHASES = 10


def daily_cycle(means: Sequence[float], amplitude: float = 3.0) -> Callable[[float], float]:
    """Outdoor temperature: a mean per day plus a daily swing, warmest at 15:00."""

    def outdoor(t: float) -> float:
        day = min(int(t // DAY), len(means) - 1)
        hour = (t % DAY) / HOUR
        return means[max(day, 0)] + amplitude * math.cos(2 * math.pi * (hour - 15.0) / 24.0)

    return outdoor


def _hour(name: str, value: float) -> None:
    if not math.isfinite(value) or not 0.0 <= value <= 24.0:
        raise ValueError(f"{name} {value}: must be an hour of the day, 0 to 24")


def setback(
    day: float, night: float, day_from_h: float, day_to_h: float
) -> Callable[[float], float]:
    """A room's setpoint by the seconds since the run's start: ``day`` from ``day_from_h`` until
    ``day_to_h`` (hours of the day, also across midnight where the first is the later), ``night``
    otherwise, every day."""
    _hour("day_from_h", day_from_h)
    _hour("day_to_h", day_to_h)
    if day_from_h == day_to_h:
        raise ValueError("the day must not be empty: day_from_h and day_to_h are equal")
    if not (math.isfinite(day) and math.isfinite(night)):
        raise ValueError("the setpoints must be finite numbers")

    def target(t: float) -> float:
        hour = (t % DAY) / HOUR
        if day_from_h < day_to_h:
            inside = day_from_h <= hour < day_to_h
        else:
            inside = hour >= day_from_h or hour < day_to_h
        return day if inside else night

    return target


def sunny(peak_kw: float, from_h: float = 10.0, to_h: float = 16.0) -> Callable[[float], float]:
    """Sun into a room, kW, by the seconds since the run's start: half a sine from ``from_h`` to
    ``to_h`` with its peak between them, 0 outside, every day."""
    _hour("from_h", from_h)
    _hour("to_h", to_h)
    if to_h <= from_h:
        raise ValueError("the sun must set after it rises: to_h must be above from_h")
    if not math.isfinite(peak_kw) or peak_kw < 0.0:
        raise ValueError("the sun's peak must be a finite number, 0 or more")

    def sun(t: float) -> float:
        hour = (t % DAY) / HOUR
        if not from_h <= hour <= to_h:
            return 0.0
        return peak_kw * math.sin(math.pi * (hour - from_h) / (to_h - from_h))

    return sun


@dataclass(frozen=True, slots=True)
class DhwSchedule:
    times_of_day_s: tuple[float, ...] = (7 * HOUR, 19 * HOUR)
    duration_s: float = 15 * 60.0

    def active(self, t: float) -> bool:
        seconds = t % DAY
        return any(start <= seconds < start + self.duration_s for start in self.times_of_day_s)


@dataclass(frozen=True, slots=True)
class SimZoneView:
    zone_id: str
    temperature: float
    target: float
    opening: float
    on_percent: float | None = None  # a TPI zone's on-percent of its cycle


@dataclass
class LearningZone:
    """A zone on SmartPI's learning from scratch (``LEARNING_…``): fully on or off, starting on;
    each phase that ends — "heat" at the band's top, "cool" at its bottom — kept with its time."""

    on: bool = True
    decided: float | None = None
    phases: list[tuple[str, float]] = field(default_factory=list)

    @property
    def learning(self) -> bool:
        return len(self.phases) < LEARNING_PHASES

    def advance(self, t: float, target: float, room: float) -> bool:
        """On or off now, deciding at each VT cycle while it learns."""
        if self.learning and (self.decided is None or t - self.decided >= LEARNING_CYCLE_S):
            self.decided = t
            if self.on and room >= target + LEARNING_BAND[1]:
                self.on = False
                self.phases.append(("heat", t))
            elif not self.on and room <= target + LEARNING_BAND[0]:
                self.on = True
                self.phases.append(("cool", t))
        return self.on


@dataclass(frozen=True, slots=True)
class SimView:
    """What an external controller sees, rounded like the recorded signals."""

    flame: bool
    flow: float
    return_: float
    dhw: bool
    outdoor: float
    confirmed_setpoint: float  # the setpoint the boiler works to now
    zones: tuple[SimZoneView, ...]
    # Each circuit's water after its valve, 0.1 °C, by its ID; the motor-driven one's under
    # "mixing". Empty without circuits.
    mixed: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SimCommand:
    ch_enable: bool | None = None
    setpoint: float | None = None
    hand_back: bool = False
    # A gateway's ``MM=`` (I13.7): the boiler's maximum modulation, 0–100 % of its range; below
    # 0 clears it; ``None`` leaves it as it is.
    max_modulation: float | None = None
    # The motor-driven mixing circuit: drive A takes a target temperature, drive B a position,
    # 0–100 %. A command of the other drive's kind, or with no such circuit, is refused
    # (``ValueError``). Neither touches the boiler's override.
    mixing_target: float | None = None
    mixing_position: float | None = None


type Controller = Callable[[float, SimView], SimCommand | None]


@dataclass(frozen=True, slots=True)
class Scenario:
    boiler: BoilerProfile
    house: HouseProfile
    zones: tuple[ZoneProfile, ...]
    outdoor: Callable[[float], float]
    days: float = 1.0
    start: float = 0.0
    step_s: float = DEFAULT_STEP_S  # at most MAX_STEP_S
    dhw: DhwSchedule | None = None
    signals: frozenset[Signal] = DEFAULT_SIGNALS
    weather_bias_k: float = 0.5  # the weather entity reads slightly off the boiler's sensor
    controller: Controller | None = None
    control_period_s: float = 30.0
    override_expires_s: float | None = 60.0  # None: an override holds until changed
    without_override: WithoutOverride = WithoutOverride.OWN_CURVE
    tpi: TpiConfig | None = None  # switch valves driven by TPI; None: thermostatic heads
    # A TPI zone's cycles begin this many seconds into the run (``TpiZone.phase_s``: its setpoint
    # set that much later than another's); a zone not named begins its cycles with the run.
    tpi_phases: Mapping[str, float] = field(default_factory=dict)
    learning: frozenset[str] = frozenset()  # zones on SmartPI's learning from scratch
    # A room's temperature at the start where it is not its setpoint, as J4 puts one with
    # ``boiler_sim.set_room_temperature``; its emitter starts neutral for it (``Plant.settle``).
    rooms_start: Mapping[str, float] = field(default_factory=dict)
    # W32 (each off by default). The circuits' rooms, given to the plant: the motor-driven one
    # and the pumped and fixed-valve ones.
    mixing: MixingSetup | None = None
    circuits: tuple[PumpedSetup | FixedValveSetup, ...] = ()
    # A room's setpoint by the seconds since the run's start (setbacks); the view and the
    # recorded target follow it. A room not named keeps its own.
    targets: Mapping[str, Callable[[float], float]] = field(default_factory=dict)
    # Sun into a room, kW, by the seconds since the run's start.
    sun: Mapping[str, Callable[[float], float]] = field(default_factory=dict)
    # A room's own TPI: overrides ``tpi`` for it; where ``tpi`` is ``None`` the rooms not named
    # keep their thermostatic heads. ``tpi_phases`` applies to them too.
    zone_tpi: Mapping[str, TpiConfig] = field(default_factory=dict)


@dataclass
class CircuitSeries:
    """A circuit recorded at each step: its water and the water after its valve (0.1 °C), the
    share of the boiler's water its valve lets in (0.01) and whether it circulates."""

    water: Series[float] = field(default_factory=Series)
    mixed: Series[float] = field(default_factory=Series)
    share: Series[float] = field(default_factory=Series)
    flowing: Series[bool] = field(default_factory=Series)


@dataclass
class SimResult:
    history: History
    burner_kwh: float = 0.0  # all burner output
    ch_kwh: float = 0.0  # burner output for heating
    emitted_kwh: float = 0.0  # taken from the water by the emitters
    room_kwh: float = 0.0  # passed on by the emitters to the rooms
    water_start: float = 0.0
    water_end: float = 0.0
    emitters_start_kwh: float = 0.0  # heat in the emitters on its way to the rooms
    emitters_end_kwh: float = 0.0
    # Burner output for heating per day of the run, the last one the day it ended in, complete
    # or not: their sum is ``ch_kwh`` whatever the step (P-112).
    daily_ch_kwh: list[float] = field(default_factory=list)
    override_s: float = 0.0  # time an external override was in force
    commands: int = 0
    ch_switchings: int = 0  # the CH enable the boiler gets turning on or off
    # Each learning zone's ended phases, ("heat" or "cool", time) (``LearningZone``).
    learning_phases: dict[str, list[tuple[str, float]]] = field(default_factory=dict)
    # Each circuit by its ID (the motor-driven one "mixing"), and the heat in the circuits' water
    # against 0 °C at the start and the end: the burner's output equals what the emitters took
    # plus what the boiler's water, the circuits' water and the emitters stored.
    circuits: dict[str, CircuitSeries] = field(default_factory=dict)
    circuits_start_kwh: float = 0.0
    circuits_end_kwh: float = 0.0


def _on_percent(
    tpi: dict[str, TpiZone] | None, learning: dict[str, LearningZone], zone_id: str, opening: float
) -> float | None:
    """What VT publishes as the zone's on-percent: TPI's; a learning zone's, fully on or off."""
    zone = learning.get(zone_id)
    if zone is not None and zone.learning:
        return opening
    if tpi is None or zone_id not in tpi:
        return None
    return tpi[zone_id].percent


def _check_names(scenario: Scenario) -> None:
    """A room named in ``targets``, ``sun`` or ``zone_tpi`` must be in the layout."""
    ids = {z.zone_id for z in scenario.zones}
    for field_name in ("targets", "sun", "zone_tpi"):
        unknown = sorted(set(getattr(scenario, field_name)) - ids)
        if unknown:
            raise ValueError(f"Scenario.{field_name} names rooms not in the layout: {unknown}")


def _command_mixing(circuit: MixingCircuit | None, command: SimCommand) -> None:
    """A command's part for the motor-driven circuit, refused where it cannot be given."""
    target, position = command.mixing_target, command.mixing_position
    if target is None and position is None:
        return
    if circuit is None:
        raise ValueError("a mixing command, and the scenario has no mixing circuit")
    if target is not None:
        if circuit.drive is not MixingDrive.TARGET:
            raise ValueError("a mixing target for a valve that takes a position (drive B)")
        if not math.isfinite(target):
            raise ValueError(f"mixing_target {target}: must be a finite number")
        if circuit.controller is not None:
            circuit.controller.write(target)
    if position is not None:
        if circuit.drive is not MixingDrive.POSITION:
            raise ValueError("a mixing position for a controller that takes a target (drive A)")
        if not math.isfinite(position) or not 0.0 <= position <= 100.0:
            raise ValueError(f"mixing_position {position}: must be a number from 0 to 100")
        circuit.valve.command = position


def reference_outputs(scenario: Scenario) -> list[float]:
    return _reference_outputs(scenario.house, scenario.zones)


def simulate(scenario: Scenario) -> SimResult:
    boiler, zones = scenario.boiler, scenario.zones
    dt = scenario.step_s
    if not 0.0 < dt <= MAX_STEP_S:
        raise ValueError(f"step_s {dt}: must be above 0 and at most {MAX_STEP_S} s (PB-92)")
    _check_names(scenario)
    dt_h = dt / HOUR
    steps = round(scenario.days * DAY / dt)
    t0 = scenario.start
    plant = Plant(
        boiler,
        scenario.house,
        zones,
        water=boiler_setpoint(boiler, scenario.outdoor(t0)) - 5.0,
        override_expires_s=scenario.override_expires_s,
        without_override=scenario.without_override,
        mixing=scenario.mixing,
        circuits=scenario.circuits,
    )
    for i, z in enumerate(zones):
        plant.room[i] = scenario.rooms_start.get(z.zone_id, plant.room[i])
    plant.settle(scenario.outdoor(0.0))
    tpi: dict[str, TpiZone] | None = None
    if scenario.tpi is not None or scenario.zone_tpi:
        tpi = {}
        for z in zones:
            config = scenario.zone_tpi.get(z.zone_id, scenario.tpi)
            if config is not None:
                tpi[z.zone_id] = TpiZone(config, phase_s=scenario.tpi_phases.get(z.zone_id, 0.0))
    # The circuits by their IDs, the motor-driven one's "mixing".
    named: dict[str, MixingCircuit | PumpedCircuit] = {}
    if plant.mixing is not None:
        named["mixing"] = plant.mixing
    for setup, circuit in zip(scenario.circuits, plant.circuits, strict=True):
        named[setup.circuit_id] = circuit
    circuit_series = {circuit_id: CircuitSeries() for circuit_id in named}
    learning = {z.zone_id: LearningZone() for z in zones if z.zone_id in scenario.learning}

    record = scenario.signals
    signals: dict[Signal, Series] = {s: Series() for s in record}
    zone_series = {z.zone_id: ZoneSeries(z.zone_id) for z in zones}
    weather: Series[float] = Series()
    result = SimResult(
        History(signals, zone_series, weather),
        water_start=plant.water,
        emitters_start_kwh=sum(plant.stored),
        circuits=circuit_series,
        circuits_start_kwh=_circuits_kwh(named),
    )
    day_ch = 0.0
    day = 0
    demand: bool | None = None

    next_control = t0
    water = plant.water
    view_flow, view_return, view_flame, view_setpoint = water, water, False, water

    for step in range(steps):
        t = t0 + step * dt
        if int((t - t0) // DAY) != day:
            result.daily_ch_kwh.append(day_ch)
            day_ch = 0.0
            day = int((t - t0) // DAY)
        outdoor = scenario.outdoor(t - t0)
        for i, z in enumerate(zones):
            if z.zone_id in scenario.targets:
                plant.targets[i] = scenario.targets[z.zone_id](t - t0)
            if z.zone_id in scenario.sun:
                plant.sun[i] = scenario.sun[z.zone_id](t - t0)
        if tpi is None:
            openings = plant.thermostatic_openings()
        else:
            heads = plant.thermostatic_openings() if len(tpi) < len(zones) else None
            openings = [
                tpi[z.zone_id].advance(t, plant.targets[i], plant.room[i], outdoor)
                if z.zone_id in tpi
                else (heads[i] if heads is not None else 0.0)
                for i, z in enumerate(zones)
            ]
        for i, z in enumerate(zones):
            zone = learning.get(z.zone_id)
            if zone is not None and zone.learning:
                openings[i] = 1.0 if zone.advance(t, plant.targets[i], plant.room[i]) else 0.0
        dhw = scenario.dhw is not None and scenario.dhw.active(t - t0)
        if scenario.controller is not None and t >= next_control:
            next_control = t + scenario.control_period_s
            view = SimView(
                view_flame,
                round(view_flow, 1),
                round(view_return, 1),
                dhw,
                round(outdoor, 1),
                round(view_setpoint, 1),
                tuple(
                    SimZoneView(
                        z.zone_id,
                        round(plant.room[i], 1),
                        plant.targets[i],
                        round(openings[i], 2),
                        _on_percent(tpi, learning, z.zone_id, openings[i]),
                    )
                    for i, z in enumerate(zones)
                ),
                {circuit_id: round(circuit.mixed, 1) for circuit_id, circuit in named.items()},
            )
            command = scenario.controller(t, view)
            if command is not None:
                result.commands += 1
                _command_mixing(plant.mixing, command)
                if command.max_modulation is not None:
                    cap = command.max_modulation
                    plant.max_modulation = None if cap < 0 else cap
                if command.hand_back:
                    plant.gateway_ch_off = False  # CH=1, then CS=0
                    plant.clear_override()
                else:
                    if command.ch_enable is not None:
                        plant.gateway_ch_off = not command.ch_enable
                    if command.setpoint is not None:
                        plant.set_setpoint(t, command.setpoint)
        out = plant.step(t, dt, outdoor, dhw, openings)
        if out.override:
            result.override_s += dt
        if demand is not None and out.demand != demand:
            result.ch_switchings += 1
        demand = out.demand
        result.burner_kwh += out.power_kw * dt_h
        result.ch_kwh += out.ch_power_kw * dt_h
        day_ch += out.ch_power_kw * dt_h
        result.emitted_kwh += out.emitted_kw * dt_h
        result.room_kwh += out.room_kw * dt_h

        view_flow, view_return, view_flame, view_setpoint = (
            out.flow,
            out.return_,
            out.flame,
            out.setpoint,
        )
        values: dict[Signal, float | bool] = {
            Signal.FLAME: out.flame,
            Signal.FLOW: round(out.flow, 1),
            Signal.RETURN: round(out.return_, 1),
            Signal.MODULATION: round(out.modulation),
            Signal.CH_SETPOINT: round(out.setpoint, 1),
            Signal.DHW_ACTIVE: dhw,
            Signal.PRESSURE: round(out.pressure, 2),
            Signal.FLUE_GAS: round(
                (out.return_ + 5.0 + out.modulation / 10.0)
                if boiler.condensing
                else (120.0 + out.modulation / 2.0 if out.flame else out.return_),
                1,
            ),
            Signal.OUTDOOR: round(outdoor, 1),
            Signal.CH_ACTIVE: out.demand and not dhw,
            Signal.PUMP_RUNNING: out.pump or dhw,
        }
        for signal in record:
            signals[signal].append(t, values[signal])
        weather.append(t, round(outdoor + scenario.weather_bias_k, 1))
        for i, z in enumerate(zones):
            series = zone_series[z.zone_id]
            series.temperature.append(t, round(plant.room[i], 1))
            series.target.append(t, plant.targets[i])
            series.heating_enabled.append(t, True)
            series.calling.append(t, openings[i] > DEMAND_OPENING)
            series.valve_open.append(t, round(openings[i], 2))
        for circuit_id, circuit in named.items():
            recorded = circuit_series[circuit_id]
            recorded.water.append(t, round(circuit.water, 1))
            recorded.mixed.append(t, round(circuit.mixed, 1))
            recorded.share.append(t, round(circuit.share, 2))
            recorded.flowing.append(t, circuit.flowing)

    if steps:
        result.daily_ch_kwh.append(day_ch)
    result.learning_phases = {zone_id: zone.phases for zone_id, zone in learning.items()}
    result.water_end = plant.water
    result.emitters_end_kwh = sum(plant.stored)
    result.circuits_end_kwh = _circuits_kwh(named)
    return result


def _circuits_kwh(circuits: Mapping[str, MixingCircuit | PumpedCircuit]) -> float:
    """The heat in the circuits' water against 0 °C, kWh."""
    return sum(circuit.capacity * circuit.water for circuit in circuits.values())


def entered_parameters(
    boiler: BoilerProfile, heating_threshold: float | None = None
) -> ParameterSet:
    """What a user would enter for the simulated boiler (from its manual)."""
    params = (
        ParameterSet()
        .with_estimate(ParameterKey.BOILER_MIN_POWER, Estimate(boiler.min_power_kw, Source.ENTERED))
        .with_estimate(ParameterKey.BOILER_MAX_POWER, Estimate(boiler.max_power_kw, Source.ENTERED))
        .with_estimate(ParameterKey.MAX_CH_SETPOINT, Estimate(boiler.max_setpoint, Source.ENTERED))
    )
    if heating_threshold is not None:
        params = params.with_estimate(
            ParameterKey.HEATING_THRESHOLD, Estimate(heating_threshold, Source.ENTERED)
        )
    return params
