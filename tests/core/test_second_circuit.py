"""W32, step 10 (R6.3): the circuit the boiler mixes itself — ``core.second_circuit`` followed step
by step against a device that takes, delays, refuses or loses what it is given. Written from the
plan (R6.3, "After the approval", "Layout 6"), the interface sheet and its nine later points
("Fix 10"), not from the code.

Two devices: over ESPHome the setpoint goes out and then the boiler's own enable; on EMS-ESP the
module's pump goes on only once the module has reported the plugin's water, in whole degrees. Each
test asserts what is written, in which order and when, and what never is.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import pairwise

import pytest

from custom_components.vtherm_smart_boiler.core.guards import (
    CONFIRM_TIMEOUT_S,
    GuardConfig,
    WriteType,
)
from custom_components.vtherm_smart_boiler.core.installation import SecondDevice
from custom_components.vtherm_smart_boiler.core.limits import Grid
from custom_components.vtherm_smart_boiler.core.second_circuit import (
    GIVE_BACK_WRITES,
    PUMP_WRITES,
    BackOutcome,
    SecondConfig,
    SecondFault,
    SecondInputs,
    SecondPhase,
    SecondState,
    SecondStep,
    back_write_failed,
    follow_second,
    hand_back_module,
    hand_back_pump,
    hand_back_writes,
    lowest_taken,
    module_set,
    released_second,
    restored_second,
    second_write_failed,
    unfinished,
)

STEP = 10.0
MIN = 60.0
HOUR = 3600.0
WATER = 32.0
MAXIMUM = 40.0
LOWEST = 25.0
RELEASE = 50.0
FOREIGN = 45.0
REPORT_S = 60.0  # a module reports about once a minute (the plan's source)

# The switch is a value the device holds (ESPHome's switch, the module's pump).
SWITCH = GuardConfig(write_type=WriteType.HELD, two_valued=True)
ESPHOME = SecondConfig(
    device=SecondDevice.ESPHOME,
    lowest=LOWEST,
    setpoint_guard=GuardConfig(write_type=WriteType.HELD),
    switch_guard=SWITCH,
    maximum=MAXIMUM,
    release=RELEASE,
)
# EMS-ESP's first circuit lapses unless it is repeated, and this one is repeated as the first is.
EMS_ESP = SecondConfig(
    device=SecondDevice.EMS_ESP,
    lowest=LOWEST,
    setpoint_guard=GuardConfig(write_type=WriteType.EXPIRING),
    switch_guard=SWITCH,
    maximum=MAXIMUM,
)
IPM = replace(EMS_ESP, pump_with_setpoint=False)  # its pump command carries no setpoint
BOTH = pytest.mark.parametrize("config", [ESPHOME, EMS_ESP], ids=["esphome", "ems_esp"])
MODULES = pytest.mark.parametrize("config", [EMS_ESP, IPM], ids=["yes", "no"])  # the two answers


@dataclass
class House:
    """One circuit, its device and the boiler. ``delay``: how late the device shows a value;
    ``shows``: what it shows instead, by the time and the value it holds (``None``: nothing)."""

    config: SecondConfig
    delay: float = 0.0
    shows: Callable[[float, float | None], float | None] | None = None
    holds: float | None = 20.0  # what the device had before the plugin
    switch_on: bool | None = False
    runs: Callable[[float], bool | None] | None = None  # ESPHome: "second circuit active"
    present: bool | None = True
    now: float = 0.0
    state: SecondState = field(default_factory=SecondState)
    given: list[tuple[float, float]] = field(default_factory=list)  # (when shown, value)
    log: list[tuple[float, str, float | bool]] = field(default_factory=list)
    steps: list[tuple[float, SecondStep]] = field(default_factory=list)

    def read_back(self) -> float | None:
        held = self.holds
        for shown_at, value in self.given:
            if shown_at <= self.now:
                held = value
        return held if self.shows is None else self.shows(self.now, held)

    def inputs(self, **kw) -> SecondInputs:
        active = self.switch_on if self.runs is None else self.runs(self.now)
        esphome = self.config.device is SecondDevice.ESPHOME
        base = {
            "now": self.now,
            "boiler_wanted": True,
            "claims": True,
            "target": WATER,
            "read_back": self.read_back(),
            "switch_on": self.switch_on,
            "present": self.present if esphome else None,
            "active": active if esphome else None,
            "dhw": False,
        }
        return SecondInputs(**(base | kw))

    def step(self, **kw) -> SecondStep:
        self.state, step = follow_second(self.state, self.inputs(**kw), self.config)
        self.steps.append((self.now, step))
        self._takes(step)
        self.now += STEP
        return step

    def _takes(self, step: SecondStep) -> None:
        if step.setpoint is not None:
            self.log.append((self.now, "water", step.setpoint))
            self.given.append((self.now + self.delay, step.setpoint))
        if step.switch is not None:
            self.log.append((self.now, "switch", step.switch))
            if self.switch_on is not None:
                self.switch_on = step.switch

    def back(self, seconds: float = 0.0, **kw) -> BackOutcome:
        """EMS-ESP: a step of the hand-back with the whole boiler, then more of them for
        ``seconds``, or until it is no longer owed."""
        end = self.now + seconds
        while True:
            self.state, step, outcome = hand_back_module(self.state, self.inputs(**kw), self.config)
            self._takes(step)
            self.now += STEP
            if outcome is not BackOutcome.OWED or self.now > end:
                return outcome

    def run(self, seconds: float, **kw) -> SecondStep:
        end = self.now + seconds
        step = self.step(**kw)
        while self.now < end:
            step = self.step(**kw)
        return step

    def writes(self, since: int = 0) -> list[tuple[str, float | bool]]:
        return [(kind, value) for _at, kind, value in self.log[since:]]

    def waters(self) -> list[float]:
        return [value for kind, value in self.writes() if kind == "water"]

    def switches(self) -> list[bool]:
        return [bool(value) for kind, value in self.writes() if kind == "switch"]

    def times(self, kind: str) -> list[float]:
        return [at for at, written, _value in self.log if written == kind]

    @property
    def last(self) -> SecondStep:
        return self.steps[-1][1]

    def lost_at(self) -> float | None:
        return next((at for at, step in self.steps if step.fault is not None), None)

    def on_at(self) -> float | None:
        """When its switch was first told "on"."""
        return next((at for at, kind, value in self.log if kind == "switch" and value), None)

    def writes_from(self, start: float | None) -> list[tuple[str, float | bool]]:
        assert start is not None
        return [(kind, value) for at, kind, value in self.log if at >= start]


# --- switching on -------------------------------------------------------------------------------


def test_over_esphome_the_water_goes_out_first_and_the_switch_with_it() -> None:
    house = House(ESPHOME)
    first = house.step()
    assert (first.setpoint, first.switch, first.fault) == (WATER, True, None)
    assert first.phase is SecondPhase.WAITING
    assert house.run(MIN).phase is SecondPhase.HEATING


@pytest.mark.parametrize("late", [REPORT_S, 110.0])
def test_a_module_s_pump_goes_on_only_once_it_reports_the_plugin_s_water(late: float) -> None:
    """On an MM10 the pump's command carries the water reported last: sent too early it would bring
    the old one back."""
    house = House(EMS_ESP, delay=late)
    while house.now < late:
        step = house.step()
        assert step.switch is None
        assert step.phase is SecondPhase.WAITING
    assert house.step().switch is True
    house.run(HOUR)
    assert house.last.phase is SecondPhase.HEATING
    assert house.lost_at() is None  # a late report is no fault


def test_a_pump_that_ran_before_is_left_as_it_is_while_the_module_shows_the_old_water() -> None:
    house = House(EMS_ESP, switch_on=True, shows=lambda _now, _held: FOREIGN)
    house.run(100.0)
    assert house.switches() == []


def test_a_module_takes_whole_degrees() -> None:
    house = House(EMS_ESP)
    house.run(MIN, target=31.6)
    assert set(house.waters()) == {32.0}
    assert house.switches() == [True]


# --- repeats ------------------------------------------------------------------------------------


def test_over_esphome_the_water_is_held_and_sent_again_every_five_minutes() -> None:
    house = House(ESPHOME)
    house.run(20 * MIN)
    assert house.times("water") == [0.0, 300.0, 600.0, 900.0]
    assert set(house.waters()) == {WATER}
    assert set(house.switches()) == {True}


def test_on_ems_esp_the_water_is_repeated_within_its_minute() -> None:
    house = House(EMS_ESP)
    house.run(10 * MIN)
    assert max(b - a for a, b in pairwise(house.times("water"))) <= 30.0
    assert set(house.waters()) == {WATER}
    assert set(house.switches()) == {True}


@BOTH
def test_a_changed_water_is_written_at_once(config: SecondConfig) -> None:
    house = House(config)
    house.run(4 * MIN)
    house.step(target=36.0)
    assert house.log[-1] == (4 * MIN, "water", 36.0)


# --- off for want of a call -----------------------------------------------------------------------


@BOTH
@pytest.mark.parametrize(
    "off", [{"claims": False}, {"boiler_wanted": False}, {"boiler_wanted": False, "claims": None}]
)
def test_not_to_heat_the_switch_goes_off_and_the_water_is_still_repeated(
    config: SecondConfig, off: dict
) -> None:
    house = House(config)
    house.run(4 * MIN)
    count = len(house.log)
    step = house.step(**off)
    assert step.switch is False
    assert step.phase is SecondPhase.IDLE
    house.run(20 * MIN, **off)
    later = house.writes(count)
    assert {value for kind, value in later if kind == "switch"} == {False}
    assert {value for kind, value in later if kind == "water"} == {WATER}  # not the lowest, not 0
    assert house.lost_at() is None


@BOTH
def test_nobody_calling_while_the_boiler_is_wanted_leaves_the_circuit_as_it_was(
    config: SecondConfig,
) -> None:
    """VT calls and no known room does: the circuits enabled last stay so, after a start both."""
    house = House(config)
    house.run(4 * MIN, claims=None)
    assert set(house.switches()) == {True}
    house.run(MIN, claims=False)
    assert house.switches()[-1] is False
    house.run(20 * MIN, claims=None)  # its rooms were not among those that called last
    assert house.switches()[-1] is False
    house.run(2 * MIN, claims=True)
    house.run(20 * MIN, claims=None)
    assert house.switches()[-1] is True


@BOTH
def test_the_switch_is_never_written_twice_within_one_step(config: SecondConfig) -> None:
    house = House(config)
    house.run(MIN)
    for second in range(60):  # a step a second, its call changing at each
        house.step(claims=second % 2 == 0)
        house.now -= STEP - 1.0
    times = house.times("switch")
    assert len(times) > 3
    assert min(b - a for a, b in pairwise(times)) >= 5.0


def test_a_module_s_pump_that_runs_on_after_off_is_never_judged() -> None:
    house = House(EMS_ESP)
    house.run(5 * MIN)
    for _ in range(360):
        house.step(claims=False)
        house.switch_on = True  # it runs on, whatever it was told
    assert house.lost_at() is None
    assert house.switches()[-1] is False


# --- the highest water ----------------------------------------------------------------------------


@BOTH
@pytest.mark.parametrize("asked", [40.4, 41.0, 55.0, 1e6, math.inf, math.nan, -10.0])
@pytest.mark.parametrize("maximum", [35.0, 39.7, 40.0])
@pytest.mark.parametrize("boiler_max", [None, 38.0, 80.0, math.nan])
@pytest.mark.parametrize("grid", [None, Grid(0.5, 10.0, 60.0), Grid(3.0, 5.0, 90.0)])
def test_nothing_above_the_highest_water_is_ever_written(
    config: SecondConfig, asked: float, maximum: float, boiler_max: float | None, grid: Grid | None
) -> None:
    """While it heats, while its device does not follow, and while it is given back."""
    house = House(replace(config, maximum=maximum))
    ask = {"target": asked, "boiler_max": boiler_max, "grid": grid}
    house.run(3 * MIN, **ask)
    house.shows = lambda _now, _held: 20.0
    house.run(40 * MIN, **ask)
    waters = house.waters()
    assert waters or not math.isfinite(asked)
    assert all(math.isfinite(value) and value <= maximum for value in waters)
    if grid is not None:  # what goes out lies on the entity's steps, inside its range
        assert all((v - grid.base) % grid.step == pytest.approx(0.0) for v in waters)
        assert all(v >= grid.base for v in waters)
    if config.device is SecondDevice.EMS_ESP and grid is None:
        assert all(value == int(value) for value in waters)


@BOTH
def test_the_boiler_s_own_highest_water_holds_it_too(config: SecondConfig) -> None:
    house = House(config)
    house.run(10 * MIN, target=39.0, boiler_max=36.0)
    assert set(house.waters()) == {36.0}


@BOTH
def test_the_give_back_never_passes_the_highest_water_either(config: SecondConfig) -> None:
    config = replace(config, maximum=30.0, lowest=35.0)  # a lowest water above the floor's highest
    house = House(config, shows=lambda _now, _held: 20.0)
    house.run(20 * MIN)
    assert house.lost_at() is not None
    assert max(house.waters()) == 30.0
    assert lowest_taken(config, None) == 30.0


@BOTH
def test_an_entity_that_takes_no_water_up_to_the_highest_gives_the_circuit_back(
    config: SecondConfig,
) -> None:
    house = House(config)
    step = house.run(3 * MIN, grid=Grid(1.0, 45.0, 90.0))
    assert step.fault is SecondFault.NO_VALUE
    assert house.waters() == []  # 45 °C would be the lowest it takes: never written
    assert True not in house.switches()


@BOTH
def test_no_water_known_writes_nothing(config: SecondConfig) -> None:
    house = House(config)
    step = house.run(5 * MIN, target=None)
    assert house.log == []
    assert (step.phase, step.fault) == (SecondPhase.WAITING, None)


@BOTH
def test_a_water_lost_or_no_number_keeps_the_last_one(config: SecondConfig) -> None:
    house = House(config)
    house.run(5 * MIN)
    house.run(5 * MIN, target=math.nan)
    house.run(5 * MIN, target=None)
    assert set(house.waters()) == {WATER}
    assert house.lost_at() is None


# --- the read-back -------------------------------------------------------------------------------


@BOTH
def test_water_never_shown_is_written_once_more_then_the_circuit_alone_is_given_back(
    config: SecondConfig,
) -> None:
    house = House(config, shows=lambda _now, _held: 20.0)  # the module keeps its old value
    house.run(2 * CONFIRM_TIMEOUT_S - STEP)
    assert house.lost_at() is None  # the second write has its two minutes too
    assert [at for at in house.times("water") if at >= CONFIRM_TIMEOUT_S]
    house.run(4 * STEP)
    assert house.lost_at() is not None
    assert house.last.fault is SecondFault.NOT_SHOWN
    if config.device is SecondDevice.EMS_ESP:  # never for the heat: with the give-back alone
        assert set(house.switches()) == {True}
        assert ("switch", True) in house.writes_from(house.lost_at())
        assert house.on_at() == house.lost_at()  # it reports 20 °C, a water the circuit may have


def test_over_esphome_the_water_is_written_exactly_once_more_before_the_give_back() -> None:
    house = House(ESPHOME, shows=lambda _now, _held: 20.0)
    house.run(10 * MIN)
    assert house.waters() == [WATER, WATER, LOWEST, MAXIMUM]


@BOTH
@pytest.mark.parametrize("nothing", [None, math.nan])
def test_a_read_back_that_never_says_anything_gives_the_circuit_back(
    config: SecondConfig, nothing: float | None
) -> None:
    house = House(config, shows=lambda _now, _held: nothing)
    house.run(5 * MIN)
    assert house.last.fault is SecondFault.NOT_SHOWN
    if config.device is SecondDevice.EMS_ESP:
        assert house.switches() == []


@BOTH
def test_a_read_back_lost_after_it_showed_the_plugin_s_water_is_not_judged(
    config: SecondConfig,
) -> None:
    """An outage's trace, as for circuit 1: the water goes on being repeated."""
    house = House(config)
    house.run(5 * MIN)
    count = len(house.waters())
    house.shows = lambda _now, _held: None
    house.run(HOUR)
    assert house.lost_at() is None
    assert len(house.waters()) > count
    assert set(house.waters()) == {WATER}


@BOTH
def test_water_written_over_at_once_gives_the_circuit_back(config: SecondConfig) -> None:
    house = House(config, shows=lambda _now, _held: FOREIGN)
    house.run(5 * MIN)
    assert house.last.fault is SecondFault.NOT_SHOWN
    assert FOREIGN not in house.waters()


@BOTH
def test_water_written_over_every_few_minutes_is_another_controller(config: SecondConfig) -> None:
    """Shown, then written over for two minutes in every five."""
    house = House(config)
    house.run(5 * MIN)
    house.shows = lambda now, held: FOREIGN if now % 300.0 < 120.0 else held
    house.run(30 * MIN)
    assert house.last.fault is SecondFault.ANOTHER_CONTROLLER


@BOTH
def test_a_zero_for_a_moment_is_answered_and_not_judged(config: SecondConfig) -> None:
    house = House(config)
    house.run(4 * MIN + 10.0)
    start, count = house.now, len(house.log)
    house.shows = lambda now, held: 0.0 if now < start + 60.0 else held
    house.run(40.0)
    assert ("water", WATER) in house.writes(count)  # sent again at once
    house.run(HOUR)
    assert house.lost_at() is None
    assert house.last.phase is SecondPhase.HEATING


@BOTH
def test_a_lasting_zero_gives_the_circuit_back(config: SecondConfig) -> None:
    house = House(config)
    house.run(5 * MIN)
    start = house.now
    house.shows = lambda _now, _held: 0.0
    house.run(CONFIRM_TIMEOUT_S)
    assert house.lost_at() is None  # R6.4: not judged before it has lasted two minutes
    house.run(20 * MIN)
    lost_at = house.lost_at()
    assert lost_at is not None
    assert lost_at >= start + CONFIRM_TIMEOUT_S


@BOTH
def test_a_zero_every_few_minutes_is_found_within_the_hour(config: SecondConfig) -> None:
    """R6.4: the fourth separate 0 within an hour is judged, however short."""
    house = House(config)
    house.run(5 * MIN)
    house.shows = lambda now, held: 0.0 if now % 300.0 < 40.0 else held
    house.run(HOUR)
    assert house.last.fault is SecondFault.ANOTHER_CONTROLLER


# --- a module that shows 0 while its pump is off --------------------------------------------------


def zero_while_off(house: House) -> Callable[[float, float | None], float | None]:
    return lambda _now, held: held if house.switch_on else 0.0


def test_a_module_that_shows_0_with_its_pump_off_has_the_pump_tried_once() -> None:
    house = House(IPM)
    house.shows = zero_while_off(house)
    house.run(2 * CONFIRM_TIMEOUT_S - STEP)
    assert house.switches() == []  # the water written once more first
    house.run(MIN)
    assert house.switches() == [True]
    assert house.last.phase is SecondPhase.HEATING  # with its pump on it shows the water
    house.run(HOUR)
    assert house.lost_at() is None


def test_a_pump_tried_that_brings_nothing_gives_the_circuit_back_and_stays_on() -> None:
    house = House(IPM, shows=lambda _now, _held: 0.0)
    house.run(10 * MIN)
    assert house.last.fault is SecondFault.NOT_SHOWN
    house.run(HOUR)
    assert set(house.switches()) == {True}


def test_where_the_pump_s_command_carries_the_water_it_is_never_tried() -> None:
    """It goes on for the give-back alone, where the 0 stands two minutes after the lowest water;
    that one then goes out once more, as the pump's command may have carried the 0."""
    house = House(EMS_ESP)
    house.shows = zero_while_off(house)
    house.run(HOUR)
    assert house.last.fault is SecondFault.NOT_SHOWN
    lost_at = house.lost_at()
    assert lost_at is not None
    assert house.on_at() == lost_at + CONFIRM_TIMEOUT_S
    after = house.writes_from(lost_at)
    assert after == [("water", LOWEST), ("switch", True), ("water", LOWEST)]
    assert house.last.phase is SecondPhase.GIVEN_BACK


def test_a_module_that_shows_its_old_water_has_no_pump_tried() -> None:
    """The one try is for a 0 alone; its pump goes on with the give-back."""
    house = House(IPM, shows=lambda _now, _held: FOREIGN)
    house.run(HOUR)
    assert house.last.fault is SecondFault.NOT_SHOWN
    assert house.lost_at() is not None
    assert house.on_at() == house.lost_at()
    assert set(house.switches()) == {True}


def test_a_module_switched_off_for_want_of_a_call_may_show_0_for_hours() -> None:
    house = House(IPM)
    house.shows = zero_while_off(house)
    house.run(10 * MIN)
    house.run(5 * HOUR, claims=False)
    assert house.lost_at() is None
    house.run(10 * MIN, claims=True)
    assert house.lost_at() is None
    assert house.last.phase is SecondPhase.HEATING


@MODULES
@pytest.mark.parametrize("pump_runs_on", [False, True])
def test_a_0_while_the_circuit_is_not_to_heat_is_judged_by_nobody(
    config: SecondConfig, pump_runs_on: bool
) -> None:
    """Twelve pauses with a 0 in three hours: neither a lasting 0 nor the fourth within an hour."""
    house = House(config)
    house.run(5 * MIN)
    for _pause in range(12):
        house.shows = lambda _now, _held: 0.0
        for _ in range(60):
            house.step(claims=False)
            house.switch_on = pump_runs_on
        house.shows = None
        house.run(5 * MIN)
        assert house.lost_at() is None
        assert house.last.phase is SecondPhase.HEATING
    assert set(house.waters()) == {WATER}


@MODULES
def test_a_0_that_goes_on_once_the_circuit_is_to_heat_is_judged_from_then(
    config: SecondConfig,
) -> None:
    house = House(config)
    house.run(5 * MIN)
    house.shows = lambda _now, _held: 0.0
    house.run(3 * HOUR, claims=False)
    assert house.lost_at() is None
    start = house.now
    house.run(CONFIRM_TIMEOUT_S)
    assert house.lost_at() is None
    house.run(20 * MIN)
    lost_at = house.lost_at()
    assert lost_at is not None
    assert lost_at >= start + CONFIRM_TIMEOUT_S


def test_a_module_whose_pump_once_brought_the_water_gets_it_at_once_the_next_time() -> None:
    house = House(IPM)
    house.shows = zero_while_off(house)
    house.run(10 * MIN)
    first = house.on_at()
    assert first is not None
    assert first >= 2 * CONFIRM_TIMEOUT_S  # the first time it was tried
    for _start in range(3):
        house.run(HOUR, claims=False)
        assert house.step().switch is True  # with the first step of the next heat
        house.run(10 * MIN)
        assert house.last.phase is SecondPhase.HEATING
    assert house.lost_at() is None


def test_a_module_that_showed_the_water_before_its_pump_gets_it_at_once_too() -> None:
    house = House(IPM, delay=REPORT_S)
    house.run(5 * MIN)
    assert house.on_at() == REPORT_S
    house.shows = zero_while_off(house)
    house.run(HOUR, claims=False)
    assert house.step().switch is True


def test_the_pump_at_once_is_still_judged_by_the_water_shown_with_it_on() -> None:
    house = House(IPM)
    house.shows = zero_while_off(house)
    house.run(10 * MIN)
    house.run(HOUR, claims=False)
    house.shows = lambda _now, _held: 0.0  # now not even with its pump on
    start = house.now
    house.run(20 * MIN)
    lost_at = house.lost_at()
    assert lost_at is not None
    assert start + CONFIRM_TIMEOUT_S <= lost_at <= start + 3 * CONFIRM_TIMEOUT_S


def test_a_pump_whose_command_may_carry_the_water_waits_for_the_report_at_every_start() -> None:
    house = House(EMS_ESP)
    house.run(5 * MIN)
    house.shows = lambda _now, _held: 0.0
    house.run(HOUR, claims=False)
    count = len(house.log)
    house.run(100.0)
    assert ("switch", True) not in house.writes(count)
    house.shows = None
    house.step()
    assert house.log[-1][1:] == ("switch", True)
    assert house.lost_at() is None


@pytest.mark.parametrize(
    ("config", "shown", "at_zero"),
    [
        (EMS_ESP, 0.0, True),
        (EMS_ESP, 20.0, False),
        (EMS_ESP, None, False),
        (IPM, 0.0, False),
        (ESPHOME, 0.0, False),
    ],
    ids=["yes_zero", "yes_old_water", "yes_nothing", "no_zero", "esphome_zero"],
)
def test_only_a_0_with_the_answer_yes_says_the_other_answer_may_be_right(
    config: SecondConfig, shown: float | None, at_zero: bool
) -> None:
    house = House(config, shows=lambda _now, _held: shown)
    house.run(20 * MIN)
    assert house.last.fault is not None
    assert house.state.fault_at_zero is at_zero


# --- the switch, and ESPHome's boiler -------------------------------------------------------------


@pytest.mark.parametrize("says", [False, None])
def test_a_boiler_that_does_not_run_the_circuit_in_time_has_it_given_back(
    says: bool | None,
) -> None:
    house = House(ESPHOME, runs=lambda _now: says)
    house.run(CONFIRM_TIMEOUT_S)
    assert house.lost_at() is None
    house.run(2 * STEP)
    assert house.lost_at() == CONFIRM_TIMEOUT_S
    assert house.last.fault is SecondFault.NOT_ACTIVE


def test_a_boiler_that_runs_it_late_but_in_time_keeps_it_also_once_it_pauses() -> None:
    house = House(ESPHOME, runs=lambda now: 110.0 <= now < 900.0)
    house.run(HOUR)
    assert house.lost_at() is None


def test_each_switching_on_asks_anew_whether_the_boiler_runs_it() -> None:
    house = House(ESPHOME)
    house.run(5 * MIN)
    house.run(5 * MIN, claims=False)
    house.run(5 * MIN, active=False)
    assert house.last.fault is SecondFault.NOT_ACTIVE


def test_the_boiler_saying_later_that_it_has_no_second_circuit_gives_that_circuit_back() -> None:
    house = House(ESPHOME)
    house.run(5 * MIN)
    house.run(CONFIRM_TIMEOUT_S, present=False)
    assert house.lost_at() is None
    house.step(present=False)
    assert house.last.fault is SecondFault.NOT_PRESENT


@pytest.mark.parametrize("says", [None, True])
def test_a_short_no_of_the_boiler_is_none(says: bool | None) -> None:
    house = House(ESPHOME)
    house.run(5 * MIN)
    for _ in range(5):
        house.run(110.0, present=False)
        house.run(MIN, present=says)
    assert house.lost_at() is None


@BOTH
def test_a_switch_that_is_never_taken_gives_the_circuit_back(config: SecondConfig) -> None:
    house = House(config)
    house.run(30 * MIN, switch_on=False, active=True)
    assert house.last.fault is SecondFault.SWITCH_NOT_TAKEN


@BOTH
def test_a_switch_whose_state_is_not_known_is_not_judged(config: SecondConfig) -> None:
    house = House(config, switch_on=None)
    house.run(HOUR, active=True)
    assert house.lost_at() is None
    assert set(house.switches()) == {True}


# --- hot water, an entity out of reach, the clock -------------------------------------------------


@BOTH
def test_a_hot_water_draw_judges_nothing_however_long(config: SecondConfig) -> None:
    house = House(config, shows=lambda _now, _held: 20.0, runs=lambda _now: False)
    house.run(HOUR, dhw=True)
    assert house.lost_at() is None
    house.run(100.0)
    assert house.lost_at() is None  # its time begins after the draw
    house.run(10 * MIN)
    assert house.lost_at() is not None


@BOTH
def test_an_entity_out_of_reach_is_neither_written_nor_judged(config: SecondConfig) -> None:
    house = House(config)
    house.run(4 * MIN)
    count = len(house.log)
    step = house.run(HOUR, available=False, read_back=None, switch_on=None, active=None)
    assert (step.phase, step.fault) == (SecondPhase.OUT_OF_REACH, None)
    assert len(house.log) == count
    house.step()
    assert house.writes(count)[0] == ("water", WATER)  # back: the water at once
    house.run(HOUR)
    assert house.lost_at() is None
    assert house.last.phase is SecondPhase.HEATING


@pytest.mark.parametrize("config", [ESPHOME, EMS_ESP, IPM], ids=["esphome", "yes", "no"])
@pytest.mark.parametrize("off", [{"claims": False}, {"boiler_wanted": False}])
def test_with_the_setpoint_out_of_reach_the_switch_still_goes_off(
    config: SecondConfig, off: dict
) -> None:
    house = House(config)
    house.run(5 * MIN)
    count = len(house.log)
    gone = {"available": False, "read_back": None}
    house.run(MIN, **gone)
    assert house.log[count:] == []  # while it is to heat nothing is written
    step = house.step(**gone, **off)
    assert (step.setpoint, step.switch) == (None, False)
    house.run(HOUR, **gone, **off)
    house.run(HOUR, **gone)  # to heat again: never "on" where its water cannot go out
    assert set(house.writes(count)) == {("switch", False)}
    assert house.lost_at() is None


@pytest.mark.parametrize("config", [ESPHOME, EMS_ESP, IPM], ids=["esphome", "yes", "no"])
def test_with_both_out_of_reach_nothing_is_written(config: SecondConfig) -> None:
    house = House(config)
    house.run(5 * MIN)
    count = len(house.log)
    gone = {"available": False, "switch_available": False, "read_back": None, "switch_on": None}
    house.run(HOUR, claims=False, **gone)
    assert house.log[count:] == []


@BOTH
@pytest.mark.parametrize("back", [30.0, HOUR, 86400.0])
def test_the_clock_set_back_neither_gives_back_nor_stops_the_repeats(
    config: SecondConfig, back: float
) -> None:
    house = House(config, now=2 * 86400.0)
    house.run(5 * MIN)
    house.now -= back
    house.given, house.holds = [], WATER
    since, count = house.now, len(house.log)
    house.run(20 * MIN)
    assert house.lost_at() is None
    assert set(house.writes(count)) <= {("water", WATER), ("switch", True)}
    assert any(at <= since + 310.0 for at, kind, _v in house.log[count:] if kind == "water")


def test_the_clock_set_back_while_a_fault_ripens_does_not_put_it_off_for_good() -> None:
    house = House(ESPHOME, shows=lambda _now, _held: 20.0, now=86400.0)
    house.run(100.0)
    house.now -= HOUR
    house.run(10 * MIN)
    assert house.lost_at() is not None


# --- given back -----------------------------------------------------------------------------------


def test_over_esphome_the_give_back_is_the_lowest_water_the_switch_on_then_the_release() -> None:
    house = House(ESPHOME, runs=lambda _now: False)
    house.run(CONFIRM_TIMEOUT_S)
    count = len(house.log)
    house.run(10 * MIN)
    assert house.writes(count) == [
        ("water", LOWEST),
        ("switch", True),
        ("water", MAXIMUM),  # what circuit 1 is released with, 50 °C, held to this one's highest
    ]
    assert house.last.phase is SecondPhase.GIVEN_BACK
    assert all(step.cap is None for _at, step in house.steps)  # circuit 1's water is untouched


def test_over_esphome_without_a_release_value_the_lowest_water_and_the_switch_end_it() -> None:
    house = House(replace(ESPHOME, release=None), runs=lambda _now: False)
    house.run(CONFIRM_TIMEOUT_S)
    count = len(house.log)
    house.run(10 * MIN)
    assert house.writes(count) == [("water", LOWEST), ("switch", True)]


def stuck_then_free(free_at: float) -> Callable[[float, float | None], float | None]:
    """A module that keeps 38 °C until ``free_at``, then takes what it was given."""
    return lambda now, held: 38.0 if now < free_at else held


def test_on_ems_esp_the_boiler_is_capped_until_the_lowest_water_is_reported() -> None:
    house = House(EMS_ESP, shows=stuck_then_free(20 * MIN))
    house.run(5 * MIN)
    assert house.last.fault is SecondFault.NOT_SHOWN
    assert (house.last.cap, house.last.phase) == (MAXIMUM, SecondPhase.GIVING_BACK)
    count = len(house.log)
    house.run(15 * MIN - STEP)
    assert set(house.writes(count)) == {("water", LOWEST)}
    assert house.waters().count(LOWEST) == GIVE_BACK_WRITES
    assert house.last.cap == MAXIMUM
    house.run(MIN)
    assert (house.last.cap, house.last.phase) == (None, SecondPhase.GIVEN_BACK)
    assert house.last.fault is SecondFault.NOT_SHOWN  # it stays: the floor is not heated
    count = len(house.waters())
    house.run(HOUR)
    assert len(house.waters()) == count


def test_on_ems_esp_a_running_pump_is_never_switched_off_by_the_give_back() -> None:
    house = House(EMS_ESP)
    house.run(5 * MIN)
    start = house.now
    house.shows = lambda now, held: FOREIGN if now < start + 20 * MIN else held
    house.run(HOUR)
    assert house.lost_at() is not None
    assert False not in house.switches()
    assert house.switch_on is True


def test_on_ems_esp_a_pump_that_was_off_goes_on_only_once_the_lowest_water_is_reported() -> None:
    """While it reports more than the circuit's highest water, its pump would bring that one."""
    free_at = 10 * MIN
    house = House(EMS_ESP, shows=lambda now, held: FOREIGN if now < free_at else held)
    house.run(free_at)
    assert house.lost_at() is not None
    assert house.switches() == []
    house.run(MIN)
    assert house.switches() == [True]
    assert house.last.phase is SecondPhase.GIVEN_BACK


def test_on_ems_esp_after_a_pump_put_on_at_another_water_the_lowest_goes_out_once_more() -> None:
    """The pump's command may have carried the 20 °C it reported."""
    house = House(EMS_ESP, shows=lambda _now, _held: 20.0)
    house.run(HOUR)
    after = house.writes_from(house.lost_at())
    assert after.count(("switch", True)) == 1
    assert after[0] == ("water", LOWEST)
    assert after[-1] == ("water", LOWEST)
    assert after.count(("water", LOWEST)) <= GIVE_BACK_WRITES


@pytest.mark.parametrize("reported", [None, FOREIGN], ids=["unknown", "too_warm"])
def test_on_ems_esp_given_back_the_pump_stays_off_while_the_water_is_unknown_or_too_warm(
    reported: float | None,
) -> None:
    house = House(EMS_ESP, shows=lambda _now, _held: reported)
    house.run(3 * HOUR)
    assert house.lost_at() is not None
    assert house.switches() == []


@MODULES
@pytest.mark.parametrize("in_turns", [False, True], ids=["always", "in_turns"])
def test_against_a_controller_that_fights_the_lowest_water_goes_out_three_times(
    config: SecondConfig, in_turns: bool
) -> None:
    """No writing against another controller for ever, also where its water comes back again and
    again after the lowest was shown; the boiler stays capped meanwhile, and the fault stays."""
    house = House(config)
    house.run(5 * MIN)
    house.shows = lambda _now, _held: FOREIGN
    house.run(20 * MIN)
    lost_at = house.lost_at()
    assert lost_at is not None
    for _turn in range(12):
        if in_turns:
            house.shows = lambda _now, _held: LOWEST
            house.run(10 * MIN)
            assert house.last.cap is None
        house.shows = lambda _now, _held: FOREIGN
        house.run(10 * MIN)
        assert house.last.cap == MAXIMUM
        assert house.last.fault is not None
    times = [at for at in house.times("water") if at >= lost_at]
    assert len(times) == GIVE_BACK_WRITES == 3
    assert min(b - a for a, b in pairwise(times)) >= CONFIRM_TIMEOUT_S
    assert set(house.waters()) == {WATER, LOWEST}


def test_a_fault_cleared_counts_the_lowest_water_s_writes_anew() -> None:
    house = House(EMS_ESP, shows=lambda _now, _held: FOREIGN)
    house.run(HOUR)
    assert house.waters().count(LOWEST) == GIVE_BACK_WRITES
    house.state = SecondState()  # control switched off and on, or a save
    house.run(HOUR)
    assert house.waters().count(LOWEST) == 2 * GIVE_BACK_WRITES


def test_on_ems_esp_a_module_later_above_the_highest_water_caps_the_boiler_again() -> None:
    house = House(EMS_ESP, shows=stuck_then_free(5 * MIN))
    house.run(10 * MIN)
    assert house.last.cap is None
    house.shows = lambda _now, _held: FOREIGN
    house.run(3 * MIN)
    assert house.last.cap == MAXIMUM
    assert house.waters()[-1] == LOWEST


@BOTH
def test_a_fault_stays_whatever_the_rooms_do_and_the_device_shows(config: SecondConfig) -> None:
    house = House(config, shows=lambda now, held: 20.0 if now < 5 * MIN else held)
    house.run(5 * MIN)
    assert house.last.fault is not None
    count = len(house.log)
    for claims in (True, False, None):
        house.run(10 * MIN, claims=claims)
        assert house.last.fault is not None
    house.run(10 * MIN, boiler_wanted=False)
    assert house.last.fault is not None
    assert ("water", WATER) not in house.writes(count)
    assert ("switch", False) not in house.writes(count)


def test_over_esphome_the_whole_hand_back_writes_the_lowest_water_first_and_never_off() -> None:
    house = House(ESPHOME)
    house.run(5 * MIN)
    house.run(MIN, claims=False)
    writes = [(s.setpoint, s.switch) for s in hand_back_writes(ESPHOME, house.inputs())]
    assert writes == [(LOWEST, True), (MAXIMUM, None)]


@MODULES
@pytest.mark.parametrize("claims", [True, False], ids=["heating", "idle"])
def test_the_whole_hand_back_of_a_module_leaves_the_lowest_water_and_its_pump_on(
    config: SecondConfig, claims: bool
) -> None:
    """Its last report is 32 °C, a water it may have; its pump was on, or off for want of a call."""
    house = House(config)
    house.run(5 * MIN)
    house.run(5 * MIN, claims=claims)
    count = len(house.log)
    assert house.back(10 * MIN) is BackOutcome.DONE
    writes = house.writes(count)
    assert writes[0] == ("water", LOWEST)
    assert ("switch", False) not in writes
    assert house.switch_on is True
    assert house.read_back() == LOWEST
    if config is EMS_ESP and not claims:  # its pump's command may have carried the 32 °C
        assert writes == [("water", LOWEST), ("switch", True), ("water", LOWEST)]


@pytest.mark.parametrize("reported", [None, 0.0, FOREIGN, math.nan, 20.0, LOWEST])
def test_with_the_answer_no_the_pump_goes_on_whatever_is_reported(reported: float | None) -> None:
    house = House(IPM, shows=lambda _now, _held: reported)
    assert house.back(MIN) is BackOutcome.DONE
    assert house.writes() == [("water", LOWEST), ("switch", True)]


def test_a_0_two_minutes_after_the_lowest_water_lets_the_pump_on() -> None:
    house = House(EMS_ESP, shows=lambda _now, _held: 0.0)
    assert house.back(CONFIRM_TIMEOUT_S - STEP) is BackOutcome.OWED
    assert house.writes() == [("water", LOWEST)]
    assert house.back(MIN) is BackOutcome.DONE
    assert house.writes() == [("water", LOWEST), ("switch", True), ("water", LOWEST)]
    assert house.on_at() == CONFIRM_TIMEOUT_S


@pytest.mark.parametrize("reported", [None, FOREIGN, math.nan], ids=["unknown", "too_warm", "nan"])
def test_the_whole_hand_back_leaves_off_a_pump_whose_command_could_carry_a_wrong_water(
    reported: float | None,
) -> None:
    """It stays owed, the lowest water written three times at most, two minutes apart; then it has
    failed, and the user is to be told."""
    house = House(EMS_ESP, shows=lambda _now, _held: reported)
    assert house.back(2 * CONFIRM_TIMEOUT_S) is BackOutcome.OWED
    assert house.back(HOUR) is BackOutcome.FAILED
    assert house.writes() == [("water", LOWEST)] * GIVE_BACK_WRITES
    assert min(b - a for a, b in pairwise(house.times("water"))) >= CONFIRM_TIMEOUT_S


def test_a_module_too_warm_that_then_takes_the_lowest_water_is_handed_back() -> None:
    house = House(EMS_ESP, shows=lambda now, held: FOREIGN if now < 200.0 else held)
    assert house.back(200.0 - STEP) is BackOutcome.OWED
    assert house.switches() == []
    assert house.back(MIN) is BackOutcome.DONE
    assert house.switches() == [True]


@MODULES
def test_a_module_out_of_reach_is_written_nothing_and_stays_owed(config: SecondConfig) -> None:
    house = House(config)
    assert house.back(5 * HOUR, available=False, read_back=None) is BackOutcome.OWED
    assert house.log == []
    assert house.back(10 * MIN) is BackOutcome.DONE
    assert house.switch_on is True


@MODULES
def test_an_entity_that_takes_no_water_low_enough_ends_a_module_s_hand_back_failed(
    config: SecondConfig,
) -> None:
    house = House(config)
    assert house.back(HOUR, grid=Grid(1.0, 45.0, 90.0)) is BackOutcome.FAILED
    assert house.waters() == []


def test_a_hand_back_begun_goes_on_after_a_restart_with_its_count() -> None:
    house = House(EMS_ESP, shows=lambda _now, _held: FOREIGN)
    assert house.back(130.0) is BackOutcome.OWED
    assert len(house.waters()) == 2
    house.state = unfinished(house.state)
    assert house.back(HOUR) is BackOutcome.FAILED
    assert len(house.waters()) == GIVE_BACK_WRITES


@MODULES
@pytest.mark.parametrize("says", [False, None])
def test_a_pump_that_never_reports_on_is_told_twice_then_its_hand_back_has_failed(
    config: SecondConfig, says: bool | None
) -> None:
    """Judged by its own report, whatever the command did: off, or nothing at all."""
    house = House(config)
    assert house.back(2 * CONFIRM_TIMEOUT_S - STEP, switch_on=says) is BackOutcome.OWED
    assert house.back(HOUR, switch_on=says) is BackOutcome.FAILED
    assert house.switches() == [True] * PUMP_WRITES
    assert min(b - a for a, b in pairwise(house.times("switch"))) >= CONFIRM_TIMEOUT_S
    assert len(house.waters()) <= GIVE_BACK_WRITES


@MODULES
@pytest.mark.parametrize("late", [STEP, REPORT_S, CONFIRM_TIMEOUT_S - STEP])
def test_a_pump_that_reports_on_late_is_told_once(config: SecondConfig, late: float) -> None:
    house = House(config)
    assert house.back(late - STEP, switch_on=False) is BackOutcome.OWED
    assert house.back(MIN) is BackOutcome.DONE
    assert house.switches() == [True]


@MODULES
def test_the_pump_s_commands_are_counted_over_a_restart(config: SecondConfig) -> None:
    house = House(config)
    assert house.back(MIN, switch_on=False) is BackOutcome.OWED
    house.state = unfinished(house.state)
    assert house.back(HOUR, switch_on=False) is BackOutcome.FAILED
    assert house.switches() == [True] * PUMP_WRITES


@MODULES
def test_given_back_alone_a_pump_that_does_not_report_on_is_not_called_given_back(
    config: SecondConfig,
) -> None:
    house = House(config, holds=38.0, switch_on=False)
    house.state = restored_second(target=WATER, heats=True, fault=SecondFault.NOT_SHOWN)
    house.run(HOUR, switch_on=False)
    assert house.switches() == [True] * PUMP_WRITES
    assert house.last.phase is SecondPhase.GIVING_BACK
    assert house.step(switch_on=True).phase is SecondPhase.GIVEN_BACK


@pytest.mark.parametrize("says", [False, None])
def test_a_pump_alone_is_told_twice_then_given_up(says: bool | None) -> None:
    """The module's setpoint is gone from Home Assistant: the pump is all that can be set."""
    house = House(IPM, switch_on=says)
    told: list[float] = []
    outcome = BackOutcome.OWED
    while outcome is BackOutcome.OWED and house.now < HOUR:
        house.state, tell, outcome = hand_back_pump(house.state, house.inputs(read_back=None))
        told += [house.now] * tell
        house.now += STEP
    assert outcome is BackOutcome.FAILED
    assert len(told) == PUMP_WRITES
    assert told[1] - told[0] >= CONFIRM_TIMEOUT_S


def test_a_pump_alone_is_done_once_it_reports_on() -> None:
    house = House(IPM, switch_on=False)
    house.state, tell, outcome = hand_back_pump(house.state, house.inputs())
    assert (tell, outcome) == (True, BackOutcome.OWED)
    house.now += REPORT_S
    house.state, tell, outcome = hand_back_pump(house.state, house.inputs(switch_on=True))
    assert (tell, outcome) == (False, BackOutcome.DONE)


# --- a hand-back that falls into a draw of hot water ----------------------------------------------


@MODULES
@pytest.mark.parametrize("reported", [None, 0.0, FOREIGN, LOWEST])
@pytest.mark.parametrize("pump", [True, False, None])
def test_during_a_draw_a_hand_back_is_neither_done_nor_failed_and_repeats_nothing(
    config: SecondConfig, reported: float | None, pump: bool | None
) -> None:
    """Whatever the module shows meanwhile: what it was not given yet goes out once at most."""
    house = House(config, shows=lambda _now, _held: reported)
    assert house.back(HOUR, dhw=True, switch_on=pump) is BackOutcome.OWED
    assert house.waters() == [LOWEST]
    assert house.switches() in ([], [True])
    if config is EMS_ESP:
        assert house.switches() == []  # its command may carry a water nobody judged


@MODULES
def test_after_a_draw_the_hand_back_is_done_with_no_failure(config: SecondConfig) -> None:
    house = House(config)
    house.back(HOUR, dhw=True)
    assert house.back(MIN) is BackOutcome.DONE
    assert (house.read_back(), house.switch_on) == (LOWEST, True)


@MODULES
@pytest.mark.parametrize("before", [0.0, 100.0, 200.0])
def test_after_a_draw_the_waits_of_a_hand_back_begin_anew(
    config: SecondConfig, before: float
) -> None:
    """The time before and in the draw counts for nothing: a pump that does not report on, and a
    water that is not the lowest, have their two minutes from its end."""
    house = House(config, shows=lambda _now, _held: FOREIGN)
    if before:
        assert house.back(before, switch_on=False) is BackOutcome.OWED
    assert house.back(HOUR, dhw=True, switch_on=False) is BackOutcome.OWED
    count, end = len(house.log), house.now
    assert house.back(CONFIRM_TIMEOUT_S - 2 * STEP, switch_on=False) is BackOutcome.OWED
    assert house.writes(count) == []
    assert house.back(HOUR, switch_on=False) is BackOutcome.FAILED
    assert house.now >= end + CONFIRM_TIMEOUT_S
    assert len(house.waters()) <= GIVE_BACK_WRITES
    assert len(house.switches()) <= PUMP_WRITES


def test_a_draw_begun_in_the_middle_costs_a_late_module_nothing() -> None:
    """Its report would have come in time: without the draw's pause it would be given up."""
    house = House(EMS_ESP, shows=lambda now, held: FOREIGN if now < 2 * HOUR else held)
    house.back(200.0)
    assert house.back(2 * HOUR - house.now, dhw=True) is BackOutcome.OWED
    assert house.back(2 * CONFIRM_TIMEOUT_S) is BackOutcome.DONE
    assert house.switch_on is True


def test_a_pump_alone_is_not_judged_during_a_draw_either() -> None:
    house = House(IPM)
    outcomes = []
    for _ in range(60):
        house.state, _tell, outcome = hand_back_pump(house.state, house.inputs(dhw=True))
        outcomes.append(outcome)
        house.now += STEP
    assert set(outcomes) == {BackOutcome.OWED}
    house.state, _tell, outcome = hand_back_pump(house.state, house.inputs(switch_on=True))
    assert outcome is BackOutcome.DONE


@pytest.mark.parametrize("dhw", [False, None])
def test_no_draw_or_none_known_holds_no_hand_back_up(dhw: bool | None) -> None:
    house = House(EMS_ESP)
    assert house.back(MIN, dhw=dhw) is BackOutcome.DONE


# --- ESPHome: the boiler's word on the circuit ----------------------------------------------------


@pytest.mark.parametrize("claims", [True, False, None])
def test_until_the_boiler_says_it_has_the_circuit_nothing_but_its_off_is_written(
    claims: bool | None,
) -> None:
    house = House(ESPHOME, switch_on=True)
    house.run(HOUR, present=None, claims=claims)
    assert set(house.writes()) <= {("switch", False)}
    assert house.lost_at() is None  # nothing is given back, nothing is judged
    house.run(5 * MIN)
    assert house.last.phase is SecondPhase.HEATING  # taken by itself
    assert WATER in house.waters()


@pytest.mark.parametrize("claims", [True, False])
def test_a_circuit_never_taken_that_the_boiler_has_not_gets_nothing_at_all(claims: bool) -> None:
    house = House(ESPHOME)
    house.run(CONFIRM_TIMEOUT_S, present=False, held=False, claims=claims)
    assert house.lost_at() is None
    house.run(HOUR, present=False, held=False, claims=claims)
    assert house.last.fault is SecondFault.NOT_PRESENT
    assert house.log == []


def test_never_taken_a_no_that_turns_into_yes_has_the_circuit_taken() -> None:
    house = House(ESPHOME)
    house.run(10 * MIN, present=False, held=False)
    house.step(held=False)  # nothing of the plugin's is on it as the boiler says yes
    house.run(5 * MIN)
    assert house.last.fault is None
    assert house.last.phase is SecondPhase.HEATING


def test_given_back_for_a_no_it_stays_so_at_a_later_yes() -> None:
    house = House(ESPHOME)
    house.run(5 * MIN)
    house.run(10 * MIN, present=False)
    count = len(house.log)
    house.run(HOUR)
    assert house.last.fault is SecondFault.NOT_PRESENT
    assert house.last.phase is SecondPhase.GIVEN_BACK
    assert WATER not in [value for _kind, value in house.writes(count)]


@MODULES
def test_a_module_is_never_asked_whether_the_boiler_has_the_circuit(config: SecondConfig) -> None:
    house = House(config)
    house.run(HOUR, present=False)
    assert house.last.fault is None
    assert house.last.phase is SecondPhase.HEATING


@MODULES
def test_a_pump_whose_command_failed_is_told_again(config: SecondConfig) -> None:
    house = House(config)
    house.back()
    house.state = back_write_failed(house.state, switch=True)
    house.switch_on, count = False, len(house.log)
    assert house.back(10 * MIN) is BackOutcome.DONE
    assert ("switch", True) in house.writes(count)


@pytest.mark.parametrize(
    ("shown", "pump", "is_set"),
    [
        (LOWEST, True, True),
        (20.0, True, True),
        (LOWEST, False, False),
        (LOWEST, None, False),
        (FOREIGN, True, False),
        (0.0, True, False),
        (None, True, False),
    ],
)
def test_a_module_shows_itself_set_only_with_a_fit_water_and_its_pump_on(
    shown: float | None, pump: bool | None, is_set: bool
) -> None:
    house = House(EMS_ESP)
    assert module_set(house.inputs(read_back=shown, switch_on=pump), EMS_ESP) is is_set


def test_the_whole_hand_back_of_an_entity_that_takes_nothing_low_enough_switches_nothing_on() -> (
    None
):
    house = House(ESPHOME)
    inputs = house.inputs(grid=Grid(1.0, 45.0, 90.0))
    writes = [(s.setpoint, s.switch) for s in hand_back_writes(ESPHOME, inputs)]
    assert set(writes) == {(None, None)}


# --- a write that fails, a new session, a restart -------------------------------------------------


@BOTH
def test_a_failed_water_goes_out_again_at_the_next_step(config: SecondConfig) -> None:
    house = House(config)
    house.step()
    house.given.clear()
    house.state = second_write_failed(house.state, setpoint=True, switch=True)
    assert house.step().setpoint == WATER


@BOTH
def test_a_failed_give_back_is_made_again(config: SecondConfig) -> None:
    house = House(config, shows=lambda _now, _held: 20.0)
    while house.lost_at() is None:
        house.step()
    assert house.waters()[-1] == LOWEST
    house.state = second_write_failed(house.state, setpoint=True)
    assert house.step().setpoint == LOWEST


@BOTH
def test_a_released_circuit_starts_afresh_and_keeps_its_fault(config: SecondConfig) -> None:
    house = House(config)
    house.run(5 * MIN)
    lost = released_second(replace(house.state, fault=SecondFault.NOT_SHOWN))
    assert lost.fault is SecondFault.NOT_SHOWN
    house.state = released_second(house.state)
    assert house.state.fault is None
    count = len(house.log)
    house.step()
    assert house.writes(count)[0] == ("water", WATER)


@BOTH
@pytest.mark.parametrize("heats", [True, False])
def test_a_restart_goes_on_with_the_water_held(config: SecondConfig, heats: bool) -> None:
    house = House(config, holds=WATER, switch_on=heats)
    house.state = restored_second(target=WATER, heats=heats, fault=None)
    house.run(MIN, target=None, boiler_wanted=heats, claims=None)
    assert set(house.waters()) == {WATER}
    assert set(house.switches()) == {heats}
    house.run(HOUR)
    assert house.lost_at() is None


@BOTH
def test_a_restart_with_a_fault_keeps_the_circuit_given_back(config: SecondConfig) -> None:
    house = House(config, holds=38.0)
    house.state = restored_second(target=WATER, heats=True, fault=SecondFault.NOT_SHOWN)
    house.run(10 * MIN)
    assert WATER not in house.waters()
    assert house.waters()[0] == LOWEST
    assert house.last.fault is SecondFault.NOT_SHOWN


def test_a_restart_with_a_fault_caps_the_boiler_until_the_module_reports_its_lowest() -> None:
    house = House(EMS_ESP, holds=38.0, delay=REPORT_S)
    house.state = restored_second(target=WATER, heats=True, fault=SecondFault.NOT_SHOWN)
    assert house.step().cap == MAXIMUM
    house.run(2 * REPORT_S)
    assert house.last.cap is None


@BOTH
def test_a_restart_without_the_water_stored_writes_nothing_until_it_is_decided(
    config: SecondConfig,
) -> None:
    house = House(config)
    house.state = restored_second(target=None, heats=True, fault=None)
    house.run(MIN, target=None)
    assert house.log == []
    house.step()
    assert house.waters() == [WATER]
