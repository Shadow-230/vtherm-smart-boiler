"""W32, step 1b at control's level: what the controller tells of whose water a house has and whose
water it gives now, for what is judged from the past — and the comfort correction's "the curve is
too low" count, which runs only while the main curve's water is the one given.

A house with the main curve's water alone: one water, every count as before.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    CIRCUIT_NAMED_MAIN,
    CORRECTION_LIMIT_S,
    CORRECTION_MAX_K,
    ControlConfig,
    ControlMode,
    ControlState,
    house_waters,
    water_given,
)
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.water import WaterChoice, WaterGroup
from custom_components.vtherm_smart_boiler.core.water_source import (
    DEVICE_WATER,
    MAIN_GROUP,
    ONE_WATER,
    WaterBasis,
    WaterSource,
)

from .test_controller import CURVE, WATER, minutes, run, short

FLOOR = WaterGroup("floor", frozenset({"bath"}), WaterChoice.FIXED, 30.0, highest=40.0)
MIXED = MixingCircuit("mixed", maximum=40.0, fixed=28.0, zones=frozenset({"bath"}))


# --- whose water the house has -------------------------------------------------------------------


def test_a_house_without_water_of_its_own_has_one_water() -> None:
    config = ControlConfig(curve=CURVE, ramp_k_per_min=None)
    assert house_waters(config) == ONE_WATER
    assert not house_waters(config).several


def test_a_house_with_a_circuit_of_its_own_water_has_the_main_curve_and_the_circuit() -> None:
    config = ControlConfig(
        curve=CURVE,
        ramp_k_per_min=None,
        own_water=(FLOOR,),
        elsewhere_zones=frozenset({"living"}),
    )
    waters = house_waters(config)
    assert waters.several
    assert waters.groups == (MAIN_GROUP, "floor")
    assert waters.rooms == (frozenset({"living"}), frozenset({"bath"}))
    assert waters.rest == MAIN_GROUP
    assert waters.has("floor", "bath")
    assert waters.has(MAIN_GROUP, "living")
    assert waters.has(MAIN_GROUP, "elsewhere")  # a room no circuit lists: the main curve's


def test_a_mixed_circuit_is_a_water_of_its_own_too() -> None:
    config = ControlConfig(
        curve=CURVE, ramp_k_per_min=None, mixing=(MIXED,), elsewhere_zones=frozenset({"living"})
    )
    waters = house_waters(config)
    assert waters.groups == (MAIN_GROUP, "mixed")
    assert waters.has("mixed", "bath")
    assert not waters.has(MAIN_GROUP, "bath")


def test_a_house_whose_only_circuit_is_mixed_has_one_water_group_that_is_the_rest() -> None:
    """Every room is that circuit's: no main curve's group, so nothing "several"; the one group
    takes the rooms no group lists."""
    only = MixingCircuit("only", maximum=40.0, fixed=28.0, every_room=True)
    waters = house_waters(ControlConfig(curve=CURVE, ramp_k_per_min=None, mixing=(only,)))
    assert waters.groups == ("only",)
    assert not waters.several
    assert waters.rest == "only"


def test_a_circuit_named_main_is_not_the_main_curve() -> None:
    """Negative: a circuit the user called "main" is told apart from the main curve's group, so
    its hours are never taken for the main curve's."""
    circuit = MixingCircuit(MAIN_GROUP, maximum=40.0, fixed=28.0, zones=frozenset({"bath"}))
    config = ControlConfig(
        curve=CURVE, ramp_k_per_min=None, mixing=(circuit,), elsewhere_zones=frozenset({"living"})
    )
    waters = house_waters(config)
    assert waters.groups == (MAIN_GROUP, CIRCUIT_NAMED_MAIN)
    kept: Series = Series([(0.0, (CIRCUIT_NAMED_MAIN,))])
    assert not waters.given(kept, MAIN_GROUP, 0.0, 600.0)
    assert waters.given(kept, CIRCUIT_NAMED_MAIN, 0.0, 600.0)


def test_on_off_control_sets_no_water_so_the_house_has_one() -> None:
    """Negative: a relay's on/off control chooses no water, whatever circuits the settings
    list: nothing is kept per water."""
    config = ControlConfig(
        curve=CURVE,
        ramp_k_per_min=None,
        own_water=(FLOOR,),
        mixing=(MIXED,),
        on_off=True,
        elsewhere_zones=frozenset({"living"}),
    )
    assert house_waters(config) == ONE_WATER


# --- whose water it is now, as the history keeps it ----------------------------------------------


@pytest.mark.parametrize(
    "mode", [ControlMode.DISABLED, ControlMode.NOT_ALLOWED, ControlMode.HANDED_BACK]
)
def test_while_control_does_not_hold_the_boiler_the_water_is_the_device_s(
    mode: ControlMode,
) -> None:
    assert water_given(mode, None) == (DEVICE_WATER,)
    source = WaterSource(WaterBasis.CALLING, ("floor",), ("bath",))
    assert water_given(mode, source) == (DEVICE_WATER,)


@pytest.mark.parametrize(
    "mode",
    [
        ControlMode.WAITING_DATA,
        ControlMode.HEATING,
        ControlMode.IDLE,
        ControlMode.FALLBACK,
        ControlMode.BOILER_FAULT,
    ],
)
def test_while_control_holds_the_boiler_the_water_is_the_groups_that_set_it(
    mode: ControlMode,
) -> None:
    source = WaterSource(WaterBasis.CALLING, ("floor", MAIN_GROUP), ("bath", "living"))
    assert water_given(mode, source) == ("floor", MAIN_GROUP)
    assert water_given(mode, WaterSource(WaterBasis.HELD, ("floor",), ("bath",))) == ("floor",)


@pytest.mark.parametrize("mode", [ControlMode.HEATING, ControlMode.IDLE, ControlMode.WAITING_DATA])
def test_where_control_names_no_water_the_history_does_not_either(mode: ControlMode) -> None:
    """Without a decided water (no source): unknown — not the main curve's, not nobody's."""
    assert water_given(mode, None) is None


def test_nobody_calling_is_nobody_s_water_not_unknown() -> None:
    assert water_given(ControlMode.IDLE, WaterSource(WaterBasis.NOBODY)) == ()


# --- the correction's "curve too low" count -------------------------------------------------------

OWN = replace(
    WATER,
    own_water=(replace(FLOOR, zones=frozenset({"bath"}), fixed=50.0, highest=60.0),),
    elsewhere_zones=frozenset({"z"}),
    curve_zones=frozenset({"z"}),
)
COOL_FLOOR = replace(OWN, own_water=(FLOOR,))  # 30 °C: under the main curve's 35 °C at 5 °C
EDGE = replace(ControlState(), correction=CORRECTION_MAX_K)


def both(t: float) -> tuple[ZoneState, ...]:
    """The main curve's room short with its valve open, and the floor's room calling."""
    return (short(t), ZoneState("bath", 20.0, 21.0, True, reported_at=t, valve_open=0.6))


def main_alone(t: float) -> tuple[ZoneState, ...]:
    """The floor's room is warm and idle: only the main curve's room calls."""
    return (short(t), ZoneState("bath", 22.0, 21.0, True, reported_at=t, valve_open=0.0))


def test_the_curve_is_too_low_counts_while_the_main_curve_s_water_is_given() -> None:
    """The baseline: the correction at its edge, the room short, only the main curve calling —
    the timer runs to the warning, as in a house with one water."""
    state, decisions = run(minutes(0.0, 241, main_alone), OWN, EDGE)
    assert state.correction_limit_s >= CORRECTION_LIMIT_S
    assert decisions[-1].correction_at_limit


def test_the_count_stops_while_another_circuit_s_water_is_given() -> None:
    """The floor's water is the warmer one and sets the boiler's: the main curve's water is not
    the one given, so its "too low" is not counted, however short the room (the floor's own
    water is no evidence about the curve)."""
    state, decisions = run(minutes(0.0, 241, both), OWN, EDGE)
    assert decisions[-1].water_source is not None
    assert decisions[-1].water_source.groups == ("floor",)
    assert state.correction_limit_s == 0.0
    assert not any(d.correction_at_limit for d in decisions)


def test_the_count_goes_on_where_the_main_curve_gives_the_warmer_water() -> None:
    """Both call, the floor's water cooler: the main curve's water is the one given."""
    state, decisions = run(minutes(0.0, 241, both), COOL_FLOOR, EDGE)
    assert decisions[-1].water_source is not None
    assert MAIN_GROUP in decisions[-1].water_source.groups
    assert state.correction_limit_s >= CORRECTION_LIMIT_S
    assert decisions[-1].correction_at_limit


def test_only_the_hours_of_the_main_curve_s_water_are_counted() -> None:
    """Two hours on the floor's water (not counted), then the main curve's alone: the count is of
    the second spell — less the 15 minutes the floor's water is still held after its last call —,
    so after 2 h of it the warning (3 h) is not yet there."""
    first = minutes(0.0, 120, both)
    second = minutes(120 * 60.0, 120, main_alone)
    state, _ = run(first, OWN, EDGE)
    assert state.correction_limit_s == 0.0
    state, decisions = run(second, OWN, state)
    assert 0.0 < state.correction_limit_s < CORRECTION_LIMIT_S
    assert state.correction_limit_s == pytest.approx((120 - 15) * 60.0, abs=180.0)
    assert not decisions[-1].correction_at_limit


def test_a_house_with_one_water_counts_as_before() -> None:
    """The same steps in a house without a circuit of its own water: the timer runs."""
    state, decisions = run(minutes(0.0, 241, lambda t: (short(t),)), WATER, EDGE)
    assert state.correction_limit_s >= CORRECTION_LIMIT_S
    assert decisions[-1].correction_at_limit
    assert decisions[-1].water_source is None


def test_an_unknown_room_never_starts_the_count_on_the_floor_s_water() -> None:
    """Negative: with only the floor's room known and calling the main curve's room unknown
    (nothing reported), the main curve's water is not given and nothing is counted."""

    def floor_only(t: float) -> tuple[ZoneState, ...]:
        return (ZoneState("bath", 20.0, 21.0, True, reported_at=t, valve_open=0.6),)

    state, _ = run(minutes(0.0, 241, floor_only), OWN, EDGE)
    assert state.correction_limit_s == 0.0
