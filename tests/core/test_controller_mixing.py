"""I28.2 and I28.3: each curve's own outdoor temperature, and the boiler's water as the highest
need among the circuits that claim it — the straight circuit's curve, each mixed circuit's target
plus the margin —, the claims held 30 minutes so the water does not swing with TPI's cycles."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    CLAIM_CYCLES,
    CLAIM_HOLD_S,
    ControlConfig,
    ControlInputs,
    ControlMode,
    ControlState,
    Reason,
    claim_hold_s,
    decide,
)
from custom_components.vtherm_smart_boiler.core.curve import (
    DEFAULT_TIME_CONSTANT_S,
    UNDERFLOOR_TIME_CONSTANT_S,
    HeatingCurve,
    OutdoorState,
    curve_of,
    outdoor_time_constant,
    update_outdoor,
)
from custom_components.vtherm_smart_boiler.core.demand import zone_wants_heat
from custom_components.vtherm_smart_boiler.core.installation import (
    EmitterType,
    MixingDrive,
    MixingTarget,
)
from custom_components.vtherm_smart_boiler.core.limits import FlowLimits
from custom_components.vtherm_smart_boiler.core.mixing import MIXING_MARGIN_K, MixingCircuit
from custom_components.vtherm_smart_boiler.core.readings import ZoneState

MIN = 60.0
CURVE = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0)
FLOOR = MixingCircuit("floor", maximum=40.0, fixed=25.0, zones=frozenset({"bath"}))
CONFIG = ControlConfig(
    curve=CURVE,
    ramp_k_per_min=None,
    mixing=(FLOOR,),
    elsewhere_zones=frozenset({"living"}),
    curve_zones=frozenset({"living"}),
)
RADIATORS_AT_5 = CURVE.flow(5.0)  # 35 °C
FLOOR_NEED = 25.0 + MIXING_MARGIN_K  # 30 °C


def room(t: float, zone_id: str, calling: bool = True, **kw) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    return ZoneState(zone_id, reported_at=t, valve_open=0.6 if calling else 0.0, **kw)


def step(t: float, living: bool = True, bath: bool = True, **kw) -> ControlInputs:
    kw.setdefault("enabled", True)
    kw.setdefault("flame", False)
    kw.setdefault("dhw", False)
    kw.setdefault("outdoor_sensor", 5.0)
    kw.setdefault("starts", ())
    kw.setdefault("zones", (room(t, "living", living), room(t, "bath", bath)))
    kw.setdefault("vt_heat", any(z.is_known(t, None) and zone_wants_heat(z) for z in kw["zones"]))
    return ControlInputs(now=t, **kw)


def run(steps, config: ControlConfig = CONFIG, state: ControlState | None = None):
    state = state or ControlState()
    decisions = []
    for inputs in steps:
        state, decision = decide(state, inputs, config)
        decisions.append(decision)
    return state, decisions


def setpoint(decision) -> float | None:
    return None if decision.command is None else decision.command.setpoint


def test_both_circuits_calling_take_the_radiators_curve() -> None:
    _state, [decision] = run([step(0.0)])
    assert decision.mode is ControlMode.HEATING
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)
    assert Reason.MIXING_ONLY not in decision.reasons
    [floor] = decision.mixing
    assert (floor.circuit_id, floor.target, floor.calling, floor.claims) == (
        "floor",
        25.0,
        True,
        True,
    )
    assert floor.need == FLOOR_NEED
    assert floor.outdoor is None  # a fixed target reads no outdoor temperature


def test_the_floor_s_need_holds_the_water_where_it_is_higher() -> None:
    """At 15 °C outdoors the radiators' curve gives 25 °C, the floor needs 30 °C."""
    _state, [decision] = run([step(0.0, outdoor_sensor=15.0)])
    assert setpoint(decision) == FLOOR_NEED
    assert Reason.LIMIT_CIRCUIT_NEED in decision.reasons


def test_only_the_floor_calling_runs_the_boiler_at_its_target_plus_the_margin() -> None:
    _state, [decision] = run([step(0.0, living=False)])
    assert decision.command is not None
    assert decision.command.ch_enable is True
    assert setpoint(decision) == FLOOR_NEED
    assert Reason.MIXING_ONLY in decision.reasons
    assert Reason.COMFORT_CORRECTION not in decision.reasons


def test_tpi_flapping_keeps_the_water_at_the_radiators_curve() -> None:
    """A radiator room calling 5 minutes of every 15, for three hours: the water stays at the
    radiators' curve — no swing to the floor's need between the calls."""
    steps = [step(t, living=(t % (15 * MIN)) < 5 * MIN) for t in [i * MIN for i in range(3 * 60)]]
    _state, decisions = run(steps)
    assert [setpoint(d) for d in decisions] == [pytest.approx(RADIATORS_AT_5)] * len(decisions)


def test_thirty_minutes_without_a_radiator_call_lets_the_water_fall_to_the_floor() -> None:
    times = [i * MIN for i in range(40)]
    _state, decisions = run([step(t, living=t == 0.0) for t in times])
    by_time = dict(zip(times, (setpoint(d) for d in decisions), strict=True))
    assert by_time[CLAIM_HOLD_S - MIN] == pytest.approx(RADIATORS_AT_5)
    assert by_time[CLAIM_HOLD_S] == FLOOR_NEED  # decided at once, not at the next interval
    assert Reason.MIXING_ONLY in decisions[30].reasons


def test_a_new_radiator_call_raises_the_water_at_once() -> None:
    slow = replace(CONFIG, decision_interval_s=3600.0)
    times = [0.0, 60.0, 120.0]
    _state, decisions = run([step(t, living=t == 120.0) for t in times], slow)
    assert [setpoint(d) for d in decisions] == [FLOOR_NEED, FLOOR_NEED, RADIATORS_AT_5]


def test_the_floor_s_claim_is_held_too() -> None:
    """The floor stops calling: its need still holds the water for 30 minutes — at 15 °C
    outdoors, above the radiators' curve."""
    times = [0.0, 10 * MIN, CLAIM_HOLD_S]
    steps = [step(t, bath=t == 0.0, outdoor_sensor=15.0) for t in times]
    _state, decisions = run(steps)
    assert [setpoint(d) for d in decisions] == [FLOOR_NEED, FLOOR_NEED, CURVE.flow(15.0)]
    assert decisions[1].mixing[0].calling is False
    assert decisions[1].mixing[0].claims is True
    assert decisions[2].mixing[0].need is None


def test_control_switched_off_clears_the_claims() -> None:
    steps = [step(0.0), step(MIN, living=False, enabled=False), step(2 * MIN, living=False)]
    _state, decisions = run(steps)
    assert setpoint(decisions[2]) == FLOOR_NEED  # the radiators' claim did not survive


def test_a_hand_back_for_a_blocker_clears_the_claims() -> None:
    steps = [
        step(0.0),
        step(MIN, living=False, blockers=("no_flame_signal",)),
        step(2 * MIN, living=False),
    ]
    _state, decisions = run(steps)
    assert decisions[1].mode is ControlMode.NOT_ALLOWED
    assert setpoint(decisions[2]) == FLOOR_NEED


def test_the_boiler_s_fault_clears_the_claims() -> None:
    steps = [step(0.0), step(MIN, living=False, boiler_fault=True), step(2 * MIN, living=False)]
    _state, decisions = run(steps)
    assert decisions[1].mode is ControlMode.BOILER_FAULT
    assert setpoint(decisions[2]) == FLOOR_NEED


def test_stopped_clears_the_claims() -> None:
    off = (
        room(MIN, "living", False, heating_enabled=False, central_off=True),
        room(MIN, "bath", False, heating_enabled=False, central_off=True),
    )
    steps = [step(0.0), step(MIN, zones=off), step(2 * MIN, living=False)]
    _state, decisions = run(steps)
    assert setpoint(decisions[2]) == FLOOR_NEED


def test_a_valve_closed_for_safety_claims_nothing() -> None:
    """Only the floor calls, its valve closed for the heat: the curve, not its need."""
    closed = step(0.0, living=False, mixing_closed=frozenset({"floor"}))
    _state, [decision] = run([closed])
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)
    assert Reason.MIXING_ONLY not in decision.reasons
    assert decision.mixing[0].need is None
    assert decision.mixing[0].claims is True


def test_a_radiator_room_not_known_holds_the_curve() -> None:
    """The warmer side: a room on the straight circuit that cannot say whether it calls."""
    lost = (room(MIN, "living", False, heating_enabled=None), room(MIN, "bath"))
    _state, decisions = run([step(0.0, living=False), step(MIN, zones=lost)])
    assert [setpoint(d) for d in decisions] == [FLOOR_NEED, pytest.approx(RADIATORS_AT_5)]


def test_a_room_on_no_circuit_calls_for_the_curve() -> None:
    zones = (room(0.0, "living", False), room(0.0, "bath"), room(0.0, "attic"))
    _state, [decision] = run([step(0.0, zones=zones)])
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_a_room_split_between_the_floor_and_the_radiators_calls_for_both() -> None:
    config = replace(CONFIG, elsewhere_zones=frozenset({"living", "bath"}))
    _state, [decision] = run([step(0.0, living=False)], config)
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_a_room_of_a_circuit_run_by_other_automation_calls_for_the_curve() -> None:
    other = OtherAutomation("fan", zones=frozenset({"living"}))
    config = replace(CONFIG, other_automation=(other,), curve_zones=frozenset())
    _state, [decision] = run([step(0.0)], config)
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_the_only_circuit_behind_a_mixing_valve_runs_the_boiler_at_its_need() -> None:
    only = MixingCircuit("main", maximum=40.0, fixed=28.0, every_room=True)
    config = ControlConfig(curve=CURVE, ramp_k_per_min=None, mixing=(only,))
    _state, [decision] = run([step(0.0)], config)
    assert setpoint(decision) == 28.0 + MIXING_MARGIN_K
    assert Reason.MIXING_ONLY in decision.reasons


def test_the_boiler_s_water_stays_capped_as_before() -> None:
    hot = MixingCircuit("floor", maximum=60.0, fixed=55.0, zones=frozenset({"bath"}))
    config = replace(CONFIG, mixing=(hot,), boiler_max=50.0)
    _state, [decision] = run([step(0.0, living=False)], config)
    assert setpoint(decision) == 50.0
    assert Reason.LIMIT_BOILER_MAX in decision.reasons
    low = replace(CONFIG, limits=FlowLimits(hard_min=33.0))
    _state, [decision] = run([step(0.0, living=False)], low)
    assert setpoint(decision) == 33.0  # the lowest water temperature still holds


def test_a_clock_set_back_keeps_a_claim() -> None:
    state, _ = run([step(10_000.0)])
    _state, [decision] = run([step(5_000.0, living=False)], state=state)
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_without_mixed_circuits_nothing_is_claimed() -> None:
    plain = ControlConfig(curve=CURVE, ramp_k_per_min=None)
    state, [decision] = run([step(0.0, living=False)], plain)
    assert decision.mixing == ()
    assert state.curve_called_at is None
    assert state.mixing_called_at == {}
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_a_mixed_circuit_is_reported_switched_off_too() -> None:
    _state, [decision] = run([step(0.0, enabled=False)])
    assert decision.mode is ControlMode.DISABLED
    assert decision.mixing[0].target == 25.0
    assert decision.mixing[0].claims is False  # control off clears the claims


def test_the_claims_of_a_circuit_gone_are_forgotten() -> None:
    state = ControlState(mixing_called_at={"old": 0.0})
    state, _ = run([step(0.0)], state=state)
    assert set(state.mixing_called_at) == {"floor"}


# --- I28.2: one effective outdoor temperature for the house, read by every curve -------------

CURVED = MixingCircuit(
    "floor",
    maximum=45.0,
    target_mode=MixingTarget.CURVE,
    curve=curve_of(0.5, 0.0),
    drive=MixingDrive.POSITION,
    zones=frozenset({"bath"}),
)


def test_one_effective_outdoor_temperature_reaches_every_curve() -> None:
    """The makers damp the outdoor temperature once, for the building: the radiators' curve and
    the floor's read the same value, from the one ``update_outdoor`` with the house's time
    constant."""
    config = replace(CONFIG, mixing=(CURVED,), outdoor_time_constant_s=UNDERFLOOR_TIME_CONSTANT_S)
    steps = [step(0.0, outdoor_sensor=-5.0), step(4 * 3600.0, outdoor_sensor=10.0)]
    state, decisions = run(steps, config)
    house = OutdoorState()
    for inputs in steps:
        house = update_outdoor(
            house, inputs.outdoor_sensor, None, inputs.now, UNDERFLOOR_TIME_CONSTANT_S
        )
    assert state.outdoor == house
    assert house.effective is not None
    assert decisions[-1].effective_outdoor == house.effective
    assert decisions[-1].mixing[0].outdoor == house.effective
    assert decisions[-1].mixing[0].target == pytest.approx(CURVED.curve.flow(house.effective))  # type: ignore[union-attr]
    assert outdoor_time_constant({EmitterType.RADIATOR, EmitterType.UNDERFLOOR}) == (
        UNDERFLOOR_TIME_CONSTANT_S
    )
    assert outdoor_time_constant({EmitterType.RADIATOR}) == DEFAULT_TIME_CONSTANT_S


def test_the_floor_s_curve_without_outdoor_readings_takes_its_design_point() -> None:
    config = replace(CONFIG, mixing=(CURVED,))
    _state, [decision] = run([step(0.0, outdoor_sensor=None)], config)
    curve = CURVED.curve
    assert curve is not None
    assert decision.mixing[0].outdoor is None
    assert decision.mixing[0].target == pytest.approx(min(45.0, curve.flow(curve.design_outdoor)))


# --- I28.3: the claim's hold by the rooms' own cycles ------------------------------------------


@pytest.mark.parametrize(
    ("cycles", "hold"),
    [
        ((), CLAIM_HOLD_S),
        ((None, 600.0), CLAIM_HOLD_S),  # two 10-minute cycles are shorter than 30 minutes
        ((600.0, 1200.0), 2400.0),  # two of the slowest room's 20-minute cycles
        ((math.nan, -60.0, math.inf, 0.0), CLAIM_HOLD_S),  # no number counts for nothing
    ],
)
def test_a_claim_holds_30_minutes_or_two_of_its_slowest_room_s_cycles(
    cycles: tuple, hold: float
) -> None:
    assert CLAIM_CYCLES == 2
    assert claim_hold_s(cycles) == hold


def test_a_slow_tpi_room_keeps_the_radiators_claim_through_its_cycle() -> None:
    """A radiator room on a 25-minute cycle calling 5 minutes of each: its claim holds 50
    minutes, so the water stays at the radiators' curve through the 20 minutes off."""
    cycle = 25 * MIN
    times = [i * MIN for i in range(0, 120)]
    steps = [
        step(
            t,
            zones=(
                room(t, "living", (t % cycle) < 5 * MIN, cycle_s=cycle),
                room(t, "bath", True),
            ),
        )
        for t in times
    ]
    _state, decisions = run(steps)
    assert [setpoint(d) for d in decisions] == [pytest.approx(RADIATORS_AT_5)] * len(times)
    # the radiators stop calling: 50 minutes later the water falls to the floor's need
    quiet = [step(t, living=False) for t in (2 * 3600.0, 2 * 3600.0 + 2 * cycle)]
    zones = [(room(s.now, "living", False, cycle_s=cycle), room(s.now, "bath")) for s in quiet]
    _state, after = run(
        [replace(s, zones=z) for s, z in zip(quiet, zones, strict=True)],
        state=_state,
    )
    assert setpoint(after[0]) == pytest.approx(RADIATORS_AT_5)
    assert setpoint(after[1]) == FLOOR_NEED


def test_a_slow_floor_room_keeps_the_floor_s_claim() -> None:
    zones = (room(0.0, "living", False), room(0.0, "bath", True, cycle_s=40 * MIN))
    later = (room(60 * MIN, "living", False), room(60 * MIN, "bath", False, cycle_s=40 * MIN))
    _state, decisions = run([step(0.0, zones=zones), step(60 * MIN, zones=later)])
    assert decisions[1].mixing[0].claims  # 60 minutes < 2 times 40
    assert setpoint(decisions[1]) == FLOOR_NEED


# --- I28.4's second stage: a valve that does not close caps the boiler's water ----------------


def test_a_valve_that_does_not_close_caps_the_boiler_s_water_at_once() -> None:
    """Wolf locks the boiler when its mixer does not close: the boiler's water goes to the
    circuit's maximum at once — not at the next interval, not by the ramp — and back once the
    mixed water is down."""
    ramped = replace(CONFIG, ramp_k_per_min=1.0, decision_interval_s=3600.0)
    cold = -10.0  # the radiators' curve at 50 °C
    steps = [
        step(0.0, outdoor_sensor=cold),
        step(MIN, outdoor_sensor=cold, mixing_capped={"floor": 40.0}),
        step(2 * MIN, outdoor_sensor=cold),
    ]
    _state, decisions = run(steps, ramped)
    assert setpoint(decisions[0]) == pytest.approx(CURVE.flow(cold))
    assert setpoint(decisions[1]) == 40.0
    assert Reason.LIMIT_CIRCUIT_MAX in decisions[1].reasons
    assert decisions[2].target == pytest.approx(CURVE.flow(cold))


def test_w41_with_two_circuits_held_the_lower_maximum_holds() -> None:
    """W41: a circuit held at 40 and another at 35 (a controller that cannot close, a valve that
    cannot be reached): the boiler's water is the lowest of the maxima, at once."""
    low = MixingCircuit("low", maximum=35.0, fixed=25.0, zones=frozenset({"hall"}))
    two = replace(CONFIG, mixing=(FLOOR, low))
    cold = -10.0
    steps = [
        step(0.0, outdoor_sensor=cold),
        step(MIN, outdoor_sensor=cold, mixing_capped={"floor": 40.0, "low": 35.0}),
        step(2 * MIN, outdoor_sensor=cold, mixing_capped={"floor": 40.0}),
        step(3 * MIN, outdoor_sensor=cold, mixing_capped={"low": 35.0}),
    ]
    _state, decisions = run(steps, two)
    assert setpoint(decisions[0]) == pytest.approx(CURVE.flow(cold))
    assert setpoint(decisions[1]) == 35.0
    assert setpoint(decisions[2]) == 40.0
    assert setpoint(decisions[3]) == 35.0
