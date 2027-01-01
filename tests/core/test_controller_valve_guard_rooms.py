"""W61: the guard of open valves with relays, rooms outside the boiler, circuits run by other
automation, mixing valves and the second circuit — at control's level (``core.controller.decide``)
(R2, R5, R8, R12, "Which openings count", ``docs/en/development/plans/plan-w61-enough-flow.md``).

Written from the plan and the second wave's contract, not from the code; the helpers are
``valve_guard_support``'s. Every test asserts what is written to the boiler, the mode, the reasons
and the guard's state.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    ControlMode,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus

from .test_controller_mixing import CONFIG as MIXED_HOUSE
from .test_controller_mixing import step as mixed_step
from .test_controller_own_water import config as own_config
from .test_controller_own_water import heating, straight_floor
from .test_controller_own_water import step as own_step
from .test_controller_second_circuit import EMS_ESP, ESPHOME
from .valve_guard_support import (
    GUARD,
    PATHS,
    PLAIN_TANK,
    TANK,
    TANK_WAY,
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


# --- a relay room calling alone: T, VT's delay and the start (R2, R12) --------------------------


def relay_step(t: float, delay: float, **kw):
    """One relay room calling alone, its relay on since 0; VT's central boiler waits its
    activation delay of ``delay`` seconds from 0 and then calls."""
    waiting = t < delay
    kw.setdefault("vt_heat", not waiting)
    kw.setdefault("vt_delay", waiting)
    kw.setdefault("vt_delay_s", delay)
    return step(
        t,
        openings=(guard_room("z", relay("z-r", True, 0.0)),),
        zones=(relay_zone(t),),
        vt_delay_at=0.0,
        **kw,
    )


def times_to(end: float) -> list[float]:
    """Steps every 10 s up to just before ``end``, then every second around it."""
    coarse = [float(t) for t in range(0, int(end) - 3, 10)]
    fine = [float(t) for t in range(max(0, int(end) - 3), int(end) + 3)]
    return sorted({0.0, *coarse, *fine})


def first_heat(steps, config) -> float | None:
    _state, decisions = run(steps, config)
    return next((s.now for s, d in zip(steps, decisions, strict=True) if heats(d)), None)


@PATHS
@pytest.mark.parametrize("own_min", [0, 3, 10])
@pytest.mark.parametrize("delay", [0.0, 120.0, 300.0, 600.0])
def test_the_start_comes_at_the_later_of_the_opening_time_and_vts_delay(
    config, own_min, delay
) -> None:
    """R2, R12: one relay room calling alone. T is the longer of VT's activation delay (at most
    5 minutes of it) and SB's own field; VT waits its delay as well (uncapped), so the start
    comes at the later of the two — never at their sum —, and one second less starts nothing."""
    opening = max(min(delay, 300.0), own_min * 60.0)
    expected = max(delay, opening)
    steps = [relay_step(t, delay) for t in times_to(expected)]
    start = first_heat(steps, with_guard(config, opening_min=own_min))
    assert start == expected


@PATHS
@pytest.mark.parametrize(
    ("told", "expected"),
    [(120.0, 120.0), (290.0, 290.0), (300.0, 300.0), (310.0, 300.0), (900.0, 300.0)],
)
def test_only_five_minutes_of_vts_delay_count_as_the_opening_time(config, told, expected) -> None:
    """R2: where VT's helper is on already (another decider, ZBD without the sensor) the start
    comes after T alone, and at most 5 minutes of VT's delay count. The field at 0 leaves VT's
    delay alone, whatever the field's default would be."""
    cfg = with_guard(config, opening_min=0)
    steps = [relay_step(t, 0.0, vt_delay_s=told) for t in times_to(expected)]
    assert first_heat(steps, cfg) == expected


@PATHS
@pytest.mark.parametrize(
    ("told", "own_min", "expected"),
    [
        (60.0, 3, 180.0),  # VT's is shorter: the field counts, never VT's short one
        (180.0, 3, 180.0),
        (240.0, 3, 240.0),  # VT's is longer: it counts
        (600.0, 3, 300.0),  # capped at 5 minutes
        (600.0, 8, 480.0),  # the field above 5 minutes counts whole
        (120.0, 10, 600.0),
        (0.0, 0, 0.0),  # neither: a relay that is on is open
    ],
)
def test_the_opening_time_is_the_longer_of_vts_delay_and_the_field(
    config, told, own_min, expected
) -> None:
    """R2, the decision of the opening time, on both paths, VT's helper on all along: a start no
    sooner than the time that counts, none later."""
    cfg = with_guard(config, opening_min=own_min)
    steps = [relay_step(t, 0.0, vt_delay_s=told) for t in times_to(expected)]
    assert first_heat(steps, cfg) == expected


@PATHS
def test_vts_short_delay_never_starts_heating_before_the_field_is_over(config) -> None:
    """VT's delay 60 s, the field 3 minutes, VT's helper on: nothing heats before 3 minutes, and
    every step before it says a valve is still opening — also in the seconds after VT's delay."""
    steps = [relay_step(t, 0.0, vt_delay_s=60.0) for t in range(0, 180, 5)]
    _state, decisions = run(steps, config)
    for decision in decisions:
        assert off(decision)
        assert decision.guard.status is GuardStatus.OPENING
        assert decision.may_start is False
    _state, [started] = run([relay_step(180.0, 0.0, vt_delay_s=60.0)], config, _state)
    assert heats(started)


@PATHS
def test_with_the_field_at_zero_vts_delay_is_the_time(config) -> None:
    cfg = with_guard(config, opening_min=0)
    steps = [relay_step(float(t), 0.0, vt_delay_s=90.0) for t in range(0, 90, 5)]
    _state, decisions = run(steps, cfg)
    assert not any(heats(d) for d in decisions)
    assert first_heat([*steps, relay_step(90.0, 0.0, vt_delay_s=90.0)], cfg) == 90.0


HUGE = 10**400


def _id(value: object) -> str:
    return f"{type(value).__name__}-{str(value)[:8]}"


@PATHS
@pytest.mark.parametrize(
    "told", [HUGE, -HUGE, float("nan"), float("inf"), float("-inf"), "240", [], {}], ids=_id
)
def test_a_wrong_vt_delay_never_crashes_and_never_starts_early(config, told) -> None:
    """Wrong VT delay: no step fails, nothing heats before the field's 3 minutes, and the start
    comes — never held for ever, never at once. A huge whole number as VT's delay may read as a
    long one (5 minutes at most count)."""
    steps = [relay_step(t, 0.0, vt_delay_s=told) for t in times_to(300.0)]
    start = first_heat(steps, config)
    assert start is not None
    assert 180.0 <= start <= 300.0


@PATHS
@pytest.mark.parametrize("told", [None, 0.0, 240.0, HUGE, float("nan")], ids=_id)
@pytest.mark.parametrize("own_min", [HUGE, float("nan"), "3", True, -1, 11], ids=_id)
def test_a_wrong_field_beside_any_vt_delay_never_crashes_and_holds_nothing_for_ever(
    config, told, own_min
) -> None:
    """A field that cannot be used (stored, it switches the guard off with a repair): no step
    fails whatever VT says, and a relay that is on is never held for ever — the boiler heats."""
    cfg = with_guard(config, opening_min=own_min)
    steps = [relay_step(t, 0.0, vt_delay_s=told) for t in times_to(300.0)]
    assert first_heat(steps, cfg) is not None


@PATHS
@pytest.mark.parametrize(
    "told", [None, 0.0, -30.0, float("nan"), float("inf"), "120", True], ids=repr
)
def test_a_delay_that_is_no_usable_number_leaves_the_field(config, told) -> None:
    """Wrong input: VT's delay missing, 0, negative, NaN, infinite, a text or a flag is no time:
    T is the field's 3 minutes, and the boiler starts then, not at once and not never."""
    steps = [relay_step(t, 0.0, vt_delay_s=told) for t in times_to(180.0)]
    assert first_heat(steps, config) == 180.0


@PATHS
def test_a_relay_opening_is_no_hold_and_says_so(config) -> None:
    """R12: while only a relay is still opening the reason is "a valve is still opening", the
    guard is ``opening``, ``may_start`` is false and nothing is held."""
    steps = [relay_step(t, 0.0) for t in (0.0, 60.0, 120.0, 179.0)]
    state, decisions = run(steps, config)
    for decision in decisions:
        assert off(decision)
        assert decision.mode is ControlMode.IDLE
        assert decision.guard.status is GuardStatus.OPENING
        assert Reason.VALVES_OPENING in decision.reasons
        assert decision.may_start is False
        assert decision.held is None
    _state, [started] = run([relay_step(180.0, 0.0)], config, state)
    assert heats(started)
    assert started.may_start is True


@PATHS
def test_a_relay_on_for_less_than_the_time_never_starts_the_boiler_alone(config) -> None:
    """R12: a relay on for a part of its cycle shorter than T — 2 minutes of a 10-minute cycle —
    starts nothing: it is on, off, on again, each time too short."""

    def cycle(t: float):
        phase = t % 600.0
        on = phase < 120.0
        openings = (guard_room("z", relay("z-r", on, t - phase if on else None)),)
        return step(t, openings=openings, zones=(relay_zone(t),), vt_heat=True)

    _state, decisions = run(seq(0.0, 3600.0, cycle), config)
    assert not any(heats(d) for d in decisions)
    assert decisions[-1].guard.status in (GuardStatus.HELD, GuardStatus.OPENING)


def cycling(t: float, half_s: float = 300.0):
    """A relay room whose relay is on for ``half_s`` of every twice that, VT's helper on."""
    phase = t % (2 * half_s)
    on = phase < half_s
    openings = (guard_room("z", relay("z-r", on, t - phase if on else None)),)
    return step(t, openings=openings, zones=(relay_zone(t),), vt_heat=True)


@PATHS
def test_a_two_minute_wait_stops_the_burn_in_every_off_part_of_a_ten_minute_cycle(config) -> None:
    """The trials' point (fact 36): with W 2 minutes the burn stops in the off part of each cycle
    and starts again only once the relay has been on for T — 6 starts an hour."""
    steps = seq(0.0, 3590.0, cycling)
    _state, decisions = run(steps, config)
    for one, decision in zip(steps, decisions, strict=True):
        assert heats(decision) is (180.0 <= one.now % 600.0 < 420.0), one.now
    starts = sum(1 for a, b in pairwise(decisions) if not heats(a) and heats(b))
    assert starts == 6


def uneven(t: float, on_s: float = 420.0, off_s: float = 170.0):
    """A relay room whose relay is on for ``on_s`` of every ``on_s + off_s``, VT's helper on."""
    phase = t % (on_s + off_s)
    on = phase < on_s
    openings = (guard_room("z", relay("z-r", on, t - phase if on else None)),)
    return step(t, openings=openings, zones=(relay_zone(t),), vt_heat=True)


@PATHS
def test_a_ten_minute_wait_goes_through_an_off_part_of_under_three_minutes(config) -> None:
    """With W 10 minutes a relay that is off for under 3 minutes: after the first start the burn
    never stops — the sum is 0 for the off part and T, 5 minutes at most, less than the wait, and
    the off part is shorter than the 3 minutes everything shut may last (rule 6b)."""
    cfg = with_guard(config, wait_min=10)
    steps = seq(0.0, 3590.0, uneven)
    _state, decisions = run(steps, cfg)
    pairs = list(zip(steps, decisions, strict=True))
    assert all(heats(d) for s, d in pairs if s.now >= 180.0)
    assert not any(heats(d) for s, d in pairs if s.now < 180.0)


@PATHS
def test_everything_shut_for_three_minutes_holds_heating_though_the_wait_is_ten(config) -> None:
    """Rule 6b: the same relay off for 5 minutes of a 10-minute cycle, W 10 minutes: the burn goes
    on for the first 3 minutes of the off part and is held from then on, and starts again only
    once the relay has been on for T — the hold at 3 minutes, not at W."""
    cfg = with_guard(config, wait_min=10)
    steps = seq(0.0, 3590.0, cycling)
    _state, decisions = run(steps, cfg)
    for one, decision in zip(steps, decisions, strict=True):
        assert heats(decision) is (180.0 <= one.now % 600.0 < 480.0), one.now


@PATHS
def test_with_a_bypass_everything_shut_does_not_hold_at_three_minutes_only_at_w(config) -> None:
    """Rule 6b left out where a bypass or a low-loss header is ticked (``ControlConfig.bypass``):
    the same relay, off for 5 minutes of 10, W 10 minutes — the burn goes on through the whole off
    part, from its first start (T = 3 minutes) on. Without the tick it is held at 3 minutes."""
    cfg = with_guard(replace(config, bypass=True), wait_min=10)
    steps = seq(0.0, 3590.0, cycling)
    _state, decisions = run(steps, cfg)
    for one, decision in zip(steps, decisions, strict=True):
        assert heats(decision) is (one.now >= 180.0), one.now
    plain = with_guard(config, wait_min=10)
    _state, plain_decisions = run(steps, plain)
    assert [heats(d) for d in plain_decisions] != [heats(d) for d in decisions]


@PATHS
def test_with_a_bypass_a_wait_of_two_minutes_still_holds_at_two_minutes(config) -> None:
    """The wait W is the bypass house's only limit: off from 300 s, W 2 minutes — held at 420."""
    cfg = with_guard(replace(config, bypass=True), wait_min=2)
    steps = seq(0.0, 3590.0, cycling)
    _state, decisions = run(steps, cfg)
    for one, decision in zip(steps, decisions, strict=True):
        if 290.0 <= one.now < 420.0:
            assert heats(decision) is True, one.now
        if 420.0 <= one.now < 600.0:
            assert heats(decision) is False, one.now


@PATHS
def test_a_change_of_vts_delay_acts_at_once_on_a_relay_that_is_opening(config) -> None:
    """R2: read at each step. A relay on for 100 s, T told 180 (the field): opening; VT's delay
    now 60 s: shorter than the field, so nothing changes — still opening until 180. With the
    field at 0, VT's delay is the time: 60 s counted at once. The other way, VT's delay 600 s
    (5 minutes of it count): opening until 300, as long as it is told."""
    before = [relay_step(float(t), 0.0, vt_delay_s=0.0) for t in range(0, 100, 10)]
    shorter = [relay_step(float(t), 0.0, vt_delay_s=60.0) for t in range(100, 180, 10)]
    _state, decisions = run([*before, *shorter], config)
    assert not any(heats(d) for d in decisions)
    assert first_heat([*before, *shorter, relay_step(180.0, 0.0, vt_delay_s=60.0)], config) == 180.0
    # VT's delay 240 s told at first, then no longer told at 100 s: T falls back to the field's
    # 180 s — no start before it, none held for ever.
    told_then_gone = [
        relay_step(float(t), 0.0, vt_delay_s=240.0 if t < 100 else None) for t in range(0, 200, 10)
    ]
    assert first_heat(told_then_gone, config) == 180.0
    # The same with the field at 0: VT's delay is the only time, and once it is gone no time is
    # left — a relay that is on is open.
    gone_at_zero = [
        relay_step(float(t), 0.0, vt_delay_s=240.0 if t < 100 else None) for t in range(0, 200, 10)
    ]
    assert first_heat(gone_at_zero, with_guard(config, opening_min=0)) == 100.0
    longer = [
        relay_step(float(t), 0.0, vt_delay_s=0.0 if t < 100 else 600.0) for t in range(0, 300, 10)
    ]
    start = first_heat([*longer, relay_step(300.0, 0.0, vt_delay_s=600.0)], config)
    assert start == 300.0


@PATHS
def test_a_longer_time_in_a_burn_stops_it_only_after_the_wait(config) -> None:
    """R2, R4: a relay that counted 100 counts 0 again when T grows past the time it has been on;
    the boiler stops only after W without a break — and not at all where it counts again first."""
    steps = [relay_step(float(t), 0.0, vt_delay_s=0.0) for t in range(0, 200, 10)]
    longer = seq(200.0, 330.0, lambda t: relay_step(t, 0.0, vt_delay_s=300.0))
    one_minute = with_guard(config, wait_min=1)
    _state, decisions = run([*steps, *longer], one_minute)
    by_time = {s.now: d for s, d in zip([*steps, *longer], decisions, strict=True)}
    assert heats(by_time[180.0])
    assert heats(by_time[250.0])
    assert off(by_time[260.0])
    # A relay on that would reach X once open: an opening time, no lack of open valves (rule 7).
    assert by_time[260.0].guard.status is GuardStatus.OPENING
    _state, decisions = run([*steps, *longer], config)  # W 2 minutes: the relay counts again at 300
    assert all(heats(d) for d in decisions[18:])


# --- rooms outside the boiler, and a device named twice ---------------------------------------


@PATHS
def test_a_room_outside_the_boiler_counts_its_valve_and_never_asks(config) -> None:
    """A room VT does not hand over (or marked outside on purpose) keeps its valve in the sum —
    water does flow there — and is never a room that asks: its valve lost locks nothing."""
    bypass_open = step(
        0.0,
        openings=(guard_room("z", valve("z-v", 30.0)), guard_room("bypass", valve("b-v", 100.0))),
    )
    _state, [decision] = run([bypass_open], config)
    assert heats(decision)
    assert decision.guard.sum_pct == pytest.approx(130.0)
    lost = step(
        0.0,
        openings=(guard_room("z", valve("z-v", 30.0)), guard_room("bypass", valve("b-v", None))),
    )
    _state, [decision] = run([lost], config)
    assert off(decision)
    assert decision.guard.status is GuardStatus.HELD
    assert decision.guard.lock_rooms == ()


@PATHS
def test_a_room_named_outside_asks_nothing_though_it_calls(config) -> None:
    cfg = replace(config, outside_zones=frozenset({"out"}))
    both = (zone(0.0, True, "z"), zone(0.0, True, "out"))
    openings = (guard_room("z", valve("z-v", 30.0)), guard_room("out", valve("o-v", None)))
    _state, [decision] = run([step(0.0, openings=openings, zones=both)], cfg)
    assert off(decision)
    assert decision.guard.status is GuardStatus.HELD  # not locked: the room outside asks nothing
    openings = (guard_room("z", valve("z-v", 30.0)), guard_room("out", valve("o-v", 100.0)))
    _state, [decision] = run([step(0.0, openings=openings, zones=both)], cfg)
    assert heats(decision)


@PATHS
@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
def test_a_device_two_rooms_name_counts_once_at_the_lower_reading(config, order) -> None:
    """Mixed-up input: one valve listed by two rooms, read 80 in one and 20 in the other: once,
    at 20 — below X, so no start; neither added up (100) nor the higher (80)."""
    readings = {"a": 80.0, "b": 20.0}
    rooms = tuple(guard_room(r, valve("shared", readings[r])) for r in order)
    zones = (zone(0.0, True, "a"), zone(0.0, True, "b"))
    _state, [decision] = run([step(0.0, openings=rooms, zones=zones)], config)
    assert off(decision)
    assert decision.guard.sum_pct == pytest.approx(20.0)


@PATHS
def test_a_valve_named_by_two_rooms_at_the_same_reading_counts_once(config) -> None:
    rooms = (guard_room("a", valve("shared", 30.0)), guard_room("b", valve("shared", 30.0)))
    zones = (zone(0.0, True, "a"), zone(0.0, True, "b"))
    _state, [decision] = run([step(0.0, openings=rooms, zones=zones)], config)
    assert off(decision)
    assert decision.guard.sum_pct == pytest.approx(30.0)


@PATHS
def test_a_room_listed_twice_counts_its_valve_once(config) -> None:
    rooms = (guard_room("z", valve("z-v", 30.0)), guard_room("z", valve("z-v", 30.0)))
    _state, [decision] = run([step(0.0, openings=rooms)], config)
    assert off(decision)
    assert decision.guard.sum_pct == pytest.approx(30.0)


@PATHS
def test_no_openings_at_all_is_a_sum_of_zero_not_a_crash(config) -> None:
    """Missing input: the control layer gave no room; the guard is on, the sum 0: held."""
    _state, decisions = run([step(t, openings=()) for t in (0.0, 10.0, 20.0)], config)
    assert not any(heats(d) for d in decisions)
    assert decisions[-1].guard.status is GuardStatus.HELD
    assert decisions[-1].guard.sum_pct == 0.0
    assert Reason.VALVES_TOO_CLOSED in decisions[-1].reasons


@PATHS
def test_a_room_with_no_state_of_its_own_does_not_crash_the_guard(config) -> None:
    """A room named in the openings that is in no zone, beside a zone with no room in the
    openings: both left as they are; the room that is named counts, the other holds."""
    only_room = step(0.0, openings=(guard_room("nobody", valve("n-v", 60.0)),))
    _state, [decision] = run([only_room], config)
    assert heats(decision)  # the valve counts; the zone calls for heat
    none_named = step(0.0, openings=())
    _state, [decision] = run([none_named], config)
    assert off(decision)


@PATHS
def test_a_room_vt_reloads_keeps_asking_for_ten_minutes_then_no_more(config) -> None:
    """R5, R6: VT reloading, its room shows as "not started" for a while; what it last told of
    asking stands for 10 minutes — a room whose valve cannot be read and asked a minute ago keeps
    the lock — and after that it is no longer known to ask."""
    asking = [step(float(t), None) for t in range(0, 110, 10)]

    def reloading(t: float):
        gone = ZoneState("z", heating_enabled=False, started=False, reported_at=t)
        return step(t, None, zones=(gone,), vt_heat=False)

    _state, decisions = run([*asking, *seq(110.0, 720.0, reloading)], config)
    times = [*range(0, 110, 10), *range(110, 730, 10)]
    by_time = dict(zip(times, decisions, strict=True))
    assert by_time[100].guard.status is GuardStatus.LOCKED
    assert by_time[400].guard.status is GuardStatus.LOCKED
    assert by_time[690].guard.status is GuardStatus.LOCKED
    assert by_time[720].guard.status is GuardStatus.HELD


# --- circuits run by other automation (R8) -----------------------------------------------------


@PATHS
def test_a_ticked_circuit_heats_while_the_rooms_are_held_and_is_no_burn_for_them(config) -> None:
    """R8: rooms at 30 and asking, VT calling, a ticked tank asking: the boiler heats for the
    tank, the guard is still too closed for the rooms, and the burn is not the rooms'."""
    cfg = replace(config, other_automation=(TANK,))
    state, [decision] = run([step(0.0, 30.0, circuit_requests=TANK_ASKS)], cfg)
    assert heats(decision)
    assert decision.guard.status is GuardStatus.HELD
    assert state.heats_rooms is False
    assert decision.held is not None
    assert decision.may_start is False


@PATHS
def test_a_ticked_circuit_that_stops_asking_ends_the_burn_at_once_the_rooms_need_x(config) -> None:
    """R8: rooms between Y and X beside a passing circuit do not keep the boiler on after it."""
    cfg = replace(config, other_automation=(TANK,))
    asking = [step(float(t), 40.0, circuit_requests=TANK_ASKS) for t in range(0, 100, 10)]
    stopped = [step(100.0, 40.0, circuit_requests={"tank": False})]
    _state, decisions = run([*asking, *stopped], cfg)
    assert all(heats(d) for d in decisions[:-1])
    assert off(decisions[-1])
    assert decisions[-1].guard.status is GuardStatus.HELD


@PATHS
def test_a_ticked_circuit_beside_rooms_at_x_heats_for_both_and_the_rooms_go_on(config) -> None:
    """Rooms at X or above start the boiler too: the burn is theirs as well, and goes on between
    Y and X after the circuit stops."""
    cfg = replace(config, other_automation=(TANK,))
    steps = [step(0.0, 60.0, circuit_requests=TANK_ASKS)]
    state, _ = run(steps, cfg)
    assert state.heats_rooms is True
    later = [step(10.0, 40.0, circuit_requests={"tank": False}), step(20.0, 40.0)]
    _state, decisions = run(later, cfg, state)
    assert all(heats(d) for d in decisions)


@PATHS
def test_a_circuit_without_the_tick_does_not_pass(config) -> None:
    cfg = replace(config, other_automation=(PLAIN_TANK,))
    _state, [decision] = run([step(0.0, 30.0, circuit_requests=TANK_ASKS)], cfg)
    assert off(decision)
    assert Reason.CIRCUIT_ASKS not in decision.reasons


@PATHS
def test_a_circuit_that_asks_only_through_its_rooms_never_passes(config) -> None:
    """R8: no request entity, so no way of its own: ticked or not, it is held as the rooms are."""
    ticked = OtherAutomation("floor", zones=frozenset({"z"}), needed=40.0, own_way=True)
    cfg = replace(config, other_automation=(ticked,))
    _state, [decision] = run([step(0.0, 30.0, vt_heat=False)], cfg)
    assert off(decision)
    assert Reason.CIRCUIT_ASKS not in decision.reasons


@PATHS
@pytest.mark.parametrize(
    ("way", "heated", "status", "unread"),
    [
        (True, True, GuardStatus.HELD, ()),  # on, open: the way is there
        (False, False, GuardStatus.HELD, ()),  # off, closed, opening, anything else: not open
        (None, False, GuardStatus.LOCKED, ("tank",)),  # unavailable, unknown: locks
    ],
    ids=["open", "not_open", "unreadable"],
)
def test_a_way_entity_decides_whether_the_circuit_passes(
    config, way, heated, status, unread
) -> None:
    cfg = replace(config, other_automation=(TANK_WAY,))
    one = step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS, circuit_ways={"tank": way})
    _state, [decision] = run([one], cfg)
    assert heats(decision) is heated
    assert decision.guard.status is status
    assert decision.unread_ways == unread


@PATHS
def test_an_unreadable_way_locks_with_the_locks_reason_and_a_missing_one_the_same(config) -> None:
    cfg = replace(config, other_automation=(TANK_WAY,))
    for ways in ({"tank": None}, {}):
        one = step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS, circuit_ways=ways)
        _state, [decision] = run([one], cfg)
        assert off(decision)
        assert decision.guard.status is GuardStatus.LOCKED
        assert Reason.VALVES_NOT_KNOWN in decision.reasons
        assert decision.unread_ways == ("tank",)


@PATHS
def test_an_unreadable_way_locks_nothing_while_the_rooms_heat_or_the_circuit_is_quiet(
    config,
) -> None:
    """The lock comes with a hold: rooms at X start and the boiler heats; a circuit that does not
    ask has no way to read. The unread way is still told while the guard is on."""
    cfg = replace(config, other_automation=(TANK_WAY,))
    free = step(0.0, 60.0, circuit_requests=TANK_ASKS, circuit_ways={"tank": None})
    _state, [decision] = run([free], cfg)
    assert heats(decision)
    assert decision.guard.status is GuardStatus.FREE
    quiet = step(
        0.0, 30.0, calls=False, circuit_requests={"tank": False}, circuit_ways={"tank": None}
    )
    _state, [decision] = run([quiet], cfg)
    assert off(decision)
    assert decision.guard.status is GuardStatus.HELD
    assert decision.unread_ways == ()


@PATHS
def test_a_way_entity_without_the_tick_is_not_consulted(config) -> None:
    cfg = replace(config, other_automation=(replace(TANK_WAY, own_way=False),))
    one = step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS, circuit_ways={"tank": True})
    _state, [decision] = run([one], cfg)
    assert off(decision)
    assert decision.unread_ways == ()


@PATHS
@pytest.mark.parametrize("way", ["open", "on", 1, 0, float("nan")], ids=repr)
def test_a_way_of_a_wrong_kind_never_passes_and_never_crashes(config, way) -> None:
    """Wrong input: only a true "open" passes; a text, a number or NaN does not."""
    cfg = replace(config, other_automation=(TANK_WAY,))
    one = step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS, circuit_ways={"tank": way})
    _state, [decision] = run([one], cfg)
    assert off(decision)


@PATHS
def test_readings_of_circuits_nobody_knows_are_ignored(config) -> None:
    """Mixed-up input: requests and ways of circuits that are not in the settings change
    nothing; the ticked one asks by its own."""
    cfg = replace(config, other_automation=(TANK_WAY,))
    one = step(
        0.0,
        30.0,
        calls=False,
        circuit_requests={"ghost": True, "tank": True},
        circuit_ways={"ghost": None, "tank": True},
    )
    _state, [decision] = run([one], cfg)
    assert heats(decision)
    assert decision.unread_ways == ()


@PATHS
def test_no_unread_way_is_told_with_the_guard_off(config) -> None:
    cfg = replace(config, other_automation=(TANK_WAY,), valve_guard=None)
    one = step(0.0, 30.0, calls=False, circuit_requests=TANK_ASKS, circuit_ways={"tank": None})
    _state, [decision] = run([one], cfg)
    assert decision.unread_ways == ()
    assert heats(decision)  # the tank asks, as before


def tank_house(plain: bool):
    """The floor on its own water, the radiators on the curve, a tank asking — the water the boiler
    gives is chosen from who claims it."""
    tank = OtherAutomation("tank", requests=True, needed=30.0, own_way=not plain)
    return own_config(straight_floor(), other_automation=(tank,), valve_guard=GUARD)


def guarded(t: float, percent: float):
    return own_step(
        t,
        calls=("bath",),
        openings=(guard_room("bath", valve("b-v", percent)),),
        circuit_requests=TANK_ASKS,
    )


def test_a_circuit_that_does_not_pass_claims_no_water_while_the_guard_holds() -> None:
    """R8, "Which openings count": while the guard holds the rooms' claims on the water end; a
    circuit that passes is named among those that set it, one that does not is not, and the floor
    room whose heat is held is not either."""
    _state, [passing] = run([guarded(0.0, 30.0)], tank_house(plain=False))
    assert heating(passing) is True
    assert passing.water_source is not None
    assert "tank" in passing.water_source.groups
    assert "floor" not in passing.water_source.groups
    _state, [held] = run([guarded(0.0, 30.0)], tank_house(plain=True))
    assert heating(held) is False
    assert held.water_source is not None
    assert "tank" not in held.water_source.groups
    assert "floor" not in held.water_source.groups


# --- mixing valves the plugin runs ("Which openings count") ------------------------------------

MIXED = replace(MIXED_HOUSE, valve_guard=GUARD)
FLOOR_SAFE = frozenset({"floor"})


def mixed_rooms(living: float, bath: float):
    """The radiators' room on the main curve, the floor's room on the mixed circuit."""
    return (
        guard_room("living", valve("l-v", living)),
        guard_room("bath", valve("b-v", bath), circuit="floor"),
    )


def test_a_mixing_valve_closed_for_safety_counts_its_rooms_as_shut_and_the_burn_stops() -> None:
    """In a burn the floor's 80 % counts 0 once its valve is closed for safety: the living room's
    10 % is below Y, and heating stops after W — no water passes the floor, whatever its valves
    read."""
    start = [mixed_step(float(t), openings=mixed_rooms(10.0, 80.0)) for t in range(0, 70, 10)]
    safe = [
        mixed_step(float(t), openings=mixed_rooms(10.0, 80.0), mixing_closed=FLOOR_SAFE)
        for t in range(70, 200, 10)
    ]
    _state, decisions = run([*start, *safe], MIXED)
    by_time = {s.now: d for s, d in zip([*start, *safe], decisions, strict=True)}
    assert all(heats(by_time[float(t)]) for t in range(0, 70, 10))
    assert by_time[180.0].guard.sum_pct == pytest.approx(10.0)
    assert heats(by_time[180.0])
    assert off(by_time[190.0])
    assert by_time[190.0].guard.status is GuardStatus.HELD


def test_no_start_while_a_mixing_valve_stays_closed_for_safety_over_an_hour() -> None:
    """The floor alone calls, its valves open, its mixing valve closed for safety: the sum is 0
    and the boiler does not start — for an hour, with no loop —; once the valve is safe again it
    does."""
    shut = [
        mixed_step(
            float(t),
            living=False,
            openings=mixed_rooms(0.0, 80.0),
            mixing_closed=FLOOR_SAFE,
        )
        for t in range(0, 3600, 10)
    ]
    state, decisions = run(shut, MIXED)
    assert not any(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.HELD}
    assert Reason.VALVES_TOO_CLOSED in decisions[-1].reasons
    back = mixed_step(3600.0, living=False, openings=mixed_rooms(0.0, 80.0))
    _state, [after] = run([back], MIXED, state)
    assert heats(after)


def test_a_mixing_valve_closed_by_the_hold_itself_does_not_stop_the_house_starting() -> None:
    """The hold ended the floor's claim and closed its valve; the floor room calls with its valves
    open: for a start they count as they stand, the boiler starts, and once it heats the claim is
    back and the burn is not stopped half an hour later."""
    steps = seq(0.0, 1800.0, lambda t: mixed_step(t, living=False, openings=mixed_rooms(0.0, 80.0)))
    _state, decisions = run(steps, MIXED)
    assert heats(decisions[0])
    assert all(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.FREE}


def test_the_floor_starts_the_house_after_a_hold_too() -> None:
    """After a hold — the floor's valves too closed for a while — the floor alone at 80 % starts
    the boiler at once."""
    held = [
        mixed_step(float(t), living=False, openings=mixed_rooms(0.0, 30.0))
        for t in range(0, 60, 10)
    ]
    start = mixed_step(60.0, living=False, openings=mixed_rooms(0.0, 80.0))
    _state, decisions = run([*held, start], MIXED)
    assert not any(heats(d) for d in decisions[:-1])
    assert heats(decisions[-1])


def test_a_mixing_valve_closed_with_none_of_its_rooms_calling_counts_0_and_starts_no_loop() -> None:
    """The floor's valve reads 90 % but its rooms do not call: its mixing valve is shut, so it
    counts 0 — beside another circuit at 20 %, below X. The boiler does not start, and over an hour
    never swings: it would if the 90 % counted for the start and not for going on."""
    steps = seq(
        0.0,
        3600.0,
        lambda t: mixed_step(t, living=True, bath=False, openings=mixed_rooms(20.0, 90.0)),
    )
    _state, decisions = run(steps, MIXED)
    assert not any(heats(d) for d in decisions)
    assert {d.guard.status for d in decisions} == {GuardStatus.HELD}
    assert decisions[-1].guard.sum_pct == pytest.approx(20.0)


def test_the_mixed_circuits_claim_on_the_water_ends_with_the_hold_and_a_passing_circuit_heats() -> (
    None
):
    """While the guard holds and a ticked tank heats, the floor room that calls claims no water:
    its circuit does not heat and asks the boiler for nothing."""
    tank = OtherAutomation("tank", requests=True, needed=30.0, own_way=True)
    house = replace(MIXED, other_automation=(tank,))
    one = mixed_step(0.0, living=False, openings=mixed_rooms(0.0, 30.0), circuit_requests=TANK_ASKS)
    _state, [decision] = run([one], house)
    assert heats(decision)
    [floor] = decision.mixing
    assert floor.claims is False
    assert floor.need is None


# --- the second circuit the boiler mixes itself -------------------------------------------------

SECOND = pytest.mark.parametrize("house", [ESPHOME, EMS_ESP], ids=["esphome", "ems_esp"])


def floor_alone(t: float, percent: float, **kw):
    """The floor's room calls alone; its one valve reads ``percent``."""
    return own_step(t, calls=("bath",), openings=(guard_room("bath", valve("b-v", percent)),), **kw)


@SECOND
def test_the_second_circuit_starts_with_enough_open_and_is_held_with_too_little(house) -> None:
    """One sum for the house: the floor's valve at 80 starts the boiler, its circuit enabled; at 30
    nothing is enabled, neither circuit."""
    house = replace(house, valve_guard=GUARD)
    _state, [free] = run([floor_alone(0.0, 80.0)], house)
    assert free.second is not None
    assert free.second.boiler is True
    _state, [held] = run([floor_alone(0.0, 30.0)], house)
    assert heating(held) is False
    assert held.second is not None
    assert held.second.boiler is False
    assert Reason.VALVES_TOO_CLOSED in held.reasons


@SECOND
def test_the_guards_stop_reaches_the_second_circuit_at_the_same_second(house) -> None:
    """In a burn with the second circuit alone on, the wait ends with the circuit off, at the same
    step as for the first — I23's and I26's holds are not there to keep it on."""
    house = replace(house, valve_guard=GUARD)
    steps = [floor_alone(0.0, 80.0), *seq(10.0, 130.0, lambda t: floor_alone(t, 20.0))]
    _state, decisions = run(steps, house)
    by_time = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert by_time[120.0].second is not None
    assert by_time[120.0].second.boiler is True
    assert by_time[130.0].second is not None
    assert by_time[130.0].second.boiler is False
    assert heating(by_time[130.0]) is False


@SECOND
def test_a_burn_between_y_and_x_on_the_second_circuit_alone_goes_on_through_a_draw(house) -> None:
    house = replace(house, valve_guard=GUARD)
    steps = [floor_alone(0.0, 80.0, flame=True)]
    steps += [
        floor_alone(float(t), 40.0, flame=True, dhw=(t % 60 < 30)) for t in range(10, 600, 10)
    ]
    _state, decisions = run(steps, house)
    assert all(d.second is not None and d.second.boiler for d in decisions)
