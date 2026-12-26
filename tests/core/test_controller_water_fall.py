"""W55, "The fall's own rate" (step 3b), at control's level (``core.controller.decide``): the
setpoint falls at ``ControlConfig.fall_k_per_min`` once a group that needed warmer water than the
target now neither calls nor is held — and only then. Everything else keeps the ramp: the curve's
fall, the correction, a need, a circuit without a group, a valve closed for safety, the last 2 K of
a rise. Empty (``None``) is the ramp's rate, so an update changes nothing.

Written from the plan, with the helpers of the other tests of water of their own: the radiators'
curve gives 35 °C at 5 °C outdoors and 25 °C at 15 °C, the floor (``bath``) holds 30 °C and its
highest water is 40 °C; a group's hold lasts 15 minutes after its last call, so the radiators
that called in minutes 0 to 4 give up their claim at step 19.
"""

from __future__ import annotations

import itertools
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlInputs,
    ControlMode,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit
from custom_components.vtherm_smart_boiler.core.water import Mixer, WaterChoice, WaterGroup

from .test_controller_own_water import (
    FLOOR_WATER,
    by_minute,
    config,
    run,
    setpoint,
    straight_floor,
)

HOLD_END = 19  # the radiators' last call is step 4; 15 minutes later the claim is over
RAMP = 1.0
NO_GROUP = OtherAutomation("fan", frozenset({"hall"}), requests=True)  # not answered for


def with_fall(base: ControlConfig, fall: float | None, ramp: float = RAMP, **kw) -> ControlConfig:
    return replace(base, ramp_k_per_min=ramp, fall_k_per_min=fall, **kw)


def floor_house(**kw) -> ControlConfig:
    """Radiators on the main curve (35 °C at 5 °C), a floor of its own water (30 °C)."""
    return config(straight_floor(), **kw)


def waiting_house(**kw) -> ControlConfig:
    """A circuit of 38 °C that nobody else needs: after it, the water waits at the curve's 35 °C."""
    return config(straight_floor(fixed=38.0, highest=45.0), **kw)


def values(decisions) -> list[float | None]:
    return [setpoint(d) for d in decisions]


def falling(start: float, rate: float, floor: float, count: int) -> list[float]:
    """``count`` setpoints falling from ``start`` by ``rate`` a step, never below ``floor``."""
    return [max(floor, start - rate * (k + 1)) for k in range(count)]


def tuned(steps: list[ControlInputs], **at: float) -> list[ControlInputs]:
    """The outdoor temperature from the step named on (``s10=15.0``: from step 10 on)."""
    result, outdoor = [], 5.0
    for i, s in enumerate(steps):
        outdoor = at.get(f"s{i}", outdoor)
        result.append(replace(s, outdoor_sensor=outdoor))
    return result


FAST = {"decision_interval_s": 60.0, "outdoor_time_constant_s": 1.0}  # a moved curve shows at once


def held_waiting(steps: list[ControlInputs]) -> list[ControlInputs]:
    """VT heats throughout: nobody calls but the water is held, as in the hold's own tests."""
    return [replace(s, vt_heat=True) for s in steps]


# --- the fall's rate ----------------------------------------------------------------------------


@pytest.mark.parametrize("fall", [0.1, 0.5, 4.0, 10.0])
def test_the_fall_to_the_floor_s_water_runs_at_its_own_rate(fall: float) -> None:
    """The ramp is 1 K a minute: a slower and a faster fall are told from it."""
    steps = by_minute(75, living=range(5), bath=range(75))
    _state, decisions = run(steps, with_fall(floor_house(), fall))
    assert values(decisions[:HOLD_END]) == pytest.approx([35.0] * HOLD_END)
    assert values(decisions[HOLD_END:]) == pytest.approx(falling(35.0, fall, FLOOR_WATER, 56))
    assert decisions[-1].mode is ControlMode.HEATING


@pytest.mark.parametrize("fall", [0.5, 4.0])
def test_the_fall_to_the_waiting_water_runs_at_its_own_rate(fall: float) -> None:
    steps = held_waiting(by_minute(40, bath=range(5)))
    _state, decisions = run(steps, with_fall(waiting_house(), fall))
    assert values(decisions[:HOLD_END]) == pytest.approx([38.0] * HOLD_END)
    assert values(decisions[HOLD_END:]) == pytest.approx(falling(38.0, fall, 35.0, 21))


def test_the_fall_goes_on_to_the_new_target_when_another_group_leaves_meanwhile() -> None:
    """A third circuit (33 °C) is held one step longer than the radiators: the fall aims first at
    its water, then at the floor's — one fall, at its rate, not two."""
    middle = straight_floor(group_id="mid", zones=frozenset({"hall"}), fixed=33.0)
    house = config(straight_floor(), middle)
    steps = by_minute(45, living=range(5), hall=range(6), bath=range(45))
    _state, decisions = run(steps, with_fall(house, 0.5))
    assert values(decisions[:HOLD_END]) == pytest.approx([35.0] * HOLD_END)
    assert values(decisions[HOLD_END:]) == pytest.approx(falling(35.0, 0.5, FLOOR_WATER, 26))


def test_the_fall_goes_on_to_the_new_target_when_the_curve_moves_meanwhile() -> None:
    steps = tuned(held_waiting(by_minute(50, bath=range(5))), s21=10.0)  # the curve: 35 to 30 °C
    _state, decisions = run(steps, with_fall(waiting_house(**FAST), 0.5))
    assert values(decisions[HOLD_END:]) == pytest.approx(falling(38.0, 0.5, 30.0, 31))


def test_the_fall_goes_on_to_the_new_target_when_a_circuit_without_a_group_asks_meanwhile() -> None:
    """The circuit (31 °C, no group) begins to ask at step 21: the water cannot go below it."""
    house = floor_house(other_automation=(NO_GROUP,))
    steps = [
        replace(s, circuit_requests={"fan": i >= 21}, circuit_needs={"fan": 31.0})
        for i, s in enumerate(by_minute(45, living=range(5), bath=range(45)))
    ]
    _state, decisions = run(steps, with_fall(house, 0.5))
    assert values(decisions[HOLD_END:]) == pytest.approx(falling(35.0, 0.5, 31.0, 26))


@pytest.mark.parametrize("fall", [0.5, 4.0])
def test_a_hold_that_ends_while_the_link_is_gone_falls_from_the_next_setpoint_decided(
    fall: float,
) -> None:
    gone = range(HOLD_END, HOLD_END + 3)
    steps = [
        replace(s, boiler_link=i not in gone)
        for i, s in enumerate(by_minute(32, living=range(5), bath=range(32)))
    ]
    _state, decisions = run(steps, with_fall(floor_house(), fall))
    assert values(decisions[HOLD_END : HOLD_END + 3]) == [None] * 3
    after = values(decisions[HOLD_END + 3 :])
    assert after == pytest.approx(falling(35.0, fall, FLOOR_WATER, len(after)))


# --- empty: as the ramp --------------------------------------------------------------------------


def test_the_fall_has_no_value_unless_it_is_given() -> None:
    assert ControlConfig(curve=floor_house().curve).fall_k_per_min is None


def scenarios() -> dict[str, tuple[ControlConfig, list[ControlInputs]]]:
    middle = straight_floor(group_id="mid", zones=frozenset({"hall"}), fixed=33.0)
    return {
        "floor": (floor_house(), by_minute(70, living=range(5), bath=range(70))),
        "waiting": (waiting_house(), held_waiting(by_minute(50, bath=range(5)))),
        "three": (
            config(straight_floor(), middle),
            by_minute(60, living=range(5), hall=range(6), bath=range(60)),
        ),
        "again": (floor_house(), by_minute(70, living={0, 1, 2, 3, 4, 22}, bath=range(70))),
    }


@pytest.mark.parametrize("ramp", [0.1, 1.0, 10.0])
@pytest.mark.parametrize("scenario", ["floor", "waiting", "three", "again"])
def test_an_empty_fall_is_the_ramp_s_rate_at_every_step(scenario: str, ramp: float) -> None:
    """Empty and the ramp's own value are one: the same setpoints and the same reasons."""
    base, steps = scenarios()[scenario]
    _s, empty = run(steps, with_fall(base, None, ramp))
    _s, same = run(steps, with_fall(base, ramp, ramp))
    assert [(setpoint(d), d.reasons) for d in empty] == [(setpoint(d), d.reasons) for d in same]


# --- what keeps the ramp -------------------------------------------------------------------------


@pytest.mark.parametrize("fall", [4.0, 10.0])
def test_the_curve_s_own_fall_keeps_the_ramp(fall: float) -> None:
    """The radiators call throughout: it is the curve that falls, 35 to 25 °C."""
    steps = tuned(by_minute(30, living=range(30)), s10=15.0)
    _state, decisions = run(steps, with_fall(config(), fall, **FAST))
    assert values(decisions[:10]) == pytest.approx([35.0] * 10)
    assert values(decisions[10:]) == pytest.approx(falling(35.0, RAMP, 25.0, 20))
    assert Reason.RAMP in decisions[10].reasons


def ask_steps(count: int, need, asks) -> list[ControlInputs]:
    """The floor calls throughout; the one without a group by ``asks(i)``, needing ``need(i)``."""
    return [
        replace(s, circuit_requests={"fan": asks(i)}, circuit_needs={"fan": need(i)})
        for i, s in enumerate(by_minute(count, bath=range(count)))
    ]


@pytest.mark.parametrize("fall", [4.0, 10.0])
def test_a_circuit_without_a_group_whose_need_falls_keeps_the_ramp(fall: float) -> None:
    steps = ask_steps(20, lambda i: 38.0 if i < 10 else 33.0, lambda i: True)
    _state, decisions = run(steps, with_fall(floor_house(other_automation=(NO_GROUP,)), fall))
    assert values(decisions) == pytest.approx([38.0] * 10 + falling(38.0, RAMP, 33.0, 10))


@pytest.mark.parametrize("fall", [4.0, 10.0])
def test_a_circuit_without_a_group_that_stops_asking_keeps_the_ramp(fall: float) -> None:
    """It has no hold and is no remembered group: its leaving is the ramp's fall."""
    steps = ask_steps(25, lambda i: 38.0, lambda i: i < 10)
    _state, decisions = run(steps, with_fall(floor_house(other_automation=(NO_GROUP,)), fall))
    assert values(decisions) == pytest.approx([38.0] * 10 + falling(38.0, RAMP, FLOOR_WATER, 15))
    assert Reason.RAMP in decisions[10].reasons


@pytest.mark.parametrize("fall", [4.0, 10.0])
def test_a_valve_closed_for_safety_while_its_hold_runs_keeps_the_ramp(fall: float) -> None:
    """The mixed floor (40 °C with its excess) stopped calling at step 4 and is held; at step 8 its
    valve closes for safety: its claim goes, the water falls to the radiators' 35 °C by the ramp."""
    mixed = MixingCircuit("floor", maximum=45.0, fixed=35.0, zones=frozenset({"bath"}))
    house = with_fall(
        ControlConfig(
            curve=floor_house().curve,
            mixing=(mixed,),
            elsewhere_zones=frozenset({"living"}),
            curve_zones=frozenset({"living"}),
        ),
        fall,
    )
    steps = [
        replace(s, mixing_closed=frozenset({"floor"}) if i >= 8 else frozenset())
        for i, s in enumerate(by_minute(25, living=range(25), bath=range(5)))
    ]
    _state, decisions = run(steps, house)
    assert values(decisions[:8]) == pytest.approx([40.0] * 8)
    assert values(decisions[8:]) == pytest.approx(falling(40.0, RAMP, 35.0, 17))


@pytest.mark.parametrize("fall", [4.0, 10.0])
def test_a_cooler_group_leaving_during_the_ramp_s_fall_changes_nothing(fall: float) -> None:
    """The curve falls from step 6 at 0.5 K a minute (35 to 25 °C); at step 19 the floor (25 °C,
    not above the target) gives up its hold: no new fall, the ramp goes on."""
    cool = config(straight_floor(fixed=25.0))
    steps = tuned(by_minute(40, living=range(40), bath=range(5)), s6=15.0)
    _state, decisions = run(steps, with_fall(cool, fall, ramp=0.5, **FAST))
    assert values(decisions[6:]) == pytest.approx(falling(35.0, 0.5, 25.0, 34))


@pytest.mark.parametrize("fall", [4.0, 10.0])
def test_a_rise_keeps_the_ramp_for_its_last_two_degrees(fall: float) -> None:
    """The radiators (35 °C) join the floor (30 °C) at step 10: up at once to 2 K below their
    water, the rest at 1 K a minute — the fall's rate has no say in a rise."""
    steps = by_minute(20, living=range(10, 20), bath=range(20))
    _state, decisions = run(steps, with_fall(floor_house(), fall))
    seen = values(decisions)
    assert seen[:10] == pytest.approx([FLOOR_WATER] * 10)
    assert 33.0 <= seen[10] <= 34.0
    assert all(-1e-9 <= b - a <= 1.0 + 1e-9 for a, b in itertools.pairwise(seen[10:]))
    assert seen[13:] == pytest.approx([35.0] * 7)


@pytest.mark.parametrize("fall", [4.0, 10.0])
def test_a_cap_that_is_lifted_is_a_rise_by_the_ramp(fall: float) -> None:
    """Frost: the curve asks 55 °C, a valve that does not close caps it at 40 °C until step 10."""
    steps = [
        replace(s, outdoor_sensor=-15.0, mixing_capped={"valve": 40.0} if i < 10 else {})
        for i, s in enumerate(by_minute(30, living=range(30)))
    ]
    _state, decisions = run(steps, with_fall(config(), fall, **FAST))
    assert values(decisions[:10]) == pytest.approx([40.0] * 10)
    assert values(decisions[10:25]) == pytest.approx([40.0 + RAMP * (k + 1) for k in range(15)])


# --- where it ends -------------------------------------------------------------------------------


def test_after_the_fall_reached_its_target_the_curve_falls_by_the_ramp() -> None:
    steps = tuned(held_waiting(by_minute(45, bath=range(5))), s25=15.0)  # 35 to 25 °C
    _state, decisions = run(steps, with_fall(waiting_house(**FAST), 4.0))
    assert values(decisions[HOLD_END:25]) == pytest.approx([35.0] * 6)  # reached at once
    assert values(decisions[25:]) == pytest.approx(falling(35.0, RAMP, 25.0, 20))


def test_the_warmer_group_calling_again_half_way_steps_up_and_its_next_fall_is_at_the_rate() -> (
    None
):
    steps = by_minute(60, living={0, 1, 2, 3, 4, 22}, bath=range(60))
    _state, decisions = run(steps, with_fall(floor_house(), 0.5))
    seen = values(decisions)
    assert seen[HOLD_END : HOLD_END + 3] == pytest.approx([34.5, 34.0, 33.5])
    back = seen[22:37]
    assert back[0] >= 33.5  # never lower than it was
    assert all(b >= a - 1e-9 for a, b in itertools.pairwise(back))
    assert back[2:] == pytest.approx([35.0] * 13)  # the whole of what fell, in two steps at most
    assert seen[37:] == pytest.approx(falling(35.0, 0.5, FLOOR_WATER, 23))  # 22 + 15: its own hold


def test_a_call_after_a_pause_ends_the_fall_and_starts_at_the_target_at_once() -> None:
    """The water falls from 38 °C to the waiting 35 °C; the circuit calls again at step 23 after
    the pause: the start is the target itself, no ramp, no fall; its next fall is at the rate."""
    steps = held_waiting(by_minute(50, bath={0, 1, 2, 3, 4, 23}))
    _state, decisions = run(steps, with_fall(waiting_house(), 0.5))
    assert values(decisions[HOLD_END:23]) == pytest.approx(falling(38.0, 0.5, 35.0, 4))
    assert setpoint(decisions[23]) == 38.0
    assert Reason.RAMP not in decisions[23].reasons
    assert values(decisions[23:38]) == pytest.approx([38.0] * 15)
    assert values(decisions[38:]) == pytest.approx(falling(38.0, 0.5, 35.0, 12))


@pytest.mark.parametrize(
    "interruption",
    [{"boiler_fault": True}, {"enabled": False}, {"blockers": ("no_flame_signal",)}],
    ids=["fault", "control off", "hand-back"],
)
def test_a_fault_control_off_and_a_hand_back_end_the_fall_as_without_the_setting(
    interruption: dict,
) -> None:
    """Half-way (step 22, 33.5 °C) control stops for a step: the next setpoint is the target, 30
    °C, and from there the run is the same whatever the fall's rate."""
    steps = by_minute(35, living=range(5), bath=range(35))
    steps[22] = replace(steps[22], **interruption)
    _s, fallen = run(steps, with_fall(floor_house(), 0.5))
    _s, plain = run(steps, with_fall(floor_house(), None))
    assert values(fallen[: HOLD_END + 3]) == pytest.approx([35.0] * HOLD_END + [34.5, 34.0, 33.5])
    assert values(fallen[23:]) == pytest.approx([FLOOR_WATER] * 12)
    assert values(fallen[23:]) == values(plain[23:])


def test_a_cap_that_applies_at_once_ends_the_fall() -> None:
    """At step 22, half-way (33.5 °C), a valve that does not close caps the boiler at 32 °C: the
    setpoint goes to the target at once, as it did before the fall had a rate."""
    steps = [
        replace(s, mixing_capped={"valve": 32.0} if i >= 22 else {})
        for i, s in enumerate(by_minute(30, living=range(5), bath=range(30)))
    ]
    _state, decisions = run(steps, with_fall(floor_house(), 0.5))
    assert setpoint(decisions[21]) == pytest.approx(33.5)
    assert values(decisions[22:]) == pytest.approx([FLOOR_WATER] * 8)


def test_a_mixed_circuit_that_stops_calling_falls_at_the_rate_too() -> None:
    """The rule needs no kind of group: a mixed circuit (33 °C and its excess) is one too."""
    mixed = WaterGroup(
        group_id="fan",
        zones=frozenset({"hall"}),
        choice=WaterChoice.FIXED,
        fixed=33.0,
        mixer=Mixer.MOTOR,
        excess=5.0,
        highest=60.0,
    )  # its need: 38 °C
    house = config(straight_floor(), mixed)
    steps = by_minute(45, hall=range(5), bath=range(45))
    _state, decisions = run(steps, with_fall(house, 0.5))
    assert values(decisions[:HOLD_END]) == pytest.approx([38.0] * HOLD_END)
    assert values(decisions[HOLD_END:]) == pytest.approx(falling(38.0, 0.5, FLOOR_WATER, 26))
    _state, plain = run(steps, with_fall(house, None))
    assert values(plain[HOLD_END:]) == pytest.approx(falling(38.0, RAMP, FLOOR_WATER, 26))


def plugin_mixed_house(fall: float | None, ramp: float = RAMP) -> ControlConfig:
    """The radiators on the main curve (35 °C at 5 °C outdoors) and a floor behind a mixing valve
    the plugin runs (35 °C of its own and the excess of 5 K: its need is 40 °C)."""
    mixed = MixingCircuit("floor", maximum=45.0, fixed=35.0, zones=frozenset({"bath"}))
    base = ControlConfig(
        curve=floor_house().curve,
        mixing=(mixed,),
        elsewhere_zones=frozenset({"living"}),
        curve_zones=frozenset({"living"}),
    )
    return with_fall(base, fall, ramp)


@pytest.mark.parametrize("fall", [0.5, 4.0])
def test_a_circuit_behind_a_valve_the_plugin_runs_that_stops_calling_falls_at_the_rate(
    fall: float,
) -> None:
    """It is the warmer one (40 °C against the radiators' 35 °C): when its hold ends the water
    falls at ``fall_k_per_min`` — the ramp is 1 K a minute, so a slower and a faster fall are told
    from it — and not before."""
    steps = by_minute(45, living=range(45), bath=range(5))
    _state, decisions = run(steps, plugin_mixed_house(fall))
    seen = values(decisions)
    assert seen[:HOLD_END] == pytest.approx([40.0] * HOLD_END)
    assert seen[HOLD_END:] == pytest.approx(falling(40.0, fall, 35.0, 45 - HOLD_END))


@pytest.mark.parametrize("ramp", [0.5, 1.0, 2.0])
def test_the_same_fall_with_the_rate_empty_goes_at_the_ramp(ramp: float) -> None:
    steps = by_minute(45, living=range(45), bath=range(5))
    _state, decisions = run(steps, plugin_mixed_house(None, ramp))
    seen = values(decisions)
    assert seen[:HOLD_END] == pytest.approx([40.0] * HOLD_END)
    assert seen[HOLD_END:] == pytest.approx(falling(40.0, ramp, 35.0, 45 - HOLD_END))
    _state, same = run(steps, plugin_mixed_house(ramp, ramp))  # empty is the ramp's own value
    assert values(same) == pytest.approx(seen)


def test_a_circuit_without_a_group_still_asking_sets_the_end_of_a_groups_fall() -> None:
    """A circuit without a group asks all along while the radiators' hold ends: its need (36 °C)
    is the target; the setpoint falls from 40 to it at the fall's rate, and stays."""
    house = floor_house(other_automation=(NO_GROUP,))
    steps = [
        replace(s, circuit_requests={"fan": True}, circuit_needs={"fan": 36.0})
        for s in by_minute(35, living=range(5), bath=range(35))
    ]
    steps = tuned(steps, s0=0.0)  # the curve: 40 °C, the floor's highest water, while they claim
    _state, decisions = run(steps, with_fall(house, 0.5))
    assert values(decisions[:HOLD_END]) == pytest.approx([40.0] * HOLD_END)
    assert values(decisions[HOLD_END:]) == pytest.approx(falling(40.0, 0.5, 36.0, 16))
