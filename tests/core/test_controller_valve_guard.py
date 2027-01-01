"""W61: the guard of open valves at control's level (``core.controller.decide``) — the plan's
"Who wins", R3, R6, R7, R17, R18 and "Restart, unload, crash"
(``docs/en/development/plans/plan-w61-enough-flow.md``, the owner's yes of 2027-01-01).

Written from the plan and the second wave's contract, not from the code. Every test asserts what
is written to the boiler ("heats" is the path's "on", "off" its usual "off"), the mode, the
reasons and what is told (``held``, ``may_start``), on the water path and the relay path alike.
The rooms, the relays and the circuits are in ``test_controller_valve_guard_rooms.py``, no
safeguard resting on VT and the wrong input in ``test_controller_valve_guard_safe.py``.

Names beyond the plan's, for the main session to align: ``ControlState.guard`` and
``ControlDecision.guard`` are ``core.valve_guard.GuardState``; ``ControlState.heats_rooms``;
``ControlInputs.openings``, ``circuit_ways`` and ``vt_would_call``; ``HeldReason``.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    BoilerCommand,
    ControlMode,
    HeldReason,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus

from .valve_guard_support import (
    CUT,
    FLOOR_ROOMS,
    GUARD,
    PATHS,
    PLAIN_TANK,
    TANK,
    WAIT_S,
    WATER,
    WITH_KEPT,
    guard_room,
    heats,
    off,
    relay,
    run,
    seq,
    step,
    stopped_zone,
    valve,
    with_guard,
    zone,
)

ONE_MIN = {"valve_guard": replace(GUARD, wait_min=1)}
CUTOFF = {"outdoor_cutoff": CUT}
TANK_ASKS = {"tank": True}
VALVES_REASONS = (Reason.VALVES_TOO_CLOSED, Reason.VALVES_NOT_KNOWN, Reason.VALVES_OPENING)


def opening_relay_step(t: float = 0.0, **kw):
    """One room whose relay has only just come on: the sum is 0 now, 100 once it has opened."""
    return step(t, openings=(guard_room("z", relay("z-r", True, t)),), **kw)


def held_through(percent: float, end: int, *, delay: bool, decide: bool = False):
    """A burn at 60 %, then VT's "off" from t = 10 with the flame burning, the valve at
    ``percent``; with ``delay`` VT says it waits its activation delay (I23), else it is the hold
    of VT's "off" (I26). ``decide``: VT asks the plugin (the rooms decide), so a room that calls
    stands for VT's call while its helper is off (R18)."""
    wait = {"vt_delay": True, "vt_delay_at": 10.0, "vt_delay_s": 300.0} if delay else {}
    steps = [step(0.0, 60.0, flame=True)]
    steps += [
        step(float(t), percent, vt_heat=False, flame=True, rooms_decide=decide, **wait)
        for t in range(10, end + 1, 10)
    ]
    return steps


# --- "Who wins": every row against its neighbours, on both paths -------------------------------
# (id, the steps, what to change in the config, heats: True / False / None for no command, the
# mode or None, reasons in the last decision, reasons not in it). The first row that applies
# decides: the reason shown is the upper row's.

ROWS = [
    # 1 — control off, handed back, latched, blocked: SB writes nothing, no guard acts
    ("1 control off", [step(0.0, 30.0, enabled=False)], {}, None, ControlMode.DISABLED, (), ()),
    (
        "1 a latch",
        [step(0.0, 30.0, hand_back_alarms=("pressure_low",))],
        {},
        None,
        ControlMode.HANDED_BACK,
        (),
        (),
    ),
    (
        "1 a blocker",
        [step(0.0, 30.0, blockers=("no_hand_back",))],
        {},
        None,
        ControlMode.NOT_ALLOWED,
        (),
        (),
    ),
    # 3 — a fault: off, beats the guard and a passing circuit
    (
        "3 a fault beside a guard that would start",
        [step(0.0, 60.0, boiler_fault=True)],
        {},
        False,
        ControlMode.BOILER_FAULT,
        (Reason.BOILER_FAULT,),
        (),
    ),
    (
        "3 a fault beats the guard's reason",
        [step(0.0, 30.0, boiler_fault=True)],
        {},
        False,
        ControlMode.BOILER_FAULT,
        (Reason.BOILER_FAULT,),
        VALVES_REASONS,
    ),
    (
        "3 a fault beats a passing circuit",
        [step(0.0, 30.0, calls=False, boiler_fault=True, circuit_requests=TANK_ASKS)],
        {"other_automation": (TANK,)},
        False,
        ControlMode.BOILER_FAULT,
        (Reason.BOILER_FAULT,),
        (Reason.CIRCUIT_ASKS,),
    ),
    # 4 — VT's "Stopped": it decides no more than that, row 7 may still heat
    (
        "4 Stopped beside a free guard: off, nothing held",
        [step(0.0, 60.0, zones=(stopped_zone(0.0),))],
        {},
        False,
        ControlMode.IDLE,
        (Reason.NO_DEMAND,),
        VALVES_REASONS,
    ),
    (
        "4 Stopped and a passing circuit that asks: row 7 heats",
        [step(0.0, 30.0, zones=(stopped_zone(0.0),), circuit_requests=TANK_ASKS)],
        {"other_automation": (TANK,)},
        True,
        ControlMode.HEATING,
        (Reason.CIRCUIT_ASKS,),
        (),
    ),
    (
        "4 Stopped and a circuit without the tick: off",
        [step(0.0, 30.0, zones=(stopped_zone(0.0),), circuit_requests=TANK_ASKS)],
        {"other_automation": (PLAIN_TANK,)},
        False,
        ControlMode.IDLE,
        (),
        (Reason.CIRCUIT_ASKS,),
    ),
    # 7 — a passing circuit: on, through rows 8 and 9
    (
        "7 a passing circuit asks, the rooms held",
        [step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS)],
        {"other_automation": (TANK,)},
        True,
        ControlMode.HEATING,
        (Reason.CIRCUIT_ASKS,),
        (),
    ),
    (
        "7 through row 9: the cut-off holds",
        [step(0.0, 30.0, calls=False, outdoor_sensor=25.0, circuit_requests=TANK_ASKS)],
        {"other_automation": (TANK,), **CUTOFF},
        True,
        ControlMode.HEATING,
        (Reason.CIRCUIT_ASKS,),
        (),
    ),
    (
        "7 a passing circuit that does not ask",
        [step(0.0, 30.0, calls=False, circuit_requests={"tank": False})],
        {"other_automation": (TANK,)},
        False,
        ControlMode.IDLE,
        (),
        (Reason.CIRCUIT_ASKS,),
    ),
    # 8 — the guard holds: off
    (
        "8 too closed, VT calls",
        [step(0.0, 30.0)],
        {},
        False,
        ControlMode.IDLE,
        (Reason.VALVES_TOO_CLOSED,),
        (Reason.DEMAND,),
    ),
    (
        "8 locked",
        [step(0.0, None)],
        {},
        False,
        ControlMode.IDLE,
        (Reason.VALVES_NOT_KNOWN,),
        (Reason.DEMAND,),
    ),
    (
        "8 a relay still opening",
        [opening_relay_step()],
        {},
        False,
        ControlMode.IDLE,
        (Reason.VALVES_OPENING,),
        (Reason.DEMAND,),
    ),
    (
        "8 the sum reached: row 10 starts the boiler",
        [step(0.0, 60.0)],
        {},
        True,
        ControlMode.HEATING,
        (Reason.DEMAND,),
        VALVES_REASONS,
    ),
    (
        "8 the same circuit without the tick is held as the rooms are",
        [step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS)],
        {"other_automation": (PLAIN_TANK,)},
        False,
        ControlMode.IDLE,
        (Reason.VALVES_TOO_CLOSED,),
        (Reason.CIRCUIT_ASKS,),
    ),
    (
        "8 with nobody calling the reason is VT's own",
        [step(0.0, 30.0, calls=False)],
        {},
        False,
        ControlMode.IDLE,
        (Reason.NO_DEMAND,),
        VALVES_REASONS,
    ),
    # 9 — the outdoor cut-off: as today, a circuit that asks still heats; row 8 is above it
    (
        "9 the cut-off alone",
        [step(0.0, 60.0, outdoor_sensor=25.0)],
        CUTOFF,
        False,
        ControlMode.IDLE,
        (Reason.OUTDOOR_CUTOFF,),
        VALVES_REASONS,
    ),
    (
        "8 over 9: the guard's reason is shown",
        [step(0.0, 30.0, outdoor_sensor=25.0)],
        CUTOFF,
        False,
        ControlMode.IDLE,
        (Reason.VALVES_TOO_CLOSED,),
        (Reason.OUTDOOR_CUTOFF,),
    ),
    (
        "8 over 9: the lock's reason is shown",
        [step(0.0, None, outdoor_sensor=25.0)],
        CUTOFF,
        False,
        ControlMode.IDLE,
        (Reason.VALVES_NOT_KNOWN,),
        (Reason.OUTDOOR_CUTOFF,),
    ),
    (
        "9 a circuit without the tick asks: heats, as today",
        [step(0.0, 60.0, calls=False, outdoor_sensor=25.0, circuit_requests=TANK_ASKS)],
        {"other_automation": (PLAIN_TANK,), **CUTOFF},
        True,
        ControlMode.HEATING,
        (Reason.CIRCUIT_ASKS,),
        (),
    ),
    (
        "8 over 9: the same circuit while the guard holds is off",
        [step(0.0, 30.0, calls=False, outdoor_sensor=25.0, circuit_requests=TANK_ASKS)],
        {"other_automation": (PLAIN_TANK,), **CUTOFF},
        False,
        ControlMode.IDLE,
        (),
        (Reason.CIRCUIT_ASKS,),
    ),
    # 11, 12 — I23 and I26 stay on while the guard lets heat flow, and end at its stop
    (
        "11 VT waits its delay, the guard free: stays on",
        held_through(60.0, 70, delay=True),
        ONE_MIN,
        True,
        ControlMode.HEATING,
        (Reason.ACTIVATION_DELAY_HELD,),
        VALVES_REASONS,
    ),
    (
        "11 below Y, a second short of the wait: stays on",
        held_through(10.0, 60, delay=True),
        ONE_MIN,
        True,
        ControlMode.HEATING,
        (Reason.ACTIVATION_DELAY_HELD,),
        VALVES_REASONS,
    ),
    (
        "8 over 11: the wait's end ends the hold",
        held_through(10.0, 70, delay=True, decide=True),
        ONE_MIN,
        False,
        ControlMode.IDLE,
        (Reason.VALVES_TOO_CLOSED,),
        (Reason.ACTIVATION_DELAY_HELD,),
    ),
    (
        "12 VT's off, the guard free: the hold stays on",
        held_through(60.0, 70, delay=False),
        ONE_MIN,
        True,
        ControlMode.HEATING,
        (Reason.VT_OFF_HELD,),
        VALVES_REASONS,
    ),
    (
        "12 below Y, a second short of the wait: the hold stays on",
        held_through(10.0, 60, delay=False),
        ONE_MIN,
        True,
        ControlMode.HEATING,
        (Reason.VT_OFF_HELD,),
        VALVES_REASONS,
    ),
    (
        "8 over 12: the wait's end ends the hold, which had 60 seconds to run",
        held_through(10.0, 70, delay=False, decide=True),
        ONE_MIN,
        False,
        ControlMode.IDLE,
        (Reason.VALVES_TOO_CLOSED,),
        (Reason.VT_OFF_HELD,),
    ),
    # 13 — a circuit asks through its rooms, or without the tick: on while the guard lets it
    (
        "13 a circuit asks through its rooms, VT does not",
        [step(0.0, 60.0, vt_heat=False)],
        {"other_automation": (FLOOR_ROOMS,)},
        True,
        ControlMode.HEATING,
        (Reason.CIRCUIT_ASKS,),
        VALVES_REASONS,
    ),
    (
        "8 over 13: the same while the guard holds",
        [step(0.0, 30.0, vt_heat=False)],
        {"other_automation": (FLOOR_ROOMS,)},
        False,
        ControlMode.IDLE,
        (),
        (Reason.CIRCUIT_ASKS,),
    ),
    (
        "13 a circuit without the tick asks, the guard free",
        [step(0.0, 60.0, calls=False, circuit_requests=TANK_ASKS)],
        {"other_automation": (PLAIN_TANK,)},
        True,
        ControlMode.HEATING,
        (Reason.CIRCUIT_ASKS,),
        VALVES_REASONS,
    ),
    # 14 — anything else: off
    (
        "14 nothing asks and the guard is free",
        [step(0.0, 60.0, calls=False)],
        {},
        False,
        ControlMode.IDLE,
        (Reason.NO_DEMAND,),
        VALVES_REASONS,
    ),
]


@PATHS
@pytest.mark.parametrize(
    ("steps", "extra", "expected", "mode", "has", "lacks"),
    [row[1:] for row in ROWS],
    ids=[row[0] for row in ROWS],
)
def test_who_wins(config, steps, extra, expected, mode, has, lacks) -> None:
    """The last step's command, mode and reasons for each set of conditions at once."""
    _state, decisions = run(steps, replace(config, **extra))
    last = decisions[-1]
    if expected is None:
        assert last.command is None
    else:
        assert heats(last) is expected
        assert off(last) is (not expected)
    assert last.mode is mode
    for reason in has:
        assert reason in last.reasons
    for reason in lacks:
        assert reason not in last.reasons


@PATHS
def test_the_link_lost_writes_nothing_and_a_burn_goes_on_after_it(config) -> None:
    """Row 2: a stale step writes nothing, not even "off"; the command stands, so the burn that was
    between Y and X is still a burn at the next fresh step (it needs no X)."""
    steps = [step(0.0, 60.0), step(10.0, 40.0, boiler_link=False), step(20.0, 40.0)]
    state, decisions = run(steps, config)
    assert heats(decisions[0])
    assert decisions[1].command is None
    assert heats(decisions[2])
    assert state.heats_rooms is True


def test_a_link_lost_for_five_minutes_hands_back_and_the_next_start_needs_x() -> None:
    """Row 2, after five minutes a hand-back as today; the burn is over, so X is asked for: once
    the link is back, a sum of 40 does not start the boiler."""
    steps = [step(0.0, 60.0)]
    steps += [step(float(t), 40.0, boiler_link=False) for t in range(10, 330, 10)]
    state, decisions = run(steps, WATER)
    assert any(d.hand_back for d in decisions)
    assert state.heats_rooms is False
    later = seq(340.0, 500.0, lambda t: step(t, 40.0))
    _state, after = run(later, WATER, state)
    assert not any(heats(d) for d in after)


@PATHS
def test_a_stale_spell_through_the_wait_stops_at_the_first_fresh_step(config) -> None:
    """Row 2: the guard is followed while nothing is written: a burn below Y through the wait on
    stale steps is stopped by the first fresh one, which writes "off"."""
    steps = [step(0.0, 60.0), *[step(float(t), 20.0) for t in (10.0, 20.0)]]
    steps += [step(float(t), 20.0, boiler_link=False) for t in range(30, 150, 10)]
    steps += [step(150.0, 20.0)]
    _state, decisions = run(steps, config)
    assert all(d.command is None for d in decisions[3:-1])
    assert off(decisions[-1])
    assert decisions[-1].guard.status is GuardStatus.HELD


# --- the guard's stop ends I23 and I26, and nothing starts them again --------------------------


@PATHS
@pytest.mark.parametrize("delay", [True, False])
def test_the_stop_is_the_same_where_vt_asks_no_decider_only_its_reason_is_not_the_valves(
    config, delay
) -> None:
    """W61.13, finding 5 (a): with no decider asked (before VT 14) VT's own "off" means it would
    not call, so the guard's stop ends the hold all the same — the command is the same — but the
    reason shown is not the valves': nobody calls."""
    asked = held_through(10.0, 70, delay=delay, decide=True)
    alone = held_through(10.0, 70, delay=delay, decide=False)
    _state, decided = run(asked, replace(config, **ONE_MIN))
    _state, plain = run(alone, replace(config, **ONE_MIN))
    assert off(decided[-1])
    assert off(plain[-1])
    assert Reason.VALVES_TOO_CLOSED in decided[-1].reasons
    assert Reason.VALVES_TOO_CLOSED not in plain[-1].reasons
    assert decided[-1].mode is plain[-1].mode


@PATHS
def test_a_stop_ends_the_holds_for_good(config) -> None:
    """After the guard's stop a sum back at X with VT still waiting its delay starts no hold: the
    last step did not heat, so nothing is held; heat comes with VT's "on"."""
    steps = held_through(10.0, 70, delay=True)
    wait = {"vt_delay": True, "vt_delay_at": 10.0, "vt_delay_s": 300.0}
    steps += [step(float(t), 60.0, vt_heat=False, flame=True, **wait) for t in (80.0, 90.0)]
    steps += [step(100.0, 60.0, flame=True)]
    _state, decisions = run(steps, replace(config, **ONE_MIN))
    assert off(decisions[-4])  # t = 70: the stop
    assert off(decisions[-3])  # t = 80: VT still waits: no hold restarts
    assert off(decisions[-2])
    assert Reason.ACTIVATION_DELAY_HELD not in decisions[-2].reasons
    assert heats(decisions[-1])  # VT's "on" with the sum at X: a start


@PATHS
def test_the_stop_ends_the_hold_of_vts_off_for_good(config) -> None:
    steps = held_through(10.0, 70, delay=False)
    steps += [step(80.0, 60.0, vt_heat=False, flame=True)]
    _state, decisions = run(steps, replace(config, **ONE_MIN))
    assert off(decisions[-2])
    assert off(decisions[-1])
    assert Reason.VT_OFF_HELD not in decisions[-1].reasons


@PATHS
def test_vts_off_held_goes_on_between_y_and_x(config) -> None:
    """I26 as today where the guard lets the burn go on: a sum of 40 is no stop."""
    steps = [step(0.0, 60.0, flame=True)]
    steps += [step(float(t), 40.0, vt_heat=False, flame=True) for t in (10.0, 20.0, 30.0)]
    _state, decisions = run(steps, config)
    assert all(heats(d) for d in decisions)
    assert Reason.VT_OFF_HELD in decisions[-1].reasons


# --- a burn goes on between Y and X, W to the second, a start needs X after any stop ------------


def times_around(
    first: float, wait_s: float, before: float = 3.0, after: float = 3.0
) -> list[float]:
    """Steps every 10 s from ``first``, then every second around ``first + wait_s``."""
    end = first + wait_s
    coarse = []
    t = first
    while t < end - before:
        coarse.append(t)
        t += 10.0
    fine = [end - before + i for i in range(int(before + after) + 1)]
    return [*coarse, *fine]


@PATHS
@pytest.mark.parametrize("wait_min", [1, 2, 10, 15])
def test_the_stop_comes_at_w_to_the_second(config, wait_min) -> None:
    """R3: a sum below Y for W without a break turns heating off: one second before it the burn
    goes on, at W it is off — for W of 1, 2, 10 and 15 minutes."""
    cfg = with_guard(config, wait_min=wait_min)
    wait_s = wait_min * 60.0
    steps = [step(0.0, 60.0)] + [step(t, 20.0) for t in times_around(1.0, wait_s)]
    _state, decisions = run(steps, cfg)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert all(heats(d) for s, d in by_time.items() if s < 1.0 + wait_s)
    assert off(by_time[1.0 + wait_s])
    assert by_time[1.0 + wait_s].guard.status is GuardStatus.HELD
    assert by_time[1.0 + wait_s - 1.0].guard.status is GuardStatus.FREE


@PATHS
def test_a_break_starts_the_wait_anew(config) -> None:
    """Below Y for 100 s, back to 30 % for one step, below again: the second wait counts from its
    own start, so the stop comes 120 s after the second fall, not after the first."""
    steps = [step(0.0, 60.0)]
    steps += seq(10.0, 100.0, lambda t: step(t, 20.0))
    steps += [step(110.0, 30.0)]
    steps += seq(120.0, 260.0, lambda t: step(t, 20.0))
    _state, decisions = run(steps, config)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert all(heats(by_time[t]) for t in range(0, 240, 10))
    assert off(by_time[240.0])


@PATHS
def test_exactly_at_y_goes_on_and_just_below_stops(config) -> None:
    """25 is not below Y; 24.9 is."""
    at_y = [step(0.0, 60.0), *seq(10.0, 1000.0, lambda t: step(t, 25.0))]
    _state, decisions = run(at_y, config)
    assert all(heats(d) for d in decisions)
    below = [step(0.0, 60.0), *seq(10.0, 200.0, lambda t: step(t, 24.9))]
    _state, decisions = run(below, config)
    assert off(decisions[-1])


@PATHS
@pytest.mark.parametrize(
    ("percent", "starts"), [(49.9, False), (50.0, True), (50.1, True), (49.999999, False)]
)
def test_a_start_needs_x_exactly(config, percent, starts) -> None:
    """R3: while SB does not heat it starts only at X or above: 49.9 no, 50 and 50.1 yes."""
    _state, [decision] = run([step(0.0, percent)], config)
    assert heats(decision) is starts
    assert decision.guard.status is (GuardStatus.FREE if starts else GuardStatus.HELD)


@PATHS
def test_a_burn_between_y_and_x_goes_on_through_the_boilers_own_relights(config) -> None:
    """An hour at 40 % after a start at 60 %, the flame going out and lighting again, unknown now
    and then: the burn is never stopped and never asked for X."""
    flames = [True, True, False, True, None, True, False, False, True]
    steps = [step(0.0, 60.0)]
    steps += [step(t, 40.0, flame=flames[int(t // 10) % len(flames)]) for t in range(10, 3600, 10)]
    _state, decisions = run(steps, config)
    assert all(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.FREE}


def stop_by(kind: str):
    """The steps after a burn at 60 % that end it in one way, and leave a fresh step at 40 %."""
    if kind == "vt_off":
        return [step(10.0, 40.0, calls=False, vt_heat=False)]
    if kind == "fault":
        return [step(10.0, 40.0, boiler_fault=True)]
    if kind == "control_off":
        return [step(10.0, 40.0, enabled=False)]
    if kind == "blocker":
        return [step(10.0, 40.0, blockers=("no_hand_back",))]
    if kind == "guard":
        return seq(10.0, 130.0, lambda t: step(t, 20.0))
    raise AssertionError(kind)


@PATHS
@pytest.mark.parametrize("kind", ["vt_off", "fault", "control_off", "blocker", "guard"])
def test_a_new_start_needs_x_after_any_stop(config, kind) -> None:
    """R3: after any stop — VT's "off", a fault, control switched off, a blocker's hand-back, the
    guard's own — a sum between Y and X does not start the boiler; at X it does."""
    burn = [step(0.0, 60.0)]
    after = stop_by(kind)
    last = after[-1].now
    _state, decisions = run([*burn, *after, step(last + 10.0, 40.0)], config)
    assert heats(decisions[0])
    assert not heats(decisions[-1])
    assert decisions[-1].guard.status is GuardStatus.HELD
    _state, decisions = run([*burn, *after, step(last + 10.0, 50.0)], config)
    assert heats(decisions[-1])


@PATHS
def test_a_dropout_shorter_than_the_wait_in_a_burn_changes_nothing(config) -> None:
    """R4: an opening not known counts 0 at once — in a burn a loss shorter than W is no stop;
    one that lasts W is, and it is a lock (the room asks and cannot be read)."""
    shorter = [step(0.0, 60.0), *seq(10.0, 60.0, lambda t: step(t, None)), step(70.0, 60.0)]
    _state, decisions = run(shorter, config)
    assert all(heats(d) for d in decisions)
    longer = [step(0.0, 60.0), *seq(10.0, 150.0, lambda t: step(t, None))]
    _state, decisions = run(longer, config)
    assert off(decisions[-1])
    assert decisions[-1].guard.status is GuardStatus.LOCKED
    assert Reason.VALVES_NOT_KNOWN in decisions[-1].reasons


# --- hot water: the guard stops heating and leaves the draw alone ------------------------------


@PATHS
def test_the_guard_stops_heating_in_a_hot_water_draw_and_goes_on_counting(config) -> None:
    """Row 8 in hot water: the wait runs through the draw and ends with heating off, at the same
    second as without a draw; the draw is the boiler's own and is not commanded. After it, the
    sum back at X starts heating again."""
    draw = [step(0.0, 60.0, flame=True)]
    draw += seq(10.0, 300.0, lambda t: step(t, 20.0, flame=True, dhw=True))
    draw += seq(310.0, 320.0, lambda t: step(t, 20.0))
    draw += [step(330.0, 60.0)]
    _state, decisions = run(draw, config)
    by_time = {s.now: d for s, d in zip(draw, decisions, strict=True)}
    assert heats(by_time[10.0 + WAIT_S - 10.0])
    assert off(by_time[10.0 + WAIT_S])
    assert off(by_time[300.0])
    assert off(by_time[320.0])
    assert heats(by_time[330.0])
    _state, plain = run(
        [step(0.0, 60.0, flame=True), *seq(10.0, 140.0, lambda t: step(t, 20.0, flame=True))],
        config,
    )
    assert [heats(d) for d in plain] == [heats(by_time[s.now]) for s in draw[: len(plain)]]


@PATHS
def test_a_start_in_a_hot_water_draw_needs_x_too(config) -> None:
    _state, [decision] = run([step(0.0, 30.0, flame=True, dhw=True)], config)
    assert off(decision)
    assert decision.mode is ControlMode.IDLE
    _state, [free] = run([step(0.0, 60.0, flame=True, dhw=True)], config)
    assert heats(free)


@PATHS
def test_a_free_guard_changes_nothing_in_a_draw(config) -> None:
    """Hot water is never touched: with the sum enough the same steps give the same commands as
    with no guard at all."""
    steps = [
        step(0.0, 60.0, flame=True),
        *seq(10.0, 400.0, lambda t: step(t, 60.0, flame=True, dhw=True)),
    ]
    _s, with_guard_on = run(steps, config)
    _s, without = run(steps, replace(config, valve_guard=None))
    assert [(d.mode, d.command) for d in with_guard_on] == [(d.mode, d.command) for d in without]


# --- the recognition period (row 5, R6, R7) -----------------------------------------------------
# Home Assistant starting keeps the recognition period open (HA_STARTING); the command restored
# goes on, and a kept "heat" is a burn from the first step.


def starting(t: float, percent: float | None, kept: BoilerCommand | None, **kw):
    kw.setdefault("blockers", (HA_STARTING,))
    return step(t, percent, restored_command=kept, **kw)


@WITH_KEPT
def test_a_kept_heat_goes_on_between_y_and_x_through_the_recognition_period(config, kept) -> None:
    """R6: a restored "heat" is a burn from the first step: a sum of 40 stops nothing, whatever the
    period's length; once it ends the burn is still a burn and needs no X."""
    steps = seq(0.0, 590.0, lambda t: starting(t, 40.0, kept))
    steps += [step(600.0, 40.0, restored_command=kept)]
    _state, decisions = run(steps, config)
    assert all(d.command == kept for d in decisions[:-1])
    assert all(Reason.ZONES_RECOGNITION in d.reasons for d in decisions[:-1])
    assert heats(decisions[-1])
    assert Reason.ZONES_RECOGNITION not in decisions[-1].reasons


@WITH_KEPT
def test_a_kept_off_between_y_and_x_needs_x_when_the_period_ends(config, kept) -> None:
    """The other side: nothing kept, or "off" kept, is no burn; at 40 % the boiler stays off, at 50
    it starts."""
    off_kept = replace(kept, ch_enable=False)
    steps = seq(0.0, 300.0, lambda t: starting(t, 40.0, off_kept))
    steps += [step(310.0, 40.0, restored_command=off_kept)]
    _state, decisions = run(steps, config)
    assert all(d.command == off_kept for d in decisions[:-1])
    assert off(decisions[-1])
    assert decisions[-1].guard.status is GuardStatus.HELD
    more = [*steps[:-1], step(310.0, 50.0, restored_command=off_kept)]
    _state, decisions = run(more, config)
    assert heats(decisions[-1])


@WITH_KEPT
def test_a_kept_heat_is_turned_off_at_the_wait_and_stays_off_to_the_periods_end(
    config, kept
) -> None:
    """R7, row 5: below Y for W the kept "heat" goes off as for a fault — the same command, off —
    with the recognition's reason and the guard's; it stays off to the period's end even where the
    sum comes back, and the end decides anew: X is met, so the boiler starts."""
    off_kept = replace(kept, ch_enable=False)
    steps = seq(0.0, 190.0, lambda t: starting(t, 10.0, kept, vt_would_call=True))
    steps += seq(200.0, 590.0, lambda t: starting(t, 60.0, kept, vt_would_call=True))
    steps += [step(600.0, 60.0, restored_command=kept)]
    _state, decisions = run(steps, config)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert all(by_time[float(t)].command == kept for t in range(0, 120, 10))
    assert by_time[120.0].command == off_kept
    assert Reason.ZONES_RECOGNITION in by_time[120.0].reasons
    assert Reason.VALVES_TOO_CLOSED in by_time[120.0].reasons
    assert all(by_time[float(t)].command == off_kept for t in range(120, 600, 10))
    assert heats(by_time[600.0])


@WITH_KEPT
def test_a_lock_turns_the_kept_heat_off_in_the_recognition_period_too(config, kept) -> None:
    """R5, R6: a valve that cannot be read is 0, but what is not read yet does not begin the wait:
    after ten minutes it does, and at the wait the kept "heat" goes off with the lock's reason."""
    off_kept = replace(kept, ch_enable=False)
    steps = seq(0.0, 710.0, lambda t: starting(t, None, kept, vt_would_call=True))
    steps += [starting(720.0, None, kept, vt_would_call=True)]
    _state, decisions = run(steps, config)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert all(by_time[float(t)].command == kept for t in range(0, 720, 10))
    assert by_time[720.0].command == off_kept
    assert Reason.VALVES_NOT_KNOWN in by_time[720.0].reasons
    assert by_time[720.0].guard.status is GuardStatus.LOCKED


@WITH_KEPT
def test_a_passing_circuit_keeps_a_kept_heat_while_the_guard_holds(config, kept) -> None:
    """R7, R8: only a circuit that passes may heat while the guard holds, in the recognition period
    too: with the tick the kept "heat" goes on after the wait; without it, it goes off."""
    asks = {"circuit_requests": TANK_ASKS, "calls": False}
    steps = seq(0.0, 300.0, lambda t: starting(t, 10.0, kept, **asks))
    for circuit, heated in ((TANK, True), (PLAIN_TANK, False)):
        cfg = replace(config, other_automation=(circuit,))
        _state, decisions = run(steps, cfg)
        assert (decisions[-1].command == kept) is heated
        assert off(decisions[-1]) is (not heated)


def two_rooms(t: float, second: float | None, kept: BoilerCommand):
    """Two rooms, both asking, a valve each: the first at 20 %, the second as given."""
    return step(
        t,
        openings=(guard_room("a", valve("a-v", 20.0)), guard_room("b", valve("b-v", second))),
        zones=(zone(t, True, "a"), zone(t, True, "b")),
        restored_command=kept,
    )


@WITH_KEPT
def test_openings_coming_in_one_by_one_after_a_restart_stop_nothing(config, kept) -> None:
    """R6: two valves at 20 % each, one read only from the fifth minute: the kept burn goes on
    (not read yet counts 0, but the wait does not begin until all are read); once it is read the
    sum is 40, above Y, and nothing stops."""
    steps = seq(0.0, 900.0, lambda t: two_rooms(t, 20.0 if t >= 300.0 else None, kept))
    _state, decisions = run(steps, config)
    assert all(heats(d) for d in decisions)


@WITH_KEPT
def test_a_valve_never_read_after_a_restart_begins_the_wait_after_ten_minutes(config, kept) -> None:
    """R6: the same, the second valve never read: after ten minutes the wait begins and ends two
    minutes later, with the lock."""
    steps = seq(0.0, 730.0, lambda t: two_rooms(t, None, kept))
    _state, decisions = run(steps, config)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert all(heats(by_time[float(t)]) for t in range(0, 720, 10))
    assert off(by_time[720.0])
    assert by_time[720.0].guard.status is GuardStatus.LOCKED


@PATHS
def test_nothing_restored_and_openings_not_read_yet_is_no_start(config) -> None:
    """R6: after a restart with no burn to keep, what is not read yet counts 0: X is not met."""
    _state, [decision] = run([step(0.0, None)], config)
    assert off(decision)
    assert decision.guard.status is GuardStatus.LOCKED


# --- R17, R18: the reason of a hold is named only where VT would call --------------------------


@PATHS
@pytest.mark.parametrize(
    ("helper", "would_call", "calls", "named", "decide"),
    [
        (True, None, True, True, False),
        (True, None, False, True, False),  # VT's helper on, whatever the rooms: it would call
        # The helper is off but a room calls: it would call (R18) — where the rooms decide (VT asks
        # a decider whose answer is not known); with no decider asked, its helper alone tells.
        (False, None, True, True, True),
        (False, None, True, False, False),
        (False, None, False, False, True),
        (False, None, False, False, False),
        (False, True, False, True, False),  # SB is the decider: VT's last answer was "call"
        (False, False, True, False, False),  # ... and "do not call", though a room calls
        (False, False, True, False, True),  # the answer is known: the rooms do not decide
        (True, False, True, False, False),  # a helper on and the answer "no": the answer wins
        # The helper cannot be read: that alone keeps heating off (decision 3) and is what the user
        # must mend, so it is named and not the valves.
        (None, True, True, False, False),
        (None, None, True, False, True),
    ],
)
def test_a_too_closed_hold_is_named_only_where_vt_would_call(
    config, helper, would_call, calls, named, decide
) -> None:
    one = step(
        0.0, 30.0, calls=calls, vt_heat=helper, vt_would_call=would_call, rooms_decide=decide
    )
    _state, [decision] = run([one], config)
    assert off(decision)
    assert decision.guard.status is GuardStatus.HELD
    assert (Reason.VALVES_TOO_CLOSED in decision.reasons) is named


@PATHS
def test_a_hold_nobody_asks_for_shows_vts_own_reason(config) -> None:
    _state, [decision] = run([step(0.0, 30.0, calls=False, vt_heat=False)], config)
    assert Reason.NO_DEMAND in decision.reasons
    assert Reason.VALVES_TOO_CLOSED not in decision.reasons


def zone_not_active(t: float):
    """A room that asks (its share is above 0) while VT counts none of its devices as active."""
    return zone(t, True, device_active=False)


@PATHS
@pytest.mark.parametrize(
    ("helper", "would_call"), [(True, None), (False, None), (False, False), (None, False)]
)
def test_the_lock_is_always_named(config, helper, would_call) -> None:
    """R17: VT may have stopped for the same lost valve — its helper off, or the answer "no", its
    room not counted as active — the lock is named all the same."""
    silent = step(
        0.0,
        None,
        zones=(zone_not_active(0.0),),
        vt_heat=helper,
        vt_would_call=would_call,
    )
    _state, [decision] = run([silent], config)
    assert off(decision)
    assert decision.guard.status is GuardStatus.LOCKED
    assert Reason.VALVES_NOT_KNOWN in decision.reasons


@PATHS
@pytest.mark.parametrize(
    ("helper", "would_call", "calls", "named", "decide"),
    [
        (True, None, True, True, False),
        (False, None, True, True, True),
        (False, None, True, False, False),  # no decider asked: the helper alone tells
        (False, True, False, True, False),
        (False, None, False, False, True),
        (False, None, False, False, False),
        (False, False, True, False, False),
        (False, False, True, False, True),
    ],
)
def test_a_relay_still_opening_is_named_only_where_vt_would_call(
    config, helper, would_call, calls, named, decide
) -> None:
    one = opening_relay_step(
        calls=calls, vt_heat=helper, vt_would_call=would_call, rooms_decide=decide
    )
    _state, [decision] = run([one], config)
    assert off(decision)
    assert decision.guard.status is GuardStatus.OPENING
    assert (Reason.VALVES_OPENING in decision.reasons) is named


@PATHS
@pytest.mark.parametrize(
    ("helper", "would_call", "calls", "named", "decide"),
    [
        (True, None, True, True, False),  # as before W33
        (False, None, True, True, True),  # mends W33: a room calls, VT's helper is off (R18)
        (False, None, True, False, False),  # with no decider asked the helper alone tells
        (False, None, False, False, True),
        (False, None, False, False, False),
        (False, True, False, True, False),
        (True, False, True, False, False),
        (False, False, True, False, False),
        (False, False, True, False, True),
    ],
)
def test_the_cutoffs_reason_follows_the_same_rule(
    config, helper, would_call, calls, named, decide
) -> None:
    cut = replace(config, valve_guard=None, outdoor_cutoff=CUT)
    one = step(
        0.0,
        60.0,
        calls=calls,
        vt_heat=helper,
        vt_would_call=would_call,
        outdoor_sensor=25.0,
        rooms_decide=decide,
    )
    _state, [decision] = run([one], cut)
    assert off(decision)
    assert (Reason.OUTDOOR_CUTOFF in decision.reasons) is named


@PATHS
@pytest.mark.parametrize("value", ["yes", 1, 0, float("nan")])
def test_a_vt_would_call_of_the_wrong_kind_never_lights_a_held_boiler(config, value) -> None:
    """Mixed-up input: whatever the value, no step heats while the guard holds."""
    _state, decisions = run([step(t, 30.0, vt_would_call=value) for t in (0.0, 10.0, 20.0)], config)
    assert not any(heats(d) for d in decisions)


# --- held, may_start, unread_ways, heats_rooms in every mode -----------------------------------
# (id, steps, config change, held, may_start): what is told at the last step.

TOLD = [
    ("control off", [step(0.0, 30.0, enabled=False)], {}, None, None),
    ("a blocker", [step(0.0, 30.0, blockers=("no_hand_back",))], {}, None, None),
    ("a latch", [step(0.0, 30.0, hand_back_alarms=("x",))], {}, None, None),
    ("a read-back unknown", [step(0.0, 30.0, read_back_known=False)], {}, None, None),
    ("a stale link", [step(0.0, 60.0), step(10.0, 60.0, boiler_link=False)], {}, None, None),
    ("free, VT calls", [step(0.0, 60.0)], {}, None, True),
    ("free, VT does not call", [step(0.0, 60.0, calls=False)], {}, None, True),
    (
        "no outdoor temperature: the fallback",
        [step(0.0, 60.0, outdoor_sensor=None)],
        {},
        None,
        True,
    ),
    ("too closed", [step(0.0, 30.0)], {}, HeldReason.VALVES_TOO_CLOSED, False),
    (
        "too closed, VT does not call: held never looks at VT",
        [step(0.0, 30.0, calls=False, vt_heat=False)],
        {},
        HeldReason.VALVES_TOO_CLOSED,
        False,
    ),
    ("locked", [step(0.0, None)], {}, HeldReason.VALVES_NOT_KNOWN, False),
    ("a relay opening is no hold", [opening_relay_step()], {}, None, False),
    ("a fault", [step(0.0, 60.0, boiler_fault=True)], {}, None, False),
    ("a fault beside a hold", [step(0.0, 30.0, boiler_fault=True)], {}, None, False),
    (
        "the cut-off",
        [step(0.0, 60.0, outdoor_sensor=25.0)],
        {**CUTOFF, "valve_guard": None},
        HeldReason.OUTDOOR_CUTOFF,
        False,
    ),
    (
        "the cut-off, VT does not call",
        [step(0.0, 60.0, calls=False, outdoor_sensor=25.0)],
        {**CUTOFF, "valve_guard": None},
        HeldReason.OUTDOOR_CUTOFF,
        False,
    ),
    (
        "the guard beside the cut-off",
        [step(0.0, 30.0, outdoor_sensor=25.0)],
        CUTOFF,
        HeldReason.VALVES_TOO_CLOSED,
        False,
    ),
    (
        "the lock beside the cut-off",
        [step(0.0, None, outdoor_sensor=25.0)],
        CUTOFF,
        HeldReason.VALVES_NOT_KNOWN,
        False,
    ),
    (
        "the guard's while a passing circuit heats",
        [step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS)],
        {"other_automation": (TANK,)},
        HeldReason.VALVES_TOO_CLOSED,
        False,
    ),
    (
        "the cut-off's while a circuit heats",
        [step(0.0, 60.0, calls=False, outdoor_sensor=25.0, circuit_requests=TANK_ASKS)],
        {"other_automation": (PLAIN_TANK,), **CUTOFF},
        HeldReason.OUTDOOR_CUTOFF,
        False,
    ),
    (
        "a guard that is off tells no hold",
        [step(0.0, 30.0)],
        {"valve_guard": None},
        None,
        True,
    ),
]


@PATHS
@pytest.mark.parametrize(
    ("steps", "extra", "held", "may_start"),
    [row[1:] for row in TOLD],
    ids=[row[0] for row in TOLD],
)
def test_held_and_may_start_in_every_mode(config, steps, extra, held, may_start) -> None:
    _state, decisions = run(steps, replace(config, **extra))
    last = decisions[-1]
    assert last.held == held
    assert last.may_start == may_start


@WITH_KEPT
def test_held_and_may_start_in_the_recognition_period(config, kept) -> None:
    """A kept "heat": may start, no hold; a kept "off": may not, and the cut-off's hold is told
    only then; nothing kept: SB does not control yet."""
    off_kept = replace(kept, ch_enable=False)
    cut = replace(config, **CUTOFF)
    _s, [heat] = run([starting(0.0, 60.0, kept)], config)
    assert (heat.held, heat.may_start) == (None, True)
    _s, [idle] = run([starting(0.0, 60.0, off_kept)], config)
    assert (idle.held, idle.may_start) == (None, False)
    _s, [kept_cut] = run([starting(0.0, 60.0, kept, outdoor_sensor=25.0)], cut)
    assert (kept_cut.held, kept_cut.may_start) == (None, True)
    _s, [off_cut] = run([starting(0.0, 60.0, off_kept, outdoor_sensor=25.0)], cut)
    assert (off_cut.held, off_cut.may_start) == (HeldReason.OUTDOOR_CUTOFF, False)
    _s, [nothing] = run([starting(0.0, 60.0, None)], config)
    assert (nothing.held, nothing.may_start) == (None, None)
    held_long = seq(0.0, 120.0, lambda t: starting(t, 10.0, kept))
    _s, decisions = run(held_long, config)
    assert (decisions[-1].held, decisions[-1].may_start) == (HeldReason.VALVES_TOO_CLOSED, False)
    assert (decisions[-2].held, decisions[-2].may_start) == (None, True)


@PATHS
def test_the_guard_is_followed_while_control_is_off_and_tells_no_hold(config) -> None:
    """R9: followed at every step, acting only while SB controls: the state is the guard's, the
    command none, nothing held or said about starting."""
    _state, [decision] = run([step(0.0, 30.0, enabled=False)], config)
    assert decision.command is None
    assert decision.guard.status is GuardStatus.HELD
    assert decision.guard.sum_pct == pytest.approx(30.0)
    assert (decision.held, decision.may_start) == (None, None)
    _state, [free] = run([step(0.0, 60.0, enabled=False)], config)
    assert free.guard.status is GuardStatus.FREE


@PATHS
def test_no_guard_acts_while_control_is_off_a_thermostat_may_heat(config) -> None:
    """Row 1: control switched off in the middle of a hold writes nothing and says nothing of it."""
    steps = [step(0.0, 60.0), step(10.0, 20.0, enabled=False), step(20.0, 20.0, enabled=False)]
    _state, decisions = run(steps, config)
    assert [d.command is None for d in decisions[1:]] == [True, True]
    assert [d.hand_back for d in decisions[1:]] == [True, False]  # handed back once, as today


@PATHS
def test_heats_rooms_in_every_mode(config) -> None:
    """``heats_rooms``: the last step heated for any cause but a circuit that passes the guard.
    Cleared by a fault and by control switched off, kept by a step that writes nothing, and not
    set by heating for a circuit that passes."""
    cfg = replace(config, other_automation=(TANK,))
    state, _ = run([step(0.0, 60.0)], cfg)
    assert state.heats_rooms is True
    state, _ = run([step(10.0, 60.0, boiler_fault=True)], cfg, state)
    assert state.heats_rooms is False
    state, _ = run([step(20.0, 40.0)], cfg, state)
    assert state.heats_rooms is False  # the fault ended the burn: 40 is no start
    state, _ = run([step(30.0, 60.0)], cfg, state)
    assert state.heats_rooms is True
    state, _ = run([step(40.0, 60.0, boiler_link=False)], cfg, state)
    assert state.heats_rooms is True  # nothing was written: the command stands
    state, _ = run([step(50.0, 60.0, enabled=False)], cfg, state)
    assert state.heats_rooms is False
    state, [decision] = run([step(60.0, 30.0, calls=False, circuit_requests=TANK_ASKS)], cfg, state)
    assert heats(decision)
    assert state.heats_rooms is False  # heating for a circuit that passes is no burn for the rooms
