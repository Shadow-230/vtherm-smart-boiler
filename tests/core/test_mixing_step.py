"""W58, first part: the mixing valve run by position at the step up of the boiler's water — X in
that very step, two minutes of heating at it, the quicker reopening after them, closing only in hot
water, and who can take X (``position_for``, ``can_take``, ``drive_valve``).
Written from the plan (docs/en/development/plans/plan-w55-water-rise.md, "First part": rules 1 to 5
and "Tests"), not from the code; every number is worked out here by hand from its formulas.

Unless a test says otherwise the circuit's target is 30 °C, so the assumed return g is 25 °C, and
the step goes from 35 to 48 °C with 35 °C measured: X = position x (35 - 25) / (48 - 25)."""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

import pytest

from custom_components.vtherm_smart_boiler.core import mixing
from custom_components.vtherm_smart_boiler.core.mixing import (
    OVERHEAT_K,
    OVERHEAT_S,
    VALVE_INTERVAL_S,
    VALVE_OPEN_STEP_PCT,
    DriveState,
    Safety,
    ValveDrive,
    ValveRule,
    WaterStep,
    can_take,
    drive_valve,
    follow_safety,
    hand_back_valve,
    position_for,
    unwritten_valve,
    wide_open,
)

TARGET = 30.0
HIGHEST = 40.0
STEP = WaterStep(35.0, 48.0)
OPEN = 46.0  # with STEP and 35 °C measured: X = 46 x 10 / 23 = 20 %
X = 20.0
HOLD_S = 120.0
HOUR = 3600.0
# What today's loop moves in 30 s for each kelvin of a steady error: 2.5 / 240 x 30.
SLOW = 0.3125
# And with the integral time of 48 s: 2.5 / 48 x 30.
QUICK = 1.5625


def regulating(position: float, at: float = 0.0, error: float = 0.0) -> ValveDrive:
    """A valve the loop runs, its last move (or look) at ``at``."""
    return ValveDrive(True, position, error, at, position, at, DriveState.REGULATING)


class Valve:
    """A valve's drive step by step: ``position`` as the entity has it, and every write with its
    time."""

    def __init__(self, drive: ValveDrive) -> None:
        self.drive = drive
        self.position = 0.0 if drive.position is None else drive.position
        self.writes: list[tuple[float, float]] = []

    def at(self, now: float, mixed: float | None = TARGET, **kw) -> float | None:
        kw.setdefault("target", TARGET)
        kw.setdefault("maximum", HIGHEST)
        kw.setdefault("claims", True)
        kw.setdefault("closed", False)
        kw.setdefault("heating", True)
        self.drive, written = drive_valve(self.drive, mixed=mixed, now=now, **kw)
        if written is not None:
            self.position = written
            self.writes.append((now, written))
        return written

    def through(self, times: Iterable[float], mixed: float | None = TARGET, **kw) -> list[float]:
        """The entity's position after each step."""
        found = []
        for now in times:
            self.at(now, mixed, **kw)
            found.append(self.position)
        return found


def every(start: float, end: float, by: float = VALVE_INTERVAL_S) -> list[float]:
    """``start``, ``start + by`` … up to and with ``end``."""
    return [start + by * k for k in range(int((end - start) / by) + 1)]


def stepped(at: float = 0.0, position: float = OPEN, flow: float = 35.0, **kw) -> Valve:
    """A regulating valve in the step in which the boiler's water goes from 35 to 48 °C."""
    valve = Valve(regulating(position, at))
    valve.at(at, flow=flow, step=STEP, **kw)
    return valve


def settled(at: float = 0.0, mixed: float = TARGET, **kw) -> Valve:
    """The same valve after its two minutes, stepped every 30 s with ``mixed`` all along and the
    water never warm enough for the quicker reopening: at ``at`` + 150 s today's loop runs."""
    valve = stepped(at)
    valve.through(every(at + 30.0, at + 150.0), mixed, flow=35.0, **kw)
    return valve


def test_the_rules_values_are_the_plan_s() -> None:
    assert mixing.X_MIN_RISE_K == 3.0
    assert mixing.X_HOLD_S == HOLD_S
    assert mixing.X_RETURN_BELOW_K == 5.0
    assert mixing.X_WATER_ABOVE_K == 1.0
    assert mixing.X_FLOW_RISE_K == 3.0
    assert mixing.X_FLOW_MARGIN_K == 1.0
    assert (mixing.REOPEN_S, mixing.REOPEN_TI_S, mixing.REOPEN_SHORT_K) == (600.0, 48.0, 1.0)
    assert mixing.HOT_WATER_TAIL_S == 120.0
    assert not hasattr(mixing, "HOT_WATER_AFTER_X_S")  # W58: the hour is gone
    assert mixing.IDLE_CLOSED_S == 240.0
    # W58 (plan-w58-calm-valve.md): the calmer valve
    assert (mixing.HOT_WATER_RISE_K, mixing.HOT_WATER_BELIEVED_S) == (5.0, 1200.0)
    assert (mixing.HOT_WATER_MOST_S, mixing.HOT_WATER_WIDER) == (7200.0, 1.5)
    assert mixing.WATER_SHARE_POWER == 0.6
    assert (mixing.CLOSE_IN_PROPORTION_K, mixing.CLOSE_IN_PROPORTION_STEP_PCT) == (3.0, 10.0)


# --- X itself -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("position", "flow", "previous", "setpoint", "expected"),
    [
        (46.0, 35.0, 35.0, 48.0, 20.0),  # 46 x 10/23
        (100.0, 35.0, 35.0, 60.0, 100.0 * 10 / 35),
        (46.0, 38.0, 35.0, 48.0, 26.0),  # the setpoint before + 3 K: 46 x 13/23
        (46.0, 46.9, 35.0, 48.0, 26.0),  # read too warm: still no more than that
        (46.0, 60.0, 35.0, 48.0, 26.0),
        (46.0, 31.0, 35.0, 48.0, 12.0),  # 46 x 6/23
        (46.0, 25.0, 35.0, 48.0, 12.0),  # at g: counted as the target + 1 K
        (46.0, 24.9, 35.0, 48.0, 12.0),
        (46.0, 5.0, 35.0, 48.0, 12.0),
        (40.0, 47.0, 45.0, 46.0, 40.0),  # 22/21: never wider than it is
        (40.0, 20.0, 24.0, 28.0, 40.0),  # both under the target + 1 K: 6/6
        (40.0, 26.0, 24.0, 37.0, 20.0),  # 6/12
        (100.0, 100.0, 35.0, 48.0, 100.0 * 13 / 23),
        (0.0, 35.0, 35.0, 48.0, 0.0),
    ],
)
def test_x_is_the_position_times_the_water_s_share_above_the_assumed_return(
    position: float, flow: float, previous: float, setpoint: float, expected: float
) -> None:
    found = position_for(position, target=TARGET, flow=flow, step=WaterStep(previous, setpoint))
    assert found == pytest.approx(expected)


def test_x_is_never_wider_than_the_valve_nor_below_closed_whatever_the_water() -> None:
    waters = (-20.0, 0.0, 24.0, 31.0, 36.0, 55.0, 110.0)
    for position in (0.0, 1.0, 50.0, 100.0):
        for flow in waters:
            for previous in waters:
                for setpoint in waters:
                    step = WaterStep(previous, setpoint)
                    found = position_for(position, target=TARGET, flow=flow, step=step)
                    assert 0.0 <= found <= position


# --- X in the step of the setpoint --------------------------------------------------------------


@pytest.mark.parametrize("heating", [True, False], ids=["heating", "boiler_off"])
@pytest.mark.parametrize("since_the_loop", [0.0, 10.0, 29.0, 30.0])
def test_x_goes_out_in_the_very_step_whether_or_not_the_loop_is_due(
    since_the_loop: float, heating: bool
) -> None:
    valve = Valve(regulating(OPEN))
    assert valve.at(since_the_loop, flow=35.0, step=STEP, heating=heating) == pytest.approx(X)
    assert valve.drive.position == pytest.approx(X)
    assert valve.drive.written_at == since_the_loop


def test_x_is_worked_out_from_the_position_alone_whatever_the_mixed_water_reads() -> None:
    for mixed in (22.0, 30.0, 41.0):
        assert Valve(regulating(OPEN)).at(10.0, mixed, flow=35.0, step=STEP) == pytest.approx(X)


def test_the_target_counts_no_higher_than_the_circuit_s_highest() -> None:
    """A highest equal to the target changes nothing in X."""
    valve = Valve(regulating(OPEN))
    assert valve.at(10.0, flow=35.0, step=STEP, maximum=TARGET) == pytest.approx(X)


def test_a_step_of_3_k_takes_x_and_one_of_2_9_k_leaves_the_loop_as_it_is() -> None:
    three, less, plain = (Valve(regulating(40.0)) for _ in range(3))
    assert three.at(10.0, flow=35.0, step=WaterStep(35.0, 38.0)) == pytest.approx(40.0 * 10 / 13)
    less.at(10.0, 28.0, flow=35.0, step=WaterStep(35.0, 37.9))
    plain.at(10.0, 28.0)
    for now in every(30.0, 900.0):
        less.at(now, 28.0, flow=38.0)  # nor the quicker reopening after it (W58: no hot water)
        plain.at(now, 28.0)
    assert plain.writes
    assert less.writes == plain.writes


@pytest.mark.parametrize("flow", [None, math.nan], ids=["missing", "nan"])
def test_a_step_without_the_measured_water_takes_no_x(flow: float | None) -> None:
    valve, plain = Valve(regulating(OPEN)), Valve(regulating(OPEN))
    valve.at(10.0, 28.0, flow=flow, step=STEP)
    plain.at(10.0, 28.0)
    for now in every(30.0, 300.0):
        valve.at(now, 28.0, flow=flow)
        plain.at(now, 28.0)
    assert plain.writes
    assert valve.writes == plain.writes


@pytest.mark.parametrize(
    "before",
    [ValveDrive(), drive_valve(ValveDrive(), target=TARGET, maximum=HIGHEST, mixed=25.0,
                               claims=False, closed=False, heating=True, now=0.0)[0]],
    ids=["not_held_yet", "closed_while_idle"],
)  # fmt: skip
def test_a_valve_that_starts_from_closed_in_this_very_step_starts_as_today(
    before: ValveDrive,
) -> None:
    valve, plain = Valve(before), Valve(before)
    valve.at(10.0, 20.0, flow=35.0, step=STEP)
    plain.at(10.0, 20.0)
    for now in every(40.0, 400.0):
        valve.at(now, 20.0, flow=35.0)
        plain.at(now, 20.0)
    assert plain.writes[0] == (10.0, 5.0)  # from closed by 5 %
    assert valve.writes == plain.writes


@pytest.mark.parametrize("position", [0.0, 100.0])
def test_a_regulating_valve_shut_or_wide_open_takes_x_too_and_stands(position: float) -> None:
    valve = Valve(regulating(position))
    expected = position * 10 / 23
    assert valve.at(10.0, flow=35.0, step=STEP) == (pytest.approx(expected) if position else None)
    held = valve.through(every(40.0, 120.0, 10.0), 22.0, flow=45.0)
    assert held == pytest.approx([expected] * len(held))


def test_an_x_within_1_percent_of_the_position_is_not_written_but_stands() -> None:
    valve = stepped(position=1.5)  # X = 0.65 %
    assert valve.writes == []
    assert valve.through(every(10.0, 110.0, 10.0), 25.0, flow=40.0) == [1.5] * 11


def test_x_the_safety_or_no_claim_in_the_same_step_closes_as_today() -> None:
    for changes in ({"closed": True}, {"claims": False}, {"mixed": None}, {"mixed": math.nan}):
        valve = Valve(regulating(OPEN))
        kw = {"mixed": TARGET, "flow": 35.0, "step": STEP} | changes
        assert valve.at(10.0, **kw) == 0.0


# --- two minutes of heating at X ----------------------------------------------------------------


def test_for_two_minutes_nothing_moves_however_the_mixed_water_swings() -> None:
    valve = stepped()
    assert valve.writes == [(0.0, pytest.approx(X))]
    for k, now in enumerate(every(10.0, 110.0, 10.0)):
        assert valve.at(now, (22.0, 38.0, 30.0)[k % 3], flow=30.0 + k) is None
    assert valve.drive.position == pytest.approx(X)


def resumes(valve: Valve, mixed: float, times: Iterable[float], **kw) -> float:
    """When the loop first moves again: the step its position first leaves X."""
    held = valve.drive.output
    for now in times:
        valve.at(now, mixed, **kw)
        if valve.drive.output != pytest.approx(held):
            return now
    raise AssertionError("the loop never went on")


@pytest.mark.parametrize(
    ("mixed", "after"),
    [
        (33.0, X + SLOW * -3.0),  # 3 K too warm: not past W58's closing in proportion
        (27.0, X + SLOW * 3.0),
        # 6 K too warm: closing in proportion (W58) closes by its own step, 20 x (5/11)^0.6 —
        # and never by the error's leap (2.5 x 6 + the integral: 20 % at most), which would be 0
        (36.0, X * (5.0 / 11.0) ** 0.6),
    ],
    ids=["too_warm", "too_cool", "far_too_warm"],
)
def test_after_them_the_loop_goes_on_from_x_without_a_leap(mixed: float, after: float) -> None:
    """The error came up inside the two minutes and stands: the loop's last error and time were
    kept up to date, so the first move is the integral's of 30 s alone, not the error's leap."""
    valve = stepped()
    assert valve.through((30.0, 60.0, 90.0), mixed, flow=35.0) == pytest.approx([X] * 3)
    at = resumes(valve, mixed, every(120.0, 180.0), flow=35.0)
    assert HOLD_S <= at <= HOLD_S + VALVE_INTERVAL_S
    assert valve.drive.output == pytest.approx(after)


@pytest.mark.parametrize("delay", [0.0, 600.0])
def test_the_two_minutes_count_only_while_the_boiler_is_commanded_to_heat(delay: float) -> None:
    """VT lets the boiler heat ``delay`` s after the step: X stands through the wait and two
    minutes more."""
    valve = stepped(heating=delay == 0.0)
    assert valve.position == pytest.approx(X)
    if delay:
        off = valve.through(every(10.0, delay - 10.0, 10.0), 26.0, flow=35.0, heating=False)
        assert off == pytest.approx([X] * len(off))
    at = resumes(valve, 26.0, every(max(delay, 10.0), delay + 300.0, 10.0), flow=35.0)
    assert delay + HOLD_S - 10.0 <= at <= delay + HOLD_S + VALVE_INTERVAL_S


def test_a_pause_of_the_boiler_inside_them_does_not_count() -> None:
    valve = stepped()
    valve.through(every(10.0, 60.0, 10.0), 27.0, flow=35.0)
    valve.through(every(70.0, 660.0, 10.0), 27.0, flow=35.0, heating=False)
    assert valve.position == pytest.approx(X)
    at = resumes(valve, 27.0, every(670.0, 900.0, 10.0), flow=35.0)
    assert 660.0 + 60.0 - 10.0 <= at <= 660.0 + 60.0 + VALVE_INTERVAL_S


def test_an_hour_forward_inside_them_counts_a_minute() -> None:
    valve = stepped()
    assert valve.at(HOUR, 36.0, flow=35.0) is None  # 60 s counted
    assert valve.at(HOUR + 30.0, 36.0, flow=35.0) is None  # 90 s
    at = resumes(valve, 36.0, every(HOUR + 60.0, HOUR + 200.0), flow=35.0)
    assert at <= HOUR + 90.0


def test_a_clock_set_back_inside_them_ends_them_and_both_rules() -> None:
    valve, plain = stepped(10_000.0), Valve(regulating(X, 10_000.0))
    for now in (10_030.0, 9_000.0, *every(9_030.0, 9_300.0)):
        # the water 4 K short, warm enough for the quicker reopening (W58: no hot water in it)
        kw = {"flow": 48.0}
        if now == 10_030.0:
            valve.at(now, **kw)
            plain.at(now)
        else:
            valve.at(now, 26.0, **kw)
            plain.at(now, 26.0)
    assert valve.position == pytest.approx(plain.position)
    assert valve.writes[1:] == pytest.approx(plain.writes)
    assert plain.position > X


def test_the_measured_water_lost_inside_them_leaves_x_and_then_today_s_loop() -> None:
    valve = stepped()
    held = valve.through(every(30.0, 90.0), 27.0, flow=None)
    assert held == pytest.approx([X] * 3)
    resumes(valve, 27.0, every(120.0, 180.0), flow=None)
    assert valve.drive.output == pytest.approx(X + SLOW * 3.0)


# --- what ends X and both rules ------------------------------------------------------------------


@pytest.mark.parametrize("when", [60.0, 300.0], ids=["inside_the_2_minutes", "after_them"])
@pytest.mark.parametrize(
    "end",
    [{"closed": True}, {"mixed": None}, {"mixed": math.nan}, {"claims": False}],
    ids=["too_hot", "lost", "nan", "claim_over"],
)
def test_closing_ends_x_at_once_and_the_valve_opens_again_as_today(end: dict, when: float) -> None:
    """Closed for safety or the claim over: 0 % in that step. When the circuit heats again the
    valve opens from closed as one that never took X — also with the water warm and 5 K short (W58:
    in hot water nothing opens either way, which the tests of R1 show)."""
    valve = stepped()
    valve.through(every(30.0, when - 30.0), 29.0, flow=48.0)
    assert valve.at(when, **({"mixed": 29.0, "flow": 48.0} | end)) == 0.0
    plain = Valve(ValveDrive(True, 0.0, None, None, 0.0, when, DriveState.IDLE))
    valve.writes.clear()
    for now in every(when + 10.0, when + 400.0):
        valve.at(now, 25.0, flow=48.0)
        plain.at(now, 25.0)
    assert plain.writes[0] == (when + 10.0, 5.0)
    assert valve.writes == plain.writes


@pytest.mark.parametrize("when", [60.0, 300.0], ids=["inside_the_2_minutes", "after_them"])
def test_the_hand_back_leaves_nothing_of_x(when: float) -> None:
    valve = stepped()
    valve.through(every(30.0, when), 29.0, flow=48.0)
    assert hand_back_valve(valve.drive) == (ValveDrive(), 0.0)


@pytest.mark.parametrize("when", [60.0, 300.0], ids=["inside_the_2_minutes", "after_them"])
@pytest.mark.parametrize("end", ["too_hot", "lost", "claim_over", "hand_back"])
def test_a_close_whose_write_fails_ends_x_and_both_rules_all_the_same(
    end: str, when: float
) -> None:
    """The valve still stands where it was. The close is asked for again at the next step; where its
    cause is over by then, the loop goes on from there as one that never took X — also with the
    water warm and 4 K short."""
    changes = {
        "too_hot": {"closed": True},
        "lost": {"mixed": None},
        "claim_over": {"claims": False},
        "hand_back": {},
    }[end]
    valve = stepped()
    valve.through(every(30.0, when - 30.0), 26.0, flow=35.0)
    before = valve.drive
    assert before.position is not None
    assert before.position > 0.0
    for now in (when, when + 10.0):  # asked for, and again
        if end == "hand_back":
            after, written = hand_back_valve(valve.drive)
        else:
            shut = Valve(valve.drive)
            written = shut.at(now, **({"mixed": 26.0, "flow": 48.0} | changes))
            after = shut.drive
        assert written == 0.0
        valve.drive = unwritten_valve(valve.drive, after)
        assert valve.drive.holding
        assert valve.drive.position == before.position
    plain = Valve(
        ValveDrive(
            True,
            before.output,
            before.error,
            before.loop_at,
            before.position,
            before.written_at,
            DriveState.REGULATING,
        )
    )
    valve.writes.clear()
    for now in every(when + 20.0, when + 500.0):
        valve.at(now, 26.0, flow=48.0)
        plain.at(now, 26.0)
    assert len(plain.writes) > 10
    assert valve.writes == pytest.approx(plain.writes)


def test_an_x_and_then_a_close_that_both_never_went_out_leave_the_valve_where_it_stands() -> None:
    valve = Valve(regulating(OPEN))
    wanted, _x = drive_valve(
        valve.drive, target=TARGET, maximum=HIGHEST, mixed=TARGET, claims=True, closed=False,
        heating=True, now=10.0, step=STEP, flow=35.0,
    )  # fmt: skip
    valve.drive = unwritten_valve(valve.drive, wanted)
    assert valve.drive.position == OPEN
    valve.drive = unwritten_valve(valve.drive, hand_back_valve(valve.drive)[0])
    assert valve.at(40.0, 28.0, flow=48.0) == pytest.approx(OPEN + 5.0)  # 2.5 x 2 and a little


def test_a_clock_set_back_after_them_ends_both_rules() -> None:
    """To before the step: the 10 minutes do not go on (W58: the 60 are gone)."""
    valve = settled(10_000.0)
    plain = Valve(regulating(valve.position, 10_150.0))
    valve.writes.clear()
    for now in every(9_000.0, 9_600.0):
        valve.at(now, 26.0, flow=48.0)
        plain.at(now, 26.0)
    assert len(plain.writes) > 10
    assert valve.writes == pytest.approx(plain.writes)


# --- after X: the quicker reopening ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("mixed", "flow", "move"),
    [
        (28.9, 47.0, QUICK * 1.1),  # just over 1 K short, the water at the new setpoint - 1 K
        (28.8, 55.0, QUICK * 1.2),
        (29.0, 48.0, SLOW * 1.0),  # exactly 1 K short: as today
        (28.8, 46.9, SLOW * 1.2),  # the water a little cooler than that: as today
        (28.8, 35.0, SLOW * 1.2),
        (28.8, None, SLOW * 1.2),  # missing or stale
        (28.8, math.nan, SLOW * 1.2),
        (32.0, 48.0, -SLOW * 2.0),  # too warm: it closes at today's pace
        (29.6, 48.0, 0.0),  # inside the neutral zone
        (26.0, 48.0, VALVE_OPEN_STEP_PCT),  # 6.25 % asked: never above 5 % a step
        (10.0, 48.0, VALVE_OPEN_STEP_PCT),
    ],
)
def test_after_the_two_minutes_the_valve_reopens_five_times_as_quickly_where_it_may(
    mixed: float, flow: float | None, move: float
) -> None:
    valve = stepped()
    valve.through(every(30.0, 90.0), mixed, flow=flow)
    if move:
        at = resumes(valve, mixed, (120.0, 150.0), flow=flow)
    else:
        valve.through((at := 120.0,), mixed, flow=flow)
    assert valve.drive.output == pytest.approx(X + move)
    before = valve.drive.output
    valve.through((at + 30.0, at + 60.0, at + 90.0), mixed, flow=flow)
    assert valve.drive.output == pytest.approx(before + 3 * move)
    assert abs(valve.position - valve.drive.output) < 1.0  # and that is what the valve got


def test_the_quicker_reopening_lasts_ten_minutes_after_the_two() -> None:
    valve = stepped()
    outputs = {}
    for now in every(30.0, 900.0):
        valve.at(now, 28.8, flow=48.0)
        outputs[now] = valve.drive.output
    moves = {now: outputs[now] - outputs[now - 30.0] for now in every(60.0, 900.0)}
    ended = next(now for now, move in moves.items() if move > 0.0)
    assert all(moves[now] == pytest.approx(QUICK * 1.2) for now in every(ended, HOLD_S + 570.0)), (
        moves
    )
    assert all(moves[now] == pytest.approx(SLOW * 1.2) for now in every(HOLD_S + 660.0, 900.0))


def test_the_quicker_reopening_follows_each_step_s_own_readings() -> None:
    """The measured water gone for a minute, then back: quick, as today, quick."""
    valve = settled(mixed=28.8)
    found = []
    for now, flow in ((180.0, 48.0), (210.0, None), (240.0, 40.0), (270.0, 47.0)):
        before = valve.drive.output
        valve.at(now, 28.8, flow=flow)
        found.append(valve.drive.output - before)
    assert found == pytest.approx([QUICK * 1.2, SLOW * 1.2, SLOW * 1.2, QUICK * 1.2])


# --- after X: in hot water it only closes --------------------------------------------------------


@pytest.mark.parametrize("begins", [30.0, 90.0, 150.0, 400.0])
def test_hot_water_after_the_step_never_opens_the_valve_wider_and_then_it_opens_again(
    begins: float,
) -> None:
    """No heat comes, the mixed water falls to 22 °C, 60 °C is left in the pipes: today's loop would
    open 5 % every 30 s. The valve stands until hot water is over, then opens by 5 % at most."""
    valve = stepped()
    valve.through(every(30.0, begins - 30.0), 29.0, flow=47.0)
    before = valve.position
    ends = begins + 900.0
    during = valve.through(every(begins, ends), 22.0, flow=60.0, hot_water=True)
    assert during == pytest.approx([before] * len(during))
    after = valve.through(every(ends + 30.0, ends + 90.0), 22.0, flow=60.0)
    assert after[0] > before
    assert after[0] <= before + VALVE_OPEN_STEP_PCT + 1e-6
    assert after[2] > after[0]


def test_in_hot_water_the_valve_closes_where_the_mixed_water_is_too_warm() -> None:
    valve = settled()
    before = valve.drive.output
    valve.at(180.0, 33.0, flow=60.0, hot_water=True)  # 3 K too warm at once: 2.5 x 3 + 0.9375
    assert valve.position == pytest.approx(before - 7.5 - 3 * SLOW)
    valve.at(210.0, 33.0, flow=60.0, hot_water=True)
    assert valve.drive.output == pytest.approx(before - 7.5 - 6 * SLOW)


@pytest.mark.parametrize("falls_to", [31.0, 30.5, 30.0, 29.0])
def test_in_hot_water_the_mixed_water_falling_from_too_warm_opens_nothing(falls_to: float) -> None:
    """Today the error's change alone opens the valve then, by up to 5 %."""
    valve = settled()
    valve.at(180.0, 33.0, flow=60.0, hot_water=True)
    before = valve.position
    assert before < X
    valve.at(210.0, falls_to, flow=60.0, hot_water=True)
    assert valve.drive.output <= before + 1e-6
    assert valve.position <= before


@pytest.mark.parametrize("with_x", [True, False], ids=["x_before", "no_x_before"])
@pytest.mark.parametrize("begins", [3540.0, 3660.0, 10_000.0])
def test_the_hour_after_x_is_gone_hot_water_only_closes_whenever_it_begins(
    begins: float, with_x: bool
) -> None:
    """W58: hot water begun 59 or 61 minutes after X, or with no X before at all, finds the same
    valve: told, it never opens, and when hot water is over it opens by 5 % a step at most."""
    valve = settled() if with_x else Valve(regulating(X))
    valve.through(every(180.0, begins - 30.0), flow=48.0)
    before = valve.position
    during = valve.through(every(begins, begins + 900.0), 26.0, flow=48.0, hot_water=True)
    assert during == pytest.approx([before] * len(during))
    after = valve.through(every(begins + 930.0, begins + 1_020.0), 26.0, flow=48.0)
    assert after[0] > before
    assert after[0] <= before + VALVE_OPEN_STEP_PCT + 1e-6
    assert after[-1] > after[0]


def test_a_hot_water_signal_stuck_on_never_opens_the_valve_whatever_x_was() -> None:
    """Told, the core has no hour: the plugin's own mark ends it (``hot_water_believed``)."""
    valve = stepped()
    during = valve.through(every(30.0, 7500.0), 24.0, flow=48.0, hot_water=True)
    assert during == pytest.approx([X] * len(during))


def test_a_minute_of_hot_water_every_three_never_opens_while_it_lasts() -> None:
    valve = stepped()
    opened = False
    for now in every(30.0, 3540.0):
        before = valve.position
        hot = now % 180.0 < 60.0
        valve.at(now, 28.0, flow=48.0, hot_water=hot)
        if hot:
            assert valve.position <= before, now
        opened = opened or valve.position > before
    assert opened  # in between it does open


# --- a new step, and no step at all ---------------------------------------------------------------


def test_a_new_step_within_the_ten_minutes_takes_x_anew_and_starts_both_rules_again() -> None:
    valve = stepped()
    valve.through(every(30.0, 300.0), 28.0, flow=48.0)
    before = valve.position
    assert before > X
    # 49 °C measured, at most 48 + 3: before x (49 - 25) / (55 - 25)
    new = before * 24 / 30
    assert valve.at(310.0, flow=49.0, step=WaterStep(48.0, 55.0)) == pytest.approx(new)
    held = valve.through(every(340.0, 420.0, 10.0), 27.0, flow=49.0)
    assert held == pytest.approx([new] * len(held))
    # 61 minutes after the first X, 56 after the second: hot water still opens nothing
    valve.through(every(450.0, 3630.0), flow=48.0)
    before = valve.position
    later = valve.through((3660.0, 3690.0), 26.0, flow=48.0, hot_water=True)
    assert later == [before, before]


def trace_start(now: float) -> float:
    return min(TARGET, 18.0 + now / 60.0)


def trace_burner_out(now: float) -> float:
    return 30.0 - min(6.0, now / 60.0) if now < 900.0 else 24.0 + min(9.0, (now - 900.0) / 30.0)


def trace_swing(now: float) -> float:
    return TARGET + 4.0 * math.sin(now / 200.0)


@pytest.mark.parametrize("begins", [ValveDrive(), regulating(50.0)], ids=["cold_start", "running"])
@pytest.mark.parametrize("mixed", [trace_start, trace_burner_out, trace_swing])
def test_with_no_step_before_the_writes_are_today_s(
    mixed: Callable[[float], float], begins: ValveDrive
) -> None:
    """W58: the cases with hot water are gone (it only closes now: R1)."""
    valve, plain = Valve(begins), Valve(begins)
    for now in every(10.0, 3600.0, 10.0):
        flow = mixed(now) + 5.0 + now / 300.0  # the boiler's water moving by itself
        valve.at(now, mixed(now), flow=flow, step=None)
        plain.at(now, mixed(now))
    assert len(plain.writes) > 5
    assert valve.writes == plain.writes


# --- who can take X ------------------------------------------------------------------------------


def takes(drive: ValveDrive, now: float = 60.0, **kw) -> bool:
    given = {"target": TARGET, "mixed": TARGET, "flow": 35.0, "claims": True} | kw
    return can_take(drive, now=now, **given)


@pytest.mark.parametrize(
    ("mixed", "flow", "expected"),
    [
        (30.0, 35.0, True),
        (30.0, 29.0, True),  # 1 K cooler than what it feeds: the sensors' accuracy
        (30.0, 28.9, False),  # just over
        (30.0, 25.0, False),  # at g, beside mixed water at its target
        (30.0, 24.9, False),
        (26.0, 25.0, True),  # as cold as it: X counts it as the target + 1 K
        (25.0, 24.9, True),
        (30.0, None, False),
        (30.0, math.nan, False),
        (None, 35.0, False),
        (math.nan, 35.0, False),
        (None, None, False),
    ],
)
def test_a_regulating_valve_takes_x_with_both_readings_there_and_not_contradicting(
    mixed: float | None, flow: float | None, expected: bool
) -> None:
    assert takes(regulating(40.0), mixed=mixed, flow=flow) is expected
    assert takes(regulating(0.0), mixed=mixed, flow=flow) is expected


def test_a_valve_held_while_the_boiler_is_off_can_take_x_and_one_not_held_cannot() -> None:
    held = Valve(regulating(40.0))
    held.at(30.0, heating=False)
    assert held.drive.state is DriveState.HELD
    assert takes(held.drive)
    assert not takes(ValveDrive())
    assert not takes(ValveDrive(), claims=False, now=10_000.0)


def test_a_valve_at_x_takes_no_second_one_until_its_two_minutes_are_over() -> None:
    valve = stepped()
    for now in every(10.0, 110.0, 10.0):
        assert not takes(valve.drive, now), now
        valve.at(now, flow=35.0)
    valve.through(every(120.0, 150.0, 10.0), flow=35.0)
    assert takes(valve.drive, 160.0)


def test_a_circuit_without_a_claim_needs_its_valve_written_closed_for_240_s() -> None:
    """Whatever its readings say; one that heated and closed again counts from that close."""
    valve = Valve(ValveDrive())
    assert not takes(valve.drive, 0.0, claims=False)
    valve.at(0.0, 25.0, claims=False)
    for now in every(10.0, 230.0, 10.0):
        assert not takes(valve.drive, now, claims=False, mixed=25.0), now
        valve.at(now, 25.0, claims=False)
    assert takes(valve.drive, 240.0, claims=False, mixed=25.0)
    assert takes(valve.drive, 240.0, claims=False, mixed=40.0, flow=20.0)  # nothing to contradict
    valve.through(every(250.0, 400.0, 10.0), 25.0)  # it heats
    assert valve.position > 0.0
    assert not takes(valve.drive, 400.0, claims=False)
    valve.at(410.0, 25.0, claims=False)
    assert not takes(valve.drive, 649.0, claims=False)
    assert takes(valve.drive, 650.0, claims=False)


def test_after_a_restart_an_idle_valve_found_closed_counts_from_the_first_closed_step() -> None:
    """The store keeps the position, not when it was written."""
    valve = Valve(ValveDrive(holding=True, output=0.0, position=0.0))
    assert not takes(valve.drive, 5_000.0, claims=False)
    assert valve.at(5_000.0, 25.0, claims=False) is None  # closed already: no write
    assert not takes(valve.drive, 5_239.0, claims=False)
    assert takes(valve.drive, 5_240.0, claims=False)


def test_a_clock_set_back_starts_the_240_s_again() -> None:
    valve = Valve(ValveDrive())
    valve.through(every(10_000.0, 10_300.0, 60.0), 25.0, claims=False)
    assert takes(valve.drive, 10_300.0, claims=False)
    assert not takes(valve.drive, 5_000.0, claims=False)
    valve.at(5_000.0, 25.0, claims=False)
    assert not takes(valve.drive, 5_239.0, claims=False)
    assert takes(valve.drive, 5_240.0, claims=False)


# --- the gate again: the boiler's water leaps beside a regulating valve ---------------------------


@dataclass
class Leap:
    """What a leap did: the longest time in a row above the highest + 2 K, whether the safety closed
    the valve, whether it was told as not closing, and the mixed water at the end."""

    longest: float = 0.0
    tripped: bool = False
    stuck: bool = False
    mixed: float = 0.0


def leap(
    *,
    rise: float,
    drive_s: float,
    position: float = 100.0,
    highest_above: float = 5.0,
    returning_below: float = 5.0,
    reads: Callable[[float], float] = float,
    with_x: bool = True,
) -> Leap:
    """The gate of rule 8 (``test_mixing.rise_on_a_wide_open_valve``) with a leap: the valve at
    ``position`` holds the mixed water at its target from water 5 K warmer; the setpoint goes up by
    ``rise`` and the water follows within 30 s. The mixed water is the return and the boiler's water
    mixed by the actuator's real position, which travels from closed to open in ``drive_s``.
    Control steps every 10 s, for half an hour; ``reads``: what the boiler's sensor shows of its
    water."""
    maximum = TARGET + highest_above
    returning = TARGET - returning_below
    before = TARGET + 5.0
    share = (TARGET - returning) / (before - returning) / position
    valve = Valve(regulating(position))
    safety = Safety()
    found = Leap()
    actual, above = position, 0.0
    for second in range(30 * 60 + 1):
        boiler = before + rise * min(1.0, second / 30.0)
        mixed = returning + (boiler - returning) * share * actual
        above = above + 1.0 if mixed > maximum + OVERHEAT_K else 0.0
        found.longest = max(found.longest, above)
        if second % 10 == 0:
            now = float(second)
            safety = follow_safety(safety, mixed, maximum, now)
            step = WaterStep(before, before + rise) if second == 0 and with_x else None
            valve.at(
                now, mixed, maximum=maximum, closed=safety.closes, flow=reads(boiler), step=step
            )
            if safety.tripped:
                found.tripped = True
                assert valve.position == 0.0
            found.stuck = found.stuck or safety.stuck
        travel = 100.0 / drive_s
        actual += max(-travel, min(travel, valve.position - actual))
    found.mixed = mixed
    return found


GATE = [
    pytest.param(rise, drive_s, position, returning_below,
                 id=f"{rise:.0f}K-{drive_s:.0f}s-{position:.0f}pct-{returning_below:.0f}K_return")
    for rise in (16.0, 25.0)
    for drive_s in (60.0, 120.0, 240.0)
    # half open on half boiler water, and wide open on half or two thirds of it
    for position, returning_below in ((50.0, 5.0), (100.0, 5.0), (100.0, 10.0))
    if (rise, drive_s, position) != (25.0, 240.0, 100.0)  # the hard case, below
]  # fmt: skip


@pytest.mark.parametrize("highest_above", [2.5, 5.0])
@pytest.mark.parametrize(("rise", "drive_s", "position", "returning_below"), GATE)
def test_the_mixed_water_never_stays_above_the_highest_plus_2_k(
    rise: float, drive_s: float, position: float, returning_below: float, highest_above: float
) -> None:
    found = leap(
        rise=rise,
        drive_s=drive_s,
        position=position,
        returning_below=returning_below,
        highest_above=highest_above,
    )
    assert found.longest < OVERHEAT_S, found
    assert not found.tripped
    assert found.mixed == pytest.approx(TARGET, abs=1.0)  # and the loop is back at its target


@pytest.mark.parametrize("returning_below", [5.0, 10.0])
@pytest.mark.parametrize("highest_above", [2.5, 5.0])
def test_in_the_hard_case_the_safety_closes_the_valve_and_does_not_call_it_stuck(
    highest_above: float, returning_below: float
) -> None:
    """Wide open, 25 K in 30 s and a drive of 240 s: where the water stays too hot the valve is
    closed, as it should, and never told as one that does not close."""
    found = leap(
        rise=25.0,
        drive_s=240.0,
        highest_above=highest_above,
        returning_below=returning_below,
    )
    assert found.tripped or found.longest <= OVERHEAT_S + 10.0  # a control step more at most
    if highest_above == 2.5:
        assert found.tripped
    assert not found.stuck


def test_the_bench_tells_a_step_without_x_apart() -> None:
    """The same leap with the valve as today is what rule 8 kept out. W58: closing in proportion
    closes the valve further by itself, so the leap that trips the safety without X is one with
    the highest equal to the target, and for the higher one the peaks are compared."""
    assert leap(rise=16.0, drive_s=120.0, highest_above=0.0, with_x=False).tripped
    assert not leap(rise=16.0, drive_s=120.0, highest_above=0.0).tripped
    without = leap(rise=16.0, drive_s=120.0, highest_above=2.5, with_x=False)
    with_x = leap(rise=16.0, drive_s=120.0, highest_above=2.5)
    assert not with_x.tripped
    assert with_x.longest < without.longest - 10.0


@pytest.mark.parametrize("under", [1.5, 3.0, 5.0])
@pytest.mark.parametrize("rise", [16.0, 25.0])
def test_a_reading_stuck_a_little_under_the_new_setpoint_still_closes_the_valve(
    rise: float, under: float
) -> None:
    """It counts as the setpoint before + 3 K at most, so X closes nearly as far."""
    stuck_at = TARGET + 5.0 + rise - under
    found = leap(rise=rise, drive_s=120.0, position=50.0, reads=lambda _water: stuck_at)
    assert not found.tripped, found


@pytest.mark.parametrize("position", [50.0, 100.0])
def test_a_highest_equal_to_the_target_keeps_the_mixed_water_too(position: float) -> None:
    found = leap(rise=16.0, drive_s=60.0, position=position, highest_above=0.0)
    assert not found.tripped, found


# === W58: a calmer valve (plan-w58-calm-valve.md) ================================================
#
# Written from the plan alone. The plan's core numbers: T = 30, highest 45, setpoint 35, position
# 60 %, last error 0, mixed 30, a step every 30 s, unless a test says otherwise. "Told" is hot water
# believed (``hot_water=True``, ``hot_water_believed=True``); "no longer told" is hot water
# whose belief is over (``hot_water_believed=False``); "dry" is no hot water. Each test names what
# is written to the valve (the entity's position after each step).

HIGH = 45.0
SET = 35.0
FAR = 10.0  # mixed water so far below its target that the loop asks for more than 5 % a step


def near(value: float) -> float:
    """The plan names its positions to a tenth of a percent."""
    return pytest.approx(value, abs=0.06)


def calm(position: float = 60.0, at: float = 0.0, error: float = 0.0) -> Valve:
    return Valve(regulating(position, at, error))


def told(valve: Valve, now: float, mixed: float = TARGET, flow: float | None = 70.0, **kw):
    """A step in hot water believed: the plan's T = 30, highest 45, setpoint 35."""
    given = {"maximum": HIGH, "setpoint": SET, "hot_water": True, "hot_water_believed": True}
    return valve.at(now, mixed, flow=flow, **(given | kw))


def late(valve: Valve, now: float, mixed: float = TARGET, flow: float | None = 70.0, **kw):
    """A step in hot water that is no longer told (R4's 22 minutes are over)."""
    return told(valve, now, mixed, flow, hot_water_believed=False, **kw)


def dry(valve: Valve, now: float, mixed: float = TARGET, flow: float | None = None, **kw):
    """A step with no hot water."""
    given = {"maximum": HIGH, "hot_water": False}
    return valve.at(now, mixed, flow=flow, **(given | kw))


def steps(first: float, count: int) -> list[float]:
    return [first + VALVE_INTERVAL_S * k for k in range(count)]


def band(target: float, mixed: float) -> float:
    """The error the loop keeps: none within the neutral zone."""
    raw = target - mixed
    return 0.0 if abs(raw) <= 0.5 + 1e-9 else raw


# --- R1: in hot water the valve only closes -------------------------------------------------------


def test_w58_r1_told_with_no_step_before_nothing_opens_below_the_target() -> None:
    valve = calm()
    for now in steps(30.0, 12):
        assert told(valve, now, 24.0, flow=36.0) is None
    assert (valve.position, valve.drive.output) == (60.0, 60.0)


def test_w58_r1_told_the_water_too_warm_closes_and_at_30_5_it_stands() -> None:
    valve = calm()
    assert told(valve, 30.0, 32.0, flow=36.0) == pytest.approx(
        60.0 - 5.625
    )  # 2.5 x 2 + the integral
    stands = calm()
    assert told(stands, 30.0, 30.5, flow=36.0) is None
    assert stands.drive.output == 60.0


def test_w58_r1_told_the_water_back_from_34_to_24_opens_nothing() -> None:
    valve = calm()
    assert told(valve, 30.0, 34.0, flow=36.0) is not None
    closed_to = valve.position
    assert closed_to < 60.0
    for now in steps(60.0, 6):
        assert told(valve, now, 24.0, flow=36.0) is None
        assert valve.drive.output <= closed_to + 1e-9
    assert valve.position == closed_to


def test_w58_r1_a_circuit_that_starts_while_told_stays_at_0_percent() -> None:
    valve = Valve(ValveDrive())
    assert told(valve, 30.0, 20.0, flow=36.0) == 0.0  # the first write, closed
    for now in steps(60.0, 30):
        assert told(valve, now, 20.0, flow=36.0) is None
    assert valve.position == 0.0
    assert valve.drive.output == 0.0


@pytest.mark.parametrize("flow", [None, math.nan, math.inf, -math.inf], ids=str)
@pytest.mark.parametrize("believed", [True, False], ids=["told", "no_longer_told"])
def test_w58_r1_hot_water_with_the_boiler_s_water_unknown_never_opens_blindly(
    flow: float | None, believed: bool
) -> None:
    """After the 22 minutes while hot water lasts and the flow is unknown, the same holds."""
    valve = calm()
    for now in steps(30.0, 8):
        assert told(valve, now, 24.0, flow=flow, hot_water_believed=believed) is None
    assert valve.position == 60.0
    assert told(valve, 270.0, 32.0, flow=flow, hot_water_believed=believed) is not None
    assert valve.position < 60.0


def test_w58_r1_the_last_error_and_the_time_are_kept_up_to_date_so_the_loop_resumes_calmly() -> (
    None
):
    """Hot water told for minutes with the water 6 K short, then over: the first move is the
    integral's of one step (2.5 / 240 x 6 x 30), not the error's leap of 5 %."""
    valve = calm()
    for now in steps(30.0, 10):
        told(valve, now, 24.0, flow=36.0, setpoint=None)
    assert valve.drive.output == 60.0
    dry(valve, 330.0, 24.0, flow=36.0)
    assert valve.drive.output == pytest.approx(60.0 + SLOW * 6.0)


@pytest.mark.parametrize("believed", [True, False], ids=["told", "no_longer_told"])
def test_w58_hot_water_off_is_no_rule_whatever_the_belief_says(believed: bool) -> None:
    """R1 to R4 do nothing without hot water: the plain loop, whatever ``hot_water_believed``."""
    plain, other = calm(), calm()
    for now in steps(30.0, 6):
        dry(plain, now, 26.0, flow=90.0)
        other.at(now, 26.0, maximum=HIGH, flow=90.0, hot_water=False, hot_water_believed=believed)
    assert plain.writes
    assert other.writes == plain.writes


def test_w58_calls_without_the_new_arguments_keep_their_meaning() -> None:
    """``setpoint`` defaults to ``None`` and ``hot_water_believed`` to ``True``: hot water alone is
    believed, as before the change."""
    by_default, spelled = calm(), calm()
    for now in steps(30.0, 6):
        by_default.at(now, 26.0, maximum=HIGH, flow=70.0, hot_water=True)
        spelled.at(
            now,
            26.0,
            maximum=HIGH,
            flow=70.0,
            hot_water=True,
            hot_water_believed=True,
            setpoint=None,
        )
    assert by_default.writes == spelled.writes == []
    assert by_default.position == 60.0


# --- R2: the limit, told --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("flow", "expected"),
    [
        (70.0, 29.9),
        (75.0, 28.0),
        (40.0, None),  # exactly the setpoint + 5 K: no limit
        (40.1, 57.5),
        (41.0, 55.5),
        (46.1, 47.0),
        (60.0, 34.7),  # at the first told step, whole, by 25 points in one step
    ],
)
def test_w58_r2_told_the_valve_stands_no_wider_than_the_water_allows(
    flow: float, expected: float | None
) -> None:
    valve = calm()
    written = told(valve, 30.0, flow=flow)
    if expected is None:
        assert written is None
        assert valve.position == 60.0
        return
    assert written == near(expected)  # at once and whole, also by over 20 %
    for now in steps(60.0, 10):  # and it stands
        assert told(valve, now, flow=flow) is None
    assert valve.position == near(expected)


def test_w58_r2_told_the_water_cool_at_first_then_hot_and_back() -> None:
    valve = calm()
    assert told(valve, 30.0, flow=36.0) is None
    assert told(valve, 60.0, flow=70.0) == near(29.9)
    for now, flow in zip(steps(90.0, 4), (50.0, 70.0, 50.0, 70.0), strict=True):
        assert told(valve, now, flow=flow) is None  # nothing, the valve never opens
    assert valve.position == near(29.9)


def test_w58_r2_told_from_25_percent_with_flow_70_nothing_is_written() -> None:
    valve = calm(25.0)
    for now in steps(30.0, 6):
        assert told(valve, now, flow=70.0) is None
    assert valve.position == 25.0


def test_w58_r2_the_limit_then_closing_in_proportion_from_there() -> None:
    valve = calm()
    assert told(valve, 30.0, 34.0, flow=70.0) == near(29.9)
    assert told(valve, 60.0, 34.0, flow=70.0) == near(21.0)


def test_w58_r2_the_target_changes_the_limit_at_the_step_it_changes() -> None:
    higher = calm()
    told(higher, 30.0, 30.0, flow=36.0)
    assert told(higher, 60.0, 45.0, flow=70.0, target=45.0, maximum=50.0) == near(38.1)
    lower = calm()
    told(lower, 30.0, 30.0, flow=36.0)
    assert told(lower, 60.0, 25.0, flow=70.0, target=25.0) == near(28.0)


@pytest.mark.parametrize("flow", [40.0, 25.0, 0.0, -10.0])
def test_w58_r2_the_water_at_or_below_the_target_minus_5_k_gives_no_limit_and_no_error(
    flow: float,
) -> None:
    """``max(flow, T + 1)`` keeps the base of the power at 1 or above: nothing is written, nothing
    raises."""
    for believed in (True, False):
        valve = calm()
        assert (
            told(
                valve, 30.0, 45.0, flow=flow, target=45.0, maximum=50.0, hot_water_believed=believed
            )
            is None
        )
        assert valve.position == 60.0


@pytest.mark.parametrize("gap_s", [60.0, 180.0, 570.0, 600.0, 630.0])
def test_w58_r2_the_valve_is_never_narrowed_twice_a_second_draw_goes_back_to_the_same_limit(
    gap_s: float,
) -> None:
    """1, 3, 9.5, 10 and 10.5 minutes after the first draw: the limit is worked out anew for the
    water of the step, so the second draw finds 29.9 % and stands there."""
    valve = calm()
    told(valve, 30.0, flow=70.0)
    told(valve, 60.0, flow=70.0)
    assert valve.position == near(29.9)
    start = 60.0 + gap_s
    for now in every(90.0, start - 30.0):
        dry(valve, now, FAR, flow=36.0)
    assert valve.drive.output > 29.9 + 3.0  # it had opened again in between
    assert told(valve, start, flow=70.0) == near(29.9)
    for now in steps(start + 30.0, 6):
        assert told(valve, now, flow=70.0) is None
    assert valve.position == near(29.9)


def test_w58_r2_an_unclean_restart_at_25_8_percent_changes_nothing() -> None:
    """The drive found at a restart holds where it was written: 25.8 % is under the limit."""
    valve = Valve(ValveDrive(holding=True, output=25.8, position=25.8))
    for now in steps(30.0, 6):
        assert told(valve, now, flow=70.0) is None
    assert valve.position == 25.8


def test_w58_r2_an_unclean_restart_at_60_percent_is_narrowed_at_the_first_step() -> None:
    """The drive found at a restart stands wider than the limit: the first step writes it."""
    restart = ValveDrive(holding=True, output=60.0, position=60.0)
    valve = Valve(restart)
    assert told(valve, 30.0, flow=70.0) == near(29.9)
    assert told(valve, 60.0, flow=70.0) is None
    late_valve = Valve(restart)
    assert late(late_valve, 30.0, FAR, flow=70.0) == near(44.8)
    assert late(late_valve, 60.0, FAR, flow=70.0) is None


def test_w58_r2_a_minute_of_hot_water_every_5_minutes_narrows_to_the_same_29_9_each_time() -> None:
    valve = calm()
    for cycle in range(5):
        base = 300.0 * cycle
        told(valve, base + 30.0, 27.0, flow=70.0)
        told(valve, base + 60.0, 27.0, flow=70.0)
        assert valve.position == near(29.9), cycle
        for now in steps(base + 90.0, 8):  # else flow 36, mixed 27
            dry(valve, now, 27.0, flow=36.0)
        assert valve.drive.output > 29.9, cycle


def test_w58_r2_x_standing_is_not_moved_by_hot_water_and_the_limit_comes_after_it() -> None:
    """A step of the setpoint, then hot water inside X's two minutes, flow 70: X stands to its end,
    and at the first loop step after it the limit (X here is 46.2 %, wider than 29.9 %)."""
    valve = calm()
    x = 60.0 * 10 / 13  # position x (35 - 25) / (38 - 25): the water 35, the setpoint 35 -> 38
    assert told(valve, 0.0, flow=35.0, step=WaterStep(35.0, 38.0)) == pytest.approx(x)
    for now in (30.0, 60.0, 90.0):
        assert told(valve, now, flow=70.0) is None
        assert valve.drive.output == pytest.approx(x)
    told(valve, 120.0, flow=70.0)  # X's last 30 s are counted at 120: the first loop step after it
    assert valve.position == near(29.9)
    told(valve, 150.0, flow=70.0)
    assert valve.position == near(29.9)


# --- R2: the limit, no longer told ----------------------------------------------------------------


def climb(valve: Valve, count: int, **kw) -> list[float]:
    """The entity's position after each of ``count`` no-longer-told steps, the water far short."""
    found = []
    for now in steps(30.0, count):
        late(valve, now, FAR, **kw)
        found.append(valve.position)
    return found


def test_w58_r2_no_longer_told_flow_36_opens_5_percent_a_step_to_the_end() -> None:
    found = climb(calm(60.0, error=20.0), 10, flow=36.0)
    assert found == pytest.approx([65, 70, 75, 80, 85, 90, 95, 100, 100, 100])


def test_w58_r2_no_longer_told_flow_40_opens_to_86_6_and_stands() -> None:
    found = climb(calm(60.0, error=20.0), 10, flow=40.0)
    assert found[:5] == pytest.approx([65, 70, 75, 80, 85])
    assert found[5:] == [near(86.6)] * 5


@pytest.mark.parametrize(
    ("flow", "expected"), [(50.0, 63.7), (60.0, 52.1), (70.0, 44.8), (80.0, 39.7)]
)
def test_w58_r2_no_longer_told_hotter_water_gives_one_whole_step_to_its_limit(
    flow: float, expected: float
) -> None:
    valve = calm(60.0, error=20.0)
    assert late(valve, 30.0, FAR, flow=flow) == near(expected)
    for now in steps(60.0, 6):
        late(valve, now, FAR, flow=flow)
    assert valve.position == near(expected)


@pytest.mark.parametrize("start", [0.0, 5.0])
def test_w58_r2_what_the_valve_stood_at_before_does_not_matter(start: float) -> None:
    """From 0 % and from 5 %, flow 70: 5 % a step up to 44.8 %, the same end."""
    found = climb(calm(start, error=20.0), 12, flow=70.0)
    expected = [start + 5.0 * k for k in range(1, 9) if start + 5.0 * k < 44.8]
    assert found[: len(expected)] == pytest.approx(expected)
    assert found[len(expected) :] == [near(44.8)] * (12 - len(expected))


def test_w58_r2_the_water_turning_hot_closes_the_valve_by_over_20_percent_in_one_step() -> None:
    valve = calm(60.0, error=20.0)
    for now in steps(30.0, 3):
        late(valve, now, FAR, flow=36.0)
    assert valve.position == 75.0
    assert late(valve, 120.0, FAR, flow=70.0) == near(44.8)


@pytest.mark.parametrize(
    ("target", "maximum", "expected"), [(27.0, HIGH, 43.1), (45.0, 50.0, 57.1)]
)
def test_w58_r2_no_longer_told_another_target_another_limit(
    target: float, maximum: float, expected: float
) -> None:
    valve = calm(60.0, error=20.0)
    assert late(valve, 30.0, FAR, flow=70.0, target=target, maximum=maximum) == near(expected)


@pytest.mark.parametrize("flow", [None, math.nan, math.inf], ids=str)
def test_w58_r2_no_longer_told_the_flow_unknown_nothing_opens_and_too_warm_closes(
    flow: float | None,
) -> None:
    valve = calm(60.0, error=20.0)
    for now in steps(30.0, 6):
        assert late(valve, now, FAR, flow=flow) is None
    assert valve.position == 60.0
    assert late(valve, 210.0, 32.0, flow=flow) is not None
    assert valve.position < 60.0


def test_w58_r2_the_setpoint_missing_gives_the_limit_as_with_it_when_no_longer_told() -> None:
    with_it, without = calm(60.0, error=20.0), calm(60.0, error=20.0)
    assert late(with_it, 30.0, FAR, flow=70.0) == near(44.8)
    assert late(without, 30.0, FAR, flow=70.0, setpoint=None) == near(44.8)


@pytest.mark.parametrize("setpoint", [None, math.nan, math.inf, -math.inf], ids=str)
def test_w58_r2_told_with_no_usable_setpoint_there_is_no_limit_but_nothing_opens(
    setpoint: float | None,
) -> None:
    """The setpoint is not a finite number: no limit while told. 60 % stands, 32 K closes."""
    valve = calm()
    for now in steps(30.0, 4):
        assert told(valve, now, flow=70.0, setpoint=setpoint) is None
    assert valve.position == 60.0
    assert rule(valve) == "hot_water"  # not hot_water_limit: no limit applies
    assert told(valve, 150.0, 32.0, flow=70.0, setpoint=setpoint) == pytest.approx(60.0 - 5.625)
    assert rule(valve) == "hot_water"


@pytest.mark.parametrize("setpoint", [math.nan, math.inf], ids=str)
def test_w58_r2_no_longer_told_a_setpoint_that_is_no_number_changes_nothing_in_the_limit(
    setpoint: float,
) -> None:
    valve = calm(60.0, error=20.0)
    assert late(valve, 30.0, FAR, flow=70.0, setpoint=setpoint) == near(44.8)


def random_drive(rng: random.Random, at: float) -> ValveDrive:
    """A regulating valve at a random place, its last error random, its loop due."""
    position = rng.uniform(0.0, 100.0)
    error = rng.choice((0.0, rng.uniform(-8.0, 8.0)))
    return ValveDrive(True, position, error, at - 30.0, position, at - 30.0, DriveState.REGULATING)


def call(drive: ValveDrive, now: float, mixed: float, **kw) -> ValveDrive:
    given = {"target": TARGET, "maximum": HIGH, "claims": True, "closed": False, "heating": True}
    return drive_valve(drive, mixed=mixed, now=now, **(given | kw))[0]


def test_w58_r2_property_never_wider_than_the_same_step_without_the_limit() -> None:
    """One step each, random drives, setpoint missing so that no quicker reopening differs: no
    longer told is never wider than the same step without hot water, and equal to it where that
    ends under the limit."""
    rng = random.Random(5801)
    for _ in range(300):
        now = 1000.0
        drive = random_drive(rng, now)
        mixed, flow = rng.uniform(5.0, 45.0), rng.uniform(20.0, 110.0)
        target, maximum = rng.uniform(25.0, 45.0), rng.uniform(25.0, 50.0)
        kw = {"target": target, "maximum": maximum, "flow": flow}
        limited = call(drive, now, mixed, hot_water=True, hot_water_believed=False, **kw)
        free = call(drive, now, mixed, hot_water=False, **kw)
        limit = 1.5 * wide_open(min(target, maximum), flow)
        assert limited.output <= free.output + 1e-9
        if free.output <= limit - 1e-6:
            assert limited.output == pytest.approx(free.output)
        else:
            assert limited.output == pytest.approx(min(free.output, limit))


def test_w58_r1_property_told_never_opens_and_moves_only_where_the_water_is_too_warm() -> None:
    rng = random.Random(5802)
    for _ in range(300):
        now = 1000.0
        drive = random_drive(rng, now)
        mixed, flow = rng.uniform(5.0, 45.0), rng.choice((None, rng.uniform(20.0, 110.0)))
        target, maximum = rng.uniform(25.0, 45.0), rng.uniform(25.0, 50.0)
        kw = {"flow": flow, "target": target, "maximum": maximum}
        held = call(drive, now, mixed, hot_water=True, setpoint=SET, **kw)
        assert held.output <= drive.output + 1e-9
        assert 0.0 <= held.output <= 100.0
        too_warm = mixed > min(target, maximum) + 0.5 + 1e-9
        limited = flow is not None and flow > SET + 5.0
        if not too_warm and not limited:
            assert held.output == drive.output  # nothing moves it, up or down


# --- R5: closing in proportion, with or without hot water -----------------------------------------


def steady(position: float, mixed: float, target: float = TARGET, at: float = 0.0) -> Valve:
    """A valve whose last error is the one the reading gives: the water steady."""
    return Valve(regulating(position, at, band(min(target, HIGH), mixed)))


def in_proportion(position: float, over: float) -> float:
    """The plan's place: position x (5 / (5 + over)) ^ 0.6, the step at most 10 points."""
    return max(position * (5.0 / (5.0 + over)) ** 0.6, position - 10.0)


def r5_step(mode: str, valve: Valve, now: float, mixed: float, **kw):
    """One step in ``mode``: dry, told or no longer told (the water 36: no limit of R2)."""
    if mode == "dry":
        return dry(valve, now, mixed, flow=36.0, **kw)
    return (told if mode == "told" else late)(valve, now, mixed, flow=36.0, **kw)


MODES = ["dry", "told", "no_longer_told"]


@pytest.mark.parametrize("mode", MODES)
def test_w58_r5_3_k_too_warm_is_today_s_move(mode: str) -> None:
    valve = steady(60.0, 33.0)
    r5_step(mode, valve, 30.0, 33.0)
    assert valve.drive.output == pytest.approx(60.0 - SLOW * 3.0)


@pytest.mark.parametrize("mode", MODES)
def test_w58_r5_just_over_3_k_the_valve_closes_by_the_step_that_grows_with_its_position(
    mode: str,
) -> None:
    valve = steady(60.0, 33.1)
    found = []
    for now in steps(30.0, 6):
        r5_step(mode, valve, now, 33.1)
        found.append(valve.position)
    assert found == pytest.approx([50.0, 40.0, 30.0, 22.5, 16.8, 12.6], abs=0.06)


@pytest.mark.parametrize(
    ("maximum", "mixed", "applies"),
    [
        (31.0, 31.5, False),  # room 1 K + 0.5
        (31.0, 31.6, True),
        (32.4, 32.9, False),  # room 2.4 K + 0.5
        (32.4, 33.0, True),
        (45.0, 33.0, False),  # room beyond 3 K: 3
        (45.0, 33.1, True),
        (30.0, 30.5, False),  # highest equal to the target: from just over 0.5 K
        (30.0, 30.6, True),
        (28.0, 28.5, False),  # highest below the target: the target is the highest
        (28.0, 28.6, True),
        (20.0, 20.6, True),
    ],
)
def test_w58_r5_it_begins_strictly_over_the_room_the_highest_leaves_plus_half_a_kelvin(
    maximum: float, mixed: float, applies: bool
) -> None:
    target = min(TARGET, maximum)
    valve = Valve(regulating(60.0, 0.0, band(target, mixed)))
    dry(valve, 30.0, mixed, flow=36.0, maximum=maximum)
    over = mixed - target
    if applies:
        assert valve.drive.output == pytest.approx(in_proportion(60.0, over))
        assert valve.drive.output < 60.0 - SLOW * over - 1.0  # closes more than today's loop
    else:
        assert valve.drive.output == pytest.approx(60.0 + SLOW * band(target, mixed))


@pytest.mark.parametrize("mode", MODES)
def test_w58_r5_at_0_percent_nothing_is_written(mode: str) -> None:
    valve = steady(0.0, 36.0)
    for now in steps(30.0, 4):
        assert r5_step(mode, valve, now, 36.0) is None
    assert valve.drive.output == 0.0


def test_w58_r5_not_with_the_boiler_off_the_valve_is_held() -> None:
    valve = steady(60.0, 36.0)
    for now in steps(30.0, 4):
        assert dry(valve, now, 36.0, flow=36.0, heating=False) is None
    assert valve.drive.output == 60.0
    assert valve.drive.state is DriveState.HELD


def test_w58_r5_not_while_x_stands() -> None:
    valve = stepped()
    for now in (30.0, 60.0, 90.0):
        assert valve.at(now, 40.0, flow=35.0) is None  # 10 K too warm
        assert valve.drive.output == pytest.approx(X)


def test_w58_r5_the_target_falls_by_5_k_the_reading_unchanged() -> None:
    valve = calm()  # at its target 35 until now: 60 %, last error 0
    found = []
    for now in steps(30.0, 4):
        dry(valve, now, 35.0, flow=36.0)
        found.append(valve.drive.output)
    assert found == pytest.approx([45.9, 35.9, 25.9, 17.1], abs=0.06)
    before = valve.drive.output
    for now in steps(150.0, 4):  # the reading then below T
        dry(valve, now, 28.0, flow=36.0)
        assert valve.drive.output >= before - 1e-9  # nothing closes further
        before = valve.drive.output


def plain_loop(drive: ValveDrive, now: float, mixed: float, target: float, maximum: float) -> float:
    """Today's loop, written out from the plan's numbers: 2.5 % per K, integral time 240 s, a
    neutral zone of 0.5 K, +5 and -20 % a step, no marks."""
    error = band(min(target, maximum), mixed)
    dt = min(60.0, now - (drive.loop_at or 0.0))
    move = 2.5 * (error - (drive.error or 0.0)) + 2.5 / 240.0 * error * dt
    return max(0.0, min(100.0, drive.output + max(-20.0, min(5.0, move))))


def test_w58_r5_property_never_closes_less_than_today_s_loop() -> None:
    rng = random.Random(5803)
    for _ in range(400):
        now = 1000.0
        drive = random_drive(rng, now)
        mixed = rng.uniform(5.0, 50.0)
        target, maximum = rng.uniform(20.0, 45.0), rng.uniform(20.0, 50.0)
        today = plain_loop(drive, now, mixed, target, maximum)
        found = call(drive, now, mixed, target=target, maximum=maximum, flow=36.0).output
        assert found <= today + 1e-9
        room = min(3.0, max(0.0, maximum - min(target, maximum)) + 0.5)
        if mixed - min(target, maximum) <= room:
            assert found == pytest.approx(today)


def drift(valve_s: float, behind_s: float, leap_k: float) -> tuple[float, float, float]:
    """The mixed water leaps by ``leap_k`` while the valve holds the position that kept the target:
    a valve ``valve_s`` from closed to open, its sensor ``behind_s`` behind. The mixed water is the
    return (25 °C) and the boiler's water mixed by the valve's real position. Returns the lowest
    position the valve was written to, its position at the end and the mixed water at the end."""
    held = 40.0  # the place that kept 30 °C before the leap: 25 + 5 x p / 40
    gain = (TARGET - 25.0 + leap_k) / held  # K per % after the leap
    valve = Valve(regulating(held))
    actual, lowest, readings = held, held, []
    mixed = 25.0 + gain * actual
    for second in range(1, 1800 + 1):
        mixed = 25.0 + gain * actual
        readings.append(mixed)
        if second % 30 == 0:
            seen = readings[max(0, second - 1 - int(behind_s))]
            dry(valve, float(second), seen, flow=36.0)
            lowest = min(lowest, valve.position)
        travel = 100.0 / valve_s
        actual += max(-travel, min(travel, valve.position - actual))
    return lowest, actual, mixed


LOWEST_PCT = 10.0  # how low the slow valve below may go: the place that holds 30 °C is 18.2 %


def test_w58_r5_a_slow_valve_a_reading_behind_and_a_leap_of_6_k_it_opens_again() -> None:
    """A valve of 240 s, a reading 30 s behind, the mixed water leaping by 6 K: closing in
    proportion goes on while the reading is behind and the valve overshoots; the loop then opens it
    again and the water is back at its target. ``LOWEST_PCT`` names how low it may go (the
    plan's own trials say 5 to 7 % less heat on a steep valve with a reading 1 to 2 minutes
    behind)."""
    lowest, final, mixed = drift(240.0, 30.0, 6.0)
    assert lowest < 18.0  # it went below the place that holds 30 °C (18.2 %)
    assert lowest > LOWEST_PCT  # and no lower than this
    assert final > lowest + 1.0  # it opened again
    assert mixed == pytest.approx(TARGET, abs=1.0)


# --- wrong input: what is written to the valve ----------------------------------------------------

DRY, TOLD, LATE = "dry", "told", "no_longer_told"


def wrong(mode: str, valve: Valve, now: float, mixed: float, flow: float | None, **kw):
    """One step with the readings ``mixed`` and ``flow`` as they came, in a mode of hot water."""
    if mode == DRY:
        return dry(valve, now, mixed, flow=flow, **kw)
    return (told if mode == TOLD else late)(valve, now, mixed, flow=flow, **kw)


@pytest.mark.parametrize("mode", [TOLD, LATE])
def test_w58_wrong_the_flow_in_fahrenheit_only_narrows_the_valve(mode: str) -> None:
    """70 °C read as 158 °F is far hotter water than there is: the limit is narrower, never wider
    than the right one."""
    right, fahrenheit = calm(60.0, error=20.0), calm(60.0, error=20.0)
    wrong(mode, right, 30.0, FAR, 70.0)
    wrong(mode, fahrenheit, 30.0, FAR, 158.0)
    assert 0.0 <= fahrenheit.position <= right.position
    assert fahrenheit.position == pytest.approx(
        (1.0 if mode == TOLD else 1.5) * wide_open(TARGET, 158.0)
    )


@pytest.mark.parametrize("mode", [TOLD, LATE])
def test_w58_wrong_the_flow_read_hotter_than_it_is_only_narrows_the_valve(mode: str) -> None:
    """A reading swapped with a hotter one (80 for 50 °C): narrower, never wider."""
    right, swapped = calm(60.0, error=20.0), calm(60.0, error=20.0)
    wrong(mode, right, 30.0, FAR, 50.0)
    wrong(mode, swapped, 30.0, FAR, 80.0)
    assert swapped.position <= right.position


def test_w58_wrong_the_flow_read_cooler_than_it_is_gives_no_limit_and_r1_holds() -> None:
    """A reading swapped with a cooler one (30 for 70 °C): no limit while told, nothing opens, and
    where the mixed water is too warm it closes."""
    valve = calm()
    for now in steps(30.0, 5):
        assert told(valve, now, 24.0, flow=30.0) is None
    assert valve.position == 60.0
    assert told(calm(), 30.0, 32.0, flow=30.0) == pytest.approx(60.0 - 5.625)


def test_w58_wrong_the_setpoint_in_fahrenheit_gives_no_limit_but_r1_holds() -> None:
    """95 for 35 °C: the water (70) is then not over the setpoint + 5, so no limit while told."""
    valve = calm()
    for now in steps(30.0, 4):
        assert told(valve, now, 24.0, flow=70.0, setpoint=95.0) is None
    assert valve.position == 60.0


@pytest.mark.parametrize("mode", [DRY, TOLD, LATE])
@pytest.mark.parametrize("mixed", [86.0, 75.0], ids=["30_C_in_F", "24_C_in_F"])
def test_w58_wrong_the_mixed_water_in_fahrenheit_never_opens_the_valve(
    mode: str, mixed: float
) -> None:
    """Read as 40 or 50 K too warm: it closes by the bounds, never opens, never leaves 0 to 100."""
    valve = calm(60.0, error=0.0)
    for now in steps(30.0, 8):
        wrong(mode, valve, now, mixed, 36.0)
        assert 0.0 <= valve.drive.output <= 60.0
    assert valve.position < 60.0


@pytest.mark.parametrize("mode", [DRY, TOLD, LATE])
def test_w58_wrong_the_mixed_water_swapped_with_a_hotter_flow_closes_and_never_opens(
    mode: str,
) -> None:
    valve = calm()
    wrong(mode, valve, 30.0, 70.0, 30.0)  # the two readings swapped
    assert valve.position < 60.0
    for now in steps(60.0, 5):
        wrong(mode, valve, now, 70.0, 30.0)
        assert valve.position <= 60.0


@pytest.mark.parametrize("mode", [DRY, TOLD, LATE])
@pytest.mark.parametrize("mixed", [None, math.nan, math.inf, -math.inf], ids=str)
def test_w58_wrong_the_mixed_water_lost_writes_0_percent_in_hot_water_too(
    mode: str, mixed: float | None
) -> None:
    valve = calm()
    assert wrong(mode, valve, 30.0, mixed, 70.0) == 0.0  # type: ignore[arg-type]
    assert valve.drive.state is DriveState.SAFETY
    assert valve.drive.rule is None


@pytest.mark.parametrize("believed", [True, False], ids=["told", "no_longer_told"])
def test_w58_wrong_a_target_above_the_highest_counts_as_the_highest(believed: bool) -> None:
    """The limit is worked out for T = 45, not for the 50 the target asked."""
    above, equal = calm(60.0, error=35.0), calm(60.0, error=35.0)
    for valve, target in ((above, 50.0), (equal, 45.0)):
        told(valve, 30.0, FAR, flow=70.0, target=target, maximum=45.0, hot_water_believed=believed)
    assert above.position == equal.position
    assert above.position == near(38.1 if believed else 57.1)


def test_w58_wrong_a_target_above_the_highest_counts_in_closing_in_proportion_too() -> None:
    """T = 40 (highest 40, target 50): the room is 0.5 K, so 40.6 is already too warm for it."""
    valve = Valve(regulating(60.0, 0.0, band(40.0, 40.6)))
    dry(valve, 30.0, 40.6, flow=36.0, target=50.0, maximum=40.0)
    assert valve.drive.output == pytest.approx(in_proportion(60.0, 0.6))


# --- a failed write -------------------------------------------------------------------------------


def fails(valve: Valve, now: float, mixed: float = TARGET, **kw) -> float | None:
    """A step whose write does not go out: the drive before goes on (``unwritten_valve``)."""
    given = {"target": TARGET, "maximum": HIGH, "claims": True, "closed": False, "heating": True}
    before = valve.drive
    after, written = drive_valve(before, mixed=mixed, now=now, **(given | kw))
    valve.drive = unwritten_valve(before, after)
    return written


HOT = {"hot_water": True, "hot_water_believed": True, "setpoint": SET}


def test_w58_failed_write_the_limit_failing_once_gives_the_same_position_at_the_next_step() -> None:
    valve = calm()
    assert fails(valve, 30.0, flow=70.0, **HOT) == near(29.9)
    assert valve.drive.position == 60.0  # the valve stands where it did
    assert rule(valve) == "hot_water_limit"  # the rule shown is the step's, not the one before
    assert told(valve, 60.0, flow=70.0) == near(29.9)  # worked out again from this step's water
    assert told(valve, 90.0, flow=70.0) is None


def test_w58_failed_write_the_limit_failing_twice_and_the_water_changing_meanwhile() -> None:
    valve = calm()
    assert fails(valve, 30.0, flow=70.0, **HOT) == near(29.9)
    assert fails(valve, 60.0, flow=75.0, **HOT) == near(28.0)
    assert told(valve, 90.0, flow=60.0) == near(34.7)  # the water of this step


def test_w58_failed_write_failing_as_told_ends_the_quicker_reopening_runs_all_the_same() -> None:
    """The last told step's limit never went out; hot water is over and the water 1.2 K short and
    warm: the reopening is 2.5 / 48 x 1.2 x 60 s, not the slow loop's 2.5 / 240."""
    valve = calm(60.0, error=1.2)
    assert fails(valve, 30.0, 28.8, flow=70.0, **HOT) == near(29.9)
    dry(valve, 60.0, 28.8, flow=48.0)
    assert valve.drive.output == pytest.approx(60.0 + 2.5 / 48.0 * 1.2 * 60.0)


def test_w58_failed_write_a_close_whose_write_fails_is_asked_for_again_as_w60_has_it() -> None:
    valve = calm()
    for now in (30.0, 40.0, 50.0):
        assert fails(valve, now, flow=70.0, closed=True, **HOT) == 0.0
        assert valve.drive.holding
        assert valve.drive.position == 60.0
    # the cause over: nothing was written, the valve stands at 60 % like one that never closed
    assert told(valve, 90.0, flow=36.0) is None
    assert valve.drive.output == 60.0


def test_w58_failed_write_the_rule_shown_is_the_failed_step_s_not_the_one_before() -> None:
    """``rule`` does not count in a comparison, so this is where a rule kept from the step before
    (or one lost) would show: a failed limit shows ``hot_water_limit``, a failed safety close or
    hand-back shows none."""
    valve = calm(60.0, error=1.2)
    dry(valve, 30.0, 28.8, flow=36.0)
    assert rule(valve) == "loop"  # a rule is shown before
    assert fails(valve, 60.0, 28.8, flow=70.0, **HOT) == near(29.9)
    assert rule(valve) == "hot_water_limit"
    assert fails(valve, 90.0, 28.8, flow=70.0, closed=True, **HOT) == 0.0
    assert rule(valve) is None
    assert valve.drive.holding
    assert valve.drive.position == 60.0
    shown = calm()
    told(shown, 30.0, flow=70.0)
    assert rule(shown) == "hot_water_limit"
    before = shown.drive
    after, written = hand_back_valve(before)
    assert written == 0.0
    shown.drive = unwritten_valve(before, after)
    assert rule(shown) is None
    assert shown.drive.holding


def test_w58_failed_write_x_ending_after_a_limit_never_written_goes_on_from_the_last_written() -> (
    None
):
    """The limit's write failed, then a step of the setpoint took X and its writes failed too: X's
    time ends and the loop goes on from the position last written (60 %), not from X."""
    valve = calm()
    assert fails(valve, 30.0, flow=70.0, **HOT) == near(29.9)
    x = 60.0 * 10 / 13
    assert fails(valve, 60.0, flow=35.0, step=WaterStep(35.0, 38.0)) == pytest.approx(x)
    for now in (90.0, 120.0, 150.0):
        assert fails(valve, now, flow=35.0) == pytest.approx(x)  # X is tried again while it stands
    assert valve.drive.position == 60.0
    dry(valve, 180.0, flow=35.0)  # X's two minutes are over
    assert valve.drive.output == 60.0
    assert told(valve, 210.0, flow=70.0) == near(29.9)  # and the limit comes from there


# --- in particular: closed, held, the clock -------------------------------------------------------


def test_w58_closed_for_safety_called_again_in_hot_water_0_percent_while_told_then_the_limit() -> (
    None
):
    valve = calm()
    assert told(valve, 30.0, FAR, flow=70.0, closed=True) == 0.0
    for now in steps(60.0, 6):  # called again: nothing opens while told
        assert told(valve, now, FAR, flow=70.0) is None
    assert valve.position == 0.0
    found = []
    for now in steps(240.0, 12):  # the belief over: up to the limit
        late(valve, now, FAR, flow=70.0)
        found.append(valve.position)
    assert found[:3] == pytest.approx([5.0, 10.0, 15.0])
    assert found[-1] == near(44.8)


def test_w58_the_boiler_commanded_off_holds_the_valve_no_limit_moves_it() -> None:
    valve = calm()
    for now in steps(30.0, 6):
        assert told(valve, now, 36.0, flow=70.0, heating=False) is None
        assert late(valve, now + 3.0, 36.0, flow=70.0, heating=False) is None
    assert valve.drive.output == 60.0
    assert valve.drive.state is DriveState.HELD
    assert valve.drive.rule is None


def test_w58_a_clock_set_back_still_works_the_limit_out_and_opens_nothing() -> None:
    valve = calm(60.0, at=10_000.0)
    assert told(valve, 9_000.0, FAR, flow=70.0) == near(29.9)
    assert told(valve, 9_030.0, FAR, flow=70.0) is None
    assert valve.position == near(29.9)
    other = calm(60.0, at=10_000.0, error=20.0)
    assert late(other, 9_000.0, FAR, flow=70.0) == near(44.8)


# --- ``ValveDrive.rule``: which rule holds the valve ----------------------------------------------


def rule(valve: Valve) -> str | None:
    found = valve.drive.rule
    return None if found is None else str(found)


def test_w58_rule_is_a_field_that_does_not_count_when_two_drives_are_compared() -> None:
    plain = regulating(40.0)
    assert plain.rule is None
    for value in ("step", "hot_water_limit", "hot_water", "proportion", "reopening", "loop"):
        assert replace(plain, rule=ValveRule(value)) == plain
        assert hash(replace(plain, rule=ValveRule(value))) == hash(plain)
    assert replace(plain, rule=ValveRule("loop"), output=41.0) != plain


def test_w58_rule_step_while_x_stands_at_a_loop_step_and_between_two() -> None:
    valve = stepped()
    assert rule(valve) == "step"
    for now in (10.0, 30.0, 45.0, 60.0, 90.0, 100.0, 115.0):
        valve.at(now, 31.0, flow=35.0)
        assert rule(valve) == "step", now
    valve.at(150.0, TARGET, flow=35.0)
    assert rule(valve) == "loop"


def test_w58_rule_step_wins_over_the_hot_water_rules_and_proportion() -> None:
    valve = stepped(hot_water=True, hot_water_believed=True, setpoint=SET, maximum=HIGH)
    assert rule(valve) == "step"
    valve.at(30.0, 40.0, flow=70.0, hot_water=True, hot_water_believed=True, setpoint=SET)
    assert rule(valve) == "step"
    assert valve.drive.output == pytest.approx(X)


def test_w58_rule_hot_water_limit_where_the_position_is_at_the_limit_between_two_steps_too() -> (
    None
):
    valve = calm()
    told(valve, 30.0, flow=70.0)
    assert rule(valve) == "hot_water_limit"
    for now in (35.0, 50.0, 59.0):  # between two loop steps
        told(valve, now, flow=70.0)
        assert rule(valve) == "hot_water_limit", now


def test_w58_rule_hot_water_limit_does_not_flicker_where_the_water_moves_half_a_kelvin() -> None:
    valve = calm()
    flows = (70.0, 70.5, 69.5, 70.4, 69.6, 70.0, 70.5, 69.5) * 3
    for k, flow in enumerate(flows):
        told(valve, 30.0 + 10.0 * k, flow=flow)  # loop steps and the steps between
        assert rule(valve) == "hot_water_limit", (k, flow)


def test_w58_rule_hot_water_limit_also_where_the_valve_stands_wider_than_a_new_limit() -> None:
    valve = calm()
    told(valve, 30.0, flow=70.0)
    told(
        valve, 40.0, flow=80.0
    )  # the limit is 26.5 % now; the valve stands at 29.9 until the next step
    assert valve.position == near(29.9)
    assert rule(valve) == "hot_water_limit"
    told(valve, 60.0, flow=80.0)
    assert valve.position == near(26.5)
    assert rule(valve) == "hot_water_limit"


@pytest.mark.parametrize(("position", "expected"), [(29.0, "hot_water_limit"), (28.0, "hot_water")])
def test_w58_rule_the_limit_holds_from_one_point_under_it_not_below(
    position: float, expected: str
) -> None:
    """A limit of 29.85 %: at least that less 1 % (``VALVE_MIN_CHANGE_PCT``) is at it."""
    valve = calm(position)
    told(valve, 30.0, flow=70.0)
    assert valve.drive.output == position
    assert rule(valve) == expected


@pytest.mark.parametrize("flow", [36.0, 40.0, None, math.nan], ids=str)
def test_w58_rule_hot_water_where_told_with_no_limit_or_with_the_water_unknown(
    flow: float | None,
) -> None:
    valve = calm()
    for now in (30.0, 40.0, 60.0):
        told(valve, now, flow=flow)
        assert rule(valve) == "hot_water", now


@pytest.mark.parametrize("flow", [None, math.nan], ids=str)
def test_w58_rule_hot_water_also_no_longer_told_where_the_water_is_unknown(
    flow: float | None,
) -> None:
    valve = calm()
    late(valve, 30.0, 24.0, flow=flow)
    assert rule(valve) == "hot_water"


def test_w58_rule_no_longer_told_the_limit_holds_the_valve_at_it() -> None:
    valve = calm(60.0, error=20.0)
    late(valve, 30.0, FAR, flow=70.0)
    assert valve.position == near(44.8)
    assert rule(valve) == "hot_water_limit"


def test_w58_rule_proportion_where_the_water_is_far_too_warm_and_hot_water_wins_over_it() -> None:
    for mode, expected in ((DRY, "proportion"), (LATE, "proportion"), (TOLD, "hot_water")):
        valve = steady(60.0, 36.0)
        wrong(mode, valve, 30.0, 36.0, 36.0)
        assert rule(valve) == expected, mode
        wrong(mode, valve, 40.0, 36.0, 36.0)  # between two loop steps
        assert rule(valve) == expected, mode


def test_w58_rule_reopening_where_the_48_s_are_in_force_then_loop() -> None:
    """After hot water the water 1.2 K short and the boiler's water at the setpoint - 1 K or more:
    the quicker reopening for 10 minutes of the last step with hot water, then the ordinary loop."""
    valve = calm(60.0, error=1.2)
    told(valve, 30.0, 28.8, flow=48.0)
    for now in (60.0, 65.0, 90.0, 300.0, 590.0):
        dry(valve, now, 28.8, flow=48.0)
        assert rule(valve) == "reopening", now
    dry(valve, 700.0, 28.8, flow=48.0)
    assert rule(valve) == "loop"


def test_w58_rule_loop_for_the_ordinary_loop_at_a_loop_step_and_between_two() -> None:
    valve = calm()
    for now in (30.0, 40.0, 60.0, 61.0):
        dry(valve, now, 28.9, flow=48.0)
        assert rule(valve) == "loop", now


@pytest.mark.parametrize(
    "ending",
    [
        {"closed": True},
        {"claims": False},
        {"heating": False},
        {"mixed": None},
        {"mixed": math.nan},
    ],
    ids=["closed_for_safety", "no_claim", "held", "lost", "nan"],
)
def test_w58_rule_none_where_closed_or_held_not_the_one_of_the_step_before(ending: dict) -> None:
    valve = calm()
    dry(valve, 30.0, 33.5, flow=36.0)
    assert rule(valve) == "proportion"
    kw = {"flow": 36.0} | {k: v for k, v in ending.items() if k != "mixed"}
    mixed = ending.get("mixed", TARGET)
    valve.at(60.0, mixed, maximum=HIGH, hot_water=True, hot_water_believed=True, **kw)
    assert rule(valve) is None


def test_w58_rule_none_for_a_drive_nothing_has_decided_and_after_the_hand_back() -> None:
    assert ValveDrive().rule is None
    valve = calm()
    told(valve, 30.0, flow=70.0)
    assert rule(valve) == "hot_water_limit"
    assert hand_back_valve(valve.drive)[0].rule is None


# --- R3: after hot water the valve opens more quickly ---------------------------------------------
#
# The plan's R3: the 48 s hold at every step at which hot water lasts (also no longer told) and for
# 10 minutes after the last step with it. The first block below is what a step without hot water
# does after one with it; the block "R3's long form" after it is the part the owner may still turn
# round (the 48 s only after hot water).

QUICK_1_2 = QUICK * 1.2
SLOW_1_2 = SLOW * 1.2


def reopens(valve: Valve, now: float, mixed: float = 28.8, flow: float | None = 48.0) -> float:
    """What a step without hot water moves the loop's position by (the water 1.2 K short)."""
    before = valve.drive.output
    dry(valve, now, mixed, flow=flow)
    return valve.drive.output - before


def after_hot_water(mixed: float = 28.8, **told_kw) -> Valve:
    """A valve at 60 % and its water steady, one step with hot water at 30 s (flow 36: no limit)."""
    valve = Valve(regulating(60.0, 0.0, band(TARGET, mixed)))
    told(valve, 30.0, mixed, flow=36.0, **told_kw)
    return valve


def test_w58_r3_after_hot_water_5_times_quicker_for_600_s_and_no_longer() -> None:
    valve = after_hot_water()
    moves = {now: reopens(valve, now) for now in steps(60.0, 20)}  # 60 s to 630 s
    assert [now for now, move in moves.items() if move == pytest.approx(QUICK_1_2)] == steps(
        60.0, 19
    )
    assert moves[630.0] == pytest.approx(SLOW_1_2)  # 600 s after the last step with hot water


@pytest.mark.parametrize(("after_s", "quick"), [(599.0, True), (600.0, False)])
def test_w58_r3_a_step_without_hot_water_at_599_s_is_quicker_at_600_s_is_not(
    after_s: float, quick: bool
) -> None:
    valve = after_hot_water()
    move = reopens(valve, 30.0 + after_s)  # the loop counts a minute at most
    assert move == pytest.approx(2.5 / (48.0 if quick else 240.0) * 1.2 * 60.0)


def test_w58_r3_a_step_with_hot_water_that_is_no_longer_told_counts_too() -> None:
    valve = Valve(regulating(60.0, 0.0, 1.2))
    late(valve, 30.0, 28.8, flow=36.0)
    assert reopens(valve, 60.0) == pytest.approx(QUICK_1_2)


@pytest.mark.parametrize(
    ("flow", "quick"),
    [(34.0, True), (33.9, False), (48.0, True), (None, False), (math.nan, False)],
    ids=str,
)
def test_w58_r3_not_with_the_boiler_s_water_under_the_setpoint_less_1_k(
    flow: float | None, quick: bool
) -> None:
    valve = after_hot_water()
    assert reopens(valve, 60.0, flow=flow) == pytest.approx(QUICK_1_2 if quick else SLOW_1_2)


@pytest.mark.parametrize(("mixed", "quick"), [(28.9, True), (29.0, False), (29.4, False)])
def test_w58_r3_only_where_the_mixed_water_is_over_1_k_short(mixed: float, quick: bool) -> None:
    valve = after_hot_water(mixed)
    move = reopens(valve, 60.0, mixed)
    if mixed >= 29.5:
        assert move == pytest.approx(0.0)
    else:
        assert move == pytest.approx((QUICK if quick else SLOW) * (TARGET - mixed))


@pytest.mark.parametrize("setpoint", [None, math.nan, math.inf], ids=str)
def test_w58_r3_the_setpoint_missing_in_hot_water_no_quicker_reopening_begins(
    setpoint: float | None,
) -> None:
    valve = after_hot_water(setpoint=setpoint)
    for now in steps(60.0, 6):
        assert reopens(valve, now) == pytest.approx(SLOW_1_2)


def test_w58_r3_the_boiler_commanded_off_while_hot_water_lasts_sets_no_mark() -> None:
    valve = Valve(regulating(60.0, 0.0, 1.2))
    for now in steps(30.0, 4):
        assert told(valve, now, 28.8, flow=36.0, heating=False) is None
    assert valve.drive.output == 60.0
    assert valve.drive.state is DriveState.HELD
    assert reopens(valve, 150.0) == pytest.approx(SLOW_1_2)


def test_w58_r3_on_time_a_step_after_hot_water_at_10_000_s_is_quick() -> None:
    valve = Valve(regulating(60.0, 9_970.0, 1.2))
    told(valve, 10_000.0, 28.8, flow=36.0)
    assert reopens(valve, 10_030.0) == pytest.approx(QUICK_1_2)


def test_w58_r3_a_clock_set_back_ends_the_run() -> None:
    """The step with hot water lies ahead of the clock now: no run goes on from it."""
    valve = Valve(regulating(60.0, 9_970.0, 1.2))
    told(valve, 10_000.0, 28.8, flow=36.0)
    reopens(valve, 9_000.0)  # the clock jumped back: the loop counts no time at this step
    assert reopens(valve, 9_030.0) == pytest.approx(SLOW_1_2)
    assert reopens(valve, 9_060.0) == pytest.approx(SLOW_1_2)


def test_w58_r3_a_clock_forward_by_an_hour_ends_the_run_too() -> None:
    valve = Valve(regulating(60.0, 9_970.0, 1.2))
    told(valve, 10_000.0, 28.8, flow=36.0)
    assert reopens(valve, 10_000.0 + 3_600.0) == pytest.approx(2.5 / 240.0 * 1.2 * 60.0)


# --- R3's long form: the 48 s while hot water lasts and is no longer told ------------------------
#
# ONE BLOCK, so that it is easy to turn round: if the owner chooses that the 48 s hold only after
# hot water, these tests change as a whole (the pace in the first four becomes the ordinary one, and
# ``rule`` in the fifth is not ``reopening`` while hot water lasts).


def paces(valve: Valve, count: int, **kw) -> list[float]:
    """The loop's move at each of ``count`` steps of hot water no longer told, 30 s apart."""
    found = []
    for now in steps(30.0, count):
        before = valve.drive.output
        late(valve, now, **kw)
        found.append(valve.drive.output - before)
    return found


def test_w58_r3_long_no_longer_told_flow_36_mixed_24_opens_at_the_48_s_pace_up_to_the_limit() -> (
    None
):
    """The plan's own case: 6 K short, 5 % a step (2.5 / 48 s asks for more), up to the limit."""
    valve = calm(20.0, error=6.0)
    assert paces(valve, 3, mixed=24.0, flow=36.0) == pytest.approx([5.0] * 3)
    ordinary = calm(20.0, error=6.0)  # the same without the marks: 2.5 / 240 x 6 x 30 = 1.9 %
    for now in steps(30.0, 3):
        dry(ordinary, now, 24.0, flow=36.0)
    assert ordinary.drive.output == pytest.approx(20.0 + 3 * SLOW * 6.0)
    limited = calm(60.0, error=6.0)
    found = []
    for now in steps(30.0, 8):
        late(limited, now, 24.0, flow=40.0)  # the limit here is 86.6 %
        found.append(limited.position)
    assert found[:5] == pytest.approx([65, 70, 75, 80, 85])
    assert found[5:] == [near(86.6)] * 3


def test_w58_r3_long_the_48_s_pace_holds_past_10_minutes_for_as_long_as_hot_water_lasts() -> None:
    valve = calm(20.0, error=1.2)
    moves = paces(valve, 36, mixed=28.8, flow=36.0)  # 18 minutes of it
    assert moves == pytest.approx([QUICK_1_2] * 36)


@pytest.mark.parametrize("flow", [33.9, 20.0])
def test_w58_r3_long_the_ordinary_pace_where_the_flow_is_under_the_setpoint_less_1_k(
    flow: float,
) -> None:
    valve = calm(20.0, error=1.2)
    assert paces(valve, 6, mixed=28.8, flow=flow) == pytest.approx([SLOW_1_2] * 6)


@pytest.mark.parametrize("setpoint", [None, math.nan], ids=str)
def test_w58_r3_long_the_ordinary_pace_where_the_setpoint_is_missing_from_the_start(
    setpoint: float | None,
) -> None:
    valve = calm(20.0, error=1.2)
    assert paces(valve, 36, mixed=28.8, flow=36.0, setpoint=setpoint) == pytest.approx(
        [SLOW_1_2] * 36
    )


@pytest.mark.parametrize(
    ("flow", "position", "expected"),
    [
        (36.0, 50.0, "reopening"),  # no limit at all
        (40.0, 50.0, "reopening"),  # the limit is 86.6 %: well below it
        (40.0, 85.7, "hot_water_limit"),  # 0.9 % below the limit: at it
        (40.0, 85.5, "reopening"),  # 1.1 % below the limit: not at it
    ],
)
def test_w58_r3_long_rule_reads_reopening_below_the_limit_less_1_percent(
    flow: float, position: float, expected: str
) -> None:
    """A step between two loop steps (the position stays), hot water no longer told, the water
    1.2 K short and the boiler's water warm enough for the 48 s."""
    valve = Valve(regulating(position, 20.0, 1.2))
    late(valve, 30.0, 28.8, flow=flow)
    assert valve.drive.output == position
    assert rule(valve) == expected
