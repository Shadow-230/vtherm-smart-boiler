"""W32, steps 7 to 9, the settings side: what the user chose for a circuit's water — two circuits
fed straight from the boiler (layouts 2, 12, 13), a circuit of other automation (5), a circuit
behind a fixed valve (4), the floor rooms on a shared circuit (1) — as the options store it, as
control reads it, which blockers refuse what is missing or mixed up, and what the setpoint then is.
Written from the plan and the interface sheet, not from the code.

The forms and the repair that write these answers are a later task: the options here are written by
hand, as a hand edit or an earlier version's would leave them.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.config import (
    CIRCUITS,
    ConfigError,
    EntryConfig,
)
from custom_components.vtherm_smart_boiler.control_config import (
    CIRCUIT_WATER_INCOMPLETE,
    CIRCUITS_WATER_NOT_ANSWERED,
    circuit_blockers,
    config_blockers,
    curve_emitters,
    parse_control,
    water_answered,
)
from custom_components.vtherm_smart_boiler.core.controller import (
    ControlInputs,
    ControlState,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    CircuitControl,
    EmitterType,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.mixing import excess_first, excess_of
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.water import Mixer, WaterChoice
from custom_components.vtherm_smart_boiler.core.water_source import (
    MAIN_GROUP,
    WaterBasis,
    WaterSource,
)
from custom_components.vtherm_smart_boiler.websocket_api import own_water_view

HELPER = "input_boolean.vt_central_boiler"
OTGW = {
    "write_path": "opentherm_gw",
    "gateway_id": "otgw",
    "confirmed_entity": "sensor.otgw_control_setpoint",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": {"slope": 1.2},
    "vt_boiler_helper": HELPER,
}
FIXED, OWN, MAIN = WaterChoice.FIXED, WaterChoice.CURVE, WaterChoice.MAIN
MIN = 60.0

LIVING = Zone("climate.living", "rad")
BATH = Zone("climate.bath", "floor", EmitterType.UNDERFLOOR)


def house(*circuits: Circuit, zones: tuple[Zone, ...] = (LIVING, BATH)) -> Installation:
    return Installation(Boiler(BoilerClass.FLOW_SETPOINT), circuits, zones)


def straight(circuit_id: str, **kw: Any) -> Circuit:
    kw.setdefault("unmixed_underfloor", circuit_id == "floor")
    return Circuit(circuit_id, **kw)


def floor(**kw: Any) -> Circuit:
    kw = {"max_flow": 40.0, "water_choice": FIXED, "water_temperature": 33.0} | kw
    return straight("floor", **kw)


RADIATORS = straight("rad", water_choice=MAIN)
TWO = house(RADIATORS, floor())
ROOMY = house(RADIATORS, floor(max_flow=50.0))  # the floor's highest water above the curve at 5 °C


def control_of(installation: Installation, **kw: Any):
    return parse_control(OTGW, installation, None, **kw)


def blockers_of(installation: Installation) -> list[str]:
    return config_blockers(control_of(installation), installation)


def groups_of(installation: Installation):
    return {g.group_id: g for g in control_of(installation).loop.control.own_water}


# --- two or more circuits fed straight from the boiler ------------------------------------------


def test_two_straight_circuits_unanswered_are_refused_with_the_new_blocker_naming_both() -> None:
    both = house(straight("rad"), straight("floor", max_flow=40.0))
    found = blockers_of(both)
    assert CIRCUITS_WATER_NOT_ANSWERED in found
    assert "one_direct_circuit_only" not in found  # no longer the reason for two straight circuits
    assert circuit_blockers(both) == {CIRCUITS_WATER_NOT_ANSWERED: ("rad", "floor")}


def test_one_answered_one_not_the_blocker_names_the_one_that_did_not() -> None:
    half = house(straight("rad"), floor())
    assert circuit_blockers(half) == {CIRCUITS_WATER_NOT_ANSWERED: ("rad",)}
    other = house(RADIATORS, straight("floor", max_flow=40.0))
    assert circuit_blockers(other) == {CIRCUITS_WATER_NOT_ANSWERED: ("floor",)}
    assert CIRCUITS_WATER_NOT_ANSWERED in blockers_of(half)


def test_both_answered_control_is_not_refused_and_the_floor_has_its_group() -> None:
    assert blockers_of(TWO) == []
    assert circuit_blockers(TWO) == {}
    assert set(groups_of(TWO)) == {"floor"}  # the radiators took the main curve: no group


@pytest.mark.parametrize("answer", [MAIN, FIXED, OWN])
def test_each_answer_counts_as_answered_for_the_radiators(answer: WaterChoice) -> None:
    extra = {"water_temperature": 45.0} if answer is FIXED else {"water_slope": 0.8}
    both = house(
        straight("rad", water_choice=answer, **(extra if answer is not MAIN else {})), floor()
    )
    assert CIRCUITS_WATER_NOT_ANSWERED not in blockers_of(both)


def test_a_house_with_one_straight_circuit_is_not_asked_and_runs_as_before() -> None:
    one = house(straight("main", unmixed_underfloor=False), zones=(Zone("climate.a", "main"),))
    assert blockers_of(one) == []
    assert control_of(one).loop.control.own_water == ()


def test_one_straight_circuit_beside_fixed_and_other_automation_is_as_today() -> None:
    mixed = house(
        straight("rad"),
        Circuit("valve", CircuitControl.PASSIVE_FIXED, 35.0),
        Circuit("fan", CircuitControl.SEPARATE),
        zones=(LIVING,),
    )
    assert "one_direct_circuit_only" not in blockers_of(mixed)
    assert CIRCUITS_WATER_NOT_ANSWERED not in blockers_of(mixed)


def test_a_circuit_the_boiler_mixes_is_refused_on_the_gateway_for_the_gateway_s_own_reason() -> (
    None
):
    """Step 10: no longer ``one_direct_circuit_only`` (tests/test_second_circuit_config.py)."""
    through = house(RADIATORS, floor(), Circuit("ch2", CircuitControl.THROUGH_BOILER))
    found = circuit_blockers(through, control_of(through))
    assert found == {"second_circuit_gateway_faulty": ("ch2",)}
    assert blockers_of(through) == ["second_circuit_gateway_faulty"]
    only = house(Circuit("ch2", CircuitControl.THROUGH_BOILER), zones=())
    assert "second_circuit_gateway_faulty" in blockers_of(only)


def test_no_circuit_at_all_is_still_refused() -> None:
    assert "one_direct_circuit_only" in blockers_of(house(zones=()))


def test_only_the_second_circuit_lacking_its_floor_answer_is_named_alone() -> None:
    """R4.5: each circuit's own question is checked, not the first one's alone."""
    pending = floor(unmixed_underfloor=None)
    found = circuit_blockers(house(RADIATORS, pending, zones=(LIVING, Zone("climate.b", "floor"))))
    assert found == {"underfloor_not_answered": ("floor",)}


def test_only_the_second_circuit_lacking_its_highest_water_is_named_alone() -> None:
    capless = floor(max_flow=None)
    found = circuit_blockers(house(RADIATORS, capless))
    assert found == {"underfloor_without_max_flow": ("floor",)}
    assert "underfloor_without_max_flow" in blockers_of(house(RADIATORS, capless))


def test_a_floor_on_the_first_circuit_lacking_its_highest_water_is_named_too() -> None:
    zones = (Zone("climate.living", "rad", EmitterType.UNDERFLOOR), Zone("climate.bath", "floor"))
    capless = house(
        straight("rad", water_choice=MAIN, unmixed_underfloor=True), floor(), zones=zones
    )
    assert circuit_blockers(capless) == {"underfloor_without_max_flow": ("rad",)}


def test_both_circuits_lacking_their_highest_water_name_both() -> None:
    zones = (
        Zone("climate.a", "a", EmitterType.UNDERFLOOR),
        Zone("climate.b", "b", EmitterType.UNDERFLOOR),
    )
    both = house(
        straight("a", water_choice=MAIN, unmixed_underfloor=True),
        straight("b", water_choice=MAIN, unmixed_underfloor=True),
        zones=zones,
    )
    assert circuit_blockers(both) == {"underfloor_without_max_flow": ("a", "b")}


@pytest.mark.parametrize(
    "incomplete",
    [
        {"water_choice": OWN},  # an own curve without a slope
        {"water_choice": OWN, "water_temperature": 33.0},  # a temperature that stands beside it
        {"water_choice": FIXED, "water_temperature": None},  # fixed without a temperature
        {"water_choice": FIXED, "water_temperature": None, "water_slope": 0.5},
    ],
)
def test_an_own_curve_without_its_slope_or_fixed_without_its_temperature_blocks_control(
    incomplete: dict[str, Any],
) -> None:
    pending = floor(**incomplete)
    both = house(RADIATORS, pending)
    assert circuit_blockers(both) == {CIRCUIT_WATER_INCOMPLETE: ("floor",)}
    assert CIRCUIT_WATER_INCOMPLETE in blockers_of(both)
    assert groups_of(both) == {}  # no half group: the water is not guessed


def test_an_own_curve_with_a_slope_and_no_shift_is_complete() -> None:
    both = house(RADIATORS, floor(water_choice=OWN, water_slope=0.4, water_temperature=None))
    assert blockers_of(both) == []
    assert groups_of(both)["floor"].curve == curve_of(0.4, 0.0)


# --- the groups the settings make ---------------------------------------------------------------


def test_a_straight_circuit_with_a_fixed_temperature_is_an_unmixed_group_capped_by_max_flow() -> (
    None
):
    control = control_of(TWO).loop.control
    [group] = control.own_water
    assert group.group_id == "floor"
    assert group.zones == frozenset({"climate.bath"})
    assert (group.choice, group.fixed, group.mixer) == (FIXED, 33.0, Mixer.NONE)
    assert group.highest == 40.0
    assert control.circuit_max == 40.0
    assert control.elsewhere_zones == frozenset({"climate.living"})
    assert control.other_automation == ()


def test_the_radiators_choice_main_has_no_group_and_their_rooms_are_the_main_curve_s() -> None:
    control = control_of(TWO).loop.control
    assert "rad" not in {g.group_id for g in control.own_water}
    assert "climate.living" in control.elsewhere_zones


def test_each_circuit_with_own_water_is_a_group_of_its_own() -> None:
    radiators = straight("rad", water_choice=OWN, water_slope=1.0, water_shift=2.0, max_flow=60.0)
    both = house(radiators, floor())
    found = groups_of(both)
    assert set(found) == {"rad", "floor"}
    assert found["rad"].curve == curve_of(1.0, 2.0)
    assert found["rad"].zones == frozenset({"climate.living"})
    assert control_of(both).loop.control.circuit_max == 40.0  # the lowest highest water of both
    assert control_of(both).loop.control.elsewhere_zones == frozenset()


def test_a_circuit_named_main_has_its_own_group_never_the_main_curve_s() -> None:
    zones = (Zone("climate.living", "main"), BATH)
    one = house(
        straight("main", water_choice=FIXED, water_temperature=38.0, max_flow=45.0),
        floor(),
        zones=zones,
    )
    assert "circuit:main" in groups_of(one)
    assert MAIN_GROUP not in {g.group_id for g in control_of(one).loop.control.own_water}


def test_a_fixed_valve_with_water_of_its_own_gets_its_excess_and_its_setting_as_the_highest() -> (
    None
):
    valve = Circuit(
        "valve",
        CircuitControl.PASSIVE_FIXED,
        fixed_temperature=35.0,
        water_choice=OWN,
        water_slope=0.5,
    )
    placed = house(
        straight("rad", water_choice=MAIN),
        valve,
        zones=(LIVING, Zone("climate.bath", "valve", EmitterType.UNDERFLOOR)),
    )
    [group] = control_of(placed).loop.control.own_water
    assert group.group_id == "valve"
    assert (group.mixer, group.excess, group.highest) == (Mixer.FIXED_VALVE, 10.0, 35.0)
    assert group.curve == curve_of(0.5, 0.0)
    assert (
        control_of(placed).loop.control.circuit_max is None
        or control_of(placed).loop.control.circuit_max >= 35.0
    )


def test_a_fixed_valve_without_a_choice_stays_on_the_main_curve_as_today() -> None:
    valve = Circuit("valve", CircuitControl.PASSIVE_FIXED, fixed_temperature=35.0)
    placed = house(straight("rad"), valve, zones=(LIVING, Zone("climate.bath", "valve")))
    assert control_of(placed).loop.control.own_water == ()
    assert blockers_of(placed) == []


def test_the_valve_s_own_excess_is_read_and_the_first_value_is_10() -> None:
    kept = Circuit(
        "valve",
        CircuitControl.PASSIVE_FIXED,
        35.0,
        water_choice=FIXED,
        water_temperature=30.0,
        water_excess=14.0,
    )
    placed = house(straight("rad"), kept, zones=(LIVING, Zone("climate.bath", "valve")))
    assert groups_of(placed)["valve"].excess == 14.0
    first = replace(kept, water_excess=None)
    assert (
        groups_of(house(straight("rad"), first, zones=(LIVING, Zone("climate.bath", "valve"))))[
            "valve"
        ].excess
        == 10.0
    )


# --- a circuit of other automation --------------------------------------------------------------


def other(**kw: Any) -> Circuit:
    return Circuit("fan", CircuitControl.SEPARATE, **kw)


FAN_ZONES = (Zone("climate.living", "main"), Zone("climate.hall", "fan"))


def with_fan(fan: Circuit) -> Installation:
    return house(straight("main", unmixed_underfloor=False), fan, zones=FAN_ZONES)


def test_with_the_mixer_and_the_water_answered_it_is_a_motor_mixed_group() -> None:
    fan = other(
        has_mixer=True, water_choice=FIXED, water_temperature=30.0, max_flow=50.0, needed=45.0
    )
    control = control_of(with_fan(fan)).loop.control
    [group] = control.own_water
    assert (group.group_id, group.mixer, group.excess, group.highest) == (
        "fan",
        Mixer.MOTOR,
        5.0,
        50.0,
    )
    [automation] = control.other_automation
    assert automation.grouped is True
    assert automation.needed is None  # one value, not two


def test_without_a_mixer_it_has_no_excess_and_its_max_flow_caps_the_boiler() -> None:
    fan = other(has_mixer=False, water_choice=FIXED, water_temperature=30.0, max_flow=45.0)
    control = control_of(with_fan(fan)).loop.control
    [group] = control.own_water
    assert group.mixer is Mixer.NONE
    assert control.circuit_max == 45.0


def test_without_a_mixer_and_without_a_floor_the_max_flow_still_caps_the_boiler() -> None:
    """Agreed: other automation without a mixer caps the boiler by its max_flow, floor or not."""
    capped = other(has_mixer=False, water_choice=MAIN, max_flow=48.0)
    assert control_of(with_fan(capped)).loop.control.circuit_max == 48.0
    with_mixer = other(has_mixer=True, water_choice=MAIN, max_flow=48.0)
    assert control_of(with_fan(with_mixer)).loop.control.circuit_max in (None, 70.0)


def test_answered_with_the_main_curve_it_is_a_group_that_takes_it() -> None:
    fan = other(has_mixer=True, water_choice=MAIN)
    [group] = control_of(with_fan(fan)).loop.control.own_water
    assert (group.group_id, group.choice) == ("fan", MAIN)


@pytest.mark.parametrize(
    "half",
    [
        {"has_mixer": True},
        {"has_mixer": False},
        {"water_choice": FIXED, "water_temperature": 30.0},
        {"water_choice": MAIN},
    ],
)
def test_answered_in_part_it_works_wholly_as_today(half: dict[str, Any]) -> None:
    fan = other(needed=45.0, **half)
    control = control_of(with_fan(fan)).loop.control
    assert control.own_water == ()
    [automation] = control.other_automation
    assert automation.grouped is False
    assert (
        automation.needed == 45.0
    )  # "Water temperature needed" goes on until the form is answered
    assert not water_answered(fan)


def test_a_floor_of_other_automation_without_a_mixer_needs_its_highest_water() -> None:
    zones = (Zone("climate.living", "main"), Zone("climate.hall", "fan", EmitterType.UNDERFLOOR))
    fan = other(has_mixer=False, water_choice=FIXED, water_temperature=30.0)
    found = circuit_blockers(house(straight("main", unmixed_underfloor=False), fan, zones=zones))
    assert found == {"underfloor_without_max_flow": ("fan",)}
    capped = replace(fan, max_flow=40.0)
    assert (
        circuit_blockers(house(straight("main", unmixed_underfloor=False), capped, zones=zones))
        == {}
    )


def test_a_floor_of_other_automation_needs_water_of_its_own_once_the_mixer_is_answered() -> None:
    zones = (Zone("climate.living", "main"), Zone("climate.hall", "fan", EmitterType.UNDERFLOOR))
    for mixer in (True, False):
        fan = other(has_mixer=mixer, water_choice=MAIN, max_flow=40.0)
        found = circuit_blockers(
            house(straight("main", unmixed_underfloor=False), fan, zones=zones)
        )
        assert found == {CIRCUIT_WATER_INCOMPLETE: ("fan",)}, mixer


def test_a_floor_of_other_automation_not_yet_asked_is_not_blocked() -> None:
    zones = (Zone("climate.living", "main"), Zone("climate.hall", "fan", EmitterType.UNDERFLOOR))
    fan = other(needed=40.0)
    found = circuit_blockers(house(straight("main", unmixed_underfloor=False), fan, zones=zones))
    assert found == {}


def test_a_radiator_circuit_of_other_automation_may_take_the_main_curve() -> None:
    """Without a mixer it says whether it feeds underfloor loops, a floor it has no room for in
    VT too (the owner, 2026-12-24): the answer "no" lets it take the main curve."""
    fan = other(has_mixer=False, water_choice=MAIN, max_flow=45.0, unmixed_underfloor=False)
    assert circuit_blockers(with_fan(fan)) == {}


def test_without_the_floors_answer_other_automation_without_a_mixer_blocks_control() -> None:
    """Mixer "no" and water answered, but whether it feeds underfloor loops not: the more
    cautious reading is control waits (underfloor_not_answered), whatever its highest water."""
    fan = other(has_mixer=False, water_choice=MAIN, max_flow=45.0)
    assert circuit_blockers(with_fan(fan)) == {"underfloor_not_answered": ("fan",)}
    assert "underfloor_not_answered" in blockers_of(with_fan(fan))
    for water in (
        {"water_choice": FIXED, "water_temperature": 40.0},
        {"water_choice": OWN, "water_slope": 1.0},
    ):
        asked = other(has_mixer=False, max_flow=45.0, **water)
        assert circuit_blockers(with_fan(asked)) == {"underfloor_not_answered": ("fan",)}


def test_a_floor_said_by_the_user_needs_water_of_its_own_and_its_highest_water() -> None:
    """The floor may have no room in VT: "yes" makes it a floor — water of its own, not the
    radiators' main curve, and its highest water."""
    yes = {"has_mixer": False, "unmixed_underfloor": True}
    main = other(**yes, water_choice=MAIN, max_flow=40.0)
    assert circuit_blockers(with_fan(main)) == {CIRCUIT_WATER_INCOMPLETE: ("fan",)}
    uncapped = other(**yes, water_choice=OWN, water_slope=0.5)
    assert circuit_blockers(with_fan(uncapped)) == {"underfloor_without_max_flow": ("fan",)}
    whole = other(**yes, water_choice=OWN, water_slope=0.5, max_flow=40.0)
    assert circuit_blockers(with_fan(whole)) == {}
    fixed = other(**yes, water_choice=FIXED, water_temperature=33.0, max_flow=40.0)
    assert circuit_blockers(with_fan(fixed)) == {}


def test_the_floors_answer_is_asked_of_no_circuit_with_a_mixer_or_a_half_answer() -> None:
    """Only once the mixer's "no" and the water are answered: a mixer takes its own water and
    asks no floor, and a mixer answered alone works wholly as before (nothing is blocked)."""
    for fan in (
        other(has_mixer=True, water_choice=MAIN, max_flow=45.0),
        other(has_mixer=False, max_flow=45.0),  # the water missing: as before
        other(has_mixer=None),
        other(needed=45.0),
    ):
        assert circuit_blockers(with_fan(fan)) == {}, fan


# --- layout 1: the floor rooms on a circuit they share ------------------------------------------

ONE_CIRCUIT = (Zone("climate.living", "main"), Zone("climate.bath", "main", EmitterType.UNDERFLOOR))


def shared(**kw: Any) -> Installation:
    """One circuit, a radiator room and a floor room; the highest water above the curve at 5 °C."""
    circuit = straight("main", max_flow=50.0, unmixed_underfloor=True, **kw)
    return house(circuit, zones=ONE_CIRCUIT)


def test_floor_rooms_with_water_of_their_own_are_a_group_beside_the_main_curve_s() -> None:
    one = shared(floor_choice=FIXED, floor_temperature=31.0)
    assert blockers_of(one) == []
    [group] = control_of(one).loop.control.own_water
    assert group.group_id == "main:floor"
    assert group.zones == frozenset({"climate.bath"})
    assert (group.choice, group.fixed, group.mixer, group.highest) == (
        FIXED,
        31.0,
        Mixer.NONE,
        50.0,
    )


def test_the_floor_rooms_own_curve_is_read() -> None:
    one = shared(floor_choice=OWN, floor_slope=0.5, floor_shift=-1.0)
    assert groups_of(one)["main:floor"].curve == curve_of(0.5, -1.0)


def test_the_floor_rooms_take_the_main_curve_where_none_is_chosen_value_for_value_as_before() -> (
    None
):
    plain = shared()
    stored = shared(floor_slope=0.4, floor_temperature=29.0, floor_shift=1.0)  # standing, unchosen
    assert control_of(plain).loop.control == control_of(stored).loop.control
    assert control_of(plain).loop.control.own_water == ()
    main = shared(floor_choice=MAIN, floor_temperature=29.0)
    assert control_of(main).loop.control.own_water == ()


def test_the_curve_is_judged_by_the_rooms_that_still_take_it() -> None:
    """The floor rooms with water of their own leave the main curve's emitters (R2)."""
    own = shared(floor_choice=FIXED, floor_temperature=31.0)
    assert curve_emitters(own.with_rooms(["climate.living", "climate.bath"])) == frozenset(
        {EmitterType.RADIATOR}
    )
    none = shared()
    assert EmitterType.UNDERFLOOR in curve_emitters(
        none.with_rooms(["climate.living", "climate.bath"])
    )


def test_a_circuit_where_every_room_is_a_floor_has_no_floor_group_its_own_water_is_theirs() -> None:
    """With several circuits the rooms are listed: the circuit that holds floor rooms alone has no
    "shared" part, so the answer about its floor rooms is never read."""
    zones = (
        Zone("climate.a", "floorcircuit", EmitterType.UNDERFLOOR),
        Zone("climate.b", "floorcircuit", EmitterType.UNDERFLOOR),
        Zone("climate.c", "rad"),
    )
    circuit = straight(
        "floorcircuit",
        max_flow=40.0,
        unmixed_underfloor=True,
        floor_choice=FIXED,
        floor_temperature=31.0,
        water_choice=MAIN,
    )
    placed = house(circuit, straight("rad", water_choice=MAIN), zones=zones)
    assert "floorcircuit:floor" not in groups_of(placed)
    assert groups_of(placed) == {}
    assert blockers_of(placed) == []


def test_floor_rooms_asked_to_follow_an_own_curve_without_a_slope_block_control() -> None:
    one = shared(floor_choice=OWN)
    assert circuit_blockers(one) == {CIRCUIT_WATER_INCOMPLETE: ("main",)}
    fixed = shared(floor_choice=FIXED)
    assert circuit_blockers(fixed) == {CIRCUIT_WATER_INCOMPLETE: ("main",)}


def test_the_floor_rooms_highest_water_is_still_required() -> None:
    capless = house(
        straight(
            "main",
            max_flow=None,
            unmixed_underfloor=True,
            floor_choice=FIXED,
            floor_temperature=31.0,
        ),
        zones=ONE_CIRCUIT,
    )
    assert "underfloor_without_max_flow" in circuit_blockers(capless)


def test_the_floor_question_is_a_straight_circuit_s_only() -> None:
    fixed_valve = Circuit(
        "valve", CircuitControl.PASSIVE_FIXED, 35.0, floor_choice=FIXED, floor_temperature=30.0
    )
    placed = house(
        straight("rad"),
        fixed_valve,
        zones=(LIVING, Zone("climate.bath", "valve", EmitterType.UNDERFLOOR)),
    )
    assert control_of(placed).loop.control.own_water == ()
    assert fixed_valve.floor_choice is FIXED  # kept, never read


# --- a value that merely stands switches nothing on ---------------------------------------------

STANDING = {
    "water_slope": 0.6,
    "water_shift": 1.0,
    "water_temperature": 35.0,
    "water_excess": 8.0,
    "floor_slope": 0.4,
    "floor_shift": 0.5,
    "floor_temperature": 30.0,
}


def options_with(circuits: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
        CIRCUITS: circuits,
    }


def run_control(config: EntryConfig):
    return parse_control(OTGW, config.installation, None).loop.control


@pytest.mark.parametrize(
    "kind",
    [
        {"control": "unmixed_shared", "unmixed_underfloor": "no"},
        {"control": "passive_fixed", "fixed_temperature": 38},
        {"control": "separate", "needed_temperature": 45},
        {"control": "separate", "needed_temperature": 45, "has_mixer": "yes"},  # the mixer alone
    ],
)
def test_a_curve_a_temperature_or_an_excess_that_stands_stored_switches_nothing_on(
    kind: dict[str, Any],
) -> None:
    base = [
        {
            "id": "main",
            "control": "unmixed_shared",
            "unmixed_underfloor": "no",
            "zones": ["climate.a"],
        },
        {"id": "other", **kind, "zones": ["climate.b"]},
    ]
    if kind["control"] == "unmixed_shared":  # a second straight circuit needs its answer first
        base[0] = base[0] | {"water_choice": "main_curve"}
        kind = kind | {"water_choice": "main_curve"}
        base[1] = {"id": "other", **kind, "zones": ["climate.b"]}
    standing = [base[0], {**base[1], **STANDING}]
    plain = EntryConfig.from_options(options_with(base))
    left = EntryConfig.from_options(options_with(standing))
    assert run_control(plain) == run_control(left)
    assert run_control(left).own_water == ()


def test_standing_values_change_no_setpoint_whatever_the_rooms_do() -> None:
    base = [
        {
            "id": "main",
            "control": "unmixed_shared",
            "unmixed_underfloor": "no",
            "zones": ["climate.a"],
        },
        {
            "id": "valve",
            "control": "passive_fixed",
            "fixed_temperature": 38,
            "zones": ["climate.b"],
        },
    ]
    plain = run_control(EntryConfig.from_options(options_with(base)))
    left = run_control(EntryConfig.from_options(options_with([base[0], {**base[1], **STANDING}])))
    steps = [
        ControlInputs(
            now=i * MIN,
            enabled=True,
            flame=False,
            dhw=False,
            outdoor_sensor=5.0,
            starts=(),
            zones=tuple(
                ZoneState(
                    z,
                    reported_at=i * MIN,
                    heating_enabled=True,
                    temperature=20.0,
                    target=21.0,
                    valve_open=0.6 if (i // 3 + n) % 2 else 0.0,
                )
                for n, z in enumerate(("climate.a", "climate.b"))
            ),
            vt_heat=True,
        )
        for i in range(30)
    ]
    state_a = state_b = ControlState()
    for inputs in steps:
        state_a, a = decide(state_a, inputs, plain)
        state_b, b = decide(state_b, inputs, left)
        assert a.command == b.command
        assert a.reasons == b.reasons
        assert a.water_source is None
        assert b.water_source is None


# --- wrong, missing and mixed-up stored values --------------------------------------------------


def stored(item: dict[str, Any]) -> Circuit:
    config = EntryConfig.from_options(
        options_with([{"id": "c", "zones": ["climate.a"], "unmixed_underfloor": "no", **item}])
    )
    return config.installation.circuits[0]


@pytest.mark.parametrize(
    "word",
    ["warm", "", "MAIN_CURVE", "main", " own_curve", 3, 1.5, True, None, [], ["fixed"], {"a": 1}],
)
def test_a_choice_this_version_does_not_know_is_no_answer(word: object) -> None:
    for field in ("water_choice", "floor_choice"):
        circuit = stored({"control": "unmixed_shared", field: word})
        assert getattr(circuit, field) is None


@pytest.mark.parametrize("word", ["main_curve", "own_curve", "fixed"])
def test_the_three_choices_are_read(word: str) -> None:
    assert stored({"control": "unmixed_shared", "water_choice": word}).water_choice is WaterChoice(
        word
    )
    assert stored({"control": "unmixed_shared", "floor_choice": word}).floor_choice is WaterChoice(
        word
    )


@pytest.mark.parametrize(
    "word", ["maybe", "Yes", "YES", "true", 1, 0, True, False, None, [], ["yes"], {}]
)
def test_a_mixer_answer_this_version_does_not_know_is_no_answer(word: object) -> None:
    assert stored({"control": "separate", "has_mixer": word}).has_mixer is None


def test_the_mixer_answers_are_read() -> None:
    assert stored({"control": "separate", "has_mixer": "yes"}).has_mixer is True
    assert stored({"control": "separate", "has_mixer": "no"}).has_mixer is False


@pytest.mark.parametrize(
    "control", ["unmixed_shared", "passive_fixed", "mixing_valve", "through_boiler"]
)
def test_the_mixer_question_is_for_other_automation_alone(control: str) -> None:
    item: dict[str, Any] = {"control": control, "has_mixer": "yes", "fixed_temperature": 35}
    assert stored(item).has_mixer is None


@pytest.mark.parametrize(
    ("key", "raw"),
    [
        ("water_slope", 9.0),
        ("water_slope", 0.0),
        ("water_slope", -1.0),
        ("water_slope", math.nan),
        ("water_slope", math.inf),
        ("water_slope", "steep"),
        ("water_slope", True),
        ("water_shift", -40.0),
        ("water_shift", 40.0),
        ("water_shift", math.nan),
        ("water_temperature", 95.0),
        ("water_temperature", 5.0),
        ("water_temperature", -273.0),
        ("water_temperature", "warm"),
        ("water_temperature", True),
        ("water_temperature", math.nan),
        ("floor_slope", 9.0),
        ("floor_slope", math.nan),
        ("floor_shift", 99.0),
        ("floor_temperature", 95.0),
        ("floor_temperature", math.inf),
        ("floor_temperature", "warm"),
    ],
)
def test_a_stored_number_out_of_its_bounds_or_no_number_is_refused_never_used(
    key: str, raw: object
) -> None:
    with pytest.raises(ConfigError, match="invalid_circuit"):
        stored({"control": "unmixed_shared", key: raw})


@pytest.mark.parametrize(
    ("slope", "temperature"),
    [(35.0, 0.5), (45.0, 1.0)],  # a temperature put into the slope, the slope into the temperature
)
def test_values_swapped_between_the_slope_and_the_temperature_are_refused(
    slope: float, temperature: float
) -> None:
    with pytest.raises(ConfigError, match="invalid_circuit"):
        stored(
            {"control": "unmixed_shared", "water_slope": slope, "water_temperature": temperature}
        )


@pytest.mark.parametrize("raw", [None, ""])
def test_numbers_left_empty_are_none_not_zero(raw: object) -> None:
    circuit = stored({"control": "unmixed_shared", "water_slope": raw, "water_temperature": raw})
    assert circuit.water_slope is None
    assert circuit.water_temperature is None


def test_the_numbers_are_read_for_the_kinds_that_have_the_choice() -> None:
    for control in ("unmixed_shared", "separate"):
        circuit = stored(
            {"control": control, "water_slope": 0.5, "water_shift": 1.5, "water_temperature": 33}
        )
        assert (circuit.water_slope, circuit.water_shift, circuit.water_temperature) == (
            0.5,
            1.5,
            33.0,
        )
    valve = stored({"control": "passive_fixed", "fixed_temperature": 35, "water_slope": 0.5})
    assert valve.water_slope == 0.5


def test_the_water_fields_of_a_circuit_the_boiler_mixes_are_read_but_the_floor_rooms_own() -> None:
    """Step 10: it says what its water is, as the straight ones do, a wrong number refused as
    there; the floor rooms' own water is a straight circuit's alone."""
    item = {
        "control": "through_boiler",
        "water_choice": "fixed",
        "water_temperature": 33,
        "floor_choice": "fixed",
        "floor_temperature": 99.0,
    }
    circuit = stored(item)
    assert (circuit.water_choice, circuit.water_temperature) == (FIXED, 33.0)
    assert (circuit.floor_choice, circuit.floor_temperature) == (None, None)
    with pytest.raises(ConfigError, match="invalid_circuit"):
        stored(item | {"water_slope": 99.0})


def test_the_water_fields_are_never_read_for_a_circuit_the_plugin_runs() -> None:
    """A mixing valve the plugin runs keeps its ``mixing_*`` settings; the new ones stand unread,
    even a wrong one, which would otherwise refuse the entry."""
    item = {
        "control": "mixing_valve",
        "water_choice": "fixed",
        "water_temperature": 33,
        "water_slope": 99.0,
        "floor_choice": "fixed",
        "floor_temperature": 99.0,
    }
    circuit = stored(item)
    assert circuit.water_choice is None
    assert circuit.water_slope is None
    assert circuit.water_temperature is None
    assert circuit.floor_choice is None
    assert circuit.floor_temperature is None


def test_the_floor_numbers_are_a_straight_circuit_s_alone() -> None:
    for control in ("separate", "passive_fixed"):
        circuit = stored(
            {
                "control": control,
                "fixed_temperature": 35,
                "floor_choice": "fixed",
                "floor_temperature": 99.0,
            }
        )
        assert circuit.floor_choice is None
        assert circuit.floor_temperature is None


@pytest.mark.parametrize(
    "raw", [-0.5, 20.5, 500, math.nan, math.inf, "nan", "warm", True, False, [10], {"k": 1}]
)
@pytest.mark.parametrize(
    ("item", "first"),
    [
        (
            {
                "control": "passive_fixed",
                "fixed_temperature": 35,
                "water_choice": "fixed",
                "water_temperature": 30,
            },
            10.0,
        ),
        (
            {
                "control": "separate",
                "has_mixer": "yes",
                "water_choice": "fixed",
                "water_temperature": 30,
            },
            5.0,
        ),
    ],
)
def test_a_wrong_excess_is_the_kind_s_own_first_value_and_the_entry_runs(
    raw: object, item: dict[str, Any], first: float
) -> None:
    circuit = stored({**item, "water_excess": raw})
    assert excess_of(circuit) == first
    assert circuit.water_excess is None


@pytest.mark.parametrize("excess", [0, 0.5, 7, 20])
def test_a_stored_excess_in_range_is_read_for_the_kinds_that_have_it(excess: float) -> None:
    valve = stored({"control": "passive_fixed", "fixed_temperature": 35, "water_excess": excess})
    assert valve.water_excess == float(excess)
    fan = stored({"control": "separate", "has_mixer": "yes", "water_excess": excess})
    assert fan.water_excess == float(excess)


@pytest.mark.parametrize(
    "item",
    [
        {"control": "unmixed_shared", "water_excess": 8},
        {"control": "separate", "water_excess": 8},
        {"control": "separate", "has_mixer": "no", "water_excess": 8},
        {"control": "separate", "has_mixer": "maybe", "water_excess": 8},
    ],
)
def test_a_kind_without_a_mixer_has_no_excess_and_one_left_standing_is_unread(
    item: dict[str, Any],
) -> None:
    circuit = stored(item)
    assert circuit.water_excess is None
    assert excess_of(circuit) is None


def test_the_first_value_of_the_excess_is_the_kind_s_own() -> None:
    assert excess_first(CircuitControl.MIXING_VALVE) == 5.0
    assert excess_first(CircuitControl.PASSIVE_FIXED) == 10.0
    assert excess_first(CircuitControl.SEPARATE, True) == 5.0
    assert excess_first(CircuitControl.SEPARATE, False) is None
    assert excess_first(CircuitControl.SEPARATE, None) is None
    assert excess_first(CircuitControl.SEPARATE) is None
    assert excess_first(CircuitControl.UNMIXED_SHARED) is None
    # Step 10: the boiler's own module (EMS-ESP); over ESPHome it is never in force
    # (tests/test_second_circuit_config.py).
    assert excess_first(CircuitControl.THROUGH_BOILER) == 5.0


def test_the_has_mixer_answer_of_another_kind_never_gives_a_circuit_an_excess() -> None:
    assert (
        excess_first(CircuitControl.PASSIVE_FIXED, False) == 10.0
    )  # the kind's own, whatever the answer
    assert excess_first(CircuitControl.UNMIXED_SHARED, True) is None


def test_contradictory_stored_values_each_circuit_is_judged_by_its_own_choice() -> None:
    """A fixed choice with a curve's slope beside it: the temperature is missing, the slope no
    help; an own curve with a temperature beside it: the slope is missing."""
    fixed_wrong = floor(water_choice=FIXED, water_temperature=None, water_slope=0.5)
    curve_wrong = floor(water_choice=OWN, water_slope=None, water_temperature=33.0)
    for circuit in (fixed_wrong, curve_wrong):
        assert circuit_blockers(house(RADIATORS, circuit)) == {CIRCUIT_WATER_INCOMPLETE: ("floor",)}


def test_two_circuits_with_the_same_id_are_refused_before_any_water_is_chosen() -> None:
    with pytest.raises(ConfigError):
        EntryConfig.from_options(
            options_with(
                [
                    {
                        "id": "a",
                        "zones": ["climate.a"],
                        "unmixed_underfloor": "no",
                        "water_choice": "main_curve",
                    },
                    {
                        "id": "a",
                        "zones": ["climate.b"],
                        "unmixed_underfloor": "no",
                        "water_choice": "main_curve",
                    },
                ]
            )
        )


# --- the names the blockers' texts give ---------------------------------------------------------


def test_the_blockers_circuits_are_named_as_the_user_named_them() -> None:
    config = EntryConfig.from_options(
        options_with(
            [
                {
                    "id": "a1",
                    "name": "Upstairs",
                    "zones": ["climate.a"],
                    "unmixed_underfloor": "no",
                },
                {
                    "id": "b2",
                    "name": "Ground floor",
                    "zones": ["climate.b"],
                    "unmixed_underfloor": "no",
                },
                {
                    "id": "c3",
                    "zones": ["climate.c"],
                    "unmixed_underfloor": "no",
                    "water_choice": "main_curve",
                },
            ]
        )
    )
    assert config.blocker_circuits(CIRCUITS_WATER_NOT_ANSWERED) == "Upstairs, Ground floor"


def test_a_blocker_that_names_no_circuit_gives_a_dash() -> None:
    config = EntryConfig.from_options(
        options_with([{"id": "a", "zones": ["climate.a"], "unmixed_underfloor": "no"}])
    )
    assert config.blocker_circuits("no_flame_signal") == "-"
    assert config.blocker_circuits(CIRCUITS_WATER_NOT_ANSWERED) == "-"
    assert config.blocker_circuits("") == "-"


def test_a_circuit_without_a_name_is_named_by_its_number() -> None:
    config = EntryConfig.from_options(
        options_with(
            [
                {"id": "x", "zones": ["climate.a"], "unmixed_underfloor": "no"},
                {"id": "y", "zones": ["climate.b"], "unmixed_underfloor": "no"},
            ]
        )
    )
    assert config.blocker_circuits(CIRCUITS_WATER_NOT_ANSWERED) == "1, 2"


# --- the page's view of the settings ------------------------------------------------------------


def test_the_page_s_view_tells_the_choice_and_only_the_numbers_the_choice_uses() -> None:
    own = floor(water_choice=OWN, water_slope=0.5, water_shift=1.0, water_temperature=33.0)
    view = own_water_view(own, house(RADIATORS, own))
    assert view["water_choice"] == "own_curve"
    assert (view["water_slope"], view["water_shift"], view["water_temperature"]) == (0.5, 1.0, None)
    fixed = own_water_view(floor(), TWO)
    assert fixed["water_choice"] == "fixed"
    assert (fixed["water_slope"], fixed["water_shift"], fixed["water_temperature"]) == (
        None,
        None,
        33.0,
    )
    assert fixed["has_mixer"] is None


def test_the_page_s_view_of_an_unanswered_circuit_has_no_choice_and_no_numbers() -> None:
    standing = straight("rad", water_slope=0.5, water_temperature=33.0)
    view = own_water_view(standing, house(standing, floor()))
    assert view["water_choice"] is None
    assert view["water_slope"] is None
    assert view["water_temperature"] is None
    assert "water_excess" not in view  # nothing chosen: no excess either


@pytest.mark.parametrize(
    ("circuit", "excess"),
    [
        (
            Circuit(
                "v", CircuitControl.PASSIVE_FIXED, 35.0, water_choice=FIXED, water_temperature=30.0
            ),
            10.0,
        ),
        (
            Circuit(
                "v",
                CircuitControl.PASSIVE_FIXED,
                35.0,
                water_choice=FIXED,
                water_temperature=30.0,
                water_excess=3.0,
            ),
            3.0,
        ),
        (other(has_mixer=True, water_choice=FIXED, water_temperature=30.0), 5.0),
    ],
)
def test_the_page_s_view_of_a_mixed_circuit_gives_its_excess(
    circuit: Circuit, excess: float
) -> None:
    view = own_water_view(circuit, house(straight("rad"), circuit, zones=(LIVING,)))
    assert view["water_excess"] == excess


def test_the_page_s_view_of_the_floor_rooms_is_there_only_where_they_share_the_circuit() -> None:
    one = shared(floor_choice=FIXED, floor_temperature=31.0)
    view = own_water_view(one.circuits[0], one)
    assert view["floor_choice"] == "fixed"
    assert view["floor_temperature"] == 31.0
    floors = straight(
        "floor", max_flow=40.0, floor_choice=FIXED, floor_temperature=31.0, water_choice=MAIN
    )
    alone = house(floors, RADIATORS)  # the floor circuit holds floor rooms only
    view = own_water_view(floors, alone)
    assert view["floor_choice"] is None
    assert view["floor_temperature"] is None


def test_the_page_s_view_tells_a_circuit_of_other_automation_s_mixer() -> None:
    for answer in (True, False, None):
        fan = other(has_mixer=answer)
        assert own_water_view(fan, with_fan(fan))["has_mixer"] is answer


# --- layouts at control's level through the settings --------------------------------------------


def living_floor(t: float, calls: set[str], outdoor: float = 5.0, **kw: Any) -> ControlInputs:
    """One step with the two rooms known; those in ``calls`` call."""
    rooms = ("climate.living", "climate.bath")
    kw.setdefault("vt_heat", bool(calls))
    return ControlInputs(
        now=t,
        enabled=True,
        flame=False,
        dhw=False,
        outdoor_sensor=outdoor,
        starts=(),
        zones=tuple(
            ZoneState(
                z,
                reported_at=t,
                heating_enabled=True,
                temperature=20.0,
                target=21.0,
                valve_open=0.6 if z in calls else 0.0,
            )
            for z in rooms
        ),
        **kw,
    )


def living_floor_steps(calls: set[str], outdoor: float = 5.0, **kw: Any) -> list[ControlInputs]:
    return [living_floor(0.0, calls, outdoor, **kw)]


def decisions_of(installation: Installation, steps: list[ControlInputs], **kw: Any):
    config = parse_control(OTGW, installation, None, **kw).loop.control
    state = ControlState()
    found = []
    for inputs in steps:
        state, decision = decide(state, inputs, config)
        found.append(decision)
    return config, found


def sp(decision) -> float | None:
    return None if decision.command is None else decision.command.setpoint


@pytest.mark.parametrize("layout", [2, 12, 13])
def test_two_circuits_fed_straight_from_the_boiler_each_row_of_the_table(layout: int) -> None:
    config, [floor_only] = decisions_of(ROOMY, living_floor_steps({"climate.bath"}))
    main_at_5 = config.curve.flow(5.0)
    assert 33.0 < main_at_5 < 50.0
    assert sp(floor_only) == 33.0  # its own water, no excess
    assert floor_only.water_source == WaterSource(WaterBasis.CALLING, ("floor",), ("climate.bath",))
    _config, [radiators] = decisions_of(ROOMY, living_floor_steps({"climate.living"}))
    assert sp(radiators) == pytest.approx(main_at_5)
    _config, [both] = decisions_of(ROOMY, living_floor_steps({"climate.living", "climate.bath"}))
    assert sp(both) == pytest.approx(main_at_5)
    _config, [nobody] = decisions_of(ROOMY, living_floor_steps(set()))
    assert sp(nobody) == pytest.approx(main_at_5)
    assert nobody.command is not None
    assert nobody.command.ch_enable is False
    assert nobody.water_source == WaterSource(WaterBasis.NOBODY)


def test_the_floor_s_highest_water_caps_the_radiators_in_frost_through_the_settings() -> None:
    config, [frost] = decisions_of(TWO, living_floor_steps({"climate.living"}, outdoor=-25.0))
    assert config.curve.flow(-25.0) > 40.0
    assert sp(frost) == 40.0
    assert Reason.LIMIT_CIRCUIT_MAX in frost.reasons


def test_the_hold_after_a_call_through_the_settings() -> None:
    """The floor calls once, VT keeps the boiler on: its water holds for 15 minutes, then the
    water waits at the main curve."""
    steps = [
        living_floor(i * MIN, {"climate.bath"} if i == 0 else set(), vt_heat=True)
        for i in range(30)
    ]
    config, decisions = decisions_of(ROOMY, steps)
    assert [sp(d) for d in decisions[:15]] == [33.0] * 15
    assert decisions[14].water_source == WaterSource(WaterBasis.HELD, ("floor",), ("climate.bath",))
    assert decisions[15].water_source == WaterSource(WaterBasis.NOBODY)
    assert sp(decisions[15]) == 34.0  # a rise by the user's ramp, 1 K a minute, towards the curve
    assert sp(decisions[-1]) == pytest.approx(config.curve.flow(5.0))


def test_a_floor_behind_a_fixed_valve_through_the_settings_gets_its_excess() -> None:
    valve = Circuit(
        "valve", CircuitControl.PASSIVE_FIXED, 40.0, water_choice=FIXED, water_temperature=28.0
    )
    placed = house(
        straight("rad", water_choice=MAIN),
        valve,
        zones=(LIVING, Zone("climate.bath", "valve", EmitterType.UNDERFLOOR)),
    )
    _config, [floor_only] = decisions_of(placed, living_floor_steps({"climate.bath"}))
    assert sp(floor_only) == 38.0  # 28 + the valve's first value, 10
    _config, [both] = decisions_of(
        placed, living_floor_steps({"climate.living", "climate.bath"}, outdoor=-5.0)
    )
    assert both.water_source is not None
    assert both.water_source.groups == (MAIN_GROUP,)


def test_a_circuit_of_other_automation_through_the_settings() -> None:
    fan = other(
        has_mixer=True, water_choice=FIXED, water_temperature=27.0, max_flow=50.0, needed=60.0
    )
    placed = house(
        straight("main", unmixed_underfloor=False, water_choice=MAIN),
        fan,
        zones=(Zone("climate.living", "main"), Zone("climate.bath", "fan")),
    )
    steps = living_floor_steps(set(), circuit_requests={"fan": True})
    _config, [asks] = decisions_of(placed, steps, requests=("fan",))
    assert asks.command is not None
    assert asks.command.ch_enable is True
    assert sp(asks) == 32.0  # 27 + 5; the need entered (60) counts no more
    read = living_floor_steps(set(), circuit_requests={"fan": True}, circuit_needs={"fan": 41.5})
    _config, [exact] = decisions_of(placed, read, requests=("fan",))
    assert sp(exact) == 41.5
    quiet = living_floor_steps(set(), circuit_requests={"fan": False})
    _config, [idle] = decisions_of(placed, quiet, requests=("fan",))
    assert idle.command is not None
    assert idle.command.ch_enable is False  # whether the boiler heats is not changed


def test_floor_rooms_on_a_shared_circuit_through_the_settings() -> None:
    one = shared(floor_choice=FIXED, floor_temperature=31.0)
    config, [alone] = decisions_of(one, living_floor_steps({"climate.bath"}))
    assert sp(alone) == 31.0
    _config, [both] = decisions_of(one, living_floor_steps({"climate.living", "climate.bath"}))
    assert sp(both) == pytest.approx(config.curve.flow(5.0))
    plain = shared()
    _config, [before] = decisions_of(plain, living_floor_steps({"climate.bath"}))
    assert sp(before) == pytest.approx(config.curve.flow(5.0))  # without the choice: as today
    assert before.water_source is None


def test_the_relay_path_sets_no_water_and_makes_no_groups() -> None:
    relay = {
        "write_path": "relay",
        "relay_entity": "switch.boiler_relay",
        "relay_is_separate_contact": True,
        "vt_boiler_helper": HELPER,
    }
    on_off = Installation(Boiler(BoilerClass.ON_OFF), TWO.circuits, TWO.zones)
    control = parse_control(relay, on_off, None)
    assert control.loop.control.own_water == ()
    assert control.loop.control.mixing == ()


# --- W32, the owner's decisions of 2026-12-24 (fixes after the critic) --------------------------


def test_floor_rooms_left_on_the_main_curve_beside_a_circuit_with_water_of_its_own_get_it() -> None:
    """The circuit has water of its own, its floor rooms the user left on the main curve: those
    rooms are the main curve's group, the others the circuit's."""
    left = shared(water_choice=FIXED, water_temperature=33.0, floor_choice=MAIN)
    config, [floor_alone] = decisions_of(left, living_floor_steps({"climate.bath"}))
    assert sp(floor_alone) == pytest.approx(config.curve.flow(5.0))  # not the circuit's 33 °C
    assert floor_alone.water_source is not None
    assert floor_alone.water_source.groups == (MAIN_GROUP,)
    assert floor_alone.water_source.rooms == ("climate.bath",)
    _config, [others] = decisions_of(left, living_floor_steps({"climate.living"}))
    assert sp(others) == 33.0  # the circuit's own water, for the rooms that are not the floor
    assert others.water_source is not None
    assert others.water_source.groups == ("circuit:main",)
    assert blockers_of(left) == []
    # Chosen the other way: the floor rooms take water of their own.
    both_own = shared(
        water_choice=FIXED, water_temperature=33.0, floor_choice=FIXED, floor_temperature=31.0
    )
    _config, [floor_own] = decisions_of(both_own, living_floor_steps({"climate.bath"}))
    assert sp(floor_own) == 31.0


def test_floor_rooms_left_on_the_main_curve_are_served_by_it_in_the_curve_s_rooms() -> None:
    left = shared(water_choice=FIXED, water_temperature=33.0, floor_choice=MAIN)
    control = control_of(left).loop.control
    assert control.elsewhere_zones == frozenset({"climate.bath"})
    plain = shared(water_choice=FIXED, water_temperature=33.0)  # no choice for the floor rooms
    assert control_of(plain).loop.control.elsewhere_zones == frozenset()


@pytest.mark.parametrize(
    ("raw", "ok"),
    [(20.0, True), (70.0, True), (90.0, True), (19.5, False), (90.5, False), (150.0, False)],
)
def test_a_fixed_water_of_other_automation_goes_to_90_degrees_as_its_need_did(
    raw: float, ok: bool
) -> None:
    item = {
        "control": "separate",
        "has_mixer": "yes",
        "water_choice": "fixed",
        "water_temperature": raw,
    }
    if ok:
        assert stored(item).water_temperature == raw
    else:
        with pytest.raises(ConfigError, match="invalid_circuit"):
            stored(item)


@pytest.mark.parametrize("control", ["unmixed_shared", "passive_fixed"])
@pytest.mark.parametrize(
    ("raw", "ok"), [(20.0, True), (70.0, True), (19.5, False), (70.5, False), (90.0, False)]
)
def test_a_fixed_water_of_any_other_kind_stays_between_20_and_70_degrees(
    control: str, raw: float, ok: bool
) -> None:
    item = {"control": control, "water_choice": "fixed", "water_temperature": raw}
    if control == "passive_fixed":
        item["fixed_temperature"] = 40
    if ok:
        assert stored(item).water_temperature == raw
    else:
        with pytest.raises(ConfigError, match="invalid_circuit"):
            stored(item)


@pytest.mark.parametrize("raw", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("control", ["separate", "unmixed_shared"])
def test_no_stored_fixed_water_that_is_not_finite_is_read(control: str, raw: float) -> None:
    item = {
        "control": control,
        "has_mixer": "yes",
        "water_choice": "fixed",
        "water_temperature": raw,
    }
    with pytest.raises(ConfigError, match="invalid_circuit"):
        stored(item)


def test_the_need_beyond_a_fixed_water_of_other_kinds_is_no_fixed_water_for_them() -> None:
    """A fixed water of 75 °C is possible for other automation, never for a straight circuit: the
    same number kept after the kind changed is refused for the kind that cannot have it."""
    other_kind = {"control": "separate", "has_mixer": "yes", "water_choice": "fixed"}
    assert stored(other_kind | {"water_temperature": 75.0}).water_temperature == 75.0
    with pytest.raises(ConfigError, match="invalid_circuit"):
        stored({**other_kind, "control": "unmixed_shared", "water_temperature": 75.0})


def test_without_a_floor_only_an_entered_highest_water_caps_the_boiler_never_the_default() -> None:
    """The default (70 °C) from a circuit that never entered one would cap the whole house, whose
    other circuits' highest water may be above it: left out, as before the questions."""
    radiators = straight("main", unmixed_underfloor=False, max_flow=80.0)
    no_floor = other(has_mixer=False, water_choice=MAIN, unmixed_underfloor=False)
    control = control_of(house(radiators, no_floor, zones=FAN_ZONES)).loop.control
    assert control.circuit_max == 80.0
    entered = replace(no_floor, max_flow=60.0)
    assert control_of(house(radiators, entered, zones=FAN_ZONES)).loop.control.circuit_max == 60.0
    # A floor (said yes) with no highest water entered is refused and takes the default meanwhile.
    floor = replace(no_floor, unmixed_underfloor=True, water_choice=FIXED, water_temperature=30.0)
    both = house(radiators, floor, zones=FAN_ZONES)
    assert control_of(both).loop.control.circuit_max == 70.0
    assert "underfloor_without_max_flow" in blockers_of(both)
    # Not answered (a stored mixer and water, no floor answer): control waits.
    unasked = replace(no_floor, unmixed_underfloor=None)
    assert "underfloor_not_answered" in blockers_of(house(radiators, unasked, zones=FAN_ZONES))


def test_the_mixer_answered_without_the_water_works_wholly_as_before_the_cap_included() -> None:
    radiators = straight("main", unmixed_underfloor=False, max_flow=80.0)
    half = other(has_mixer=False, max_flow=45.0, needed=50.0)
    installation = house(radiators, half, zones=FAN_ZONES)
    control = control_of(installation).loop.control
    assert control.circuit_max == 80.0  # its 45 °C caps nothing: it is not an unmixed circuit
    assert control.own_water == ()
    assert circuit_blockers(installation) == {}
    [automation] = control.other_automation
    assert (automation.grouped, automation.needed) == (False, 50.0)


# --- W55, "The fall's own rate": the stored ``fall_k_per_min`` -----------------------------------

VALVE = Circuit(
    "valve",
    CircuitControl.PASSIVE_FIXED,
    fixed_temperature=35.0,
    water_choice=OWN,
    water_slope=0.5,
)
WHERE_SHOWN = {
    "a floor circuit of its own water": TWO,
    "floor rooms on the shared circuit": shared(floor_choice=FIXED, floor_temperature=31.0),
    "a fixed valve of its own water": house(
        straight("rad", water_choice=MAIN),
        VALVE,
        zones=(LIVING, Zone("climate.bath", "valve", EmitterType.UNDERFLOOR)),
    ),
    # Another circuit's water: a circuit behind a mixing valve the plugin runs, beside the main
    # curve's radiators and nothing else of its own water.
    "a circuit behind a mixing valve the plugin runs": house(
        straight("rad", water_choice=MAIN),
        Circuit("mix", CircuitControl.MIXING_VALVE),
        zones=(LIVING, Zone("climate.bath", "mix", EmitterType.UNDERFLOOR)),
    ),
}
WHERE_HIDDEN = {
    "one water for the house": house(RADIATORS),
    "circuits the main curve serves": house(
        straight("main", unmixed_underfloor=False, max_flow=80.0),
        straight("rad", water_choice=MAIN, max_flow=80.0),
    ),
}


ENTITY = {
    "write_path": "entity",
    "setpoint_entity": "number.boiler_flow",
    "write_type": "held",
    "hand_back": "value",
    "hand_back_value": 50,
    "hand_back_value_effect": "own_control",
    "confirmed_entity": "sensor.boiler_flow_setpoint",
    "topology": "virtual",
    "ch_entity": "switch.ch_enable",
    "ch_write_type": "held",
    "curve": {"slope": 1.2},
    "vt_boiler_helper": HELPER,
}
SECOND_OVER_ESPHOME = house(
    straight("main", unmixed_underfloor=False, max_flow=80.0, water_choice=MAIN),
    Circuit("ch2", CircuitControl.THROUGH_BOILER, water_choice=FIXED, water_temperature=33.0),
    zones=(LIVING, Zone("climate.bath", "ch2", EmitterType.UNDERFLOOR)),
)


def fall_of(
    installation: Installation, stored_value: object, connection: str | None = None
) -> float | None:
    """The fall's rate control reads from ``installation`` with ``stored_value`` stored; a
    ``connection`` of the entity path (ESPHome, EMS-ESP) puts the data on that path."""
    data = (OTGW if connection is None else ENTITY) | {"fall_k_per_min": stored_value}
    options = parse_control(data, installation, None, connection=connection)
    return options.loop.control.fall_k_per_min


@pytest.mark.parametrize("where", list(WHERE_SHOWN))
@pytest.mark.parametrize("value", [0.1, 1, 4.5, 10.0])
def test_a_stored_fall_rate_is_read_where_the_setting_is_shown(where: str, value: float) -> None:
    assert fall_of(WHERE_SHOWN[where], value) == value


@pytest.mark.parametrize("where", list(WHERE_SHOWN))
@pytest.mark.parametrize("empty", [None, ""])
def test_an_empty_or_missing_fall_rate_is_none_which_is_the_ramp(where: str, empty: object) -> None:
    assert fall_of(WHERE_SHOWN[where], empty) is None
    assert parse_control(OTGW, WHERE_SHOWN[where], None).loop.control.fall_k_per_min is None


@pytest.mark.parametrize("where", list(WHERE_SHOWN))
@pytest.mark.parametrize(
    "wrong",
    [
        "fast",
        "4 K",
        True,
        False,
        math.nan,
        math.inf,
        -math.inf,
        0,
        0.0,
        -1.0,
        0.09,
        10.1,
        60,
        [4.0],
    ],
)
def test_a_stored_fall_rate_that_is_no_number_in_bounds_is_refused_where_shown(
    where: str, wrong: object
) -> None:
    """The ramp's own bounds, 0.1 to 10: the same refusal as every control number (PB-24)."""
    with pytest.raises(ValueError, match="fall_k_per_min"):
        fall_of(WHERE_SHOWN[where], wrong)


@pytest.mark.parametrize("where", list(WHERE_HIDDEN))
@pytest.mark.parametrize("value", [4.0, "fast", math.nan, 0, -1.0, 99.0, True])
def test_a_stored_fall_rate_where_the_setting_is_hidden_is_kept_unread_and_unjudged(
    where: str, value: object
) -> None:
    assert fall_of(WHERE_HIDDEN[where], value) is None  # no error, no value in force


@pytest.mark.parametrize("value", [4.0, "fast", math.nan, 0, -1.0, 99.0, True])
def test_a_stored_fall_rate_with_only_a_second_circuit_the_boiler_mixes_over_esphome_is_unread(
    value: object,
) -> None:
    """Its water is a value of its own, not the boiler's: no claim on the boiler's water to fall
    from, so the field is hidden and what is stored is neither read nor judged."""
    assert fall_of(SECOND_OVER_ESPHOME, value, "esphome") is None


@pytest.mark.parametrize("value", [0.1, 4.5, 10.0])
def test_the_same_second_circuit_over_ems_esp_is_a_mixed_circuit_and_reads_the_rate(
    value: float,
) -> None:
    assert fall_of(SECOND_OVER_ESPHOME, value, "ems_esp") == value
    with pytest.raises(ValueError, match="fall_k_per_min"):
        fall_of(SECOND_OVER_ESPHOME, 99.0, "ems_esp")


@pytest.mark.parametrize("value", [4.0, "fast", math.nan, 0, 99.0])
def test_a_stored_fall_rate_on_a_relay_is_kept_unread_and_unjudged(value: object) -> None:
    relay = {"write_path": "relay", "relay_entity": "switch.relay", "vt_boiler_helper": HELPER}
    options = parse_control(relay | {"fall_k_per_min": value}, TWO, None)
    assert options.loop.control.fall_k_per_min is None


def test_the_fall_rate_changes_nothing_else_the_control_reads() -> None:
    plain = parse_control(OTGW, TWO, None).loop.control
    given = parse_control(OTGW | {"fall_k_per_min": 4.0}, TWO, None).loop.control
    assert replace(given, fall_k_per_min=None) == plain
    assert given.ramp_k_per_min == plain.ramp_k_per_min
