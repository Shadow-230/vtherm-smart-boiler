"""W66: a room too small to heat alone at control's level (``core.controller.decide``): what is
written to the boiler, what VT is answered and the reason, on the relay path and the water path.

Written from ``docs/en/development/plans/plan-w66-small-rooms.md`` (S1 to S4, "Interfaces", "Tests")
with the owner's changes of 2027-01-01 (near freezing: below 7 °C, over at 9 °C), not from the code.
The house: ``bath`` with a relay, marked; ``hall`` with a valve in percent, not marked. VT is
answered "no" exactly while ``ControlDecision.held`` names a hold; ``may_start`` says whether its
call would heat now. Beside each hold stands the same house where the mark does not hold.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    BoilerCommand,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    HeldReason,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.journal import Kind, ValvesCause
from custom_components.vtherm_smart_boiler.core.least_times import PauseConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus

from .test_journal_valves import free, held, play
from .valve_guard_support import (
    CUT,
    HOUR,
    PATHS,
    PLAIN_TANK,
    TANK,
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

OPEN_S = 180.0  # a relay's opening time
W_S = 120.0  # the wait before the stop
VALVES = (Reason.VALVES_TOO_CLOSED, Reason.VALVES_NOT_KNOWN, Reason.VALVES_OPENING)
# What the journal is told of a hold; a relay that only opens is none.
CAUSES = {
    HeldReason.SMALL_ROOMS_WAIT: ValvesCause.SMALL_ROOMS,
    HeldReason.VALVES_TOO_CLOSED: ValvesCause.TOO_CLOSED,
    HeldReason.VALVES_NOT_KNOWN: ValvesCause.NOT_KNOWN,
}


def marked(config: ControlConfig, *rooms: str, **kw) -> ControlConfig:
    """The config with the rooms marked (the bath, unless named) and the guard's numbers changed;
    ``frost_kept=("bath",)``: the bath keeps the limits near freezing (W67)."""
    return with_guard(config, small_rooms=rooms or ("bath",), **kw)


def plain(config: ControlConfig, **kw) -> ControlConfig:
    return with_guard(config, **kw)


def house(
    t: float,
    *,
    bath_on: bool | None = True,
    bath: dict | None = None,
    hall: float | None = 0.0,
    hall_calls: bool | None = None,
    **kw,
) -> ControlInputs:
    """One step: the bath's relay on since 0 (or off, or not read), its zone calling while it is
    on; the hall's valve at ``hall`` percent, calling while that is open. ``bath``: fields of the
    bath's zone (``temperature=``, ``room_sensor_lost=``)."""
    calls = bool(hall) if hall_calls is None else hall_calls
    kw.setdefault(
        "zones",
        (relay_zone(t, bath_on is True, "bath", **(bath or {})), zone(t, calls, "hall")),
    )
    kw.setdefault(
        "openings",
        (guard_room("bath", relay("bath-r", bath_on)), guard_room("hall", valve("hall-v", hall))),
    )
    return step(t, **kw)


def waits(decision: ControlDecision) -> bool:
    """Held by the marks alone: "off" written, the reason told, VT answered "no"."""
    return (
        off(decision)
        and decision.mode is ControlMode.IDLE
        and Reason.SMALL_ROOMS_WAIT in decision.reasons
        and not {*VALVES, Reason.DEMAND} & set(decision.reasons)
        and decision.held is HeldReason.SMALL_ROOMS_WAIT
        and decision.may_start is False
        and decision.heat_wanted is True
    )


def burns(decision: ControlDecision) -> bool:
    """Heating for VT's call, and VT is not answered "no"."""
    return (
        heats(decision)
        and decision.mode is ControlMode.HEATING
        and Reason.DEMAND in decision.reasons
        and Reason.SMALL_ROOMS_WAIT not in decision.reasons
        and decision.held is None
        and decision.may_start is True
    )


def by_time(steps: Sequence[ControlInputs], config: ControlConfig, state=None) -> dict:
    _state, decisions = run(steps, config, state)
    return {one.now: d for one, d in zip(steps, decisions, strict=True)}


# --- S1: the start, the burn, the stop -----------------------------------------------------------


@PATHS
def test_a_marked_relay_calling_alone_lights_nothing_for_an_hour(config) -> None:
    """S1, S2: from its first step on, its opening time too; with no mark it heats once open."""
    steps = seq(0.0, HOUR, house)
    _state, decisions = run(steps, marked(config))
    assert all(waits(d) for d in decisions)
    unmarked = by_time(steps, plain(config))
    assert all(off(unmarked[float(t)]) for t in range(0, 180, 10))
    assert all(burns(unmarked[float(t)]) for t in range(180, 3601, 10))


@PATHS
def test_vt_calling_by_power_through_the_relays_cycles_is_one_wait_told_once(config) -> None:
    """S2, S6: the marked relay on for 5 minutes and off for 10, its room asking all the while, for
    two hours: one reason at every step, nothing lit, and the journal tells it once, after half an
    hour, dated at its beginning. With no mark the boiler is lit in every cycle, and the reason
    changes with the relay."""

    def cycle(t: float) -> ControlInputs:
        turn = t // 900.0
        on = t % 900.0 < 300.0
        since = turn * 900.0 + (0.0 if on else 300.0)
        openings = (
            guard_room("bath", relay("bath-r", on, since)),
            guard_room("hall", valve("hall-v", 0.0)),
        )
        zones = (relay_zone(t, True, "bath"), zone(t, False, "hall"))
        return house(t, zones=zones, openings=openings, vt_heat=True)

    steps = seq(0.0, 2 * HOUR - 10.0, cycle)
    found = by_time(steps, marked(config))
    assert [t for t, decision in found.items() if not waits(decision)] == []
    looks = []
    for t, decision in found.items():
        cause = CAUSES.get(decision.held) if decision.heat_wanted else None
        looks.append((t, free() if cause is None else held(cause, total=None)))
    assert play([look for look in looks if look[0] < 1800.0])[1] == []
    _state, [entry] = play(looks)
    assert (entry.kind, entry.at, entry.cause) == (Kind.VALVES_HELD, 0.0, "small_rooms")

    unmarked = by_time(steps, plain(config))
    assert all(burns(unmarked[turn * 900.0 + 200.0]) for turn in range(8))
    reasons = {reason for decision in unmarked.values() for reason in decision.reasons}
    assert {Reason.VALVES_OPENING, Reason.VALVES_TOO_CLOSED, Reason.DEMAND} <= reasons


@PATHS
def test_another_rooms_valve_at_25_starts_heating_in_the_same_step(config) -> None:
    """S1: 24 beside it is 48, no start; 25 is 50, and the boiler is lit at that step."""
    steps = [*seq(0.0, 600.0, house), house(610.0, hall=24.0), house(620.0, hall=25.0)]
    found = by_time(steps, marked(config))
    assert waits(found[610.0])
    assert burns(found[620.0])


@PATHS
def test_that_room_shut_in_the_burn_stops_heating_after_the_wait(config) -> None:
    """S1: not at once, and not later; the marked relay open all the while. With no mark the burn
    goes on for it."""
    steps = [*seq(0.0, 290.0, lambda t: house(t, hall=60.0)), *seq(300.0, 1200.0, house)]
    found = by_time(steps, marked(config))
    assert all(burns(found[float(t)]) for t in range(200, 420, 10))
    assert all(waits(found[float(t)]) for t in range(420, 1201, 10))
    unmarked = by_time(steps, plain(config))
    assert all(burns(unmarked[float(t)]) for t in range(200, 1201, 10))


@PATHS
def test_in_a_burn_half_of_y_beside_the_marked_relay_goes_on(config) -> None:
    """S1: 12.5 goes on for an hour, 12.4 stops after the wait."""
    for percent, goes_on in ((12.5, True), (12.4, False)):
        steps = [*seq(0.0, 290.0, lambda t: house(t, hall=60.0))]
        steps += seq(300.0, 3900.0, lambda t, p=percent: house(t, hall=p))
        found = by_time(steps, marked(config))
        assert burns(found[410.0])
        assert burns(found[420.0]) is goes_on
        assert burns(found[3900.0]) is goes_on


@PATHS
def test_with_the_other_rooms_off_the_marked_room_waits_with_no_end(config) -> None:
    """A day with the hall switched off in VT, as in summer; with no mark the bath is heated."""

    def summer(t: float) -> ControlInputs:
        hall = zone(t, False, "hall", heating_enabled=False)
        return house(t, zones=(relay_zone(t, True, "bath"), hall))

    steps = seq(0.0, 24 * HOUR, summer, every=60.0)
    _state, decisions = run(steps, marked(config))
    assert all(waits(d) for d in decisions)
    _state, decisions = run(steps, plain(config))
    assert all(burns(d) for d in decisions[3:])


@PATHS
def test_vt_asking_a_decider_gets_the_same_hold(config) -> None:
    """VT 14: its helper stays off for the plugin's "no"; the reason and the hold stand all the
    same, as its thresholds would call."""
    asked = {"vt_heat": False, "vt_would_call": True, "rooms_decide": True}
    _state, decisions = run(seq(0.0, 600.0, lambda t: house(t, **asked)), marked(config))
    assert all(waits(d) for d in decisions)


@PATHS
def test_nobody_calling_the_reason_is_vts_own_and_the_hold_still_told(config) -> None:
    """R18: a relay on for the pump's sake, say, with VT below its thresholds."""
    quiet = {"vt_heat": False, "vt_would_call": False}
    _state, decisions = run(seq(0.0, 600.0, lambda t: house(t, **quiet)), marked(config))
    for decision in decisions:
        assert off(decision)
        assert Reason.NO_DEMAND in decision.reasons
        assert Reason.SMALL_ROOMS_WAIT not in decision.reasons
        assert (decision.held, decision.may_start) == (HeldReason.SMALL_ROOMS_WAIT, False)


@PATHS
def test_control_switched_off_writes_and_answers_nothing(config) -> None:
    """The marks are followed all the same: switched on again, the bath still waits."""
    steps = seq(0.0, 300.0, lambda t: house(t, enabled=False))
    state, decisions = run(steps, marked(config))
    assert {(d.command, d.held, d.may_start) for d in decisions} == {(None, None, None)}
    assert {d.guard.status for d in decisions} == {GuardStatus.SMALL_ROOMS}
    _state, [on] = run([house(310.0)], marked(config), state)
    assert waits(on)


@PATHS
def test_the_limit_switched_off_leaves_the_marks_without_effect(config) -> None:
    """S5: the limit off, the marks still stored: VT's call heats at once."""
    _state, [decision] = run([house(0.0)], marked(config, on=False))
    assert burns(decision)


# --- rooms outside the boiler, and every room marked ---------------------------------------------


@PATHS
def test_a_radiator_outside_the_boiler_lifts_no_cap(config) -> None:
    """S1: a towel radiator open at 100 % that never calls. The marked relay beside it waits, in
    its first minutes too; with the relay off the radiator counts as today; and with the hall at
    20 % all of it together starts the boiler."""

    def with_towel(t: float, **kw) -> ControlInputs:
        one = house(t, **kw)
        return replace(one, openings=(*one.openings, guard_room("towel", valve("towel-v", 100.0))))

    outside = {"outside_zones": frozenset({"towel"})}
    cfg = replace(marked(config), **outside)
    _state, decisions = run(seq(0.0, 600.0, with_towel), cfg)
    assert all(waits(d) for d in decisions)
    _state, [alone] = run([with_towel(0.0, bath_on=False)], cfg)
    assert alone.guard.status is GuardStatus.FREE
    assert (alone.held, alone.may_start) == (None, True)
    _state, [together] = run([with_towel(0.0, hall=20.0)], cfg)
    assert burns(together)
    _state, [unmarked] = run([with_towel(0.0)], replace(plain(config), **outside))
    assert burns(unmarked)


@PATHS
def test_with_every_room_marked_the_marks_hold_nothing(config) -> None:
    """S3: a list that later marks every room there is: heating as with no mark, step by step."""
    steps = [*seq(0.0, 600.0, house), *seq(610.0, 1200.0, lambda t: house(t, hall=40.0))]
    _state, every = run(steps, marked(config, "bath", "hall"))
    _state, none = run(steps, plain(config))
    assert [(d.command, d.reasons, d.held) for d in every] == [
        (d.command, d.reasons, d.held) for d in none
    ]
    assert any(burns(d) for d in every)


# --- S3: an unmarked room that cannot tell -------------------------------------------------------


@PATHS
def test_an_unmarked_relay_not_read_while_its_room_asks_lets_the_marked_one_heat(config) -> None:
    """S3: no lock and no marks: the house heats by the marked relay alone. Once that room asks no
    more, the burn ends after the wait and the bath waits."""

    def blind(t: float, asks: bool) -> ControlInputs:
        hall = relay_zone(t, asks, "hall")
        openings = (
            guard_room("bath", relay("bath-r", True)),
            guard_room("hall", relay("hall-r", None)),
        )
        return house(t, zones=(relay_zone(t, True, "bath"), hall), openings=openings)

    steps = [
        *seq(0.0, 900.0, lambda t: blind(t, True)),
        *seq(910.0, 1500.0, lambda t: blind(t, False)),
    ]
    found = by_time(steps, marked(config))
    assert all(burns(found[float(t)]) for t in range(180, 1030, 10))
    assert all(waits(found[float(t)]) for t in range(1030, 1501, 10))
    assert GuardStatus.LOCKED not in {d.guard.status for d in found.values()}


@PATHS
def test_the_sum_shown_in_the_lock_changes_nothing_control_answers(config) -> None:
    """A marked valve open at 40, a second marked room that asks and cannot be read, the hall shut:
    the lock, the sum acted on 0 and the one shown 40; what is written, the reason and VT's answer
    are those of the same house with no mark, which acts on 40."""

    def blind(t: float) -> ControlInputs:
        rooms = (("bath", 40.0), ("loo", None), ("hall", 0.0))
        openings = tuple(guard_room(name, valve(f"{name}-v", percent)) for name, percent in rooms)
        zones = tuple(zone(t, name != "hall", name) for name, _ in rooms)
        return house(t, zones=zones, openings=openings, vt_heat=True)

    steps = seq(0.0, 900.0, blind)
    _state, with_marks = run(steps, marked(config, "bath", "loo"))
    _state, without = run(steps, plain(config))
    for ours, theirs in zip(with_marks, without, strict=True):
        assert off(ours)
        assert Reason.VALVES_NOT_KNOWN in ours.reasons
        assert (ours.held, ours.may_start) == (HeldReason.VALVES_NOT_KNOWN, False)
        assert (ours.command, ours.reasons, ours.held) == (
            theirs.command,
            theirs.reasons,
            theirs.held,
        )
        assert (ours.guard.status, theirs.guard.status) == (GuardStatus.LOCKED,) * 2
        assert (ours.guard.sum_pct, ours.guard.told_pct) == (0.0, 40.0)
        assert (theirs.guard.sum_pct, theirs.guard.told_pct) == (40.0, 40.0)


# --- near freezing: the limits are lifted (W67), the mark counts no more -------------------------
# W66's S4 and its tick went with W67: a room near freezing, asking, with its own way not surely
# shut lifts the limits, and no mark counts then. A room on the list ("Ignore the limits below 7 °C"
# unticked) keeps them, and its mark stays. What else near freezing does is in
# ``test_controller_near_freezing.py``.


@PATHS
@pytest.mark.parametrize(("temperature", "near"), [(3.0, True), (6.9, True), (7.0, False)])
def test_at_6_9_the_marked_room_heats_alone_and_at_7_it_waits(config, temperature, near) -> None:
    """VT calling, the room falling from 10 °C; on the list of rooms that keep the limits, it waits
    at every temperature, by its mark."""
    steps = [house(0.0, bath={"temperature": 10.0})]
    steps += seq(10.0, 600.0, lambda t: house(t, bath={"temperature": temperature}))
    found = by_time(steps, marked(config))
    assert waits(found[0.0])
    for t in range(180, 601, 10):
        assert (burns if near else waits)(found[float(t)]), t
    _state, decisions = run(steps, marked(config, frost_kept=("bath",)))
    assert all(waits(d) for d in decisions)


@PATHS
def test_near_ends_at_9_and_the_burn_after_the_wait(config) -> None:
    """At 8.9 °C the burn goes on, at 9.0 °C with nobody else the mark counts again and the burn
    ends after the wait."""
    steps = seq(0.0, 600.0, lambda t: house(t, bath={"temperature": 6.9}))
    steps += seq(610.0, 1200.0, lambda t: house(t, bath={"temperature": 8.9}))
    steps += seq(1210.0, 1800.0, lambda t: house(t, bath={"temperature": 9.0}))
    found = by_time(steps, marked(config))
    assert all(burns(found[float(t)]) for t in range(180, 1330, 10))
    assert all(waits(found[float(t)]) for t in range(1330, 1801, 10))


@PATHS
@pytest.mark.parametrize("kept", [(), ("bath",)], ids=["lifting", "kept"])
@pytest.mark.parametrize("temperature", [3.0, 6.9, -5.0, None])
def test_nothing_heats_where_vt_does_not_call_near_freezing_too(config, kept, temperature) -> None:
    """The owner, 2027-01-01: no frost mechanism of the plugin's own. VT below its thresholds: off
    for two hours — at 3 °C, and past the hour without a temperature —, whatever the relay or the
    list of rooms that keep the limits says, with VT's own reason; the room's own call alone
    lights nothing either."""
    for bath_on in (True, False):
        steps = seq(
            0.0,
            2 * HOUR,
            lambda t, on=bath_on: house(
                t,
                bath_on=on,
                bath={"temperature": temperature},
                vt_heat=False,
                vt_would_call=False,
                rooms_decide=True,
            ),
        )
        _state, decisions = run(steps, marked(config, frost_kept=kept))
        assert all(off(d) for d in decisions)
        assert {ControlMode.IDLE} == {d.mode for d in decisions}
        assert all(Reason.NO_DEMAND in d.reasons for d in decisions)
        assert not any(Reason.SMALL_ROOMS_WAIT in d.reasons for d in decisions)


LOST = {"temperature": None, "room_sensor_lost": True}


@PATHS
def test_a_temperature_lost_for_an_hour_brings_the_mark_back(config) -> None:
    """F1: read at 3 °C until 590 s, then its thermometer goes silent: it is near for the hour more
    — the bath heats alone —, and at the step that ends it the mark counts again: the burn ends
    after the wait and the bath waits."""
    steps = [
        *seq(0.0, 590.0, lambda t: house(t, bath={"temperature": 3.0})),
        *seq(600.0, 4800.0, lambda t: house(t, bath=LOST)),
    ]
    found = by_time(steps, marked(config))
    assert all(burns(found[float(t)]) for t in range(180, 4310, 10))
    assert all(waits(found[float(t)]) for t in range(4310, 4801, 10))


@PATHS
def test_a_room_never_known_near_is_not_made_near_by_silence(config) -> None:
    """Nothing known before is not near: at 20 °C and then no temperature for hours, the mark
    holds at every step."""
    steps = [*seq(0.0, 590.0, house), *seq(600.0, 4800.0, lambda t: house(t, bath=LOST))]
    _state, decisions = run(steps, marked(config))
    assert all(waits(d) for d in decisions)


@PATHS
def test_the_hour_runs_while_control_is_off_too(config) -> None:
    """Followed at every step: control off and on again just before the hour is over, the bath is
    heated; just after it, it waits."""
    first = house(0.0, bath={"temperature": 3.0}, enabled=False)
    for stop, on_at, heated in ((3580.0, 3590.0, True), (3600.0, 3610.0, False)):
        steps = [first, *seq(10.0, stop, lambda t: house(t, bath=LOST, enabled=False))]
        state, _ = run(steps, marked(config))
        _state, [on] = run([house(on_at, bath=LOST)], marked(config), state)
        assert (burns if heated else waits)(on), on_at


@PATHS
def test_a_reading_that_is_not_fresh_shows_no_frost(config) -> None:
    """3 °C read a quarter of an hour ago and more is no reading now: nothing known before, so the
    bath is not near and waits, for hours; fresh it heats at once."""
    cfg = replace(marked(config, opening_min=0), zone_max_age_s=900.0)

    def old(t: float) -> ControlInputs:
        bath, hall = house(t, bath={"temperature": 3.0}).zones
        return house(t, zones=(replace(bath, reported_at=t - 901.0), hall), vt_heat=True)

    found = by_time([house(0.0), *seq(10.0, 2 * HOUR, old)], cfg)
    assert all(waits(decision) for decision in found.values())
    _state, [fresh] = run([house(0.0, bath={"temperature": 3.0})], cfg)
    assert burns(fresh)


@PATHS
def test_after_a_start_the_marks_wait_for_a_room_vt_has_not_started(config) -> None:
    """S3: the hall not handed over yet, its valve not named: the bath waits for it. Ten minutes
    later there is no such room, and nothing would ever start: the bath heats alone. Handed over in
    between, the hall is a room to wait for."""

    def start(t: float, comes: float) -> ControlInputs:
        if t >= comes:
            return house(t)
        hall = ZoneState("hall", started=False, room_sensor_lost=True)
        openings = (guard_room("bath", relay("bath-r", True)), guard_room("hall"))
        return house(t, zones=(relay_zone(t, True, "bath"), hall), openings=openings, vt_heat=True)

    never = by_time(seq(0.0, 1200.0, lambda t: start(t, 1e9)), marked(config))
    for t, found in never.items():
        if t < 600.0:
            assert not heats(found), t
            assert found.guard.status is GuardStatus.SMALL_ROOMS, t
        elif t > 610.0:
            assert burns(found), t
    later = by_time(seq(0.0, 1200.0, lambda t: start(t, 300.0)), marked(config))
    assert not any(heats(found) for found in later.values())
    assert all(waits(found) for t, found in later.items() if t > 300.0)


def unstarted_hall(t: float) -> ControlInputs:
    """The hall's valve reads 0 %, and VT has not started the hall: disabled, or not yet."""
    hall = ZoneState("hall", started=False, room_sensor_lost=True)
    return house(t, zones=(relay_zone(t, True, "bath"), hall), vt_heat=True)


@PATHS
def test_a_restart_in_a_marked_rooms_hold_with_every_device_read_at_once_heats_nothing(
    config,
) -> None:
    """S3: every relay and valve reads from the first step, VT starts the hall three minutes later:
    the marks hold all the while. With no mark the bath is heated once its relay has opened."""
    _state, before = run(seq(0.0, 600.0, house), marked(config))
    assert waits(before[-1])
    steps = seq(1000.0, 2200.0, lambda t: house(t) if t >= 1180.0 else unstarted_hall(t))
    found = by_time(steps, marked(config))
    assert [t for t, decision in found.items() if heats(decision)] == []
    assert {decision.guard.status for decision in found.values()} == {GuardStatus.SMALL_ROOMS}
    assert all(waits(decision) for t, decision in found.items() if t >= 1180.0)
    assert burns(by_time(steps, plain(config))[2200.0])


@PATHS
def test_the_last_other_room_disabled_in_vt_lets_the_marked_one_heat(config) -> None:
    """S3: the hall disabled while Home Assistant runs, its valve still read: for the ten minutes a
    reload of VT may take it is still waited for, then nobody is, and the bath is heated, not held
    until a restart; enabled again, the burn ends after the wait before a stop."""
    steps = seq(0.0, 1200.0, house) + seq(1210.0, 2400.0, unstarted_hall)
    steps += seq(2410.0, 3000.0, house)
    found = by_time(steps, marked(config))
    assert waits(found[1200.0])
    assert [t for t, decision in found.items() if burns(decision)] == [
        float(t) for t in range(1810, 2530, 10)
    ]
    assert all(waits(found[float(t)]) for t in (*range(0, 1810, 10), *range(2530, 3001, 10)))


@PATHS
@pytest.mark.parametrize(("percent", "starts"), [(30.0, False), (49.0, False), (50.0, True)])
def test_w61_still_holds_for_a_room_near_freezing_that_keeps_the_limits(
    config, percent, starts
) -> None:
    """At 4 °C a valve that opens to 30 % at most does not reach the start alone: off, by the
    limit's own reason, not the marks' — where the room is on the list. Not on it, the limits are
    lifted (W67): it heats at any opening above 5 %."""
    one = house(
        0.0,
        openings=(
            guard_room("bath", valve("bath-v", percent)),
            guard_room("hall", valve("hall-v", 0.0)),
        ),
        zones=(
            zone(0.0, True, "bath", temperature=4.0, valve_open=percent / 100.0),
            zone(0.0, False, "hall"),
        ),
    )
    _state, [lifted] = run([one], marked(config))
    assert burns(lifted)
    assert lifted.guard.lifted_by == ("bath",)
    _state, [decision] = run([one], marked(config, frost_kept=("bath",)))
    assert decision.guard.lifted_by == ()
    if starts:
        # On the list, not marked: the limit's start sum of 50 % is reached, it heats.
        _state, [plain_kept] = run([one], with_guard(config, frost_kept=("bath",)))
        assert plain_kept.guard.lifted_by == ()
        assert burns(plain_kept)
        # Marked too: the mark counts whole, as without W67 — its valve alone is waited on.
        assert off(decision)
        assert decision.held is HeldReason.SMALL_ROOMS_WAIT
        assert Reason.SMALL_ROOMS_WAIT in decision.reasons
        return
    assert off(decision)
    assert Reason.VALVES_TOO_CLOSED in decision.reasons
    assert Reason.SMALL_ROOMS_WAIT not in decision.reasons
    assert decision.held is HeldReason.VALVES_TOO_CLOSED


# --- a restart -----------------------------------------------------------------------------------


@WITH_KEPT
def test_a_restart_in_a_burn_for_a_room_near_freezing_goes_on(config, kept) -> None:
    """F1: the room at 6 °C, VT measured it ten minutes before the start and not since, so its
    thermometer is not trusted until VT measures again: the measurement counts, the room is near,
    and the kept "heat" goes on through the start and after it. Measured two hours before, nothing
    is known: the burn ends after the wait. On the list of rooms that keep the limits likewise."""

    def after(t: float, measured: float) -> ControlInputs:
        bath = {"temperature": 6.0, "room_sensor_lost": True, "temperature_at": measured}
        extra = {"blockers": (HA_STARTING,)} if t < 120.0 else {}
        return house(t, bath=bath, restored_command=kept, restored_rooms=True, **extra)

    steps = seq(0.0, 1800.0, lambda t: after(t, -600.0))
    _state, decisions = run(steps, marked(config, wait_min=10))
    assert all(heats(d) for d in decisions)
    assert burns(decisions[-1])
    assert decisions[-1].guard.lifted_by == ("bath",)
    old = seq(0.0, 1800.0, lambda t: after(t, -7200.0))
    found = by_time(old, marked(config, wait_min=10))
    assert heats(found[590.0])
    assert all(waits(found[float(t)]) for t in range(600, 1801, 10))
    found = by_time(steps, marked(config, frost_kept=("bath",), wait_min=10))
    assert heats(found[590.0])
    assert all(waits(found[float(t)]) for t in range(600, 1801, 10))


@WITH_KEPT
def test_a_kept_heat_is_turned_off_by_the_marks_in_the_recognition_period(config, kept) -> None:
    """R7: after the wait the command goes on as "off", with both reasons, and stays off to the
    period's end; with 12.5 beside it, or with no mark, it is kept."""
    off_kept = replace(kept, ch_enable=False)

    def starting(t: float, hall: float) -> ControlInputs:
        return house(t, hall=hall, blockers=(HA_STARTING,), restored_command=kept)

    steps = seq(0.0, 590.0, lambda t: starting(t, 0.0))
    found = by_time(steps, marked(config, opening_min=0))
    assert all(found[float(t)].command == kept for t in range(0, 120, 10))
    for t in range(120, 591, 10):
        decision = found[float(t)]
        assert decision.command == off_kept
        assert {Reason.ZONES_RECOGNITION, Reason.SMALL_ROOMS_WAIT} <= set(decision.reasons)
        assert (decision.held, decision.may_start) == (HeldReason.SMALL_ROOMS_WAIT, False)
    unmarked = by_time(steps, plain(config, opening_min=0))
    beside = by_time(seq(0.0, 590.0, lambda t: starting(t, 12.5)), marked(config, opening_min=0))
    for decisions in (unmarked, beside):
        assert all(d.command == kept and d.held is None for d in decisions.values())


# --- who wins ------------------------------------------------------------------------------------
# The marked relay alone, its opening time 0, so that with no mark the boiler is lit at the first
# step: what each other rule says beside the marks' hold.

AT_ONCE = {"opening_min": 0}
TANK_ASKS = {"circuit_requests": {"tank": True}}


@PATHS
def test_who_wins_the_boilers_fault(config) -> None:
    _state, [decision] = run([house(0.0, boiler_fault=True)], marked(config, **AT_ONCE))
    assert off(decision)
    assert decision.mode is ControlMode.BOILER_FAULT
    assert decision.reasons == (Reason.BOILER_FAULT,) or Reason.BOILER_FAULT in decision.reasons
    assert Reason.SMALL_ROOMS_WAIT not in decision.reasons
    assert (decision.held, decision.may_start) == (None, False)


@PATHS
def test_who_wins_the_least_pause_then_the_marks(config) -> None:
    """The pause first, while it runs; then the marks, where with none the boiler is lit."""
    steps = seq(0.0, 600.0, lambda t: house(t, restored_stop=-60.0))
    pausing = {"least_pause": PauseConfig(True, 5)}
    found = by_time(steps, replace(marked(config, **AT_ONCE), **pausing))
    for t in range(0, 240, 10):
        assert off(found[float(t)])
        assert Reason.LEAST_PAUSE in found[float(t)].reasons
        assert found[float(t)].held is HeldReason.LEAST_PAUSE
    assert all(waits(found[float(t)]) for t in range(240, 601, 10))
    unmarked = by_time(steps, replace(plain(config, **AT_ONCE), **pausing))
    assert burns(unmarked[240.0])


@PATHS
def test_who_wins_a_circuit_with_its_own_way(config) -> None:
    """It heats, and no room's burn begins with it: once it stops asking, heating is off at once
    and the bath still waits. A circuit without the tick is held as the rooms are."""
    cfg = replace(marked(config, **AT_ONCE), other_automation=(TANK,))
    steps = [*seq(0.0, 300.0, lambda t: house(t, **TANK_ASKS)), house(310.0)]
    state, decisions = run(steps, cfg)
    for decision in decisions[:-1]:
        assert heats(decision)
        assert Reason.CIRCUIT_ASKS in decision.reasons
        assert decision.held is HeldReason.SMALL_ROOMS_WAIT
    assert waits(decisions[-1])
    assert state.heats_rooms is False
    untold = replace(cfg, other_automation=(PLAIN_TANK,))
    _state, [decision] = run([house(0.0, **TANK_ASKS)], untold)
    assert waits(decision)


@PATHS
def test_who_wins_over_the_outdoor_cutoff(config) -> None:
    """Row 8 over row 9: the marks' reason; once another room is open, the cut-off's."""
    cut = {"outdoor_cutoff": CUT}
    cfg = replace(marked(config, **AT_ONCE), **cut)
    _state, [decision] = run([house(0.0, outdoor_sensor=25.0)], cfg)
    assert waits(decision)
    assert Reason.OUTDOOR_CUTOFF not in decision.reasons
    _state, [both] = run([house(0.0, hall=25.0, outdoor_sensor=25.0)], cfg)
    assert off(both)
    assert Reason.OUTDOOR_CUTOFF in both.reasons
    assert both.held is HeldReason.OUTDOOR_CUTOFF


@PATHS
def test_who_wins_vts_stopped(config) -> None:
    """Off, by VT's own reason, near freezing too."""
    for temperature in (20.0, 3.0):
        bath = replace(stopped_zone(0.0, "bath"), temperature=temperature)
        zones = (bath, stopped_zone(0.0, "hall"))
        _state, [decision] = run([house(0.0, zones=zones)], marked(config, **AT_ONCE))
        assert off(decision)
        assert Reason.NO_DEMAND in decision.reasons
        assert Reason.SMALL_ROOMS_WAIT not in decision.reasons


@PATHS
def test_hot_water_is_untouched(config) -> None:
    """A draw beside the hold: the same commands as without it; and a start waits in a draw too."""
    steps = seq(0.0, 600.0, house)
    draws = [replace(one, dhw=True, flame=True) for one in steps]
    cfg = marked(config)
    _state, without = run(steps, cfg)
    _state, decisions = run(draws, cfg)
    assert all(waits(d) for d in decisions)
    assert [d.command for d in decisions] == [d.command for d in without]


@PATHS
def test_the_marks_stop_ends_the_hold_of_vts_off(config) -> None:
    """Row 8 over row 12: the hall shut and VT's "off" at 300 s, the flame burning; the "heat" held
    for that "off" ends after the wait of one minute, and VT's short "on" later starts nothing."""
    steps = seq(0.0, 290.0, lambda t: house(t, hall=60.0, flame=True))
    steps += seq(300.0, 400.0, lambda t: house(t, flame=True, vt_heat=False, rooms_decide=True))
    steps += [house(410.0)]
    found = by_time(steps, marked(config, wait_min=1))
    assert all(heats(found[float(t)]) for t in range(200, 360, 10))
    assert Reason.VT_OFF_HELD in found[350.0].reasons
    assert all(waits(found[float(t)]) for t in range(360, 411, 10))


# --- the step that ends a burn -------------------------------------------------------------------


@PATHS
def test_the_step_that_ends_a_burn_judges_the_marks_for_the_next_one_at_once(config) -> None:
    """The guard is followed twice at such a step, and the marks must hold the second time too:
    12.5 beside the marked relay is enough to go on, not to start. VT's "Stopped" ends the burn."""
    steps = seq(0.0, 290.0, lambda t: house(t, hall=60.0))
    steps += seq(300.0, 590.0, lambda t: house(t, hall=12.5))
    stop = house(600.0, hall=12.5, zones=(stopped_zone(600.0, "bath"), stopped_zone(600.0, "hall")))
    state, decisions = run([*steps, stop], marked(config))
    assert burns(decisions[-2])
    ended = decisions[-1]
    assert off(ended)
    assert ended.guard.status is GuardStatus.SMALL_ROOMS
    assert ended.guard.small_rooms == ("bath",)
    assert ended.guard.sum_pct == pytest.approx(25.0)
    assert ended.guard.all_pct == pytest.approx(112.5)
    assert state.guard == ended.guard
    assert (ended.held, ended.may_start) == (HeldReason.SMALL_ROOMS_WAIT, False)
    _state, [next_one] = run([house(610.0, hall=12.5)], marked(config), state)
    assert waits(next_one)
    _state, decisions = run([*steps, stop], plain(config))
    assert decisions[-1].guard.status is GuardStatus.FREE


# --- no mark: nothing changes --------------------------------------------------------------------


def random_house(rng: random.Random, t: float) -> ControlInputs:
    """Any state of the two rooms and the radiator outside the boiler, frost, silence, a draw, a
    fault and a tank among them."""
    bath_on = rng.choice((True, True, False, None))
    hall = rng.choice((None, 0.0, 5.0, 12.5, 25.0, 40.0, 60.0, 100.0))
    bath = {
        "temperature": rng.choice((None, 3.0, 6.9, 8.0, 9.0, 20.0, float("nan"))),
        "room_sensor_lost": rng.random() < 0.2,
    }
    one = house(
        t,
        bath_on=bath_on,
        bath=bath,
        hall=hall,
        flame=rng.random() < 0.5,
        dhw=rng.random() < 0.1,
        boiler_fault=rng.random() < 0.03,
        circuit_requests={"tank": rng.random() < 0.1},
    )
    towel = guard_room("towel", valve("towel-v", rng.choice((0.0, 100.0))))
    return replace(one, openings=(*one.openings, towel))


@PATHS
@pytest.mark.parametrize("seed", range(10))
def test_with_no_room_marked_every_decision_is_the_same(config, seed) -> None:
    """Nothing changes for anybody who marks no room: a mark on a room that is not there, and a
    room that is not there on the list of those that keep the limits near freezing, give the very
    same commands, reasons and answers, step by step. The bath marked does change them, so the run
    shows a difference where there is one."""
    rng = random.Random(seed)
    steps, t = [], 0.0
    while t < 3 * HOUR:
        one = random_house(rng, t)
        for _ in range(rng.randint(1, 40)):
            fresh = tuple(replace(z, reported_at=t) for z in one.zones)
            steps.append(replace(one, now=t, zones=fresh))
            t += 10.0
    extra = {"other_automation": (TANK,), "outside_zones": frozenset({"towel"})}

    def told(cfg: ControlConfig) -> list[tuple]:
        _state, decisions = run(steps, replace(cfg, **extra), ControlState())
        return [
            (d.command, d.mode, d.reasons, d.held, d.may_start, d.heat_wanted, d.guard.status)
            for d in decisions
        ]

    as_ever = told(plain(config))
    assert told(with_guard(config, frost_kept=("gone",))) == as_ever
    assert told(marked(config, "gone")) == as_ever
    assert told(marked(config, "gone", frost_kept=("gone",))) == as_ever
    assert told(marked(config)) != as_ever
    assert any(
        command == BoilerCommand(True, command.setpoint) for command, *_ in as_ever if command
    )
