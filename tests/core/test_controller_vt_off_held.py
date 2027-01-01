"""W46: the reason shown while VT's "off" is held
(``docs/en/development/plans/plan-w46-vt-off-hold-reason.md``, R1 to R4, "Tests").

Written from the plan, not from the code. While the plugin keeps heating for the hold of VT's
"off" (I12.23, I26) the heating reason is ``vt_off_held``, no longer ``demand``; the hold through
VT's activation delay keeps ``activation_delay_held`` (I23); nothing else changes — what is
written to the boiler is the same as without W46. Every test asserts at control's level: the mode,
the command written (heating on or off, the setpoint) and the reasons.

Kept in a file of its own, beside ``test_controller.py``, so that a missing name fails only these
tests: the reasons are compared as their values (``"vt_off_held"``), and the new names
(``Reason.VT_OFF_HELD``, ``VtFollowed.off_held``, ``ControlState.vt_off_held``) are read inside the
tests that name them.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    VT_OFF_HOLD_S,
    BoilerCommand,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    Reason,
    VtFollowed,
    decide,
    follow_vt,
)
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.demand import zone_wants_heat
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.zone_watch import RECOGNITION_S

HELD = "vt_off_held"
DEMAND = "demand"
NO_DEMAND = "no_demand"
DELAY_HELD = "activation_delay_held"
DELAY = 120.0  # VT's activation delay as configured in these tests
CURVE = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0)
CONFIG = ControlConfig(curve=CURVE, ramp_k_per_min=None)
ON_OFF = ControlConfig(
    curve=CURVE, ramp_k_per_min=None, on_off=True, stale_hand_back_s=None, comfort_correction=False
)
KEPT = BoilerCommand(True, 45.0)
KEPT_RELAY = BoilerCommand(True, None)
PATHS = [(CONFIG, KEPT), (ON_OFF, KEPT_RELAY)]
PATH_IDS = ["water", "relay"]


def zone(t: float, **kw: Any) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    kw.setdefault("valve_open", 0.6)
    return ZoneState("z", reported_at=t, **kw)


def started(zone_id: str, t: float, **kw: Any) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    kw.setdefault("valve_open", 0.6)
    return ZoneState(zone_id, reported_at=t, **kw)


def placeholder(zone_id: str, t: float) -> ZoneState:
    return ZoneState(zone_id, heating_enabled=False, started=False, reported_at=t)


def away(zone_id: str) -> ZoneState:
    return ZoneState(zone_id)


def stopped_zone(t: float) -> ZoneState:
    """A zone VT holds off by its central mode ("Stopped")."""
    return zone(t, heating_enabled=False, central_off=True)


def not_asking(t: float) -> ZoneState:
    return zone(t, valve_open=0.0)


def inputs(t: float, **kw: Any) -> ControlInputs:
    kw.setdefault("enabled", True)
    kw.setdefault("flame", False)
    kw.setdefault("dhw", False)
    kw.setdefault("outdoor_sensor", 5.0)
    kw.setdefault("zones", (zone(t),))
    kw.setdefault("starts", ())
    kw.setdefault("vt_heat", any(z.is_known(t, None) and zone_wants_heat(z) for z in kw["zones"]))
    return ControlInputs(now=t, **kw)


def lit(t: float, **kw: Any) -> ControlInputs:
    """A step's inputs with the flame burning, unless given: the holds apply only while heat
    flows (I26.1)."""
    kw.setdefault("flame", True)
    return inputs(t, **kw)


def waiting(t: float, at: float | None, **kw: Any) -> ControlInputs:
    kw.setdefault("vt_delay_s", DELAY)
    return lit(t, vt_heat=False, vt_delay=True, vt_delay_at=at, **kw)


def gap(t: float, wait_from: float, on_at: float, **kw: Any) -> ControlInputs:
    """VT's "on" until 20 s, its "off" until ``wait_from``, its wait from then, "on" from
    ``on_at``."""
    if t < 20.0 or t >= on_at:
        return lit(t, vt_heat=True)
    if t < wait_from:
        return lit(t, vt_heat=False)
    return waiting(t, wait_from, **kw)


def run(
    steps: Iterable[ControlInputs],
    config: ControlConfig = CONFIG,
    state: ControlState | None = None,
) -> tuple[ControlState, list[ControlDecision]]:
    state = state or ControlState()
    steps = list(steps)
    if not state.outdoor_seen and steps and steps[0].outdoor_sensor is not None:
        state = replace(state, outdoor_seen=((steps[0].now - 3600.0, steps[0].outdoor_sensor),))
    decisions = []
    for step in steps:
        state, decision = decide(state, step, config)
        decisions.append(decision)
    return state, decisions


def stepped(start: float, stop: float, step: float = 10.0) -> list[float]:
    return [start + i * step for i in range(round((stop - start) / step))]


def said(decision: ControlDecision) -> list[str]:
    return [reason.value for reason in decision.reasons]


def writes_on(decision: ControlDecision) -> bool:
    return decision.command is not None and decision.command.ch_enable is True


def writes_no_on(decision: ControlDecision) -> bool:
    return decision.command is None or decision.command.ch_enable is False


# --- the reason exists, and the state says when it holds --------------------------------------


def test_the_reason_is_vt_off_held() -> None:
    assert Reason("vt_off_held") is Reason.VT_OFF_HELD
    assert Reason.VT_OFF_HELD.value == "vt_off_held"
    assert Reason.VT_OFF_HELD is not Reason.ACTIVATION_DELAY_HELD


def _heating_state(off_since: float | None = None, **kw: Any) -> ControlState:
    return replace(
        ControlState(),
        mode=ControlMode.HEATING,
        vt_heat_applied=True,
        vt_off_since=off_since,
        **kw,
    )


def test_follow_vt_says_the_hold_of_off_apart_from_the_hold_through_vts_delay() -> None:
    """``VtFollowed.off_held`` is true only in the hold of "off"; the hold through VT's delay
    keeps ``through_delay``; the two never stand together."""
    hold = follow_vt(_heating_state(20.0), lit(30.0, vt_heat=False))
    assert (hold.heat, hold.off_held, hold.through_delay) == (True, True, False)
    first = follow_vt(_heating_state(None), lit(30.0, vt_heat=False))
    assert (first.heat, first.off_held) == (True, True)
    delay = follow_vt(_heating_state(20.0), waiting(30.0, 25.0))
    assert (delay.heat, delay.off_held, delay.through_delay) == (True, False, True)


@pytest.mark.parametrize(
    ("state", "step", "stopped"),
    [
        (_heating_state(20.0), lit(30.0, vt_heat=True), False),  # VT calls
        (_heating_state(20.0), lit(30.0, vt_heat=None), False),  # VT's helper not known
        (_heating_state(20.0), lit(20.0 + VT_OFF_HOLD_S, vt_heat=False), False),  # past the hold
        (_heating_state(20.0), lit(20.0 + VT_OFF_HOLD_S - 1.0, vt_heat=False), True),  # Stopped
        (_heating_state(20.0), lit(30.0, vt_heat=False, flame=False), False),  # flame out
        (_heating_state(20.0), lit(30.0, vt_heat=False, dhw=True), False),  # hot water
        (replace(_heating_state(20.0), mode=ControlMode.IDLE), lit(30.0, vt_heat=False), False),
        (replace(_heating_state(20.0), vt_heat_applied=False), lit(30.0, vt_heat=False), False),
        (_heating_state(20.0), lit(30.0, vt_heat=False, vt_off_hold_s=0.0), False),  # hold of 0
    ],
    ids=[
        "vt_calls",
        "vt_unknown",
        "past_the_hold",
        "stopped",
        "flame_out",
        "hot_water",
        "last_step_idle",
        "last_step_applied_off",
        "hold_of_0",
    ],
)
def test_follow_vt_says_no_hold_of_off_where_none_holds(
    state: ControlState, step: ControlInputs, stopped: bool
) -> None:
    followed = follow_vt(state, step, stopped)
    assert isinstance(followed, VtFollowed)
    assert followed.off_held is False


def test_the_state_says_a_hold_of_off_is_in_force_only_during_it() -> None:
    state = ControlState()
    seen: list[bool] = []
    for t, heat in [(0.0, True), (10.0, False), (60.0, False), (129.0, False), (130.0, False)]:
        state, _ = decide(state, lit(t, vt_heat=heat), CONFIG)
        seen.append(state.vt_off_held)
        assert state.vt_delay_held is False
    assert seen == [False, True, True, True, False]  # the hold of 120 s from 10 s ends at 130 s
    state, _ = decide(ControlState(), lit(0.0, vt_heat=True), CONFIG)
    state, _ = decide(state, lit(10.0, vt_heat=False), CONFIG)
    state, _ = decide(state, waiting(20.0, 15.0), CONFIG)
    assert state.vt_delay_held is True
    assert state.vt_off_held is False  # the hold through VT's delay, not the hold of "off"


# --- positive: the hold's steps say vt_off_held, the command is as without W46 -----------------

ROOMS: dict[str, Callable[[float], tuple[ZoneState, ...]]] = {
    "rooms_calling": lambda t: (zone(t),),
    "no_room_calling": lambda t: (not_asking(t),),
}


@pytest.mark.parametrize("config", [CONFIG, ON_OFF], ids=PATH_IDS)
@pytest.mark.parametrize("rooms", list(ROOMS))
def test_every_step_of_the_hold_of_vts_off_says_vt_off_held(
    config: ControlConfig, rooms: str
) -> None:
    """R1: VT's "off" from 20 s, the burner burning, the hold of 120 s: heating stays on with the
    command it had — the same setpoint — and says ``vt_off_held``, not ``demand``; after the
    hold, off with ``no_demand``."""
    times = stepped(0.0, 170.0)
    steps = [lit(t, vt_heat=t < 20.0, zones=ROOMS[rooms](t)) for t in times]
    _state, decisions = run(steps, config)
    first = decisions[0].command
    assert first is not None
    assert first.ch_enable
    for t, d in zip(times, decisions, strict=True):
        if t < 20.0:
            assert DEMAND in said(d), t
            assert HELD not in said(d), t
        elif t < 20.0 + VT_OFF_HOLD_S:
            assert d.mode is ControlMode.HEATING, t
            assert HELD in said(d), t
            assert DEMAND not in said(d), t
            assert DELAY_HELD not in said(d), t
            assert d.command == first, t
        else:
            assert d.mode is ControlMode.IDLE, t
            assert NO_DEMAND in said(d), t
            assert HELD not in said(d), t
            assert d.command is not None, t
            assert d.command.ch_enable is False, t


def test_the_hold_of_vts_off_is_said_beside_the_outdoor_reason() -> None:
    _state, decisions = run([lit(0.0, vt_heat=True), lit(10.0, vt_heat=False)])
    assert said(decisions[1]) == ["outdoor_sensor", "vt_off_held"]


@pytest.mark.parametrize("config", [CONFIG, ON_OFF], ids=PATH_IDS)
def test_vts_on_within_the_hold_says_demand_at_once(config: ControlConfig) -> None:
    steps = [
        lit(0.0, vt_heat=True),
        lit(10.0, vt_heat=False),
        lit(20.0, vt_heat=False),
        lit(30.0, vt_heat=True),
    ]
    state, decisions = run(steps, config)
    assert HELD in said(decisions[1])
    assert HELD in said(decisions[2])
    assert DEMAND in said(decisions[3])
    assert HELD not in said(decisions[3])
    assert writes_on(decisions[3])
    assert state.vt_off_held is False


@pytest.mark.parametrize("wait_from", [30.0, 100.0, 139.0, 140.0])
@pytest.mark.parametrize("config", [CONFIG, ON_OFF], ids=PATH_IDS)
def test_vts_off_then_its_wait_say_one_reason_each_never_both(
    config: ControlConfig, wait_from: float
) -> None:
    """I23 chain: VT's "off" from 20 s, its wait from ``wait_from``, its "on" 120 s later:
    ``vt_off_held`` before the wait is seen, ``activation_delay_held`` through it, ``demand`` at
    VT's "on" — heating on all along, with the command unchanged."""
    on_at = wait_from + DELAY
    times = sorted({*stepped(0.0, on_at + 30.0), wait_from, on_at})
    _state, decisions = run([gap(t, wait_from, on_at) for t in times], config)
    first = decisions[0].command
    for t, d in zip(times, decisions, strict=True):
        assert writes_on(d), t
        assert d.command == first, t
        assert not (HELD in said(d) and DELAY_HELD in said(d)), t
        assert not (HELD in said(d) and DEMAND in said(d)), t
        if 20.0 <= t < wait_from:
            assert HELD in said(d), t
            assert DELAY_HELD not in said(d), t
        elif wait_from <= t < on_at:
            assert DELAY_HELD in said(d), t
            assert HELD not in said(d), t
        else:
            assert DEMAND in said(d), t
            assert HELD not in said(d), t
            assert DELAY_HELD not in said(d), t


def test_the_hold_of_off_comes_back_once_the_delays_hold_is_over() -> None:
    """VT's delay of 60 s (the hold through it lasts 90 s from 30 s) ends before the hold of
    "off" from 20 s (until 140 s): ``vt_off_held`` again from 120 s, heating on until 140 s."""
    times = stepped(0.0, 170.0)
    steps = [gap(t, 30.0, math.inf, vt_delay_s=60.0) for t in times]
    _state, decisions = run(steps)
    for t, d in zip(times, decisions, strict=True):
        if 20.0 <= t < 30.0 or 120.0 <= t < 140.0:
            assert said(d) == ["outdoor_sensor", "vt_off_held"], t
            assert writes_on(d), t
        elif 30.0 <= t < 120.0:
            assert DELAY_HELD in said(d), t
            assert HELD not in said(d), t
        elif t >= 140.0:
            assert HELD not in said(d), t
            assert DELAY_HELD not in said(d), t
            assert d.mode is ControlMode.IDLE, t
            assert writes_no_on(d), t


def _after_start(t: float, kept: BoilerCommand, **kw: Any) -> ControlInputs:
    """A start: the command V3 stored given again, every zone reported from 40 s, VT's helper off
    all along."""
    zones = (placeholder("a", t),) if t < 40.0 else (started("a", t),)
    return lit(t, vt_heat=False, zones=zones, restored_command=kept, **kw)


@pytest.mark.parametrize(("config", "kept"), PATHS, ids=PATH_IDS)
def test_the_kept_heat_then_vts_off_says_vt_off_held_from_the_periods_end(
    config: ControlConfig, kept: BoilerCommand
) -> None:
    """I23: the recognition period keeps the heating command; at its end (40 s) it counts as
    heated, and VT's "off" is held 120 s from then: ``vt_off_held`` from the period's end."""
    times = stepped(0.0, 200.0)
    _state, decisions = run([_after_start(t, kept) for t in times], config)
    for t, d in zip(times, decisions, strict=True):
        if t < 40.0:
            assert said(d) == ["zones_recognition"], t
        elif t < 40.0 + VT_OFF_HOLD_S:
            assert HELD in said(d), t
            assert DEMAND not in said(d), t
            assert writes_on(d), t
        else:
            assert NO_DEMAND in said(d), t
            assert HELD not in said(d), t
            assert d.mode is ControlMode.IDLE, t


def test_fallback_says_the_outdoor_temperature_is_unknown_and_vt_off_held() -> None:
    """No outdoor temperature (past the hour): FALLBACK, the design setpoint; VT's "off" held says
    ``vt_off_held`` beside ``outdoor_unknown``; the command is the fallback's."""
    lost = 3660.0
    config = replace(CONFIG, decision_interval_s=60.0)
    steps = [
        lit(0.0, vt_heat=True),
        lit(lost, outdoor_sensor=None, vt_heat=True),
        lit(lost + 10.0, outdoor_sensor=None, vt_heat=False),
        lit(lost + 20.0, outdoor_sensor=None, vt_heat=False),
    ]
    _state, decisions = run(steps, config)
    assert decisions[1].mode is ControlMode.FALLBACK
    assert DEMAND in said(decisions[1])
    for held in decisions[2:]:
        assert held.mode is ControlMode.FALLBACK
        assert "outdoor_unknown" in said(held)
        assert HELD in said(held)
        assert DEMAND not in said(held)
        assert held.command == decisions[1].command
        assert held.command == BoilerCommand(True, pytest.approx(CURVE.design_flow))


# --- a circuit run by other automation asking (W46-D3) -----------------------------------------

MIXER = OtherAutomation("floor", requests=True, needed=40.0)
MIXED = replace(CONFIG, other_automation=(MIXER,))
MIXED_RELAY = replace(MIXED, on_off=True)


@pytest.mark.parametrize("config", [MIXED, MIXED_RELAY], ids=PATH_IDS)
def test_a_circuit_asking_during_the_hold_says_the_hold_then_circuit_asks(
    config: ControlConfig,
) -> None:
    """W46-D3: while VT's "off" is held the hold's reason stands, as ``activation_delay_held``
    does; past the hold the circuit asking keeps heating on, with ``circuit_asks``."""
    times = stepped(0.0, 170.0)
    steps = [
        lit(
            t,
            vt_heat=t < 20.0,
            outdoor_sensor=15.0,
            zones=(not_asking(t),),
            circuit_requests={"floor": True},
        )
        for t in times
    ]
    _state, decisions = run(steps, config)
    for t, d in zip(times, decisions, strict=True):
        assert writes_on(d), t  # on throughout: the hold, then the circuit
        if 20.0 <= t < 20.0 + VT_OFF_HOLD_S:
            assert HELD in said(d), t
            assert "circuit_asks" not in said(d), t
        elif t >= 20.0 + VT_OFF_HOLD_S:
            assert "circuit_asks" in said(d), t
            assert HELD not in said(d), t


# --- negative: VT's helper ----------------------------------------------------------------------


def test_vts_helper_unknown_during_a_hold_ends_it_without_the_hold_reason() -> None:
    """Decision 3 acts at once: ``vt_decision_unknown``, no ``vt_off_held``, no heating "on"."""
    _state, decisions = run(
        [lit(0.0, vt_heat=True), lit(10.0, vt_heat=False), lit(15.0, vt_heat=None)]
    )
    assert HELD in said(decisions[1])
    last = decisions[2]
    assert "vt_decision_unknown" in said(last)
    assert HELD not in said(last)
    assert last.mode is not ControlMode.HEATING
    assert writes_no_on(last)


def test_vts_helper_unknown_from_the_start_says_the_unknown_not_the_hold() -> None:
    _state, [first] = run([lit(0.0, vt_heat=None)])
    assert "vt_decision_unknown" in said(first)
    assert HELD not in said(first)
    assert writes_no_on(first)


@pytest.mark.parametrize("config", [CONFIG, ON_OFF], ids=PATH_IDS)
def test_vts_helper_on_never_says_vt_off_held(config: ControlConfig) -> None:
    _state, decisions = run([lit(t, vt_heat=True) for t in stepped(0.0, 400.0)], config)
    assert all(DEMAND in said(d) and HELD not in said(d) for d in decisions)


# --- negative: the flame and hot water ---------------------------------------------------------


def test_the_flame_out_at_vts_off_holds_nothing_and_says_no_demand() -> None:
    _state, decisions = run([lit(0.0, vt_heat=True), lit(10.0, vt_heat=False, flame=False)])
    first = decisions[0].command
    assert first is not None
    last = decisions[1]
    assert last.mode is ControlMode.IDLE
    assert NO_DEMAND in said(last)
    assert HELD not in said(last)
    assert last.command == BoilerCommand(False, first.setpoint)


def test_the_flame_going_out_during_the_hold_ends_it_and_it_does_not_start_again() -> None:
    steps = [lit(t, vt_heat=t < 20.0) for t in stepped(0.0, 60.0)]
    steps += [
        lit(60.0, vt_heat=False, flame=False),
        lit(70.0, vt_heat=False),  # burning again
        lit(80.0, vt_heat=False),
    ]
    _state, decisions = run(steps)
    assert all(HELD in said(d) for d in decisions[2:6])
    for out in decisions[6:]:
        assert out.mode is ControlMode.IDLE
        assert NO_DEMAND in said(out)
        assert HELD not in said(out)
        assert writes_no_on(out)


def test_the_flame_not_known_holds_by_time_and_says_vt_off_held() -> None:
    times = stepped(0.0, 160.0)
    steps = [lit(t, vt_heat=t < 20.0, flame=True if t < 20.0 else None) for t in times]
    _state, decisions = run(steps)
    for t, d in zip(times, decisions, strict=True):
        if 20.0 <= t < 20.0 + VT_OFF_HOLD_S:
            assert HELD in said(d), t
            assert writes_on(d), t
        elif t >= 20.0 + VT_OFF_HOLD_S:
            assert NO_DEMAND in said(d), t
            assert HELD not in said(d), t
            assert writes_no_on(d), t


@pytest.mark.parametrize(
    ("flame", "dhw"),
    [(False, False), (False, None), (True, True), (None, True), (False, True)],
    ids=["flame_off", "flame_off_dhw_unknown", "hot_water", "flame_unknown_hot_water", "both"],
)
def test_nothing_is_held_where_heat_does_not_flow(flame: bool | None, dhw: bool | None) -> None:
    _state, decisions = run(
        [lit(0.0, vt_heat=True), lit(10.0, vt_heat=False, flame=flame, dhw=dhw)]
    )
    last = decisions[-1]
    assert last.mode is ControlMode.IDLE
    assert NO_DEMAND in said(last)
    assert HELD not in said(last)
    assert writes_no_on(last)


def test_hot_water_starting_during_the_hold_ends_it() -> None:
    steps = [lit(t, vt_heat=t < 20.0) for t in stepped(0.0, 50.0)]
    steps += [lit(50.0, vt_heat=False, dhw=True), lit(60.0, vt_heat=False)]
    _state, decisions = run(steps)
    assert HELD in said(decisions[4])
    for out in decisions[5:]:
        assert out.mode is ControlMode.IDLE
        assert HELD not in said(out)
        assert writes_no_on(out)


def test_hot_water_not_known_counts_as_none_and_the_hold_says_vt_off_held() -> None:
    steps = [lit(t, vt_heat=t < 20.0, dhw=None) for t in stepped(0.0, 100.0)]
    _state, decisions = run(steps)
    assert all(HELD in said(d) and writes_on(d) for d in decisions[2:])


# --- negative: the clock and the hold in force --------------------------------------------------


def test_a_clock_set_back_counts_the_hold_from_that_step_and_says_vt_off_held() -> None:
    steps = [
        lit(100.0, vt_heat=True),
        lit(110.0, vt_heat=False),
        lit(50.0, vt_heat=False),  # the wall clock set back
        lit(160.0, vt_heat=False),  # 110 s from the step at 50 s: held
        lit(170.0, vt_heat=False),  # 120 s: over
    ]
    _state, decisions = run(steps)
    assert HELD in said(decisions[2])
    assert writes_on(decisions[2])
    assert HELD in said(decisions[3])
    assert writes_on(decisions[3])
    assert HELD not in said(decisions[4])
    assert NO_DEMAND in said(decisions[4])
    assert writes_no_on(decisions[4])


@pytest.mark.parametrize(
    ("hold_s", "off_at"),
    [
        (60.0, 80.0),  # the step exactly at its end is not held
        (30.0, 50.0),
        (180.0, 200.0),
        (0.0, 20.0),  # no hold
        (-60.0, 20.0),  # below nothing: none
        (1000.0, 200.0),  # above the longest: 180 s
        (math.nan, 140.0),  # no finite number: the default
        (math.inf, 140.0),
        (-math.inf, 140.0),
        (True, 140.0),  # a truth value is no number
        ("90", 140.0),  # a string: the default
        (None, 140.0),
    ],
    ids=[
        "60",
        "30",
        "180",
        "0",
        "negative",
        "1000",
        "nan",
        "inf",
        "minus_inf",
        "bool",
        "string",
        "none",
    ],
)
def test_the_hold_in_force_decides_how_long_vt_off_held_is_said(hold_s: Any, off_at: float) -> None:
    """Held to the step before ``off_at`` (one second before it too), none at ``off_at``: no
    hold gives ``no_demand`` and heating off at once."""
    times = sorted({*stepped(0.0, off_at + 40.0), off_at - 1.0, off_at})
    steps = [lit(t, vt_heat=t < 20.0, vt_off_hold_s=hold_s) for t in times]
    _state, decisions = run(steps)
    for t, d in zip(times, decisions, strict=True):
        if t < 20.0:
            continue
        if t < off_at:
            assert HELD in said(d), t
            assert writes_on(d), t
        else:
            assert HELD not in said(d), t
            assert NO_DEMAND in said(d), t
            assert writes_no_on(d), t


# --- negative: what ends a hold ------------------------------------------------------------------


def _held_since_20(t: float, **kw: Any) -> list[ControlInputs]:
    steps = [lit(s, vt_heat=s < 20.0) for s in stepped(0.0, t)]
    return [*steps, lit(t, **{"vt_heat": False, **kw})]


@pytest.mark.parametrize(
    ("change", "mode"),
    [
        ({"boiler_fault": True}, ControlMode.BOILER_FAULT),
        ({"enabled": False}, ControlMode.DISABLED),
        ({"boiler_link": False}, ControlMode.WAITING_DATA),
        ({"hand_back_alarms": ("pressure_low",)}, ControlMode.HANDED_BACK),
        ({"zones": (stopped_zone(110.0),)}, ControlMode.IDLE),
    ],
    ids=["boiler_fault", "control_off", "link_stale", "hand_back_alarm", "stopped"],
)
@pytest.mark.parametrize("config", [CONFIG, ON_OFF], ids=PATH_IDS)
def test_what_ends_a_hold_says_its_own_reason_never_vt_off_held(
    config: ControlConfig, change: dict, mode: ControlMode
) -> None:
    """90 s into the hold: each acts at once, with no ``vt_off_held`` and no heating "on"."""
    _state, decisions = run(_held_since_20(110.0, **change), config)
    assert all(HELD in said(d) for d in decisions[2:-1])  # the hold, until then
    last = decisions[-1]
    assert HELD not in said(last)
    assert last.mode is mode
    assert writes_no_on(last)


@pytest.mark.parametrize("decides", [False, True], ids=["vt_asks_nobody", "vt_asks_a_decider"])
def test_the_outdoor_cutoff_holding_ends_the_hold_without_the_hold_reason(decides: bool) -> None:
    """W61 (R18): where VT asks a decider, a room that calls stands for VT's call, so the cut-off is
    what holds its heat back; a VT that asks nobody is off by itself, as before."""
    cut = replace(CONFIG, outdoor_cutoff=CutoffConfig(on=True, threshold=20.0, band=1.0))
    warm = {"outdoor_sensor": 25.0}
    state, _decisions = run(
        [lit(0.0, vt_heat=True, **warm), lit(10.0, vt_heat=True, **warm)], CONFIG
    )
    state, [held] = run([lit(20.0, vt_heat=False, **warm)], CONFIG, state)
    assert HELD in said(held)  # no cut-off yet: the hold, as ever
    state, [after] = run([lit(30.0, vt_heat=False, rooms_decide=decides, **warm)], cut, state)
    assert HELD not in said(after)
    assert (NO_DEMAND in said(after)) is not decides
    assert (Reason.OUTDOOR_CUTOFF in after.reasons) is decides
    assert after.mode is ControlMode.IDLE
    assert writes_no_on(after)
    assert state.vt_off_held is False


def test_the_recognition_period_says_its_own_reason_during_a_hold() -> None:
    """Every room goes unknown at once during a hold: the period keeps the command and decides
    nothing new — ``zones_recognition`` alone, never ``vt_off_held``."""
    lost = 20.0
    times = stepped(0.0, 200.0)
    steps = [
        lit(t, vt_heat=t < 10.0, zones=(started("a", t) if t < lost else away("a"),)) for t in times
    ]
    _state, decisions = run(steps)
    for t, d in zip(times, decisions, strict=True):
        if t >= lost:
            assert said(d) == ["zones_recognition"], t
            assert HELD not in said(d), t


def test_every_room_unknown_after_the_grace_says_zones_unknown_not_vt_off_held() -> None:
    """The rooms drop out at 10 s; the recognition period of 10 minutes keeps the command; VT's
    "off" began 30 s before it ends — inside its hold — and at the period's end decision 3 says
    ``zones_unknown``, heating off, no ``vt_off_held``."""
    end = 10.0 + RECOGNITION_S
    off_at = end - 30.0
    times = stepped(0.0, end + 20.0)
    steps = [
        lit(t, vt_heat=t < off_at, zones=(started("a", t) if t < 10.0 else away("a"),))
        for t in times
    ]
    _state, decisions = run(steps)
    at = dict(zip(times, decisions, strict=True))
    assert HELD not in said(at[end - 10.0])  # still the recognition period
    last = at[end]
    assert "zones_unknown" in said(last)
    assert HELD not in said(last)
    assert writes_no_on(last)


# --- negative: a restart ------------------------------------------------------------------------


def test_a_restart_during_a_hold_starts_with_no_hold_and_no_reason() -> None:
    """The hold is not stored: a new ``ControlState`` with VT's helper off and the burner burning
    holds nothing — ``no_demand``, heating off, as without W46."""
    _state, decisions = run([lit(t, vt_heat=t < 20.0) for t in stepped(0.0, 60.0)])
    assert HELD in said(decisions[-1])
    fresh, [first, second] = run([lit(60.0, vt_heat=False), lit(70.0, vt_heat=False)])
    for d in (first, second):
        assert d.mode is ControlMode.IDLE
        assert NO_DEMAND in said(d)
        assert HELD not in said(d)
        assert writes_no_on(d)
    assert fresh.vt_off_held is False
    # The same restart with VT's helper on: demand.
    _fresh, [on] = run([lit(60.0, vt_heat=True)])
    assert DEMAND in said(on)
    assert HELD not in said(on)
    assert writes_on(on)


# --- mixed-up input: the reasons never stand together ------------------------------------------


def _random_steps(rng: random.Random, count: int) -> list[ControlInputs]:
    t = 0.0
    helper: bool | None = True
    steps = []
    for _ in range(count):
        t += rng.choice([1.0, 5.0, 10.0, 10.0, 10.0, 30.0])
        if rng.random() < 0.15:
            helper = rng.choice([True, False, False, False, None])
        kw: dict[str, Any] = {
            "vt_heat": helper,
            "flame": rng.choice([True, True, True, False, None]),
            "dhw": rng.choice([False, False, False, True, None]),
            "vt_off_hold_s": rng.choice([120.0, 120.0, 60.0, 0.0, 180.0, math.nan]),
        }
        if helper is False and rng.random() < 0.3:
            kw |= {
                "vt_delay": True,
                "vt_delay_at": max(0.0, t - rng.choice([0.0, 5.0, 50.0])),
                "vt_delay_s": rng.choice([None, 0.0, 60.0, 120.0]),
            }
        if rng.random() < 0.04:
            kw["enabled"] = False
        if rng.random() < 0.04:
            kw["boiler_fault"] = True
        if rng.random() < 0.03:
            kw["boiler_link"] = False
        if rng.random() < 0.05:
            kw["zones"] = (stopped_zone(t),)
        steps.append(lit(t, **kw))
    return steps


@pytest.mark.parametrize("config", [CONFIG, ON_OFF], ids=PATH_IDS)
def test_the_two_holds_and_demand_never_stand_together(config: ControlConfig) -> None:
    """A sweep of 200 seeded runs of 60 steps each — VT's helper on, off, unknown; its wait; the
    flame and hot water on, off, unknown; any hold in force; control off, a fault, a stale link,
    "Stopped" — each decision held to the plan's rules: ``vt_off_held`` only with heating on, in
    HEATING or FALLBACK, VT's helper off, heat flowing, never with ``demand``,
    ``activation_delay_held`` or IDLE; ``demand`` only while VT's helper is on;
    ``activation_delay_held`` only while VT waits."""
    for seed in range(200):
        steps = _random_steps(random.Random(seed), 60)
        state = ControlState()
        for step in steps:
            state, d = decide(state, step, config)
            codes = said(d)
            where = f"seed {seed} at {step.now}: {codes} {d.mode}"
            if HELD in codes:
                assert d.mode in (ControlMode.HEATING, ControlMode.FALLBACK), where
                assert writes_on(d), where
                assert DEMAND not in codes, where
                assert DELAY_HELD not in codes, where
                assert step.vt_heat is False, where
                assert step.flame is not False, where
                assert step.dhw is not True, where
                assert state.vt_off_held is True, where
            if DEMAND in codes:
                assert step.vt_heat is True, where
            if DELAY_HELD in codes:
                assert step.vt_heat is False, where
                assert step.vt_delay, where
            if d.mode is ControlMode.IDLE:
                assert HELD not in codes, where
