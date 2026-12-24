"""W32 step 2: circuits with their own water in the plant — a circuit fed by a pump of its own
(layouts 2, 12, 13) and one behind a fixed thermostatic mixing valve (layout 4).

Written from the step's spec: the mixing law with a share of 1 (pumped) or a share that follows a
setting with a lag and never exceeds ``max_share`` (fixed valve); the circuit's own pump (it
circulates only while the boiler's pump runs and one of its rooms is open); the circuits' draw as
load on the boiler's water, and the energy that balances with the water held in the circuits; a
setup that contradicts itself refused; sun in single rooms."""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Iterator, Sequence
from contextlib import AbstractContextManager

import pytest
from custom_components.boiler_sim.circuits import (
    FixedValveCircuit,
    FixedValveSetup,
    PumpedCircuit,
    PumpedSetup,
)
from custom_components.boiler_sim.mixing import MixingCircuit, MixingDrive, MixingSetup
from custom_components.boiler_sim.plant import (
    HOUR,
    WATER_KWH_PER_L_K,
    Plant,
    PlantOutput,
    WithoutOverride,
)
from custom_components.boiler_sim.profiles import BOILERS, HOUSES, shared_loop_zones

BOILER = BOILERS["condensing_small"]
DT = 10.0
LIVING, BEDROOM, BATH = "zone_living", "zone_bedroom", "zone_bath"  # the shared loop's rooms
K = 0.6  # a circuit's flow times heat capacity by default, kW/K

type Setups = Sequence[PumpedSetup | FixedValveSetup]


def pumped(zones: tuple[str, ...] = (BEDROOM,), circuit_id: str = "pump", **kw: float):
    return PumpedSetup(circuit_id, zones, **kw)


def fixed(
    zones: tuple[str, ...] = (BATH,), circuit_id: str = "valve", setting: float = 35.0, **kw: float
):
    return FixedValveSetup(circuit_id, zones, setting, **kw)


def make_plant(
    circuits: Setups = (),
    mixing: MixingSetup | None = None,
    *,
    without: WithoutOverride = WithoutOverride.OWN_CURVE,
    setpoint: float | None = 45.0,
    water: float = 40.0,
) -> Plant:
    """The shared loop's three rooms, the boiler held at ``setpoint`` as a gateway holds it."""
    p = Plant(
        BOILER,
        HOUSES["average"],
        shared_loop_zones(),
        water,
        without_override=without,
        mixing=mixing,
        circuits=circuits,
    )
    p.settle(0.0)
    if setpoint is not None:
        p.set_setpoint(0.0, setpoint, holds=True)
    return p


def steps(
    p: Plant,
    seconds: float,
    openings: Sequence[float],
    *,
    start: float = 0.0,
    dhw: bool = False,
) -> Iterator[PlantOutput]:
    """Each step's output as it is made, the circuits' state then beside it."""
    for i in range(int(seconds // DT)):
        yield p.step(start + i * DT, DT, 0.0, dhw, openings)


def run(p: Plant, seconds: float, openings: Sequence[float], **kw: object) -> list[PlantOutput]:
    return list(steps(p, seconds, openings, **kw))  # type: ignore[arg-type]


def circuit_of(p: Plant, index: int = 0) -> PumpedCircuit | FixedValveCircuit:
    circuit = p.circuits[index]
    assert isinstance(circuit, PumpedCircuit | FixedValveCircuit)
    return circuit


KINDS = {"pumped": pumped, "fixed": fixed}


def refused() -> AbstractContextManager[pytest.ExceptionInfo[ValueError]]:
    """A setup or layout that contradicts itself is refused; the spec fixes no wording."""
    return pytest.raises(ValueError)  # noqa: PT011


# --- the setups' defaults and what they refuse ---------------------------------------------------


def test_the_setups_have_their_defaults() -> None:
    p = PumpedSetup("a", (BEDROOM,))
    assert (p.flow_kw_per_k, p.water_l) == (0.6, 30.0)
    v = FixedValveSetup("b", (BATH,), 35.0)
    assert (v.max_share, v.tau_s, v.flow_kw_per_k, v.water_l) == (0.6, 60.0, 0.6, 50.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.water_l = 1.0  # type: ignore[misc]


def test_a_setup_at_its_edges_is_accepted() -> None:
    """A share of exactly 1 and very small but positive times and volumes are values, not errors."""
    FixedValveSetup(
        "v", (BATH,), 35.0, max_share=1.0, tau_s=0.001, flow_kw_per_k=1e-6, water_l=1e-3
    )
    PumpedSetup("p", (BEDROOM, BATH), flow_kw_per_k=1e-6, water_l=1e-3)
    FixedValveSetup("v", (BATH,), -5.0)  # a setting is any finite number


BAD_COMMON = [
    {"zones": ()},
    {"zones": (BEDROOM, BEDROOM)},
    {"flow_kw_per_k": 0.0},
    {"flow_kw_per_k": -0.6},
    {"flow_kw_per_k": math.nan},
    {"flow_kw_per_k": math.inf},
    {"water_l": 0.0},
    {"water_l": -5.0},
    {"water_l": math.nan},
    {"water_l": math.inf},
]
BAD_FIXED = [
    {"setting": math.nan},
    {"setting": math.inf},
    {"setting": -math.inf},
    {"max_share": 0.0},
    {"max_share": -0.1},
    {"max_share": 1.0001},
    {"max_share": 2.0},
    {"max_share": math.nan},
    {"max_share": math.inf},
    {"tau_s": 0.0},
    {"tau_s": -60.0},
    {"tau_s": math.nan},
    {"tau_s": math.inf},
]


@pytest.mark.parametrize("bad", BAD_COMMON, ids=repr)
def test_a_pumped_setup_that_contradicts_itself_is_refused(bad: dict) -> None:
    with refused():
        PumpedSetup("c", **({"zones": (BEDROOM,)} | bad))


@pytest.mark.parametrize("bad", BAD_COMMON + BAD_FIXED, ids=repr)
def test_a_fixed_valve_setup_that_contradicts_itself_is_refused(bad: dict) -> None:
    with refused():
        FixedValveSetup("c", **({"zones": (BATH,), "setting": 35.0} | bad))


# --- the plant's circuits ------------------------------------------------------------------------


def test_the_plant_without_circuits_has_none_and_runs_as_before() -> None:
    plain = Plant(BOILER, HOUSES["average"], shared_loop_zones(), 40.0)
    assert plain.circuits == ()
    assert plain.sun == [0.0, 0.0, 0.0]
    explicit = Plant(BOILER, HOUSES["average"], shared_loop_zones(), 40.0, circuits=())
    for p in (plain, explicit):
        p.settle(0.0)
        p.set_setpoint(0.0, 45.0, holds=True)
    for a, b in zip(
        run(plain, HOUR, [1.0, 0.5, 0.2]), run(explicit, HOUR, [1.0, 0.5, 0.2]), strict=True
    ):
        assert a == b
    assert plain.room == explicit.room


def test_the_circuits_are_kept_in_the_order_given_beside_the_mixing_one() -> None:
    p = make_plant(
        [fixed((BATH,), "v"), pumped((LIVING,), "p")],
        mixing=MixingSetup((BEDROOM,), drive=MixingDrive.POSITION),
    )
    assert isinstance(p.circuits, tuple)
    kinds = [type(c) for c in p.circuits]
    assert kinds == [FixedValveCircuit, PumpedCircuit]
    assert [c.indices for c in p.circuits] == [(2,), (0,)]
    assert isinstance(p.mixing, MixingCircuit)
    assert p.mixing.indices == (1,)


def test_a_list_of_setups_is_taken_as_well_as_a_tuple() -> None:
    p = make_plant([pumped()])
    assert isinstance(p.circuits, tuple)
    assert len(p.circuits) == 1


@pytest.mark.parametrize(
    ("circuits", "mixing"),
    [
        ([pumped(("zone_ghost",))], None),
        ([fixed(("zone_ghost",))], None),
        ([pumped((BEDROOM, "zone_ghost"))], None),
        ([pumped((BEDROOM,), "a"), fixed((BEDROOM, BATH), "b")], None),  # a room on two circuits
        ([pumped((BEDROOM,), "a"), pumped((BEDROOM,), "b")], None),
        ([pumped((BEDROOM,), "a"), fixed((BATH,), "a")], None),  # a circuit_id twice
        ([pumped((BEDROOM,), "a"), pumped((BATH,), "a")], None),
        ([pumped((BEDROOM,), "a")], MixingSetup((BEDROOM,))),  # on a circuit and the mixing one
        ([fixed((BEDROOM, BATH), "a")], MixingSetup((BATH,))),
    ],
    ids=[
        "unknown room pumped",
        "unknown room fixed",
        "one room unknown among known",
        "room on a pumped and a fixed circuit",
        "room on two pumped circuits",
        "id twice, pumped and fixed",
        "id twice, both pumped",
        "room on a circuit and the mixing circuit",
        "room on a fixed circuit and the mixing circuit",
    ],
)
def test_a_layout_that_contradicts_itself_is_refused(
    circuits: Setups, mixing: MixingSetup | None
) -> None:
    with refused():
        make_plant(circuits, mixing)


def test_every_room_on_a_circuit_leaves_the_boiler_s_water_to_none() -> None:
    """No room takes the boiler's water straight: nothing breaks, the boiler still carries the
    circuits' draw."""
    p = make_plant([pumped((LIVING, BEDROOM), "a"), fixed((BATH,), "b")])
    outs = run(p, HOUR, [1.0, 1.0, 1.0])
    assert all(math.isfinite(o.flow) and math.isfinite(o.return_) for o in outs)
    assert sum(o.power_kw for o in outs) > 0.0
    assert all(c.flowing for c in p.circuits)


def test_a_room_on_no_circuit_takes_the_boiler_s_water_as_before() -> None:
    """A circuit that stands (its room shut) changes nothing for the rooms fed straight."""
    plain = make_plant()
    with_circuit = make_plant([pumped((BEDROOM,))])
    openings = [0.0, 0.0, 1.0]  # only the bath, on no circuit, takes heat
    for a, b in zip(run(plain, HOUR, openings), run(with_circuit, HOUR, openings), strict=True):
        assert b.flame == a.flame
        for field in ("water", "flow", "return_", "power_kw", "emitted_kw", "room_kw"):
            assert getattr(b, field) == pytest.approx(getattr(a, field), abs=1e-9)
    assert with_circuit.room == pytest.approx(plain.room)


# --- the circuit's own pump ----------------------------------------------------------------------


@pytest.mark.parametrize("kind", KINDS)
def test_a_circuit_stands_while_its_rooms_are_shut(kind: str) -> None:
    """The boiler's pump runs for the room fed straight; the circuit's own pump does not: it
    draws nothing, its emitters take nothing, its water stands."""
    p = make_plant([KINDS[kind]((BEDROOM,))])
    circuit = circuit_of(p)
    water = circuit.water
    for out in steps(p, 600.0, [0.0, 0.0, 1.0]):
        assert out.pump
        assert not circuit.flowing
        assert circuit.drawn_kw == 0.0
        assert circuit.taken_kw == 0.0
        assert circuit.water == pytest.approx(water, abs=1e-9)


@pytest.mark.parametrize("kind", KINDS)
def test_a_circuit_circulates_once_one_of_its_rooms_is_open(kind: str) -> None:
    """One room open of two is enough; the circuit then draws from the boiler and warms."""
    p = make_plant([KINDS[kind]((BEDROOM, BATH))])
    circuit = circuit_of(p)
    water = circuit.water
    outs = []
    for out in steps(p, 900.0, [0.0, 0.0, 1.0]):
        outs.append(out)
        assert circuit.flowing
    assert circuit.drawn_kw > 0.0
    assert circuit.taken_kw > 0.0
    assert circuit.water > water + 1.0


@pytest.mark.parametrize("kind", KINDS)
def test_a_barely_open_room_still_starts_its_circuit(kind: str) -> None:
    """The circuit's rule is "above 0", not the boiler's demand threshold: 1 % opening starts it
    while the boiler is called by another room."""
    p = make_plant([KINDS[kind]((BEDROOM,))])
    circuit = circuit_of(p)
    for _out in steps(p, 120.0, [0.0, 0.01, 1.0]):
        assert circuit.flowing
    for _out in steps(p, 120.0, [0.0, 0.0, 1.0], start=120.0):
        assert not circuit.flowing


@pytest.mark.parametrize("kind", KINDS)
def test_a_circuit_stands_without_the_boiler_s_pump_whatever_its_valves(kind: str) -> None:
    """A gateway acting as master with nothing asked: the boiler's pump stands."""
    p = make_plant([KINDS[kind]((BEDROOM,))], without=WithoutOverride.OFF, setpoint=None)
    circuit = circuit_of(p)
    water = circuit.water
    for out in steps(p, 600.0, [1.0, 1.0, 1.0]):
        assert not out.pump
        assert not circuit.flowing
        assert circuit.drawn_kw == 0.0
        assert circuit.taken_kw == 0.0
    assert circuit.water == pytest.approx(water, abs=1e-9)


@pytest.mark.parametrize("kind", KINDS)
def test_a_circuit_stands_during_a_hot_water_run(kind: str) -> None:
    p = make_plant([KINDS[kind]((BEDROOM,))])
    circuit = circuit_of(p)
    run(p, 600.0, [1.0, 1.0, 1.0])
    water = circuit.water
    out = p.step(600.0, DT, 0.0, True, [1.0, 1.0, 1.0])
    assert out.dhw
    assert not out.pump
    assert not circuit.flowing
    assert circuit.drawn_kw == 0.0
    assert circuit.taken_kw == 0.0
    assert circuit.water == pytest.approx(water, abs=1e-9)


@pytest.mark.parametrize("kind", KINDS)
def test_a_circuit_flows_through_the_pump_s_overrun_then_stops(kind: str) -> None:
    """The boiler's demand ends with the room still open: the circuit follows the pump through its
    overrun and stops with it."""
    p = make_plant([KINDS[kind]((BEDROOM,))], without=WithoutOverride.OFF, setpoint=None)
    circuit = circuit_of(p)
    p.set_setpoint(0.0, 45.0, holds=True)
    run(p, HOUR, [1.0, 1.0, 1.0])
    assert circuit.flowing
    p.clear_override()
    overrun = BOILER.pump_overrun_s
    seen = [
        (o.pump, circuit.flowing) for o in steps(p, overrun + 120.0, [1.0, 1.0, 1.0], start=HOUR)
    ]
    assert all(flows == pump for pump, flows in seen)
    assert seen[0] == (True, True)
    assert seen[-1] == (False, False)
    assert sum(flows for _pump, flows in seen) == pytest.approx(overrun / DT, abs=1)


def test_the_motor_driven_circuit_keeps_circulating_with_the_boiler_s_pump() -> None:
    """Today's rule for the mixing circuit stays: it flows with the boiler's pump, its rooms open
    or not, beside a circuit with a pump of its own that stands."""
    p = make_plant([pumped((BEDROOM,))], mixing=MixingSetup((LIVING,), drive=MixingDrive.POSITION))
    assert p.mixing is not None
    for out in steps(p, 300.0, [0.0, 0.0, 1.0]):
        assert out.pump
        assert p.mixing.flowing
        assert not circuit_of(p).flowing


# --- the mixing law ------------------------------------------------------------------------------


def test_a_pumped_circuit_takes_the_boiler_s_water_as_it_is() -> None:
    """A share of 1: the water after its valve is the boiler's flow at every step; the circuit's
    water lies above its return and rises towards the flow."""
    p = make_plant([pumped((BEDROOM, BATH))])
    circuit = circuit_of(p)
    start = circuit.water
    for out in steps(p, HOUR, [0.0, 1.0, 1.0]):
        assert circuit.flowing
        assert circuit.mixed == pytest.approx(out.flow, abs=1e-6)
        assert circuit.return_ <= circuit.water
    assert circuit.water > start + 5.0


@pytest.mark.parametrize("taken", [0.0, 1.2, 3.0])
@pytest.mark.parametrize("flow", [30.0, 45.0, 70.0])
def test_a_pumped_circuit_draws_by_a_share_of_one(flow: float, taken: float) -> None:
    """Its draw is the whole of ``k (flow - return)``, with the return the circuit's water less
    half of what its emitters take over k, whatever the flow, even a flow cooler than the
    circuit."""
    circuit = circuit_of(make_plant([pumped()], setpoint=None))
    return_ = circuit.water - taken / (2.0 * K)
    assert circuit.drawn(flow, taken) == pytest.approx(K * (flow - return_))
    circuit.regulate(10.0)  # nothing to regulate: the share stays 1
    assert circuit.drawn(flow, taken) == pytest.approx(K * (flow - return_))


def drive_fixed_valve(
    circuit: FixedValveCircuit, dt: float, flow: float | None, taken: float = 0.0
) -> None:
    """One step of the circuit as the plant makes it, with the boiler's flow given."""
    circuit.regulate(dt)
    drawn = 0.0 if flow is None else circuit.drawn(flow, taken)
    circuit.advance(dt, flow, taken, drawn)


def share_of(circuit: FixedValveCircuit, flow: float) -> float:
    """The valve's share, read from what it would draw at the boiler's flow (nothing taken)."""
    return circuit.drawn(flow, 0.0) / (K * (flow - circuit.water))


def slow_valve(
    **kw: float,
) -> tuple[FixedValveCircuit, float, float]:
    """A valve on a huge volume of water, so that its return stays where it is: the share it
    aims at is then fixed — here a third, from a boiler flow 35 K above the water and a setting
    10 K above it. Returns the circuit, the boiler's flow and the share aimed at."""
    water = circuit_of(make_plant([fixed((BEDROOM,))], setpoint=None)).water
    setup = fixed((BEDROOM,), setting=water + 10.0, **({"water_l": 1e6} | kw))
    circuit = circuit_of(make_plant([setup], setpoint=None))
    assert isinstance(circuit, FixedValveCircuit)
    return circuit, water + 35.0, 10.0 / 35.0


def test_the_fixed_valve_s_share_follows_first_order_with_its_time_constant() -> None:
    circuit, flow, aimed = slow_valve(tau_s=100.0, max_share=0.6)
    drive_fixed_valve(circuit, 1.0, flow)  # it learns the boiler's flow
    first = share_of(circuit, flow)
    assert abs(first - aimed) > 0.05  # it starts away from what it aims at
    for seconds in (100, 200, 300):
        for _ in range(100):
            drive_fixed_valve(circuit, 1.0, flow)
        ratio = (share_of(circuit, flow) - aimed) / (first - aimed)
        assert ratio == pytest.approx(math.exp(-seconds / 100.0), abs=0.03)


@pytest.mark.parametrize("dt", [10.0, 100.0, 10_000.0, 100_000.0])
def test_the_fixed_valve_takes_a_step_of_any_size_exactly(dt: float) -> None:
    """An exact exponential step: stable for any step, never past what it aims at."""
    circuit, flow, aimed = slow_valve(tau_s=100.0, max_share=0.6)
    drive_fixed_valve(circuit, 1.0, flow)
    first = share_of(circuit, flow)
    drive_fixed_valve(circuit, dt, flow)
    share = share_of(circuit, flow)
    low, high = sorted((first, aimed))
    assert low - 1e-6 <= share <= high + 1e-6
    ratio = (share - aimed) / (first - aimed)
    assert ratio == pytest.approx(math.exp(-dt / 100.0), abs=0.02)


def test_the_fixed_valve_keeps_its_share_while_nothing_flows() -> None:
    circuit, flow, _aimed = slow_valve(tau_s=100.0)
    for _ in range(30):
        drive_fixed_valve(circuit, 1.0, flow)
    drive_fixed_valve(circuit, 1.0, None)  # the element still follows the last step that flowed
    before = share_of(circuit, flow)
    for _ in range(200):
        drive_fixed_valve(circuit, 10.0, None)
    assert not circuit.flowing
    assert share_of(circuit, flow) == pytest.approx(before, abs=1e-9)


@pytest.mark.parametrize(
    ("setting_over_water", "flow_over_water", "expected"),
    [
        (10.0, 2.0, 0.6),  # the aimed share is above the most it can let in: it stops at max_share
        (10.0, -5.0, 0.6),  # a flow not warmer than the return: max_share
        (-5.0, 35.0, 0.0),  # a setting below the return: shut
    ],
    ids=["flow too cool for the setting", "flow below the return", "setting below the return"],
)
def test_the_fixed_valve_stays_within_zero_and_its_largest_share(
    setting_over_water: float, flow_over_water: float, expected: float
) -> None:
    water = circuit_of(make_plant([fixed((BEDROOM,))], setpoint=None)).water
    setup = fixed(
        (BEDROOM,), setting=water + setting_over_water, tau_s=50.0, max_share=0.6, water_l=1e6
    )
    circuit = circuit_of(make_plant([setup], setpoint=None))
    flow = water + flow_over_water
    drive_fixed_valve(circuit, 1.0, flow)
    for _ in range(30):
        drive_fixed_valve(circuit, 500.0, flow)  # ten time constants a step
        assert 0.0 <= share_of(circuit, flow) <= 0.6 + 1e-9
    assert share_of(circuit, flow) == pytest.approx(expected, abs=1e-6)


def fixed_trace(
    setpoint: float, hours: float = 3.0, **setup: float
) -> list[tuple[PlantOutput, float, float]]:
    """A fixed valve on the underfloor room, the boiler held at ``setpoint``: each step's output
    with the circuit's mixed water and return."""
    p = make_plant([fixed((LIVING,), **({"setting": 38.0} | setup))], setpoint=setpoint)
    circuit = circuit_of(p)
    trace = []
    for out in steps(p, hours * HOUR, [1.0, 0.0, 0.0]):
        trace.append((out, circuit.mixed, circuit.return_))
    return trace


def test_the_fixed_valve_reaches_its_setting_when_the_boiler_s_water_is_warm_enough() -> None:
    trace = fixed_trace(60.0)
    last = [mixed for _out, mixed, _ret in trace[-int(HOUR // DT) :]]
    assert sum(last) / len(last) == pytest.approx(38.0, abs=0.7)
    assert all(abs(m - 38.0) < 2.0 for m in last)


def test_the_fixed_valve_does_not_reach_its_setting_when_the_boiler_s_water_is_too_cool() -> None:
    """It is "not perfect": with the boiler at 30 °C the mixed water stays well under 38 °C, and
    never warmer than the boiler's flow."""
    trace = fixed_trace(30.0)
    last = trace[-int(HOUR // DT) :]
    mixed = [m for _out, m, _ret in last]
    assert max(mixed) < 38.0 - 2.0
    assert sum(mixed) / len(mixed) < 38.0 - 4.0
    # A mix of the boiler's flow and the circuit's return: never warmer than the warmer of them.
    assert all(m <= max(out.flow, ret) + 1e-6 for out, m, ret in last)


def test_the_mixed_water_never_takes_more_than_max_share_of_the_boiler_s_flow() -> None:
    """Above the return by at most ``max_share`` of the gap to the boiler's flow, at every step:
    a smaller largest share gives a cooler mixed water where the setting is out of reach."""
    means = {}
    for share in (0.3, 0.6):
        trace = fixed_trace(45.0, setting=44.0, max_share=share)
        for out, mixed, return_ in trace:
            if out.flow > return_ + 1.0:
                assert mixed - return_ <= share * (out.flow - return_) + 1e-6
                assert mixed >= return_ - 1e-6
        last = [mixed for _out, mixed, _ret in trace[-int(HOUR // 2 // DT) :]]
        means[share] = sum(last) / len(last)
    assert means[0.6] > means[0.3] + 2.0


def test_a_slower_valve_follows_a_new_flow_later() -> None:
    """The lag shows in the mixed water as the circuit comes into flow: over the first ten
    minutes a valve of a long time constant is further from its setting than a quick one."""

    def error(tau_s: float) -> float:
        p = make_plant([fixed((LIVING,), setting=35.0, tau_s=tau_s)], setpoint=55.0)
        circuit = circuit_of(p)
        total = 0.0
        for _out in steps(p, 600.0, [1.0, 0.0, 0.0]):
            total += abs(circuit.mixed - 35.0)
        return total

    assert error(1200.0) > error(10.0) + 50.0


# --- the circuits' draw is the boiler's load -----------------------------------------------------


def circuits_heat_capacity(setups: Sequence[PumpedSetup | FixedValveSetup | MixingSetup]) -> float:
    return sum(s.water_l * WATER_KWH_PER_L_K for s in setups)


@pytest.mark.parametrize(
    "kinds",
    [
        pytest.param(("pumped",), id="pumped"),
        pytest.param(("fixed",), id="fixed"),
        pytest.param(("pumped", "fixed"), id="pumped and fixed"),
        pytest.param(("pumped", "fixed", "mixing"), id="with the motor-driven one"),
    ],
)
def test_the_burner_s_heat_goes_to_the_emitters_and_the_water_held(kinds: tuple[str, ...]) -> None:
    """Burner output = emitted + stored in the boiler's water and in the circuits' water, within
    1 %, whatever the circuits."""
    setups: list[PumpedSetup | FixedValveSetup] = []
    mixing = None
    rooms = iter((LIVING, BEDROOM, BATH))
    for kind in kinds:
        room = next(rooms)
        if kind == "pumped":
            setups.append(pumped((room,), "p"))
        elif kind == "fixed":
            setups.append(fixed((room,), "v", setting=36.0))
        else:
            mixing = MixingSetup((room,), drive=MixingDrive.POSITION, position=40.0)
    p = make_plant(setups, mixing, setpoint=55.0)
    held = [*p.circuits, *([p.mixing] if p.mixing is not None else [])]
    water_start = p.water
    heat_start = [c.water for c in held]
    held_setups: list[PumpedSetup | FixedValveSetup | MixingSetup] = [*setups]
    if mixing is not None:
        held_setups.append(mixing)
    burner = emitted = 0.0
    for out in steps(p, 2 * HOUR, [1.0, 1.0, 1.0]):
        burner += out.power_kw * DT / HOUR
        emitted += out.emitted_kw * DT / HOUR
    stored = (p.water - water_start) * BOILER.water_volume_l * WATER_KWH_PER_L_K
    stored += sum(
        (c.water - w0) * s.water_l * WATER_KWH_PER_L_K
        for c, w0, s in zip(held, heat_start, held_setups, strict=True)
    )
    assert burner > 5.0
    assert burner == pytest.approx(emitted + stored, rel=0.01)


# --- the separator: circuits that together ask more than the boiler's pump gives ---------------


def two_pumped(first: float, second: float) -> Plant:
    """The bedroom and the bath each on a pumped circuit, on a boiler pump of 1.0 kW/K."""
    assert BOILER.pump_flow_kw_per_k == 1.0
    return make_plant(
        [
            pumped((BEDROOM,), "a", flow_kw_per_k=first),
            pumped((BATH,), "b", flow_kw_per_k=second),
        ],
        setpoint=50.0,
    )


def test_circuits_asking_more_than_the_boiler_s_pump_are_fed_by_a_separator() -> None:
    """1.3 and 0.8 kW/K on a pump of 1.0: each circuit gets the boiler's flow only in part, mixed
    with its own return, so its water is cooler than the flow, and the boiler's return is never
    cooler than the coolest circuit's return. Energy still balances."""
    p = two_pumped(1.3, 0.8)
    circuits = [circuit_of(p, 0), circuit_of(p, 1)]
    water_start = p.water
    start = [c.water for c in circuits]
    burner = emitted = 0.0
    checked = 0
    for i, out in enumerate(steps(p, 3 * HOUR, [0.0, 1.0, 1.0])):
        burner += out.power_kw * DT / HOUR
        emitted += out.emitted_kw * DT / HOUR
        if i * DT < HOUR / 2 or not all(c.flowing for c in circuits):
            continue  # settled
        assert out.return_ >= min(c.return_ for c in circuits) - 0.05
        for c in circuits:
            assert c.mixed < out.flow
        checked += 1
    assert checked > 500
    stored = (p.water - water_start) * BOILER.water_volume_l * WATER_KWH_PER_L_K
    stored += sum(
        (c.water - w0) * s * WATER_KWH_PER_L_K
        for c, w0, s in zip(circuits, start, (30.0, 30.0), strict=True)
    )
    assert burner == pytest.approx(emitted + stored, rel=0.01)


@pytest.mark.parametrize(("first", "second"), [(0.6, 0.4), (0.5, 0.5), (0.3, 0.7)])
def test_circuits_asking_no_more_than_the_boiler_s_pump_take_its_flow_whole(
    first: float, second: float
) -> None:
    """A sum of 1.0 or less: no separator, the mixed water is the boiler's flow."""
    p = two_pumped(first, second)
    for out in steps(p, HOUR, [0.0, 1.0, 1.0]):
        for index in (0, 1):
            assert circuit_of(p, index).mixed == pytest.approx(out.flow, abs=1e-6)


def test_only_the_circuits_that_run_count_toward_the_separator() -> None:
    """The 1.3 kW/K circuit stands, its room shut: the 0.8 kW/K one alone is within the pump."""
    p = two_pumped(1.3, 0.8)
    for out in steps(p, HOUR, [0.0, 0.0, 1.0]):
        assert not circuit_of(p, 0).flowing
        assert circuit_of(p, 1).mixed == pytest.approx(out.flow, abs=1e-6)


def test_a_circuit_alone_above_the_boiler_s_pump_is_fed_by_the_separator_too() -> None:
    """Its supply is its own return plus ``k / flow`` of the way to the boiler's flow."""
    p = two_pumped(1.3, 0.8)
    circuit = circuit_of(p, 0)
    checked = 0
    before = circuit.water
    for out in steps(p, 2 * HOUR, [0.0, 1.0, 0.0]):
        assert circuit.flowing
        # The step's return, as it stood before the step warmed the circuit's water.
        return_ = circuit.return_ - (circuit.water - before)
        before = circuit.water
        supply = return_ + (1.0 / 1.3) * (out.flow - return_)
        assert circuit.mixed == pytest.approx(supply, abs=0.01)
        if out.flow - return_ < 2.5:
            continue  # not yet a flow clearly warmer than the return
        assert abs(circuit.mixed - out.flow) > 0.5
        checked += 1
    assert checked > 50  # the check of the value above holds at every step


def settled(
    p: Plant, openings: Sequence[float], seconds: float = 3 * HOUR
) -> Iterator[PlantOutput]:
    """The steps after the first hour and a half, the circuits' water by then at rest."""
    for i, out in enumerate(steps(p, seconds, openings)):
        if i * DT >= 1.5 * HOUR:
            yield out


def test_two_pumped_circuits_with_different_returns_are_fed_one_supply() -> None:
    """A floor and radiators, 0.9 + 0.8 kW/K on a pump of 1.0: both are fed the very same supply,
    ``R + f (flow - R)`` with R the flow-weighted mean of their returns and f = k / (sum of
    flows). Half the right fraction would give water cooler by a third of the way to the flow."""
    p = make_plant(
        [
            pumped((LIVING,), "floor", flow_kw_per_k=0.9),
            pumped((BEDROOM, BATH), "radiators", flow_kw_per_k=0.8),
        ],
        setpoint=50.0,
    )
    floor, radiators = circuit_of(p, 0), circuit_of(p, 1)
    f = BOILER.pump_flow_kw_per_k / 1.7
    checked = different = discriminating = 0
    for out in settled(p, [1.0, 0.3, 0.3]):
        mean_return = (0.9 * floor.return_ + 0.8 * radiators.return_) / 1.7
        supply = mean_return + f * (out.flow - mean_return)
        assert floor.mixed == pytest.approx(supply, abs=0.1)
        assert radiators.mixed == pytest.approx(supply, abs=0.1)
        assert floor.mixed == pytest.approx(
            radiators.mixed, abs=1e-6
        )  # the same, whatever their returns
        half = mean_return + 0.5 * f * (out.flow - mean_return)
        if out.flow - mean_return > 4.0:
            discriminating += 1
            assert abs(floor.mixed - half) > 0.5
        different += abs(floor.return_ - radiators.return_) > 0.5
        checked += 1
    assert checked > 500
    assert discriminating > 200
    assert different > checked / 2  # the returns are not alike: the supply is no one circuit's own


def test_the_motor_mixer_and_the_fixed_valve_are_fed_the_same_supply() -> None:
    """A pumped circuit (1.0 kW/K), the motor-driven mixer at 40 % and a fixed valve on one boiler
    pump of 1.0: S = sum of share * flow over what runs is above the pump's flow; each circuit's
    mixed water is ``share * supply + (1 - share) * return`` from the one supply."""
    p = make_plant(
        [
            pumped((BEDROOM,), "pump", flow_kw_per_k=1.0),
            fixed((BATH,), "valve", setting=38.0),
        ],
        MixingSetup((LIVING,), drive=MixingDrive.POSITION, position=40.0),
        setpoint=50.0,
    )
    mixer, pump, valve = p.mixing, circuit_of(p, 0), circuit_of(p, 1)
    assert mixer is not None
    assert isinstance(valve, FixedValveCircuit)
    checked = 0
    for out in settled(p, [1.0, 1.0, 1.0]):
        shares = (mixer.valve.position / 100.0, 1.0, share_of(valve, valve.water + 10.0))
        flows = (0.6, 1.0, 0.6)
        returns = (mixer.return_, pump.return_, valve.return_)
        total = sum(s * q for s, q in zip(shares, flows, strict=True))
        assert total > BOILER.pump_flow_kw_per_k
        mean_return = sum(s * q * r for s, q, r in zip(shares, flows, returns, strict=True)) / total
        supply = mean_return + (BOILER.pump_flow_kw_per_k / total) * (out.flow - mean_return)
        for circuit, share, return_ in zip((mixer, pump, valve), shares, returns, strict=True):
            expected = share * supply + (1.0 - share) * return_
            assert circuit.mixed == pytest.approx(expected, abs=0.1)
        assert pump.mixed == pytest.approx(supply, abs=0.1)
        checked += 1
    assert checked > 500


def test_the_circuit_s_draw_loads_the_boiler_s_water() -> None:
    """What the circuit takes from the boiler is a load on its water: with the circuit flowing the
    boiler burns more than with it standing, the radiators beside it the same."""
    burned = {}
    for open_room in (0.0, 1.0):
        p = make_plant([pumped((BEDROOM,))], setpoint=50.0)
        total = 0.0
        for out in steps(p, 2 * HOUR, [0.0, open_room, 1.0]):
            total += out.power_kw * DT / HOUR
        burned[open_room] = total
    assert burned[1.0] > burned[0.0] + 1.0


# --- sun in single rooms -------------------------------------------------------------------------


def test_sun_warms_its_room_and_no_other() -> None:
    """1 kW into the underfloor room for an hour, heating off: its room gains a little under
    1 kWh over its heat capacity (2.75 kWh/K), the others stay as they were."""
    base = make_plant(without=WithoutOverride.OFF, setpoint=None)
    sunny = make_plant(without=WithoutOverride.OFF, setpoint=None)
    assert sunny.sun == [0.0, 0.0, 0.0]
    sunny.sun[0] = 1.0
    run(base, HOUR, [0.0, 0.0, 0.0])
    run(sunny, HOUR, [0.0, 0.0, 0.0])
    assert sunny.room[0] - base.room[0] == pytest.approx(1.0 / 2.75, abs=0.03)
    assert sunny.room[0] - base.room[0] < 1.0 / 2.75
    assert sunny.room[1] == pytest.approx(base.room[1])
    assert sunny.room[2] == pytest.approx(base.room[2])


def test_sun_stops_when_it_is_set_back_to_zero() -> None:
    p = make_plant(without=WithoutOverride.OFF, setpoint=None)
    q = make_plant(without=WithoutOverride.OFF, setpoint=None)
    p.sun[1] = 2.0
    run(p, 1800.0, [0.0, 0.0, 0.0])
    run(q, 1800.0, [0.0, 0.0, 0.0])
    gain = p.room[1] - q.room[1]
    assert gain > 0.5
    p.sun[1] = 0.0
    run(p, 1800.0, [0.0, 0.0, 0.0], start=1800.0)
    run(q, 1800.0, [0.0, 0.0, 0.0], start=1800.0)
    assert p.room[1] - q.room[1] < gain  # it only fades with the room's losses, no new heat
    assert p.room[1] - q.room[1] > 0.0
