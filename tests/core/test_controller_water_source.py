"""W32 step 1a (R8, points 1 and 2): the controller tells whose water the boiler gives — the
group (or groups) whose need sets it, their rooms, and whether they call now, are held after their
last call, or nobody — in houses with a mixing valve the plugin runs. Since step 5a the water is
chosen by the rules of ``core/water.py`` (15 minutes or one cycle; an unknown room holds nothing).

Written from the plan and the contract, not from the code. The numbers are worked out by hand:
the radiators' curve here is a straight line, ``40 - outdoor`` °C (55 °C at -15 °C from the
20 °C room); the floor is fixed at 25 °C, so its need is 25 + 5 = 30 °C. At 5 °C outdoors the
curve gives 35 °C, at 15 °C outdoors 25 °C.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.demand import zone_wants_heat
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.water import EXCESS_DEFAULT_K, HOLD_S
from custom_components.vtherm_smart_boiler.core.water_source import (
    MAIN_GROUP,
    WaterBasis,
    WaterSource,
)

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
FLOOR_NEED = 25.0 + EXCESS_DEFAULT_K  # 30 °C, by hand
CURVE_AT_5 = 35.0  # 40 - 5
CURVE_AT_15 = 25.0  # 40 - 15


def room(t: float, zone_id: str, calling: bool = True, **kw) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    return ZoneState(zone_id, reported_at=t, valve_open=0.6 if calling else 0.0, **kw)


def step(t: float, calls: dict[str, bool] | None = None, unknown=(), **kw) -> ControlInputs:
    """One step: the rooms named in ``calls`` call (or not); ``unknown`` rooms give nothing
    (VT's mode not known). Default: ``living`` and ``bath`` both call."""
    calls = {"living": True, "bath": True} if calls is None else calls
    zones = tuple(
        room(t, zone_id, calling, **({"heating_enabled": None} if zone_id in unknown else {}))
        for zone_id, calling in calls.items()
    )
    kw.setdefault("enabled", True)
    kw.setdefault("flame", False)
    kw.setdefault("dhw", False)
    kw.setdefault("outdoor_sensor", 5.0)
    kw.setdefault("starts", ())
    kw.setdefault("zones", zones)
    kw.setdefault("vt_heat", any(z.is_known(t, None) and zone_wants_heat(z) for z in kw["zones"]))
    return ControlInputs(now=t, **kw)


def run(steps, config: ControlConfig = CONFIG, state: ControlState | None = None):
    state = state or ControlState()
    decisions: list[ControlDecision] = []
    for inputs in steps:
        state, decision = decide(state, inputs, config)
        decisions.append(decision)
    return state, decisions


def setpoint(decision: ControlDecision) -> float | None:
    return None if decision.command is None else decision.command.setpoint


def told(decision: ControlDecision) -> tuple:
    """The source as (basis, groups, rooms, unknown rooms), each list sorted: the order inside a
    list is the contract's open point, not this test's."""
    source = decision.water_source
    assert isinstance(source, WaterSource)
    return (
        source.basis,
        tuple(sorted(source.groups)),
        tuple(sorted(source.rooms)),
        tuple(sorted(source.unknown_rooms)),
    )


# --- who holds the water while someone calls ---------------------------------------------------


def test_the_radiators_alone_calling_hold_the_water_by_the_main_curve() -> None:
    _state, [decision] = run([step(0.0, {"living": True, "bath": False})])
    assert setpoint(decision) == pytest.approx(CURVE_AT_5)
    assert told(decision) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ())


def test_the_floor_alone_calling_holds_the_water_at_its_need() -> None:
    _state, [decision] = run([step(0.0, {"living": False, "bath": True})])
    assert setpoint(decision) == FLOOR_NEED
    assert Reason.MIXING_ONLY in decision.reasons
    assert told(decision) == (WaterBasis.CALLING, ("floor",), ("bath",), ())


def test_both_calling_the_radiators_curve_the_higher_names_only_the_main_group() -> None:
    """At 5 °C outdoors: the curve 35 °C against the floor's 30 °C."""
    _state, [decision] = run([step(0.0)])
    assert setpoint(decision) == pytest.approx(CURVE_AT_5)
    assert told(decision) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ())


def test_both_calling_the_floor_s_need_the_higher_names_only_the_floor() -> None:
    """At 15 °C outdoors: the curve 25 °C against the floor's 30 °C."""
    _state, [decision] = run([step(0.0, outdoor_sensor=15.0)])
    assert setpoint(decision) == FLOOR_NEED
    assert Reason.LIMIT_CIRCUIT_NEED in decision.reasons
    assert told(decision) == (WaterBasis.CALLING, ("floor",), ("bath",), ())


def test_equal_needs_name_both_groups_and_the_rooms_of_both() -> None:
    """A floor fixed at 30 °C needs 35 °C: the very water the curve gives at 5 °C outdoors."""
    equal = MixingCircuit("floor", maximum=40.0, fixed=30.0, zones=frozenset({"bath"}))
    _state, [decision] = run([step(0.0)], replace(CONFIG, mixing=(equal,)))
    assert setpoint(decision) == pytest.approx(35.0)
    assert told(decision) == (
        WaterBasis.CALLING,
        tuple(sorted((MAIN_GROUP, "floor"))),
        ("bath", "living"),
        (),
    )


@pytest.mark.parametrize(
    ("excess_k", "groups"),
    [
        (0.0, (MAIN_GROUP, "floor")),
        (5e-10, (MAIN_GROUP, "floor")),  # inside the 1e-9 the contract names for "equal"
        (-5e-10, (MAIN_GROUP, "floor")),
        (1e-6, ("floor",)),  # clearly higher
        (-1e-6, (MAIN_GROUP,)),  # clearly lower
    ],
)
def test_needs_are_equal_within_a_nano_kelvin_and_not_beyond(
    excess_k: float, groups: tuple[str, ...]
) -> None:
    near = MixingCircuit("floor", maximum=40.0, fixed=30.0 + excess_k, zones=frozenset({"bath"}))
    _state, [decision] = run([step(0.0)], replace(CONFIG, mixing=(near,)))
    assert told(decision)[1] == tuple(sorted(groups))


@pytest.mark.parametrize(
    ("calls", "outdoor", "water", "groups", "rooms"),
    [
        ({"living": True, "bath": False}, 5.0, 35.0, (MAIN_GROUP,), ("living",)),
        ({"living": True, "bath": False}, 15.0, 25.0, (MAIN_GROUP,), ("living",)),
        ({"living": False, "bath": True}, 5.0, 30.0, ("floor",), ("bath",)),
        ({"living": False, "bath": True}, 15.0, 30.0, ("floor",), ("bath",)),
        ({"living": True, "bath": True}, 5.0, 35.0, (MAIN_GROUP,), ("living",)),
        ({"living": True, "bath": True}, 15.0, 30.0, ("floor",), ("bath",)),
        ({"living": True, "bath": True}, 0.0, 40.0, (MAIN_GROUP,), ("living",)),
    ],
)
def test_the_group_named_is_the_one_whose_need_sets_the_water(
    calls: dict[str, bool], outdoor: float, water: float, groups: tuple, rooms: tuple
) -> None:
    _state, [decision] = run([step(0.0, calls, outdoor_sensor=outdoor)])
    assert setpoint(decision) == pytest.approx(water)
    assert told(decision) == (WaterBasis.CALLING, groups, rooms, ())


def test_a_room_on_no_circuit_calls_for_the_main_group() -> None:
    """A room listed on no circuit takes the curve: the warmer side."""
    calls = {"living": False, "bath": False, "attic": True}
    _state, [decision] = run([step(0.0, calls)])
    assert told(decision) == (WaterBasis.CALLING, (MAIN_GROUP,), ("attic",), ())


# --- the hold after a call ----------------------------------------------------------------------


def test_a_call_ended_the_rooms_that_called_last_are_named_while_the_hold_runs() -> None:
    steps = [
        step(0.0, {"living": True, "bath": False}),
        step(10 * MIN, {"living": False, "bath": False}),
        step(HOLD_S - MIN, {"living": False, "bath": False}),
    ]
    _state, decisions = run(steps)
    assert told(decisions[1]) == (WaterBasis.HELD, (MAIN_GROUP,), ("living",), ())
    assert told(decisions[2]) == (WaterBasis.HELD, (MAIN_GROUP,), ("living",), ())
    # the water itself still follows the curve, as before: the hold, not a new call
    assert setpoint(decisions[1]) == pytest.approx(CURVE_AT_5)
    assert setpoint(decisions[2]) == pytest.approx(CURVE_AT_5)


def test_the_hold_over_nobody_holds_the_water() -> None:
    steps = [
        step(0.0, {"living": True, "bath": False}),
        step(HOLD_S, {"living": False, "bath": False}),
        step(HOLD_S + 10 * MIN, {"living": False, "bath": False}),
    ]
    _state, decisions = run(steps)
    for decision in decisions[1:]:
        source = decision.water_source
        assert source == WaterSource(WaterBasis.NOBODY)
        assert (source.groups, source.rooms) == ((), ())
    # hand-worked: no claim, so the curve alone — the water as it was when no mixed circuit claims
    assert setpoint(decisions[1]) == pytest.approx(CURVE_AT_5)


def test_the_radiators_hold_over_the_floor_keeps_calling_the_floor_is_named() -> None:
    times = [0.0, 10 * MIN, HOLD_S - MIN, HOLD_S]
    steps = [step(t, {"living": t == 0.0, "bath": True}) for t in times]
    _state, decisions = run(steps)
    assert setpoint(decisions[0]) == pytest.approx(CURVE_AT_5)
    # the radiators' hold runs and their need (35) is higher than the floor's (30)
    for held in decisions[1:3]:
        assert setpoint(held) == pytest.approx(CURVE_AT_5)
        assert told(held) == (WaterBasis.HELD, (MAIN_GROUP,), ("living",), ())
    # the hold is over: the floor, calling, holds the water at its need
    assert setpoint(decisions[3]) == FLOOR_NEED
    assert told(decisions[3]) == (WaterBasis.CALLING, ("floor",), ("bath",), ())


def test_the_floor_s_hold_names_the_floor_and_the_rooms_that_called_last() -> None:
    """At 15 °C outdoors the floor's 30 °C is above the curve's 25 °C: its hold sets the water."""
    times = [0.0, 10 * MIN, HOLD_S]
    steps = [step(t, {"living": False, "bath": t == 0.0}, outdoor_sensor=15.0) for t in times]
    _state, decisions = run(steps)
    assert told(decisions[0]) == (WaterBasis.CALLING, ("floor",), ("bath",), ())
    assert setpoint(decisions[1]) == FLOOR_NEED
    assert told(decisions[1]) == (WaterBasis.HELD, ("floor",), ("bath",), ())
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)


def test_a_held_group_names_the_rooms_of_its_last_call_not_of_an_earlier_one() -> None:
    zones = {"living": True, "attic": True, "bath": False}
    steps = [
        step(0.0, zones),
        step(MIN, {"living": True, "attic": False, "bath": False}),
        step(10 * MIN, {"living": False, "attic": False, "bath": False}),
    ]
    _state, decisions = run(steps)
    assert told(decisions[0]) == (WaterBasis.CALLING, (MAIN_GROUP,), ("attic", "living"), ())
    assert told(decisions[1]) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ())
    assert told(decisions[2]) == (WaterBasis.HELD, (MAIN_GROUP,), ("living",), ())


def test_a_slow_room_cycle_lengthens_the_hold_to_one_cycle() -> None:
    """A radiator room on a 25-minute cycle: the hold is 25 minutes, not 15."""
    cycle = 25 * MIN

    def at(t: float, calling: bool) -> ControlInputs:
        zones = (room(t, "living", calling, cycle_s=cycle), room(t, "bath", False))
        return step(t, zones=zones)

    _state, decisions = run([at(0.0, True), at(20 * MIN, False), at(cycle, False)])
    assert told(decisions[1])[0] is WaterBasis.HELD  # 20 < 25 minutes
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)  # 25 minutes: over


@pytest.mark.parametrize("cycle", [float("nan"), -60.0, 0.0, float("inf"), None])
def test_a_cycle_that_is_no_positive_number_leaves_the_hold_at_15_minutes(cycle) -> None:
    def at(t: float, calling: bool) -> ControlInputs:
        zones = (room(t, "living", calling, cycle_s=cycle), room(t, "bath", False))
        return step(t, zones=zones)

    _state, decisions = run([at(0.0, True), at(HOLD_S - MIN, False), at(HOLD_S, False)])
    assert told(decisions[1])[0] is WaterBasis.HELD
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)


def test_a_clock_set_back_still_holds_and_names_the_rooms() -> None:
    state, _ = run([step(10_000.0, {"living": True, "bath": False})])
    _state, [decision] = run([step(5_000.0, {"living": False, "bath": False})], state=state)
    assert setpoint(decision) == pytest.approx(CURVE_AT_5)  # today's rule: a claim "from later"
    assert told(decision) == (WaterBasis.HELD, (MAIN_GROUP,), ("living",), ())


# --- a room of which nothing is known ----------------------------------------------------------


def test_an_unknown_room_holds_nothing_and_is_named_as_unknown() -> None:
    """R1, Q1: a radiator room that cannot say whether it calls does not hold the curve. It is
    named in ``unknown_rooms`` and not among the rooms that call."""
    steps = [
        step(0.0, {"living": False, "bath": True}),
        step(MIN, {"living": False, "bath": True}, unknown=("living",)),
    ]
    _state, decisions = run(steps)
    assert told(decisions[0]) == (WaterBasis.CALLING, ("floor",), ("bath",), ())
    assert setpoint(decisions[1]) == FLOOR_NEED
    assert told(decisions[1]) == (WaterBasis.CALLING, ("floor",), ("bath",), ("living",))


def test_a_room_unknown_since_the_start_leaves_no_source_in_the_recognition_period() -> None:
    """Nothing is decided there, so nobody's water is told; the source comes with the first
    decision, the room named as unknown."""
    calls = {"living": False, "bath": True}
    steps = [step(t, calls, unknown=("living",)) for t in (0.0, 5 * MIN, 10 * MIN)]
    _state, decisions = run(steps)
    assert [(d.command, d.water_source) for d in decisions[:2]] == [(None, None)] * 2
    assert setpoint(decisions[2]) == FLOOR_NEED
    assert told(decisions[2]) == (WaterBasis.CALLING, ("floor",), ("bath",), ("living",))


def test_an_unknown_room_is_named_where_the_floor_s_need_is_the_higher() -> None:
    """At 15 °C outdoors the floor's need is above the curve's: the floor is named, and the
    unknown room is told all the same."""
    steps = [
        step(0.0, {"living": False, "bath": True}, outdoor_sensor=15.0),
        step(MIN, {"living": False, "bath": True}, unknown=("living",), outdoor_sensor=15.0),
    ]
    _state, decisions = run(steps)
    assert setpoint(decisions[1]) == FLOOR_NEED
    basis, groups, rooms, unknown = told(decisions[1])
    assert (basis, groups, rooms) == (WaterBasis.CALLING, ("floor",), ("bath",))
    assert unknown == ("living",)


def test_an_unknown_room_alone_holds_nothing_with_no_room_calling() -> None:
    quiet = {"living": False, "bath": False}
    _state, decisions = run([step(0.0, quiet), step(MIN, quiet, unknown=("living",))])
    assert told(decisions[1]) == (WaterBasis.NOBODY, (), (), ("living",))


def test_an_unknown_room_on_the_mixed_circuit_is_told_whatever_its_group() -> None:
    """An unknown floor room holds nothing, but it is named. Both rooms answered at the step
    before, so the recognition period is over."""
    calls = {"living": True, "bath": False}
    _state, decisions = run([step(0.0, calls), step(MIN, calls, unknown=("bath",))])
    assert told(decisions[1]) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ("bath",))
    quiet = {"living": False, "bath": False}
    _state, decisions = run([step(0.0, quiet), step(MIN, quiet, unknown=("bath",))])
    assert told(decisions[1]) == (WaterBasis.NOBODY, (), (), ("bath",))


def test_a_room_unknown_for_a_while_begins_no_hold() -> None:
    """The room that went unknown renews no claim: known and silent again, nobody is named."""
    quiet = {"living": False, "bath": False}
    steps = [step(0.0, quiet), step(MIN, quiet, unknown=("living",)), step(10 * MIN, quiet)]
    _state, decisions = run(steps)
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)


def test_a_room_that_called_then_went_unknown_is_held_as_one_that_stopped() -> None:
    """The hold it began is its group's and runs on; the room is named in it and as unknown."""
    steps = [
        step(0.0, {"living": True, "bath": False}),
        step(MIN, {"living": True, "bath": False}, unknown=("living",)),
        step(HOLD_S, {"living": True, "bath": False}, unknown=("living",)),
    ]
    _state, decisions = run(steps)
    assert told(decisions[1]) == (WaterBasis.HELD, (MAIN_GROUP,), ("living",), ("living",))
    assert told(decisions[2]) == (WaterBasis.NOBODY, (), (), ("living",))


# --- a mixed circuit closed for safety holds nothing -------------------------------------------


def test_a_floor_closed_for_safety_alone_holds_nothing() -> None:
    closed = step(0.0, {"living": False, "bath": True}, mixing_closed=frozenset({"floor"}))
    _state, [decision] = run([closed])
    assert setpoint(decision) == pytest.approx(CURVE_AT_5)  # today: the curve, not its need
    assert Reason.MIXING_ONLY not in decision.reasons
    assert decision.water_source == WaterSource(WaterBasis.NOBODY)


def test_a_floor_closed_for_safety_leaves_the_radiators_to_name() -> None:
    closed = step(0.0, outdoor_sensor=15.0, mixing_closed=frozenset({"floor"}))
    _state, [decision] = run([closed])
    assert setpoint(decision) == pytest.approx(CURVE_AT_15)  # not the floor's 30 °C
    assert told(decision) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ())


def test_a_floor_held_then_closed_for_safety_holds_nothing_either() -> None:
    steps = [
        step(0.0, {"living": False, "bath": True}),
        step(MIN, {"living": False, "bath": False}),
        step(2 * MIN, {"living": False, "bath": False}, mixing_closed=frozenset({"floor"})),
    ]
    _state, decisions = run(steps)
    assert told(decisions[1]) == (WaterBasis.HELD, ("floor",), ("bath",), ())
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)


def test_a_valve_closed_for_a_circuit_that_does_not_exist_changes_nothing() -> None:
    steps = [step(0.0, mixing_closed=frozenset({"ghost"}))]
    _state, [decision] = run(steps)
    assert told(decision) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ())


# --- no source: control decides no water, no mixing valve, on/off control ----------------------


def test_control_switched_off_tells_no_source_and_clears_the_holds() -> None:
    steps = [
        step(0.0),
        step(MIN, {"living": False, "bath": False}, enabled=False),
        step(2 * MIN, {"living": False, "bath": False}),
    ]
    _state, decisions = run(steps)
    assert told(decisions[0])[0] is WaterBasis.CALLING
    assert decisions[1].mode is ControlMode.DISABLED
    assert decisions[1].water_source is None
    # the radiators' hold did not survive the switch-off: nobody holds the water
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)


def test_a_blocker_hands_back_with_no_source_and_clears_the_holds() -> None:
    steps = [
        step(0.0),
        step(MIN, {"living": False, "bath": False}, blockers=("no_flame_signal",)),
        step(2 * MIN, {"living": False, "bath": False}),
    ]
    _state, decisions = run(steps)
    assert decisions[1].mode is ControlMode.NOT_ALLOWED
    assert decisions[1].water_source is None
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)


def test_an_alarm_that_hands_back_tells_no_source() -> None:
    steps = [step(0.0), step(MIN, hand_back_alarms=("mixed_too_hot",))]
    _state, decisions = run(steps)
    assert decisions[1].mode is ControlMode.HANDED_BACK
    assert decisions[1].water_source is None


def test_a_lost_boiler_link_hands_back_with_no_source() -> None:
    config = replace(CONFIG, stale_hand_back_s=None)
    steps = [step(0.0), step(MIN, boiler_link=False)]
    _state, decisions = run(steps, config)
    assert decisions[1].command is None
    assert decisions[1].water_source is None


def test_stopped_names_nobody_and_the_claims_do_not_survive() -> None:
    """Heating is off there, but a water is decided still: it waits, for nobody."""
    off = {
        "living": room(MIN, "living", False, heating_enabled=False, central_off=True),
        "bath": room(MIN, "bath", False, heating_enabled=False, central_off=True),
    }
    steps = [
        step(0.0),
        step(MIN, zones=tuple(off.values())),
        step(2 * MIN, {"living": False, "bath": True}),
    ]
    _state, decisions = run(steps)
    assert decisions[1].command is not None
    assert decisions[1].command.ch_enable is False
    assert decisions[1].water_source == WaterSource(WaterBasis.NOBODY)
    # the radiators' claim did not survive "Stopped": the floor alone holds the water
    assert setpoint(decisions[2]) == FLOOR_NEED
    assert told(decisions[2]) == (WaterBasis.CALLING, ("floor",), ("bath",), ())


def test_on_off_control_tells_no_source() -> None:
    relay = replace(CONFIG, on_off=True, stale_hand_back_s=None)
    _state, decisions = run([step(0.0), step(MIN, {"living": False, "bath": False})], relay)
    assert [d.water_source for d in decisions] == [None, None]


def test_a_house_without_a_mixing_valve_tells_no_source() -> None:
    plain = ControlConfig(curve=CURVE, ramp_k_per_min=None)
    steps = [
        step(0.0, {"living": True, "bath": False}),
        step(10 * MIN, {"living": False, "bath": False}),
        step(HOLD_S + MIN, {"living": False, "bath": False}),
    ]
    _state, decisions = run(steps, plain)
    assert [d.water_source for d in decisions] == [None, None, None]
    assert setpoint(decisions[0]) == pytest.approx(CURVE_AT_5)


def test_a_house_whose_only_circuit_is_not_mixed_tells_no_source() -> None:
    """Circuits run by other automation are not mixing valves the plugin runs."""
    from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation

    other = OtherAutomation("fan", zones=frozenset({"living"}))
    config = ControlConfig(curve=CURVE, ramp_k_per_min=None, other_automation=(other,))
    _state, [decision] = run([step(0.0)], config)
    assert decision.water_source is None


# --- a room or a circuit renamed or removed while it holds the water --------------------------


def test_a_room_removed_while_it_holds_the_water_changes_no_water_and_crashes_nothing() -> None:
    gone = {"bath": False}
    steps = [
        step(0.0, {"living": True, "bath": False}),
        step(10 * MIN, {"living": False, "bath": False}),
        step(11 * MIN, gone),  # the room is no more: not in the zones
    ]
    _state, decisions = run(steps)
    assert setpoint(decisions[2]) == pytest.approx(CURVE_AT_5)  # the claim is by time, as today
    source = decisions[2].water_source
    assert isinstance(source, WaterSource)
    assert source.basis in (WaterBasis.HELD, WaterBasis.NOBODY)
    if source.basis is WaterBasis.HELD:
        assert source.groups == (MAIN_GROUP,)
        assert set(source.rooms) <= {"living"}


def test_a_room_renamed_while_it_holds_the_water_is_named_by_the_room_that_called_last() -> None:
    """``living`` becomes ``lounge`` (a new id): the old one is gone, the new one calls — it is
    the room that called last, and it is the one named when it stops."""
    config = replace(
        CONFIG,
        elsewhere_zones=frozenset({"living", "lounge"}),
        curve_zones=frozenset({"living", "lounge"}),
    )
    steps = [
        step(0.0, {"living": True, "bath": False}),
        step(MIN, {"lounge": True, "bath": False}),  # the old id gone, the new id calls
        step(10 * MIN, {"lounge": False, "bath": False}),
    ]
    _state, decisions = run(steps, config)
    assert told(decisions[1]) == (WaterBasis.CALLING, (MAIN_GROUP,), ("lounge",), ())
    assert told(decisions[2]) == (WaterBasis.HELD, (MAIN_GROUP,), ("lounge",), ())


def test_a_circuit_renamed_while_it_holds_the_water_is_not_held_under_its_old_name() -> None:
    steps = [step(0.0, {"living": False, "bath": True})]
    state, [first] = run(steps)
    assert told(first)[1] == ("floor",)
    renamed = MixingCircuit("floor2", maximum=40.0, fixed=25.0, zones=frozenset({"bath"}))
    config = replace(CONFIG, mixing=(renamed,))
    _state, [after] = run([step(MIN, {"living": False, "bath": False})], config, state)
    # state for the old name is forgotten: nobody holds the water, and "floor" is never named
    assert after.water_source == WaterSource(WaterBasis.NOBODY)


def test_the_only_mixed_circuit_removed_while_held_tells_no_source_afterwards() -> None:
    state, _ = run([step(0.0, {"living": False, "bath": True})])
    plain = replace(CONFIG, mixing=())
    _state, [decision] = run([step(MIN, {"living": False, "bath": False})], plain, state)
    assert decision.water_source is None


# --- control unchanged -------------------------------------------------------------------------


def test_the_run_of_a_day_gives_the_water_worked_out_by_hand() -> None:
    """The setpoints, reasons and commands of a run, against numbers worked out by hand: the
    source is told beside them and changes none."""
    steps = [
        step(0.0),  # both call: the higher, the curve, 35
        step(10 * MIN, {"living": False, "bath": True}),  # the radiators' hold: still 35
        step(HOLD_S - MIN, {"living": False, "bath": True}),  # 14 min: still 35
        step(HOLD_S, {"living": False, "bath": True}),  # 15 min: the floor, 30
        step(HOLD_S + MIN, {"living": True, "bath": True}),  # the radiators again: 35
    ]
    _state, decisions = run(steps)
    assert [setpoint(d) for d in decisions] == [
        pytest.approx(35.0),
        pytest.approx(35.0),
        pytest.approx(35.0),
        30.0,
        pytest.approx(35.0),
    ]
    assert [d.command.ch_enable for d in decisions if d.command] == [True] * 5
    assert [Reason.MIXING_ONLY in d.reasons for d in decisions] == [
        False,
        False,
        False,
        True,
        False,
    ]
    assert [d.mode for d in decisions] == [ControlMode.HEATING] * 5
    assert [told(d)[:2] for d in decisions] == [
        (WaterBasis.CALLING, (MAIN_GROUP,)),
        (WaterBasis.HELD, (MAIN_GROUP,)),
        (WaterBasis.HELD, (MAIN_GROUP,)),
        (WaterBasis.CALLING, ("floor",)),
        (WaterBasis.CALLING, (MAIN_GROUP,)),
    ]


def test_the_decisions_apart_from_the_source_are_those_of_the_same_run_again() -> None:
    """The same inputs from the same start give the same decisions, the source apart: reading or
    leaving the source out changes nothing of the setpoint, the reasons or the command."""
    steps = [step(t * MIN, {"living": t % 7 < 3, "bath": t % 11 < 5}) for t in range(60)]
    _s1, first = run(steps)
    _s2, second = run(steps)
    assert [replace(d, water_source=None) for d in first] == [
        replace(d, water_source=None) for d in second
    ]
    assert [d.water_source for d in first] == [d.water_source for d in second]


def test_a_mixed_circuit_that_claims_nothing_writes_what_a_house_without_one_writes() -> None:
    """The same rooms and curve with one mixed circuit that never claims (its valve closed for
    safety, the floor calling alone): the setpoint equals the plain house's, by hand 35 °C — the
    source is only told."""
    plain = ControlConfig(curve=CURVE, ramp_k_per_min=None, curve_zones=frozenset({"living"}))
    calls = {"living": False, "bath": True}
    _s, [mixed] = run([step(0.0, calls, mixing_closed=frozenset({"floor"}))])
    _s, [alone] = run([step(0.0, calls)], plain)
    assert setpoint(mixed) == pytest.approx(setpoint(alone))
    assert mixed.command is not None
    assert alone.command is not None
    assert mixed.command.ch_enable == alone.command.ch_enable
