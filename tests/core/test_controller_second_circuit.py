"""W32, step 10 (R6.3), at control's level (``core.controller.decide``): the house with a circuit
the boiler mixes itself — the radiators on circuit 1, the floor on circuit 2. Over ESPHome circuit
2's water is a value of its own; on EMS-ESP the boiler is asked for the higher of circuit 1's water
and circuit 2's with the excess. Whether the boiler heats is VT's call, as ever; the rooms choose
only which circuit is enabled. Written from the plan, not from the code.

The rooms and the curve are ``test_controller_own_water``'s: ``living`` on the radiators (35 °C at
5 °C outdoors, 55 °C at −15 °C), ``bath`` on the floor.
"""

from __future__ import annotations

import math
from collections.abc import Collection
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import ControlConfig, ControlState
from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.water import (
    Mixer,
    WaterChoice,
    WaterGroup,
    direct_cap,
    group_water,
    module_water,
)

from .test_controller_own_water import (
    FLOOR_HIGHEST,
    FLOOR_WATER,
    MAIN_AT_5,
    MIN,
    by_minute,
    config,
    heating,
    minutes,
    room,
    run,
    setpoint,
    step,
)

EXCESS = 5.0
OUTDOORS = (-25.0, -15.0, -5.0, 5.0, 12.0, 15.0)


def second(own_setpoint: bool, **kw) -> WaterGroup:
    base = {
        "group_id": "floor",
        "zones": frozenset({"bath"}),
        "choice": WaterChoice.FIXED,
        "fixed": FLOOR_WATER,
        "highest": FLOOR_HIGHEST,
        "mixer": Mixer.BOILER,
        "excess": EXCESS,
        "own_setpoint": own_setpoint,
    }
    return WaterGroup(**(base | kw))


ESPHOME = config(second(True))
EMS_ESP = config(second(False))
BOTH = pytest.mark.parametrize("house", [ESPHOME, EMS_ESP], ids=["esphome", "ems_esp"])
# The same house without circuit 2: its room is on no circuit the plugin sets.
RADIATORS_ONLY = replace(ESPHOME, own_water=())


def one(house: ControlConfig, calls: Collection[str], **kw):
    _state, [decision] = run([step(0.0, calls=calls, **kw)], house)
    return decision


# --- who heats ---


def test_over_esphome_only_the_floor_heats_circuit_2_alone() -> None:
    decision = one(ESPHOME, {"bath"})
    assert heating(decision) is False  # circuit 1's enable
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)  # its waiting water, not the floor's
    need = decision.second
    assert need is not None
    assert (need.water, need.claims, need.boiler) == (FLOOR_WATER, True, True)


def test_on_ems_esp_only_the_floor_asks_the_boiler_for_its_water_and_the_excess() -> None:
    decision = one(EMS_ESP, {"bath"})
    assert heating(decision) is True  # the boiler heats through circuit 1's command
    assert setpoint(decision) == FLOOR_WATER + EXCESS
    need = decision.second
    assert need is not None
    assert (need.water, need.claims, need.boiler) == (FLOOR_WATER, True, True)  # no excess here


@BOTH
def test_only_the_radiators_heat_circuit_1_alone(house: ControlConfig) -> None:
    decision = one(house, {"living"})
    assert heating(decision) is True
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert decision.second is not None
    assert decision.second.claims is False


@BOTH
def test_both_heat_both(house: ControlConfig) -> None:
    decision = one(house, {"living", "bath"})
    assert heating(decision) is True
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)  # the higher; the floor needs 30 (+ 5)
    assert decision.second is not None
    assert (decision.second.claims, decision.second.boiler) == (True, True)


@BOTH
def test_nobody_calls_and_neither_circuit_heats(house: ControlConfig) -> None:
    decision = one(house, ())
    assert heating(decision) is False
    assert decision.second is not None
    assert decision.second.boiler is False


@BOTH
def test_a_room_calling_while_vt_does_not_switches_nothing_on(house: ControlConfig) -> None:
    for calls in ({"bath"}, {"living", "bath"}):
        decision = one(house, calls, vt_heat=False)
        assert heating(decision) is False
        assert decision.second is not None
        assert decision.second.boiler is False


@BOTH
def test_vt_calling_while_no_room_does_starts_with_both_circuits(house: ControlConfig) -> None:
    """After a start both were enabled last."""
    decision = one(house, (), vt_heat=True)
    assert heating(decision) is True
    assert decision.second is not None
    assert (decision.second.boiler, decision.second.claims) == (True, None)


@BOTH
def test_vt_calling_while_no_room_is_known_claims_no_circuit(house: ControlConfig) -> None:
    steps = [
        step(
            i * MIN,
            zones=tuple(room(i * MIN, z, heating_enabled=None) for z in ("living", "bath")),
            vt_heat=True,
        )
        for i in range(40)  # past the 10 minutes a start waits for its rooms
    ]
    _state, decisions = run(steps, house)
    needs = [decision.second for decision in decisions if decision.second is not None]
    assert all(need.claims is None for need in needs)


def test_over_esphome_the_circuit_enabled_last_stays_while_vt_calls_and_no_room_does() -> None:
    """The floor called alone; its hold runs out; VT still calls: circuit 1 stays off, circuit 2 as
    it was — the burner does not follow the rooms' cycles."""
    steps = [replace(s, vt_heat=True) for s in by_minute(60, bath=range(3))]
    _state, decisions = run(steps, ESPHOME)
    assert {heating(d) for d in decisions} == {False}
    assert decisions[10].second.claims is True  # held
    assert {d.second.claims for d in decisions[18:]} == {None}  # nobody: as it was
    assert all(d.second.boiler for d in decisions)


def test_over_esphome_the_radiators_enabled_last_stay_likewise() -> None:
    steps = [replace(s, vt_heat=True) for s in by_minute(60, living=range(3))]
    _state, decisions = run(steps, ESPHOME)
    assert {heating(d) for d in decisions} == {True}
    assert decisions[5].second.claims is False
    assert {d.second.claims for d in decisions[18:]} == {None}


def test_over_esphome_the_circuits_take_over_from_one_another_after_the_hold() -> None:
    steps = by_minute(60, living=range(5), bath=range(5, 60))
    _state, decisions = run(steps, ESPHOME)
    assert [heating(d) for d in decisions[:19]] == [True] * 19  # 4 + 15 minutes: the hold
    assert {heating(d) for d in decisions[19:]} == {False}
    assert decisions[4].second.claims is False
    assert {d.second.claims for d in decisions[5:]} == {True}


def test_a_need_of_other_automation_keeps_circuit_1_on() -> None:
    """A circuit of other automation that asks through its entity needs circuit 1's water."""
    house = replace(ESPHOME, other_automation=(OtherAutomation("pool", requests=True),))
    decision = one(house, {"bath"}, circuit_requests={"pool": True})
    assert heating(decision) is True
    assert decision.second is not None
    assert decision.second.claims is True
    quiet = one(house, {"bath"}, circuit_requests={"pool": False})
    assert heating(quiet) is False


# --- circuit 1 over ESPHome: value for value as without circuit 2 ---


@pytest.mark.parametrize("outdoor", OUTDOORS)
@pytest.mark.parametrize(
    "circuit_2",
    [
        {},
        {"fixed": 39.0},
        {"fixed": 60.0, "highest": 65.0},
        {"choice": WaterChoice.MAIN, "fixed": None},
        {"choice": WaterChoice.CURVE, "fixed": None, "curve": curve_of(3.0, 5.0), "excess": 20.0},
    ],
)
def test_over_esphome_circuit_1_is_the_same_whatever_circuit_2_is_asked(
    circuit_2: dict, outdoor: float
) -> None:
    """The radiators call at first, stop, and call again; the floor calls whenever."""
    living = [*range(20), *range(60, 90)]
    ramped = {"ramp_k_per_min": 1.0}

    def told(house: ControlConfig, bath: Collection[int]) -> list[tuple]:
        steps = [
            replace(s, outdoor_sensor=outdoor, vt_heat=minute in living)
            for minute, s in enumerate(by_minute(90, living=living, bath=bath))
        ]
        _state, decisions = run(steps, replace(house, **ramped))
        return [(setpoint(d), heating(d)) for d in decisions]

    alone = told(RADIATORS_ONLY, ())
    house = config(second(True, **circuit_2))
    assert told(house, ()) == alone
    # The floor calling beside them: the same, but where a pause would have begun.
    beside = told(house, range(90))
    assert [d for m, d in enumerate(beside) if m in living] == [
        d for m, d in enumerate(alone) if m in living
    ]


def test_over_esphome_the_floor_s_highest_water_does_not_cap_circuit_1() -> None:
    assert direct_cap(ESPHOME.own_water) is None
    decision = one(ESPHOME, {"living", "bath"}, outdoor_sensor=-15.0)
    assert setpoint(decision) == pytest.approx(55.0)
    assert decision.second is not None
    assert decision.second.water == FLOOR_WATER


# --- circuit 2's own water ---


@BOTH
@pytest.mark.parametrize("outdoor", OUTDOORS)
def test_circuit_2_s_water_is_never_above_its_highest(house: ControlConfig, outdoor: float) -> None:
    hot = second(
        house.own_water[0].own_setpoint,
        choice=WaterChoice.CURVE,
        fixed=None,
        curve=curve_of(2.5, 5.0),
    )
    decision = one(config(hot), {"bath"}, outdoor_sensor=outdoor)
    assert decision.second is not None
    assert decision.second.water <= FLOOR_HIGHEST


@BOTH
def test_the_boiler_s_highest_water_goes_with_circuit_2_s(house: ControlConfig) -> None:
    decision = one(replace(house, boiler_max=38.0), {"bath"})
    assert decision.second is not None
    assert decision.second.boiler_max == 38.0


# --- the boiler's water on EMS-ESP ---


@pytest.mark.parametrize("outdoor", OUTDOORS)
@pytest.mark.parametrize("excess", [0.0, 5.0, 12.0])
@pytest.mark.parametrize("water", [27.4, 27.5, 30.6, 33.0, 38.5])
@pytest.mark.parametrize("calls", [("bath",), ("living", "bath")])
def test_on_ems_esp_the_boiler_s_water_is_never_below_circuit_2_s_and_the_excess(
    calls: tuple[str, ...], water: float, excess: float, outdoor: float
) -> None:
    house = config(second(False, fixed=water, excess=excess))
    decision = one(house, calls, outdoor_sensor=outdoor)
    assert decision.second is not None
    written = module_water(decision.second.water)  # whole degrees, as the module is told
    given = setpoint(decision)
    assert given is not None
    assert given >= written + excess - 1e-6
    assert given >= water + excess - 1e-6
    if "living" in calls:
        assert given >= setpoint(one(EMS_ESP, {"living"}, outdoor_sensor=outdoor)) - 1e-6


def test_on_ems_esp_a_higher_need_of_the_floor_wins_over_the_radiators() -> None:
    decision = one(EMS_ESP, {"living", "bath"}, outdoor_sensor=15.0)  # the curve gives 25
    assert setpoint(decision) == FLOOR_WATER + EXCESS


def test_on_ems_esp_the_floor_s_highest_water_does_not_cap_the_boiler_before_its_mixer() -> None:
    assert direct_cap(EMS_ESP.own_water) is None
    decision = one(EMS_ESP, {"living", "bath"}, outdoor_sensor=-15.0)
    assert setpoint(decision) == pytest.approx(55.0)


GIVEN_BACK = {"mixing_closed": frozenset({"floor"}), "mixing_capped": {"floor": FLOOR_HIGHEST}}


@pytest.mark.parametrize("calls", [(), ("bath",), ("living",), ("living", "bath")])
@pytest.mark.parametrize("outdoor", OUTDOORS)
def test_on_ems_esp_given_back_the_boiler_stays_at_or_below_the_floor_s_highest_whoever_calls(
    calls: tuple[str, ...], outdoor: float
) -> None:
    steps = [
        replace(s, vt_heat=True) for s in minutes(30, calls=calls, outdoor_sensor=outdoor)
    ]  # the radiators' 55 °C already given
    failed = [replace(s, now=s.now + 30 * MIN, **GIVEN_BACK) for s in steps]
    zones = [tuple(replace(z, reported_at=s.now) for z in s.zones) for s in failed]
    failed = [replace(s, zones=z) for s, z in zip(failed, zones, strict=True)]
    _state, decisions = run([*steps, *failed], replace(EMS_ESP, ramp_k_per_min=1.0))
    assert max(setpoint(d) for d in decisions[30:]) <= FLOOR_HIGHEST
    if "living" in calls:
        assert {heating(d) for d in decisions[30:]} == {True}  # circuit 1 goes on heating


def test_on_ems_esp_given_back_and_confirmed_only_circuit_1_sets_the_water() -> None:
    closed = {"mixing_closed": frozenset({"floor"})}
    decision = one(EMS_ESP, {"living", "bath"}, outdoor_sensor=15.0, **closed)
    assert setpoint(decision) == pytest.approx(25.0)  # the curve's, not the floor's 35
    frost = one(EMS_ESP, {"living", "bath"}, outdoor_sensor=-15.0, **closed)
    assert setpoint(frost) == pytest.approx(55.0)  # and no cap any more


# --- where nothing is decided ---


@BOTH
def test_control_switched_off_decides_nothing_for_circuit_2(house: ControlConfig) -> None:
    state, _ = run([step(0.0)], house)
    state, [decision] = run([step(MIN, enabled=False)], house, state)
    assert decision.command is None
    assert decision.second is None
    # On again, both circuits count as enabled last.
    _state, [again] = run([step(2 * MIN, calls=(), vt_heat=True)], house, state)
    assert heating(again) is True
    assert again.second.claims is None


def test_a_house_without_such_a_circuit_never_speaks_of_one() -> None:
    plain = config(second(False, mixer=Mixer.MOTOR))
    for house in (RADIATORS_ONLY, plain):
        _state, decisions = run(minutes(5), house)
        assert {d.second for d in decisions} == {None}


@BOTH
@pytest.mark.parametrize("lost", [None, math.nan])
def test_the_outdoor_temperature_lost_gives_circuit_2_no_wrong_water(
    house: ControlConfig, lost: float | None
) -> None:
    curve = second(
        house.own_water[0].own_setpoint,
        choice=WaterChoice.CURVE,
        fixed=None,
        curve=curve_of(0.5, 0.0),
    )
    _state, decisions = run([step(i * MIN, outdoor_sensor=lost) for i in range(5)], config(curve))
    for decision in decisions:
        if decision.second is not None:
            assert math.isfinite(decision.second.water)
            assert decision.second.water <= FLOOR_HIGHEST


@pytest.mark.parametrize(
    ("water", "whole"), [(31.4, 31.0), (31.6, 32.0), (30.0, 30.0), (39.99, 40.0)]
)
def test_the_module_s_water_is_in_whole_degrees(water: float, whole: float) -> None:
    assert module_water(water) == whole


def test_the_floor_on_a_curve_gets_the_curve_s_water() -> None:
    curve = curve_of(0.4, 0.0)
    group = second(True, choice=WaterChoice.CURVE, fixed=None, curve=curve)
    decision = one(config(group), {"bath"})
    assert decision.second is not None
    assert decision.second.water == pytest.approx(group_water(group, MAIN_AT_5, 5.0))
    assert decision.second.water == pytest.approx(curve.flow(5.0))


def test_the_state_starts_with_both_circuits_enabled() -> None:
    assert ControlState().first_enabled is True
