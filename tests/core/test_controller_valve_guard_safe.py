"""W61: what no safeguard of the guard rests on (VT, ZBD, what they are told), what "all of it off"
writes, the lock, and wrong, missing and mixed-up input — at control's level
(``core.controller.decide``; the plan's "At control's level, both paths", R4, R5, R9, R17 and
"No safeguard rests on VT", ``docs/en/development/plans/plan-w61-enough-flow.md``).

Written from the plan and the second wave's contract, not from the code; the helpers are
``valve_guard_support``'s. Every test asserts what is written to the boiler, the mode, the reasons
and the guard's state, and that nothing crashes.
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    BoilerCommand,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    HeldReason,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardConfig, GuardStatus

from .valve_guard_support import (
    BASE,
    CUT,
    FLOOR_ROOMS,
    GUARD,
    PATHS,
    PLAIN_TANK,
    RELAY,
    WATER,
    guard_room,
    heats,
    off,
    relay,
    relay_zone,
    run,
    seq,
    step,
    valve,
    with_guard,
    zone,
)

TANK_ASKS = {"tank": True}


# --- no safeguard rests on VT -------------------------------------------------------------------
# VT's helper on, off, unknown or blinking — ZBD there and silent, a decider that refuses, raises
# or never asks, SB's own answer not reaching VT — must change nothing of what the guard writes.


def helper_pattern(kind: str):
    """VT's helper at each step: on; off; unknown; blinking at every step."""

    def at(i: int) -> bool | None:
        if kind == "on":
            return True
        if kind == "off":
            return False
        if kind == "unknown":
            return None
        return i % 2 == 0

    return at


HELPERS = ["on", "off", "unknown", "blinking"]
WOULD_CALL = [None, True, False]


@PATHS
@pytest.mark.parametrize("kind", HELPERS)
@pytest.mark.parametrize("would_call", WOULD_CALL, ids=["no_answer", "call", "no_call"])
@pytest.mark.parametrize("calls", [True, False], ids=["rooms_call", "rooms_quiet"])
def test_no_step_heats_the_rooms_while_the_guard_holds_whatever_vt_says(
    config, kind, would_call, calls
) -> None:
    """An hour at a sum of 30, below X, from a cold start: no step lights the boiler, whatever VT's
    helper does and whatever SB last told it — nothing of the protection rests on VT."""
    at = helper_pattern(kind)
    steps = [
        step(10.0 * i, 30.0, calls=calls, vt_heat=at(i), vt_would_call=would_call)
        for i in range(360)
    ]
    _state, decisions = run(steps, config)
    assert not any(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.HELD}


@PATHS
@pytest.mark.parametrize("kind", ["on", "off", "blinking"])
@pytest.mark.parametrize("would_call", WOULD_CALL, ids=["no_answer", "call", "no_call"])
def test_the_off_comes_at_the_same_second_whatever_vt_says(config, kind, would_call) -> None:
    """From the same state — a burn, the valve falling below Y at 10 s, the flame burning — the
    "off" comes at 130 s, the wait's end, whether VT's helper stays on, goes off and holds, or
    blinks; and nothing lights the boiler again while the sum stays low."""
    at = helper_pattern(kind)
    steps = [step(0.0, 60.0, flame=True)]
    steps += [
        step(10.0 * i, 10.0, flame=True, vt_heat=at(i) if i > 0 else True, vt_would_call=would_call)
        for i in range(1, 60)
    ]
    _state, decisions = run(steps, config)
    first_off = next(s.now for s, d in zip(steps, decisions, strict=True) if off(d))
    assert first_off == 130.0
    after = [d for s, d in zip(steps, decisions, strict=True) if s.now >= 130.0]
    assert not any(heats(d) for d in after)


@PATHS
def test_vt_told_no_and_calling_again_does_not_start_a_held_boiler(config) -> None:
    """After a hold VT's helper goes off (SB's "no"), then on again with its delay: SB's "off"
    stands for every "on" while the sum is below X."""
    steps = [step(0.0, 60.0, flame=True)]
    steps += seq(10.0, 140.0, lambda t: step(t, 20.0, flame=True))
    steps += seq(150.0, 200.0, lambda t: step(t, 40.0, flame=True, vt_heat=False))
    steps += seq(205.0, 260.0, lambda t: step(t, 40.0, flame=True, vt_delay=True), every=5.0)
    steps += seq(270.0, 600.0, lambda t: step(t, 40.0, flame=True))
    _state, decisions = run(steps, config)
    tail = [d for s, d in zip(steps, decisions, strict=True) if s.now >= 130.0]
    assert not any(heats(d) for d in tail)


# --- all of it off: the same commands step by step ---------------------------------------------


def day_step(t: float, *, openings) -> ControlInputs:
    """One step of a scripted day, every 30 s: the outdoor temperature swinging and lost for a
    while, three rooms calling at times, VT's helper following them and blinking and unknown at
    times, the flame, hot water draws, a fault, circuits asking, control switched off, a start
    with a restored command."""
    rooms = (
        zone(t, (t // 900) % 3 != 0, "a"),
        zone(t, (t // 1500) % 2 == 0, "b"),
        relay_zone(t, (t // 600) % 4 == 1, "c"),
    )
    lost = 20000.0 <= t < 21000.0
    helper: bool | None = any(z.valve_open or z.on_percent for z in rooms)
    if 30000.0 <= t < 31000.0:
        helper = (t // 30) % 2 == 0
    elif 50000.0 <= t < 50300.0:
        helper = None
    start = t < 120.0
    return ControlInputs(
        now=t,
        enabled=not 70000.0 <= t < 70100.0,
        blockers=(HA_STARTING,) if start else (),
        restored_command=BoilerCommand(True, 45.0) if start else None,
        flame=(t // 300) % 3 != 0,
        dhw=(t // 1800) % 7 == 3 and t % 1800 < 600,
        outdoor_sensor=None if lost else 5.0 + 8.0 * math.sin(2 * math.pi * t / 86400.0),
        zones=rooms,
        starts=(),
        vt_heat=helper,
        boiler_fault=60000.0 <= t < 60300.0,
        circuit_requests={"tank": (t // 2400) % 4 == 1},
        openings=openings(t),
    )


def ragged(t: float):
    """Openings that would hold a guard that was on: low, lost, NaN."""
    values = [0.0, 30.0, None, 60.0, float("nan"), 10.0, 100.0]
    return (
        guard_room("a", valve("a-v", values[int(t // 30) % len(values)])),
        guard_room("b", valve("b-v", values[int(t // 90) % len(values)])),
        guard_room("c", relay("c-r", (t // 300) % 2 == 0, None)),
    )


def day(config: ControlConfig, openings):
    steps = [day_step(30.0 * i, openings=openings) for i in range(2880)]
    _state, decisions = run(steps, config)
    return decisions


def told(decisions: list[ControlDecision]):
    return [(d.mode, d.command, d.reasons, d.hand_back, d.target) for d in decisions]


NOT_USABLE = [
    pytest.param(None, id="none"),
    pytest.param(GuardConfig(on=False), id="switched_off"),
    pytest.param(GuardConfig(start=float("nan")), id="start_nan"),
    pytest.param(GuardConfig(start=None), id="start_missing"),
    pytest.param(GuardConfig(start=25.0, stop=50.0), id="swapped"),
    pytest.param(GuardConfig(wait_min="2"), id="wait_text"),
    pytest.param(GuardConfig(opening_min=True), id="opening_flag"),
]


@pytest.mark.parametrize(
    "path", [BASE, replace(BASE, on_off=True, stale_hand_back_s=None)], ids=["water", "relay"]
)
@pytest.mark.parametrize("guard", NOT_USABLE)
def test_all_of_it_off_writes_what_it_wrote_before_over_a_day(path, guard) -> None:
    """A guard that is off, or whose stored value cannot be used, holds nothing: a scripted day,
    step by step, gives the same mode, command, reasons and hand-backs as a house with no guard
    and no openings read, whatever the openings are."""
    house = replace(path, other_automation=(PLAIN_TANK, FLOOR_ROOMS))
    reference = day(house, lambda _t: ())
    with_openings = day(replace(house, valve_guard=guard), ragged)
    assert told(with_openings) == told(reference)
    assert all(d.guard.status in (GuardStatus.OFF, GuardStatus.INVALID) for d in with_openings)
    assert all(d.held is None for d in with_openings)
    assert all(d.unread_ways == () for d in with_openings)


def test_the_day_holds_something_to_compare() -> None:
    """Guard the test above: the scripted day really heats, idles, faults and hands back."""
    decisions = day(replace(BASE, other_automation=(PLAIN_TANK, FLOOR_ROOMS)), lambda _t: ())
    assert any(heats(d) for d in decisions)
    assert any(off(d) for d in decisions)
    assert any(d.mode is ControlMode.BOILER_FAULT for d in decisions)
    assert any(d.hand_back for d in decisions)


INVALID_NUMBERS = [
    {"start": 19.9},
    {"start": 100.1},
    {"start": 50.0, "stop": 4.9},
    {"start": 50.0, "stop": 41.0},  # X − 9
    {"start": 50.0, "stop": 50.0},
    {"start": 25.0, "stop": 50.0},  # swapped
    {"opening_min": -1},
    {"opening_min": 10.1},
    {"wait_min": 0},
    {"wait_min": 16},
    {"start": "50"},
    {"start": True},
    {"stop": float("nan")},
    {"stop": None},
    {"opening_min": float("inf")},
    {"wait_min": None},
]
VALID_NUMBERS = [
    {"start": 20.0, "stop": 5.0},
    {"start": 100.0, "stop": 90.0},
    {"start": 50.0, "stop": 40.0},  # X − 10
    {"opening_min": 0},
    {"opening_min": 10},
    {"wait_min": 1},
    {"wait_min": 15},
]


@PATHS
@pytest.mark.parametrize("numbers", INVALID_NUMBERS, ids=repr)
def test_a_stored_value_that_cannot_be_used_holds_nothing(config, numbers) -> None:
    """R9: VT calls, the only valve reads 0: a guard that was usable would hold; one that is not
    heats as VT asks, and the state says so."""
    cfg = replace(config, valve_guard=replace(GUARD, **numbers))
    _state, decisions = run([step(t, 0.0) for t in (0.0, 10.0, 20.0)], cfg)
    assert all(heats(d) for d in decisions)
    assert decisions[-1].guard.status is GuardStatus.INVALID
    assert decisions[-1].held is None


@PATHS
@pytest.mark.parametrize("numbers", VALID_NUMBERS, ids=repr)
def test_the_numbers_just_inside_their_bounds_are_used(config, numbers) -> None:
    cfg = replace(config, valve_guard=replace(GUARD, **numbers))
    _state, [decision] = run([step(0.0, 0.0)], cfg)
    assert off(decision)
    assert decision.guard.status is GuardStatus.HELD


@PATHS
def test_an_unusable_guard_beside_the_cutoff_leaves_the_cutoff_to_hold(config) -> None:
    cfg = replace(config, valve_guard=GuardConfig(start=float("nan")), outdoor_cutoff=CUT)
    _state, [decision] = run([step(0.0, 60.0, outdoor_sensor=25.0)], cfg)
    assert not heats(decision)
    assert decision.held is HeldReason.OUTDOOR_CUTOFF
    assert decision.guard.status is GuardStatus.INVALID


# --- the lock (R5) ------------------------------------------------------------------------------


def plain_head(t: float, calls: bool = True, zone_id: str = "p") -> ZoneState:
    """A plain over_climate: VT never reports a share, its action says whether it heats."""
    return ZoneState(
        zone_id,
        temperature=20.0,
        target=21.0,
        heating_enabled=True,
        calling=calls,
        reported_at=t,
    )


def plain_and_valve(t: float, percent: float | None, *, calls: bool = True, **kw):
    return step(
        t,
        openings=(
            guard_room("p", tells=False),
            guard_room("z", valve("z-v", percent)),
        ),
        zones=(plain_head(t, calls), zone(t, False, "z")),
        **kw,
    )


@PATHS
@pytest.mark.parametrize(
    ("percent", "starts"), [(None, False), (0.0, False), (40.0, False), (50.0, True)]
)
def test_a_plain_head_asking_is_locked_beside_too_few_valves_and_starts_beside_enough(
    config, percent, starts
) -> None:
    """R5: a plain head cannot tell its opening; asking, it holds the guard locked unless the
    other valves reach X, and a head that does not ask locks nothing."""
    _state, [decision] = run([plain_and_valve(0.0, percent)], config)
    assert heats(decision) is starts
    if not starts:
        assert decision.guard.status is GuardStatus.LOCKED
        assert decision.guard.lock_rooms == ("p",)
        assert Reason.VALVES_NOT_KNOWN in decision.reasons
    _state, [quiet] = run([plain_and_valve(0.0, 40.0, calls=False)], config)
    assert quiet.guard.status is GuardStatus.HELD


@PATHS
def test_an_ordinary_start_beside_a_plain_head_is_no_lock(config) -> None:
    """R5: a plain head asks while a relay is on and still opening: the sum with the relay in
    full reaches X, so it is an ordinary start — no lock, its reason is the relay's — and after
    the opening time the boiler starts."""
    opening = (guard_room("p", tells=False), guard_room("r", relay("r-r", True, 0.0)))
    steps = [
        step(float(t), openings=opening, zones=(plain_head(t), relay_zone(t, True, "r")))
        for t in range(0, 180, 10)
    ]
    state, decisions = run(steps, config)
    assert all(d.guard.status is GuardStatus.OPENING for d in decisions)
    assert all(Reason.VALVES_NOT_KNOWN not in d.reasons for d in decisions)
    assert not any(heats(d) for d in decisions)
    fresh = (plain_head(190.0), relay_zone(190.0, True, "r"))
    _state, [started] = run([step(190.0, openings=opening, zones=fresh)], config, state)
    assert heats(started)


@PATHS
def test_one_lost_beside_enough_others_is_no_lock_and_the_only_one_asking_is(config) -> None:
    rooms = (guard_room("a", valve("a-v", 60.0)), guard_room("b", valve("b-v", None)))
    zones = (zone(0.0, True, "a"), zone(0.0, True, "b"))
    _state, [beside] = run([step(0.0, openings=rooms, zones=zones)], config)
    assert heats(beside)
    assert beside.guard.status is GuardStatus.FREE
    rooms = (guard_room("a", valve("a-v", 40.0)), guard_room("b", valve("b-v", None)))
    zones = (zone(0.0, False, "a"), zone(0.0, True, "b"))
    _state, [only] = run([step(0.0, openings=rooms, zones=zones)], config)
    assert off(only)
    assert only.guard.status is GuardStatus.LOCKED
    assert only.guard.lock_rooms == ("b",)
    both = (guard_room("a", valve("a-v", None)), guard_room("b", valve("b-v", None)))
    zones = (zone(0.0, True, "a"), zone(0.0, True, "b"))
    _state, [all_lost] = run([step(0.0, openings=both, zones=zones)], config)
    assert all_lost.guard.status is GuardStatus.LOCKED
    assert all_lost.guard.lock_rooms == ("a", "b")


@PATHS
def test_a_lost_room_that_is_off_or_satisfied_locks_nothing(config) -> None:
    for quiet in (zone(0.0, False), zone(0.0, True, heating_enabled=False, central_off=True)):
        _state, [decision] = run([step(0.0, None, zones=(quiet,))], config)
        assert decision.guard.status is GuardStatus.HELD
        assert decision.guard.lock_rooms == ()


@PATHS
def test_a_lock_in_frost_lasts_twelve_hours_and_ends_when_the_valve_is_back(config) -> None:
    """R5: no time limit, in frost too, for a room that keeps the limits near freezing (W67: by
    the user's list; with none, a cold room that cannot tell its opening has a way and is heated);
    back, it starts at X."""
    config = with_guard(config, frost_kept=("z",))

    def frosty(t: float, percent: float | None):
        cold = zone(t, True, temperature=5.0, target=7.0)
        return step(t, percent, zones=(cold,), outdoor_sensor=-10.0)

    locked = seq(0.0, 12 * 3600.0, lambda t: frosty(t, None), every=60.0)
    state, decisions = run(locked, config)
    assert not any(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.LOCKED}
    assert Reason.VALVES_NOT_KNOWN in decisions[-1].reasons
    assert decisions[-1].held is HeldReason.VALVES_NOT_KNOWN
    _state, [partly] = run([frosty(12 * 3600.0 + 60.0, 40.0)], config, state)
    assert off(partly)
    assert partly.guard.status is GuardStatus.HELD  # read again, but 40 is below X
    _state, [back] = run([frosty(12 * 3600.0 + 120.0, 50.0)], config, state)
    assert heats(back)


@PATHS
def test_a_cold_room_that_cannot_tell_its_opening_is_heated_and_one_surely_shut_is_not(
    config,
) -> None:
    """W67, F2, F3: in frost a room that asks and whose valve cannot be read may have a way, and
    gets its heat — no lock; with its valve read and shut nothing heats for it, the limit stands
    (and where its valve cannot be read in another room, the lock)."""

    def frosty(t: float, percent: float | None):
        cold = zone(t, True, temperature=5.0, target=7.0)
        return step(t, percent, zones=(cold,), outdoor_sensor=-10.0)

    _state, decisions = run(seq(0.0, 3600.0, lambda t: frosty(t, None), every=60.0), config)
    assert all(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.FREE}
    assert {d.guard.lifted_by for d in decisions} == {("z",)}
    _state, decisions = run(seq(0.0, 3600.0, lambda t: frosty(t, 0.0), every=60.0), config)
    assert not any(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.HELD}
    assert {d.guard.lifted_by for d in decisions} == {()}


@PATHS
def test_a_room_asking_with_its_share_missing_nan_or_zero_is_no_lock(config) -> None:
    """A valve that cannot be read beside a room whose share says nothing is asked: no share, NaN
    or 0 — not a room that asks."""
    for share in (None, float("nan"), 0.0):
        quiet = zone(0.0, True, valve_open=share, on_percent=share, water_path_told=True)
        _state, [decision] = run([step(0.0, None, zones=(quiet,))], config)
        assert decision.guard.status is GuardStatus.HELD, share


@PATHS
def test_the_askers_memory_is_kept(config) -> None:
    state, _ = run([step(0.0, 30.0), step(10.0, 30.0, calls=False)], config)
    assert state.asked["z"][1] is False
    state, _ = run([step(20.0, 30.0)], config, state)
    assert state.asked["z"][1] is True


# --- wrong, missing and mixed-up input ---------------------------------------------------------


@PATHS
@pytest.mark.parametrize("reading", [float("nan"), float("inf"), -1.0, "50", True, None], ids=repr)
def test_a_reading_that_is_no_opening_counts_nothing_and_starts_nothing(config, reading) -> None:
    """Wrong type, range and NaN: the valve counts 0 — never as open, never as an error. The
    room asks, so the guard is locked, with the lock's reason."""
    _state, [decision] = run([step(0.0, reading)], config)
    assert off(decision)
    assert decision.guard.status is GuardStatus.LOCKED
    assert Reason.VALVES_NOT_KNOWN in decision.reasons


@PATHS
@pytest.mark.parametrize("since", [float("nan"), float("inf"), -1e12, 1e12, None], ids=repr)
def test_a_relay_whose_time_on_is_no_usable_time_counts_from_the_step_that_saw_it(
    config, since
) -> None:
    """Wrong input: a relay's last change NaN, infinite, far before or after now, or missing. A
    relay found on counts from the step that first saw it (R6), however long ago it says it was
    switched on: T of 3 minutes from the first step. Nothing crashes, and nothing heats before."""
    boiler = (guard_room("z", relay("z-r", True, since)),)
    steps = [
        step(float(t), openings=boiler, zones=(relay_zone(float(t)),)) for t in range(0, 200, 10)
    ]
    _state, decisions = run(steps, config)
    first = next(s.now for s, d in zip(steps, decisions, strict=True) if heats(d))
    assert first == 180.0


@PATHS
def test_a_relay_read_as_neither_on_nor_off_counts_nothing(config) -> None:
    for on in (None, "on", 1):
        boiler = (guard_room("z", relay("z-r", on, 0.0)),)
        _state, [decision] = run([step(0.0, openings=boiler, zones=(relay_zone(0.0),))], config)
        assert off(decision)
        assert decision.guard.status in (GuardStatus.LOCKED, GuardStatus.HELD)


@PATHS
def test_the_clock_set_back_in_a_wait_counts_the_wait_from_now(config) -> None:
    """A wait that began later than now counts from now: never longer than set, and never cut
    short: below Y since 5010 s, the clock back at 100 s: off 120 s after that, not at once and
    not 5000 s later."""
    steps = [step(5000.0, 60.0), *seq(5010.0, 5100.0, lambda t: step(t, 20.0))]
    steps += seq(100.0, 230.0, lambda t: step(t, 20.0))
    _state, decisions = run(steps, config)
    by_index = list(zip(steps, decisions, strict=True))
    back = [(s.now, d) for s, d in by_index[-14:]]
    assert all(heats(d) for t, d in back if t < 220.0)
    assert off(dict(back)[220.0])


@PATHS
def test_openings_given_for_a_room_more_than_once_and_a_zone_twice_do_not_crash(config) -> None:
    two = (zone(0.0, True, "a"), zone(0.0, True, "a"))
    rooms = (guard_room("a", valve("a-v", 60.0)), guard_room("a", valve("a-v", 60.0)))
    _state, [decision] = run([step(0.0, openings=rooms, zones=two)], config)
    assert decision.guard.sum_pct == pytest.approx(60.0)


@pytest.mark.parametrize("config", [WATER, RELAY], ids=["water", "relay"])
def test_the_guard_never_raises_on_empty_rooms_and_no_zones(config) -> None:
    _state, decisions = run([step(0.0, openings=(), zones=()), step(10.0, 60.0, zones=())], config)
    assert all(d.command is None or not d.command.ch_enable for d in decisions)
