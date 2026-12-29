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
    ControlState,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive
from custom_components.vtherm_smart_boiler.core.mixing import (
    DriveState,
    MixingCircuit,
    ValveDrive,
    WaterStep,
    can_take,
    drive_valve,
)

from .test_controller_own_water import (
    FLOOR_WATER,
    by_minute,
    config,
    heating,
    run,
    setpoint,
    step,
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
    found: Sequence[ControlDecision],
    new: float = 48.0,
    start: float = 35.0,
    need: float = 50.0,
    *,
    beside_a_valve: bool = True,
) -> None:
    """Up at once to ``new``, the rest by the ramp; the step told in that one step only, and only
    where the claim stands beside another circuit's valve the plugin runs."""
    assert series(found)[JOIN - 1] == pytest.approx(start)
    assert series(found)[JOIN:] == pytest.approx([new, *ramped(new, need, TOTAL - JOIN - 1)])
    told = steps_told(found)
    if not beside_a_valve:
        assert told == {}
        return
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
@pytest.mark.parametrize("ready", [(), ("floor",)])
def test_the_only_mixed_circuit_joining_steps_as_before_whatever_the_water_reads(
    flow: float | None, ready: Collection[str]
) -> None:
    """No other valve is there to follow: nothing is told."""
    house = replace(HOUSE, mixing=(replace(FLOOR, fixed=40.0),))  # 45 with its excess
    found = decisions(
        house, ready=ready, flow=flow, outdoor=5.0, living=range(TOTAL), bath=range(JOIN, TOTAL)
    )
    assert_step(found, new=43.0, need=45.0, beside_a_valve=False)


@pytest.mark.parametrize("flow", [None, math.nan, 35.0, 70.0])
@pytest.mark.parametrize("ready", [(), ("floor",)])
def test_a_house_without_such_a_valve_steps_as_before_whatever_the_water_reads(
    flow: float | None, ready: Collection[str]
) -> None:
    house = replace(config(straight_floor(highest=70.0)), ramp_k_per_min=1.0)
    found = decisions(house, ready=ready, flow=flow)
    assert_step(found, start=FLOOR_WATER, beside_a_valve=False)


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


# --- the decision and the valve together ---------------------------------------------------------


class Together:
    """The controller and the floor's valve step by step, as control runs them: the valve of the
    last step says whether it can take X, the decision moves the setpoint, the valve follows.
    ``today``: a valve beside it that is told of no step, no water and no hot water."""

    def __init__(self, house: ControlConfig, valve: ValveDrive, outdoor: float = COLD) -> None:
        self.house, self.outdoor = house, outdoor
        [self.circuit] = house.mixing
        self.state = ControlState()
        self.valve = self.today = valve
        self.claims = valve.error is not None
        self.writes: list[tuple[float, float]] = []
        self.todays: list[tuple[float, float]] = []

    @property
    def position(self) -> float:
        assert self.valve.position is not None
        return self.valve.position

    def at(
        self,
        now: float,
        calls: Collection[str],
        *,
        mixed: float = 30.0,
        flow: float = 35.0,
        hot: bool = False,
        link: bool = True,
    ) -> ControlDecision:
        able = not hot and can_take(
            self.valve,
            target=self.circuit.target(None),
            mixed=mixed,
            flow=flow,
            claims=self.claims,
            now=now,
        )
        inputs = step(
            now,
            calls,
            outdoor_sensor=self.outdoor,
            mixing_ready=frozenset({self.circuit.circuit_id} if able else ()),
            flow=flow,
            boiler_link=link,
        )
        self.state, decision = decide(self.state, inputs, self.house)
        if decision.command is None:
            return decision  # nothing is written without fresh data
        [need] = decision.mixing
        self.claims = need.claims
        given = {
            "target": need.target,
            "maximum": self.circuit.maximum,
            "mixed": mixed,
            "claims": need.claims,
            "closed": False,
            "heating": decision.command.ch_enable,
            "now": now,
        }
        self.valve, written = drive_valve(
            self.valve, **given, step=decision.step, flow=flow, hot_water=hot
        )
        if written is not None:
            self.writes.append((now, written))
        self.today, written = drive_valve(self.today, **given)
        if written is not None:
            self.todays.append((now, written))
        return decision


def open_valve(position: float) -> ValveDrive:
    return ValveDrive(True, position, 0.0, 0.0, position, 0.0, DriveState.REGULATING)


def test_the_only_mixed_circuit_joining_with_its_valve_open_moves_the_setpoint_alone() -> None:
    """Its call came and went while the boiler's data was missing, as after a restart: only its hold
    runs, and its valve regulates. When it calls again it joins: the setpoint goes up at once, and
    its own valve goes on as today, with no X — the water is for it."""
    warm = replace(FLOOR, fixed=45.0, maximum=60.0)  # 50 with its excess
    both = Together(replace(HOUSE, mixing=(warm,)), ValveDrive(), outdoor=5.0)
    found = {}
    for now in range(0, 900, 30):
        gone = now in (120, 150)
        calls = {"living", "bath"} if gone or now >= 420 else {"living"}
        found[now] = both.at(float(now), calls, mixed=36.0, flow=40.0, link=not gone)
    before = setpoint(found[390])
    assert before is not None
    assert 35.0 < before < 42.0  # the hold's ramp
    assert both.today.position is not None
    assert both.today.position > 10.0
    assert setpoint(found[420]) == pytest.approx(48.0)
    assert {now for now, d in found.items() if d.step is not None} == set()
    assert both.writes == both.todays


def test_a_second_group_joining_inside_x_s_two_minutes_goes_by_the_ramp() -> None:
    """The radiators take the water to 48 °C at 10 minutes; a tub that needs 62 °C begins 40 s
    later. The valve stands at X and takes no second one, so the tub's water comes by the ramp, not
    at once later either; the valve does not move."""
    tub = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=62.0, highest=70.0)
    house = replace(config(tub), mixing=(FLOOR,), ramp_k_per_min=1.0)
    both = Together(house, open_valve(46.0))
    last, told = 35.0, []
    for now in range(0, 1500, 10):
        calls = (
            {"bath"} | ({"living"} if now >= 600 else set()) | ({"hall"} if now >= 640 else set())
        )
        decision = both.at(float(now), calls, flow=35.0 if now <= 600 else 46.0)
        value = setpoint(decision)
        assert value is not None
        if decision.step is not None:
            told.append((now, decision.step))
        elif now:
            assert value - last <= 10 / 60 + 1e-6, now
        if 600 <= now < 720:
            assert both.position == pytest.approx(20.0), now  # 46 x (35 - 25) / (48 - 25)
        last = value
    assert told == [(600, WaterStep(35.0, 48.0))]
    assert last == pytest.approx(62.0)


def test_a_second_group_joining_after_them_steps_and_takes_the_valve_to_a_new_x() -> None:
    tub = straight_floor(group_id="tub", zones=frozenset({"hall"}), fixed=62.0, highest=70.0)
    house = replace(config(tub), mixing=(FLOOR,), ramp_k_per_min=1.0)
    both = Together(house, open_valve(46.0))
    for now in range(0, 900, 10):
        calls = {"bath"} | ({"living"} if now >= 600 else set())
        both.at(float(now), calls, flow=35.0 if now <= 600 else 48.0)
    assert both.position == pytest.approx(20.0)
    decision = both.at(900.0, {"bath", "living", "hall"}, flow=48.0)
    assert decision.step == WaterStep(50.0, 60.0)
    assert both.position == pytest.approx(20.0 * 23 / 35)  # (48 - 25) / (60 - 25)


def test_burns_told_as_hot_water_never_open_the_valve_while_told_and_no_hour_frees_it() -> None:
    """The signal "heating active" is stuck off: every burn reads as hot water, 4 minutes in 10, and
    2 minutes after each still count. The radiators call for 5 minutes at 10 minutes and at 1 hour.
    W58: the hour after a step is gone. While hot water is told the valve never opens, whenever the
    steps came; between the burns it does."""
    both = Together(HOUSE, open_valve(46.0))
    told, opened, opened_hot = [], False, []
    for now in range(0, 3 * 3600, 10):
        living = 600 <= now < 900 or 3600 <= now < 3900
        hot = 60 <= now % 600 < 420 and now >= 600
        before = both.position
        # 2 K short all along, but at its target at 60 % and wider: the valve is never wide open
        # before the end, where nothing could open it any more.
        mixed = 28.0 if both.position < 60.0 or now >= 7000 else 30.0
        decision = both.at(
            float(now),
            {"bath", "living"} if living else {"bath"},
            mixed=30.0 if now < 600 else mixed,
            flow=35.0 if now in (600, 3600) else 48.0,
            hot=hot,
        )
        if decision.step is not None:
            told.append(now)
        if both.position > before + 1e-9:
            opened = True
            if hot:
                opened_hot.append(now)
    assert told == [600, 3600]
    assert opened  # between the burns it opens
    assert opened_hot == []  # the hour that freed it after the second step is gone
