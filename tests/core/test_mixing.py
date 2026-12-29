"""I28: a mixing circuit's target, its safety and the valve's two drives (A and B)."""

from __future__ import annotations

import dataclasses
import inspect
import math
from dataclasses import replace
from enum import StrEnum

import pytest

from custom_components.vtherm_smart_boiler.core import mixing
from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive, MixingTarget
from custom_components.vtherm_smart_boiler.core.mixing import (
    CLOSED_TARGET_C,
    OVERHEAT_K,
    OVERHEAT_S,
    STUCK_S,
    TARGET_INTERVAL_S,
    TARGET_REFRESH_S,
    TARGET_STEP_K,
    VALVE_CLOSE_STEP_PCT,
    VALVE_DEADBAND_K,
    VALVE_INTERVAL_S,
    VALVE_KP,
    VALVE_MIN_CHANGE_PCT,
    VALVE_OPEN_STEP_PCT,
    VALVE_RUN_S,
    VALVE_TI_S,
    DriveState,
    EntityLimits,
    MixingCircuit,
    Safety,
    SafetyCause,
    TargetDrive,
    ValveDrive,
    ValveRule,
    WaterHold,
    _on_step,
    can_take,
    cannot_close,
    drive_target,
    drive_valve,
    follow_safety,
    follow_target_hold,
    follow_valve_hold,
    hand_back_target,
    hand_back_valve,
    target_wanted,
    unwritten_valve,
    usable,
    wide_open,
)
from custom_components.vtherm_smart_boiler.core.water import EXCESS_DEFAULT_K

FLOOR = MixingCircuit(
    "floor",
    maximum=40.0,
    target_mode=MixingTarget.CURVE,
    curve=curve_of(0.5, 0.0),
    drive=MixingDrive.POSITION,
    zones=frozenset({"bath", "hall"}),
)
FIXED = MixingCircuit("floor", maximum=40.0, fixed=32.0)


# --- the circuit and its target ----------------------------------------------------------------


def test_a_fixed_target_is_its_temperature_within_the_maximum() -> None:
    assert FIXED.target(-10.0) == 32.0
    assert FIXED.target(None) == 32.0
    above = MixingCircuit("floor", maximum=35.0, fixed=45.0)
    assert above.target(0.0) == 35.0


def test_a_curve_target_follows_its_own_curve_and_never_passes_the_maximum() -> None:
    assert FLOOR.target(0.0) == pytest.approx(curve_of(0.5, 0.0).flow(0.0))
    assert FLOOR.target(10.0) < FLOOR.target(0.0)
    steep = MixingCircuit(
        "floor", maximum=35.0, target_mode=MixingTarget.CURVE, curve=curve_of(2.0, 0.0)
    )
    assert steep.target(-20.0) == 35.0


def test_a_curve_target_without_an_outdoor_temperature_takes_its_design_point() -> None:
    """As the main curve's fallback: the coldest day, capped by the maximum."""
    curve = curve_of(0.5, 0.0)
    assert FLOOR.target(None) == pytest.approx(min(40.0, curve.flow(curve.design_outdoor)))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"maximum": math.nan, "fixed": 30.0},
        {"maximum": math.inf, "fixed": 30.0},
        {"maximum": 40.0},
        {"maximum": 40.0, "fixed": math.nan},
        {"maximum": 40.0, "target_mode": MixingTarget.CURVE},
    ],
)
def test_a_circuit_without_what_it_needs_is_refused(kwargs: dict) -> None:
    with pytest.raises(ValueError, match=r"mixing circuit|fixed target|curve target"):
        MixingCircuit("floor", **kwargs)


def test_a_circuit_s_excess_is_5_k_unless_given_and_moves_no_target() -> None:
    """W32, R3.2: the excess is the circuit's own field; its valve's target stays as set."""
    assert FIXED.excess == EXCESS_DEFAULT_K == 5.0
    for excess in (0.0, 0.5, 12.5, 20.0):  # its bounds themselves are taken
        circuit = replace(FIXED, excess=excess)
        assert circuit.excess == excess
        assert circuit.target(-10.0) == 32.0


@pytest.mark.parametrize("excess", [-0.1, 20.1, math.nan, math.inf, -math.inf, True])
def test_an_excess_that_is_no_number_within_its_bounds_is_refused(excess: float) -> None:
    """The settings never hand one on; the circuit refuses it all the same."""
    with pytest.raises(ValueError, match="excess"):
        MixingCircuit("floor", maximum=40.0, fixed=32.0, excess=excess)


# --- safety ------------------------------------------------------------------------------------


@pytest.mark.parametrize("mixed", [None, math.nan, math.inf, -math.inf, True])
def test_a_reading_lost_closes_at_once(mixed: object) -> None:
    assert usable(mixed) is None  # type: ignore[arg-type]
    safety = follow_safety(Safety(), mixed, 40.0, 0.0)  # type: ignore[arg-type]
    assert safety.lost
    assert safety.closes
    assert safety.cause is SafetyCause.SENSOR_LOST


def test_a_reading_back_ends_the_loss() -> None:
    lost = follow_safety(Safety(), None, 40.0, 0.0)
    assert follow_safety(lost, 35.0, 40.0, 10.0) == Safety()


def test_too_hot_closes_only_after_its_minute_above_the_maximum_plus_2_k() -> None:
    hot = 40.0 + OVERHEAT_K + 0.1
    safety = follow_safety(Safety(), hot, 40.0, 0.0)
    assert not safety.closes
    safety = follow_safety(safety, hot, 40.0, OVERHEAT_S - 1.0)
    assert not safety.closes
    safety = follow_safety(safety, hot, 40.0, OVERHEAT_S)
    assert safety.closes
    assert safety.cause is SafetyCause.TOO_HOT
    assert safety.tripped_at == OVERHEAT_S


def test_exactly_2_k_above_or_a_dip_under_starts_the_minute_again() -> None:
    edge = follow_safety(Safety(), 40.0 + OVERHEAT_K, 40.0, 0.0)
    assert edge.hot_since is None
    hot = 40.0 + OVERHEAT_K + 0.5
    safety = follow_safety(Safety(), hot, 40.0, 0.0)
    safety = follow_safety(safety, 41.0, 40.0, 30.0)  # back under the trip, not tripped
    safety = follow_safety(safety, hot, 40.0, 40.0)
    safety = follow_safety(safety, hot, 40.0, 90.0)
    assert not safety.closes
    assert follow_safety(safety, hot, 40.0, 100.0).closes


def test_the_trip_holds_until_back_at_or_below_the_maximum() -> None:
    tripped = Safety(0.0, True, 60.0)
    still = follow_safety(tripped, 41.0, 40.0, 100.0)  # between the maximum and the trip
    assert still.closes
    assert still.hot_since is None
    assert follow_safety(still, 40.0, 40.0, 110.0) == Safety()


def test_a_valve_that_does_not_close_is_found_one_run_time_and_a_minute_on() -> None:
    """The second stage: still above the maximum + 2 K ``STUCK_S`` after the close."""
    assert STUCK_S == VALVE_RUN_S + OVERHEAT_S == 180.0
    hot = 40.0 + OVERHEAT_K + 1.0
    tripped = Safety(0.0, True, 60.0)
    assert not follow_safety(tripped, hot, 40.0, 60.0 + STUCK_S - 1.0).stuck
    stuck = follow_safety(tripped, hot, 40.0, 60.0 + STUCK_S)
    assert stuck.stuck
    assert stuck.closes
    # between the maximum and the trip: still stuck; lost: still stuck; at the maximum: clear
    held = follow_safety(stuck, 41.0, 40.0, 300.0)
    assert held.stuck
    lost = follow_safety(held, None, 40.0, 310.0)
    assert lost.stuck
    assert lost.lost
    assert follow_safety(lost, 39.5, 40.0, 320.0) == Safety()


def test_a_lost_reading_while_tripped_keeps_the_trip() -> None:
    tripped = Safety(0.0, True, 60.0)
    lost = follow_safety(tripped, None, 40.0, 100.0)
    assert lost.tripped
    assert lost.lost
    assert lost.cause is SafetyCause.TOO_HOT
    back = follow_safety(lost, 41.0, 40.0, 200.0)
    assert back.tripped
    assert not back.lost


def test_a_clock_set_back_starts_the_waits_again() -> None:
    hot = 40.0 + OVERHEAT_K + 1.0
    safety = follow_safety(Safety(hot_since=1000.0), hot, 40.0, 500.0)
    assert safety.hot_since == 500.0
    assert not safety.closes
    again = follow_safety(Safety(0.0, True, 1000.0), hot, 40.0, 500.0)
    assert again.tripped_at == 500.0
    assert not again.stuck
    between = follow_safety(Safety(0.0, True, 1000.0), 41.0, 40.0, 500.0)
    assert between.tripped_at == 500.0


# --- A: the target --------------------------------------------------------------------------


def test_the_target_is_kept_within_the_maximum_the_entity_and_its_step() -> None:
    limits = EntityLimits(low=20.0, high=60.0, step=0.5)
    assert target_wanted(31.3, 40.0, limits, closed=False) == 31.5
    assert target_wanted(55.0, 40.0, limits, closed=False) == 40.0
    assert target_wanted(15.0, 40.0, limits, closed=False) == 20.0
    coarse = EntityLimits(low=20.0, high=60.0, step=3.0)
    # 39.5 rounds to 41 on a step of 3 from 20: never above the maximum, so 38
    assert target_wanted(39.5, 40.0, coarse, closed=False) == 38.0
    assert target_wanted(31.3, 40.0, EntityLimits(), closed=False) == 31.3
    assert target_wanted(31.3, 40.0, EntityLimits(high=30.0), closed=False) == 30.0


def test_closed_writes_the_entity_s_lowest() -> None:
    assert target_wanted(31.0, 40.0, EntityLimits(low=5.0), closed=True) == 5.0
    assert target_wanted(31.0, 40.0, EntityLimits(), closed=True) == CLOSED_TARGET_C


def test_an_entity_that_takes_nothing_at_or_below_the_maximum_gets_nothing() -> None:
    """A target entity that cannot take the range: nothing written while open. W41: the old rule
    wrote nothing for a close either, whatever the controller showed; a close now writes the
    lowest downwards only (``test_w41_…`` below) — with no shown value it still writes nothing."""
    above = EntityLimits(low=45.0, high=80.0, step=1.0)
    assert target_wanted(31.0, 40.0, above, closed=False) is None
    assert target_wanted(31.0, 40.0, above, closed=True) is None
    sparse = EntityLimits(low=39.0, high=80.0, step=5.0)
    assert target_wanted(39.5, 39.5, sparse, closed=False) == 39.0
    odd = EntityLimits(low=39.6, high=80.0, step=5.0)
    assert target_wanted(39.7, 39.7, odd, closed=False) == 39.6
    assert _on_step(39.0, EntityLimits(low=39.5, step=1.0), 39.2) is None


def test_the_first_write_takes_the_entity_and_keeps_what_it_found() -> None:
    drive, written = drive_target(TargetDrive(), 31.0, 0.0, found=45.0)
    assert written == 31.0
    assert drive == TargetDrive(True, 45.0, 31.0, 0.0)
    assert drive_target(TargetDrive(), None, 0.0) == (TargetDrive(), None)


def test_a_target_is_written_on_half_a_kelvin_at_most_once_a_minute() -> None:
    drive = TargetDrive(True, 45.0, 31.0, 0.0)
    assert drive_target(drive, 31.0 + TARGET_STEP_K - 0.1, 120.0)[1] is None
    assert drive_target(drive, 31.0 + TARGET_STEP_K, 30.0)[1] is None  # within the minute
    after, written = drive_target(drive, 31.0 + TARGET_STEP_K, TARGET_INTERVAL_S)
    assert written == 31.5
    assert after.found == 45.0
    assert after.written_at == TARGET_INTERVAL_S


def test_a_coarser_step_of_the_entity_is_the_least_change() -> None:
    drive = TargetDrive(True, 45.0, 31.0, 0.0)
    assert drive_target(drive, 32.0, 120.0, step=2.0)[1] is None
    assert drive_target(drive, 33.0, 120.0, step=2.0)[1] == 33.0


def test_a_held_target_is_sent_again_every_five_minutes() -> None:
    assert TARGET_REFRESH_S == 300.0
    drive = TargetDrive(True, 45.0, 31.0, 0.0)
    assert drive_target(drive, 31.2, TARGET_REFRESH_S - 1.0)[1] is None
    after, written = drive_target(drive, 31.2, TARGET_REFRESH_S)
    assert written == 31.0  # the value held, not a change under the least
    assert after.written_at == TARGET_REFRESH_S


def test_a_target_the_entity_lost_is_written_again() -> None:
    drive = TargetDrive(True, 45.0, 31.0, 0.0)
    assert drive_target(drive, 31.0, 120.0, read_back=31.2)[1] is None
    assert drive_target(drive, 31.0, 120.0, read_back=45.0)[1] == 31.0
    assert drive_target(drive, 31.0, 30.0, read_back=45.0)[1] is None


def test_a_safety_close_goes_out_at_once() -> None:
    drive = TargetDrive(True, 45.0, 31.0, 0.0)
    after, written = drive_target(drive, 5.0, 1.0, urgent=True)
    assert written == 5.0
    assert after.written == 5.0
    assert drive_target(drive, 31.0, 1.0, urgent=True)[1] is None  # nothing lower to write


def test_a_clock_set_back_does_not_hold_a_write_back() -> None:
    drive = TargetDrive(True, 45.0, 31.0, 1000.0)
    assert drive_target(drive, 33.0, 500.0)[1] == 33.0
    assert drive_target(drive, 31.0, 500.0)[1] == 31.0  # refreshed: its time starts again
    assert drive_target(TargetDrive(True, 45.0, 31.0, None), 31.0, 0.0)[1] == 31.0


def test_a_written_value_none_takes_the_first_value_wanted() -> None:
    drive = TargetDrive(True, 45.0, None, None)
    assert drive_target(drive, 30.0, 0.0)[1] == 30.0


def test_the_hand_back_puts_back_the_target_found_never_above_the_maximum() -> None:
    drive = TargetDrive(True, 38.0, 31.0, 0.0)
    assert hand_back_target(drive, 40.0) == (TargetDrive(), 38.0)
    assert hand_back_target(replace(drive, found=55.0), 40.0) == (TargetDrive(), 40.0)
    assert hand_back_target(TargetDrive(True, None, 31.0, 0.0), 40.0) == (TargetDrive(), None)
    assert hand_back_target(TargetDrive(), 40.0) == (TargetDrive(), None)


# --- B: the valve's loop -------------------------------------------------------------------


def valve(drive: ValveDrive, now: float, mixed: float | None = 25.0, **kw) -> tuple:
    kw.setdefault("target", 30.0)
    kw.setdefault("maximum", 40.0)
    kw.setdefault("claims", True)
    kw.setdefault("closed", False)
    kw.setdefault("heating", True)
    return drive_valve(drive, mixed=mixed, now=now, **kw)


def test_the_loop_s_values_are_the_literature_s() -> None:
    assert (VALVE_INTERVAL_S, VALVE_KP, VALVE_TI_S) == (30.0, 2.5, 240.0)
    assert (VALVE_DEADBAND_K, VALVE_OPEN_STEP_PCT, VALVE_CLOSE_STEP_PCT) == (0.5, 5.0, 20.0)
    assert VALVE_MIN_CHANGE_PCT == 1.0


def test_the_valve_is_closed_at_once_once_its_claim_has_expired() -> None:
    drive, written = valve(ValveDrive(), 0.0, claims=False)
    assert written == 0.0
    assert drive.state is DriveState.IDLE
    assert drive.holding
    assert valve(drive, 10.0, claims=False)[1] is None  # closed already: nothing again
    opened = ValveDrive(True, 40.0, 1.0, 0.0, 40.0, 0.0)
    drive, written = valve(opened, 1.0, claims=False)
    assert written == 0.0
    assert drive.output == 0.0
    assert drive.error is None  # the next call starts from closed


@pytest.mark.parametrize("mixed", [None, math.nan])
def test_the_valve_is_closed_at_once_for_safety(mixed: float | None) -> None:
    opened = ValveDrive(True, 40.0, 1.0, 0.0, 40.0, 0.0)
    drive, written = valve(opened, 1.0, mixed=mixed)
    assert written == 0.0
    assert drive.state is DriveState.SAFETY
    drive, written = valve(opened, 1.0, closed=True)
    assert written == 0.0
    assert drive.state is DriveState.SAFETY


def test_a_new_call_opens_from_closed_by_bounded_steps() -> None:
    drive, written = valve(ValveDrive(), 0.0, mixed=20.0)
    assert written == VALVE_OPEN_STEP_PCT  # 2.5 %/K times 10 K, opening 5 % at most
    assert drive.state is DriveState.REGULATING
    assert valve(drive, 10.0, mixed=20.0)[1] is None  # within the half minute
    drive, written = valve(drive, VALVE_INTERVAL_S, mixed=20.0)
    # the error unchanged: the integral's move, 2.5/240 %/(K s) times 10 K times 30 s
    assert written == pytest.approx(5.0 + VALVE_KP / VALVE_TI_S * 10.0 * 30.0)


def test_the_loop_closes_faster_than_it_opens() -> None:
    drive = ValveDrive(True, 60.0, -1.0, 0.0, 60.0, 0.0)
    after, written = valve(drive, VALVE_INTERVAL_S, mixed=45.0, target=30.0)
    assert written == pytest.approx(60.0 - VALVE_CLOSE_STEP_PCT)
    assert after.output == pytest.approx(40.0)


def test_the_neutral_zone_holds_the_valve() -> None:
    drive = ValveDrive(True, 40.0, 0.0, 0.0, 40.0, 0.0)
    after, written = valve(drive, VALVE_INTERVAL_S, mixed=29.6, target=30.0)
    assert written is None
    assert after.output == 40.0
    assert after.error == 0.0


def test_the_loop_settles_on_the_target_without_overshoot() -> None:
    """A valve mixing a boiler's 35 °C with a 25 °C return: the loop holds 30 °C within its
    neutral zone, and the mixed water never passes the target by more than it."""
    drive, now, mixed, highest = ValveDrive(), 0.0, 25.0, 25.0
    for _ in range(400):
        drive, _written = valve(drive, now, mixed=mixed, target=30.0)
        position = drive.position or 0.0
        mixed = 25.0 + 10.0 * position / 100.0
        highest = max(highest, mixed)
        now += VALVE_INTERVAL_S
    assert mixed == pytest.approx(30.0, abs=VALVE_DEADBAND_K + 0.1)
    assert highest <= 30.0 + VALVE_DEADBAND_K + 0.6


def test_the_loop_never_aims_above_the_maximum() -> None:
    drive = ValveDrive(True, 50.0, 0.0, 0.0, 50.0, 0.0)
    after, written = valve(drive, VALVE_INTERVAL_S, mixed=40.0, target=60.0, maximum=40.0)
    assert written is None
    assert after.output == 50.0


def test_the_loop_is_clamped_and_winds_nothing_up() -> None:
    full = ValveDrive(True, 100.0, 20.0, 0.0, 100.0, 0.0)
    drive, written = valve(full, VALVE_INTERVAL_S, mixed=10.0, target=30.0)
    assert drive.output == 100.0
    assert written is None
    assert drive.state is DriveState.FULL_OPEN
    # the water comes up past the target: the very next step closes, nothing wound up
    drive, written = valve(drive, 2 * VALVE_INTERVAL_S, mixed=31.0, target=30.0)
    assert written is not None
    assert written < 100.0
    shut = ValveDrive(True, 0.0, -5.0, 0.0, 0.0, 0.0)
    drive, written = valve(shut, VALVE_INTERVAL_S, mixed=35.0, target=30.0)
    assert drive.output == 0.0
    assert written is None


def test_the_valve_is_held_while_the_boiler_does_not_heat() -> None:
    drive = ValveDrive(True, 40.0, 2.0, 0.0, 40.0, 0.0)
    after, written = valve(drive, VALVE_INTERVAL_S, mixed=20.0, heating=False)
    assert written is None
    assert after.output == 40.0
    assert after.state is DriveState.HELD


def test_a_small_move_waits_until_it_adds_up() -> None:
    drive = ValveDrive(True, 40.0, 0.6, 0.0, 40.0, 0.0)
    after, written = valve(drive, VALVE_INTERVAL_S, mixed=29.3, target=30.0)
    assert written is None
    assert after.position == 40.0
    assert after.output > 40.0


def test_a_clock_jump_counts_a_minute_at_most() -> None:
    drive = ValveDrive(True, 40.0, 1.0, 0.0, 40.0, 0.0)
    after, _ = valve(drive, 3600.0, mixed=29.0, target=30.0)
    assert after.output == pytest.approx(40.0 + VALVE_KP / VALVE_TI_S * 1.0 * 60.0)
    back = ValveDrive(True, 40.0, 1.0, 1000.0, 40.0, 1000.0)
    after, _ = valve(back, 500.0, mixed=29.0, target=30.0)
    assert after.loop_at == 500.0
    assert after.output == 40.0  # no time counted, the error unchanged


def test_the_first_step_after_taking_the_valve_writes_its_position() -> None:
    drive, written = valve(ValveDrive(), 0.0, mixed=30.0, target=30.0)
    assert written == 0.0
    assert drive.holding


def test_the_hand_back_leaves_the_valve_closed() -> None:
    drive = ValveDrive(True, 40.0, 0.0, 0.0, 40.0, 0.0)
    assert hand_back_valve(drive) == (ValveDrive(), 0.0)
    assert hand_back_valve(ValveDrive()) == (ValveDrive(), None)


# --- W41: a controller that cannot close ---------------------------------------------------
# The circuit's maximum is 40 °C in each of these.

MAX = 40.0
ABOVE = EntityLimits(low=45.0, high=80.0, step=0.5)  # a range wrong for a circuit of 40 °C


@pytest.mark.parametrize(
    ("low", "cannot"),
    [(39.9, False), (40.0, False), (40.1, True), (45.0, True), (10.0, False), (None, False)],
)
def test_w41_a_controller_cannot_close_only_with_a_known_lowest_above_the_maximum(
    low: float | None, cannot: bool
) -> None:
    assert cannot_close(EntityLimits(low=low, high=80.0), MAX) is cannot
    assert cannot_close(EntityLimits(low=low), MAX) is cannot


def test_w41_an_entity_that_tells_no_range_is_no_controller_that_cannot_close() -> None:
    assert not cannot_close(EntityLimits(), MAX)
    assert target_wanted(31.0, MAX, EntityLimits(), closed=True) == CLOSED_TARGET_C
    assert target_wanted(31.0, MAX, EntityLimits(), closed=True, shown=60.0) == CLOSED_TARGET_C


def test_w41_a_close_writes_the_lowest_where_the_controller_shows_more() -> None:
    assert target_wanted(30.0, MAX, ABOVE, closed=True, shown=60.0) == 45.0
    assert target_wanted(30.0, MAX, ABOVE, closed=True, shown=45.1) == 45.0


@pytest.mark.parametrize("shown", [45.0, 35.0, 0.0, -5.0, None, math.nan])
def test_w41_a_close_never_opens_the_valve_it_writes_nothing_downwards_only(
    shown: float | None,
) -> None:
    """Shown at the lowest, below it, or not known: nothing — a close never raises a target."""
    assert target_wanted(30.0, MAX, ABOVE, closed=True, shown=shown) is None


def test_w41_an_open_circuit_gets_nothing_from_a_range_that_cannot_close() -> None:
    assert target_wanted(30.0, MAX, ABOVE, closed=False, shown=60.0) is None
    assert target_wanted(30.0, MAX, ABOVE, closed=False) is None


def test_w41_a_range_that_can_close_closes_to_its_lowest_whatever_is_shown() -> None:
    low = EntityLimits(low=5.0, high=60.0, step=0.5)
    for shown in (None, 3.0, 5.0, 30.0, 60.0):
        assert target_wanted(30.0, MAX, low, closed=True, shown=shown) == 5.0
    assert target_wanted(30.0, MAX, EntityLimits(low=40.0), closed=True) == 40.0  # at the maximum


def test_w41_a_close_goes_out_at_once_against_what_the_controller_shows() -> None:
    """Written 30, shown 60, the lowest 45: the close is above the value written, below the shown
    one: at once — the old rule compared with the value written alone and waited."""
    drive = TargetDrive(True, 60.0, 30.0, 0.0)
    after, written = drive_target(drive, 45.0, 10.0, read_back=60.0, urgent=True)
    assert written == 45.0
    assert after.written == 45.0
    assert after.written_at == 10.0
    assert after.found == 60.0
    # not urgent: the same call waits for its interval
    assert drive_target(drive, 45.0, 10.0, read_back=60.0)[1] is None


def test_w41_a_close_already_written_and_not_yet_shown_waits_for_the_interval() -> None:
    drive = TargetDrive(True, 60.0, 45.0, 100.0)
    assert drive_target(drive, 45.0, 101.0, read_back=60.0, urgent=True)[1] is None
    just_before = 100.0 + TARGET_INTERVAL_S - 1.0
    assert drive_target(drive, 45.0, just_before, read_back=60.0, urgent=True)[1] is None
    due = 100.0 + TARGET_INTERVAL_S
    again, written = drive_target(drive, 45.0, due, read_back=60.0, urgent=True)
    assert written == 45.0
    assert again.written_at == due


@pytest.mark.parametrize("read_back", [None, 45.0, 30.0, 10.0])
def test_w41_an_urgent_value_not_below_what_is_shown_does_not_go_out_early(
    read_back: float | None,
) -> None:
    """Urgent never writes upwards: a value above what is written and not below what the
    controller shows waits as an ordinary change does."""
    drive = TargetDrive(True, 60.0, 30.0, 0.0)
    assert drive_target(drive, 45.0, 10.0, read_back=read_back, urgent=True)[1] is None


def test_w41_an_urgent_value_below_the_one_written_still_goes_out_at_once() -> None:
    drive = TargetDrive(True, 45.0, 31.0, 0.0)
    after, written = drive_target(drive, 5.0, 1.0, urgent=True)
    assert written == 5.0
    assert after.written == 5.0
    again, written = drive_target(drive, 5.0, 1.0, read_back=31.0, urgent=True)
    assert written == 5.0
    assert again.written == 5.0


def test_w41_the_hand_back_is_moved_into_the_controllers_range() -> None:
    """Found 35, range 45–80, the controller shows 60: the lowest, once; shown at or below the
    lowest, or not known: nothing — and the drive lets go in every case."""
    drive = TargetDrive(True, 35.0, 30.0, 0.0)
    assert hand_back_target(drive, MAX, ABOVE, shown=60.0) == (TargetDrive(), 45.0)
    for shown in (45.0, 30.0, None):
        assert hand_back_target(drive, MAX, ABOVE, shown=shown) == (TargetDrive(), None)
    assert hand_back_target(drive, MAX, ABOVE) == (TargetDrive(), None)


def test_w41_the_hand_back_is_capped_at_the_maximum_and_the_highest_then_the_lowest() -> None:
    drive = TargetDrive(True, 38.0, 30.0, 0.0)
    assert hand_back_target(drive, MAX, EntityLimits(low=10.0, high=36.0)) == (TargetDrive(), 36.0)
    wide = EntityLimits(low=10.0, high=60.0)
    assert hand_back_target(replace(drive, found=55.0), MAX, wide) == (TargetDrive(), 40.0)
    assert hand_back_target(replace(drive, found=5.0), MAX, wide) == (TargetDrive(), 10.0)


def test_w41_a_normal_range_hands_back_as_before() -> None:
    drive = TargetDrive(True, 38.0, 31.0, 0.0)
    normal = EntityLimits(low=10.0, high=60.0, step=0.5)
    assert hand_back_target(drive, MAX, normal) == (TargetDrive(), 38.0)
    assert hand_back_target(drive, MAX, normal, shown=31.0) == (TargetDrive(), 38.0)
    assert hand_back_target(drive, MAX) == (TargetDrive(), 38.0)
    assert hand_back_target(replace(drive, found=55.0), MAX) == (TargetDrive(), 40.0)
    nothing_found = TargetDrive(True, None, 31.0, 0.0)
    assert hand_back_target(nothing_found, MAX, normal) == (TargetDrive(), None)
    never = TargetDrive()
    assert hand_back_target(never, MAX, ABOVE, shown=60.0) == (never, None)


# W41: the water hold — the boiler's water held at the circuit's maximum.


NO_HOLD = WaterHold()
FINE = Safety()
TRIPPED = Safety(0.0, True, 60.0)
LOST = Safety(lost=True)


def _target_hold(
    hold: WaterHold = NO_HOLD,
    safety: Safety = FINE,
    *,
    mixed: float | None = 30.0,
    shown: float | None = None,
    blocked: bool = True,
) -> WaterHold:
    return follow_target_hold(hold, safety, mixed=mixed, shown=shown, maximum=MAX, blocked=blocked)


def test_w41_a_hold_is_off_by_default() -> None:
    assert WaterHold() == WaterHold(False, False, None, None)
    assert not WaterHold().held


@pytest.mark.parametrize("shown", [60.0, 45.0, 35.0, None])
def test_w41_a_trip_with_a_range_that_cannot_close_holds_at_once_whatever_is_shown(
    shown: float | None,
) -> None:
    hold = _target_hold(safety=TRIPPED, mixed=43.0, shown=shown)
    assert hold.held
    assert hold.hot
    assert hold.shown == shown


def test_w41_a_trip_with_a_range_that_can_close_starts_no_hold_the_slow_rule_stays() -> None:
    assert not _target_hold(safety=TRIPPED, mixed=43.0, shown=60.0, blocked=False).held
    assert not _target_hold(safety=Safety(), mixed=43.0, shown=60.0).held  # not tripped yet
    assert not _target_hold(safety=Safety(hot_since=0.0), mixed=43.0, shown=60.0).held


@pytest.mark.parametrize(("shown", "held"), [(45.0, True), (60.0, True), (35.0, False)])
def test_w41_the_sensor_lost_holds_where_the_controller_shows_above_the_maximum(
    shown: float, held: bool
) -> None:
    hold = _target_hold(safety=LOST, mixed=None, shown=shown)
    assert hold.held is held
    assert not hold.hot  # hot water was not among its reasons


def test_w41_the_sensor_lost_with_no_target_ever_shown_holds() -> None:
    assert _target_hold(safety=LOST, mixed=None, shown=None).held


def test_w41_the_sensor_lost_with_the_target_at_the_maximum_is_no_hold() -> None:
    assert not _target_hold(safety=LOST, mixed=None, shown=MAX).held


def test_w41_a_shown_value_not_known_now_is_the_last_one_shown() -> None:
    assert _target_hold(WaterHold(shown=45.0), LOST, mixed=None, shown=None).held
    assert not _target_hold(WaterHold(shown=35.0), LOST, mixed=None, shown=None).held
    assert _target_hold(WaterHold(shown=35.0), LOST, mixed=None, shown=45.0).held
    assert _target_hold(WaterHold(shown=45.0), LOST, mixed=None, shown=45.0).shown == 45.0
    assert _target_hold(WaterHold(shown=45.0), LOST, mixed=None, shown=None).shown == 45.0
    assert _target_hold(WaterHold(shown=45.0), LOST, mixed=None, shown=35.0).shown == 35.0


def test_w41_the_hold_ends_only_with_both_the_water_back_and_the_target_at_or_below() -> None:
    held = WaterHold(True, True, 45.0)
    # water back at or below the maximum, the controller still shows above: goes on
    assert _target_hold(held, mixed=38.0, shown=45.0).held
    assert _target_hold(held, mixed=MAX, shown=45.0).held
    assert _target_hold(held, mixed=38.0, shown=None).held  # the last one shown, 45
    # the target at or below the maximum, the water still above: goes on
    assert _target_hold(held, TRIPPED, mixed=43.0, shown=35.0).held
    assert _target_hold(held, mixed=41.0, shown=35.0).held
    # both: ends
    assert not _target_hold(held, mixed=38.0, shown=35.0).held
    assert not _target_hold(held, mixed=MAX, shown=MAX).held
    assert not _target_hold(WaterHold(True, True, 35.0), mixed=38.0, shown=None).held


def test_w41_the_hold_once_started_does_not_ask_for_the_range_again() -> None:
    """The range put right (``blocked`` off) does not end it: the target shown still does."""
    held = WaterHold(True, True, 45.0)
    assert _target_hold(held, mixed=38.0, shown=45.0, blocked=False).held
    assert not _target_hold(held, mixed=38.0, shown=35.0, blocked=False).held


def test_w41_a_hold_by_a_lost_sensor_goes_on_while_the_target_is_above() -> None:
    held = WaterHold(True, False, 45.0)
    assert _target_hold(held, LOST, mixed=None, shown=45.0).held
    assert _target_hold(held, LOST, mixed=None, shown=None).held
    # lowered to 35: gone, the sensor still lost
    assert not _target_hold(held, LOST, mixed=None, shown=35.0).held


def test_w41_a_hold_by_a_lost_sensor_ends_with_a_reading_back() -> None:
    held = WaterHold(True, False, 45.0)
    for reading in (30.0, 38.0, MAX):
        assert not _target_hold(held, mixed=reading, shown=45.0).held, reading
    # a reading back above the maximum goes on
    assert _target_hold(held, mixed=43.0, shown=45.0).held


def test_w41_a_hold_by_hot_water_stays_while_the_sensor_is_lost_whatever_is_shown() -> None:
    """Added after the code's critique: it ran too hot with that target, so it was not
    regulating, and the last known water was above the maximum."""
    held = WaterHold(True, True, 45.0)
    for shown in (45.0, 60.0, MAX, 35.0, None):
        assert _target_hold(held, LOST, mixed=None, shown=shown).held, shown
    # a target at or below the maximum: still held, still "hot"
    below = _target_hold(WaterHold(True, True, 35.0), LOST, mixed=None, shown=35.0)
    assert below.held
    assert below.hot
    assert _target_hold(WaterHold(True, True, 35.0), TRIPPED, mixed=None, shown=None).held


LOST_TRIPPED = Safety(0.0, True, 60.0, lost=True)  # too hot, then the sensor lost: it stays tripped


@pytest.mark.parametrize("shown", [60.0, 45.0, MAX, 35.0, None])
def test_w41_too_hot_water_with_the_sensor_then_lost_holds_whatever_the_target_shown(
    shown: float | None,
) -> None:
    """A tripped safety, no reading, a controller whose lowest is above the maximum: held at
    once — also with a target at or below the maximum, or never shown."""
    hold = _target_hold(safety=LOST_TRIPPED, mixed=None, shown=shown)
    assert hold.held
    assert hold.hot
    assert hold.shown == shown


def test_w41_too_hot_then_lost_with_a_range_that_can_close_starts_no_hold() -> None:
    assert not _target_hold(safety=LOST_TRIPPED, mixed=None, shown=60.0, blocked=False).held
    assert not _target_hold(safety=LOST_TRIPPED, mixed=None, shown=None, blocked=False).held


def test_w41_too_hot_then_lost_keeps_the_last_shown_when_nothing_is_shown_now() -> None:
    hold = _target_hold(WaterHold(shown=35.0), LOST_TRIPPED, mixed=None, shown=None)
    assert hold.held
    assert hold.shown == 35.0


def test_w41_the_hold_after_too_hot_water_and_a_lost_sensor_ends_with_the_reading_back() -> None:
    """Too hot, the sensor lost, a reading back: it ends once the water is at or below the maximum
    and the target shown is at or below it — as for a hold that was never lost."""
    hold = _target_hold(safety=TRIPPED, mixed=60.0, shown=35.0)
    assert hold.held
    hold = _target_hold(hold, LOST_TRIPPED, mixed=None, shown=35.0)
    assert hold.held
    assert hold.hot
    # a reading back, still above the maximum: goes on
    assert _target_hold(hold, TRIPPED, mixed=43.0, shown=35.0).held
    # at or below the maximum with the target at or below: ends
    assert not _target_hold(hold, mixed=38.0, shown=35.0).held
    assert not _target_hold(hold, mixed=MAX, shown=MAX).held
    assert not _target_hold(hold, mixed=38.0, shown=None).held  # the last shown, 35
    # at or below the maximum with the controller showing above it: goes on
    assert _target_hold(hold, mixed=38.0, shown=45.0).held
    assert _target_hold(WaterHold(True, True, None), mixed=38.0, shown=None).held  # never shown


def test_w41_a_hold_a_lost_sensor_began_still_ends_at_a_target_at_or_below_the_maximum() -> None:
    """As before the critique: only a hold that began with too hot water goes on with a lost
    sensor whatever the target."""
    began_lost = _target_hold(safety=LOST, mixed=None, shown=45.0)
    assert began_lost.held
    assert not began_lost.hot
    for shown in (35.0, MAX):
        assert not _target_hold(began_lost, LOST, mixed=None, shown=shown).held, shown
    assert _target_hold(began_lost, LOST, mixed=None, shown=None).held  # the last shown, 45
    # the reading back at or below the maximum: ends, with either target
    assert not _target_hold(began_lost, mixed=38.0, shown=35.0).held
    assert not _target_hold(began_lost, mixed=MAX, shown=MAX).held
    assert not _target_hold(began_lost, mixed=38.0, shown=45.0).held
    # a reading back above the maximum: goes on
    assert _target_hold(began_lost, mixed=43.0, shown=35.0).held


def test_w41_no_start_no_hold_on_a_good_reading() -> None:
    for shown in (None, 35.0, 45.0, 60.0):
        assert not _target_hold(mixed=30.0, shown=shown).held
        assert not _target_hold(mixed=MAX, shown=shown, safety=Safety()).held


# B: a valve that takes a position; a close that has not gone out.


def _valve_hold(hold: WaterHold, safety: Safety, *, unsent: bool, now: float) -> WaterHold:
    return follow_valve_hold(hold, safety, unsent=unsent, now=now)


def test_w41_a_close_not_gone_out_holds_after_180_s_with_the_sensor_lost() -> None:
    assert STUCK_S == 180.0
    hold = _valve_hold(WaterHold(), LOST, unsent=True, now=1000.0)
    assert not hold.held
    assert hold.unsent_since == 1000.0
    hold = _valve_hold(hold, LOST, unsent=True, now=1000.0 + STUCK_S - 1.0)
    assert not hold.held
    assert hold.unsent_since == 1000.0
    hold = _valve_hold(hold, LOST, unsent=True, now=1000.0 + STUCK_S)
    assert hold.held
    assert _valve_hold(hold, LOST, unsent=True, now=5000.0).held  # goes on


def test_w41_a_close_that_has_gone_out_ends_the_hold_and_the_wait() -> None:
    held = WaterHold(True, False, None, 0.0)
    ended = _valve_hold(held, LOST, unsent=False, now=500.0)
    assert not ended.held
    assert ended.unsent_since is None
    waiting = _valve_hold(WaterHold(unsent_since=0.0), LOST, unsent=False, now=100.0)
    assert not waiting.held
    assert waiting.unsent_since is None
    # a new failure counts from its own start
    again = _valve_hold(ended, LOST, unsent=True, now=600.0)
    assert again.unsent_since == 600.0
    assert not _valve_hold(again, LOST, unsent=True, now=600.0 + STUCK_S - 1.0).held


def test_w41_the_sensor_back_ends_the_hold() -> None:
    held = WaterHold(True, False, None, 0.0)
    assert not _valve_hold(held, Safety(), unsent=True, now=500.0).held


def test_w41_a_close_not_gone_out_with_the_sensor_there_is_no_hold_of_this_kind() -> None:
    hold = WaterHold()
    for now in (0.0, 100.0, 1000.0, 100000.0):
        hold = _valve_hold(hold, Safety(), unsent=True, now=now)
        assert not hold.held
    hot = _valve_hold(WaterHold(), TRIPPED, unsent=True, now=0.0)
    assert not _valve_hold(hot, TRIPPED, unsent=True, now=10000.0).held


def test_w41_nothing_unsent_is_no_wait() -> None:
    assert _valve_hold(WaterHold(), LOST, unsent=False, now=0.0) == WaterHold()
    assert not _valve_hold(WaterHold(), Safety(), unsent=False, now=10.0).held


def test_w41_a_clock_set_back_starts_the_wait_again() -> None:
    waiting = WaterHold(unsent_since=1000.0)
    hold = _valve_hold(waiting, LOST, unsent=True, now=500.0)
    assert not hold.held
    assert hold.unsent_since == 500.0
    assert not _valve_hold(hold, LOST, unsent=True, now=500.0 + STUCK_S - 1.0).held
    assert _valve_hold(hold, LOST, unsent=True, now=500.0 + STUCK_S).held
    # a time in the future while held: the wait starts again, nothing breaks
    back = _valve_hold(WaterHold(True, False, None, 1000.0), LOST, unsent=True, now=500.0)
    assert back.unsent_since == 500.0


# --- W60: a safety close of a valve run by position always goes out ----------------------------
# 0 % at the close's first step, whatever was written last, and again every minute while it lasts;
# with the sensor lost, a valve that still reports open 3 minutes on holds the boiler's water.

WRITTEN_CLOSED = ValveDrive(True, 0.0, None, None, 0.0, 0.0, DriveState.IDLE, closed_since=0.0)
RESTORED_CLOSED = ValveDrive(holding=True, position=0.0)  # after a restart: written when, unknown
OPEN_40 = ValveDrive(True, 40.0, 1.0, 0.0, 40.0, 0.0, DriveState.REGULATING)
FROM = [
    pytest.param(WRITTEN_CLOSED, id="written_closed"),
    pytest.param(RESTORED_CLOSED, id="restart"),
    pytest.param(OPEN_40, id="open"),
]


def _tens(start: float, end: float) -> list[float]:
    """Control's steps, 10 s apart, from ``start`` up to and with ``end``."""
    return [start + 10.0 * k for k in range(round((end - start) / 10.0) + 1)]


def _closing(drive: ValveDrive, times: list[float], **kw) -> tuple[ValveDrive, list[float]]:
    """The valve closed for safety at each of ``times``: the drive after, and when 0 % went out."""
    found = []
    for now in times:
        drive, written = valve(drive, now, closed=True, **kw)
        assert drive.state is DriveState.SAFETY
        if written is not None:
            assert written == 0.0
            found.append(now)
    return drive, found


def _watched(
    drive: ValveDrive, readings: list[tuple[float, float | None]], **kw
) -> list[tuple[float, float]]:
    """The mixed water's watch and the valve together, step by step: each write with its time."""
    safety, found = Safety(), []
    for now, mixed in readings:
        safety = follow_safety(safety, mixed, MAX, now)
        drive, written = valve(drive, now, mixed, closed=safety.closes, **kw)
        if written is not None:
            found.append((now, written))
    return found


def test_w60_the_two_values() -> None:
    assert mixing.CLOSE_REPEAT_S == 60.0
    assert mixing.VALVE_OPEN_READ_PCT == 5.0


@pytest.mark.parametrize("drive", [WRITTEN_CLOSED, RESTORED_CLOSED], ids=["idle", "restart"])
def test_w60_too_hot_water_closes_a_valve_already_written_closed_and_again_each_minute(
    drive: ValveDrive,
) -> None:
    """Somebody opened it: hot from 1000 s, tripped at 1060, back under the maximum at 1200."""
    readings = [(now, 60.0) for now in _tens(1000.0, 1190.0)]
    readings += [(now, 39.0) for now in _tens(1200.0, 2000.0)]
    assert _watched(drive, readings, claims=False) == [(1060.0, 0.0), (1120.0, 0.0), (1180.0, 0.0)]


@pytest.mark.parametrize("mixed", [None, math.nan], ids=["lost", "nan"])
@pytest.mark.parametrize("claims", [False, True], ids=["idle", "claims"])
@pytest.mark.parametrize("drive", FROM)
def test_w60_a_lost_sensor_closes_at_once_and_again_each_minute(
    drive: ValveDrive, claims: bool, mixed: float | None
) -> None:
    readings = [(now, mixed) for now in _tens(1000.0, 1190.0)]
    assert _watched(drive, readings, claims=claims) == [
        (1000.0, 0.0),
        (1060.0, 0.0),
        (1120.0, 0.0),
        (1180.0, 0.0),
    ]


def test_w60_the_close_is_repeated_at_60_s_not_before() -> None:
    drive, found = _closing(OPEN_40, [100.0, 159.0, 160.0, 219.9, 220.0])
    assert found == [100.0, 160.0, 220.0]
    assert _closing(drive, [310.0, 400.0])[1] == [310.0, 400.0]  # control's steps far apart


def test_w60_nothing_more_is_written_once_the_close_has_ended() -> None:
    drive, _ = _closing(OPEN_40, _tens(0.0, 300.0))
    for now in _tens(310.0, 3000.0):
        drive, written = valve(drive, now, claims=False)
        assert written is None
        assert drive.state is DriveState.IDLE


@pytest.mark.parametrize("mixed", [25.0, 41.9], ids=["cool", "above_the_maximum"])
def test_w60_an_idle_valve_without_a_fault_is_written_closed_once(mixed: float) -> None:
    """As before W60: the circuit calls for nothing, and the water is no 2 K above its maximum."""
    drive, found = OPEN_40, []
    for now in _tens(10.0, 3600.0):
        drive, written = valve(drive, now, mixed, claims=False)
        if written is not None:
            found.append((now, written))
    assert found == [(10.0, 0.0)]


@pytest.mark.parametrize(
    ("step", "expected"),
    [
        pytest.param(-500.0, [500.0, 560.0, 620.0], id="set_back"),
        pytest.param(3600.0, [4600.0, 4660.0, 4720.0], id="an_hour_forward"),
    ],
)
def test_w60_a_clock_that_moves_costs_one_write_and_the_minute_starts_again(
    step: float, expected: list[float]
) -> None:
    drive, found = _closing(WRITTEN_CLOSED, [1000.0])
    assert found == [1000.0]
    assert _closing(drive, _tens(1000.0 + step, 1130.0 + step))[1] == expected


def test_w60_a_close_written_at_an_unknown_time_is_written() -> None:
    unknown = ValveDrive(True, position=0.0, written_at=None, state=DriveState.SAFETY)
    assert _closing(unknown, _tens(10.0, 80.0))[1] == [10.0, 70.0]


@pytest.mark.parametrize("drive", FROM)
def test_w60_a_close_that_fails_is_tried_at_the_next_step(drive: ValveDrive) -> None:
    """The first close and a repeated one: each step until it goes through, then each minute."""
    tried = []
    for now in _tens(1000.0, 1200.0):
        after, written = valve(drive, now, None, closed=True)
        if written is None:
            drive = after
            continue
        assert written == 0.0
        tried.append(now)
        failed = now < 1030.0 or 1080.0 < now < 1110.0
        drive = unwritten_valve(drive, after) if failed else after
    assert tried == [1000.0, 1010.0, 1020.0, 1030.0, 1090.0, 1100.0, 1110.0, 1170.0]


@pytest.mark.parametrize("claims", [False, True], ids=["idle", "claims"])
def test_w60_each_loss_of_a_sensor_that_comes_and_goes_closes_at_once(claims: bool) -> None:
    """Back at the target, so that the loop itself asks for nothing in between."""
    lost = {1000.0, 1020.0, 1030.0, 1050.0}
    readings = [(now, None if now in lost else 30.0) for now in _tens(1000.0, 1200.0)]
    assert _watched(WRITTEN_CLOSED, readings, claims=claims) == [
        (1000.0, 0.0),
        (1020.0, 0.0),
        (1050.0, 0.0),
    ]


def test_w60_a_valve_closed_for_safety_is_taken_for_closed_240_s_after_the_last_close() -> None:
    drive, found = _closing(WRITTEN_CLOSED, _tens(1000.0, 1300.0))
    assert found[-1] == 1300.0
    drive, _ = valve(drive, 1310.0, claims=False)
    ready = [
        can_take(drive, target=30.0, mixed=25.0, flow=35.0, claims=False, now=now)
        for now in (1310.0, 1539.0, 1540.0)
    ]
    assert ready == [False, False, True]


def _shown_hold(
    hold: WaterHold, now: float, shown: float | None, safety: Safety = LOST, unsent: bool = False
) -> WaterHold:
    return follow_valve_hold(hold, safety, unsent=unsent, shown=shown, now=now)


@pytest.mark.parametrize("shown", [5.1, 60.0, 100.0])
def test_w60_a_valve_reporting_open_for_180_s_with_the_sensor_lost_holds(shown: float) -> None:
    hold = WaterHold()
    for now in (1000.0, 1120.0, 1179.0):
        hold = _shown_hold(hold, now, shown)
        assert not hold.held
    hold = _shown_hold(hold, 1180.0, shown)
    assert hold.held
    assert _shown_hold(hold, 9000.0, shown).held  # goes on


@pytest.mark.parametrize("shown", [5.0, 3.0, 0.0, None, math.nan])
def test_w60_a_valve_reporting_closed_or_nothing_usable_holds_nothing(shown: float | None) -> None:
    hold = WaterHold()
    for now in _tens(0.0, 1000.0):
        hold = _shown_hold(hold, now, shown)
        assert not hold.held


def test_w60_a_valve_that_travels_for_two_minutes_holds_nothing() -> None:
    hold = WaterHold()
    for now in _tens(0.0, 1000.0):
        hold = _shown_hold(hold, now, max(0.0, 100.0 - now * 100.0 / 120.0))
        assert not hold.held
    # opened again later: the three minutes start anew
    assert not _shown_hold(_shown_hold(hold, 1010.0, 60.0), 1189.0, 60.0).held


@pytest.mark.parametrize("first", ["unsent", "open"])
def test_w60_a_close_not_gone_out_and_a_valve_reporting_open_share_one_clock(first: str) -> None:
    unsent, reported = {"unsent": True, "shown": None}, {"unsent": False, "shown": 60.0}
    before, after = (unsent, reported) if first == "unsent" else (reported, unsent)
    hold = WaterHold()
    for now in _tens(0.0, 170.0):
        hold = _shown_hold(hold, now, **(before if now < 100.0 else after))
        assert not hold.held
    assert _shown_hold(hold, 180.0, **after).held


@pytest.mark.parametrize(
    ("ends", "goes_on"),
    [
        pytest.param({"shown": 5.0}, False, id="closed"),
        pytest.param({"shown": 60.0, "safety": Safety()}, False, id="sensor_back"),
        pytest.param({"shown": None, "safety": Safety()}, False, id="sensor_back_valve_unknown"),
        pytest.param({"shown": 5.1}, True, id="just_open"),
        pytest.param({"shown": None}, True, id="unknown"),
        pytest.param({"shown": math.nan}, True, id="nan"),
        pytest.param({"shown": 0.0, "unsent": True}, True, id="closed_but_the_close_not_out"),
    ],
)
def test_w60_what_ends_the_hold(ends: dict, goes_on: bool) -> None:
    held = _shown_hold(_shown_hold(WaterHold(), 0.0, 60.0), 180.0, 60.0)
    assert held.held
    assert _shown_hold(held, 190.0, **ends).held is goes_on


@pytest.mark.parametrize("gone", [None, math.nan], ids=["unknown", "nan"])
def test_w60_a_valve_once_reported_open_counts_as_open_until_it_reports_closed(
    gone: float | None,
) -> None:
    """Open for 170 s, then its position not known for 60 s: held at 180 s all the same."""
    hold = WaterHold()
    for now in _tens(0.0, 230.0):
        hold = _shown_hold(hold, now, 60.0 if now <= 170.0 else gone)
        assert hold.held is (now >= 180.0)
    hold = _shown_hold(hold, 240.0, 0.0)
    assert not hold.held
    for now in _tens(250.0, 1000.0):  # closed since: not known is no "open" again
        hold = _shown_hold(hold, now, gone)
        assert not hold.held


@pytest.mark.parametrize("seen_open", [False, True])
def test_w60_a_hold_of_an_unsent_close_ends_as_it_goes_out_unless_the_valve_was_seen_open(
    seen_open: bool,
) -> None:
    hold = WaterHold()
    for now in _tens(0.0, 200.0):
        shown = 60.0 if seen_open and now == 100.0 else None
        hold = _shown_hold(hold, now, shown, unsent=True)
    assert hold.held
    assert _shown_hold(hold, 210.0, None).held is seen_open


def test_w60_too_hot_water_with_the_sensor_there_is_not_this_hold_s() -> None:
    """``Safety.stuck`` protects there. The sensor lost after it, the hold comes in 180 s."""
    hold = WaterHold()
    for now in _tens(0.0, 1000.0):
        hold = _shown_hold(hold, now, 60.0, TRIPPED)
        assert not hold.held
    for now in _tens(1010.0, 1190.0):
        hold = _shown_hold(hold, now, 60.0, replace(TRIPPED, lost=True))
    assert hold.held


def test_w60_a_clock_set_back_starts_the_reported_open_wait_again() -> None:
    hold = _shown_hold(WaterHold(), 1000.0, 60.0)
    hold = _shown_hold(hold, 500.0, 60.0)
    assert not _shown_hold(hold, 679.0, 60.0).held
    assert _shown_hold(hold, 680.0, 60.0).held


# --- W55: the gate — a valve wide open as the boiler's water rises at the ramp's pace -----------

RISE_K = 16.0  # the boiler's water rises this far, at the ramp's 1 K a minute (rule 8 of W55)
RISE_K_PER_S = 1.0 / 60.0


def rise_on_a_wide_open_valve(
    *, target: float, maximum: float, returning: float, excess: float = EXCESS_DEFAULT_K
) -> tuple[float, float, Safety]:
    """The valve the plugin runs, wide open and regulating (100 % written, the mixed water at its
    target) at the boiler's water of the target plus the excess; the boiler's water then rises
    ``RISE_K`` at 1 K a minute. The loop samples every 30 s; the actuator travels a full run
    time (``VALVE_RUN_S``) from closed to open, so it follows what was written late; the mixed
    water is the return and the boiler's water mixed by the actuator's real position (the share
    that gives the target at 100 % before the rise). One second a tick, half an hour. Returns the
    highest mixed water, the longest time in a row above the maximum + 2 K and the safety's state
    at the end."""
    before = target + excess
    share = (target - returning) / (before - returning) / 100.0
    drive = ValveDrive(True, 100.0, 0.0, 0.0, 100.0, 0.0, DriveState.REGULATING)
    safety = Safety()
    actual = commanded = 100.0
    peak = above = longest = 0.0
    for second in range(1, 30 * 60 + 1):
        boiler = before + min(RISE_K, RISE_K_PER_S * second)
        travel = 100.0 / VALVE_RUN_S
        actual += max(-travel, min(travel, commanded - actual))
        mixed = returning + (boiler - returning) * share * actual
        peak = max(peak, mixed)
        above = above + 1.0 if mixed > maximum + OVERHEAT_K else 0.0
        longest = max(longest, above)
        if second % int(VALVE_INTERVAL_S) == 0:
            safety = follow_safety(safety, mixed, maximum, float(second))
            drive, written = drive_valve(
                drive,
                target=target,
                maximum=maximum,
                mixed=mixed,
                claims=True,
                closed=safety.closes,
                heating=True,
                now=float(second),
            )
            commanded = commanded if written is None else written
    return peak, longest, safety


@pytest.mark.parametrize("returning_below", [5.0, 10.0])
@pytest.mark.parametrize("highest_above", [2.5, 5.0])
def test_w55_gate_at_the_ramps_pace_the_mixed_water_never_stays_above_the_highest_plus_2_k(
    returning_below: float, highest_above: float
) -> None:
    """The gate of W55 (rule 8): beside a valve the plugin runs the setpoint goes by the ramp, and
    at that pace the mixed water never stays above the circuit's highest + 2 K for 60 s — the same
    wide-open valve that a 16 K leap in half a minute kept hot for up to 120 s. The circuit's target
    is 30 °C, its highest 32.5 or 35 °C (at 30, no margin, this model trips at the old pace too),
    the return 5 or 10 K under the target, the excess the default 5 K."""
    target = 30.0
    peak, longest, safety = rise_on_a_wide_open_valve(
        target=target, maximum=target + highest_above, returning=target - returning_below
    )
    assert EXCESS_DEFAULT_K == 5.0
    assert longest < OVERHEAT_S, (peak, longest)
    assert not safety.tripped, (peak, longest)
    assert not safety.stuck


# --- W58: the calmer valve (plan-w58-calm-valve.md) --------------------------------------------


def test_w58_drive_valve_takes_the_setpoint_and_the_belief_and_defaults_keep_the_old_meaning() -> (
    None
):
    parameters = inspect.signature(drive_valve).parameters
    assert parameters["setpoint"].default is None
    assert parameters["hot_water_believed"].default is True
    assert parameters["setpoint"].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["hot_water_believed"].kind is inspect.Parameter.KEYWORD_ONLY


def test_w58_the_hour_after_x_is_gone_from_the_drive() -> None:
    """(Its constant is asserted gone in ``test_the_rules_values_are_the_plan_s``.)"""
    assert "x_at" not in {field.name for field in dataclasses.fields(ValveDrive)}


@pytest.mark.parametrize(
    ("target", "flow", "expected"),
    [
        (30.0, 70.0, 29.9),
        (30.0, 75.0, 28.0),
        (30.0, 40.1, 57.5),
        (30.0, 41.0, 55.5),
        (30.0, 46.1, 47.0),
        (30.0, 60.0, 34.7),
        (45.0, 70.0, 38.1),
        (25.0, 70.0, 28.0),
        (27.0, 70.0, 28.7),
    ],
)
def test_w58_wide_open_is_the_position_that_gives_what_a_wide_open_valve_gives_at_1_k_above(
    target: float, flow: float, expected: float
) -> None:
    """100 x (6 / (flow - T + 5)) ^ 0.6: the water 1 K above the target gives 100 %."""
    assert wide_open(target, flow) == pytest.approx(expected, abs=0.06)


@pytest.mark.parametrize("flow", [31.0, 30.9, 30.0, 20.0, -5.0])
def test_w58_wide_open_is_100_where_the_water_is_no_more_than_1_k_above_the_target(
    flow: float,
) -> None:
    """``max(flow, T + 1)``: a flow at or under the target + 1 K counts as that, no root of a
    base above 1."""
    assert wide_open(30.0, flow) == pytest.approx(100.0)


def test_w58_wide_open_is_between_0_and_100_and_falls_as_the_water_gets_hotter() -> None:
    for target in (20.0, 27.0, 30.0, 45.0, 60.0):
        last = 100.0 + 1e-9
        for flow in range(0, 131, 5):
            found = wide_open(target, float(flow))
            assert 0.0 < found <= 100.0 + 1e-9
            assert found <= last + 1e-9
            last = found


def test_w58_valve_rule_has_the_plan_s_six_values_and_is_a_string_enum() -> None:
    assert issubclass(ValveRule, StrEnum)
    assert {rule.value for rule in ValveRule} == {
        "step",
        "hot_water_limit",
        "hot_water",
        "proportion",
        "reopening",
        "loop",
    }
    assert ValveRule("hot_water") == "hot_water"


def test_w58_a_drive_nothing_has_decided_has_no_rule_and_the_rule_does_not_compare() -> None:
    assert ValveDrive().rule is None
    drive = ValveDrive(True, 40.0, 0.0, 0.0, 40.0, 0.0, DriveState.REGULATING)
    assert replace(drive, rule=ValveRule("loop")) == replace(drive, rule=ValveRule("step"))
    [field] = [f for f in dataclasses.fields(ValveDrive) if f.name == "rule"]
    assert field.compare is False
    assert field.default is None


def test_w58_a_close_for_safety_or_a_lost_claim_clears_the_rule_whatever_it_was() -> None:
    drive = ValveDrive(True, 40.0, 0.0, 0.0, 40.0, 0.0, DriveState.REGULATING)
    running, _ = valve(drive, 30.0, 33.5, flow=36.0)
    assert running.rule == "proportion"
    for kw in ({"closed": True}, {"claims": False}, {"heating": False}):
        after, _ = valve(running, 60.0, 33.5, **kw)
        assert after.rule is None
