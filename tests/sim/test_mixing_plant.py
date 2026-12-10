"""I28.6: a circuit behind a mixing valve in the plant — the mixing law, the valve's travel, no
flow without the boiler's pump, the circuit's rooms heated from its water and the boiler's water
loaded by what the circuit draws, and a setup whose values contradict each other refused."""

from __future__ import annotations

import math
from collections.abc import Iterator

import pytest
from custom_components.boiler_sim.mixing import (
    MixingDrive,
    MixingSetup,
    MixingValve,
    mixed,
)
from custom_components.boiler_sim.plant import HOUR, Plant, PlantOutput, WithoutOverride
from custom_components.boiler_sim.profiles import BOILERS, HOUSES, shared_loop_zones

FLOOR = ("zone_living",)  # the shared loop's underfloor room, behind the valve here


def plant(
    without: WithoutOverride = WithoutOverride.OWN_CURVE, outdoor: float = 0.0, **setup: object
) -> Plant:
    """Radiators fed straight and the living room's floor behind a mixing valve."""
    p = Plant(
        BOILERS["condensing_small"],
        HOUSES["average"],
        shared_loop_zones(),
        40.0,
        without_override=without,
        mixing=MixingSetup(FLOOR, **setup),  # type: ignore[arg-type]
    )
    p.settle(outdoor)
    return p


def steps(p: Plant, start: float, seconds: float, outdoor: float = 0.0) -> Iterator[PlantOutput]:
    """Each step's output as it is made, the circuit's state then beside it."""
    for i in range(int(seconds // 10)):
        yield p.step(start + i * 10.0, 10.0, outdoor, False)


def run(p: Plant, start: float, seconds: float, outdoor: float = 0.0) -> list[PlantOutput]:
    return list(steps(p, start, seconds, outdoor))


# --- the mixing law ----------------------------------------------------------------------------


@pytest.mark.parametrize(("position", "expected"), [(0.0, 25.0), (50.0, 35.0), (100.0, 45.0)])
def test_the_mixing_law_at_0_50_and_100_percent(position: float, expected: float) -> None:
    """0 % is all the circuit's return, 100 % all the boiler's flow, 50 % half of each."""
    assert mixed(position, 45.0, 25.0) == pytest.approx(expected)


@pytest.mark.parametrize("position", [0.0, 50.0, 100.0])
def test_the_plant_s_mixed_water_follows_the_law_at_every_step(position: float) -> None:
    """With the boiler held at 45 °C and the valve held where it is, the mixed water is the
    boiler's flow and the circuit's return mixed by the position — at 0 % the return itself, at
    100 % the boiler's flow itself — and the circuit's water lies between them."""
    p = plant(drive=MixingDrive.POSITION, position=position)
    p.set_setpoint(0.0, 45.0, holds=True)
    circuit = p.mixing
    assert circuit is not None
    for out in steps(p, 0.0, HOUR):
        assert circuit.flowing
        assert circuit.mixed == pytest.approx(mixed(position, out.flow, circuit.return_))
    if position == 0.0:
        assert circuit.mixed == pytest.approx(circuit.return_)
        assert circuit.drawn_kw == 0.0  # nothing comes from the boiler
    else:  # warmed from the boiler: the circuit's water between its return and the mixed water
        assert circuit.return_ < circuit.water < circuit.mixed
    if position == 100.0:
        assert circuit.mixed == pytest.approx(out.flow)


def test_the_mixed_water_rises_and_falls_with_the_position() -> None:
    """The further open, the warmer the floor's water, while the boiler's flow is warmer."""
    found = []
    for position in (0.0, 25.0, 50.0, 100.0):
        p = plant(drive=MixingDrive.POSITION, position=position)
        p.set_setpoint(0.0, 45.0, holds=True)
        run(p, 0.0, 2 * HOUR)
        assert p.mixing is not None
        found.append(p.mixing.mixed)
    assert found == sorted(found)
    assert found[-1] - found[0] > 10.0


# --- the valve's travel ------------------------------------------------------------------------


def test_the_valve_takes_its_full_stroke_time_to_move() -> None:
    """At 120 s for the full stroke: half-way after 60 s, there after 120 s, and back as slowly;
    a short command stops where it is told."""
    valve = MixingValve(0.0, 120.0)
    valve.command = 100.0
    for _ in range(6):
        valve.advance(10.0)
    assert valve.position == pytest.approx(50.0)
    for _ in range(6):
        valve.advance(10.0)
    assert valve.position == pytest.approx(100.0)
    valve.advance(10.0)
    assert valve.position == pytest.approx(100.0)  # never past its command
    valve.command = 90.0
    valve.advance(60.0)
    assert valve.position == pytest.approx(90.0)
    valve.command = 0.0
    valve.advance(60.0)
    assert valve.position == pytest.approx(40.0)


def test_a_command_shows_in_the_mixed_water_only_as_the_valve_moves() -> None:
    """A position written to a closed valve: after 30 s it is a quarter open, so the mixed water
    has moved a quarter of the way to the boiler's flow; after the full stroke, all the way. A
    slower valve takes longer."""
    for stroke, quarter_s in ((120.0, 30.0), (240.0, 60.0)):
        p = plant(drive=MixingDrive.POSITION, full_stroke_s=stroke)
        p.set_setpoint(0.0, 45.0, holds=True)
        run(p, 0.0, HOUR)
        circuit = p.mixing
        assert circuit is not None
        assert circuit.valve.position == 0.0
        circuit.valve.command = 100.0
        out = run(p, HOUR, quarter_s)[-1]
        assert circuit.valve.position == pytest.approx(25.0)
        assert circuit.mixed == pytest.approx(mixed(25.0, out.flow, circuit.return_))
        out = run(p, HOUR + quarter_s, 3 * quarter_s)[-1]
        assert circuit.valve.position == pytest.approx(100.0)
        assert circuit.mixed == pytest.approx(out.flow)


# --- no flow without the boiler's pump ---------------------------------------------------------


def test_nothing_flows_without_the_boiler_s_pump() -> None:
    """A gateway acting as master with nothing asked: the boiler's pump stands, so the circuit
    neither draws from the boiler nor heats its room, whatever the valve — its water stays, and
    the mixed water does not jump to the boiler's."""
    p = plant(without=WithoutOverride.OFF, drive=MixingDrive.POSITION, position=100.0)
    circuit = p.mixing
    assert circuit is not None
    water = circuit.water
    for out in steps(p, 0.0, HOUR):
        assert not out.pump
        assert not circuit.flowing
        assert circuit.drawn_kw == 0.0
        assert circuit.taken_kw == 0.0
    assert circuit.water == water
    assert circuit.mixed == pytest.approx(water)
    assert circuit.return_ == water


def test_the_circuit_flows_through_the_pump_s_overrun_then_stops() -> None:
    """The boiler's demand ends: the circuit flows on through the pump's overrun (five minutes)
    and stops after it; the mixed water then drifts to the circuit's water."""
    p = plant(without=WithoutOverride.OFF, drive=MixingDrive.POSITION, position=60.0)
    circuit = p.mixing
    assert circuit is not None
    p.set_setpoint(0.0, 45.0, holds=True)
    run(p, 0.0, HOUR)
    assert circuit.flowing
    p.clear_override()
    overrun = BOILERS["condensing_small"].pump_overrun_s
    flowing = [(out.pump, circuit.flowing) for out in steps(p, HOUR, overrun + 120.0)]
    assert all(flows == pump for pump, flows in flowing)
    assert flowing[0] == (True, True)
    assert flowing[-1] == (False, False)
    assert sum(flows for _pump, flows in flowing) == pytest.approx(overrun / 10.0, abs=1)
    run(p, 2 * HOUR, HOUR)
    assert circuit.mixed == pytest.approx(circuit.water, abs=0.1)


def test_nothing_flows_during_a_hot_water_run() -> None:
    """The circulation goes to the tank: the circuit stands while the boiler heats hot water."""
    p = plant(drive=MixingDrive.POSITION, position=100.0)
    p.set_setpoint(0.0, 45.0, holds=True)
    run(p, 0.0, HOUR)
    circuit = p.mixing
    assert circuit is not None
    water = circuit.water
    out = p.step(HOUR, 10.0, 0.0, True)
    assert out.dhw
    assert not out.pump
    assert not circuit.flowing
    assert circuit.water == water


# --- the circuit's rooms and the boiler's water ------------------------------------------------


def test_the_floor_is_heated_from_the_circuit_and_the_boiler_carries_it() -> None:
    """Over two hours the boiler gives the circuit what its floor took, less what its water
    gained or lost: an exact balance. A valve open further warms the floor's room more, and the
    radiators fed straight still get the boiler's water."""
    rooms = {}
    for position in (10.0, 60.0):
        p = plant(drive=MixingDrive.POSITION, position=position)
        p.set_setpoint(0.0, 45.0, holds=True)
        circuit = p.mixing
        assert circuit is not None
        start = circuit.water
        drawn = taken = 0.0
        for _out in steps(p, 0.0, 2 * HOUR):
            drawn += circuit.drawn_kw * 10.0 / HOUR
            taken += circuit.taken_kw * 10.0 / HOUR
        assert drawn - taken == pytest.approx((circuit.water - start) * circuit.capacity)
        assert taken > 0.5
        rooms[position] = p.room[0]
    assert rooms[60.0] > rooms[10.0]


def test_the_boiler_s_return_carries_the_circuit_s_draw() -> None:
    """The boiler's return falls by what the circuit draws: closed, the floor takes nothing from
    the boiler; open, it does."""
    returns = {}
    for position in (0.0, 100.0):
        p = plant(drive=MixingDrive.POSITION, position=position)
        p.set_setpoint(0.0, 45.0, holds=True)
        out = run(p, 0.0, HOUR)[-1]
        returns[position] = out.flow - out.return_
    assert returns[100.0] > returns[0.0] + 0.5


# --- a setup that contradicts itself ------------------------------------------------------------


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        ({"zones": ()}, "at least one room"),
        ({"zones": ("zone_living", "zone_living")}, "twice"),
        ({"full_stroke_s": 0.0}, "full-stroke"),
        ({"position": 101.0}, "position"),
        ({"position": -1.0}, "position"),
        ({"target_min": 50.0, "target_max": 50.0}, "lowest target"),
        ({"target": 60.0}, "within its limits"),
        ({"target": 10.0}, "within its limits"),
        ({"flow_kw_per_k": 0.0}, "flow"),
        ({"water_l": -5.0}, "water"),
    ],
)
def test_a_setup_that_contradicts_itself_is_refused(setup: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        MixingSetup(**({"zones": FLOOR} | setup))


def test_a_room_not_in_the_layout_is_refused() -> None:
    with pytest.raises(ValueError, match="not in the layout"):
        Plant(
            BOILERS["condensing_small"],
            HOUSES["average"],
            shared_loop_zones(),
            40.0,
            mixing=MixingSetup(("zone_ground",)),
        )


def test_without_a_mixing_circuit_the_plant_has_none() -> None:
    p = Plant(BOILERS["condensing_small"], HOUSES["average"], shared_loop_zones(), 40.0)
    assert p.mixing is None
    out = p.step(0.0, 10.0, 0.0, False)
    assert math.isfinite(out.flow)
