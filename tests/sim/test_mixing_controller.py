"""I28.6, drive A: the built-in controller that moves the mixing valve to hold the mixed water at
its target — reaching it on every boiler profile, never taking the mixed water above the boiler's
flow, its target kept within its own limits, holding while nothing flows; and the valve stuck."""

from __future__ import annotations

import math
from collections.abc import Iterator

import pytest
from custom_components.boiler_sim.mixing import (
    MixingController,
    MixingDrive,
    MixingSetup,
)
from custom_components.boiler_sim.plant import HOUR, Plant, PlantOutput, WithoutOverride
from custom_components.boiler_sim.profiles import BOILERS, HOUSES, shared_loop_zones

FLOOR = ("zone_living",)


def plant(
    boiler: str = "condensing_small",
    without: WithoutOverride = WithoutOverride.OWN_CURVE,
    outdoor: float = 0.0,
    **setup: object,
) -> Plant:
    p = Plant(
        BOILERS[boiler],
        HOUSES["average"],
        shared_loop_zones(),
        40.0,
        without_override=without,
        mixing=MixingSetup(FLOOR, drive=MixingDrive.TARGET, **setup),  # type: ignore[arg-type]
    )
    p.settle(outdoor)
    return p


def steps(p: Plant, start: float, seconds: float, outdoor: float = 0.0) -> Iterator[PlantOutput]:
    for i in range(int(seconds // 10)):
        yield p.step(start + i * 10.0, 10.0, outdoor, False)


@pytest.mark.parametrize("boiler", ["condensing_small", "condensing_large"])
@pytest.mark.parametrize(("target", "outdoor"), [(30.0, 0.0), (35.0, -10.0), (28.0, 5.0)])
def test_the_controller_reaches_its_target(boiler: str, target: float, outdoor: float) -> None:
    """On its own curve the boiler's flow is well above the floor's target: within ten minutes
    the mixed water is within half a kelvin of it, overshooting it by less than a kelvin, and it
    stays within a kelvin for the hours after, while the boiler's own flow swings as it cycles
    in mild weather."""
    p = plant(boiler, outdoor=outdoor, target=target)
    circuit = p.mixing
    assert circuit is not None
    reached = None
    for i, _out in enumerate(steps(p, 0.0, 4 * HOUR, outdoor)):
        t = (i + 1) * 10.0
        assert circuit.flowing
        assert circuit.mixed < target + 1.0
        if reached is None and abs(circuit.mixed - target) < 0.5:
            reached = t
        if t > 30 * 60:
            assert abs(circuit.mixed - target) < 1.0, t
    assert reached is not None
    assert reached <= 10 * 60


def test_the_controller_follows_a_new_target() -> None:
    """A target raised and lowered: the valve moves at its own speed and the mixed water follows
    within minutes."""
    p = plant(target=28.0)
    circuit = p.mixing
    assert circuit is not None
    controller = circuit.controller
    assert controller is not None
    list(steps(p, 0.0, HOUR))
    position = circuit.valve.position
    assert controller.write(36.0)
    list(steps(p, HOUR, 15 * 60))
    assert circuit.valve.position > position
    assert circuit.mixed == pytest.approx(36.0, abs=0.5)
    assert controller.write(25.0)
    list(steps(p, HOUR + 15 * 60, 15 * 60))
    assert circuit.mixed == pytest.approx(25.0, abs=0.5)


@pytest.mark.parametrize("held_at", [35.0, 40.0])
def test_the_controller_never_takes_the_mixed_water_above_the_boiler_s_flow(
    held_at: float,
) -> None:
    """A target above what the boiler gives: the valve opens all the way, and the mixed water
    reaches the boiler's flow, never above it, at every step."""
    p = plant(target=55.0)
    p.set_setpoint(0.0, held_at, holds=True)
    circuit = p.mixing
    assert circuit is not None
    for out in steps(p, 0.0, 2 * HOUR):
        assert circuit.mixed <= out.flow + 1e-9
    assert circuit.valve.position == pytest.approx(100.0)
    assert circuit.mixed == pytest.approx(out.flow)
    assert circuit.mixed < 55.0


def test_the_target_stays_within_the_controller_s_limits() -> None:
    """Above its highest it takes its highest, below its lowest its lowest; a value that is not
    a number changes nothing."""
    controller = MixingController(MixingSetup(FLOOR, target=30.0, target_min=22.0, target_max=45.0))
    assert controller.write(80.0)
    assert controller.target == 45.0
    assert controller.write(5.0)
    assert controller.target == 22.0
    assert not controller.write(math.nan)
    assert not controller.write(math.inf)
    assert controller.target == 22.0


def test_the_controller_s_output_stays_within_the_valve_s_range() -> None:
    controller = MixingController(MixingSetup(FLOOR, target=30.0))
    assert controller.advance(10.0, 80.0) == 0.0  # far too hot: closed, not below
    for _ in range(200):
        output = controller.advance(10.0, -20.0)  # far too cold: open, not beyond
    assert output == 100.0
    assert controller.integral == 100.0  # no wind-up past the valve's range


def test_the_controller_holds_while_nothing_flows() -> None:
    """The boiler's pump stands: the controller sees standing water and holds — no wind-up — so
    the valve does not swing open when the pump starts again."""
    p = plant(without=WithoutOverride.OFF, target=30.0, position=20.0)
    circuit = p.mixing
    assert circuit is not None
    controller = circuit.controller
    assert controller is not None
    for out in steps(p, 0.0, 2 * HOUR):
        assert not out.pump
    assert controller.integral == 20.0
    assert circuit.valve.command == 20.0
    assert circuit.valve.position == 20.0


def test_a_stuck_valve_stays_where_it_is_and_moves_on_once_free() -> None:
    """Stuck closed while the controller asks for more: the mixed water stays at the circuit's
    return and the controller's output rises to the full; freed, the valve moves on at its own
    speed and the controller brings the mixed water to its target."""
    p = plant(target=32.0)
    circuit = p.mixing
    assert circuit is not None
    circuit.valve.stuck = True
    for _out in steps(p, 0.0, HOUR):
        assert circuit.valve.position == 0.0
        assert circuit.mixed == pytest.approx(circuit.return_)
    assert circuit.valve.command == 100.0
    circuit.valve.stuck = False
    list(steps(p, HOUR, 10.0))
    assert 0.0 < circuit.valve.position <= 100.0 * 10.0 / circuit.valve.full_stroke_s + 1e-9
    list(steps(p, HOUR + 10.0, 30 * 60))
    assert circuit.mixed == pytest.approx(32.0, abs=0.5)
