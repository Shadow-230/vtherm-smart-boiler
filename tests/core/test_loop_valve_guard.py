"""W61, "Restart, unload, crash": the guard of open valves through a new session, at the loop's
level (``docs/en/development/plans/plan-w61-enough-flow.md``). Written from the plan and the
second wave's contract, not from the code.

Switching control off and on starts a new session. The guard's state and the rooms' remembered
"asks" are kept through it, as the cut-off's is; "the last step heated the rooms" is not — it
starts false, so a burn between Y and X needs X again after control was off (R6). Only a restart
or a reload starts afresh (nothing is stored). Every test asserts what is written to the boiler.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlInputs,
    ControlState,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.guards import GuardConfig, WriteType
from custom_components.vtherm_smart_boiler.core.loop import (
    LoopConfig,
    LoopOutput,
    LoopState,
    loop_step,
    new_session,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardConfig as ValveGuardConfig
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardRoom,
    GuardState,
    GuardStatus,
    Opening,
)

CONFIG = LoopConfig(
    control=ControlConfig(
        curve=HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0),
        ramp_k_per_min=None,
        valve_guard=ValveGuardConfig(),  # X 50, Y 25, W 2 minutes
    ),
    setpoint_guard=GuardConfig(write_type=WriteType.EXPIRING),
)


def inputs(t: float, percent: float | None, **kw) -> ControlInputs:
    """A step: one room calling with its valve at ``percent`` (``None``: cannot be read), VT's
    central boiler on."""
    kw.setdefault("enabled", True)
    kw.setdefault(
        "zones",
        (ZoneState("z", 20.0, 21.0, True, reported_at=t, valve_open=0.6),),
    )
    kw.setdefault("openings", (GuardRoom("z", (Opening("z-v", percent=percent),)),))
    kw.setdefault("flame", False)
    kw.setdefault("vt_heat", True)
    return ControlInputs(now=t, dhw=False, outdoor_sensor=5.0, **kw)


def steps(
    state: LoopState, start: float, end: float, percent: float | None, **kw
) -> tuple[LoopState, list[LoopOutput]]:
    """Steps every 10 s from ``start`` to ``end`` (included)."""
    outs: list[LoopOutput] = []
    t = start
    while t <= end:
        state, out = loop_step(state, inputs(t, percent, **kw), None, CONFIG)
        outs.append(out)
        t += 10.0
    return state, outs


def heats(out: LoopOutput) -> bool:
    command = out.decision.command
    return command is not None and command.ch_enable is True


def held_off(out: LoopOutput) -> bool:
    command = out.decision.command
    return command is not None and command.ch_enable is False


def burning() -> tuple[LoopState, float]:
    """A session that started at 60 and went on at 40: a burn between Y and X, at 60 s."""
    state, outs = steps(LoopState(), 0.0, 20.0, 60.0)
    assert heats(outs[-1])
    state, outs = steps(state, 30.0, 60.0, 40.0)
    assert all(heats(out) for out in outs)
    assert state.control.heats_rooms is True
    return state, 60.0


def test_a_new_session_keeps_the_guards_state_and_the_rooms_memory_but_not_the_burn() -> None:
    state, now = burning()
    fresh = new_session(state, now + 10.0)
    assert fresh.control.guard == state.control.guard
    assert fresh.control.asked == state.control.asked
    assert fresh.control.asked  # something was remembered: the room asked
    assert fresh.control.heats_rooms is False


def test_a_burn_between_y_and_x_needs_x_again_after_control_was_off_and_on() -> None:
    """R6: the burn was not stored. Control off and on with the valve at 40 (below X, above Y):
    the boiler is not lit by it — "off" is written — where, without the new session, the burn
    would have gone on."""
    state, now = burning()
    same, outs = steps(state, now + 10.0, now + 60.0, 40.0)
    assert all(heats(out) for out in outs)  # no new session: it goes on
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 120.0, 40.0)
    assert not any(heats(out) for out in outs)
    assert held_off(outs[-1])
    assert Reason.VALVES_TOO_CLOSED in outs[-1].decision.reasons
    assert outs[-1].decision.guard.status is GuardStatus.HELD
    assert same.control.heats_rooms is True


def test_and_it_starts_again_at_x() -> None:
    state, now = burning()
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 60.0, 40.0)
    assert not any(heats(out) for out in outs)
    fresh, outs = steps(fresh, now + 70.0, now + 90.0, 50.0)
    assert heats(outs[-1])


def test_control_off_in_between_writes_nothing_and_follows_the_guard() -> None:
    """Switched off, nothing is written; the guard is still followed, and on again at 40 nothing
    heats."""
    state, now = burning()
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 60.0, 40.0, enabled=False)
    assert all(out.ch_enable is None and out.setpoint is None for out in outs)
    assert fresh.control.guard.status is GuardStatus.HELD
    fresh, outs = steps(fresh, now + 70.0, now + 130.0, 40.0)
    assert not any(heats(out) for out in outs)


def test_a_wait_running_at_the_new_session_goes_on_at_its_own_time() -> None:
    """The valve fell below Y at 30; the session changes in the wait; the wait's end stays where
    it was (W of 2 minutes from 30: 150), not begun again at the new session."""
    state, _outs = steps(LoopState(), 0.0, 20.0, 60.0)
    state, _outs = steps(state, 30.0, 50.0, 10.0)
    assert state.control.guard.below_since == pytest.approx(30.0)
    fresh = new_session(state, 60.0)
    assert fresh.control.guard.below_since == pytest.approx(30.0)
    fresh, outs = steps(fresh, 70.0, 160.0, 10.0)
    assert not any(heats(out) for out in outs)  # a new session never burns: held from the start


def test_a_restart_starts_the_guard_afresh_and_a_new_start_needs_x() -> None:
    """Nothing is stored: a restart's fresh state holds nothing, has heated nothing, remembers no
    room; at 40 it holds the rooms' heat off all the same — the first start needs X."""
    _state, now = burning()
    restarted = LoopState(control=ControlState())
    assert restarted.control.guard == GuardState()
    assert restarted.control.asked == {}
    restarted, outs = steps(restarted, now + 100.0, now + 160.0, 40.0)
    assert not any(heats(out) for out in outs)


@pytest.mark.parametrize("percent", [None, float("nan"), -5.0, 250.0])
def test_a_new_session_met_by_a_reading_that_is_no_opening_does_not_crash_or_heat(
    percent,
) -> None:
    """Negative: the kept state met by a valve that cannot be read: it counts 0, the room asks, so
    the guard holds the rooms off, locked; nothing crashes, nothing is written to heat."""
    state, now = burning()
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 60.0, percent)
    assert not any(heats(out) for out in outs)
    assert outs[-1].decision.guard.status is GuardStatus.LOCKED
    assert Reason.VALVES_NOT_KNOWN in outs[-1].decision.reasons


def test_a_new_session_keeps_a_lock_and_it_ends_when_the_valve_is_read_again() -> None:
    state, _outs = steps(LoopState(), 0.0, 60.0, None)
    assert state.control.guard.status is GuardStatus.LOCKED
    fresh = new_session(state, 70.0)
    assert fresh.control.guard.status is GuardStatus.LOCKED
    fresh, outs = steps(fresh, 80.0, 120.0, 50.0)
    assert heats(outs[-1])


def test_a_new_session_with_the_guard_off_keeps_a_state_that_holds_nothing() -> None:
    """The guard switched off: the new session carries its "off" state; the same commands as
    before the guard, whatever the valves say."""
    off_config = LoopConfig(
        control=ControlConfig(
            curve=CONFIG.control.curve, ramp_k_per_min=None, valve_guard=ValveGuardConfig(on=False)
        ),
        setpoint_guard=CONFIG.setpoint_guard,
    )
    state = LoopState()
    for t in range(0, 60, 10):
        state, out = loop_step(state, inputs(float(t), 0.0), None, off_config)
    assert heats(out)
    assert out.decision.guard.status is GuardStatus.OFF
    fresh = new_session(state, 70.0)
    assert fresh.control.guard.status is GuardStatus.OFF
    fresh, out = loop_step(fresh, inputs(80.0, 0.0), None, off_config)
    assert heats(out)


def test_a_new_session_keeps_that_a_room_is_near_freezing() -> None:
    """W67, F1: what is known of a room is a fact about the room. Read at 3 °C, its valve at 10 %
    (W67's F2: a way), its thermometer silent while control is switched off and on: it heats at
    once, where a restart, which knows nothing of it, keeps it waiting for the sum."""
    config = replace(CONFIG, control=replace(CONFIG.control, valve_guard=ValveGuardConfig()))

    def cold(t: float, temperature: float | None) -> ControlInputs:
        zones = (
            ZoneState("z", temperature, 21.0, True, reported_at=t, valve_open=0.6),
            ZoneState("other", 20.0, 18.0, True, reported_at=t, valve_open=0.0),
        )
        openings = (
            GuardRoom("z", (Opening("z-v", percent=10.0),)),
            GuardRoom("other", (Opening("other-v", percent=0.0),)),
        )
        return inputs(t, None, zones=zones, openings=openings)

    state, out = loop_step(LoopState(), cold(0.0, 3.0), None, config)
    assert heats(out)
    assert out.decision.guard.lifted_by == ("z",)
    assert state.control.near_freezing["z"].near is True
    fresh = new_session(state, 10.0)
    assert fresh.control.near_freezing == state.control.near_freezing
    fresh, out = loop_step(fresh, cold(20.0, None), None, config)
    assert heats(out)
    assert out.decision.guard.lifted_by == ("z",)
    _restarted, out = loop_step(LoopState(), cold(20.0, None), None, config)
    assert held_off(out)
    assert Reason.VALVES_TOO_CLOSED in out.decision.reasons
    assert out.decision.guard.lifted_by == ()
