"""W58, first part: the mixing valve run by position at the step up of the boiler's water — X in
that very step, two minutes of heating at it, the quicker reopening after them, closing only in hot
water, and who can take X (``position_for``, ``can_take``, ``drive_valve``).
Written from the plan (docs/en/development/plans/plan-w55-water-rise.md, "First part": rules 1 to 5
and "Tests"), not from the code; every number is worked out here by hand from its formulas.

Unless a test says otherwise the circuit's target is 30 °C, so the assumed return g is 25 °C, and
the step goes from 35 to 48 °C with 35 °C measured: X = position x (35 - 25) / (48 - 25)."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass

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
    WaterStep,
    can_take,
    drive_valve,
    follow_safety,
    hand_back_valve,
    position_for,
    unwritten_valve,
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
    """Told, the core has no hour: the plugin's own mark ends the belief (``hot_water_believed``)."""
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
