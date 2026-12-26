"""I28.2 and I28.3: each curve's own outdoor temperature, and the boiler's water as the highest
need among the circuits that claim it — the straight circuit's curve, each mixed circuit's target
plus its excess —, the claims held 15 minutes, or one cycle of the slowest room where that is
longer, so the water does not swing with TPI's cycles (W32, R1 to R5)."""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    BoilerCommand,
    ControlConfig,
    ControlInputs,
    ControlMode,
    ControlState,
    Reason,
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
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.water import (
    EXCESS_DEFAULT_K,
    HOLD_S,
    Mixer,
    WaterChoice,
    group_water,
)
from custom_components.vtherm_smart_boiler.core.water_source import (
    MAIN_GROUP,
    WaterBasis,
    WaterSource,
)
from custom_components.vtherm_smart_boiler.core.zone_watch import RECOGNITION_S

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
FLOOR_NEED = 25.0 + EXCESS_DEFAULT_K  # 30 °C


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


def test_only_the_floor_calling_runs_the_boiler_at_its_target_plus_its_excess() -> None:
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


def test_fifteen_minutes_without_a_radiator_call_lets_the_water_fall_to_the_floor() -> None:
    times = [i * MIN for i in range(40)]
    _state, decisions = run([step(t, living=t == 0.0) for t in times])
    by_time = dict(zip(times, (setpoint(d) for d in decisions), strict=True))
    assert by_time[HOLD_S - MIN] == pytest.approx(RADIATORS_AT_5)
    assert by_time[HOLD_S] == FLOOR_NEED  # decided at once, not at the next interval
    assert Reason.MIXING_ONLY in decisions[15].reasons


def test_a_new_radiator_call_raises_the_water_at_once() -> None:
    slow = replace(CONFIG, decision_interval_s=3600.0)
    times = [0.0, 60.0, 120.0]
    _state, decisions = run([step(t, living=t == 120.0) for t in times], slow)
    assert [setpoint(d) for d in decisions] == [FLOOR_NEED, FLOOR_NEED, RADIATORS_AT_5]


def test_the_floor_s_claim_is_held_too() -> None:
    """The floor stops calling: its need still holds the water for 15 minutes — at 15 °C
    outdoors, above the radiators' curve."""
    times = [0.0, 10 * MIN, HOLD_S]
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


def test_a_radiator_room_not_known_holds_nothing() -> None:
    """R1, Q1 (the owner, 2026-12-24): "if we do not know that it heats, we do not heat"."""
    lost = (room(MIN, "living", False, heating_enabled=None), room(MIN, "bath"))
    _state, decisions = run([step(0.0, living=False), step(MIN, zones=lost)])
    assert [setpoint(d) for d in decisions] == [FLOOR_NEED, FLOOR_NEED]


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
    assert setpoint(decision) == 28.0 + EXCESS_DEFAULT_K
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
    assert state.water.called_at == {}
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_a_mixed_circuit_is_reported_switched_off_too() -> None:
    _state, [decision] = run([step(0.0, enabled=False)])
    assert decision.mode is ControlMode.DISABLED
    assert decision.mixing[0].target == 25.0
    assert decision.mixing[0].claims is False  # control off clears the claims


def test_the_claims_of_a_circuit_gone_are_forgotten() -> None:
    before = replace(CONFIG, mixing=(replace(FLOOR, circuit_id="old"),))
    state, _ = run([step(0.0)], before)
    assert set(state.water.called_at) == {MAIN_GROUP, "old"}
    state, _ = run([step(MIN)], state=state)
    assert set(state.water.called_at) == {MAIN_GROUP, "floor"}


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


# --- R5.1: the claim's hold by the rooms' own cycles --------------------------------------------


@pytest.mark.parametrize(
    ("cycles", "hold"),
    [
        ((None, None), HOLD_S),
        ((None, 600.0), HOLD_S),  # a 10-minute cycle is shorter than 15 minutes
        ((600.0, 1200.0), 1200.0),  # one of the slowest room's 20-minute cycles
        ((math.nan, -60.0), HOLD_S),  # no number counts for nothing
        ((math.inf, 0.0), HOLD_S),
        ((math.nan, 1200.0), 1200.0),  # beside it, a good one still counts
    ],
)
def test_a_claim_holds_15_minutes_or_one_of_its_slowest_room_s_cycles(
    cycles: tuple, hold: float
) -> None:
    """At the setpoint: the radiators' curve until the hold is over, then the floor's need."""

    def at(t: float, calling: bool) -> ControlInputs:
        rooms = [
            room(t, zone_id, calling, cycle_s=cycle)
            for zone_id, cycle in zip(("living", "attic"), cycles, strict=True)
        ]
        return step(t, zones=(*rooms, room(t, "bath")))

    assert HOLD_S == 900.0
    _state, decisions = run([at(0.0, True), at(hold - 10.0, False), at(hold, False)])
    assert [setpoint(d) for d in decisions] == [
        pytest.approx(RADIATORS_AT_5),
        pytest.approx(RADIATORS_AT_5),
        FLOOR_NEED,
    ]


def test_a_slow_tpi_room_keeps_the_radiators_claim_through_its_cycle() -> None:
    """A radiator room on a 25-minute cycle calling 5 minutes of each: its claim holds 25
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
    # their last call was at 104 minutes: one cycle later the water falls to the floor's need
    quiet = [step(t, living=False) for t in (2 * 3600.0, 104 * MIN + cycle)]
    zones = [(room(s.now, "living", False, cycle_s=cycle), room(s.now, "bath")) for s in quiet]
    _state, after = run(
        [replace(s, zones=z) for s, z in zip(quiet, zones, strict=True)],
        state=_state,
    )
    assert setpoint(after[0]) == pytest.approx(RADIATORS_AT_5)
    assert setpoint(after[1]) == FLOOR_NEED


def test_a_slow_floor_room_keeps_the_floor_s_claim() -> None:
    zones = (room(0.0, "living", False), room(0.0, "bath", True, cycle_s=40 * MIN))
    later = (room(30 * MIN, "living", False), room(30 * MIN, "bath", False, cycle_s=40 * MIN))
    _state, decisions = run([step(0.0, zones=zones), step(30 * MIN, zones=later)])
    assert decisions[1].mixing[0].claims  # 30 minutes < the cycle's 40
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


# --- W32, step 5a ------------------------------------------------------------------------------

HALL = MixingCircuit("hall", maximum=50.0, fixed=35.0, zones=frozenset({"hall"}))
RAMPED = replace(CONFIG, ramp_k_per_min=1.0)


def by_minute(
    minutes: range,
    living: Collection[int] = (),
    bath: Collection[int] = (),
    unknown: Mapping[str, Collection[int]] | None = None,
    **kw,
) -> list[ControlInputs]:
    """One step a minute: ``living`` and ``bath`` call in the minutes given; in ``unknown``'s
    minutes VT gives nothing of the room."""
    lost = unknown or {}
    steps = []
    for minute in minutes:
        t = minute * MIN
        zones = tuple(
            ZoneState(zone_id, reported_at=t)
            if minute in lost.get(zone_id, ())
            else room(t, zone_id, minute in calls)
            for zone_id, calls in (("living", living), ("bath", bath))
        )
        steps.append(step(t, zones=zones, **kw))
    return steps


def idle_head(t: float, zone_id: str, **kw) -> ZoneState:
    """A room under VT's direct valve control whose head reports "idle" while its valve is open:
    VT's action says "heating", its device is not active."""
    kw = {"valve_regulated": True, "calling": True, "device_active": False} | kw
    return replace(room(t, zone_id), **kw)


def heating(decision) -> bool | None:
    return None if decision.command is None else decision.command.ch_enable


# The groups, as the settings give them


def test_the_groups_are_the_main_one_then_each_mixed_circuit_with_its_own_excess() -> None:
    from custom_components.vtherm_smart_boiler.core.controller import water_groups

    two = replace(CONFIG, mixing=(replace(FLOOR, excess=12.5), replace(CURVED, circuit_id="up")))
    main, floor, curved = water_groups(two)
    assert (main.group_id, main.choice, main.mixer) == (MAIN_GROUP, WaterChoice.MAIN, Mixer.NONE)
    assert main.rest  # a room on no circuit takes the main curve
    assert main.zones == frozenset({"living"})
    assert (floor.group_id, floor.mixer, floor.excess, floor.highest) == (
        "floor",
        Mixer.MOTOR,
        12.5,
        40.0,
    )
    assert floor.zones == frozenset({"bath"})
    assert not floor.rest
    assert group_water(floor, 60.0, -15.0) == 25.0  # its fixed water, whatever the weather
    assert (curved.group_id, curved.excess, curved.highest) == ("up", EXCESS_DEFAULT_K, 45.0)
    assert group_water(curved, 60.0, 0.0) == pytest.approx(curve_of(0.5, 0.0).flow(0.0))


def test_a_house_s_only_circuit_behind_a_mixer_is_one_group_of_every_room() -> None:
    from custom_components.vtherm_smart_boiler.core.controller import water_groups

    only = MixingCircuit("main", maximum=40.0, fixed=28.0, every_room=True)
    [group] = water_groups(ControlConfig(curve=CURVE, mixing=(only,)))
    assert group.group_id == "circuit:main"  # never taken for the main curve's group
    assert group.rest
    assert group.choice is not WaterChoice.MAIN
    assert group.mixer is Mixer.MOTOR


# R3.2: the excess, a field of each circuit


@pytest.mark.parametrize("excess", [0.0, 5.0, 20.0])
def test_the_boiler_gives_the_floor_s_target_plus_the_circuit_s_excess(excess: float) -> None:
    config = replace(CONFIG, mixing=(replace(FLOOR, excess=excess),))
    _state, [decision] = run([step(0.0, living=False)], config)
    assert setpoint(decision) == 25.0 + excess
    assert decision.mixing[0].need == 25.0 + excess
    assert decision.mixing[0].target == 25.0  # the valve's target is as set


def test_the_excess_is_never_added_to_the_radiators_curve() -> None:
    config = replace(CONFIG, mixing=(replace(FLOOR, excess=20.0),))
    _state, [decision] = run([step(0.0, bath=False)], config)
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_each_circuit_has_its_own_excess_and_the_highest_need_wins() -> None:
    """The cooler floor with 20 K needs 45 °C, the warmer hall with none 35 °C: the needs are
    compared, not the targets."""
    config = replace(CONFIG, mixing=(replace(FLOOR, excess=20.0), replace(HALL, excess=0.0)))

    def calling(bath: bool, hall: bool) -> ControlInputs:
        zones = (room(0.0, "living", False), room(0.0, "bath", bath), room(0.0, "hall", hall))
        return step(0.0, zones=zones)

    _state, [both] = run([calling(True, True)], config)
    assert setpoint(both) == 45.0
    assert [(m.circuit_id, m.target, m.need) for m in both.mixing] == [
        ("floor", 25.0, 45.0),
        ("hall", 35.0, 35.0),
    ]
    assert both.water_source == WaterSource(WaterBasis.CALLING, ("floor",), ("bath",))
    _state, [hall] = run([calling(False, True)], config)
    assert setpoint(hall) == 35.0


def test_the_boiler_s_own_highest_water_caps_the_excess() -> None:
    config = replace(CONFIG, mixing=(replace(FLOOR, excess=20.0),), boiler_max=40.0)
    _state, [decision] = run([step(0.0, living=False)], config)
    assert setpoint(decision) == 40.0
    assert Reason.LIMIT_BOILER_MAX in decision.reasons


def test_a_circuit_of_other_automation_keeps_its_need_exact() -> None:
    """The decision of 2026-10-14 stands: nothing is added to its need, entered or read."""
    fan = OtherAutomation("fan", requests=True, needed=50.0)
    config = replace(CONFIG, other_automation=(fan,), mixing=(replace(FLOOR, excess=20.0),))
    asks = {"fan": True}
    _state, [entered] = run([step(0.0, living=False, circuit_requests=asks)], config)
    assert setpoint(entered) == 50.0
    reading = step(0.0, living=False, circuit_requests=asks, circuit_needs={"fan": 47.5})
    _state, [read] = run([reading], config)
    assert setpoint(read) == 47.5


# R3.4: the water while nobody calls


def test_a_house_with_every_circuit_mixed_waits_at_the_highest_of_their_own_waters() -> None:
    """New: before, it waited at the main curve, which no circuit of it takes."""
    only = MixingCircuit("main", maximum=40.0, fixed=28.0, every_room=True)
    config = ControlConfig(curve=CURVE, ramp_k_per_min=None, mixing=(only,))
    _state, [decision] = run([step(0.0, living=False, bath=False)], config)
    assert setpoint(decision) == 33.0  # 28 + 5, not the curve's 35
    assert heating(decision) is False
    assert decision.water_source == WaterSource(WaterBasis.NOBODY)

    mixing = (replace(FLOOR, excess=20.0), HALL)
    two = replace(CONFIG, mixing=mixing, elsewhere_zones=frozenset(), curve_zones=frozenset())
    quiet = (room(0.0, "bath", False), room(0.0, "hall", False))
    _state, [decision] = run([step(0.0, zones=quiet)], two)
    assert setpoint(decision) == 45.0  # the floor's 25 + 20 above the hall's 35 + 5


def test_one_room_on_the_main_curve_keeps_it_as_the_waiting_water() -> None:
    mixing = (replace(FLOOR, excess=20.0), HALL)
    two = replace(CONFIG, mixing=mixing, elsewhere_zones=frozenset(), curve_zones=frozenset())
    quiet = tuple(room(0.0, zone_id, False) for zone_id in ("bath", "hall", "attic"))
    _state, [decision] = run([step(0.0, zones=quiet)], two)
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)


def test_vt_calling_the_boiler_with_no_room_calling_takes_the_hold_then_the_waiting_water() -> None:
    """R7: no fault — under VT's power threshold it happens in every cycle."""
    steps = by_minute(range(16), bath={0}, vt_heat=True, outdoor_sensor=15.0)
    _state, decisions = run(steps)
    assert [heating(d) for d in decisions] == [True] * 16
    assert [setpoint(d) for d in decisions] == [FLOOR_NEED] * 15 + [CURVE.flow(15.0)]


# R5.3: the first water after a pause


def test_after_a_pause_a_floor_calling_alone_starts_at_its_own_cooler_water() -> None:
    """The radiators stop, their hold ends (minute 19), the water waits at the curve's 35 °C; the
    floor's call at minute 25 takes 30 °C at once, not 1 K a minute from the radiators' water."""
    _state, decisions = run(by_minute(range(28), living=range(5), bath=range(25, 28)), RAMPED)
    assert decisions[24].water_source == WaterSource(WaterBasis.NOBODY)
    assert setpoint(decisions[24]) == pytest.approx(RADIATORS_AT_5)
    assert [setpoint(d) for d in decisions[25:]] == [FLOOR_NEED] * 3
    assert Reason.RAMP not in decisions[25].reasons


def test_after_a_pause_the_water_starts_warmer_at_once_too() -> None:
    """At 15 °C outdoors the water waits at the curve's 25 °C, the floor needs 30 °C."""
    steps = by_minute(range(27), living=range(5), bath={25, 26}, outdoor_sensor=15.0)
    _state, decisions = run(steps, RAMPED)
    assert setpoint(decisions[24]) == CURVE.flow(15.0)
    assert setpoint(decisions[25]) == FLOOR_NEED
    assert Reason.RAMP not in decisions[25].reasons


def test_a_start_after_a_pause_cuts_a_ramp_in_the_middle_short() -> None:
    """The floor's hold ends at minute 19 and the water rises by the ramp to the waiting 35 °C;
    the radiators' call two minutes later takes 35 °C at once."""
    _state, decisions = run(by_minute(range(22), living={21}, bath=range(5)), RAMPED)
    assert [setpoint(d) for d in decisions[18:]] == pytest.approx([30.0, 31.0, 32.0, 35.0])


def test_without_a_pause_the_water_falls_by_the_ramp_and_a_group_beginning_rises_at_once() -> None:
    """The floor calls before the radiators' hold ends: the house never paused. The fall is the
    ramp's; the radiators beginning to call (W55) go to 2 K under their water in that step, not
    1 K a minute from the floor's."""
    _state, falling = run(by_minute(range(26), living=range(5), bath=range(10, 26)), RAMPED)
    assert setpoint(falling[18]) == pytest.approx(RADIATORS_AT_5)
    assert [setpoint(d) for d in falling[19:25]] == pytest.approx([34, 33, 32, 31, 30, 30])
    assert Reason.RAMP in falling[19].reasons
    _state, rising = run(by_minute(range(17), living=range(10, 17), bath=range(17)), RAMPED)
    assert [setpoint(d) for d in rising[9:16]] == pytest.approx([30, 33, 34, 35, 35, 35, 35])


def test_the_start_after_a_pause_is_made_once() -> None:
    """The radiators call one minute after the floor's start: they are a group beginning to call,
    2 K under their water at once (W55) — not a second start at their target, and not the ramp
    from the floor's water."""
    steps = by_minute(range(28), living={*range(5), 26, 27}, bath=range(25, 28))
    _state, decisions = run(steps, RAMPED)
    assert [setpoint(d) for d in decisions[25:]] == pytest.approx([30.0, 33.0, 34.0])


def test_a_gap_shorter_than_the_hold_is_no_pause() -> None:
    """The floor silent for 14 minutes, then the radiators call: held all along, so no start at
    their target — they begin to call, 2 K under their water at once (W55)."""
    _state, decisions = run(by_minute(range(16), living={15}, bath={0, 1}), RAMPED)
    assert setpoint(decisions[14]) == FLOOR_NEED
    assert setpoint(decisions[15]) == pytest.approx(RADIATORS_AT_5 - 2.0)


def test_the_start_waits_for_the_first_setpoint_decided() -> None:
    """The floor's first call falls on a step whose boiler signals are not fresh: nothing is
    decided there; the next step still starts at the floor's water."""
    steps = by_minute(range(27), living=range(5), bath={25, 26})
    steps[25] = replace(steps[25], boiler_link=False)
    _state, decisions = run(steps, RAMPED)
    assert decisions[25].command is None
    assert setpoint(decisions[26]) == FLOOR_NEED


# R7: Home Assistant restarted, VT reloaded, a room silent


@pytest.mark.parametrize(
    ("last_c", "calls", "silent", "water", "group"),
    [
        (45.0, "bath", "living", FLOOR_NEED, "floor"),  # down
        (28.0, "living", "bath", RADIATORS_AT_5, MAIN_GROUP),  # up
    ],
)
def test_a_restart_keeps_the_last_command_then_starts_at_the_calling_group_s_water(
    last_c: float, calls: str, silent: str, water: float, group: str
) -> None:
    """The holds are gone, which counts as a pause. One room never reports, so the recognition
    period lasts its ten minutes: the command of the last run stays, nothing is told and nothing
    starts there; then the water is the calling group's at once, both ways."""
    end = int(RECOGNITION_S / MIN)
    minutes = range(end + 2)
    steps = by_minute(
        minutes,
        living=minutes if calls == "living" else (),
        bath=minutes if calls == "bath" else (),
        unknown={silent: minutes},
        restored_command=BoilerCommand(True, last_c),
    )
    _state, decisions = run(steps, RAMPED)
    assert [setpoint(d) for d in decisions[:end]] == [last_c] * end
    assert {d.water_source for d in decisions[:end]} == {None}
    assert Reason.ZONES_RECOGNITION in decisions[end - 1].reasons
    assert setpoint(decisions[end]) == pytest.approx(water)
    assert Reason.RAMP not in decisions[end].reasons
    assert decisions[end].water_source == WaterSource(
        WaterBasis.CALLING, (group,), (calls,), (silent,)
    )


def test_in_the_recognition_period_without_a_command_nothing_is_written() -> None:
    steps = by_minute(range(3), bath=range(3), unknown={"living": range(3)})
    _state, decisions = run(steps, RAMPED)
    assert [(d.command, d.water_source) for d in decisions] == [(None, None)] * 3


def test_vt_reloaded_within_a_hold_keeps_the_hold_and_its_time() -> None:
    """Every room unknown from minute 5 to 8: the command stays. Back, the radiators are still
    held for their last call (minute 2) — no pause — and let go 15 minutes after it."""
    lost = range(5, 9)
    steps = by_minute(
        range(19),
        living=range(3),
        bath=range(19),
        unknown={"living": lost, "bath": lost},
        vt_heat=True,
    )
    _state, decisions = run(steps, RAMPED)
    assert [setpoint(d) for d in decisions[:17]] == pytest.approx([RADIATORS_AT_5] * 17)
    assert {decisions[minute].water_source for minute in lost} == {None}
    assert decisions[9].water_source == WaterSource(WaterBasis.HELD, (MAIN_GROUP,), ("living",))
    assert [setpoint(d) for d in decisions[17:]] == pytest.approx([34.0, 33.0])


def test_a_room_that_falls_silent_ends_its_call_and_keeps_its_hold_s_length() -> None:
    """Its thermostat no longer tells its 30-minute cycle: the hold it began keeps the length it
    had, and the room is named as unknown beside it."""

    def at(minute: int) -> ControlInputs:
        t = minute * MIN
        known = room(t, "living", True, cycle_s=30 * MIN)
        living = known if minute < 3 else ZoneState("living", reported_at=t)
        return step(t, zones=(living, room(t, "bath")))

    _state, decisions = run([at(minute) for minute in range(33)])
    assert [setpoint(d) for d in decisions[:32]] == pytest.approx([RADIATORS_AT_5] * 32)
    assert decisions[20].water_source == WaterSource(
        WaterBasis.HELD, (MAIN_GROUP,), ("living",), ("living",)
    )
    assert setpoint(decisions[32]) == FLOOR_NEED


# "Stopped", a fault, the cut-off


@pytest.mark.parametrize("cause", ["stopped", "fault"])
def test_after_stopped_or_a_fault_the_water_starts_at_the_calling_group_s(cause: str) -> None:
    off = {"heating_enabled": False, "central_off": True}
    steps = by_minute(range(8), living=range(5), bath=range(8))
    for minute in (3, 4):
        t = minute * MIN
        zones = tuple(room(t, zone_id, False, **off) for zone_id in ("living", "bath"))
        steps[minute] = (
            step(t, zones=zones)
            if cause == "stopped"
            else replace(steps[minute], boiler_fault=True)
        )
    _state, decisions = run(steps, RAMPED)
    assert [heating(d) for d in decisions] == [True] * 3 + [False] * 2 + [True] * 3
    for decision in decisions[3:5]:  # whoever calls, nobody is served
        assert decision.water_source == WaterSource(WaterBasis.NOBODY)
        assert decision.mixing[0].claims is False
    # the radiators' hold did not outlive it, and no ramp from their water
    assert [setpoint(d) for d in decisions[5:]] == [FLOOR_NEED] * 3


def test_the_outdoor_cutoff_ends_the_claims_and_after_it_the_water_starts_anew() -> None:
    """At 25 °C outdoors the floor's 30 °C is the higher need; held off, the water goes down
    towards the lowest, and the first call after it takes the floor's need at once."""
    warm = {"outdoor_sensor": 25.0}
    cut = replace(RAMPED, outdoor_cutoff=CutoffConfig(on=True, threshold=20.0, band=1.0))
    state, before = run(by_minute(range(3), bath=range(3), **warm), RAMPED)
    assert setpoint(before[-1]) == FLOOR_NEED
    state, held = run(by_minute(range(3, 6), bath=range(3, 6), **warm), cut, state)
    assert [heating(d) for d in held] == [False] * 3
    assert {d.water_source for d in held} == {WaterSource(WaterBasis.NOBODY)}
    assert [setpoint(d) for d in held] == pytest.approx([29.0, 28.0, 27.0])
    _state, after = run(by_minute(range(6, 8), bath=range(6, 8), **warm), RAMPED, state)
    assert [setpoint(d) for d in after] == [FLOOR_NEED] * 2
    assert heating(after[0]) is True


# R1: the idle head under VT's direct valve control — for the water only


def test_an_idle_head_with_an_open_valve_holds_the_radiators_water() -> None:
    zones = (idle_head(0.0, "living"), room(0.0, "bath"))
    _state, [decision] = run([step(0.0, zones=zones)])
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)
    assert decision.water_source == WaterSource(WaterBasis.CALLING, (MAIN_GROUP,), ("living",))
    assert decision.demand is not None
    assert decision.demand.zones_wanting == 1  # for the boiler's call the bath alone counts


def test_an_idle_head_never_starts_the_boiler() -> None:
    zones = (idle_head(0.0, "living"), room(0.0, "bath", False))
    _state, [decision] = run([step(0.0, zones=zones)])
    assert decision.mode is ControlMode.IDLE
    assert heating(decision) is False
    assert decision.demand is not None
    assert decision.demand.zones_wanting == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"valve_regulated": False},  # no direct valve control: as for the boiler's call
        {"calling": False},  # the valve closed; the share last applied is still above 0
        {"calling": None},  # VT tells no action
        {"heating_enabled": False},
        {"heating_enabled": None},  # nothing known of the room
        {"auto_mode": True, "calling": False, "device_active": True},  # it cools
    ],
)
def test_a_head_that_is_not_heating_holds_nothing(changes: dict) -> None:
    zones = (idle_head(MIN, "living", **changes), room(MIN, "bath"))
    _state, decisions = run([step(0.0, living=False, bath=False), step(MIN, zones=zones)])
    assert setpoint(decisions[1]) == FLOOR_NEED


# A house without a mixing valve


def test_a_house_without_a_mixing_valve_has_no_start_of_its_own() -> None:
    """Value for value as before: a pause of 20 minutes with a silent room, then a call with the
    curve raised meanwhile — the water rises by the ramp, as it always did."""
    plain = ControlConfig(curve=CURVE, ramp_k_per_min=1.0, decision_interval_s=MIN)
    steps = by_minute(range(25), living=range(5), unknown={"bath": range(1, 20)})
    state, decisions = run(steps, plain)
    assert [setpoint(d) for d in decisions] == pytest.approx([RADIATORS_AT_5] * 25)
    assert [heating(d) for d in decisions] == [True] * 5 + [False] * 20
    warmer = replace(plain, curve=replace(CURVE, design_flow=65.0))  # 39.3 °C at 5 °C outdoors
    state, after = run(by_minute(range(25, 28), living=range(25, 28)), warmer, state)
    assert [setpoint(d) for d in after] == pytest.approx([36.0, 37.0, 38.0])
    assert {d.water_source for d in (*decisions, *after)} == {None}


def test_an_idle_head_changes_nothing_without_a_mixing_valve() -> None:
    plain = ControlConfig(curve=CURVE, ramp_k_per_min=None)
    zones = (idle_head(0.0, "living"), room(0.0, "bath", False))
    _state, [decision] = run([step(0.0, zones=zones)], plain)
    assert heating(decision) is False
    assert setpoint(decision) == pytest.approx(RADIATORS_AT_5)
