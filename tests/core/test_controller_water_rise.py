"""W55, at control's level (``core.controller.decide``): the boiler's water rises at once when a
group that claims the boiler's water begins to call — to 2 K under its need in that very step, the
rest by the ramp — and by the ramp alone for everything else. Falls stay at the ramp, after the
hold.
Written from the plan ("The rule", the case table and "Tests"), not from the code.

The houses and the helpers are ``test_controller_own_water``'s: ``living`` on the radiators' curve
(``CURVE.flow(outdoor)``: 35 °C at 5 °C outdoors, one more kelvin for each kelvin colder), ``bath``
the floor on a circuit fed straight from the boiler with 30 °C of its own, ``hall`` a third circuit.
Steps come every minute. What is read is the setpoint commanded, never a private field.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import pairwise

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.water import Mixer
from custom_components.vtherm_smart_boiler.core.zone_watch import RECOGNITION_S

from .test_controller_own_water import (
    CURVE,
    FLOOR_CONFIG,
    FLOOR_WATER,
    MAIN_AT_5,
    MIN,
    ROOMS,
    ask,
    by_minute,
    config,
    fan_config,
    fan_group,
    heating,
    room,
    run,
    setpoint,
    step,
    stopped,
    straight_floor,
    valve,
)
from .test_controller_second_circuit import ESPHOME, second

EPS = 1e-6
HOLD_MIN = 15  # the hold after a group's last call, minutes (R5.1)
JOIN = 10  # the minute the group under test begins to call


def floor_house(rate: float | None = 1.0, **kw) -> ControlConfig:
    """The radiators on the main curve, the floor straight from the boiler with 30 °C and room
    to be sent warmer water (highest 70 °C); the ramp at ``rate`` K a minute."""
    water = kw.pop("floor_water", FLOOR_WATER)
    highest = kw.pop("floor_highest", 70.0)
    return replace(config(straight_floor(fixed=water, highest=highest)), ramp_k_per_min=rate, **kw)


def joined(last: float, need: float, rate: float, count: int) -> list[float]:
    """The setpoints of ``count`` steps from the one a group begins to call in, one a minute: up at
    once to 2 K under its ``need`` where that is further than 2 K from ``last``, the rest by the
    ramp; a difference of 2 K and less goes by the ramp alone."""
    out: list[float] = []
    if need - last <= 2.0 + EPS:
        value = last
    else:
        value = need - 2.0
        out.append(value)
    while len(out) < count:
        value = min(need, value + rate)
        out.append(value)
    return out


def trace(cfg: ControlConfig, count: int, outdoor: float | None = 5.0, **calls) -> Sequence:
    """``count`` steps a minute: each room named calls in the minutes given (``bath=range(9)``)."""
    steps = [replace(s, outdoor_sensor=outdoor) for s in by_minute(count, **calls)]
    return run(steps, cfg)[1]


def values(decisions: Iterable[ControlDecision]) -> list[float | None]:
    return [setpoint(d) for d in decisions]


def rises(series: Sequence[float | None]) -> list[float]:
    return [b - a for a, b in pairwise(series) if a is not None and b is not None]


def run_up_down(series: Sequence[float]) -> list[tuple[int, float]]:
    """The runs of a series — (the step a run began at, its signed change): a row of changes in
    one direction, flat steps left out."""
    runs: list[list[float]] = []  # [start index, total]
    previous = 0.0
    for i, change in enumerate(rises(series)):
        if abs(change) < EPS:
            continue
        if runs and previous * change > 0:
            runs[-1][1] += change
        else:
            runs.append([float(i), change])
        previous = change
    return [(int(start), total) for start, total in runs]


# --- the step: who is new ------------------------------------------------------------------------


@pytest.mark.parametrize("rate", [0.1, 0.5, 1.0, 10.0])
@pytest.mark.parametrize("outdoor", [-6.0, -10.0, -15.0], ids=["16K", "20K", "25K"])
def test_radiators_joining_a_floor_that_calls_take_2_k_under_their_water_in_that_step(
    rate: float, outdoor: float
) -> None:
    need = CURVE.flow(outdoor)
    count = int(2 / rate) + 4
    total = JOIN + count
    decisions = trace(
        floor_house(rate), total, outdoor, bath=range(total), living=range(JOIN, total)
    )
    series = values(decisions)
    assert series[:JOIN] == [FLOOR_WATER] * JOIN
    assert series[JOIN:] == pytest.approx(joined(FLOOR_WATER, need, rate, count))
    assert series[JOIN] == need - 2.0  # in that very step, whatever the ramp
    assert max(s for s in series if s is not None) <= need + EPS
    # the ramp is told for the last 2 K only
    for decision, value in zip(decisions[JOIN:], series[JOIN:], strict=True):
        assert (Reason.RAMP in decision.reasons) == (value < need - EPS)
    assert all(Reason.RAMP not in d.reasons for d in decisions[:JOIN])


@pytest.mark.parametrize("rate", [0.5, 1.0])
@pytest.mark.parametrize("floor_water", [33.0, 34.0, 34.5, 35.0], ids=["2K", "1K", "0.5K", "0K"])
def test_a_difference_of_2_k_and_less_goes_by_the_ramp_alone(
    rate: float, floor_water: float
) -> None:
    decisions = trace(
        floor_house(rate, floor_water=floor_water), 18, bath=range(18), living=range(JOIN, 18)
    )
    series = values(decisions)
    assert series[:JOIN] == [floor_water] * JOIN
    assert series[JOIN:] == pytest.approx(joined(floor_water, MAIN_AT_5, rate, 8))
    assert series[JOIN] == pytest.approx(min(MAIN_AT_5, floor_water + rate))  # one step of ramp


@pytest.mark.parametrize("floor_water", [30.0, 34.9, 26.0])
def test_a_group_that_needs_cooler_water_joining_changes_nothing(floor_water: float) -> None:
    """The floor joins the radiators: the water stays the radiators'; a fall waits for the hold."""
    decisions = trace(
        floor_house(1.0, floor_water=floor_water), 25, living=range(25), bath=range(JOIN, 25)
    )
    assert values(decisions) == pytest.approx([MAIN_AT_5] * 25)
    assert all(Reason.RAMP not in d.reasons for d in decisions)


def test_the_outdoor_temperature_falling_with_both_calling_goes_by_the_ramp() -> None:
    steps = [
        replace(s, outdoor_sensor=5.0 if i < JOIN else -15.0)
        for i, s in enumerate(by_minute(60, bath=range(60), living=range(60)))
    ]
    series = values(run(steps, floor_house(1.0))[1])
    assert series[:JOIN] == pytest.approx([MAIN_AT_5] * JOIN)
    changes = rises(series)
    assert max(changes) <= 1.0 + EPS  # a degree a minute at most
    assert max(changes) > 0.0
    assert min(changes) >= -EPS  # nobody leaves: nothing falls
    assert series[-1] > MAIN_AT_5 + 5.0


# --- the hold -----------------------------------------------------------------------------------


def test_a_call_again_within_the_hold_changes_nothing() -> None:
    """The radiators' last call is minute 4; they call again 14 minutes later: never gone."""
    again = [*range(5), *range(18, 22)]
    decisions = trace(floor_house(1.0), 30, bath=range(30), living=again)
    assert values(decisions) == pytest.approx([MAIN_AT_5] * 30)
    assert all(Reason.RAMP not in d.reasons for d in decisions)


@pytest.mark.parametrize("fell", [1, 2, 3, 5, 8])
def test_a_call_again_after_the_hold_goes_back_up_by_what_fell(fell: int) -> None:
    """The radiators' last call is minute 4, their hold over at 19: the water falls 1 K a minute
    towards the floor's 30 °C. A call again after ``fell`` minutes of it comes back at once."""
    again = 19 + fell
    total = again + 8
    series = values(
        trace(floor_house(1.0), total, bath=range(total), living=[*range(5), *range(again, total)])
    )
    assert series[18] == pytest.approx(MAIN_AT_5)  # still held
    last = max(FLOOR_WATER, MAIN_AT_5 - fell)
    assert series[again - 1] == pytest.approx(last)  # exactly what fell, never below the floor's
    assert series[again:] == pytest.approx(joined(last, MAIN_AT_5, 1.0, 8))


def test_one_minute_of_a_call_is_held_and_then_the_water_falls_slowly() -> None:
    series = values(trace(floor_house(1.0), 40, bath=range(40), living={JOIN}))
    assert series[JOIN : JOIN + 3] == pytest.approx(joined(FLOOR_WATER, MAIN_AT_5, 1.0, 3))
    assert series[JOIN + 2 : JOIN + HOLD_MIN] == pytest.approx([MAIN_AT_5] * (HOLD_MIN - 2))
    after_hold = JOIN + HOLD_MIN
    assert series[after_hold : after_hold + 6] == pytest.approx([34, 33, 32, 31, 30, 30])


# --- short calls in turn ------------------------------------------------------------------------


def test_radiators_5_minutes_on_10_off_for_3_hours_rise_once_and_never_fall() -> None:
    total = 3 * 60 + JOIN
    on = [m for m in range(JOIN, total) if (m - JOIN) % 15 < 5]
    series = values(trace(floor_house(1.0), total, bath=range(total), living=on))
    assert series[:JOIN] == [FLOOR_WATER] * JOIN
    assert series[JOIN : JOIN + 3] == pytest.approx(joined(FLOOR_WATER, MAIN_AT_5, 1.0, 3))
    assert series[JOIN + 2 :] == pytest.approx([MAIN_AT_5] * (total - JOIN - 2))


@pytest.mark.parametrize("period", [21, 61], ids=["1_on_20_off", "1_on_60_off"])
@pytest.mark.parametrize(
    ("outdoor", "rate"),
    [(-6.0, 1.0), (-10.0, 1.0), (-15.0, 1.0), (-6.0, 0.5)],
    ids=["16K", "20K", "25K", "16K_at_0.5"],
)
def test_short_calls_far_apart_never_swing_more_than_they_fell(
    period: int, outdoor: float, rate: float
) -> None:
    need = CURVE.flow(outdoor)
    total = JOIN + 8 * period
    on = range(JOIN, total, period)
    series = values(trace(floor_house(rate), total, outdoor, bath=range(total), living=on))
    assert max(s for s in series if s is not None) <= need + EPS  # never above the caps
    runs = run_up_down([s for s in series if s is not None])
    for (_, before), (_, after) in pairwise(runs):
        if after > 0:  # each rise no larger than the fall before it
            assert after <= -before + EPS
    full = [start for start, change in runs if change >= need - FLOOR_WATER - 1.0]
    full_swing_apart = HOLD_MIN + (need - FLOOR_WATER) / rate  # the hold and the whole fall
    assert all(b - a >= full_swing_apart - 1.0 for a, b in pairwise(full))
    if period < full_swing_apart:
        assert len(full) == 1  # the calls come too soon for the water to fall all the way


# --- the caps -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("house", "outdoor", "cap"),
    [
        (replace(FLOOR_CONFIG, ramp_k_per_min=1.0), -15.0, 40.0),  # the floor's highest water
        (replace(FLOOR_CONFIG, ramp_k_per_min=1.0), 0.0, 40.0),  # the need is exactly that
        (replace(FLOOR_CONFIG, ramp_k_per_min=1.0, boiler_max=38.0), -15.0, 38.0),
    ],
    ids=["above_the_floors_highest", "equal_to_it", "boiler_maximum_lower_still"],
)
def test_every_cap_holds_in_the_step_and_the_setpoint_ends_on_the_lowest(
    house: ControlConfig, outdoor: float, cap: float
) -> None:
    decisions = trace(house, 20, None, bath=range(20), living=range(JOIN, 20))
    series = values(decisions)
    assert series[JOIN:] == pytest.approx(joined(FLOOR_WATER, cap, 1.0, 10))
    assert max(s for s in series if s is not None) <= cap  # no step above it
    assert series[-1] == cap  # ends there, exactly


def test_a_valve_that_does_not_close_caps_the_water_while_a_group_joins() -> None:
    """The floor's circuit is mixed and its valve does not close: the boiler's water is capped at
    its maximum 40 °C, whoever calls, in the step of the radiators' join too."""
    mixed = straight_floor(group_id="mix", fixed=30.0, mixer=Mixer.MOTOR, excess=5.0, highest=40.0)
    house = replace(config(mixed), ramp_k_per_min=1.0)
    steps = [
        replace(s, outdoor_sensor=-15.0, mixing_capped={"mix": 40.0})
        for s in by_minute(20, bath=range(20), living=range(JOIN, 20))
    ]
    series = values(run(steps, house)[1])
    assert series[0] == 35.0  # 30 + the excess, alone
    assert max(s for s in series if s is not None) <= 40.0
    assert series[JOIN:] == pytest.approx(joined(35.0, 40.0, 1.0, 10))


# --- each kind of group -------------------------------------------------------------------------

MOTOR = straight_floor(
    group_id="mix", zones=frozenset({"bath"}), fixed=38.0, mixer=Mixer.MOTOR, highest=60.0
)  # 38 + 5 = 43
FIXED_VALVE = valve(fixed=34.0, excess=10.0, highest=45.0)  # 34 + 10 = 44


def other_automation_joins(
    need: float | None, **group
) -> tuple[ControlConfig, list[ControlInputs]]:
    steps = [
        replace(s, **ask(circuit_requests={"fan": i >= JOIN}, circuit_needs={"fan": need}))
        for i, s in enumerate(by_minute(20, living=range(20)))
    ]
    return fan_config(fan_group(**group)), steps


@pytest.mark.parametrize(
    ("kind", "need"),
    [("motor", 43.0), ("fixed_valve", 44.0), ("fan_with_need", 47.5), ("fan_without_need", 50.0)],
)
def test_every_kind_of_group_joins_the_radiators_at_once_to_its_water_and_excess(
    kind: str, need: float
) -> None:
    if kind == "motor":
        house, steps = config(MOTOR), by_minute(20, living=range(20), bath=range(JOIN, 20))
    elif kind == "fixed_valve":
        house, steps = config(FIXED_VALVE), by_minute(20, living=range(20), bath=range(JOIN, 20))
    elif kind == "fan_with_need":
        house, steps = other_automation_joins(47.5)
    else:
        house, steps = other_automation_joins(None, fixed=45.0)
    series = values(run(steps, replace(house, ramp_k_per_min=1.0))[1])
    assert series[:JOIN] == pytest.approx([MAIN_AT_5] * JOIN)
    assert series[JOIN:] == pytest.approx(joined(MAIN_AT_5, need, 1.0, 10))


def test_two_groups_joining_in_one_step_go_to_the_higher() -> None:
    tub = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=40.0, highest=70.0)
    house = replace(config(straight_floor(highest=70.0), tub), ramp_k_per_min=1.0)
    steps = by_minute(20, bath=range(20), living=range(JOIN, 20), hall=range(JOIN, 20))
    series = values(run(steps, house)[1])
    assert series[:JOIN] == [FLOOR_WATER] * JOIN
    assert series[JOIN:] == pytest.approx(joined(FLOOR_WATER, 40.0, 1.0, 10))  # the tub's, not 35


def test_three_groups_one_after_the_other_each_comes_at_once() -> None:
    tub = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=44.0, highest=70.0)
    house = replace(config(straight_floor(highest=70.0), tub), ramp_k_per_min=1.0)
    series = values(
        run(by_minute(40, bath=range(40), living=range(10, 40), hall=range(25, 40)), house)[1]
    )
    assert series[10:15] == pytest.approx(joined(FLOOR_WATER, MAIN_AT_5, 1.0, 5))
    assert series[24] == pytest.approx(MAIN_AT_5)
    assert series[25:30] == pytest.approx(joined(MAIN_AT_5, 44.0, 1.0, 5))


def test_a_group_joining_during_a_slow_rise_that_needs_less_than_the_target_goes_at_once() -> None:
    """The curve is raised at minute 5: the water climbs 1 K a minute to 54 °C. At minute 10 the
    tub, which needs 48 °C, joins: at once to 46, then the ramp on."""
    tub = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=48.0, highest=70.0)
    house = replace(config(straight_floor(highest=70.0), tub), ramp_k_per_min=1.0)
    hotter = replace(house, curve=replace(CURVE, design_flow=100.0))  # 54.3 at 5 °C outdoors
    steps = by_minute(30, bath=range(30), living=range(30), hall=range(10, 30))
    state, before = run(steps[:5], house)
    _state, after = run(steps[5:], hotter, state)
    series = values([*before, *after])
    assert series[:5] == pytest.approx([MAIN_AT_5] * 5)
    assert series[9] == pytest.approx(MAIN_AT_5 + 5.0)  # climbing 1 K a minute from minute 5
    assert series[10:14] == pytest.approx([46.0, 47.0, 48.0, 49.0])  # at once to the tub's need
    assert max(rises(series[11:])) <= 1.0 + EPS


# --- a second circuit the boiler mixes ----------------------------------------------------------


def test_over_esphome_circuit_2_joining_changes_nothing_on_circuit_1() -> None:
    steps = [
        replace(s, vt_heat=True) for s in by_minute(30, living=range(30), bath=range(JOIN, 30))
    ]
    _state, decisions = run(steps, replace(ESPHOME, ramp_k_per_min=1.0))
    assert values(decisions) == pytest.approx([MAIN_AT_5] * 30)
    assert all(Reason.RAMP not in d.reasons for d in decisions)
    assert decisions[-1].second is not None
    assert decisions[-1].second.claims is True  # circuit 2 heats, on circuit 1's water as before


def test_over_ems_esp_circuit_2_joining_is_a_mixed_circuit() -> None:
    house = replace(config(second(False, fixed=45.0, highest=70.0)), ramp_k_per_min=1.0)
    steps = [
        replace(s, vt_heat=True) for s in by_minute(25, living=range(25), bath=range(JOIN, 25))
    ]
    series = values(run(steps, house)[1])
    assert series[:JOIN] == pytest.approx([MAIN_AT_5] * JOIN)
    assert series[JOIN:] == pytest.approx(joined(MAIN_AT_5, 50.0, 1.0, 15))  # 45 + the excess


# --- a circuit of other automation without a group: the ramp (W55-Q2, a) --------------------------


def test_a_circuit_not_yet_answered_for_beginning_to_ask_goes_by_the_ramp() -> None:
    old = OtherAutomation("fan", frozenset({"hall"}), True, needed=38.0)  # no group
    house = replace(config(straight_floor()), other_automation=(old,), ramp_k_per_min=1.0)
    steps = [
        replace(s, circuit_requests={"fan": i >= JOIN})
        for i, s in enumerate(by_minute(25, bath=range(25)))
    ]
    series = values(run(steps, house)[1])
    assert series[:JOIN] == [FLOOR_WATER] * JOIN
    assert series[JOIN : JOIN + 8] == pytest.approx(
        [31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0]
    )
    assert series[-1] == 38.0


def test_a_group_beginning_beside_a_circuit_without_a_group_that_asks_comes_at_once() -> None:
    """The floor calls beside the unanswered circuit that asks: the floor is a group like any."""
    old = OtherAutomation("fan", frozenset({"hall"}), True)
    house = replace(FLOOR_CONFIG, other_automation=(old,), ramp_k_per_min=1.0)
    steps = [
        replace(s, outdoor_sensor=15.0, circuit_requests={"fan": True}, vt_heat=True)
        for s in by_minute(16, bath=range(JOIN, 16))
    ]
    series = values(run(steps, house)[1])
    assert series[:JOIN] == pytest.approx([25.0] * JOIN)  # the curve's 25 °C waits
    assert series[JOIN:] == pytest.approx(joined(25.0, FLOOR_WATER, 1.0, 6))


# --- the need an answered circuit reads from an entity --------------------------------------------

NEEDING = fan_group(fixed=28.0)  # its own water: 28 + 5 = 33
JOIN_OWN = 33.0


def needing(request_at: int, *numbers: tuple[int, float | None], total: int = 40):
    """The floor calls throughout; the circuit asks from ``request_at``; ``numbers``: (minute,
    its need) — the need read from then on, none before the first."""
    steps = []
    for minute, s in enumerate(by_minute(total, bath=range(total))):
        reading = None
        for at, number in numbers:
            if minute >= at:
                reading = number
        needs = {"fan": reading} if minute >= request_at else {}
        steps.append(
            replace(s, circuit_requests={"fan": minute >= request_at}, circuit_needs=needs)
        )
    house = fan_config(NEEDING, straight_floor(highest=70.0))
    return run(steps, replace(house, ramp_k_per_min=1.0))[1]


@pytest.mark.parametrize(
    "late", [0, 1, 10], ids=["with_the_request", "one_step_after", "ten_minutes"]
)
def test_the_first_exact_need_takes_the_step_wherever_it_comes(late: int) -> None:
    need = 47.5
    series = values(needing(JOIN, (JOIN + late, need)))
    assert series[:JOIN] == [FLOOR_WATER] * JOIN
    if late:
        assert JOIN_OWN - 2.0 - EPS <= series[JOIN] <= JOIN_OWN  # its group's own water until then
    assert need - 2.0 - EPS <= series[JOIN + late] <= need  # at once, once the number is there
    assert series[-1] == need


def test_a_later_number_does_not_take_the_step_again() -> None:
    """The need 40 comes with the request; it rises to 52 while the circuit asks: the ramp."""
    series = values(needing(JOIN, (JOIN, 40.0), (25, 52.0)))
    assert 38.0 - EPS <= series[JOIN] <= 40.0
    assert series[24] == 40.0
    assert max(rises(series[24:])) <= 1.0 + EPS
    assert max(rises(series[24:])) > 0.5  # it does rise
    assert series[-1] == 52.0


def test_a_need_lost_and_back_goes_by_the_ramp() -> None:
    series = values(needing(JOIN, (JOIN, 50.0), (20, None), (24, 50.0)))
    assert 48.0 - EPS <= series[JOIN] <= 50.0
    assert series[19] == 50.0
    assert max(rises(series[JOIN + 1 :])) <= 1.0 + EPS  # it was never new again: no leap
    assert series[-1] == 50.0


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf, None, "missing"])
def test_a_need_that_is_no_number_counts_for_nothing_never_as_a_number(bad: object) -> None:
    house = replace(fan_config(NEEDING, straight_floor(highest=70.0)), ramp_k_per_min=1.0)
    steps = []
    for minute, s in enumerate(by_minute(25, bath=range(25))):
        needs = {} if bad == "missing" or minute < JOIN else {"fan": bad}
        steps.append(
            replace(s, circuit_requests={"fan": minute >= JOIN}, circuit_needs=needs)  # type: ignore[arg-type]
        )
    decisions = run(steps, house)[1]
    series = values(decisions)
    assert all(s is not None and math.isfinite(s) for s in series)
    assert JOIN_OWN - 2.0 - EPS <= series[JOIN] <= JOIN_OWN  # its group's own water, at once
    assert series[-1] == JOIN_OWN
    assert heating(decisions[JOIN]) is True


# --- the outdoor temperature --------------------------------------------------------------------


def test_with_no_outdoor_known_the_fallback_water_comes_at_once_within_the_caps() -> None:
    """A NaN never gets here as an outdoor temperature: the readers give none for it."""
    house = floor_house(1.0)
    alone = run([step(0.0, calls={"living"}, outdoor_sensor=None)], house)[1][0]
    fallback = setpoint(alone)
    assert fallback is not None
    assert fallback > FLOOR_WATER + 2.0  # a case where the step is there to see
    series = values(trace(house, 20, None, bath=range(20), living=range(JOIN, 20)))
    assert series[JOIN] == pytest.approx(fallback - 2.0)
    assert max(s for s in series if s is not None) <= fallback + EPS  # within the caps
    assert all(s is not None and math.isfinite(s) for s in series)
    never = values(trace(house, 20, math.nan, bath=range(20), living=range(JOIN, 20)))
    assert all(s is not None and math.isfinite(s) and s <= fallback + EPS for s in never)


# --- the clock ----------------------------------------------------------------------------------


@pytest.mark.parametrize("jump", [3600.0, -3600.0], ids=["an_hour_forward", "an_hour_back"])
def test_a_clock_jumping_both_ways_with_both_calling_makes_nobody_new(jump: float) -> None:
    both = [replace(s, outdoor_sensor=5.0) for s in by_minute(8, bath=range(8), living=range(8))]
    state, _ = run(both, floor_house(0.5))
    last = 7 * MIN + jump
    colder = [
        replace(
            step(last + i * MIN, calls={"bath", "living"}),
            outdoor_sensor=-5.0,  # the curve asks for more: a leap only for a group that is new
        )
        for i in range(1, 4)
    ]
    _state, decisions = run(colder, floor_house(0.5), state)
    series = [MAIN_AT_5, *values(decisions)]
    assert max(abs(c) for c in rises(series)) <= 0.5 + EPS


def test_a_step_of_0_s_still_brings_a_new_groups_step_and_moves_nothing_else() -> None:
    house = floor_house(1.0)
    steps = [step(i * MIN, calls={"bath"}) for i in range(JOIN)]
    state, _before = run(steps, house)
    now = (JOIN - 1) * MIN  # the very time of the last step
    state, [joins] = run([step(now, calls={"bath", "living"})], house, state)
    assert setpoint(joins) == pytest.approx(MAIN_AT_5 - 2.0)
    state, [again] = run([step(now, calls={"bath", "living"}, outdoor_sensor=-15.0)], house, state)
    assert setpoint(again) == pytest.approx(MAIN_AT_5 - 2.0)  # a step of 0 s: no ramp, no leap


# --- steps that decide nothing --------------------------------------------------------------------


def link_gone(steps: list[ControlInputs], gone: Iterable[int]) -> list[ControlInputs]:
    return [replace(s, boiler_link=False) if i in set(gone) else s for i, s in enumerate(steps)]


def test_a_call_beginning_with_the_boiler_s_link_gone_takes_its_step_with_the_first_setpoint() -> (
    None
):
    steps = link_gone(by_minute(20, bath=range(20), living=range(JOIN, 20)), range(JOIN, JOIN + 3))
    decisions = run(steps, floor_house(0.5))[1]
    assert [d.command for d in decisions[JOIN : JOIN + 3]] == [None] * 3  # nothing is decided
    series = values(decisions)
    assert series[JOIN + 3] == pytest.approx(MAIN_AT_5 - 2.0)  # the ramp alone would be 30.5


def test_a_call_over_with_the_link_gone_and_its_hold_running_is_no_step_but_the_next_call_is() -> (
    None
):
    """The call of minute 10 was never commanded: held from minute 13, the radiators come by the
    ramp (0.1 K a minute); their next call, at 22, is their first: at once."""
    gone = range(JOIN, JOIN + 3)
    steps = link_gone(by_minute(30, bath=range(30), living={JOIN, 22, 23, 24}), gone)
    series = values(run(steps, floor_house(0.1))[1])
    assert series[JOIN + 3 : JOIN + 6] == pytest.approx([30.1, 30.2, 30.3])
    assert series[21] == pytest.approx(30.9)
    assert series[22] == pytest.approx(MAIN_AT_5 - 2.0)


def test_a_call_over_while_the_link_was_gone_with_its_hold_over_too_brings_nothing() -> None:
    """Called and over at minutes 10 to 12, the hold gone by minute 25: the radiators never
    claimed in a commanded step, so the water ends on the floor's without a step of theirs."""
    steps = link_gone(by_minute(50, bath=range(50), living={JOIN}), range(JOIN, JOIN + 3))
    series = values(run(steps, floor_house(0.5))[1])
    assert max(series[JOIN + 3 :]) <= MAIN_AT_5  # never a leap
    assert series[JOIN + HOLD_MIN + 12 :] == [FLOOR_WATER] * (50 - JOIN - HOLD_MIN - 12)
    assert max(rises(series)) <= 0.5 + EPS


def test_a_first_setpoint_after_the_recognition_period_is_the_target_no_step() -> None:
    steps = []
    for minute in range(int(RECOGNITION_S / MIN) + 2):
        t = minute * MIN
        zones = (
            room(t, "living", True),
            room(t, "bath", True),
            ZoneState("hall", reported_at=t),  # one room never reports
        )
        steps.append(step(t, zones=zones))
    decisions = run(steps, floor_house(0.5))[1]
    assert {d.command for d in decisions[:9]} == {None}  # nothing commanded in recognition
    assert Reason.ZONES_RECOGNITION in decisions[8].reasons
    first = next(d for d in decisions if d.command is not None)
    assert setpoint(first) == pytest.approx(MAIN_AT_5)  # the first setpoint is the target
    assert Reason.RAMP not in first.reasons


# --- a valve closed for safety --------------------------------------------------------------------

MIXED_HALL = straight_floor(
    group_id="mix", zones=frozenset({"hall"}), fixed=40.0, mixer=Mixer.MOTOR, highest=60.0
)  # 40 + 5 = 45
BEHIND_VALVE = replace(config(straight_floor(highest=70.0), MIXED_HALL), ramp_k_per_min=1.0)


def valve_steps(total: int, closed: Iterable[int], floor_calls: bool = True, hall_from: int = JOIN):
    shut = set(closed)
    steps = []
    for minute, s in enumerate(
        by_minute(total, bath=range(total) if floor_calls else (), hall=range(hall_from, total))
    ):
        steps.append(
            replace(s, mixing_closed=frozenset({"mix"}) if minute in shut else frozenset())
        )
    return steps


def test_a_mixed_circuit_beginning_to_call_behind_a_closed_valve_changes_nothing() -> None:
    series = values(run(valve_steps(20, range(JOIN, 20)), BEHIND_VALVE)[1])
    assert series == [FLOOR_WATER] * 20


def test_the_valve_opening_again_beside_another_claim_goes_by_the_ramp() -> None:
    """The circuit has called since minute 10; its valve opens at 20: it was never gone."""
    series = values(run(valve_steps(40, range(JOIN, 20)), BEHIND_VALVE)[1])
    assert series[:20] == [FLOOR_WATER] * 20
    assert series[20:35] == pytest.approx([30.0 + k for k in range(1, 16)])


def test_a_valve_that_opens_and_closes_ten_times_never_leaps_with_the_floor_calling() -> None:
    closed = [m for m in range(JOIN, 100) if ((m - JOIN) // 3) % 2 == 0]  # closed at its call
    series = values(run(valve_steps(100, closed), BEHIND_VALVE)[1])
    assert max(rises(series)) <= 1.0 + EPS  # not once, in ten rounds
    assert max(series) > FLOOR_WATER + 2.0  # the circuit did heat in between


def test_a_valve_opening_with_no_other_claim_is_the_start_after_a_pause_at_once() -> None:
    steps = valve_steps(20, range(JOIN), floor_calls=False, hall_from=0)
    decisions = run(steps, BEHIND_VALVE)[1]
    assert setpoint(decisions[JOIN]) == 45.0  # at once, at its target as today
    assert Reason.RAMP not in decisions[JOIN].reasons


# --- the ends of claims --------------------------------------------------------------------------


def test_after_a_fault_every_claim_is_gone_and_the_start_is_the_target() -> None:
    steps = by_minute(14, bath=range(14), living=range(JOIN, 14))
    steps[JOIN] = replace(steps[JOIN], boiler_fault=True)
    decisions = run(steps, floor_house(0.5))[1]
    assert heating(decisions[JOIN]) is False
    assert setpoint(decisions[JOIN + 1]) == pytest.approx(MAIN_AT_5)  # at once, no 2 K and ramp
    assert Reason.RAMP not in decisions[JOIN + 1].reasons


@pytest.mark.parametrize("how", ["new_session", "control_off_and_on", "hand_back"])
def test_a_new_session_starts_at_the_target(how: str) -> None:
    house = floor_house(0.5)
    steps = by_minute(14, bath=range(14), living=range(JOIN, 14))
    state, _ = run(steps[:JOIN], house)
    again = steps[JOIN:]
    if how == "control_off_and_on":
        state, [off] = run([replace(again[0], enabled=False)], house, state)
        assert heating(off) in (None, False)
        again = again[1:]
    elif how == "hand_back":
        state, _ = run([replace(again[0], blockers=("no_flame_signal",))], house, state)
        again = again[1:]
    else:
        state = ControlState()  # a settings save, a restart
    first = run(again, house, state)[1][0]
    assert setpoint(first) == pytest.approx(MAIN_AT_5)
    assert Reason.RAMP not in first.reasons


def test_at_stopped_the_asking_circuit_keeps_its_claim_and_rooms_calling_later_join_at_once() -> (
    None
):
    house = replace(fan_config(NEEDING), ramp_k_per_min=1.0)
    steps = []
    for minute in range(20):
        t = minute * MIN
        zones = stopped(t) if minute < JOIN else tuple(room(t, z, z == "living") for z in ROOMS)
        steps.append(
            replace(step(t, zones=zones, outdoor_sensor=-5.0), **ask())  # the fan asks throughout
        )
    series = values(run(steps, house)[1])
    assert series[:JOIN] == [JOIN_OWN] * JOIN  # the rooms hold nothing; the circuit's water stays
    assert series[JOIN:] == pytest.approx(joined(JOIN_OWN, CURVE.flow(-5.0), 1.0, 10))


def test_at_the_outdoor_cutoff_the_rooms_claims_go_and_the_circuit_that_asks_keeps_its_own() -> (
    None
):
    cut = CutoffConfig(on=True, threshold=20.0, band=1.0)
    house = replace(fan_config(NEEDING), ramp_k_per_min=1.0, outdoor_cutoff=cut)
    steps = [
        replace(step(i * MIN, calls={"living"}, outdoor_sensor=25.0), **ask()) for i in range(10)
    ]
    decisions = run(steps, house)[1]
    assert {heating(d) for d in decisions} == {True}  # the circuit's own request passes the cut-off
    assert values(decisions) == [JOIN_OWN] * 10  # the radiators' calls are not claims there


@pytest.mark.parametrize("how", ["fault", "control_off", "restart", "hand_back"])
def test_none_of_the_ends_starts_the_boiler(how: str) -> None:
    house = floor_house(0.5)
    steps = by_minute(6, bath=range(3))
    state, _ = run(steps[:3], house)
    quiet = [replace(s, vt_heat=False) for s in steps[3:]]
    if how == "fault":
        quiet[0] = replace(quiet[0], boiler_fault=True)
    elif how == "control_off":
        quiet[0] = replace(quiet[0], enabled=False)
    elif how == "hand_back":
        quiet[0] = replace(quiet[0], blockers=("no_flame_signal",))
    else:
        state = ControlState()
    decisions = run(quiet, house, state)[1]
    assert all(heating(d) in (None, False) for d in decisions)
    assert decisions[-1].mode is ControlMode.IDLE


# --- what else keeps the ramp ---------------------------------------------------------------------


@pytest.mark.parametrize("what", ["the_curve", "a_cap_lifted", "the_outdoor_temperature"])
def test_a_rise_that_is_not_a_group_beginning_goes_by_the_ramp(what: str) -> None:
    """Both call throughout; at minute 10 the curve is raised, the boiler's maximum is lifted, or
    the weather turns cold: the water climbs 1 K a minute at most."""
    house = replace(floor_house(1.0), boiler_max=38.0 if what == "a_cap_lifted" else None)
    steps = [replace(s, outdoor_sensor=-15.0 if what == "a_cap_lifted" else 5.0)
             for s in by_minute(40, bath=range(40), living=range(40))]  # fmt: skip
    state, before = run(steps[:JOIN], house)
    later = replace(house, boiler_max=None)
    if what == "the_curve":
        later = replace(later, curve=replace(CURVE, design_flow=100.0))  # 54.3 °C at 5 °C outdoors
    if what == "the_outdoor_temperature":
        steps = [replace(s, outdoor_sensor=-15.0) if i >= JOIN else s for i, s in enumerate(steps)]
    _state, after = run(steps[JOIN:], later, state)
    series = values([*before, *after])
    assert series[:JOIN] == pytest.approx([38.0 if what == "a_cap_lifted" else MAIN_AT_5] * JOIN)
    assert max(rises(series)) <= 1.0 + EPS
    assert series[-1] > series[JOIN - 1] + 5.0  # it did rise, a long way


@pytest.mark.parametrize("direction", ["up", "down"])
def test_the_start_after_a_pause_stays_as_it_is_up_and_down(direction: str) -> None:
    outdoor = 15.0 if direction == "up" else 5.0  # the main curve waits at 25 °C or at 35 °C
    waiting = CURVE.flow(outdoor)
    steps = by_minute(45, bath={0, 1, 2, *range(40, 45)})
    decisions = run([replace(s, outdoor_sensor=outdoor) for s in steps], floor_house(0.5))[1]
    assert setpoint(decisions[39]) == pytest.approx(waiting)  # the pause: the floor's hold is over
    assert setpoint(decisions[40]) == FLOOR_WATER  # at once, up or down, not by 0.5 K a minute
    assert Reason.RAMP not in decisions[40].reasons


# --- one water only -----------------------------------------------------------------------------


def test_a_house_without_water_of_its_own_goes_step_by_step_as_before_over_a_day() -> None:
    """No claims, no new group: every setpoint is the ramp's, 1 K a minute at most."""
    plain = config(ramp_k_per_min=1.0)
    steps = []
    for minute in range(24 * 60):
        outdoor = 15.0 if (minute // 180) % 2 == 0 else -10.0
        calls = ("living", "bath") if (minute // 45) % 2 == 0 else ()
        steps.append(replace(step(minute * MIN, calls=calls), outdoor_sensor=outdoor))
    _state, decisions = run(steps, plain)
    series = [s for s in values(decisions) if s is not None]
    assert max(abs(c) for c in rises(series)) <= 1.0 + EPS
    assert max(rises(series)) > 0.1  # it does rise
    assert min(rises(series)) < -0.1  # and fall
    assert {d.water_source for d in decisions} == {None}


# --- rule 8: beside a valve the plugin runs the water rises by the ramp -------------------------

PLUGIN_FLOOR = MixingCircuit("floor", maximum=60.0, fixed=30.0, zones=frozenset({"bath"}))  # 35
PLUGIN_HALL = MixingCircuit("hall", maximum=60.0, fixed=40.0, zones=frozenset({"hall"}))  # 45
TUB = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=44.0, highest=70.0)


def ramp_from(last: float, need: float, rate: float, count: int) -> list[float]:
    return [min(need, last + rate * (k + 1)) for k in range(count)]


@pytest.mark.parametrize("floor", ["calls", "only_held", "calls_closed_for_safety"])
def test_r8_a_group_joining_a_plugin_mixed_floor_that_calls_or_is_held_goes_by_the_ramp(
    floor: str,
) -> None:
    """The floor's mixed circuit calls, its valve open or closed for safety, or only its
    hold runs: the tub's 44 °C comes at 1 K a minute from 35, and its step does not come later,
    also when the floor's hold ends."""
    house = replace(config(TUB), mixing=(PLUGIN_FLOOR,), ramp_k_per_min=1.0)
    calls = range(3) if floor == "only_held" else range(40)
    steps = by_minute(40, bath=calls, hall=range(JOIN, 40))
    if floor == "calls_closed_for_safety":  # with another room calling: else a pause, as before
        steps = by_minute(40, bath=calls, hall=range(JOIN, 40), living=range(40))
        steps = [replace(s, mixing_closed=frozenset({"floor"})) if i >= 3 else s
                 for i, s in enumerate(steps)]  # fmt: skip
    series = values(run(steps, house)[1])
    assert series[:JOIN] == pytest.approx([MAIN_AT_5] * JOIN)
    assert series[JOIN : JOIN + 9] == pytest.approx(ramp_from(MAIN_AT_5, 44.0, 1.0, 9))
    assert max(rises(series)) <= 1.0 + EPS  # no step, not later either
    assert series[-1] == pytest.approx(44.0)


def test_r8_a_plugin_mixed_circuit_joining_an_unmixed_or_curve_group_steps() -> None:
    mixed = replace(PLUGIN_FLOOR, fixed=45.0)  # 50 with its excess
    tub = replace(TUB, fixed=38.0)
    both = replace(config(tub), mixing=(mixed,), ramp_k_per_min=1.0)
    series = values(run(by_minute(25, hall=range(25), bath=range(JOIN, 25)), both)[1])
    assert series[:JOIN] == [38.0] * JOIN  # an unmixed group alone
    assert series[JOIN:] == pytest.approx(joined(38.0, 50.0, 1.0, 15))
    on_curve = replace(both, own_water=())
    series = values(run(by_minute(25, living=range(25), bath=range(JOIN, 25)), on_curve)[1])
    assert series[:JOIN] == pytest.approx([MAIN_AT_5] * JOIN)  # the curve group alone
    assert series[JOIN:] == pytest.approx(joined(MAIN_AT_5, 50.0, 1.0, 15))


@pytest.mark.parametrize(
    ("hall_calls", "join"),
    [((), JOIN), (range(3), 40)],
    ids=["never_called", "its_hold_has_run_out"],
)
def test_r8_a_plugin_mixed_circuit_that_neither_calls_nor_is_held_still_makes_a_joining_group_ramp(
    hall_calls: Iterable[int], join: int
) -> None:
    """A straight floor (30 °C of its own) heats alone; the hall behind a valve the plugin runs
    never called, or called for three minutes and its 15-minute hold is long over. The radiators
    (the main curve: 50 °C at -10 °C outdoors) join: 1 K a minute from the floor's water, no step,
    as in a house with no valve of that kind it would be (the contrast)."""
    count = join + 25
    steps = by_minute(count, bath=range(count), hall=hall_calls, living=range(join, count))
    house = replace(config(straight_floor(highest=70.0)), mixing=(PLUGIN_HALL,), ramp_k_per_min=1.0)
    series = values(run([replace(s, outdoor_sensor=-10.0) for s in steps], house)[1])
    assert series[join - 1] == pytest.approx(FLOOR_WATER)  # the hold is out, nobody warmer
    assert series[join : join + 20] == pytest.approx(ramp_from(FLOOR_WATER, 50.0, 1.0, 20))
    assert max(rises(series[join - 5 :])) <= 1.0 + EPS
    plain = replace(house, mixing=())  # the same house with no valve of the plugin's: a step
    steps = [
        replace(s, outdoor_sensor=-10.0)
        for s in by_minute(count, bath=range(count), living=range(join, count))
    ]
    contrast = values(run(steps, plain)[1])
    assert contrast[join] == pytest.approx(48.0)  # 2 K under the radiators' 50 °C, at once


@pytest.mark.parametrize("hall_calls", [(), range(3)], ids=["never_called", "hold_run_out"])
def test_r8_the_ramp_beside_a_valve_the_plugin_runs_is_never_a_leap_for_a_warm_group_either(
    hall_calls: Iterable[int],
) -> None:
    """The floor behind the plugin's valve never called or its hold is long over; the radiators
    (35 °C) heat alone and the tub (44 °C, a straight group of its own water) joins them: by the
    ramp from 35 °C, never the 42 °C a step would give."""
    house = replace(config(TUB), mixing=(PLUGIN_FLOOR,), ramp_k_per_min=1.0)
    steps = by_minute(60, bath=hall_calls, living=range(60), hall=range(40, 60))
    series = values(run(steps, house)[1])
    # the radiators (35 °C) heat alone; a warmer group (the tub, 44 °C) joins them at minute 40
    assert series[39] == pytest.approx(MAIN_AT_5)
    assert series[40:49] == pytest.approx(ramp_from(MAIN_AT_5, 44.0, 1.0, 9))
    assert max(rises(series)) <= 1.0 + EPS


@pytest.mark.parametrize("joins", ["hall", "floor"])
def test_r8_two_plugin_mixed_circuits_go_by_the_ramp(joins: str) -> None:
    house = replace(config(), mixing=(PLUGIN_FLOOR, PLUGIN_HALL), ramp_k_per_min=1.0)
    first, last = ("bath", "hall") if joins == "hall" else ("hall", "bath")
    series = values(run(by_minute(25, **{first: range(25), last: range(JOIN, 25)}), house)[1])
    alone, need = (35.0, 45.0) if joins == "hall" else (45.0, 45.0)
    assert series[:JOIN] == pytest.approx([alone] * JOIN)
    if joins == "hall":
        assert series[JOIN:] == pytest.approx(ramp_from(alone, need, 1.0, 15))
    else:
        assert series[JOIN:] == pytest.approx([need] * 15)  # needs no more than is there


@pytest.mark.parametrize("kind", ["fixed_valve", "other_automation"])
def test_r8_a_fixed_valve_and_other_automation_joining_a_plugin_mixed_floor_ramp(kind: str) -> None:
    if kind == "fixed_valve":
        house = replace(config(valve(zones=frozenset({"hall"}), fixed=40.0, highest=60.0)))
        steps = by_minute(25, bath=range(25), hall=range(JOIN, 25))
    else:
        house = fan_config(fan_group(fixed=45.0))
        steps = [
            replace(s, **ask(circuit_requests={"fan": i >= JOIN}))
            for i, s in enumerate(by_minute(25, bath=range(25)))
        ]
    series = values(run(steps, replace(house, mixing=(PLUGIN_FLOOR,), ramp_k_per_min=1.0))[1])
    assert series[:JOIN] == pytest.approx([35.0] * JOIN)
    assert series[JOIN:] == pytest.approx(ramp_from(35.0, 50.0, 1.0, 15))  # 50 with the excess


def test_r8_a_group_joining_a_fixed_valve_s_floor_steps() -> None:
    """The plugin moves no fixed valve: beside one that calls, the tub's water comes at once."""
    floor = valve(zones=frozenset({"bath"}), fixed=25.0, highest=60.0)  # 35 with its excess
    house = config(floor, TUB, ramp_k_per_min=1.0)
    series = values(run(by_minute(25, bath=range(25), hall=range(JOIN, 25)), house)[1])
    assert series[JOIN:] == pytest.approx(joined(series[JOIN - 1], 44.0, 1.0, 15))
    assert series[JOIN - 1] < 42.0


# --- the outdoor cut-off: rooms that call later join at once ------------------------------------


def test_at_the_outdoor_cutoff_the_rooms_calling_later_join_at_once_when_it_ends() -> None:
    """Held off by the warm outdoors, the rooms' claims are gone while the circuit that asks keeps
    its own water; once the cut-off ends, the floor that calls is a group beginning to call."""
    cut = CutoffConfig(on=True, threshold=20.0, band=1.0)
    floor = straight_floor(fixed=44.0, highest=70.0)
    house = replace(fan_config(NEEDING, floor), ramp_k_per_min=1.0, outdoor_cutoff=cut)
    steps = [
        replace(step(i * MIN, calls={"bath"}, outdoor_sensor=25.0 if i < JOIN else 12.0), **ask())
        for i in range(25)
    ]
    series = values(run(steps, house)[1])
    assert series[:JOIN] == [JOIN_OWN] * JOIN  # the cut-off: the circuit's own water only
    assert series[JOIN:] == pytest.approx(joined(JOIN_OWN, 44.0, 1.0, 15))
