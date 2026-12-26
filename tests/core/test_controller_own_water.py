"""W32, steps 7 to 9, at control's level (``core.controller.decide``): the boiler's water where the
user gave a circuit, or the floor rooms on a circuit they share, water of their own — circuits fed
straight from the boiler (layouts 2, 12, 13), the floor rooms of one shared circuit (1), a circuit
behind a fixed valve (4) and a circuit of other automation that answered (5). Written from the
plan (R1 to R5, R7, "Each layout") and the interface sheet, not from the code.

The rooms: ``living`` on the radiators' curve, ``bath`` the floor, ``hall`` a third circuit. The
main curve is the 5 °C → 35 °C one of the other controller tests (linear: 25 °C at 15 °C outdoors,
45 °C at −5 °C, 55 °C at −15 °C); the hard limits are the defaults (25 to 70 °C).
"""

from __future__ import annotations

import math
from collections.abc import Collection
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlInputs,
    ControlMode,
    ControlState,
    Reason,
    decide,
    water_groups,
)
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve, curve_of
from custom_components.vtherm_smart_boiler.core.demand import zone_wants_heat
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.water import (
    Mixer,
    WaterChoice,
    WaterGroup,
    direct_cap,
)
from custom_components.vtherm_smart_boiler.core.water_source import (
    MAIN_GROUP,
    WaterBasis,
    WaterSource,
)

MIN = 60.0
CURVE = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0)
MAIN_AT_5 = 35.0
FLOOR_WATER = 30.0
FLOOR_HIGHEST = 40.0
ROOMS = ("living", "bath", "hall")


def room(t: float, zone_id: str, calling: bool = True, **kw) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    return ZoneState(zone_id, reported_at=t, valve_open=0.6 if calling else 0.0, **kw)


def step(t: float, calls: Collection[str] = ("living", "bath"), **kw) -> ControlInputs:
    """One step: the rooms in ``calls`` call, the others are known and idle."""
    kw.setdefault("enabled", True)
    kw.setdefault("flame", False)
    kw.setdefault("dhw", False)
    kw.setdefault("outdoor_sensor", 5.0)
    kw.setdefault("starts", ())
    kw.setdefault("zones", tuple(room(t, zone, zone in calls) for zone in ROOMS))
    kw.setdefault("vt_heat", any(z.is_known(t, None) and zone_wants_heat(z) for z in kw["zones"]))
    return ControlInputs(now=t, **kw)


def run(steps, config: ControlConfig, state: ControlState | None = None):
    state = state or ControlState()
    decisions = []
    for inputs in steps:
        state, decision = decide(state, inputs, config)
        decisions.append(decision)
    return state, decisions


def setpoint(decision) -> float | None:
    return None if decision.command is None else decision.command.setpoint


def heating(decision) -> bool | None:
    return None if decision.command is None else decision.command.ch_enable


def minutes(count: int, **kw) -> list[ControlInputs]:
    """One step a minute, from minute 0, the same rooms calling throughout."""
    return [step(i * MIN, **kw) for i in range(count)]


def by_minute(count: int, **calls: Collection[int]) -> list[ControlInputs]:
    """One step a minute: each room named calls in the minutes given (``living=range(5)``)."""
    steps = []
    for minute in range(count):
        t = minute * MIN
        zones = tuple(room(t, zone, minute in calls.get(zone, ())) for zone in ROOMS)
        steps.append(step(t, zones=zones))
    return steps


# --- the groups the settings make ---------------------------------------------------------------


def straight_floor(**kw) -> WaterGroup:
    """A circuit fed straight from the boiler with water of its own: no mixer, so no excess; its
    highest water is its ``max_flow``."""
    base = {
        "group_id": "floor",
        "zones": frozenset({"bath"}),
        "choice": WaterChoice.FIXED,
        "fixed": FLOOR_WATER,
        "highest": FLOOR_HIGHEST,
    }
    return WaterGroup(**(base | kw))


def config(*groups: WaterGroup, **kw) -> ControlConfig:
    """The radiators' curve for ``living`` and rooms on no circuit, the groups beside it; the
    boiler's cap is the lowest highest water of the unmixed ones, as the settings give it."""
    unmixed = [g.highest for g in groups if g.mixer is Mixer.NONE and g.highest is not None]
    base = {
        "curve": CURVE,
        "ramp_k_per_min": None,
        "own_water": groups,
        "elsewhere_zones": frozenset({"living"}),
        "curve_zones": frozenset({"living"}),
        "circuit_max": min(unmixed, default=None),
    }
    return ControlConfig(**(base | kw))


FLOOR_CONFIG = config(straight_floor())
OWN_CURVE = curve_of(0.4, 0.0)


# --- layouts 2, 12 and 13: a floor and radiators fed straight from the boiler --------------------


@pytest.mark.parametrize("layout", [2, 12, 13])
def test_only_the_floor_heating_the_boiler_gives_its_own_water_without_an_excess(
    layout: int,
) -> None:
    """The layouts differ in the hydraulics only; the plugin sees the same two circuits."""
    _state, [decision] = run([step(0.0, calls={"bath"})], FLOOR_CONFIG)
    assert decision.mode is ControlMode.HEATING
    assert decision.command is not None
    assert decision.command.ch_enable is True
    assert setpoint(decision) == FLOOR_WATER  # not the radiators' 35, and no 5 K on top
    assert Reason.MIXING_ONLY in decision.reasons
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("floor",), ("bath",))
    assert decision.mixing == ()  # the plugin drives no valve or pump of a circuit fed straight


@pytest.mark.parametrize("layout", [2, 12, 13])
def test_only_the_radiators_heating_the_boiler_gives_the_main_curve(layout: int) -> None:
    _state, [decision] = run([step(0.0, calls={"living"})], FLOOR_CONFIG)
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert Reason.MIXING_ONLY not in decision.reasons
    assert decision.water_source == WaterSource(WaterBasis.CALLING, (MAIN_GROUP,), ("living",))


def test_both_heating_the_higher_water_wins_whichever_it_is() -> None:
    _state, [decision] = run([step(0.0)], FLOOR_CONFIG)  # 5 °C: the curve's 35 is higher
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert decision.water_source == WaterSource(WaterBasis.CALLING, (MAIN_GROUP,), ("living",))
    _state, [mild] = run([step(0.0, outdoor_sensor=15.0)], FLOOR_CONFIG)  # the curve gives 25
    assert setpoint(mild) == FLOOR_WATER
    assert mild.water_source == WaterSource(WaterBasis.CALLING, ("floor",), ("bath",))


def test_nobody_heating_the_water_waits_at_the_main_curve() -> None:
    _state, [decision] = run([step(0.0, calls=())], FLOOR_CONFIG)
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)  # R3.4, not the floor's water
    assert heating(decision) is False
    assert decision.water_source == WaterSource(WaterBasis.NOBODY)


def test_the_floor_s_hold_after_its_call_keeps_its_water_for_15_minutes_then_the_curve_waits() -> (
    None
):
    steps = [step(i * MIN, calls={"bath"} if i == 0 else ()) for i in range(20)]
    steps = [replace(s, vt_heat=True) for s in steps]
    _state, decisions = run(steps, FLOOR_CONFIG)
    assert [setpoint(d) for d in decisions[:15]] == [FLOOR_WATER] * 15
    assert decisions[1].water_source == WaterSource(WaterBasis.HELD, ("floor",), ("bath",))
    assert setpoint(decisions[15]) == pytest.approx(MAIN_AT_5)  # decided at once
    assert decisions[15].water_source == WaterSource(WaterBasis.NOBODY)


def test_the_radiators_stop_the_floor_takes_the_water_after_their_hold() -> None:
    _state, decisions = run(by_minute(25, living=range(5), bath=range(25)), FLOOR_CONFIG)
    assert [setpoint(d) for d in decisions[:5]] == pytest.approx([MAIN_AT_5] * 5)
    assert decisions[10].water_source == WaterSource(WaterBasis.HELD, (MAIN_GROUP,), ("living",))
    assert setpoint(decisions[18]) == pytest.approx(MAIN_AT_5)  # the radiators' hold still runs
    assert setpoint(decisions[19]) == FLOOR_WATER  # 4 + 15 minutes: over at once, no 1 K a minute
    assert decisions[19].water_source == WaterSource(WaterBasis.CALLING, ("floor",), ("bath",))


def test_the_hold_is_15_minutes_or_one_cycle_of_the_slowest_room_where_that_is_longer() -> None:
    """The radiators' room has a cycle of 40 minutes: their hold is that long; the floor's call
    takes the water only after it."""
    steps = []
    for minute in range(45):
        t = minute * MIN
        zones = tuple(
            room(t, zone, calls, cycle_s=40 * MIN if zone == "living" else None)
            for zone, calls in (("living", minute == 0), ("bath", True), ("hall", False))
        )
        steps.append(step(t, zones=zones))
    _state, decisions = run(steps, FLOOR_CONFIG)
    assert setpoint(decisions[0]) == pytest.approx(MAIN_AT_5)
    assert setpoint(decisions[15]) == pytest.approx(MAIN_AT_5)  # past the 15 minutes, still held
    assert setpoint(decisions[39]) == pytest.approx(MAIN_AT_5)  # one cycle is 40 minutes
    assert setpoint(decisions[40]) == FLOOR_WATER  # at exactly its length the hold is over


def pair(t: float, living: bool, bath: bool) -> tuple[ZoneState, ...]:
    """Only the two rooms: nothing is on no circuit."""
    return (room(t, "living", living), room(t, "bath", bath))


def test_two_circuits_with_water_of_their_own_wait_at_the_highest_of_their_own_waters() -> None:
    """R3.4: no group takes the main curve (no room is on no circuit), so the water waits at the
    highest of the circuits' own waters, with no excess before an unmixed circuit."""
    radiators = straight_floor(
        group_id="radiators", zones=frozenset({"living"}), fixed=38.0, highest=45.0
    )
    both = config(radiators, straight_floor(), elsewhere_zones=frozenset(), curve_zones=frozenset())
    _state, [quiet] = run([step(0.0, zones=pair(0.0, False, False))], both)
    assert setpoint(quiet) == 38.0
    assert heating(quiet) is False
    assert quiet.water_source == WaterSource(WaterBasis.NOBODY)
    _state, [floor_only] = run([step(0.0, zones=pair(0.0, False, True))], both)
    assert setpoint(floor_only) == FLOOR_WATER
    _state, [together] = run([step(0.0, zones=pair(0.0, True, True))], both)
    assert setpoint(together) == 38.0
    assert together.water_source == WaterSource(WaterBasis.CALLING, ("radiators",), ("living",))
    assert direct_cap(both.own_water) == FLOOR_HIGHEST  # the floor's, not the radiators' 45


# --- the floor's highest water: never exceeded, whoever calls -----------------------------------


@pytest.mark.parametrize("calls", [("living",), ("bath",), ("living", "bath")])
def test_an_unmixed_floor_never_gets_more_than_its_highest_water_whoever_calls(
    calls: tuple[str, ...],
) -> None:
    """In frost the curve gives 55 °C; the floor's highest water caps the boiler at 40."""
    for outdoor in (5.0, -5.0, -15.0, -25.0):
        _state, [decision] = run([step(0.0, calls=calls, outdoor_sensor=outdoor)], FLOOR_CONFIG)
        assert setpoint(decision) <= FLOOR_HIGHEST, (calls, outdoor)
    _state, [frost] = run([step(0.0, calls=calls, outdoor_sensor=-15.0)], FLOOR_CONFIG)
    if "living" in calls:
        assert setpoint(frost) == FLOOR_HIGHEST
        assert Reason.LIMIT_CIRCUIT_MAX in frost.reasons


def test_the_cap_holds_in_core_even_where_the_settings_gave_none() -> None:
    """R4.1 asked of the groups themselves: the lowest highest water of an unmixed group caps."""
    bare = replace(FLOOR_CONFIG, circuit_max=None)
    _state, [decision] = run([step(0.0, calls={"living"}, outdoor_sensor=-15.0)], bare)
    assert setpoint(decision) == FLOOR_HIGHEST


def test_the_floor_s_own_water_is_never_above_its_highest_water_either() -> None:
    hot = config(straight_floor(fixed=45.0))
    _state, [decision] = run([step(0.0, calls={"bath"})], hot)
    assert setpoint(decision) == FLOOR_HIGHEST


def test_the_ramp_never_takes_the_water_above_the_floor_s_highest() -> None:
    """The radiators call in frost from minute 10 while the floor heats: the water goes at once
    to 2 K under the floor's highest water (W55: the target is already capped), then by the ramp,
    meets that highest water and stays there."""
    ramped = replace(FLOOR_CONFIG, ramp_k_per_min=1.0)
    steps = [
        replace(s, outdoor_sensor=-15.0)
        for s in by_minute(40, bath=range(40), living=range(10, 40))
    ]
    _state, decisions = run(steps, ramped)
    assert all(setpoint(d) <= FLOOR_HIGHEST for d in decisions)
    assert setpoint(decisions[-1]) == FLOOR_HIGHEST
    assert [setpoint(d) for d in decisions[9:13]] == [FLOOR_WATER, 38.0, 39.0, FLOOR_HIGHEST]
    assert Reason.RAMP in decisions[10].reasons  # the ramp shows for the last 2 K
    assert Reason.RAMP in decisions[11].reasons
    assert Reason.RAMP not in decisions[12].reasons  # then the water is there


def test_the_first_water_after_a_pause_is_capped_too() -> None:
    """The house paused (no hold left); the radiators call in frost: the water starts at once at
    their target, which the floor's highest water cuts to 40 °C."""
    ramped = replace(FLOOR_CONFIG, ramp_k_per_min=1.0)
    steps = [
        replace(s, outdoor_sensor=-15.0) for s in by_minute(30, bath=range(3), living={28, 29})
    ]
    _state, decisions = run(steps, ramped)
    assert setpoint(decisions[27]) is not None
    assert setpoint(decisions[28]) == FLOOR_HIGHEST
    assert Reason.RAMP not in decisions[28].reasons
    assert all(setpoint(d) <= FLOOR_HIGHEST for d in decisions)


# --- layout 1: the floor rooms on a circuit they share with the radiators ------------------------


def test_floor_rooms_with_water_of_their_own_get_it_alone_and_the_main_curve_when_both_heat() -> (
    None
):
    shared = config(straight_floor(group_id="main:floor"))
    _state, [alone] = run([step(0.0, calls={"bath"})], shared)
    assert setpoint(alone) == FLOOR_WATER
    assert alone.water_source == WaterSource(WaterBasis.CALLING, ("main:floor",), ("bath",))
    _state, [both] = run([step(0.0)], shared)
    assert setpoint(both) == pytest.approx(MAIN_AT_5)
    assert both.water_source is not None
    assert both.water_source.groups == (MAIN_GROUP,)
    _state, [frost] = run([step(0.0, outdoor_sensor=-15.0)], shared)
    assert setpoint(frost) == FLOOR_HIGHEST  # the circuit is one: the floor's limit caps all


def test_floor_rooms_on_an_own_curve_follow_it_in_the_house_s_one_outdoor_temperature() -> None:
    own = config(
        straight_floor(group_id="main:floor", choice=WaterChoice.CURVE, curve=OWN_CURVE, fixed=None)
    )
    expected = OWN_CURVE.flow(5.0)
    assert expected != pytest.approx(MAIN_AT_5)
    assert expected != pytest.approx(FLOOR_WATER)
    _state, [decision] = run([step(0.0, calls={"bath"})], own)
    assert setpoint(decision) == pytest.approx(min(expected, FLOOR_HIGHEST))
    _state, [colder] = run([step(0.0, calls={"bath"}, outdoor_sensor=-5.0)], own)
    assert setpoint(colder) == pytest.approx(min(OWN_CURVE.flow(-5.0), FLOOR_HIGHEST))
    assert setpoint(colder) > setpoint(decision)


# --- layout 4: a floor behind a fixed thermostatic valve ----------------------------------------


def valve(**kw) -> WaterGroup:
    base = {
        "group_id": "valve",
        "zones": frozenset({"bath"}),
        "choice": WaterChoice.FIXED,
        "fixed": 30.0,
        "mixer": Mixer.FIXED_VALVE,
        "excess": 10.0,
        "highest": 35.0,  # the valve's setting
    }
    return WaterGroup(**(base | kw))


def test_a_floor_behind_a_fixed_valve_gets_its_water_plus_the_excess_alone() -> None:
    _state, [decision] = run([step(0.0, calls={"bath"})], config(valve(), circuit_max=None))
    assert setpoint(decision) == 40.0  # 30 + 10
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("valve",), ("bath",))


@pytest.mark.parametrize("excess", [0.0, 5.0, 10.0, 20.0])
def test_the_valve_s_excess_is_the_circuit_s_own(excess: float) -> None:
    _state, [decision] = run(
        [step(0.0, calls={"bath"})], config(valve(excess=excess), circuit_max=None)
    )
    assert setpoint(decision) == 30.0 + excess


def test_an_own_curve_before_a_fixed_valve_stops_at_the_valve_s_setting_plus_the_excess() -> None:
    hot = curve_of(2.0, 0.0)
    assert hot.flow(-10.0) > 35.0
    only = config(valve(choice=WaterChoice.CURVE, curve=hot, fixed=None), circuit_max=None)
    _state, [decision] = run([step(0.0, calls={"bath"}, outdoor_sensor=-10.0)], only)
    assert setpoint(decision) == 35.0 + 10.0  # never more than the valve's setting, then the excess


def test_both_heating_before_a_fixed_valve_the_higher_wins() -> None:
    both = config(valve(), circuit_max=None)
    _state, [mild] = run([step(0.0)], both)  # the curve's 35 against the valve's 40
    assert setpoint(mild) == 40.0
    _state, [frost] = run([step(0.0, outdoor_sensor=-5.0)], both)  # 45
    assert setpoint(frost) == pytest.approx(45.0)
    assert frost.water_source is not None
    assert frost.water_source.groups == (MAIN_GROUP,)


def test_a_fixed_valve_does_not_cap_the_boiler_by_itself() -> None:
    """The valve cools what reaches the floor; the boiler may go above its setting."""
    _state, [decision] = run([step(0.0, outdoor_sensor=-15.0)], config(valve(), circuit_max=None))
    assert setpoint(decision) == pytest.approx(55.0)


def test_nobody_heating_before_a_fixed_valve_the_water_waits_at_the_main_curve() -> None:
    _state, [decision] = run([step(0.0, calls=())], config(valve(), circuit_max=None))
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)


# --- layout 5: a circuit of other automation that answered --------------------------------------

FAN = OtherAutomation("fan", frozenset({"hall"}), requests=True, grouped=True)


def fan_group(**kw) -> WaterGroup:
    base = {
        "group_id": "fan",
        "zones": frozenset({"hall"}),
        "choice": WaterChoice.FIXED,
        "fixed": 28.0,
        "mixer": Mixer.MOTOR,
        "excess": 5.0,
        "highest": 60.0,  # its max_flow
    }
    return WaterGroup(**(base | kw))


def fan_config(*groups: WaterGroup, fan: OtherAutomation = FAN, **kw) -> ControlConfig:
    return config(*(groups or (fan_group(),)), other_automation=(fan,), **kw)


def ask(**kw) -> dict:
    kw.setdefault("circuit_requests", {"fan": True})
    return kw


def test_a_circuit_that_asks_alone_gets_its_own_water_also_cooler_than_the_main_curve() -> None:
    _state, [decision] = run([step(0.0, calls=(), **ask())], fan_config())
    assert decision.mode is ControlMode.HEATING
    assert heating(decision) is True  # whether the boiler heats is decided as ever
    assert Reason.CIRCUIT_ASKS in decision.reasons
    assert setpoint(decision) == 33.0  # 28 + its 5 K excess, under the curve's 35
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("fan",))


def test_a_circuit_that_does_not_ask_holds_no_water_and_does_not_start_the_boiler() -> None:
    quiet = step(0.0, calls=(), circuit_requests={"fan": False})
    _state, [decision] = run([quiet], fan_config())
    assert heating(decision) is False
    assert decision.water_source == WaterSource(WaterBasis.NOBODY)
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)


def test_the_circuit_s_request_unreadable_it_does_not_ask() -> None:
    unreadable = step(0.0, calls=(), circuit_requests={"fan": None})
    _state, [decision] = run([unreadable], fan_config())
    assert heating(decision) is False
    assert Reason.CIRCUIT_ASKS not in decision.reasons
    assert decision.water_source == WaterSource(WaterBasis.NOBODY)


def test_a_circuit_asking_with_the_radiators_the_higher_water_wins() -> None:
    _state, [decision] = run([step(0.0, calls={"living"}, **ask())], fan_config())
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)  # 33 against 35
    assert decision.water_source == WaterSource(WaterBasis.CALLING, (MAIN_GROUP,), ("living",))


def test_the_circuit_s_request_going_off_its_hold_runs_15_minutes() -> None:
    steps = [step(i * MIN, calls=(), vt_heat=True, **ask(circuit_requests={"fan": i < 3}))
             for i in range(25)]  # fmt: skip
    _state, decisions = run(steps, fan_config())
    assert [setpoint(d) for d in decisions[:17]] == [33.0] * 17  # asked up to minute 2, +15
    assert decisions[10].water_source == WaterSource(WaterBasis.HELD, ("fan",))
    assert setpoint(decisions[17]) == pytest.approx(MAIN_AT_5)


@pytest.mark.parametrize(
    ("need", "expected"),
    [
        (31.0, 33.0),  # below its water with the excess: that stands
        (33.0, 33.0),
        (40.0, 40.0),  # above: exact, nothing added
        (47.5, 47.5),
    ],
)
def test_a_need_read_from_an_entity_is_exact_where_it_is_higher(
    need: float, expected: float
) -> None:
    ask_with = ask(circuit_needs={"fan": need})
    _state, [decision] = run([step(0.0, calls=(), **ask_with)], fan_config())
    assert setpoint(decision) == expected


@pytest.mark.parametrize("need", [None, math.nan, math.inf, -math.inf])
def test_a_need_that_cannot_be_read_counts_for_nothing(need: float | None) -> None:
    unreadable = ask(circuit_needs={"fan": need})
    _state, [decision] = run([step(0.0, calls=(), **unreadable)], fan_config())
    assert setpoint(decision) == 33.0
    assert decision.command is not None
    assert math.isfinite(decision.command.setpoint or 0.0)


def test_the_need_entered_no_longer_counts_once_the_circuit_answered() -> None:
    entered = OtherAutomation("fan", frozenset({"hall"}), True, needed=50.0, grouped=True)
    _state, [decision] = run([step(0.0, calls=(), **ask())], fan_config(fan=entered))
    assert setpoint(decision) == 33.0  # not the 50 left standing
    unanswered = replace(entered, grouped=False)
    plain = config(other_automation=(unanswered,), own_water=())
    _state, [before] = run([step(0.0, calls=(), **ask())], plain)
    assert setpoint(before) == 50.0  # wholly as today until it answers


def test_a_need_above_every_limit_is_cut_to_the_lowest_cap() -> None:
    huge = ask(circuit_needs={"fan": 95.0})
    _state, [decision] = run([step(0.0, calls=(), **huge)], fan_config())
    assert (
        setpoint(decision) == 70.0
    )  # behind a mixer max_flow caps the mixed water, not the boiler
    assert Reason.LIMIT_HARD_MAX in decision.reasons
    _state, [capped] = run([step(0.0, calls=(), **huge)], fan_config(boiler_max=45.0))
    assert setpoint(capped) == 45.0
    assert Reason.LIMIT_BOILER_MAX in capped.reasons
    unmixed = fan_group(mixer=Mixer.NONE, highest=42.0)
    _state, [floor] = run([step(0.0, calls=(), **huge)], fan_config(unmixed))
    assert setpoint(floor) == 42.0  # no mixer: its max_flow caps the boiler, whoever asks


def test_a_circuit_of_other_automation_without_a_mixer_caps_the_boiler_for_everyone() -> None:
    floor = fan_group(mixer=Mixer.NONE, highest=42.0, fixed=36.0)
    _state, [radiators] = run(
        [step(0.0, calls={"living"}, outdoor_sensor=-15.0, circuit_requests={"fan": False})],
        fan_config(floor),
    )
    assert setpoint(radiators) == 42.0  # the curve's 55 against the floor's highest water
    _state, [alone] = run([step(0.0, calls=(), **ask())], fan_config(floor))
    assert setpoint(alone) == 36.0  # no mixer: no excess


def test_a_circuit_that_chose_the_main_curve_takes_it_without_an_excess() -> None:
    main = fan_group(choice=WaterChoice.MAIN, fixed=None, mixer=Mixer.MOTOR, excess=9.0)
    _state, [decision] = run([step(0.0, calls=(), **ask())], fan_config(main))
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)  # nothing added to the main curve
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("fan",))


def test_a_main_curve_circuit_still_lets_its_need_read_from_the_entity_raise_the_water() -> None:
    main = fan_group(choice=WaterChoice.MAIN, fixed=None, mixer=Mixer.NONE, highest=None)
    need = ask(circuit_needs={"fan": 44.0})
    _state, [decision] = run([step(0.0, calls=(), **need)], fan_config(main))
    assert setpoint(decision) == 44.0
    low = ask(circuit_needs={"fan": 20.0})
    _state, [lower] = run([step(0.0, calls=(), **low)], fan_config(main))
    assert setpoint(lower) == pytest.approx(MAIN_AT_5)


def test_a_circuit_not_yet_answered_keeps_the_old_rule_beside_other_groups() -> None:
    """``grouped`` False: its need entered is the floor of the water, as before the question,
    while a floor group elsewhere has its own water."""
    old = OtherAutomation("fan", frozenset({"hall"}), True, needed=38.0)
    mixed = config(straight_floor(), other_automation=(old,))
    _state, [decision] = run([step(0.0, calls={"bath"}, **ask())], mixed)
    assert setpoint(decision) == 38.0  # above the floor's 30 and the curve's 35, exact
    assert Reason.LIMIT_CIRCUIT_NEED in decision.reasons
    over = config(straight_floor(), other_automation=(replace(old, needed=48.0),))
    _state, [capped] = run([step(0.0, calls={"bath"}, **ask())], over)
    assert setpoint(capped) == FLOOR_HIGHEST  # the floor's highest water caps every need


# --- "Stopped", the outdoor cut-off, a fault, control off ---------------------------------------


def stopped(t: float) -> tuple[ZoneState, ...]:
    return tuple(room(t, zone, True, heating_enabled=False, central_off=True) for zone in ROOMS)


def test_at_stopped_a_circuit_that_asks_keeps_its_water_and_the_boiler_heats_for_it() -> None:
    _state, [decision] = run([step(0.0, zones=stopped(0.0), **ask())], fan_config())
    assert heating(decision) is True
    assert Reason.CIRCUIT_ASKS in decision.reasons
    assert setpoint(decision) == 33.0
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("fan",))


def test_at_stopped_the_rooms_hold_nothing_and_nothing_starts_the_boiler() -> None:
    steps = [step(0.0, calls={"living", "bath"}), step(MIN, zones=stopped(MIN))]
    _state, decisions = run(steps, FLOOR_CONFIG)
    assert heating(decisions[1]) is False
    assert decisions[1].water_source == WaterSource(WaterBasis.NOBODY)
    after = run([step(2 * MIN, calls={"bath"}, outdoor_sensor=15.0)], FLOOR_CONFIG, _state)[1][0]
    assert setpoint(after) == FLOOR_WATER  # the radiators' call did not outlive "Stopped"


def test_at_the_outdoor_cutoff_a_circuit_that_asks_keeps_its_water() -> None:
    cut = fan_config(outdoor_cutoff=CutoffConfig(on=True, threshold=20.0, band=1.0))
    warm = step(0.0, calls=("living",), outdoor_sensor=25.0, **ask())
    _state, [decision] = run([warm], cut)
    assert heating(decision) is True  # the circuit's own request goes through the cut-off
    assert setpoint(decision) == 33.0
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("fan",))


def test_at_the_outdoor_cutoff_without_a_request_the_boiler_stays_off() -> None:
    cut = replace(FLOOR_CONFIG, outdoor_cutoff=CutoffConfig(on=True, threshold=20.0, band=1.0))
    warm = step(0.0, calls={"bath"}, outdoor_sensor=25.0)
    _state, [decision] = run([warm], cut)
    assert heating(decision) is False
    assert decision.water_source == WaterSource(WaterBasis.NOBODY)


def test_a_fault_ends_every_claim_also_the_asking_circuit_s() -> None:
    steps = [
        step(0.0, **ask()),
        step(MIN, boiler_fault=True, **ask()),
        step(2 * MIN, calls=(), circuit_requests={"fan": False}, vt_heat=True),
    ]
    _state, decisions = run(steps, fan_config())
    assert decisions[1].mode is ControlMode.BOILER_FAULT
    assert heating(decisions[1]) is False
    assert decisions[1].water_source == WaterSource(WaterBasis.NOBODY)
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)  # nothing held over it


def test_control_off_and_a_hand_back_end_every_claim() -> None:
    steps = [
        step(0.0, **ask()),
        step(MIN, enabled=False, **ask()),
        step(2 * MIN, calls=(), circuit_requests={"fan": False}, vt_heat=True),
        step(3 * MIN, **ask()),
        step(4 * MIN, blockers=("no_flame_signal",), **ask()),
        step(5 * MIN, calls=(), circuit_requests={"fan": False}, vt_heat=True),
    ]
    _state, decisions = run(steps, fan_config())
    assert decisions[2].water_source == WaterSource(WaterBasis.NOBODY)
    assert decisions[4].mode is ControlMode.NOT_ALLOWED
    assert decisions[5].water_source == WaterSource(WaterBasis.NOBODY)


# --- the start after a pause (R5.3) with own water ----------------------------------------------


def test_after_a_pause_the_floor_alone_starts_at_its_own_water_without_the_ramp() -> None:
    ramped = replace(FLOOR_CONFIG, ramp_k_per_min=1.0)
    _state, decisions = run(by_minute(30, living=range(5), bath=range(25, 30)), ramped)
    assert decisions[24].water_source == WaterSource(WaterBasis.NOBODY)
    assert setpoint(decisions[24]) == pytest.approx(MAIN_AT_5)
    assert [setpoint(d) for d in decisions[25:]] == [FLOOR_WATER] * 5
    assert Reason.RAMP not in decisions[25].reasons


def test_without_a_pause_the_ramp_holds_as_before() -> None:
    ramped = replace(FLOOR_CONFIG, ramp_k_per_min=1.0)
    _state, decisions = run(by_minute(26, living=range(5), bath=range(10, 26)), ramped)
    assert [setpoint(d) for d in decisions[19:25]] == pytest.approx([34, 33, 32, 31, 30, 30])
    assert Reason.RAMP in decisions[19].reasons


def test_the_asking_circuit_s_first_water_after_a_pause_starts_at_once() -> None:
    ramped = replace(fan_config(), ramp_k_per_min=1.0)
    steps = [step(i * MIN, calls=(), vt_heat=False, circuit_requests={"fan": i >= 25})
             for i in range(28)]  # fmt: skip
    _state, decisions = run(steps, ramped)
    assert setpoint(decisions[25]) == 33.0
    assert Reason.RAMP not in decisions[25].reasons


# --- rooms: on two circuits, on none, not known; a circuit removed -------------------------------


def test_a_room_on_two_circuits_calls_for_both() -> None:
    cool = straight_floor(group_id="cool", zones=frozenset({"bath"}), fixed=28.0)
    warm = straight_floor(group_id="warm", zones=frozenset({"bath", "hall"}), fixed=34.0)
    _state, [decision] = run([step(0.0, calls={"bath"})], config(cool, warm))
    assert setpoint(decision) == 34.0
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("warm",), ("bath",))
    state, _ = run([step(0.0, calls={"bath"})], config(cool, warm))
    assert set(state.water.called_at) >= {"cool", "warm"}  # a call of the room is both groups'


def test_a_room_on_no_circuit_calls_for_the_main_curve() -> None:
    attic = tuple(room(0.0, zone, zone == "attic") for zone in (*ROOMS, "attic"))
    _state, [decision] = run([step(0.0, zones=attic)], FLOOR_CONFIG)
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert decision.water_source == WaterSource(WaterBasis.CALLING, (MAIN_GROUP,), ("attic",))


def test_a_floor_room_not_known_holds_nothing_and_a_known_one_still_does() -> None:
    lost = (
        room(MIN, "living", False),
        room(MIN, "bath", False, heating_enabled=None),
        room(MIN, "hall", False),
    )
    steps = [step(0.0, calls={"bath"}), step(MIN, zones=lost)]
    _state, decisions = run(steps, FLOOR_CONFIG)
    assert setpoint(decisions[0]) == FLOOR_WATER
    assert decisions[1].water_source is not None
    assert decisions[1].water_source.unknown_rooms == ("bath",)


def test_the_groups_are_the_main_curve_s_then_each_circuit_with_water_of_its_own() -> None:
    one = config(straight_floor(), fan_group())
    main, floor, fan = water_groups(one)
    assert (main.group_id, main.choice, main.rest) == (MAIN_GROUP, WaterChoice.MAIN, True)
    assert main.zones == frozenset({"living"})
    assert (floor.group_id, floor.mixer, floor.highest) == ("floor", Mixer.NONE, FLOOR_HIGHEST)
    assert (fan.group_id, fan.mixer, fan.excess) == ("fan", Mixer.MOTOR, 5.0)


def test_floor_rooms_left_on_the_main_curve_beside_the_only_own_water_are_its_group() -> None:
    """A house whose only circuit has water of its own — every room its — has no main curve's
    group, but for the floor rooms the user left on the main curve: those alone are it."""
    only = straight_floor(group_id="only", zones=frozenset({"living"}), rest=True)
    plain = config(only, elsewhere_zones=frozenset())
    assert [g.group_id for g in water_groups(plain)] == ["only"]
    left = config(only, elsewhere_zones=frozenset({"bath"}), curve_zones=frozenset({"bath"}))
    main, own = water_groups(left)
    assert (main.group_id, main.zones, main.rest, main.choice) == (
        MAIN_GROUP,
        frozenset({"bath"}),
        False,
        WaterChoice.MAIN,
    )
    assert own.group_id == "only"
    _state, [floor_calls] = run([step(0.0, calls={"bath"})], left)
    assert setpoint(floor_calls) == pytest.approx(MAIN_AT_5)  # the curve's, not the circuit's own
    assert floor_calls.water_source == WaterSource(WaterBasis.CALLING, (MAIN_GROUP,), ("bath",))
    _state, [others_call] = run([step(0.0, calls={"living"})], left)
    assert setpoint(others_call) == FLOOR_WATER


def test_a_circuit_named_main_is_never_taken_for_the_main_curve_s_group() -> None:
    from custom_components.vtherm_smart_boiler.core.controller import circuit_group

    assert circuit_group("main") != MAIN_GROUP
    assert circuit_group("floor") == "floor"


def test_a_circuit_removed_meanwhile_is_forgotten_with_its_claim() -> None:
    state, _ = run([step(0.0, calls={"bath"})], FLOOR_CONFIG)
    assert "floor" in state.water.called_at
    state, [after] = run([step(MIN, calls=())], fan_config(), state)
    assert "floor" not in state.water.called_at
    assert after.water_source == WaterSource(WaterBasis.NOBODY)


# --- a tie, three groups ------------------------------------------------------------------------


def test_three_groups_the_highest_water_wins() -> None:
    tub = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=37.0)
    three = config(straight_floor(), tub)
    _state, [decision] = run([step(0.0, calls={"bath", "hall"})], three)
    assert setpoint(decision) == 37.0
    assert decision.water_source == WaterSource(WaterBasis.CALLING, ("tub",), ("hall",))
    _state, [all_three] = run([step(0.0, calls=ROOMS)], three)
    assert setpoint(all_three) == 37.0  # 35 on the curve, 30 on the floor: the tub's 37
    assert all_three.water_source is not None
    assert all_three.water_source.groups == ("tub",)


def test_a_tie_names_both_groups() -> None:
    tie = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=MAIN_AT_5)
    _state, [decision] = run([step(0.0, calls={"living", "hall"})], config(tie))
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert decision.water_source is not None
    assert set(decision.water_source.groups) == {MAIN_GROUP, "tub"}


# --- the boiler's start is never changed by any of this ----------------------------------------


@pytest.mark.parametrize("vt_heat", [True, False, None])
@pytest.mark.parametrize("calls", [(), ("living",), ("bath",), ("living", "bath", "hall")])
@pytest.mark.parametrize("asking", [None, True, False])
@pytest.mark.parametrize("state_of_rooms", ["working", "stopped"])
def test_whether_the_boiler_heats_is_the_same_with_and_without_water_of_their_own(
    vt_heat: bool | None, calls: tuple[str, ...], asking: bool | None, state_of_rooms: str
) -> None:
    """The owner, 2026-12-24: the way the boiler is started does not change. Compared with the
    same house on the main curve alone, over a few steps."""
    own = fan_config(straight_floor(), fan_group())
    plain = config(other_automation=(replace(FAN, grouped=False),), own_water=(), circuit_max=None)
    requests = {} if asking is None else {"fan": asking}

    def steps() -> list[ControlInputs]:
        out = []
        for i in range(20):
            t = i * MIN
            zones = (
                stopped(t)
                if state_of_rooms == "stopped"
                else tuple(room(t, z, z in calls and i < 4) for z in ROOMS)
            )
            out.append(step(t, zones=zones, vt_heat=vt_heat, circuit_requests=requests))
        return out

    _state, with_own = run(steps(), own)
    _state, without = run(steps(), plain)
    assert [heating(d) for d in with_own] == [heating(d) for d in without]
    assert [d.mode for d in with_own] == [d.mode for d in without]


# --- value for value as before where nobody has water of their own ------------------------------


def test_without_a_group_beyond_the_main_curve_nothing_is_claimed_or_told() -> None:
    plain = config()
    state, [decision] = run([step(0.0, calls={"bath"})], plain)
    assert decision.water_source is None
    assert state.water.called_at == {}
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)


def test_a_group_with_a_value_that_is_no_number_is_never_built() -> None:
    """The settings give the controller a group or none, never half of one."""
    with pytest.raises(ValueError, match="number"):
        WaterGroup("floor", frozenset({"bath"}), WaterChoice.FIXED, math.nan, None, Mixer.NONE)
    with pytest.raises(ValueError, match="curve"):
        WaterGroup("floor", frozenset({"bath"}), WaterChoice.CURVE)
    with pytest.raises(ValueError, match="excess"):
        WaterGroup("valve", frozenset({"bath"}), mixer=Mixer.FIXED_VALVE, excess=25.0)
    with pytest.raises(ValueError, match="highest"):
        WaterGroup("floor", frozenset({"bath"}), highest=math.nan)
