"""W61.13: the fixes after the control critique, at control's level (``core.controller.decide``;
``research/2026-12-31-plan-w61/fixes-1-control.md``, points 1 to 3, 5 and 6; the plan's R2 to R8,
R19, R20, "Who wins" and "Restart, unload, crash").

Written from the fixes' list and the plan, not from the code.

- 1. What the last burn was for, kept across a restart: the flag beside ``restored_command`` says
  whether the burn heated the rooms. The second circuit alone is a burn for the rooms though
  circuit 1's "heat" is off; a passing tank's is none though circuit 1's "heat" is on; a store
  without the flag is read as before.
- 2. A kept burn behind a mixing valve the plugin runs, its rooms not told yet.
- 3. Who asks once VT tells no more of a room.
- 4. VT's delay last told is the guard's opening time where VT tells none now.
- 6. The comfort correction stands still while the guard holds, a tank's burn too.

The name of the controller's input for the flag is given once, ``ROOMS_FIELD``.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    BoilerCommand,
    ControlConfig,
    ControlState,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus

from .test_controller_mixing import CONFIG as MIXED_HOUSE
from .test_controller_mixing import room as mixed_room
from .test_controller_mixing import step as mixed_step
from .test_controller_second_circuit import EMS_ESP, ESPHOME
from .test_controller_valve_guard_rooms import (
    first_heat,
    floor_alone,
    mixed_rooms,
    relay_step,
    times_to,
)
from .valve_guard_support import (
    GUARD,
    PATHS,
    TANK,
    WATER,
    WITH_KEPT,
    guard_room,
    heats,
    off,
    relay,
    relay_zone,
    run,
    seq,
    step,
    stopped_zone,
    valve,
    with_guard,
    zone,
)

# The controller's input that carries the flag of the last burn (``LastCommand.rooms``), beside
# ``restored_command``: ``True`` the rooms were heated, ``False`` they were not, ``None`` not known.
ROOMS_FIELD = "restored_rooms"
TANK_ASKS = {"tank": True}
TANK_QUIET = {"tank": False}
SECOND = pytest.mark.parametrize("house", [ESPHOME, EMS_ESP], ids=["esphome", "ems_esp"])
MIN = 60.0
HOUR = 3600.0


def kept_step(t: float, percent, kept: BoilerCommand | None, rooms, *, starting=True, **kw):
    """A step of a start: ``kept`` is what the last run left, ``rooms`` what it says of the rooms'
    burn; Home Assistant still starting (the recognition period) unless told not."""
    if starting:
        kw.setdefault("blockers", (HA_STARTING,))
    if rooms is not None:  # ``None`` is the input's default: no flag
        kw[ROOMS_FIELD] = rooms
    return step(t, percent, restored_command=kept, **kw)


def floor_kept(t: float, percent, kept, rooms, *, starting=True, **kw):
    """The same for a house whose floor is a second circuit: the floor's room calls alone."""
    if starting:
        kw.setdefault("blockers", (HA_STARTING,))
    if rooms is not None:  # ``None`` is the input's default: no flag
        kw[ROOMS_FIELD] = rooms
    return floor_alone(t, percent, restored_command=kept, **kw)


# --- 1. the second circuit alone is a burn for the rooms ----------------------------------------

# Circuit 1's command "off" (the second circuit alone heats): the flag is what says it was a burn.
SECOND_KEPT = BoilerCommand(False, 30.0)


@SECOND
@pytest.mark.parametrize(
    ("rooms", "goes_on"),
    [(True, True), (False, False), (None, False)],
    ids=["rooms_heated", "rooms_not_heated", "flag_missing"],
)
def test_the_second_circuits_kept_heat_goes_on_between_y_and_x_after_a_restart(
    house, rooms, goes_on
) -> None:
    """R6: the floor alone heated, circuit 1's command was "off". With the flag saying the rooms
    were heated, a sum of 40 is a burn: the circuit stays enabled through the recognition period and
    after it. With the flag saying they were not, or with none (an old store), circuit 1's command
    decides, as before: after the period 40 is held."""
    house = replace(house, valve_guard=GUARD)
    steps = seq(0.0, 590.0, lambda t: floor_kept(t, 40.0, SECOND_KEPT, rooms))
    steps += seq(600.0, 900.0, lambda t: floor_kept(t, 40.0, SECOND_KEPT, rooms, starting=False))
    _state, decisions = run(steps, house)
    last = decisions[-1]
    assert last.second is not None
    assert last.second.boiler is goes_on
    if goes_on:
        assert all(d.second is not None and d.second.boiler for d in decisions[61:])
        assert last.guard.status is GuardStatus.FREE
    else:
        assert last.guard.status is GuardStatus.HELD
        assert Reason.VALVES_TOO_CLOSED in last.reasons


@SECOND
@pytest.mark.parametrize("rooms", [True, None], ids=["rooms_heated", "flag_missing"])
def test_the_second_circuits_kept_heat_is_judged_by_the_valves_once_they_are_read(
    house, rooms
) -> None:
    """R6: not read yet counts 0 but begins no wait; then open, between Y and X (nothing stops),
    and shut: after W the circuit goes off. With the flag missing and circuit 1 "off", none of it
    is a burn: the circuit is never enabled."""
    house = replace(house, valve_guard=GUARD)

    def percent(t: float):
        if t < 300.0:
            return None
        if t < 600.0:
            return 80.0
        return 40.0 if t < 900.0 else 10.0

    steps = [
        floor_kept(t, percent(t), SECOND_KEPT, rooms, starting=t < 600.0)
        for t in (float(i) for i in range(0, 1300, 10))
    ]
    _state, decisions = run(steps, house)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    if rooms is None:
        assert not any(d.second is not None and d.second.boiler for d in decisions[:30])
        return
    assert all(by_time[float(t)].second.boiler for t in range(600, 900, 10))  # 40 stops nothing
    assert by_time[1010.0].second.boiler is True  # below Y for under W
    assert by_time[1030.0].second.boiler is False
    assert Reason.VALVES_TOO_CLOSED in by_time[1030.0].reasons


@SECOND
def test_the_second_circuits_kept_heat_with_the_rooms_flag_false_is_no_burn_even_where_on(
    house,
) -> None:
    """A mixed-up store: circuit 1's "heat" kept on, the flag saying the rooms were not heated (a
    tank's burn), and no tank in the house: nothing is a burn for the rooms at 40."""
    house = replace(house, valve_guard=GUARD)
    kept = BoilerCommand(True, 45.0)
    steps = seq(0.0, 590.0, lambda t: floor_kept(t, 40.0, kept, False))
    steps += [floor_kept(600.0, 40.0, kept, False, starting=False)]
    _state, decisions = run(steps, house)
    assert decisions[-1].second is not None
    assert decisions[-1].second.boiler is False


@PATHS
def test_a_kept_off_with_a_flag_that_says_rooms_is_no_burn_in_a_house_with_no_second_circuit(
    config,
) -> None:
    """Contradictory store: "off" kept, the flag saying the rooms were heated, in a house where
    only circuit 1 exists. Nothing is written as "heat" from it, in the period or after it, and
    at 40 the boiler does not start: a start needs X."""
    kept = BoilerCommand(False, 30.0) if config is WATER else BoilerCommand(False, None)
    steps = seq(0.0, 590.0, lambda t: kept_step(t, 40.0, kept, True))
    steps += seq(600.0, 900.0, lambda t: kept_step(t, 40.0, kept, True, starting=False))
    _state, decisions = run(steps, config)
    assert not any(heats(d) for d in decisions)
    assert decisions[-1].guard.status is GuardStatus.HELD


@PATHS
def test_a_store_without_the_flag_and_with_off_kept_starts_nothing_at_40(config) -> None:
    """A store from before the flag (a wrong one is read as none, ``parse_last_command``): circuit
    1's command decides, as before — "off" kept, at 40 nothing starts, in the period or after."""
    off_kept = BoilerCommand(False, 30.0 if config is WATER else None)
    steps = seq(0.0, 590.0, lambda t: kept_step(t, 40.0, off_kept, None))
    steps += [kept_step(600.0, 40.0, off_kept, None, starting=False)]
    _state, decisions = run(steps, config)
    assert off(decisions[-1])
    assert not any(heats(d) for d in decisions)


# --- 1. a passing tank's kept heat is no burn for the rooms -------------------------------------


def tank_start(t: float, percent: float, kept, rooms, **kw):
    return kept_step(t, percent, kept, rooms, circuit_requests=TANK_ASKS, **kw)


@WITH_KEPT
@pytest.mark.parametrize("percent", [0.0, 30.0, 60.0])
def test_a_tanks_kept_heat_is_no_burn_for_the_rooms_and_the_boiler_stops_with_the_tank(
    config, kept, percent
) -> None:
    """R3, R8: the tank alone heated (flag False). Rooms at 0 or 30 of 50: the guard holds them,
    "Heating held" stays on, and the tank's heat goes on while it asks; once the tank stops the
    boiler stops. At 60 the rooms may start (X is met) and then heat on their own."""
    cfg = replace(config, other_automation=(TANK,))
    steps = seq(0.0, 590.0, lambda t: tank_start(t, percent, kept, False))
    steps += seq(600.0, 700.0, lambda t: tank_start(t, percent, kept, False, starting=False))
    quiet = [
        step(t, percent, circuit_requests=TANK_QUIET, restored_command=kept, **{ROOMS_FIELD: False})
        for t in (float(i) for i in range(710, 900, 10))
    ]
    state, decisions = run([*steps, *quiet], cfg)
    asking = decisions[: len(steps)]
    after = decisions[len(steps) :]
    assert all(heats(d) for d in asking)  # the tank's (or at 60 the rooms') heat goes on
    if percent < 50.0:
        assert asking[-1].guard.status is GuardStatus.HELD
        assert asking[-1].held is not None
        assert asking[-1].may_start is False
        assert all(off(d) for d in after)
        assert state.heats_rooms is False
        assert Reason.VALVES_TOO_CLOSED in after[-1].reasons
    else:
        assert asking[-1].guard.status is GuardStatus.FREE
        assert all(heats(d) for d in after)
        assert state.heats_rooms is True


@WITH_KEPT
def test_a_tanks_kept_heat_is_no_burn_in_the_recognition_period_either(config, kept) -> None:
    """The recognition period's own flag: kept "heat" for the tank (flag False), rooms at 30: the
    period keeps the "heat" while the tank asks, and the rooms are held, not burning."""
    cfg = replace(config, other_automation=(TANK,))
    state, [first] = run([tank_start(0.0, 30.0, kept, False)], cfg)
    assert first.command == kept
    assert state.heats_rooms is False
    tank_stops = [
        kept_step(10.0, 30.0, kept, False, circuit_requests=TANK_QUIET),
        kept_step(20.0, 30.0, kept, False, circuit_requests=TANK_QUIET),
    ]
    _state, decisions = run(tank_stops, cfg, state)
    assert all(off(d) for d in decisions)
    assert Reason.VALVES_TOO_CLOSED in decisions[-1].reasons


@WITH_KEPT
@pytest.mark.parametrize("rooms", [True, None], ids=["rooms_heated", "flag_missing"])
def test_a_kept_heat_of_the_rooms_goes_on_at_30_when_a_tank_stops(config, kept, rooms) -> None:
    """A burn for the rooms beside a tank (flag True), or an old store with no flag and "heat"
    kept: the rooms' burn goes on between Y and X after the tank stops — as before."""
    cfg = replace(config, other_automation=(TANK,))
    steps = seq(0.0, 100.0, lambda t: tank_start(t, 30.0, kept, rooms))
    steps += [kept_step(110.0, 30.0, kept, rooms, circuit_requests=TANK_QUIET)]
    steps += [kept_step(120.0, 30.0, kept, rooms, circuit_requests=TANK_QUIET)]
    state, decisions = run(steps, cfg)
    assert all(heats(d) for d in decisions)
    assert state.heats_rooms is True


@pytest.mark.parametrize(
    ("kept_heat", "rooms", "expected"),
    [
        (True, True, True),
        (True, False, False),
        (True, None, True),
        (False, True, False),
        (False, False, False),
        (False, None, False),
    ],
)
def test_the_recognition_periods_own_flag_follows_what_the_last_burn_was_for(
    kept_heat, rooms, expected
) -> None:
    """``ControlState.heats_rooms`` after the first step of a start is the stored flag where heat
    was kept (not known: the rooms'), and false where the kept command is "off": no burn, no rooms
    in it (a tank with its own way asks, rooms at 30)."""
    cfg = replace(WATER, other_automation=(TANK,))
    kept = BoilerCommand(kept_heat, 45.0 if kept_heat else 30.0)
    state, _ = run([tank_start(0.0, 30.0, kept, rooms)], cfg)
    assert state.heats_rooms is expected


# --- 2. a kept burn behind a mixing valve the plugin runs ---------------------------------------

MIXED = replace(MIXED_HOUSE, valve_guard=GUARD)
FLOOR_SAFE = frozenset({"floor"})
HEAT_KEPT = BoilerCommand(True, 45.0)


def floor_gone(t: float, how: str):
    """The floor's room as VT tells it: not started yet (reloading), not there at all, told and
    satisfied."""
    if how == "not_started":
        return ZoneState("bath", heating_enabled=False, started=False, reported_at=t)
    if how == "quiet":
        return mixed_room(t, "bath", False)
    return None


def mixed_start(t: float, how: str, *, kept=HEAT_KEPT, rooms=None, starting=True, **kw):
    """A start: the living room calls at 10 %, the floor's valve reads 80 %, the floor's rooms are
    not told by VT (``how``)."""
    zones = [mixed_room(t, "living", True)]
    floor = floor_gone(t, how)
    if floor is not None:
        zones.append(floor)
    if starting:
        kw.setdefault("blockers", (HA_STARTING,))
    if rooms is not None:  # ``None`` is the input's default: no flag
        kw[ROOMS_FIELD] = rooms
    return mixed_step(
        t,
        zones=tuple(zones),
        openings=mixed_rooms(10.0, 80.0),
        restored_command=kept,
        **kw,
    )


def test_a_kept_burn_behind_a_mixing_valve_goes_on_while_its_rooms_are_not_told() -> None:
    """Finding 3: after a restart VT has started none of the floor's rooms for longer than W (and
    over the first ten minutes). The burn was kept: the floor's 80 % counts as an open way, the
    sum is 90, and nothing stops — where it counted 0, 10 % was below Y and the burn stopped at W.
    Only for ten minutes (W61.13, the second look, point 1: ``test_controller_valve_guard_look2``
    holds what comes after)."""
    how = "not_started"
    steps = seq(0.0, 590.0, lambda t: mixed_start(t, how))
    _state, decisions = run(steps, MIXED)
    assert all(d.command == HEAT_KEPT for d in decisions)
    assert decisions[-1].guard.sum_pct == pytest.approx(90.0)
    assert all(d.guard.status is not GuardStatus.HELD for d in decisions)


def test_a_kept_burn_behind_a_mixing_valve_closed_for_safety_stops_at_the_wait() -> None:
    """The circuit closed for safety counts 0, whether or not its rooms are told: the living
    room's 10 % is below Y and the kept burn is turned off after W."""
    steps = seq(0.0, 300.0, lambda t: mixed_start(t, "not_started", mixing_closed=FLOOR_SAFE))
    _state, decisions = run(steps, MIXED)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert by_time[100.0].command == HEAT_KEPT
    assert decisions[-1].guard.sum_pct == pytest.approx(10.0)
    assert off(decisions[-1])
    assert Reason.VALVES_TOO_CLOSED in decisions[-1].reasons


def test_a_kept_burn_behind_a_mixing_valve_whose_room_is_told_and_not_asking_counts_0() -> None:
    """Once one of the circuit's rooms is known, the valve counts as now: its room is told and
    satisfied, so no water is wanted through it: 0, and the burn stops at W."""
    steps = seq(0.0, 300.0, lambda t: mixed_start(t, "quiet"))
    _state, decisions = run(steps, MIXED)
    assert decisions[-1].guard.sum_pct == pytest.approx(10.0)
    assert off(decisions[-1])


@pytest.mark.parametrize("rooms", [False, None], ids=["rooms_not_heated", "flag_missing"])
@pytest.mark.parametrize("how", ["not_started", "absent"])
def test_with_no_burn_kept_a_mixing_valve_behind_rooms_not_told_is_as_before(how, rooms) -> None:
    """No burn kept ("off"): the rule is for a burn only. The floor's rooms are not told, the living
    room at 10 %: no start, the guard holds — as it did."""
    off_kept = BoilerCommand(False, 30.0)
    steps = seq(0.0, 590.0, lambda t: mixed_start(t, how, kept=off_kept, rooms=rooms))
    steps += [mixed_start(600.0, how, kept=off_kept, rooms=rooms, starting=False)]
    _state, decisions = run(steps, MIXED)
    assert not any(heats(d) for d in decisions)
    assert decisions[-1].guard.status is GuardStatus.HELD
    assert decisions[-1].guard.sum_pct == pytest.approx(10.0)


def test_a_burn_running_on_its_own_stops_when_the_floors_rooms_stay_silent_for_half_an_hour() -> (
    None
):
    """A burn that began with both circuits told, then VT tells nothing of the floor's rooms for
    half an hour (a reload that hangs): the floor's 80 % counts as open for ten minutes after VT
    last told one of them (and while its last call's hold lasts), not for ever — a room with a
    dead device is never started, and its open valve would keep the boiler on with the mixing
    valve closed (W61.13, the second look, point 1)."""
    told = [mixed_step(float(t), openings=mixed_rooms(10.0, 80.0)) for t in range(0, 70, 10)]
    gone = [
        mixed_step(
            float(t),
            zones=(
                mixed_room(float(t), "living", True),
                ZoneState("bath", heating_enabled=False, started=False, reported_at=float(t)),
            ),
            openings=mixed_rooms(10.0, 80.0),
        )
        for t in range(70, 1800, 10)
    ]
    steps = [*told, *gone]
    _state, decisions = run(steps, MIXED)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert all(heats(d) for t, d in by_time.items() if t <= 650.0)
    assert off(decisions[-1])
    assert decisions[-1].guard.status is GuardStatus.HELD
    assert Reason.VALVES_TOO_CLOSED in decisions[-1].reasons


# --- 3. who asks, once VT tells no more ---------------------------------------------------------

LAST_TOLD_AT = 100.0


def told_room(t: float, how: str) -> ZoneState:
    """The room as VT last told it: asking, in its mode off, or held off by "Stopped"."""
    if how == "asking":
        return zone(t, True)
    if how == "off":
        return zone(t, False, heating_enabled=False)
    return stopped_zone(t)


def reloading_zone(t: float, heating_enabled, *, central_off=False) -> ZoneState:
    """The room VT tells no more: its thermostat not started, with what the link still gives."""
    return ZoneState(
        "z", heating_enabled=heating_enabled, started=False, central_off=central_off, reported_at=t
    )


ROOM_KINDS = {
    "dead_valve": lambda: (guard_room("z", valve("z-v", None)),),
    "plain_head": lambda: (guard_room("z", tells=False),),
}


def lock_after(how, heating_enabled, seconds, kind, *, central_off=False):
    """The guard's status and the rooms it locks for, ``seconds`` after the room was last told."""
    openings = ROOM_KINDS[kind]()
    steps = [step(float(t), None, zones=(told_room(float(t), how),), openings=openings)
             for t in range(0, int(LAST_TOLD_AT) + 10, 10)]  # fmt: skip
    end = LAST_TOLD_AT + seconds
    steps += [
        step(
            float(t),
            None,
            zones=(reloading_zone(float(t), heating_enabled, central_off=central_off),),
            openings=openings,
            vt_heat=False,
        )
        for t in range(int(LAST_TOLD_AT) + 10, int(end) + 10, 10)
    ]
    _state, decisions = run(steps, WATER)
    return decisions[-1].guard


@pytest.mark.parametrize("kind", ROOM_KINDS)
@pytest.mark.parametrize("heating_enabled", [None, True, False])
@pytest.mark.parametrize("how", ["asking", "off", "stopped"])
@pytest.mark.parametrize("seconds", [9 * MIN, 10 * MIN])
def test_up_to_ten_minutes_after_it_last_told_a_room_asks_as_it_last_told(
    kind, heating_enabled, how, seconds
) -> None:
    """Point 3: VT tells nothing of the room for 9 or 10 minutes, whatever its thermostat shows
    now (no thermostat, a heating mode, a mode that does not heat): what it told last stands — a
    room that asked keeps the lock, one that did not is no lock."""
    guard = lock_after(how, heating_enabled, seconds, kind)
    if how == "asking":
        assert guard.status is GuardStatus.LOCKED
        assert guard.lock_rooms == ("z",)
    else:
        assert guard.status is GuardStatus.HELD
        assert guard.lock_rooms == ()


@pytest.mark.parametrize("kind", ROOM_KINDS)
@pytest.mark.parametrize("heating_enabled", [None, True, False])
@pytest.mark.parametrize("how", ["asking", "off", "stopped"])
@pytest.mark.parametrize("seconds", [11 * MIN, HOUR])
def test_after_ten_minutes_a_room_asks_only_where_its_thermostat_is_there_in_a_heating_mode(
    kind, heating_enabled, how, seconds
) -> None:
    """Point 3: later than 10 minutes a room VT tells no more asks only where its thermostat is
    there in a heating mode (``heating_enabled`` true): none held any more (``None``) or one in
    a mode that does not heat does not — whatever it last told. So VT off for an hour leaves no
    lock; a thermostat that is there and heats does."""
    guard = lock_after(how, heating_enabled, seconds, kind)
    if heating_enabled is True:
        assert guard.status is GuardStatus.LOCKED
        assert guard.lock_rooms == ("z",)
    else:
        assert guard.status is GuardStatus.HELD
        assert guard.lock_rooms == ()


@pytest.mark.parametrize("seconds", [11 * MIN, HOUR])
@pytest.mark.parametrize("how", ["asking", "stopped"])
def test_after_ten_minutes_a_room_held_by_vts_stopped_asks_nothing(seconds, how) -> None:
    """VT's "Stopped" shows on the room it no longer tells: even with a heating mode, no ask."""
    guard = lock_after(how, True, seconds, "dead_valve", central_off=True)
    assert guard.status is GuardStatus.HELD
    assert guard.lock_rooms == ()


@pytest.mark.parametrize("seconds", [5 * MIN, 9 * MIN, 11 * MIN, HOUR])
@pytest.mark.parametrize("heating_enabled", [None, True, False])
@pytest.mark.parametrize("how", ["asking", "off"])
def test_a_valve_that_can_be_read_is_never_a_lock_whoever_asks(
    seconds, heating_enabled, how
) -> None:
    """A valve in percent that reads: nothing to lock for, asking or not, told or not."""
    steps = [step(float(t), 0.0, zones=(told_room(float(t), how),)) for t in range(0, 110, 10)]
    end = LAST_TOLD_AT + seconds
    steps += [
        step(float(t), 0.0, zones=(reloading_zone(float(t), heating_enabled),), vt_heat=False)
        for t in range(110, int(end) + 10, 10)
    ]
    _state, decisions = run(steps, WATER)
    assert {d.guard.status for d in decisions} == {GuardStatus.HELD}
    assert decisions[-1].guard.lock_rooms == ()


@pytest.mark.parametrize("kind", ROOM_KINDS)
@pytest.mark.parametrize("heating_enabled", [None, True, False])
@pytest.mark.parametrize("central_off", [False, True])
def test_a_room_never_told_in_this_run_is_asked_about_as_before(
    kind, heating_enabled, central_off
) -> None:
    """Never told since the start (a dead device): ten minutes after the start it asks, unless its
    last known mode or VT's "Stopped" says no — and not before. An hour later the same."""
    openings = ROOM_KINDS[kind]()

    def at(seconds: float):
        steps = [
            step(
                float(t),
                None,
                zones=(reloading_zone(float(t), heating_enabled, central_off=central_off),),
                openings=openings,
                vt_heat=False,
            )
            for t in range(0, int(seconds) + 10, 10)
        ]
        return run(steps, WATER)[1][-1].guard

    asks = heating_enabled is not False and not central_off
    assert at(300.0).status is GuardStatus.HELD  # nothing settled yet
    assert at(900.0).status is (GuardStatus.LOCKED if asks else GuardStatus.HELD)
    assert at(HOUR).status is (GuardStatus.LOCKED if asks else GuardStatus.HELD)


def test_a_room_told_again_after_a_long_silence_asks_as_it_tells() -> None:
    """The room comes back after an hour: told and asking, it is the lock's; told and satisfied, it
    is not — VT's own words, not the silence's."""
    silent = seq(
        110.0, 3700.0, lambda t: step(t, None, zones=(reloading_zone(t, None),), vt_heat=False)
    )
    first = [step(float(t), None) for t in range(0, 110, 10)]
    for calls, status in ((True, GuardStatus.LOCKED), (False, GuardStatus.HELD)):
        back = step(3710.0, None, calls=calls)
        _state, decisions = run([*first, *silent, back], WATER)
        assert decisions[-2].guard.status is GuardStatus.HELD
        assert decisions[-1].guard.status is status


# --- 6. the comfort correction stands still while the guard holds --------------------------------

CORRECTION = ControlConfig(
    curve=WATER.curve, ramp_k_per_min=None, decision_interval_s=60.0, comfort_correction=True
)


def short_room(t: float) -> ZoneState:
    """A room short by a kelvin with its valve fully open, as the correction rises for."""
    return zone(t, temperature=19.0, valve_open=1.0)


def correction_after(config: ControlConfig, percent: float, *, tank: bool) -> float:
    state = ControlState()
    t = 0.0
    while t <= 2 * HOUR:
        kw = {"circuit_requests": TANK_ASKS} if tank else {}
        inputs = step(t, percent, zones=(short_room(t),), flame=True, **kw)
        state, _ = decide(state, inputs, config)
        t += 10.0
    return state.correction


def test_the_comfort_correction_is_frozen_while_the_guard_holds_through_a_tanks_burn() -> None:
    """Finding 9: rooms short and fully open for two hours, the rooms' valves at 30 of 50 (the guard
    holds them) while a tank with its own way burns the boiler: the correction does not rise — it
    would be raised for heat the rooms never got. Without the guard, and with the valves at X, it
    rises: the scenario does raise it."""
    held = replace(CORRECTION, valve_guard=GUARD, other_automation=(TANK,))
    assert correction_after(held, 30.0, tank=True) == 0.0
    free = replace(CORRECTION, valve_guard=GUARD, other_automation=(TANK,))
    assert correction_after(free, 60.0, tank=True) > 0.0
    assert correction_after(CORRECTION, 60.0, tank=False) > 0.0


def test_the_comfort_correction_is_frozen_while_the_guard_holds_with_no_burn_at_all() -> None:
    held = replace(CORRECTION, valve_guard=GUARD)
    assert correction_after(held, 30.0, tank=False) == 0.0


# --- the gaps the critique named: a relay still opening beside a passing tank ---------------------


def relay_room_step(t: float, *, on_since: float, **kw):
    """One relay room calling, its relay on since ``on_since``; the tank asks as told."""
    return step(
        t,
        openings=(guard_room("z", relay("z-r", True, on_since)),),
        zones=(relay_zone(t),),
        **kw,
    )


@PATHS
def test_a_relay_still_opening_beside_a_passing_tank_holds_the_rooms_and_the_tank_heats(
    config,
) -> None:
    """R8, R12: the rooms' relay is on for a minute of its 3 (the guard says "opening"), the tank
    with its own way asks: the boiler heats for the tank, the rooms are no burn."""
    cfg = replace(config, other_automation=(TANK,))
    state, [decision] = run([relay_room_step(60.0, on_since=0.0, circuit_requests=TANK_ASKS)], cfg)
    assert heats(decision)
    assert decision.guard.status is GuardStatus.OPENING
    assert state.heats_rooms is False


def test_a_relay_still_opening_ends_the_mixed_circuits_claim_on_the_water() -> None:
    """R8, "Which openings count": the floor's relay is still opening, a passing tank heats: the
    floor's circuit claims none of the boiler's water and asks it for nothing."""
    tank = replace(TANK, needed=30.0)
    house = replace(MIXED, other_automation=(tank,))
    openings = (
        guard_room("living", valve("l-v", 0.0)),
        guard_room("bath", relay("b-r", True, 0.0), circuit="floor"),
    )
    one = mixed_step(60.0, living=False, openings=openings, circuit_requests=TANK_ASKS)
    _state, [decision] = run([one], house)
    assert heats(decision)
    assert decision.guard.status is GuardStatus.OPENING
    [floor] = decision.mixing
    assert floor.claims is False
    assert floor.need is None


@WITH_KEPT
def test_a_tanks_kept_heat_goes_off_in_the_recognition_period_once_the_tank_stops(
    config, kept
) -> None:
    """R8, R12: the kept "heat" was the tank's (flag False); the rooms' relay is still opening.
    While the tank asks the heat goes on; once it stops, it is no burn the rooms' relay may keep
    on: off, with the guard's reason, and it stays off to the period's end."""
    cfg = replace(config, other_automation=(TANK,))

    def kept_relay(t: float, asks: bool):
        return kept_step(
            t,
            None,
            kept,
            False,
            openings=(guard_room("z", relay("z-r", True, 0.0)),),
            zones=(relay_zone(t),),
            circuit_requests={"tank": asks},
        )

    steps = [kept_relay(0.0, True), kept_relay(10.0, True), kept_relay(20.0, False)]
    steps += seq(30.0, 100.0, lambda t: kept_relay(t, False))
    _state, decisions = run(steps, cfg)
    assert decisions[0].command == kept
    assert decisions[1].command == kept
    assert off(decisions[2])
    assert all(off(d) for d in decisions[2:])
    assert decisions[-1].guard.status is GuardStatus.OPENING
    assert Reason.VALVES_OPENING in decisions[2].reasons


@WITH_KEPT
def test_a_kept_heat_with_no_flag_is_a_burn_a_relay_opening_does_not_stop(config, kept) -> None:
    """The same with an old store (no flag): "heat" kept is a burn for the rooms, as before; a relay
    that is still opening stops nothing of a burn."""
    cfg = replace(config, other_automation=(TANK,))

    def kept_relay(t: float, asks: bool):
        return kept_step(
            t,
            None,
            kept,
            None,
            openings=(guard_room("z", relay("z-r", True, 0.0)),),
            zones=(relay_zone(t),),
            circuit_requests={"tank": asks},
        )

    steps = [kept_relay(0.0, True), kept_relay(10.0, False), kept_relay(20.0, False)]
    _state, decisions = run(steps, cfg)
    assert all(d.command == kept for d in decisions)


# --- 4. VT's delay last told is the guard's opening time, where VT tells none now -----------------
# The input ``vt_delay_told_s`` carries it; ``vt_delay_s`` (VT's delay now, for I23 and the rest)
# stays None while VT holds no thermostat.


@PATHS
@pytest.mark.parametrize(
    ("told", "own_min", "expected"),
    [
        (120.0, 0, 120.0),  # the field at 0: the delay last told is the time
        (120.0, 3, 180.0),  # the field's 3 minutes are the longer
        (240.0, 3, 240.0),  # the delay last told is the longer
        (300.0, 3, 300.0),
        (900.0, 3, 300.0),  # at most 5 minutes of it count
        (900.0, 8, 480.0),  # the field above 5 minutes counts whole
    ],
)
def test_the_delay_last_told_counts_with_the_field_while_vt_tells_none_now(
    config, told, own_min, expected
) -> None:
    """R2: VT holds no thermostat (its delay now: none), the delay last told counts as VT's: the
    relay's start comes at the longer of it (at most 5 minutes) and the field."""
    cfg = with_guard(config, opening_min=own_min)
    steps = [relay_step(t, 0.0, vt_delay_s=None, vt_delay_told_s=told) for t in times_to(expected)]
    assert first_heat(steps, cfg) == expected


@PATHS
def test_the_delay_vt_tells_now_goes_before_the_one_last_told(config) -> None:
    """Both given: the delay told now counts with the field; the older one is not looked at."""
    steps = [relay_step(t, 0.0, vt_delay_s=120.0, vt_delay_told_s=300.0) for t in times_to(180.0)]
    assert first_heat(steps, config) == 180.0  # the field's 3 minutes are the longer
    zero = with_guard(config, opening_min=0)
    steps = [relay_step(t, 0.0, vt_delay_s=120.0, vt_delay_told_s=300.0) for t in times_to(120.0)]
    assert first_heat(steps, zero) == 120.0  # not the 300 s told before


@PATHS
@pytest.mark.parametrize(
    "told", [None, 0.0, -30.0, float("nan"), float("inf"), "120", True], ids=repr
)
def test_a_delay_last_told_that_is_no_usable_number_leaves_the_field(config, told) -> None:
    """Wrong input: none, 0, negative, NaN, infinite, a text or a flag is no time: T is the field's
    3 minutes, the boiler starts then — not at once and not never."""
    steps = [relay_step(t, 0.0, vt_delay_s=None, vt_delay_told_s=told) for t in times_to(180.0)]
    assert first_heat(steps, config) == 180.0
