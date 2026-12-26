"""W58, first part, at control's level (``core.controller.decide``): beside a mixing valve the
plugin runs, a group that joins takes the boiler's water up at once only where every such valve can
take X and the measured water leaves it something to do; else the ramp, as rule 8 of W55 had it.
Written from the plan (docs/en/development/plans/plan-w55-water-rise.md, "First part", rules 1, 2
and 5), not from the code.

``bath`` is the floor behind the plugin's valve: 30 °C, so the boiler gives it 35 °C. ``living`` is
on the radiators' curve, 40 °C less the outdoor temperature: 50 °C at -10 °C, so its step goes to
48 °C. Steps come every minute; ``living`` begins to call at minute ``JOIN``."""

from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlDecision,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit, WaterStep

from .test_controller_own_water import (
    FLOOR_WATER,
    by_minute,
    config,
    heating,
    run,
    setpoint,
    straight_floor,
)

JOIN = 10
TOTAL = 40
COLD = -10.0
FLOOR = MixingCircuit(
    "floor", maximum=40.0, fixed=30.0, drive=MixingDrive.POSITION, zones=frozenset({"bath"})
)  # 35 with its excess
HALL = MixingCircuit(
    "hall", maximum=60.0, fixed=40.0, drive=MixingDrive.POSITION, zones=frozenset({"hall"})
)  # 45
HOUSE = replace(config(), mixing=(FLOOR,), ramp_k_per_min=1.0)


def decisions(
    house: ControlConfig = HOUSE,
    *,
    ready: Collection[str] = ("floor",),
    flow: float | None = 35.0,
    outdoor: float = COLD,
    changes: dict | None = None,
    **calls,
) -> Sequence[ControlDecision]:
    """The floor calls all along and the radiators from minute ``JOIN``, unless told otherwise."""
    calls = calls or {"bath": range(TOTAL), "living": range(JOIN, TOTAL)}
    given = {"mixing_ready": frozenset(ready), "flow": flow, "outdoor_sensor": outdoor}
    steps = [replace(s, **(given | (changes or {}))) for s in by_minute(TOTAL, **calls)]
    return run(steps, house)[1]


def series(found: Sequence[ControlDecision]) -> list[float | None]:
    return [setpoint(d) for d in found]


def steps_told(found: Sequence[ControlDecision]) -> dict[int, WaterStep]:
    return {minute: d.step for minute, d in enumerate(found) if d.step is not None}


def ramped(last: float, need: float, count: int) -> list[float]:
    """1 K a minute from the step after ``last``."""
    return [min(need, last + k) for k in range(1, count + 1)]


def assert_ramp(found: Sequence[ControlDecision], start: float = 35.0, need: float = 50.0) -> None:
    """The setpoint never leaps, at the join or later, and no step is told to the valves."""
    assert series(found)[JOIN:] == pytest.approx(ramped(start, need, TOTAL - JOIN))
    assert steps_told(found) == {}


def assert_step(
    found: Sequence[ControlDecision], new: float = 48.0, start: float = 35.0, need: float = 50.0
) -> None:
    """Up at once to ``new``, the rest by the ramp; the step told in that one step only."""
    assert series(found)[JOIN - 1] == pytest.approx(start)
    assert series(found)[JOIN:] == pytest.approx([new, *ramped(new, need, TOTAL - JOIN - 1)])
    told = steps_told(found)
    assert list(told) == [JOIN]
    assert told[JOIN].previous == pytest.approx(start)
    assert told[JOIN].setpoint == pytest.approx(new)


def test_beside_a_valve_that_can_take_x_the_water_comes_at_once_and_the_step_is_told() -> None:
    found = decisions()
    assert_step(found)
    assert Reason.RAMP in found[JOIN].reasons  # the last 2 K, as in a house without a valve


def test_by_default_nothing_can_take_x_and_the_water_is_not_known_so_the_ramp_goes_on() -> None:
    steps = by_minute(TOTAL, bath=range(TOTAL), living=range(JOIN, TOTAL))
    assert steps[0].mixing_ready == frozenset()
    assert steps[0].flow is None
    assert_ramp(run([replace(s, outdoor_sensor=COLD) for s in steps], HOUSE)[1])


@pytest.mark.parametrize("ready", [(), ("hall",), ("somebody_else",)])
def test_a_valve_that_cannot_take_x_keeps_the_ramp(ready: Collection[str]) -> None:
    assert_ramp(decisions(ready=ready))


@pytest.mark.parametrize(
    ("flow", "steps"),
    [
        (20.0, True),
        (46.9, True),
        (47.0, False),  # the new setpoint, 48 °C, less 1 K
        (47.1, False),
        (48.0, False),  # stuck at the radiators' water
        (60.0, False),  # left by hot water
        (None, False),  # missing or stale
        (math.nan, False),
        (math.inf, False),
    ],
)
def test_the_measured_water_must_leave_x_something_to_do(flow: float | None, steps: bool) -> None:
    found = decisions(flow=flow)
    if steps:
        assert_step(found)
    else:
        assert_ramp(found)


@pytest.mark.parametrize("rise", [2.9, 3.0])
def test_a_small_step_is_given_by_the_same_rule(rise: float) -> None:
    """The radiators need 2 K more than the step reaches."""
    outdoor = 40.0 - (35.0 + rise + 2.0)
    need = 35.0 + rise + 2.0
    assert_step(decisions(outdoor=outdoor), new=35.0 + rise, need=need)
    assert_ramp(decisions(outdoor=outdoor, ready=()), need=need)
    assert_ramp(decisions(outdoor=outdoor, flow=35.0 + rise - 1.0), need=need)


@pytest.mark.parametrize(
    ("flow", "steps"),
    [(36.9, True), (37.0, False), (46.0, False)],
)
def test_the_new_setpoint_is_the_capped_one(flow: float, steps: bool) -> None:
    """The boiler gives 40 °C at most: the step goes to 38, and the reading is held against that."""
    found = decisions(replace(HOUSE, boiler_max=40.0), flow=flow)
    if steps:
        assert_step(found, new=38.0, need=40.0)
    else:
        assert_ramp(found, need=40.0)


def test_a_joining_refused_does_not_come_later() -> None:
    """The valve can take X from the minute after: the ramp is under way and stays."""
    calls = by_minute(TOTAL, bath=range(TOTAL), living=range(JOIN, TOTAL))
    steps = [
        replace(
            s,
            outdoor_sensor=COLD,
            flow=35.0,
            mixing_ready=frozenset({"floor"}) if minute != JOIN else frozenset(),
        )
        for minute, s in enumerate(calls)
    ]
    assert_ramp(run(steps, HOUSE)[1])


def test_the_step_tells_the_setpoint_commanded_the_step_before_in_the_middle_of_a_ramp() -> None:
    """A tub (44 °C) joins without a ready valve: 36, 37, 38 °C. The radiators join at 38."""
    tub = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=44.0, highest=70.0)
    house = replace(config(tub), mixing=(FLOOR,), ramp_k_per_min=1.0)
    calls = by_minute(TOTAL, bath=range(TOTAL), hall=range(JOIN, TOTAL), living=range(13, TOTAL))
    steps = [
        replace(
            s,
            outdoor_sensor=COLD,
            flow=36.0,
            mixing_ready=frozenset({"floor"}) if minute >= 13 else frozenset(),
        )
        for minute, s in enumerate(calls)
    ]
    found = run(steps, house)[1]
    assert series(found)[JOIN:14] == pytest.approx([36.0, 37.0, 38.0, 48.0])
    assert steps_told(found) == {13: WaterStep(38.0, 48.0)}


def test_the_step_is_given_while_the_boiler_is_off_too() -> None:
    """VT waits its delay: the setpoint goes up although heating is not commanded yet."""
    found = decisions(changes={"vt_heat": False})
    assert heating(found[JOIN]) is False
    assert_step(found)


# --- which valves count ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ready", "steps"),
    [(("floor", "hall"), True), (("floor",), False), (("hall",), False), ((), False)],
)
def test_beside_two_valves_every_one_must_be_able_to(ready: Collection[str], steps: bool) -> None:
    """One run through its controller's target is never among the ready ones: the ramp."""
    found = decisions(replace(HOUSE, mixing=(FLOOR, HALL)), ready=ready)
    if steps:
        assert_step(found)
    else:
        assert_ramp(found)


@pytest.mark.parametrize(("ready", "steps"), [(("floor",), True), (("hall",), False)])
def test_a_mixed_circuit_that_joins_needs_only_the_others_ready(
    ready: Collection[str], steps: bool
) -> None:
    """The hall (45 °C) joins the floor: its own valve starts from closed and needs no X."""
    found = decisions(
        replace(HOUSE, mixing=(FLOOR, HALL)),
        ready=ready,
        bath=range(TOTAL),
        hall=range(JOIN, TOTAL),
    )
    if steps:
        assert_step(found, new=43.0, need=45.0)
    else:
        assert_ramp(found, need=45.0)


@pytest.mark.parametrize("flow", [None, 35.0, 70.0])
def test_the_only_mixed_circuit_joining_steps_as_before_whatever_the_water_reads(
    flow: float | None,
) -> None:
    house = replace(HOUSE, mixing=(replace(FLOOR, fixed=40.0),))  # 45 with its excess
    found = decisions(
        house, ready=(), flow=flow, outdoor=5.0, living=range(TOTAL), bath=range(JOIN, TOTAL)
    )
    assert_step(found, new=43.0, need=45.0)


@pytest.mark.parametrize("flow", [None, math.nan, 35.0, 70.0])
@pytest.mark.parametrize("ready", [(), ("floor",)])
def test_a_house_without_such_a_valve_steps_as_before_whatever_the_water_reads(
    flow: float | None, ready: Collection[str]
) -> None:
    house = replace(config(straight_floor(highest=70.0)), ramp_k_per_min=1.0)
    assert_step(decisions(house, ready=ready, flow=flow), start=FLOOR_WATER)


@pytest.mark.parametrize(("ready", "steps"), [(("hall",), True), ((), False)])
def test_a_valve_whose_circuit_claims_nothing_counts_too(
    ready: Collection[str], steps: bool
) -> None:
    """The floor is fed straight (30 °C); the hall behind the plugin's valve never calls."""
    house = replace(config(straight_floor(highest=70.0)), mixing=(HALL,), ramp_k_per_min=1.0)
    found = decisions(house, ready=ready, flow=29.0)
    if steps:
        assert_step(found, start=FLOOR_WATER)
    else:
        assert_ramp(found, start=FLOOR_WATER)


# --- never a step where no group joins -----------------------------------------------------------


@pytest.mark.parametrize(
    "what", ["first_setpoint", "after_a_pause", "colder_outside", "call_within_the_hold", "falls"]
)
def test_no_step_is_told_and_no_setpoint_moves_otherwise(what: str) -> None:
    """With every valve able to take X, each other change of the water stays what it was."""
    calls = {
        "first_setpoint": {"bath": range(TOTAL), "living": range(TOTAL)},
        # the floor alone, its hold over by minute 18, then both at once: the start, at its target
        "after_a_pause": {"bath": (0, 1, 2, *range(30, TOTAL)), "living": range(30, TOTAL)},
        "colder_outside": {"bath": range(TOTAL), "living": range(TOTAL)},
        "call_within_the_hold": {"bath": range(TOTAL), "living": (*range(3), *range(12, TOTAL))},
        "falls": {"bath": range(TOTAL), "living": range(3)},
    }[what]
    steps = [
        replace(s, outdoor_sensor=COLD if what != "colder_outside" or i >= JOIN else 5.0)
        for i, s in enumerate(by_minute(TOTAL, **calls))
    ]
    plain = run(steps, HOUSE)[1]
    able = [replace(s, mixing_ready=frozenset({"floor"}), flow=30.0) for s in steps]
    found = run(able, HOUSE)[1]
    assert series(found) == series(plain)
    assert steps_told(found) == {}
    assert len({value for value in series(found) if value is not None}) > (
        0 if what in ("first_setpoint", "call_within_the_hold") else 1
    )
