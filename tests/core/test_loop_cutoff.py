"""W33, R2 rule 8: the outdoor cut-off's state through a new session, at the loop's level
(``docs/en/development/plans/plan-w33-outdoor-cutoff.md``). Written from the plan.

Switching control off and on starts a new session; the cut-off's state is kept through it, so
switching control on with the outdoor inside the band after it held keeps heating held off. Only
a restart or a reload starts "not holding" (the state is never stored). Every test asserts what
is written to the boiler: heating on or off, and the water.
"""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlInputs,
    ControlMode,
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
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState

CUT = CutoffConfig(on=True, threshold=20.0, band=1.0)
CONFIG = LoopConfig(
    control=ControlConfig(
        curve=HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0),
        ramp_k_per_min=None,
        outdoor_cutoff=CUT,
    ),
    setpoint_guard=GuardConfig(write_type=WriteType.EXPIRING),
)


def inputs(t: float, outdoor: float | None, **kw) -> ControlInputs:
    """A step: one room calling, VT's central boiler on, the outdoor sensor reading ``outdoor``."""
    kw.setdefault("enabled", True)
    kw.setdefault("zones", (ZoneState("z", 20.0, 21.0, True, reported_at=t, valve_open=0.6),))
    kw.setdefault("flame", False)
    kw.setdefault("vt_heat", True)
    return ControlInputs(now=t, dhw=False, outdoor_sensor=outdoor, **kw)


def steps(
    state: LoopState, start: float, end: float, outdoor: float | None, **kw
) -> tuple[LoopState, list[LoopOutput]]:
    """Steps every 10 s from ``start`` to ``end`` (included)."""
    outs: list[LoopOutput] = []
    t = start
    while t <= end:
        state, out = loop_step(state, inputs(t, outdoor, **kw), None, CONFIG)
        outs.append(out)
        t += 10.0
    return state, outs


def held_off(out: LoopOutput) -> bool:
    """Heating commanded off, for the cut-off's reason."""
    command = out.decision.command
    return (
        command is not None
        and command.ch_enable is False
        and Reason.OUTDOOR_CUTOFF in out.decision.reasons
    )


def heats(out: LoopOutput) -> bool:
    command = out.decision.command
    return command is not None and command.ch_enable is True


def holding_at_25() -> tuple[LoopState, float]:
    """A session that holds: 25 °C outdoors, VT calling; the time of its last step."""
    state, outs = steps(LoopState(), 0.0, 60.0, 25.0)
    assert held_off(outs[-1])
    assert state.control.cutoff.holding is True
    return state, 60.0


def test_a_new_session_keeps_the_cutoffs_state_and_holds_inside_the_band() -> None:
    """After holding at 25 °C, control switched off and on with 19.5 °C outdoors (threshold 20,
    band 1: inside the band) still holds: no heating is commanded, nothing heats."""
    state, now = holding_at_25()
    fresh = new_session(state, now + 10.0)
    assert fresh.control.cutoff == state.control.cutoff
    assert fresh.control.cutoff.holding is True
    fresh, outs = steps(fresh, now + 20.0, now + 120.0, 19.5)
    assert all(not heats(out) for out in outs)
    assert held_off(outs[-1])
    assert fresh.control.cutoff.holding is True
    assert fresh.control.cutoff.status == "holding"


def test_the_kept_state_ends_at_the_return_point_as_usual() -> None:
    """The kept hold is not for ever: at threshold - band (19 °C) it ends, and VT's call heats."""
    state, now = holding_at_25()
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 120.0, 19.0)
    assert heats(outs[-1])
    assert fresh.control.cutoff.holding is False


def test_a_new_session_while_not_holding_inside_the_band_still_heats() -> None:
    """Negative: a state that did not hold is kept as not holding — the band alone never starts
    a hold, so VT's call heats."""
    state, outs = steps(LoopState(), 0.0, 60.0, 19.5)
    assert heats(outs[-1])
    assert state.control.cutoff.holding is False
    fresh = new_session(state, 70.0)
    fresh, outs = steps(fresh, 80.0, 180.0, 19.5)
    assert heats(outs[-1])
    assert fresh.control.cutoff.holding is False


def test_a_restart_or_a_reload_starts_not_holding() -> None:
    """Nothing is stored: a restart (a fresh state, but the outdoor state's memory) inside the
    band does not hold, and VT's call heats — the other side of the kept state."""
    state, now = holding_at_25()
    restarted = LoopState(control=ControlState(outdoor=state.control.outdoor))
    assert restarted.control.cutoff.holding is not True
    restarted, outs = steps(restarted, now + 100.0, now + 200.0, 19.5)
    assert heats(outs[-1])
    assert restarted.control.cutoff.holding is False


def test_a_new_session_keeps_the_hold_through_the_outdoor_readings_lost_under_the_hour() -> None:
    """A dropout under the hour changes nothing, and a new session in it does not either: the
    sensor lost, the hold stays; nothing is written to heat."""
    state, now = holding_at_25()
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 320.0, None, outdoor_day_mean=25.0)
    assert all(not heats(out) for out in outs)
    assert fresh.control.cutoff.holding is True


def test_a_new_session_keeps_the_cutoff_while_control_is_off() -> None:
    """Switched off (control not enabled) the state is still worked out and still kept: the
    session started with control off writes nothing, and on again it holds."""
    state, now = holding_at_25()
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 60.0, 19.5, enabled=False)
    assert all(out.ch_enable is None and out.setpoint is None for out in outs)
    assert fresh.control.mode is ControlMode.DISABLED
    assert fresh.control.cutoff.holding is True
    fresh, outs = steps(fresh, now + 70.0, now + 130.0, 19.5)
    assert held_off(outs[-1])


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_a_new_session_met_by_a_reading_that_is_no_number_does_not_crash_or_write_it(
    bad: float,
) -> None:
    """Negative: a kept hold met by an outdoor value that is no finite number (the readings are
    checked before control; should one get through): no effective value, so the hold is let go at
    once (rule 6, ``no_live_reading``) and heating follows VT's call. The value is never
    compared nor written, nothing is handed back, nothing crashes."""
    state, now = holding_at_25()
    fresh = new_session(state, now + 10.0)
    fresh, outs = steps(fresh, now + 20.0, now + 40.0, bad)
    assert len(outs) == 3
    assert all(heats(out) for out in outs)
    assert all(not out.hand_back for out in outs)
    assert all(math.isfinite(out.setpoint.value) for out in outs if out.setpoint is not None)
    assert fresh.control.cutoff.holding is False
    assert fresh.control.cutoff.status == "no_live_reading"
