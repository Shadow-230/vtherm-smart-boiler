"""I28: a mixing circuit's target, its safety and the valve's two drives (A and B)."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive, MixingTarget
from custom_components.vtherm_smart_boiler.core.mixing import (
    CLOSED_TARGET_C,
    MIXING_MARGIN_K,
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
    _on_step,
    boiler_need,
    drive_target,
    drive_valve,
    follow_safety,
    hand_back_target,
    hand_back_valve,
    target_wanted,
    usable,
)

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


def test_it_calls_where_one_of_its_rooms_calls() -> None:
    assert FLOOR.calls({"bath"})
    assert not FLOOR.calls({"kitchen"})
    assert not FLOOR.calls(set())
    only = MixingCircuit("floor", maximum=40.0, fixed=30.0, every_room=True)
    assert only.calls({"kitchen"})
    assert not only.calls(set())


def test_the_boiler_needs_its_target_plus_the_margin() -> None:
    assert MIXING_MARGIN_K == 5.0
    assert boiler_need(30.0) == 35.0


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
    """A target entity that cannot take the range: nothing written, closed or not."""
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
