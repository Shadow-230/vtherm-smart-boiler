"""W55, "The fall's own rate" through the write guards (``core.loop.loop_step``): a fall at 10 K a
minute is some 1.7 K a step of 10 s, down from 40 °C to the floor's 30 °C in a minute. A boiler
that shows each value late — up to 120 s, as an integration that polls does — is no other
controller: no rewrite, no block, no hand-back, no event. The values written are the fall's own,
in steps no larger than its rate, and end on the target.

Written from the plan ("A fall at 10 K a minute"), with the house of the other tests of water of
their own: radiators on the main curve, a floor of 30 °C whose highest water, 40 °C, caps the
boiler; frost, so the radiators ask more than that.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.guards import (
    GuardConfig,
    WriteKind,
    WriteType,
)
from custom_components.vtherm_smart_boiler.core.loop import LoopConfig, LoopState, loop_step

from .test_controller_own_water import FLOOR_WATER, MIN, config, step, straight_floor

HOLD_END_S = 19 * MIN  # the radiators call in minute 0 to 4; 15 minutes of hold after the last
END_S = 40 * MIN
FLOOR_HIGHEST = 40.0


def house(fall: float | None, write_type: WriteType) -> LoopConfig:
    control = replace(config(straight_floor()), ramp_k_per_min=1.0, fall_k_per_min=fall)
    return LoopConfig(control=control, setpoint_guard=GuardConfig(write_type=write_type))


def drive(loop: LoopConfig, lag_s: float, seconds: float = END_S):
    """Steps every 10 s in frost; the boiler shows each value written ``lag_s`` seconds late (0.0
    before the first). Every output, the values written with their times, and the last state."""
    state = LoopState()
    outs, written = [], []
    shown_before = 0.0
    t = 0.0
    while t <= seconds:
        due = [value for when, value in written if when <= t - lag_s]
        shown = due[-1] if due else shown_before
        calls = {"living", "bath"} if t < 5 * MIN else {"bath"}
        state, out = loop_step(state, step(t, calls=calls, outdoor_sensor=-15.0), shown, loop)
        outs.append((t, out))
        if out.setpoint is not None:
            written.append((t, out.setpoint.value))
        t += 10.0
    return state, outs, written


@pytest.mark.parametrize("write_type", [WriteType.EXPIRING, WriteType.HELD])
@pytest.mark.parametrize("lag_s", [0.0, 30.0, 60.0, 120.0])
@pytest.mark.parametrize("fall", [10.0, 4.0])
def test_a_fall_read_back_up_to_120_s_late_is_no_other_controller(
    fall: float | None, lag_s: float, write_type: WriteType
) -> None:
    state, outs, written = drive(house(fall, write_type), lag_s)
    for t, out in outs:
        assert out.events == (), t
        assert out.blocked is False, t
        assert out.hand_back is False, t
        assert out.setpoint is None or out.setpoint.kind is not WriteKind.REWRITE, t
    assert state.setpoint.blocked is None
    assert state.setpoint.rewritten_at is None
    values = [value for _t, value in written]
    assert values[0] == FLOOR_HIGHEST  # frost: the radiators' water, cut to the floor's highest
    assert values[-1] == pytest.approx(FLOOR_WATER)  # the fall ended on the floor's water


@pytest.mark.parametrize("lag_s", [0.0, 120.0])
def test_a_fall_at_10_k_a_minute_is_written_in_steps_of_the_rate_and_down_only(
    lag_s: float,
) -> None:
    """From the step the hold ends the values only fall, none by more than 10 K a minute's share of
    its step (10 s), and the last is the target."""
    _state, _outs, written = drive(house(10.0, WriteType.EXPIRING), lag_s)
    after = [(t, value) for t, value in written if t >= HOLD_END_S]
    assert after, "the fall is written"
    values = [value for _t, value in after]
    assert values == sorted(values, reverse=True)
    previous = FLOOR_HIGHEST
    for _t, value in after:
        assert previous - value <= 10.0 / 6.0 + 0.5 + 1e-9  # one 10 s step, the deadband apart
        previous = value
    assert values[-1] == pytest.approx(FLOOR_WATER)
    assert len(set(values)) <= 10  # a minute of falling, not twenty slow steps


def test_the_fall_at_10_k_a_minute_is_not_slower_than_the_ramp() -> None:
    """The ramp's own fall of the same 10 K takes ten minutes; the fall's rate takes about one."""
    _s, _o, quick = drive(house(10.0, WriteType.EXPIRING), 0.0)
    _s, _o, slow = drive(house(None, WriteType.EXPIRING), 0.0)

    def reached(written: list[tuple[float, float]]) -> float:
        return next(t for t, value in written if t >= HOLD_END_S and value <= FLOOR_WATER + 0.01)

    assert reached(quick) - HOLD_END_S <= 2 * MIN
    assert reached(slow) - HOLD_END_S >= 8 * MIN


def test_a_boiler_that_keeps_the_old_value_after_a_fall_is_still_another_controller() -> None:
    """Negative: a boiler that shows the value from before the fall for good — not late, never
    changing — is judged as it always was: the one rewrite, then the guard blocks and the setpoint
    is not written again. The fall's rate changes none of it."""
    loop = house(10.0, WriteType.EXPIRING)
    state = LoopState()
    events = []
    rewrites = 0
    for i in range(0, int(END_S // 10) + 1):
        t = i * 10.0
        calls = {"living", "bath"} if t < 5 * MIN else {"bath"}
        shown = FLOOR_HIGHEST if t >= 60.0 else 0.0  # the value the plugin wrote first, for ever
        state, out = loop_step(state, step(t, calls=calls, outdoor_sensor=-15.0), shown, loop)
        events += list(out.events)
        rewrites += out.setpoint is not None and out.setpoint.kind is WriteKind.REWRITE
    assert events  # something was told: it is not hidden by the fall
    assert rewrites <= 1
    assert state.setpoint.blocked is not None
