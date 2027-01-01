"""W9: the boiler never burns for valves the plugin only holds open for its pump (R40), at control's
level (``core.controller.decide``) — the plan's R10, R17, R18, R22, R40, "Who wins" and "The tests"
(``docs/en/development/plans/plan-w61-enough-flow.md``; contract
``research/2026-12-31-plan-w61/contract-w9-2.md``, section 4).

Written from the plan and the contract, not from the code. Every test asserts what is written to the
boiler ("heats" is the path's "on", "off" its usual "off"), the mode, the reasons and what is told
(``held``, ``may_start``, ``heat_wanted``), on the water path and the relay path alike. In this
house ``z`` is the room whose valve the plugin holds and ``b`` another one; VT's helper stands on
for the held valve alone, as VT 13 counts it and VT 14 does at a share above 0.

Names beyond the plan's, as the contract fixes them: ``ZoneState.valve_held``,
``ControlConfig.hold_last_valves``, ``HeldReason.ONLY_HELD_VALVES`` and ``Reason.ONLY_HELD_VALVES``
(both ``only_held_valves``), ``ControlDecision.rooms``, ``passing`` and ``circuits_ask``.
"""

from __future__ import annotations

import itertools
import random
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    HeldReason,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.least_times import PauseConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus
from custom_components.vtherm_smart_boiler.core.water import water_callers

from .test_controller_own_water import FLOOR_CONFIG, FLOOR_WATER, setpoint
from .test_controller_own_water import room as own_room
from .test_controller_own_water import step as own_step
from .valve_guard_support import (
    BASE,
    CUT,
    FLOOR_ROOMS,
    GUARD,
    KEPT_RELAY,
    KEPT_WATER,
    MIN,
    PLAIN_TANK,
    TANK,
    TANK_WAY,
    guard_room,
    heats,
    off,
    relay,
    run,
    seq,
    step,
    stopped_zone,
    valve,
    zone,
)

ONLY = "only_held_valves"
HOLD_S = 120.0  # I26's hold of VT's "off", as it is set by default
TANK_ASKS = {"tank": True}

WATER = BASE
RELAY = replace(BASE, on_off=True, stale_hand_back_s=None)
PATHS = pytest.mark.parametrize("config", [WATER, RELAY], ids=["water", "relay"])


def w9(config: ControlConfig, **more: Any) -> ControlConfig:
    """The house with "Keep the last valves open until the pump stops" on."""
    return replace(config, hold_last_valves=True, **more)


def held(t: float, zone_id: str = "z", **kw: Any) -> ZoneState:
    """A room that wants nothing and whose valve the plugin holds open: VT still shows a small
    share and an active device, as at a closing it gave up."""
    kw.setdefault("valve_open", 0.3)
    kw.setdefault("device_active", True)
    return zone(t, True, zone_id, valve_held=True, **kw)


def unknown(zone_id: str = "b") -> ZoneState:
    """A room VT has not told of: nothing is known."""
    return ZoneState(zone_id)


def house(t: float, *zones: ZoneState, **kw: Any) -> ControlInputs:
    """One step of these rooms, each on a valve half open; VT's helper on and the flame burning
    unless the test says so."""
    kw.setdefault("vt_heat", True)
    kw.setdefault("flame", True)
    kw.setdefault(
        "openings",
        tuple(
            guard_room(z.zone_id, valve(f"{z.zone_id}-v", 60.0, held=z.valve_held)) for z in zones
        ),
    )
    return step(t, zones=zones, **kw)


def burn(t: float, **kw: Any) -> ControlInputs:
    """Both rooms call and the boiler burns."""
    return house(t, zone(t), zone(t, True, "b"), **kw)


def alone(t: float, **kw: Any) -> ControlInputs:
    """Nobody calls any more; ``z``'s valve is held, and VT's helper still says "heat" for it."""
    return house(t, held(t), zone(t, False, "b"), **kw)


def told(decision: ControlDecision) -> tuple[HeldReason | None, bool | None, bool]:
    return decision.held, decision.may_start, decision.heat_wanted


# --- a burn ends where only held valves are left -----------------------------------------------


@PATHS
@pytest.mark.parametrize("hold", [0.0, 60.0, 120.0, 180.0])
def test_a_burn_ends_after_the_hold_of_vts_off_where_only_held_valves_are_left(
    config, hold: float
) -> None:
    """The last room is warm, its valve is held for the pump, and VT still counts it: the boiler
    goes on as after any "off" of VT's, for the hold in force, and then it is off for good."""
    steps = [burn(0.0), *seq(10.0, 1200.0, lambda t: alone(t, vt_off_hold_s=hold))]
    _state, decisions = run(steps, w9(config))
    assert heats(decisions[0])
    for one, decision in zip(steps[1:], decisions[1:], strict=True):
        within = one.now - 10.0 < hold
        assert heats(decision) is within, one.now
        assert off(decision) is (not within), one.now
        if within:
            assert Reason.VT_OFF_HELD in decision.reasons
        else:
            assert decision.mode is ControlMode.IDLE
            assert ONLY in decision.reasons
            assert Reason.DEMAND not in decision.reasons


@PATHS
def test_the_hold_is_told_from_the_first_step_to_the_last(config) -> None:
    """From the step at which only held valves are left, heat called for by VT would not come:
    "Heating held" is on with this cause, nothing may start, and nobody wants heat."""
    steps = [burn(0.0), *seq(10.0, 600.0, alone), burn(610.0)]
    _state, decisions = run(steps, w9(config))
    assert told(decisions[0]) == (None, True, True)
    assert {told(d) for d in decisions[1:-1]} == {(ONLY, False, False)}
    assert told(decisions[-1]) == (None, True, True)
    assert heats(decisions[-1])


@PATHS
@pytest.mark.parametrize("seen", [{"flame": False}, {"dhw": True}], ids=["flame_off", "hot_water"])
def test_without_heat_flowing_the_boiler_is_off_at_once(config, seen: dict[str, bool]) -> None:
    """The burner already stands, or hot water is drawn: there is no burn to let end softly, so
    the off goes out with the first step that finds only held valves."""
    steps = [burn(0.0), *seq(10.0, 300.0, lambda t: alone(t, **seen))]
    _state, decisions = run(steps, w9(config))
    assert heats(decisions[0])
    assert all(off(d) for d in decisions[1:])
    assert all(Reason.VT_OFF_HELD not in d.reasons for d in decisions[1:])


@PATHS
def test_a_flame_that_cannot_be_read_gets_the_hold_and_no_more(config) -> None:
    """The flame's signal is gone: the usual hold of 2 minutes, then off, as after VT's "off"."""
    steps = [burn(0.0), *seq(10.0, 300.0, lambda t: alone(t, flame=None))]
    _state, decisions = run(steps, w9(config))
    last = max(one.now for one, d in zip(steps, decisions, strict=True) if heats(d))
    assert last == HOLD_S
    assert off(decisions[-1])


@PATHS
def test_the_helper_going_off_in_the_hold_neither_lengthens_nor_restarts_it(config) -> None:
    """VT obeys the plugin's "no" half-way and drops its helper, then puts it back for the held
    valve: the two minutes run from the first step, not anew from each change."""
    steps = [burn(0.0)]
    steps += seq(10.0, 60.0, alone)
    steps += seq(70.0, 100.0, lambda t: alone(t, vt_heat=False))
    steps += seq(110.0, 900.0, alone)
    _state, decisions = run(steps, w9(config))
    lit = [one.now for one, d in zip(steps, decisions, strict=True) if heats(d)]
    assert max(lit) == 120.0
    assert len(lit) == 13  # every step up to it, and none after


# --- nothing starts for held valves alone ------------------------------------------------------


@PATHS
def test_the_boiler_at_rest_does_not_start_for_held_valves(config) -> None:
    """The boiler stands, a valve is held, and VT's helper says "heat" for it the whole time."""
    _state, decisions = run(seq(0.0, 1800.0, lambda t: alone(t, flame=False)), w9(config))
    assert all(off(d) for d in decisions)
    assert {d.mode for d in decisions} == {ControlMode.IDLE}
    assert all(ONLY in d.reasons for d in decisions)
    assert {told(d) for d in decisions} == {(ONLY, False, False)}


@PATHS
def test_a_helper_that_flickers_for_a_held_valve_starts_nothing(config) -> None:
    """VT's count hangs at its threshold and its helper goes on and off: no start, no swing."""
    steps = [burn(0.0), *seq(10.0, 1800.0, lambda t: alone(t, vt_heat=(t // 10) % 3 != 0))]
    _state, decisions = run(steps, w9(config))
    on = [heats(d) for d in decisions]
    assert sum(1 for a, b in itertools.pairwise(on) if b and not a) == 0
    assert not any(on[14:])


@PATHS
def test_a_wait_vt_announces_for_a_held_valve_keeps_no_burn_going(config) -> None:
    """VT, told "no", begins its activation delay anew for the held valve it still counts: the
    burn is not carried through those five minutes, as it would be for a room that calls."""
    wait = {"vt_heat": False, "vt_delay": True, "vt_delay_at": 10.0, "vt_delay_s": 300.0}
    steps = [burn(0.0), *seq(10.0, 400.0, lambda t: alone(t, **wait))]
    _state, decisions = run(steps, w9(config))
    after = [d for one, d in zip(steps, decisions, strict=True) if one.now >= 10.0 + HOLD_S]
    assert after
    assert all(off(d) for d in after)
    assert all(Reason.ACTIVATION_DELAY_HELD not in d.reasons for d in decisions)


@PATHS
def test_two_held_rooms_call_no_more_than_one(config) -> None:
    """Two warm rooms, both valves held for the pump: still nobody calls."""
    steps = seq(0.0, 300.0, lambda t: house(t, held(t), held(t, "b"), flame=False))
    _state, decisions = run(steps, w9(config))
    assert all(off(d) for d in decisions)
    assert {told(d) for d in decisions} == {(ONLY, False, False)}


# --- a room that wants heat is never left cold ----------------------------------------------------


@PATHS
def test_another_room_calling_keeps_the_boiler_heating(config) -> None:
    """A valve is held and another room wants heat: the burn goes on as if nothing were held."""
    steps = [burn(0.0)]
    steps += seq(10.0, 900.0, lambda t: house(t, held(t), zone(t, True, "b")))
    _state, decisions = run(steps, w9(config))
    assert all(heats(d) for d in decisions)
    assert all(d.mode is ControlMode.HEATING for d in decisions)
    assert all(Reason.DEMAND in d.reasons and ONLY not in d.reasons for d in decisions)
    assert {told(d) for d in decisions} == {(None, True, True)}


@PATHS
@pytest.mark.parametrize("after", [20.0, 60.0, 130.0, 900.0])
@pytest.mark.parametrize("who", ["held_room", "other_room"])
def test_a_room_that_wants_heat_again_gets_it_in_the_same_step(
    config, after: float, who: str
) -> None:
    """A room turns cold during a hold — the held one, whose valve VT then opens, so the hold is
    gone, or another: the boiler heats at that very step, in the two minutes or after them."""
    steps = [burn(0.0), *seq(10.0, after, alone)]
    t = after + 10.0
    if who == "held_room":
        again = house(t, zone(t), zone(t, False, "b"), flame=after < HOLD_S)
    else:
        again = house(t, held(t), zone(t, True, "b"), flame=after < HOLD_S)
    _state, decisions = run([*steps, again], w9(config))
    assert heats(decisions[-1])
    assert decisions[-1].mode is ControlMode.HEATING
    assert Reason.DEMAND in decisions[-1].reasons
    assert told(decisions[-1]) == (None, True, True)


@PATHS
def test_the_off_has_a_hold_of_its_own_after_a_real_call_in_between(config) -> None:
    """A room calls for a minute in the middle of the hold: the next two minutes count from the end
    of that call, not from the first time only held valves were left."""
    steps = [burn(0.0), *seq(10.0, 100.0, alone)]
    steps += seq(110.0, 160.0, lambda t: house(t, held(t), zone(t, True, "b")))
    steps += seq(170.0, 600.0, alone)
    _state, decisions = run(steps, w9(config))
    lit = [one.now for one, d in zip(steps, decisions, strict=True) if heats(d)]
    assert max(lit) == 170.0 + HOLD_S - 10.0
    assert len(lit) == len([one for one in steps if one.now <= max(lit)])


@PATHS
@pytest.mark.parametrize("helper", [True, False])
def test_with_a_room_not_known_heating_follows_vt_as_today(config, helper: bool) -> None:
    """A room has gone silent for long: it may be the one VT calls for, so VT's helper is believed
    and no cold room is left out for a held valve."""
    steps = [burn(0.0)]
    steps += seq(10.0, 1500.0, lambda t: house(t, held(t), unknown(), vt_heat=helper))
    _state, decisions = run(steps, w9(config))
    plain = [
        replace(one, zones=tuple(replace(z, valve_held=False) for z in one.zones)) for one in steps
    ]
    _state, today = run(plain, config)
    assert [d.command for d in decisions] == [d.command for d in today]
    assert heats(decisions[-1]) is helper
    assert all(ONLY not in d.reasons and d.held is None for d in decisions)


@PATHS
def test_a_room_that_called_as_it_fell_silent_still_counts_as_calling(config) -> None:
    """A cold room's thermostat drops out of VT for a minute: its last word, "heat", stands for it,
    and a valve held elsewhere does not turn that into "nobody calls"."""
    steps = [burn(0.0), house(10.0, held(10.0), zone(10.0, True, "b"))]
    steps += seq(20.0, 80.0, lambda t: house(t, held(t), unknown()))
    _state, decisions = run(steps, w9(config))
    assert all(heats(d) for d in decisions)
    assert all(d.held is None for d in decisions)


# --- VT's own word (R17, R18) --------------------------------------------------------------------


@PATHS
@pytest.mark.parametrize(
    ("helper", "would", "reason"),
    [
        (True, None, ONLY),
        (True, True, ONLY),
        (False, True, ONLY),  # VT obeyed the plugin's "no"; its thresholds still say yes
        (False, False, Reason.NO_DEMAND),
        (False, None, Reason.NO_DEMAND),
    ],
)
def test_the_reason_is_the_held_valves_only_where_vt_would_call(
    config, helper: bool, would: bool | None, reason: str
) -> None:
    """Nobody calls and a valve is held. Where VT itself would not call, the owner reads VT's own
    "nobody calls"; where it would, the reason why no heat comes. Off either way."""
    words = {"vt_heat": helper, "vt_would_call": would, "rooms_decide": True, "flame": False}
    _state, decisions = run(seq(0.0, 60.0, lambda t: alone(t, **words)), w9(config))
    for decision in decisions:
        assert off(decision)
        assert reason in decision.reasons
        assert ({ONLY, Reason.NO_DEMAND} - {reason}).isdisjoint(decision.reasons)
        assert told(decision) == (ONLY, False, False)


@PATHS
def test_vts_decision_not_known_is_not_turned_into_held_valves(config) -> None:
    """VT's helper reads "unavailable": what the plugin does then is as today, with no start."""
    steps = seq(0.0, 900.0, lambda t: alone(t, vt_heat=None, flame=False))
    _state, decisions = run(steps, w9(config))
    plain = [
        replace(one, zones=tuple(replace(z, valve_held=False) for z in one.zones)) for one in steps
    ]
    _state, today = run(plain, config)
    assert [heats(d) for d in decisions] == [heats(d) for d in today]


# --- circuits run by other automation ---------------------------------------------------------


@PATHS
@pytest.mark.parametrize("circuit", [TANK, PLAIN_TANK], ids=["own_way", "no_tick"])
def test_a_tank_that_asks_is_heated_beside_a_held_valve(config, circuit) -> None:
    """A tank run by other automation asks while only held valves are left: it gets its heat, and
    the rooms' own call goes on being told as held."""
    cfg = w9(config, other_automation=(circuit,))
    steps = [burn(0.0), *seq(10.0, 600.0, lambda t: alone(t, circuit_requests=TANK_ASKS))]
    _state, decisions = run(steps, cfg)
    assert all(heats(d) for d in decisions)
    assert all(d.mode is ControlMode.HEATING for d in decisions)
    assert all(Reason.CIRCUIT_ASKS in d.reasons for d in decisions[14:])
    _state, [idle] = run([alone(0.0, circuit_requests={"tank": False}, flame=False)], cfg)
    assert off(idle)


@PATHS
def test_a_held_room_does_not_ask_for_the_circuit_it_is_on(config) -> None:
    """A floor run by other automation asks through its room: with that room's valve only held
    open, the floor asks for nothing; once the room wants heat, it does."""
    cfg = w9(config, other_automation=(FLOOR_ROOMS,))
    _state, decisions = run(seq(0.0, 300.0, lambda t: alone(t, flame=False)), cfg)
    assert all(off(d) for d in decisions)
    assert all(Reason.CIRCUIT_ASKS not in d.reasons for d in decisions)
    _state, [asks] = run([house(0.0, zone(0.0), zone(0.0, False, "b"), vt_heat=False)], cfg)
    assert heats(asks)
    assert Reason.CIRCUIT_ASKS in asks.reasons


# --- "Who wins" ----------------------------------------------------------------------------------
# (id, the steps, what the house has besides, heats: True / False / None for no command, the mode,
# what "held" names, reasons in the last decision, reasons not in it). Each row sets held valves
# alone against one row of the plan's table above it.

UPPER = [
    ("control off", [alone(0.0, enabled=False)], {}, None, ControlMode.DISABLED, None, ()),
    (
        "a latch",
        [alone(0.0, hand_back_alarms=("pressure_low",))],
        {},
        None,
        ControlMode.HANDED_BACK,
        None,
        (),
    ),
    (
        "a blocker",
        [alone(0.0, blockers=("no_hand_back",))],
        {},
        None,
        ControlMode.NOT_ALLOWED,
        None,
        (),
    ),
    (
        "the boiler's fault",
        [alone(0.0, boiler_fault=True)],
        {},
        False,
        ControlMode.BOILER_FAULT,
        ...,
        (Reason.BOILER_FAULT,),
    ),
    (
        "Stopped",
        [
            house(
                0.0,
                held(0.0, heating_enabled=False, central_off=True),
                stopped_zone(0.0, "b"),
                vt_heat=False,
            )
        ],
        {},
        False,
        ControlMode.IDLE,
        ...,
        (),
    ),
    (
        "the limit of open valves",
        [alone(0.0, flame=False, openings=(guard_room("z", valve("z-v", 60.0, held=True)),))],
        {"valve_guard": GUARD},
        False,
        ControlMode.IDLE,
        "valves_too_closed",
        (),
    ),
    (
        "the lock",
        # A tank asks and whether its way is open cannot be read: a room that does not ask locks
        # nothing (R5).
        [
            alone(
                0.0,
                flame=False,
                openings=(guard_room("z", valve("z-v", 60.0, held=True)),),
                circuit_requests=TANK_ASKS,
                circuit_ways={"tank": None},
            )
        ],
        {"valve_guard": GUARD, "other_automation": (TANK_WAY,)},
        False,
        ControlMode.IDLE,
        "valves_not_known",
        (Reason.VALVES_NOT_KNOWN,),
    ),
    (
        "the outdoor cut-off",
        [alone(0.0, flame=False, outdoor_sensor=25.0)],
        {"outdoor_cutoff": CUT},
        False,
        ControlMode.IDLE,
        "outdoor_cutoff",
        (),
    ),
]


@PATHS
@pytest.mark.parametrize(
    ("steps", "extra", "expected", "mode", "holds", "has"),
    [row[1:] for row in UPPER],
    ids=[row[0] for row in UPPER],
)
def test_every_row_above_wins_and_is_the_one_named(
    config, steps, extra, expected, mode, holds, has
) -> None:
    """Only held valves are left and something stronger stands over them: the stronger one decides,
    is told and is named; the held valves are not."""
    _state, decisions = run(steps, w9(config, **extra))
    last = decisions[-1]
    if expected is None:
        assert last.command is None
    else:
        assert off(last)
    assert last.mode is mode
    assert ONLY not in last.reasons
    for reason in has:
        assert reason in last.reasons
    if holds is not ...:
        assert last.held == holds
    assert last.may_start is not True


@PATHS
def test_the_least_pause_stands_over_held_valves_and_hands_over_to_them(config) -> None:
    """Heating stops for held valves alone and the least pause of 5 minutes begins: "Heating held"
    names the pause while it runs and the held valves after it, and is on the whole time."""
    cfg = w9(config, least_pause=PauseConfig(True, 5))
    steps = [burn(0.0), *seq(10.0, 900.0, alone)]
    _state, decisions = run(steps, cfg)
    stop = next(i for i, d in enumerate(decisions) if off(d))
    assert steps[stop].now == 10.0 + HOLD_S
    for one, decision in zip(steps[stop + 1 :], decisions[stop + 1 :], strict=True):
        pausing = one.now < steps[stop].now + 5 * MIN
        assert off(decision)
        assert decision.held == ("least_pause" if pausing else ONLY), one.now
        assert decision.may_start is False
    assert all(d.held is not None for d in decisions[1:])


@PATHS
def test_the_least_pause_still_keeps_a_real_call_waiting_after_a_hold(config) -> None:
    """The boiler stopped for held valves alone; a room wants heat a minute later: it waits for the
    pause as after any stop, and gets its heat at the pause's end."""
    cfg = w9(config, least_pause=PauseConfig(True, 5))
    steps = [burn(0.0), *seq(10.0, 190.0, alone)]
    steps += seq(200.0, 600.0, lambda t: house(t, held(t), zone(t, True, "b"), flame=False))
    _state, decisions = run(steps, cfg)
    lit = [
        one.now for one, d in zip(steps, decisions, strict=True) if one.now >= 130.0 and heats(d)
    ]
    assert min(lit) == 130.0 + 5 * MIN
    assert len(lit) == len([one for one in steps if one.now >= 430.0])


@PATHS
def test_the_link_lost_writes_nothing_and_the_hold_is_told_after_it(config) -> None:
    """The boiler's interface goes silent during a hold: nothing is written, not even "off"; back
    again, the boiler is off."""
    steps = [alone(0.0, flame=False), alone(10.0, boiler_link=False), alone(20.0, flame=False)]
    _state, decisions = run(steps, w9(config))
    assert off(decisions[0])
    assert decisions[1].command is None
    assert off(decisions[2])
    assert decisions[2].held == ONLY


@PATHS
def test_a_relay_still_opening_and_a_held_valve_start_nothing(config) -> None:
    """The limit waits for a relay that has just come on, and nobody but a held valve calls."""
    openings = (guard_room("z", valve("z-v", 60.0, held=True)), guard_room("b", relay("b-r")))
    cfg = w9(config, valve_guard=GUARD)
    steps = seq(0.0, 600.0, lambda t: alone(t, flame=False, openings=openings))
    _state, decisions = run(steps, cfg)
    assert decisions[0].guard.status is GuardStatus.OPENING
    assert all(off(d) for d in decisions)
    assert decisions[-1].guard.status is GuardStatus.FREE
    assert decisions[-1].held == ONLY


@PATHS
def test_the_limit_stops_the_burn_no_later_than_the_hold_of_vts_off(config) -> None:
    """With the limit on, the held valve counts for nothing (R10), so the limit's two minutes run
    beside VT's: whichever is first ends the burn, and nothing starts again."""
    cfg = w9(config, valve_guard=GUARD)

    def quiet(t: float) -> ControlInputs:
        rooms = (
            guard_room("z", valve("z-v", 60.0, held=True)),
            guard_room("b", valve("b-v", 0.0)),
        )
        return alone(t, openings=rooms)

    steps = [burn(0.0), *seq(10.0, 900.0, quiet)]
    _state, decisions = run(steps, cfg)
    assert decisions[1].guard.sum_pct == pytest.approx(0.0)
    lit = [one.now for one, d in zip(steps, decisions, strict=True) if heats(d)]
    assert 0.0 < max(lit) < 10.0 + HOLD_S
    assert all(d.may_start is False for d in decisions[1:])
    assert all(d.held in (ONLY, "valves_too_closed") for d in decisions[1:])


# --- the recognition period -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("config", "kept"), [(WATER, KEPT_WATER), (RELAY, KEPT_RELAY)], ids=["water", "relay"]
)
@pytest.mark.parametrize("heating", [True, False])
def test_the_recognition_period_goes_on_as_without_a_hold(config, kept, heating: bool) -> None:
    """Home Assistant starts and a valve is still being closed from before: the command the last
    run left stands through the recognition period, the same one as with no valve held."""
    command = replace(kept, ch_enable=heating)

    def at(t: float, room: ZoneState) -> ControlInputs:
        rooms = (room, zone(t, False, "b"))
        return house(t, *rooms, blockers=(HA_STARTING,), restored_command=command)

    _s, decisions = run(seq(0.0, 300.0, lambda t: at(t, held(t))), w9(config))
    _s, plain = run(seq(0.0, 300.0, lambda t: at(t, zone(t, False))), config)
    assert [d.command for d in decisions] == [d.command for d in plain]
    assert {d.command for d in decisions} == {command}
    assert all(Reason.ZONES_RECOGNITION in d.reasons for d in decisions)
    assert all(ONLY not in d.reasons for d in decisions)


@pytest.mark.parametrize(
    ("config", "kept"), [(WATER, KEPT_WATER), (RELAY, KEPT_RELAY)], ids=["water", "relay"]
)
def test_a_kept_burn_ends_after_the_recognition_period_where_only_held_valves_call(
    config, kept
) -> None:
    """The burn kept over a restart has, once the rooms are recognised, nobody left but a held
    valve: it ends within the usual two minutes."""
    steps = seq(0.0, 290.0, lambda t: alone(t, blockers=(HA_STARTING,), restored_command=kept))
    steps += seq(300.0, 900.0, lambda t: alone(t, restored_command=kept))
    _s, decisions = run(steps, w9(config))
    lit = [one.now for one, d in zip(steps, decisions, strict=True) if heats(d)]
    assert 290.0 <= max(lit) <= 300.0 + HOLD_S
    assert off(decisions[-1])


# --- the water -----------------------------------------------------------------------------------


def test_a_held_room_claims_no_water() -> None:
    """For the choice of the boiler's water a held room is no caller; the others are."""
    zones = [held(0.0), zone(0.0, True, "b"), held(0.0, "c")]
    assert water_callers(zones, 0.0, None) == frozenset({"b"})


def test_the_floor_gets_its_own_water_while_a_radiators_valve_is_held() -> None:
    """A floor heats alone with its cooler water; the radiator held open for the pump does not
    bring the radiators' hotter water back."""
    rooms = (
        replace(own_room(0.0, "living"), valve_held=True),
        own_room(0.0, "bath"),
        own_room(0.0, "hall", False),
    )
    _state, [decision] = run([own_step(0.0, zones=rooms)], w9(FLOOR_CONFIG))
    assert heats(decision)
    assert setpoint(decision) == FLOOR_WATER
    warm = tuple(replace(z, valve_held=False) for z in rooms)
    _state, [both] = run([own_step(0.0, zones=warm)], w9(FLOOR_CONFIG))
    assert setpoint(both) is not None
    assert setpoint(both) > FLOOR_WATER


# --- what the decision tells the writer of valves ------------------------------------------------


@PATHS
def test_the_decision_names_the_rooms_and_the_circuits_that_ask(config) -> None:
    """The writer of valves needs the rooms' valves and whether a circuit asks; both are there with
    the option alone, without the limit of open valves."""
    cfg = w9(config, other_automation=(PLAIN_TANK,))
    _s, [asks] = run([alone(0.0, circuit_requests=TANK_ASKS)], cfg)
    assert {r.room_id for r in asks.rooms} == {"z", "b"}
    assert (asks.passing, asks.circuits_ask) == (False, True)
    _s, [none] = run([alone(0.0, circuit_requests={"tank": None})], cfg)
    assert none.circuits_ask is False


@PATHS
def test_a_tank_with_its_own_way_is_told_as_passing_under_the_limit(config) -> None:
    """With the limit on, a tank whose way is open takes the pump's water by itself."""
    cfg = w9(config, other_automation=(TANK,), valve_guard=GUARD)
    _s, [asks] = run([alone(0.0, circuit_requests=TANK_ASKS, flame=False)], cfg)
    assert asks.passing is True
    _s, [quiet] = run([alone(0.0, circuit_requests={"tank": False}, flame=False)], cfg)
    assert quiet.passing is False


# --- a day ------------------------------------------------------------------------------------


def a_day(seed: int, *, with_holds: bool) -> list[ControlInputs]:
    """A day at one step every 30 seconds: three rooms that call and stop by turns; as the last of
    them stops, its valve is held for up to 20 minutes, unless it calls again. VT's helper is on for
    any room that calls or is held, and now and then drops for a step. ``with_holds`` off: the same
    day with nothing held, VT's helper on for the rooms that call."""
    dice = random.Random(seed)
    calls = {"z": True, "b": False, "c": False}
    until = dict.fromkeys(calls, 0.0)
    hold: tuple[str, float] | None = None
    steps = []
    for i in range(2880):
        t = i * 30.0
        before = [r for r, on in calls.items() if on]
        for room in calls:
            if t >= until[room]:
                calls[room] = dice.random() < 0.35
                until[room] = t + dice.choice((120.0, 300.0, 900.0, 2400.0))
        if before and not any(calls.values()):
            hold = (before[0], t + dice.choice((300.0, 900.0, 1200.0)))
        if hold is not None and (t >= hold[1] or calls[hold[0]]):
            hold = None
        drop = dice.random() < 0.05
        held_now = hold[0] if hold is not None and with_holds else None
        zones = tuple(held(t, r) if r == held_now else zone(t, calls[r], r) for r in sorted(calls))
        helper = (any(calls.values()) or held_now is not None) and not drop
        steps.append(house(t, *zones, vt_heat=helper))
    return steps


def play_day(
    steps: list[ControlInputs], config: ControlConfig
) -> tuple[list[bool], list[ControlDecision]]:
    """The day with the burner following what it is told: whether it is asked to heat after each
    step, and the decisions."""
    state, lit, decisions, on = ControlState(), [], [], False
    for one in steps:
        state, decision = decide(state, replace(one, flame=on), config)
        if decision.command is not None:
            on = decision.command.ch_enable
        lit.append(on)
        decisions.append(decision)
    return lit, decisions


@PATHS
@pytest.mark.parametrize("seed", [1, 7])
def test_over_a_day_no_burn_begins_or_goes_on_for_held_valves_alone(config, seed: int) -> None:
    """A day of rooms that call and stop, with the last valve held each time: every burn begins with
    a room that calls and ends at most two minutes after the last one; each room that calls gets
    its heat at that step; and the boiler burns when it would with no valve held, no more often."""
    steps = a_day(seed, with_holds=True)
    lit, decisions = play_day(steps, w9(config))
    called_at = None
    only_held = starts = 0
    for i, (one, on) in enumerate(zip(steps, lit, strict=True)):
        calling = any(z.demand and not z.valve_held for z in one.zones)
        holding = any(z.valve_held for z in one.zones)
        started = on and not (i and lit[i - 1])
        if calling and one.vt_heat:
            called_at = one.now
            assert on, one.now
        elif calling:
            called_at = one.now if on else called_at
        if started:
            starts += 1
            assert calling, one.now
        if on and not calling:
            assert called_at is not None
            assert one.now - called_at < HOLD_S + 30.0, one.now
        if holding and not calling:
            only_held += 1
            assert decisions[i].held == ONLY
            assert decisions[i].heat_wanted is False
    assert only_held > 50  # the day did hold valves with nobody calling
    assert starts > 5
    plain, _decisions = play_day(a_day(seed, with_holds=False), config)
    assert lit == plain  # the boiler burns at the very steps it burns at with no valve held


@PATHS
def test_the_option_on_with_nothing_held_changes_no_command(config) -> None:
    """The option is on and no valve is ever held: the boiler gets, step by step, what it gets with
    the option off, for the same reasons."""
    steps = a_day(3, with_holds=False)
    with_option, decisions = play_day(steps, w9(config))
    without, plain = play_day(steps, config)
    assert with_option == without
    for one, other in zip(decisions, plain, strict=True):
        assert one.command == other.command
        assert (one.mode, one.reasons) == (other.mode, other.reasons)
        assert told(one) == told(other)


# --- wrong input --------------------------------------------------------------------------------


@PATHS
@pytest.mark.parametrize("junk", [float("nan"), float("inf"), float("-inf"), None])
def test_a_held_room_with_unusable_numbers_starts_nothing(config, junk: float | None) -> None:
    """The held room's readings are no usable numbers: it still does not call, and no step fails."""
    steps = seq(
        0.0,
        300.0,
        lambda t: house(
            t,
            held(t, valve_open=junk, on_percent=junk, temperature=junk, target=junk),
            zone(t, False, "b"),
            flame=False,
        ),
    )
    _state, decisions = run(steps, w9(config))
    assert all(off(d) for d in decisions)
    assert all(d.held == ONLY for d in decisions)


@PATHS
def test_a_house_with_no_rooms_is_no_house_of_held_valves(config) -> None:
    """No room is set at all: nothing is held, so the reason is never the held valves'."""
    _state, decisions = run([house(0.0, vt_heat=True, flame=False)], w9(config))
    assert ONLY not in decisions[-1].reasons
    assert decisions[-1].held != ONLY
