"""W61.3: the guard of open valves (``core/valve_guard.py``), pure.

Written from ``docs/en/development/plans/plan-w61-enough-flow.md`` (R1 to R6, R9, R10, R12, R27's
neighbours: "Which openings count", "The settings", "Tests" → "The guard, the times, the rooms, in
core") and the first wave's contract, sections A and B with "Changes after the first reports" —
never from the code. What the contract fixes and these tests rely on:

- ``guard_problem`` (bounds only, never the step), ``opening_time_s`` (R2) and ``room_asks``;
- ``follow_guard(previous, config, rooms, now, *, heating, opening_s, unread_ways)`` and the state
  it returns (``status``, ``holding``, ``since``, ``sum_pct``, ``start``, ``stop``, ``not_known``,
  ``lock_rooms``, ``below_since``, ``started_at``, ``all_read``, ``relays_on``);
- the statuses ``off``, ``invalid``, ``free``, ``opening``, ``held``, ``locked``; the ways
  ``open``, ``shut_safety``, ``shut_idle``.

Each rule has positive tests and negative ones at every place data enters: a stored number (text,
bool, NaN, infinite, missing, out of range, swapped, contradictory), a reading (unreadable, junk),
a clock (a time later than now), the rooms (duplicated, contradictory). Each asserts at control's
level — ``holding`` and the status, and that nothing raises — and the closed-loop runs at the end
hold the guard's three promises over a day of 10-second steps.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GAP_PCT,
    OPENING_DEFAULT_MIN,
    OPENING_MAX_MIN,
    OPENING_MIN_MIN,
    READ_ALL_S,
    SHUT_PCT,
    START_DEFAULT_PCT,
    START_MAX_PCT,
    START_MIN_PCT,
    STEP_PCT,
    STOP_DEFAULT_PCT,
    STOP_MIN_PCT,
    VT_OPENING_MAX_S,
    WAIT_DEFAULT_MIN,
    WAIT_DEFAULT_RELAY_MIN,
    WAIT_MAX_MIN,
    WAIT_MIN_MIN,
    GuardConfig,
    GuardProblem,
    GuardRoom,
    GuardState,
    GuardStatus,
    Opening,
    RoomWay,
    follow_guard,
    guard_problem,
    open_sum,
    opening_time_s,
    room_asks,
)

MIN = 60.0
HOUR = 3600.0
T0 = 1_000_000.0  # a realistic clock
T_S = 180.0  # the opening time, 3 minutes

FREE = GuardStatus.FREE
OPENING = GuardStatus.OPENING
HELD = GuardStatus.HELD
LOCKED = GuardStatus.LOCKED

CFG = GuardConfig(on=True, start=50.0, stop=25.0, opening_min=3, wait_min=2)

JUNK: list[Any] = [None, True, False, "50", "", "abc", math.nan, math.inf, -math.inf, [], {}]


def cfg(
    start: Any = 50.0, stop: Any = 25.0, opening_min: Any = 3, wait_min: Any = 2
) -> GuardConfig:
    return GuardConfig(on=True, start=start, stop=stop, opening_min=opening_min, wait_min=wait_min)


def valve(dev: str, pct: Any, *, shut_at: Any = 0.0, held: bool = False) -> Opening:
    return Opening(dev, percent=pct, shut_at=shut_at, held=held)


def relay(dev: str, on: Any = True, *, on_since: Any = None, held: bool = False) -> Opening:
    return Opening(dev, relay=True, on=on, on_since=on_since, held=held)


def room(rid: str, *openings: Opening, asks: bool = True, **kw: Any) -> GuardRoom:
    return GuardRoom(rid, openings=tuple(openings), asks=asks, **kw)


def step(
    previous: GuardState,
    rooms: Sequence[GuardRoom],
    t: float,
    *,
    heating: bool = False,
    config: GuardConfig | None = CFG,
    opening_s: Any = T_S,
    unread_ways: Sequence[str] = (),
    bypass: Any = False,
) -> GuardState:
    return follow_guard(
        previous,
        config,
        rooms,
        t,
        heating=heating,
        opening_s=opening_s,
        unread_ways=unread_ways,
        bypass=bypass,
    )


def first(rooms: Sequence[GuardRoom], **kw: Any) -> GuardState:
    """The first step at T0, from nothing."""
    return step(GuardState(), rooms, T0, **kw)


def total(rooms: Sequence[GuardRoom], **kw: Any) -> float | None:
    return first(rooms, **kw).sum_pct


def walk(
    previous: GuardState,
    rooms: Sequence[GuardRoom] | Callable[[float], Sequence[GuardRoom]],
    t_from: float,
    t_to: float,
    *,
    heating: bool | Callable[[float, GuardState], bool] = False,
    every: float = 10.0,
    **kw: Any,
) -> list[tuple[float, GuardState]]:
    """Steps from ``t_from`` to ``t_to`` inclusive, ``every`` seconds."""
    out: list[tuple[float, GuardState]] = []
    t = t_from
    state = previous
    while t <= t_to + 1e-9:
        r = rooms(t) if callable(rooms) else rooms
        h = heating(t, state) if callable(heating) else heating
        state = step(state, r, t, heating=h, **kw)
        out.append((t, state))
        t += every
    return out


def statuses(run: list[tuple[float, GuardState]]) -> set[GuardStatus]:
    return {s.status for _, s in run}


def cfg_w(wait_min: float) -> GuardConfig:
    return cfg(wait_min=wait_min)


# --- the names and numbers the contract fixes ----------------------------------------------------


def test_the_fixed_numbers_and_names() -> None:
    assert (START_MIN_PCT, START_MAX_PCT, START_DEFAULT_PCT) == (20.0, 100.0, 50.0)
    assert (STOP_MIN_PCT, STOP_DEFAULT_PCT, GAP_PCT, STEP_PCT) == (5.0, 25.0, 10.0, 5.0)
    assert (OPENING_MIN_MIN, OPENING_MAX_MIN, OPENING_DEFAULT_MIN) == (0, 10, 3)
    assert (WAIT_MIN_MIN, WAIT_MAX_MIN, WAIT_DEFAULT_MIN, WAIT_DEFAULT_RELAY_MIN) == (1, 15, 2, 10)
    assert (VT_OPENING_MAX_S, SHUT_PCT, READ_ALL_S) == (300.0, 5.0, 600.0)
    assert [p.value for p in GuardProblem] == ["start", "stop", "opening", "wait"]
    assert {s.name: s.value for s in GuardStatus} == {
        "OFF": "off",
        "INVALID": "invalid",
        "FREE": "free",
        "OPENING": "opening",
        "HELD": "held",
        "LOCKED": "locked",
        "SMALL_ROOMS": "small_rooms",  # W66
    }
    assert {w.name: w.value for w in RoomWay} == {
        "OPEN": "open",
        "SHUT_SAFETY": "shut_safety",
        "SHUT_IDLE": "shut_idle",
    }


def test_the_defaults_are_valid_and_the_state_starts_off() -> None:
    config = GuardConfig()
    assert config.on is True
    assert (config.start, config.stop, config.opening_min, config.wait_min) == (50.0, 25.0, 3, 2)
    assert guard_problem(config.start, config.stop, config.opening_min, config.wait_min) is None
    assert guard_problem(50, 25, 3, WAIT_DEFAULT_RELAY_MIN) is None
    blank = GuardState()
    assert blank.status is GuardStatus.OFF
    assert blank.holding is False
    assert blank.sum_pct is None
    assert blank.below_since is None
    assert blank.started_at is None
    assert blank.all_read is False
    assert blank.relays_on == ()
    assert blank.not_known == ()


@pytest.mark.parametrize(
    ("status", "holding"),
    [
        (GuardStatus.OFF, False),
        (GuardStatus.INVALID, False),
        (GuardStatus.FREE, False),
        (GuardStatus.OPENING, True),
        (GuardStatus.HELD, True),
        (GuardStatus.LOCKED, True),
        (GuardStatus.SMALL_ROOMS, True),
    ],
)
def test_holding_is_opening_held_locked_or_small_rooms(status: GuardStatus, holding: bool) -> None:
    assert GuardState(status=status).holding is holding


# --- guard_problem: the bounds, never the step ---------------------------------------------------


@pytest.mark.parametrize(
    ("start", "stop", "expected"),
    [
        (20, 5, None),  # the lowest X with the lowest Y
        (20, 10, None),  # Y = X - 10
        (20, 11, GuardProblem.STOP),
        (19.9, 5, GuardProblem.START),
        (19, 5, GuardProblem.START),
        (100, 90, None),
        (100, 25, None),
        (100.1, 25, GuardProblem.START),
        (101, 25, GuardProblem.START),
        (50, 25, None),
        (50, 40, None),  # X - 10 is the last one allowed
        (50, 41, GuardProblem.STOP),  # X - 9
        (50, 45, GuardProblem.STOP),
        (50, 50, GuardProblem.STOP),  # Y equal to X
        (50, 60, GuardProblem.STOP),  # Y above X
        (50, 5, None),  # the lowest Y
        (50, 4.9, GuardProblem.STOP),
        (50, 0, GuardProblem.STOP),
        (50, -5, GuardProblem.STOP),
        (25, 50, GuardProblem.STOP),  # swapped
        (5, 50, GuardProblem.START),  # swapped, and X too low
    ],
)
def test_guard_problem_bounds_of_the_two_limits(start, stop, expected) -> None:
    assert guard_problem(start, stop, 3, 2) is expected


@pytest.mark.parametrize(
    ("opening", "wait", "expected"),
    [
        (0, 2, None),
        (10, 2, None),
        (3, 1, None),
        (3, 15, None),
        (-0.1, 2, GuardProblem.OPENING),
        (-1, 2, GuardProblem.OPENING),
        (10.1, 2, GuardProblem.OPENING),
        (11, 2, GuardProblem.OPENING),
        (3, 0.9, GuardProblem.WAIT),
        (3, 0, GuardProblem.WAIT),
        (3, -1, GuardProblem.WAIT),
        (3, 15.1, GuardProblem.WAIT),
        (3, 16, GuardProblem.WAIT),
        (15, 0, GuardProblem.OPENING),  # the two fields swapped: the opening time is named first
    ],
)
def test_guard_problem_bounds_of_the_two_times(opening, wait, expected) -> None:
    assert guard_problem(50, 25, opening, wait) is expected


def test_guard_problem_never_asks_for_the_step() -> None:
    """Only the bounds and the gap: a stored 52.5 or 27.3 (a °F answer) stays usable."""
    assert guard_problem(52.5, 27.3, 3.5, 2.5) is None
    assert guard_problem(33.3, 7.7, 0.5, 1.5) is None


@pytest.mark.parametrize("junk", JUNK)
def test_guard_problem_names_the_field_that_cannot_be_used(junk: Any) -> None:
    assert guard_problem(junk, 25, 3, 2) is GuardProblem.START
    assert guard_problem(50, junk, 3, 2) is GuardProblem.STOP
    assert guard_problem(50, 25, junk, 2) is GuardProblem.OPENING
    assert guard_problem(50, 25, 3, junk) is GuardProblem.WAIT


def test_guard_problem_contradictory_input_is_a_problem_not_a_crash() -> None:
    assert guard_problem(None, None, None, None) is not None
    assert guard_problem("a", "b", "c", "d") is not None
    assert guard_problem(math.nan, math.nan, math.nan, math.nan) is not None
    assert guard_problem(50, 50, 50, 50) is not None  # Y = X, and both times out of range
    assert guard_problem(10, 60, -1, 99) is not None


# --- opening_time_s: R2 --------------------------------------------------------------------------


# The owner's choice of 2027-01-01 ("1b", ``research/2026-12-31-plan-w61/fixes-8-opening-time.md``):
# T is the longer of VT's activation delay (at most 5 minutes of it) and the plugin's own field.

UNUSABLE_VT = [None, 0, 0.0, -1, -600, math.nan, math.inf, -math.inf, True, False, "180", "", []]
UNUSABLE_OWN = [None, True, False, "3", "", math.nan, math.inf, -math.inf, -1, 11, 10**400, [], {}]
HUGE_VT = [10**400, -(10**400), 10**30]


def _id(value: Any) -> str:
    """Stable, short test ids (a huge whole number's repr is very long)."""
    return f"{type(value).__name__}-{str(value)[:12]}"


@pytest.mark.parametrize(
    ("vt", "own", "expected_s"),
    [
        (0, 3, 180.0),  # the decision's table, row by row
        (None, 3, 180.0),
        (60, 3, 180.0),
        (180, 3, 180.0),
        (240, 3, 240.0),
        (600, 3, 300.0),
        (600, 8, 480.0),
        (120, 0, 120.0),
        (0, 0, 0.0),
        (None, 0, 0.0),
    ],
)
def test_the_opening_time_is_the_longer_of_vts_delay_and_the_field(vt, own, expected_s) -> None:
    assert opening_time_s(vt, own) == pytest.approx(expected_s)


@pytest.mark.parametrize(
    ("vt", "own", "expected_s"),
    [
        (179.0, 3, 180.0),
        (180.0, 3, 180.0),
        (181.0, 3, 181.0),  # VT's delay just above the field
        (299.0, 3, 299.0),
        (300.0, 3, 300.0),  # VT's delay at its cap
        (301.0, 3, 300.0),  # only 5 minutes of it count
        (10_000, 3, 300.0),
        (10_000, 0, 300.0),
        (0.5, 0, 0.5),
        (1, 0, 1.0),
        (299.0, 5, 300.0),  # the field at 5 minutes: the cap equals it
        (400.0, 5, 300.0),
        (400.0, 5.5, 330.0),  # the field above the cap counts whole
        (600.0, 10, 600.0),
        (10_000, 10, 600.0),
        (10, 2.5, 150.0),
    ],
)
def test_both_bounds_and_the_cap_of_vts_delay(vt, own, expected_s) -> None:
    assert opening_time_s(vt, own) == pytest.approx(expected_s)


def test_the_field_above_five_minutes_counts_whole_and_vts_delay_never_adds_to_it() -> None:
    for own in (6, 7.5, 8, 10):
        for vt in (None, 0, 60, 300, 600, 10_000):
            assert opening_time_s(vt, own) == pytest.approx(own * MIN)


@pytest.mark.parametrize("vt", UNUSABLE_VT, ids=_id)
@pytest.mark.parametrize(
    ("own", "expected"), [(0, 0.0), (1, 60.0), (3, 180.0), (10, 600.0), (2.5, 150.0)]
)
def test_without_a_usable_vt_delay_the_field_alone_counts(vt, own, expected) -> None:
    assert opening_time_s(vt, own) == pytest.approx(expected)


@pytest.mark.parametrize("own", UNUSABLE_OWN, ids=_id)
def test_a_field_that_cannot_be_used_counts_as_its_default_of_three_minutes(own) -> None:
    default = OPENING_DEFAULT_MIN * MIN
    assert default == 180.0
    for vt in UNUSABLE_VT:
        assert opening_time_s(vt, own) == pytest.approx(default), repr(vt)


@pytest.mark.parametrize("own", UNUSABLE_OWN, ids=_id)
@pytest.mark.parametrize(
    ("vt", "expected"),
    [(60, 180.0), (180, 180.0), (240, 240.0), (300, 300.0), (600, 300.0), (10_000, 300.0)],
)
def test_vts_delay_counts_where_it_is_longer_than_the_default_in_the_fields_place(
    vt, expected, own
) -> None:
    """The field unusable takes its default, 3 minutes, in its place: VT's delay then counts
    where it is longer, and the default where it is not."""
    assert opening_time_s(vt, own) == pytest.approx(expected)


@pytest.mark.parametrize("vt", HUGE_VT, ids=_id)
def test_a_huge_whole_number_as_vts_delay_never_raises(vt) -> None:
    for own in (0, 3, 10, None):
        value = opening_time_s(vt, own)
        assert math.isfinite(value)
        assert 0.0 <= value <= 600.0
    assert opening_time_s(10**30, 3) == pytest.approx(300.0)  # a large delay is capped
    assert opening_time_s(-(10**400), 3) == pytest.approx(180.0)  # never a usable delay


def test_both_sides_unusable_count_the_default_and_never_zero() -> None:
    for vt in UNUSABLE_VT:
        for own in UNUSABLE_OWN:
            assert opening_time_s(vt, own) == pytest.approx(180.0), (vt, own)


def test_both_sides_zero_give_no_opening_time() -> None:
    assert opening_time_s(0, 0) == 0.0
    assert opening_time_s(None, 0) == 0.0
    assert opening_time_s(-5, 0) == 0.0


def test_the_opening_time_is_never_negative_nor_beyond_ten_minutes() -> None:
    for vt in (None, -1, 0, 50, 999, math.nan, "x", True, 10**400):
        for own in (None, -1, -0.1, 0, 3, 10, 11, 999, math.nan, "x", True, 10**400):
            value = opening_time_s(vt, own)
            assert isinstance(value, float)
            assert math.isfinite(value)
            assert 0.0 <= value <= 600.0


def test_the_opening_time_is_never_shorter_than_either_side_that_can_be_used() -> None:
    for vt in (0, 30, 100, 180, 250, 300, 900):
        for own in (0, 1, 3, 4, 5, 6, 10):
            value = opening_time_s(vt, own)
            assert value >= min(vt, VT_OPENING_MAX_S) - 1e-9
            assert value >= own * MIN - 1e-9
            assert value == pytest.approx(max(min(vt, VT_OPENING_MAX_S), own * MIN))


# --- room_asks: "a room asks" --------------------------------------------------------------------


def zs(**kw: Any) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    return ZoneState("z", **kw)


@pytest.mark.parametrize(
    ("kw", "asks"),
    [
        # a zone whose type tells an opening: the share, known and above 0
        ({"water_path_told": True, "on_percent": 0.5}, True),
        ({"water_path_told": True, "on_percent": 0.04}, True),
        ({"water_path_told": True, "on_percent": 1.0}, True),
        ({"water_path_told": True, "on_percent": 0.0}, False),
        ({"water_path_told": True, "on_percent": -0.1}, False),
        ({"water_path_told": True, "on_percent": math.nan}, False),
        ({"water_path_told": True, "valve_open": 0.3}, True),  # no share: the valve's opening
        ({"water_path_told": True, "valve_open": 0.0}, False),
        ({"water_path_told": True, "on_percent": 0.0, "valve_open": 0.6}, False),  # the share first
        ({"water_path_told": True, "on_percent": 0.4, "valve_open": 0.0}, True),
        ({"water_path_told": True}, False),  # a share not known
        ({"water_path_told": True, "calling": True}, False),  # its action does not make it ask
        # a plain over_climate: VT's action
        ({"water_path_told": False, "calling": True}, True),
        ({"water_path_told": False, "calling": False}, False),
        ({"water_path_told": False, "calling": None}, False),
        # "auto" or heat_cool: VT's action
        ({"auto_mode": True, "calling": True}, True),
        ({"auto_mode": True, "calling": False}, False),
        ({"auto_mode": True, "calling": False, "on_percent": 0.8, "water_path_told": True}, False),
        # not in mode heat
        (
            {"heating_enabled": False, "calling": True, "on_percent": 0.5, "water_path_told": True},
            False,
        ),
        (
            {"heating_enabled": None, "calling": True, "on_percent": 0.5, "water_path_told": True},
            False,
        ),
    ],
)
def test_room_asks(kw: dict[str, Any], asks: bool) -> None:
    assert room_asks(zs(**kw)) is asks
    assert room_asks(zs(**kw), settled=False) is asks  # a started room: settled makes no difference


@pytest.mark.parametrize(
    ("enabled", "central_off", "settled", "expected"),
    [
        (True, False, False, False),  # not started, not settled yet
        (None, False, False, False),
        (False, False, False, False),
        (True, False, True, True),  # settled: asks, unless it wants no heat
        (None, False, True, True),
        (False, False, True, False),
        (True, True, True, False),  # held off by VT's central mode
        (None, True, True, False),
    ],
)
def test_a_room_vt_has_not_started_asks_only_once_settled(
    enabled, central_off, settled, expected
) -> None:
    z = zs(started=False, heating_enabled=enabled, central_off=central_off)
    assert room_asks(z, settled=settled) is expected
    if settled:
        assert room_asks(z) is expected  # settled is the default


def test_room_asks_settled_defaults_to_true_and_is_keyword_only() -> None:
    assert room_asks(zs(started=False)) is True
    with pytest.raises(TypeError):
        room_asks(zs(started=False), True)  # type: ignore[misc]


@pytest.mark.parametrize("junk", [None, True, "0.5", "", math.nan, math.inf, -math.inf])
def test_room_asks_never_raises_on_a_share_that_is_no_number(junk: Any) -> None:
    for told in (True, False):
        for kw in (
            {"on_percent": junk},
            {"valve_open": junk},
            {"on_percent": junk, "valve_open": junk},
        ):
            assert isinstance(room_asks(zs(water_path_told=told, **kw)), bool)


# --- the sum (R1) --------------------------------------------------------------------------------


def test_the_valves_of_a_room_add_up() -> None:
    both = first([room("a", valve("v1", 20), valve("v2", 20))])
    assert both.sum_pct == pytest.approx(40.0)
    assert both.status is HELD
    enough = first([room("a", valve("v1", 25), valve("v2", 25))])
    assert enough.sum_pct == pytest.approx(50.0)
    assert enough.status is FREE


def test_the_valves_of_all_rooms_add_up() -> None:
    rooms = [room(f"r{i}", valve(f"v{i}", 20)) for i in range(3)]
    assert first(rooms).sum_pct == pytest.approx(60.0)
    assert first(rooms).status is FREE


def test_the_sum_is_read_against_x_with_no_step_and_an_exact_bound() -> None:
    for pct, status in [
        (49.0, HELD),
        (49.9, HELD),
        (49.99, HELD),
        (50.0, FREE),
        (50.1, FREE),
        (100.0, FREE),
    ]:
        st = first([room("a", valve("v", pct))])
        assert st.status is status, pct
        assert st.holding is (status is HELD), pct
        assert st.sum_pct == pytest.approx(pct)


def test_equal_is_equal_with_floating_point_dust() -> None:
    assert first([room("a", valve("v", 50 - 1e-12))]).status is FREE
    three = [room("a", valve("v1", 33.3), valve("v2", 33.3), valve("v3", 33.4))]
    assert first(three, config=cfg(start=100, stop=25)).status is FREE  # 33.3 + 33.3 + 33.4 = 100
    dust = [room("a", *(valve(f"v{i}", 5.1 + 0.1 * i) for i in range(10)))]
    want = sum(5.1 + 0.1 * i for i in range(10))
    assert first(dust, config=cfg(start=round(want, 1), stop=25)).status is FREE


def test_y_is_inclusive_in_a_burn() -> None:
    at_y = step(GuardState(), [room("a", valve("v", 25))], T0, heating=True)
    assert at_y.below_since is None
    assert at_y.status is FREE
    under = step(GuardState(), [room("a", valve("v", 24.9))], T0, heating=True)
    assert under.below_since == T0
    assert under.status is FREE
    dust = step(GuardState(), [room("a", valve("v", 25 - 1e-12))], T0, heating=True)
    assert dust.below_since is None


def test_the_state_shows_the_limits_it_acted_on() -> None:
    st = first([room("a", valve("v", 10))], config=cfg(start=60, stop=30))
    assert (st.start, st.stop) == (60.0, 30.0)
    off = first([room("a", valve("v", 10))], config=None)
    assert (off.start, off.stop) == (None, None)


def test_no_rooms_or_no_device_sums_to_nothing() -> None:
    for rooms in ([], [GuardRoom("a")], [GuardRoom("a"), GuardRoom("b", asks=True)]):
        st = first(rooms)
        assert st.sum_pct == 0.0
        assert st.status in (HELD, LOCKED)
        assert st.holding is True
        assert st.not_known == ()


def test_a_device_two_rooms_name_counts_once() -> None:
    same = [room("a", valve("v", 30)), room("b", valve("v", 30))]
    assert total(same) == pytest.approx(30.0)  # not 60, which would start
    assert first(same).status is HELD
    twice = [room("a", valve("v", 30), valve("v", 30))]
    assert total(twice) == pytest.approx(30.0)


def test_where_two_readings_of_one_device_differ_the_lower_counts() -> None:
    for a, b in [(40, 30), (30, 40)]:
        rooms = [room("a", valve("v", a)), room("b", valve("v", b))]
        assert total(rooms) == pytest.approx(30.0)
        assert total(rooms[::-1]) == pytest.approx(30.0)
    # one reading unreadable: never more than the readable one
    lost = [room("a", valve("v", None)), room("b", valve("v", 40))]
    assert total(lost) <= 40.0
    # a relay read on in one room and off in the other: the lower
    mixed = [room("a", relay("r", True)), room("b", relay("r", False))]
    assert total(mixed, opening_s=0.0) == 0.0


def test_a_device_named_twice_is_listed_once_when_unreadable() -> None:
    st = first([room("a", valve("v", None)), room("b", valve("v", None))])
    assert st.not_known == ("v",)


# --- the valves that count as shut ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("pct", "shut_at", "counted"),
    [
        (0, 0, 0),
        (4.9, 0, 0),
        (5, 0, 0),  # at or below 5 %: shut
        (5.1, 0, 5.1),
        (7, 3, 7),  # VT's closed position below the 5 %: the 5 % holds
        (10, 10, 0),  # at VT's closed position
        (10.1, 10, 10.1),
        (12, 12, 0),
        (12.1, 12, 12.1),
        (90, 90, 0),
        (90.1, 90, 90.1),
        (100, 99.9, 100),
        (100, 100, 0),  # VT's closed at 100 (max_closing_degree 0): the valve never counts
        (100, 0, 100),
    ],
)
def test_a_valve_at_or_below_its_closed_position_or_five_percent_counts_nothing(
    pct, shut_at, counted
) -> None:
    st = first([room("a", valve("v", pct, shut_at=shut_at))])
    assert st.sum_pct == pytest.approx(counted)
    assert st.not_known == ()  # shut is read, not lost


def test_six_rooms_at_a_closed_position_of_ten_make_nothing() -> None:
    rooms = [room(f"r{i}", valve(f"v{i}", 10, shut_at=10)) for i in range(6)]
    assert total(rooms) == 0.0
    assert first(rooms).status is HELD
    loose = [room(f"r{i}", valve(f"v{i}", 10, shut_at=0)) for i in range(6)]
    assert total(loose) == pytest.approx(60.0)
    assert first(loose).status is FREE


@pytest.mark.parametrize(
    "junk", [None, True, False, "10", "", math.nan, math.inf, -math.inf, -5, 500, [], {}]
)
def test_a_shut_position_that_cannot_be_used_never_raises(junk: Any) -> None:
    st = first([room("a", valve("v", 60, shut_at=junk))])
    assert st.sum_pct is not None
    assert 0.0 <= st.sum_pct <= 60.0


@pytest.mark.parametrize(
    "junk", [None, math.nan, math.inf, -math.inf, "60", "", True, False, [], {}]
)
def test_a_reading_that_is_no_number_counts_as_shut_and_is_not_known(junk: Any) -> None:
    st = first([room("a", valve("v", junk))])
    assert st.sum_pct == 0.0
    assert st.not_known == ("v",)
    assert st.holding is True
    beside = first([room("a", valve("v", junk)), room("b", valve("w", 60))])
    assert beside.sum_pct == pytest.approx(60.0)
    assert beside.status is FREE  # one lost beside enough others


@pytest.mark.parametrize("pct", [-1, -50, 0.0])
def test_a_negative_reading_counts_nothing(pct: float) -> None:
    assert total([room("a", valve("v", pct))]) == 0.0


@pytest.mark.parametrize("pct", [100.5, 150, 1000])
def test_a_reading_above_its_maximum_never_counts_more_than_the_valve_can(pct: float) -> None:
    st = first([room("a", valve("v", pct))])
    assert st.sum_pct is not None
    assert 0.0 <= st.sum_pct <= 100.0


def test_a_valve_has_no_on_and_a_relay_has_no_percent() -> None:
    assert total([room("a", Opening("v", percent=None, on=True))]) == 0.0
    assert total([room("a", Opening("v", percent=80, on=None))]) == pytest.approx(80.0)
    st = first([room("a", Opening("r", relay=True, percent=90, on=False))], opening_s=0.0)
    assert st.sum_pct == 0.0
    st = first([room("a", Opening("r", relay=True, percent=None, on=True))], opening_s=0.0)
    assert st.sum_pct == pytest.approx(100.0)


def test_a_valve_held_open_by_smart_boiler_never_counts() -> None:
    """R10: a valve W9 holds counts for neither a start nor going on."""
    assert total([room("a", valve("v", 100, held=True))]) == 0.0
    both = [room("a", valve("v", 100, held=True)), room("b", valve("w", 30))]
    assert total(both) == pytest.approx(30.0)
    assert first(both).status is HELD
    burn = step(GuardState(), both, T0, heating=True)
    assert burn.sum_pct == pytest.approx(30.0)
    assert burn.below_since is None  # 30 is at or above Y = 25: the held one does not matter
    only = step(GuardState(), [room("a", valve("v", 100, held=True))], T0, heating=True)
    assert only.below_since == T0
    held_relay = first([room("a", relay("r", True, held=True))], opening_s=0.0)
    assert held_relay.sum_pct == 0.0


# --- off and unusable options (R9) ---------------------------------------------------------------


OFF_CONFIGS = [
    None,
    GuardConfig(on=False),
    GuardConfig(on=False, start="x", stop=None, opening_min=math.nan, wait_min=True),
]


@pytest.mark.parametrize("config", OFF_CONFIGS)
@pytest.mark.parametrize("heating", [False, True])
def test_no_option_or_the_option_off_holds_nothing(config, heating: bool) -> None:
    for rooms in ([room("a", valve("v", 0))], [], [room("a", valve("v", None))]):
        st = first(rooms, config=config, heating=heating)
        assert st.status is GuardStatus.OFF
        assert st.holding is False
        assert st.sum_pct is None
        assert st.lock_rooms == ()
        assert st.not_known == ()


BAD_FIELDS = [
    {"start": 10},
    {"start": 150},
    {"start": None},
    {"start": "50"},
    {"start": math.nan},
    {"start": True},
    {"stop": 40.5},  # above X - 10
    {"stop": 50},
    {"stop": 2},
    {"stop": None},
    {"stop": "25"},
    {"stop": math.inf},
    {"opening_min": -1},
    {"opening_min": 11},
    {"opening_min": None},
    {"opening_min": "3"},
    {"opening_min": math.nan},
    {"wait_min": 0},
    {"wait_min": 16},
    {"wait_min": None},
    {"wait_min": "2"},
    {"wait_min": True},
    {"start": 20, "stop": 20},
    {"start": 25, "stop": 50},
]


@pytest.mark.parametrize("bad", BAD_FIELDS, ids=[str(b) for b in BAD_FIELDS])
@pytest.mark.parametrize("heating", [False, True])
def test_a_stored_value_that_cannot_be_used_switches_the_guard_off(bad, heating: bool) -> None:
    config = GuardConfig(on=True, **bad)
    for rooms in ([room("a", valve("v", 0))], [], [room("a", valve("v", None))]):
        st = first(rooms, config=config, heating=heating)
        assert st.status is GuardStatus.INVALID
        assert st.holding is False  # holds nothing: heating goes on as VT says
        assert st.sum_pct is None
        assert (st.start, st.stop) == (None, None)


def test_a_config_that_gets_fixed_is_followed_from_then_on() -> None:
    rooms = [room("a", valve("v", 10))]
    bad = first(rooms, config=GuardConfig(on=True, start=None))
    good = step(bad, rooms, T0 + 10)
    assert good.status is HELD
    assert good.holding
    off = step(good, rooms, T0 + 20, config=None)
    assert off.status is GuardStatus.OFF
    assert not off.holding
    again = step(off, rooms, T0 + 30, heating=True)
    assert again.status is FREE  # a burn is let go on, judged from here


def test_switching_the_guard_off_in_a_hold_lets_heating_go_on() -> None:
    held = first([room("a", valve("v", 10))])
    assert held.holding
    for config in (None, GuardConfig(on=False), GuardConfig(on=True, start="x")):
        assert step(held, [room("a", valve("v", 10))], T0 + 10, config=config).holding is False


# --- since, never later than the step -----------------------------------------------------------


def test_since_is_kept_while_the_status_is_and_set_when_it_changes() -> None:
    rooms_low = [room("a", valve("v", 10))]
    rooms_high = [room("a", valve("v", 80))]
    s1 = step(GuardState(), rooms_low, T0)
    s2 = step(s1, rooms_low, T0 + 10)
    assert (s1.status, s1.since, s2.since) == (HELD, T0, T0)
    s3 = step(s2, rooms_high, T0 + 20)
    assert (s3.status, s3.since) == (FREE, T0 + 20)
    s4 = step(s3, rooms_high, T0 + 30)
    assert s4.since == T0 + 20


def test_since_is_never_later_than_the_step_after_the_clock_was_set_back() -> None:
    rooms = [room("a", valve("v", 10))]
    later = replace(first(rooms), since=T0 + 5000.0, started_at=T0 + 5000.0)
    now = T0 + 20
    st = step(later, rooms, now)
    assert st.since is not None
    assert st.since <= now
    assert st.started_at is not None
    assert st.started_at <= now


# --- in a burn: the stop by W (R3, R4) ----------------------------------------------------------


def burning(rooms: Sequence[GuardRoom], config: GuardConfig = CFG) -> GuardState:
    return step(GuardState(), rooms, T0, heating=True, config=config)


@pytest.mark.parametrize("wait", [1, 2, 10, 15])
def test_a_burn_below_y_goes_on_until_w_and_then_stops(wait: int) -> None:
    rooms = [room("a", valve("v", 10))]
    config = cfg_w(wait)
    st = burning(rooms, config)
    assert (st.status, st.below_since, st.all_read) == (FREE, T0, True)
    one_before = step(st, rooms, T0 + wait * MIN - 1, heating=True, config=config)
    assert one_before.status is FREE
    assert one_before.holding is False
    at_w = step(one_before, rooms, T0 + wait * MIN, heating=True, config=config)
    assert at_w.status is HELD
    assert at_w.holding is True


@pytest.mark.parametrize("wait", [1, 2, 10, 15])
def test_a_break_above_y_starts_the_wait_anew(wait: int) -> None:
    config = cfg_w(wait)
    low = [room("a", valve("v", 10))]
    high = [room("a", valve("v", 60))]
    st = burning(low, config)
    st = step(st, low, T0 + wait * MIN - 1, heating=True, config=config)
    st = step(st, high, T0 + wait * MIN, heating=True, config=config)  # back above Y for one step
    assert st.below_since is None
    assert st.status is FREE
    for dt in (1, wait * MIN - 1):
        st = step(st, low, T0 + wait * MIN + dt, heating=True, config=config)
        assert st.status is FREE  # the wait began anew at the first step below
    st = step(st, low, T0 + 2 * wait * MIN + 1, heating=True, config=config)
    assert st.status is HELD


def test_a_burn_between_y_and_x_goes_on_also_on_the_boilers_own_relight() -> None:
    """R3: while it heats it goes on down to Y; the guard only judges the sum."""
    rooms = [room("a", valve("v", 30))]
    run = walk(GuardState(), rooms, T0, T0 + 3 * HOUR, heating=True)
    assert statuses(run) == {FREE}
    assert all(not s.holding and s.below_since is None for _, s in run)
    assert {s.sum_pct for _, s in run} == {30.0}


def test_vts_off_at_thirty_percent_is_held_until_x() -> None:
    rooms = [room("a", valve("v", 30))]
    burn = step(GuardState(), rooms, T0, heating=True)
    off = step(burn, rooms, T0 + 10, heating=False)  # VT went "off": heating is off
    assert off.status is HELD
    assert off.holding
    back = walk(off, rooms, T0 + 20, T0 + 2 * HOUR, heating=False)
    assert statuses(back) == {HELD}  # VT's call back does not start it
    opened = step(back[-1][1], [room("a", valve("v", 50))], T0 + 2 * HOUR + 10)
    assert opened.status is FREE


def test_a_stop_by_w_asks_for_x_again() -> None:
    rooms = [room("a", valve("v", 10))]
    st = burning(rooms)
    st = step(st, rooms, T0 + 2 * MIN, heating=True)
    assert st.holding
    for pct, status in [(30, HELD), (49.9, HELD), (50, FREE)]:
        after = step(st, [room("a", valve("v", pct))], T0 + 2 * MIN + 10)
        assert after.status is status, pct


def test_the_wait_after_a_stop_stays_while_the_caller_goes_on_giving_heating() -> None:
    """A stop by W is a hold at once; ``below_since`` stays while ``heating=True`` goes on."""
    rooms = [room("a", valve("v", 10))]
    st = burning(rooms)
    stopped = step(st, rooms, T0 + 2 * MIN, heating=True)
    assert stopped.holding
    assert stopped.below_since is not None
    for k in range(1, 30):
        again = step(stopped, rooms, T0 + 2 * MIN + 10 * k, heating=True)
        assert again.holding is True
        assert again.below_since == stopped.below_since
        stopped = again


def test_a_dropout_shorter_than_w_in_a_burn_changes_nothing() -> None:
    """R4: no last known value, and no harm either: a valve unread for less than W."""
    ok = [room("a", valve("v", 60))]
    lost = [room("a", valve("v", None))]
    st = burning(ok)
    run = walk(st, lost, T0 + 10, T0 + 2 * MIN - 10, heating=True)
    assert statuses(run) == {FREE}
    assert run[-1][1].not_known == ("v",)
    back = step(run[-1][1], ok, T0 + 2 * MIN, heating=True)
    assert back.status is FREE
    assert back.below_since is None


def test_a_dropout_of_w_or_more_in_a_burn_stops_it_and_locks_where_a_room_asks() -> None:
    ok = [room("a", valve("v", 60))]
    lost = [room("a", valve("v", None))]
    st = burning(ok)
    run = walk(st, lost, T0 + 10, T0 + 10 + 2 * MIN, heating=True)
    end = run[-1][1]
    assert end.status is LOCKED
    assert end.holding
    assert end.lock_rooms == ("a",)
    quiet = [room("a", valve("v", None), asks=False)]
    st2 = walk(burning(ok), quiet, T0 + 10, T0 + 10 + 2 * MIN, heating=True)[-1][1]
    assert st2.status is HELD  # nobody asks for it: no lock


def test_one_reading_in_every_two_minutes_never_crashes_and_never_stops_a_burn_of_two_minutes() -> (
    None
):
    ok = [room("a", valve("v", 60))]
    lost = [room("a", valve("v", None))]

    def rooms_at(t: float) -> list[GuardRoom]:
        return ok if (t - T0) % 120 == 0 else lost

    run = walk(burning(ok), rooms_at, T0 + 10, T0 + 4 * HOUR, heating=True)
    assert statuses(run) == {FREE}  # the break comes every 110 s: W = 2 minutes never ends
    alt = walk(GuardState(), rooms_at, T0, T0 + 4 * HOUR, heating=False)
    assert statuses(alt) <= {FREE, LOCKED}  # not heating: locked between readings, free at each one


def test_a_wait_that_began_later_than_now_counts_from_now() -> None:
    """The clock set back: a start later than ``now`` counts from ``now`` (never a longer wait)."""
    rooms = [room("a", valve("v", 10))]
    ahead = replace(burning(rooms), below_since=T0 + 5 * HOUR)
    now = T0 + 10
    st = step(ahead, rooms, now, heating=True)
    assert st.below_since is not None
    assert st.below_since <= now
    assert st.status is FREE
    end = step(st, rooms, now + 2 * MIN, heating=True)
    assert end.status is HELD


# --- R6: what is not read yet ---------------------------------------------------------------------


def test_after_a_start_a_kept_heat_goes_on_until_every_device_was_read() -> None:
    """A burn found at a start with a valve not read yet: W waits until everything is read."""
    unread = [room("a", valve("v", 10), valve("w", None))]
    st = burning(unread)
    assert st.all_read is False
    assert st.status is FREE
    assert st.started_at == T0
    run = walk(st, unread, T0 + 10, T0 + READ_ALL_S - 10, heating=True)
    assert statuses(run) == {FREE}
    assert all(not s.all_read for _, s in run)
    # everything read at some step: W begins there
    read = [room("a", valve("v", 10), valve("w", 10))]
    here = step(run[-1][1], read, T0 + 300, heating=True)
    assert here.all_read is True
    assert here.below_since == T0 + 300
    assert step(here, read, T0 + 300 + 2 * MIN - 1, heating=True).status is FREE
    assert step(here, read, T0 + 300 + 2 * MIN, heating=True).status is HELD


def test_a_device_that_is_never_read_lets_w_begin_after_ten_minutes() -> None:
    unread = [room("a", valve("v", 10), valve("w", None))]
    run = walk(burning(unread), unread, T0 + 10, T0 + READ_ALL_S + 4 * MIN, heating=True)
    for t, s in run:
        if t < T0 + READ_ALL_S:
            assert s.status is FREE, t
            assert s.all_read is False, t
    at = dict(run)
    assert at[T0 + READ_ALL_S].all_read is True
    assert at[T0 + READ_ALL_S - 10].all_read is False
    assert at[T0 + READ_ALL_S + MIN].status is FREE  # W began at ten minutes, not at the start
    assert at[T0 + READ_ALL_S + 2 * MIN + 10].holding is True


def test_all_read_never_turns_back() -> None:
    read = [room("a", valve("v", 10))]
    lost = [room("a", valve("v", None))]
    st = burning(read)
    assert st.all_read is True
    for t in range(10, 3600, 10):
        st = step(st, lost if t % 20 else read, T0 + t, heating=True)
        assert st.all_read is True


def test_a_step_that_reads_everything_sets_all_read_at_once() -> None:
    st = first([room("a", valve("v", 0), relay("r", False))])
    assert st.all_read is True
    assert st.started_at == T0


def test_all_read_asks_for_every_device_read_in_the_same_step() -> None:
    a_lost = [room("a", valve("v", None), valve("w", 10))]
    b_lost = [room("a", valve("v", 10), valve("w", None))]
    st = burning(a_lost)
    for k in range(1, 30):
        st = step(st, b_lost if k % 2 else a_lost, T0 + 10 * k, heating=True)
    assert st.all_read is False  # never both in one step; only ten minutes end the wait


def test_the_first_step_a_state_was_followed_is_kept() -> None:
    rooms = [room("a", valve("v", 10))]
    st = burning(rooms)
    for k in range(1, 20):
        st = step(st, rooms, T0 + 10 * k, heating=True)
    assert st.started_at == T0


def test_a_room_vt_has_not_started_that_names_no_opening_keeps_w_from_beginning() -> None:
    """VT has not handed it over: every device cannot be read yet; ten minutes end the wait."""
    rooms = [room("a", valve("v", 10)), GuardRoom("n", started=False, asks=False)]
    st = burning(rooms)
    assert st.all_read is False
    run = walk(st, rooms, T0 + 10, T0 + READ_ALL_S + 3 * MIN, heating=True)
    at = dict(run)
    assert all(at[t].status is FREE for t in at if t <= T0 + READ_ALL_S + 2 * MIN - 10)
    assert at[T0 + READ_ALL_S].all_read is True
    assert at[T0 + READ_ALL_S + 2 * MIN + 10].holding is True


def test_a_started_plain_over_climate_holds_the_wait_up_no_more() -> None:
    rooms = [room("a", valve("v", 10)), GuardRoom("p", tells=False, asks=False)]
    st = burning(rooms)
    assert st.all_read is True
    assert step(st, rooms, T0 + 2 * MIN - 1, heating=True).status is FREE
    assert step(st, rooms, T0 + 2 * MIN, heating=True).status is HELD


def test_no_room_at_all_is_not_all_read_until_ten_minutes() -> None:
    st = burning([])
    assert st.all_read is False
    assert st.status is FREE
    assert st.sum_pct == 0.0
    run = walk(st, [], T0 + 10, T0 + READ_ALL_S + 3 * MIN, heating=True)
    at = dict(run)
    assert all(at[t].status is FREE for t in at if t <= T0 + READ_ALL_S + 2 * MIN - 10)
    assert at[T0 + READ_ALL_S].all_read is True
    assert at[T0 + READ_ALL_S + 2 * MIN + 10].holding is True


def test_a_relay_found_on_counts_from_the_step_that_first_saw_it() -> None:
    """R6: whatever ``on_since`` says about before, the opening time runs from the first step."""
    old = [room("a", relay("r", True, on_since=T0 - 3600))]
    st = first(old)
    assert st.status is OPENING
    assert dict(st.relays_on)["r"] == T0
    assert step(st, old, T0 + T_S - 1).status is OPENING
    assert step(st, old, T0 + T_S).status is FREE


# --- relays: R2, R12 ---------------------------------------------------------------------------


@pytest.mark.parametrize("opening_s", [1.0, 90.0, 180.0, 300.0, 600.0])
def test_a_relay_counts_as_an_open_valve_once_it_has_been_on_for_t(opening_s: float) -> None:
    rooms = [room("a", relay("r"))]
    st = first(rooms, opening_s=opening_s)
    assert st.status is OPENING
    assert st.holding is True
    assert st.sum_pct == 0.0
    before = step(st, rooms, T0 + opening_s - 1, opening_s=opening_s)
    assert before.status is OPENING
    at = step(before, rooms, T0 + opening_s, opening_s=opening_s)
    assert at.status is FREE
    assert at.sum_pct == pytest.approx(100.0)
    after = step(at, rooms, T0 + opening_s + 60, opening_s=opening_s)
    assert after.status is FREE


def test_a_relay_counts_at_once_with_an_opening_time_of_zero() -> None:
    st = first([room("a", relay("r"))], opening_s=0.0)
    assert st.status is FREE
    assert st.sum_pct == pytest.approx(100.0)


def test_a_relay_that_is_off_counts_nothing_and_is_read() -> None:
    st = first([room("a", relay("r", False))], opening_s=0.0)
    assert st.sum_pct == 0.0
    assert st.status is HELD
    assert st.not_known == ()
    assert st.relays_on == ()


@pytest.mark.parametrize("on", [None, math.nan, "on", "off", 1, 0, "unavailable", [], {}])
def test_a_relay_that_cannot_be_read_counts_nothing(on: Any) -> None:
    st = first([room("a", relay("r", on))], opening_s=0.0)
    if on is None or not isinstance(on, bool):
        assert st.sum_pct == 0.0
        assert st.status in (HELD, LOCKED)
        assert st.relays_on == ()
    assert st.holding


def test_an_unreadable_relay_of_a_room_that_asks_locks_and_is_named() -> None:
    st = first([room("a", relay("r", None))], opening_s=0.0)
    assert st.status is LOCKED
    assert st.lock_rooms == ("a",)
    assert st.not_known == ("r",)
    quiet = first([room("a", relay("r", None), asks=False)], opening_s=0.0)
    assert quiet.status is HELD
    assert quiet.lock_rooms == ()


def test_a_relay_that_goes_off_for_one_step_counts_its_time_anew() -> None:
    rooms_on = [room("a", relay("r"))]
    rooms_off = [room("a", relay("r", False))]
    st = first(rooms_on)
    st = step(st, rooms_on, T0 + T_S)
    assert st.status is FREE
    st = step(st, rooms_off, T0 + T_S + 10)
    assert st.status is HELD
    assert st.relays_on == ()
    st = step(st, rooms_on, T0 + T_S + 20)
    assert st.status is OPENING  # not counted again at once
    assert dict(st.relays_on)["r"] == T0 + T_S + 20
    assert step(st, rooms_on, T0 + 2 * T_S + 19).status is OPENING
    assert step(st, rooms_on, T0 + 2 * T_S + 20).status is FREE


def test_a_relay_unreadable_for_one_step_is_dropped_and_counts_anew() -> None:
    on = [room("a", relay("r"))]
    lost = [room("a", relay("r", None))]
    st = step(first(on), on, T0 + T_S)
    assert st.status is FREE
    st = step(st, lost, T0 + T_S + 10)
    assert st.status is LOCKED
    assert st.relays_on == ()
    st = step(st, on, T0 + T_S + 20)
    assert st.status is OPENING


def test_on_since_later_than_the_first_sight_counts_from_it() -> None:
    rooms = [room("a", relay("r", on_since=T0 + 100))]
    st = step(first([room("a", relay("r"))]), rooms, T0 + 10)
    assert dict(st.relays_on)["r"] == T0 + 100 or dict(st.relays_on)["r"] <= T0 + 10
    # on_since in the past and the relay seen now: counted from the step that saw it
    seen = step(GuardState(), [room("a", relay("r", on_since=T0 + 50))], T0 + 100)
    assert dict(seen.relays_on)["r"] in (T0 + 50, T0 + 100)
    assert step(seen, [room("a", relay("r", on_since=T0 + 50))], T0 + 100 + T_S).status is FREE


def test_a_relay_on_since_a_time_later_than_now_counts_from_now() -> None:
    rooms = [room("a", relay("r", on_since=T0 + 5000))]
    st = first(rooms)
    assert st.status is OPENING
    assert dict(st.relays_on)["r"] <= T0
    assert first(rooms, opening_s=0.0).status is FREE
    for junk in (math.nan, math.inf, -math.inf, "x", True):
        st = first([room("a", relay("r", on_since=junk))])
        assert st.status is OPENING  # junk is no time: counted from the step that saw it
        assert step(st, [room("a", relay("r", on_since=junk))], T0 + T_S).status is FREE


def test_a_clock_set_back_counts_a_relay_from_now() -> None:
    rooms = [room("a", relay("r"))]
    ahead = replace(first(rooms), relays_on=(("r", T0 + 3000.0),))
    st = step(ahead, rooms, T0 + 10)
    assert st.status is OPENING
    assert dict(st.relays_on)["r"] <= T0 + 10
    assert step(st, rooms, T0 + 10 + T_S).status is FREE


def test_a_relay_the_rooms_no_longer_name_is_forgotten() -> None:
    st = first([room("a", relay("r"))])
    assert dict(st.relays_on) == {"r": T0}
    gone = step(st, [room("a", valve("v", 10))], T0 + 10)
    assert gone.relays_on == ()


def test_a_change_of_the_opening_time_acts_at_once_on_relays_already_on() -> None:
    rooms = [room("a", relay("r"))]
    st = first(rooms, opening_s=600.0)
    st = step(st, rooms, T0 + 100, opening_s=600.0)
    assert st.status is OPENING
    shorter = step(st, rooms, T0 + 110, opening_s=60.0)
    assert shorter.status is FREE  # on for 110 s: counts under 60 s
    longer = step(shorter, rooms, T0 + 120, opening_s=300.0)
    assert longer.status is OPENING  # counted, and now not counted again: the time is longer
    same = step(longer, rooms, T0 + 300, opening_s=300.0)
    assert same.status is FREE


def test_a_longer_opening_time_in_a_burn_stops_it_only_after_w() -> None:
    """An open relay that counts 0 again (T longer) stops the boiler only after W."""
    rooms = [room("a", relay("r"))]
    st = step(first(rooms, opening_s=60.0), rooms, T0 + 100, heating=True, opening_s=60.0)
    assert st.sum_pct == pytest.approx(100.0)
    t = T0 + 110
    st = step(st, rooms, t, heating=True, opening_s=600.0)  # the relay counts 0 again
    assert st.status is FREE
    assert st.below_since == t
    run = walk(st, rooms, t + 10, t + 2 * MIN - 10, heating=True, opening_s=600.0)
    assert statuses(run) == {FREE}
    end = step(run[-1][1], rooms, t + 2 * MIN, heating=True, opening_s=600.0)
    assert end.holding is True


def test_a_wait_shorter_than_the_opening_time_stops_a_burn_before_its_relay_counts() -> None:
    """W 1 minute, T 3 minutes: the form only warns; the burn stops where the relay is still opening
    and would reach X in full — an ordinary start, not a lock."""
    rooms = [room("a", relay("r"))]
    config = cfg_w(1)
    st = step(GuardState(), rooms, T0, heating=True, config=config)
    assert st.status is FREE
    end = step(st, rooms, T0 + 1 * MIN, heating=True, config=config)
    assert end.status is OPENING
    assert end.holding


@pytest.mark.parametrize("opening_s", [0.0, 180.0, 600.0])
def test_a_relay_is_opening_in_a_burn_too(opening_s: float) -> None:
    """R2: "before a start and in a burn alike": in a burn at 30 %, a relay adds 100 after T."""
    rooms = [room("a", valve("v", 30)), room("b", relay("r"))]
    st = step(GuardState(), rooms, T0, heating=True, opening_s=opening_s)
    assert st.sum_pct == pytest.approx(130.0 if opening_s == 0 else 30.0)
    mid = step(st, rooms, T0 + max(opening_s - 1, 0), heating=True, opening_s=opening_s)
    assert mid.sum_pct == pytest.approx(130.0 if opening_s == 0 else 30.0)
    done = step(mid, rooms, T0 + opening_s, heating=True, opening_s=opening_s)
    assert done.sum_pct == pytest.approx(130.0)


def test_a_relay_on_for_less_than_t_never_starts_the_boiler_alone() -> None:
    """R12, what stays: with T 3 minutes a share under 30 % in a 10-minute cycle never starts."""
    cycle, on_s = 600, 150  # 25 %
    run = walk(
        GuardState(),
        lambda t: [room("a", relay("r", (t - T0) % cycle < on_s))],
        T0,
        T0 + 2 * HOUR,
        heating=False,
    )
    assert FREE not in statuses(run)
    assert statuses(run) <= {OPENING, HELD, LOCKED}


def test_a_relay_on_for_the_whole_cycle_counts_when_t_equals_the_cycle() -> None:
    """T equal to the cycle: the relay counts only when on through."""
    cycle = 600.0
    partly = walk(
        GuardState(),
        lambda t: [room("a", relay("r", (t - T0) % cycle < 540))],
        T0,
        T0 + 2 * HOUR,
        opening_s=cycle,
    )
    assert FREE not in statuses(partly)
    through = walk(GuardState(), [room("a", relay("r", True))], T0, T0 + 2 * cycle, opening_s=cycle)
    at = dict(through)
    assert at[T0 + cycle - 10].status is OPENING
    assert at[T0 + cycle].status is FREE


def test_relays_and_valves_in_one_sum() -> None:
    rooms = [room("a", valve("v", 20)), room("b", relay("r")), room("c", valve("w", 10))]
    st = first(rooms, opening_s=0.0)
    assert st.sum_pct == pytest.approx(130.0)
    opening = first(rooms)
    assert opening.sum_pct == pytest.approx(30.0)
    assert opening.status is OPENING  # 30 now, 130 with the relay in full


def test_opening_is_asked_for_only_where_the_sum_with_relays_in_full_reaches_x() -> None:
    small = first([room("a", valve("v", 10), relay("r", True))], config=cfg(start=100, stop=25))
    assert small.status is OPENING  # 10 + 100 = 110 >= 100
    tiny = first([room("a", valve("v", 0), relay("r", True))], config=cfg(start=100, stop=25))
    assert tiny.status is OPENING  # 100 is enough
    enough = first(
        [room("a", valve("v", 10), relay("r", False))], opening_s=0.0, config=cfg(start=50, stop=25)
    )
    assert enough.status is HELD  # the relay is off: counts nothing in full either


def test_a_relay_in_full_never_opens_the_way_for_a_held_valve_or_a_shut_way() -> None:
    held = first([room("a", relay("r", True, held=True))])
    assert held.status is HELD
    shut = first([room("a", relay("r", True), way=RoomWay.SHUT_SAFETY)])
    assert shut.status is HELD  # closed for safety: no water passes, a start would only be stopped


# --- the lock (R5) -------------------------------------------------------------------------------


def test_one_valve_lost_beside_enough_others_is_no_lock() -> None:
    rooms = [room("a", valve("v", None)), room("b", valve("w", 60))]
    st = first(rooms)
    assert st.status is FREE
    assert st.lock_rooms == ()
    assert st.not_known == ("v",)


def test_one_valve_lost_beside_too_little_is_a_lock_that_names_the_room() -> None:
    rooms = [room("a", valve("v", None)), room("b", valve("w", 40))]
    st = first(rooms)
    assert st.status is LOCKED
    assert st.holding
    assert st.lock_rooms == ("a",)
    assert st.sum_pct == pytest.approx(40.0)


def test_the_only_room_that_asks_has_a_valve_lost() -> None:
    st = first([room("a", valve("v", None))])
    assert (st.status, st.lock_rooms, st.not_known) == (LOCKED, ("a",), ("v",))


def test_a_lost_valve_of_a_room_that_does_not_ask_is_no_lock() -> None:
    for rooms in (
        [room("a", valve("v", None), asks=False)],
        [room("a", valve("v", None), asks=False), room("b", valve("w", 40), asks=True)],
    ):
        st = first(rooms)
        assert st.status is HELD
        assert st.lock_rooms == ()
        assert st.not_known == ("v",)


def test_every_valve_lost_locks_and_names_every_room_that_asks_sorted() -> None:
    rooms = [
        room("c", valve("v3", None)),
        room("a", valve("v1", None)),
        room("b", valve("v2", None), asks=False),
        room("d", valve("w", 20)),
    ]
    st = first(rooms)
    assert st.status is LOCKED
    assert st.lock_rooms == ("a", "c")
    assert st.not_known == ("v1", "v2", "v3")


def test_a_plain_head_that_asks_alone_is_locked() -> None:
    st = first([room("p", tells=False)])
    assert (st.status, st.lock_rooms) == (LOCKED, ("p",))


@pytest.mark.parametrize(("pct", "status"), [(40, LOCKED), (49.9, LOCKED), (50, FREE), (80, FREE)])
def test_a_plain_head_beside_a_valve(pct: float, status: GuardStatus) -> None:
    st = first([room("p", tells=False), room("a", valve("v", pct))])
    assert st.status is status
    assert st.lock_rooms == (("p",) if status is LOCKED else ())


def test_a_plain_head_that_does_not_ask_is_no_lock() -> None:
    st = first([room("p", tells=False, asks=False)])
    assert st.status is HELD
    assert st.lock_rooms == ()


def test_the_lock_stays_twelve_hours_and_ends_at_x() -> None:
    lost = [room("a", valve("v", None))]
    run = walk(GuardState(), lost, T0, T0 + 12 * HOUR, every=60.0)
    assert statuses(run) == {LOCKED}
    assert run[-1][1].since == T0
    back = step(run[-1][1], [room("a", valve("v", 49.0))], T0 + 12 * HOUR + 60)
    assert back.status is HELD
    assert back.lock_rooms == ()
    free = step(back, [room("a", valve("v", 50.0))], T0 + 12 * HOUR + 120)
    assert free.status is FREE


def test_the_lock_ends_when_no_such_room_asks() -> None:
    st = first([room("a", valve("v", None))])
    assert st.status is LOCKED
    quiet = step(st, [room("a", valve("v", None), asks=False)], T0 + 10)
    assert quiet.status is HELD
    assert quiet.lock_rooms == ()


def test_lock_rooms_is_empty_unless_locked() -> None:
    assert first([room("a", valve("v", 80))]).lock_rooms == ()
    assert first([room("a", valve("v", 10))]).lock_rooms == ()
    burn = step(GuardState(), [room("a", valve("v", None))], T0, heating=True)
    assert burn.lock_rooms == ()  # a burn not yet stopped: free


@pytest.mark.parametrize("opening_s", [180.0, 600.0])
def test_an_ordinary_start_is_no_lock(opening_s: float) -> None:
    """A plain head asking while a relay is on and opening: a start, not a lock."""
    head = room("p", tells=False)
    rooms = [head, room("a", relay("r"))]
    st = first(rooms, opening_s=opening_s)
    assert st.status is OPENING
    assert st.lock_rooms == ()
    mid = step(st, rooms, T0 + opening_s - 1, opening_s=opening_s)
    assert mid.status is OPENING
    assert mid.lock_rooms == ()
    done = step(mid, rooms, T0 + opening_s, opening_s=opening_s)
    assert done.status is FREE


def test_ten_cycles_of_a_relay_beside_a_plain_head_never_lock_with_a_long_wait() -> None:
    """Over ten cycles, the relay on for 7 of every 10 minutes: the first start is an opening, then
    the burn goes on through the relay's off parts of under 3 minutes (W 10 minutes; everything
    shut for 3 minutes would hold, rule 6b) and nothing is ever a lock."""
    config = cfg(wait_min=10)

    def rooms_at(t: float) -> list[GuardRoom]:
        return [room("p", tells=False), room("a", relay("r", (t - T0) % 600 < 420))]

    def heat(_t: float, st: GuardState) -> bool:
        return st.status is FREE  # VT calls all the time: the boiler heats while the guard is free

    run = walk(GuardState(), rooms_at, T0, T0 + 10 * 600, heating=heat, config=config)
    assert LOCKED not in statuses(run)
    assert statuses(run) <= {FREE, OPENING}
    assert all(s.lock_rooms == () for _, s in run)
    assert run[0][1].status is OPENING


def test_a_lock_is_told_by_the_same_test_at_a_stop() -> None:
    """At a stop the same test decides LOCKED or HELD; OPENING never follows a stop by W unless the
    sum with relays in full reaches X."""
    asking = [room("a", valve("v", 10)), room("p", tells=False)]
    st = step(burning(asking), asking, T0 + 2 * MIN, heating=True)
    assert st.status is LOCKED
    assert st.lock_rooms == ("p",)
    plain = [room("a", valve("v", 10))]
    st = step(burning(plain), plain, T0 + 2 * MIN, heating=True)
    assert st.status is HELD


# --- a room VT has not started (the contract's changes 1 and 5) ----------------------------------


def test_a_room_not_started_that_asks_locks() -> None:
    rooms = [GuardRoom("n", started=False, asks=True), room("a", valve("v", 40))]
    st = first(rooms)
    assert st.status is LOCKED
    assert st.lock_rooms == ("n",)
    enough = first([GuardRoom("n", started=False, asks=True), room("a", valve("v", 60))])
    assert enough.status is FREE  # the sum is enough: the lock is only for a hold
    quiet = first([GuardRoom("n", started=False, asks=False), room("a", valve("v", 40))])
    assert quiet.status is HELD
    assert quiet.lock_rooms == ()


def test_a_room_not_started_that_asks_does_not_open_the_way_for_a_mixing_valve_closed_idle() -> (
    None
):
    idle = room("m", valve("v", 100), asks=False, way=RoomWay.SHUT_IDLE, circuit="c")
    waiting = GuardRoom("n", started=False, asks=True, circuit="c")
    st = first([idle, waiting])
    assert st.sum_pct == 0.0  # the circuit's valve counts 0: only a started room opens the way
    assert st.status is not FREE
    assert st.holding
    started = room("n", asks=True, circuit="c")
    opened = first([idle, started])
    assert opened.sum_pct == pytest.approx(100.0)
    assert opened.status is FREE


def test_a_room_not_started_names_its_openings_all_the_same() -> None:
    st = first([room("n", valve("v", 60), asks=False, started=False)])
    assert st.sum_pct == pytest.approx(60.0)
    assert st.status is FREE


# --- mixing valves (the table "Which openings count") ---------------------------------------------


def test_a_circuit_closed_for_safety_counts_nothing_in_a_burn_and_stops_it_after_w() -> None:
    open_ways = [room("a", valve("v", 100)), room("b", valve("w", 40))]
    st = step(GuardState(), open_ways, T0, heating=True)
    assert st.sum_pct == pytest.approx(140.0)
    shut = [
        room("a", valve("v", 100), way=RoomWay.SHUT_SAFETY),
        room("b", valve("w", 40), way=RoomWay.SHUT_SAFETY),
    ]
    t = T0 + 10
    st = step(st, shut, t, heating=True)
    assert st.sum_pct == 0.0
    assert st.status is FREE
    assert st.below_since == t
    assert step(st, shut, t + 2 * MIN - 1, heating=True).status is FREE
    assert step(st, shut, t + 2 * MIN, heating=True).status is HELD


def test_no_start_while_a_mixing_valve_stays_closed_for_safety_over_an_hour() -> None:
    def rooms_at(t: float) -> list[GuardRoom]:
        return [room("a", valve("v", 100), way=RoomWay.SHUT_SAFETY), room("b", valve("w", 20))]

    run = walk(GuardState(), rooms_at, T0, T0 + HOUR)
    assert statuses(run) == {HELD}
    assert {s.sum_pct for _, s in run} == {20.0}
    safe = step(run[-1][1], [room("a", valve("v", 100)), room("b", valve("w", 20))], T0 + HOUR + 10)
    assert safe.status is FREE  # safe again: it starts


def test_a_mixing_valve_closed_by_the_hold_itself_still_starts_where_a_room_of_it_asks() -> None:
    rooms = [room("a", valve("v", 100), way=RoomWay.SHUT_IDLE, circuit="c1", asks=True)]
    st = first(rooms)
    assert st.status is FREE
    assert st.sum_pct == pytest.approx(100.0)
    two = [
        room("a", valve("v", 80), way=RoomWay.SHUT_IDLE, circuit="c1", asks=False),
        room("b", valve("w", 0), way=RoomWay.SHUT_IDLE, circuit="c1", asks=True),
    ]
    assert total(two) == pytest.approx(80.0)  # a room of the circuit asks: as they stand
    assert first(two).status is FREE


def test_a_mixing_valve_closed_idle_while_smart_boiler_heats_counts_nothing() -> None:
    rooms = [room("a", valve("v", 100), way=RoomWay.SHUT_IDLE, circuit="c1", asks=True)]
    st = step(GuardState(), rooms, T0, heating=True)
    assert st.sum_pct == 0.0
    assert st.below_since == T0
    assert step(st, rooms, T0 + 2 * MIN, heating=True).status is HELD


def test_a_mixing_valve_closed_with_no_room_asking_counts_nothing_beside_another_circuit() -> None:
    rooms = [
        room("a", valve("v", 100), way=RoomWay.SHUT_IDLE, circuit="c1", asks=False),
        room("b", valve("w", 30), circuit="c2", asks=True),
    ]
    run = walk(GuardState(), rooms, T0, T0 + HOUR)
    assert statuses(run) == {HELD}  # no start, and no loop: the status never changes
    assert run[-1][1].since == T0
    assert {s.sum_pct for _, s in run} == {30.0}


def test_circuits_are_told_apart_for_a_mixing_valve_closed_idle() -> None:
    rooms = [
        room("a", valve("v", 100), way=RoomWay.SHUT_IDLE, circuit="c1", asks=False),
        room("b", valve("w", 20), way=RoomWay.SHUT_IDLE, circuit="c2", asks=True),
    ]
    assert total(rooms) == pytest.approx(20.0)  # only c2 asks: c1's valve counts 0


def test_a_way_that_is_open_counts_as_it_stands() -> None:
    assert total(
        [room("a", valve("v", 70), way=RoomWay.OPEN, circuit="c1", asks=False)]
    ) == pytest.approx(70.0)


# --- the way a circuit is open cannot be read (R8's entity) -------------------------------------


def test_a_way_that_cannot_be_read_locks_a_hold() -> None:
    st = first([room("a", valve("v", 10), asks=False)], unread_ways=["c1"])
    assert st.status is LOCKED
    assert st.holding
    assert first([room("a", valve("v", 10), asks=False)]).status is HELD


def test_a_way_that_cannot_be_read_is_no_lock_where_the_sum_is_enough() -> None:
    assert first([room("a", valve("v", 80))], unread_ways=["c1"]).status is FREE
    burn = step(GuardState(), [room("a", valve("v", 80))], T0, heating=True, unread_ways=["c1"])
    assert burn.status is FREE


def test_a_way_that_cannot_be_read_locks_the_stop_of_a_burn() -> None:
    rooms = [room("a", valve("v", 10))]
    st = burning(rooms)
    end = step(st, rooms, T0 + 2 * MIN, heating=True, unread_ways=("c1",))
    assert end.status is LOCKED
    plain = step(st, rooms, T0 + 2 * MIN, heating=True)
    assert plain.status is HELD


def test_a_relay_still_opening_is_an_ordinary_start_beside_a_way_that_cannot_be_read() -> None:
    st = first([room("a", relay("r"))], unread_ways=["c1"])
    assert st.status is OPENING


# --- not_known, whatever the way or the hold (the contract's change 5) ---------------------------


def test_not_known_names_every_device_that_cannot_be_read_also_held_or_behind_a_shut_way() -> None:
    rooms = [
        room("a", valve("h", None, held=True)),
        room("b", valve("s", None), way=RoomWay.SHUT_SAFETY),
        room("c", valve("i", None), way=RoomWay.SHUT_IDLE, circuit="c1", asks=False),
        room("d", relay("r", None), way=RoomWay.SHUT_SAFETY),
        room("e", valve("ok", 30)),
    ]
    st = first(rooms)
    assert st.not_known == ("h", "i", "r", "s")
    assert st.sum_pct == pytest.approx(30.0)
    burn = step(GuardState(), rooms, T0, heating=True)
    assert burn.not_known == ("h", "i", "r", "s")


def test_not_known_is_sorted_and_empty_when_everything_is_read() -> None:
    assert first([room("a", valve("z", None), valve("b", None), valve("m", None))]).not_known == (
        "b",
        "m",
        "z",
    )
    assert first([room("a", valve("z", 1), valve("b", 2))]).not_known == ()


# --- never raises, never mutates -----------------------------------------------------------------


@pytest.mark.parametrize("now", [math.nan, math.inf, -math.inf, 0.0, -5.0, 1e18])
def test_a_clock_that_is_no_time_never_raises(now: float) -> None:
    rooms = [room("a", valve("v", 10), relay("r"))]
    for heating in (False, True):
        st = follow_guard(GuardState(), CFG, rooms, now, heating=heating, opening_s=T_S)
        assert isinstance(st, GuardState)


@pytest.mark.parametrize(
    "opening_s", [math.nan, math.inf, -math.inf, -5.0, None, "180", True, 1e12]
)
def test_an_opening_time_that_is_no_time_never_raises(opening_s: Any) -> None:
    rooms = [room("a", valve("v", 10), relay("r"))]
    for heating in (False, True):
        st = step(GuardState(), rooms, T0, heating=heating, opening_s=opening_s)
        assert isinstance(st, GuardState)
        assert st.status in (FREE, OPENING, HELD, LOCKED)


def test_junk_in_every_field_of_an_opening_never_raises() -> None:
    junk = [None, True, "x", "", math.nan, math.inf, -math.inf, -1, 1e9, [], {}, object()]
    for j in junk:
        rooms = [
            GuardRoom(
                "a", openings=(Opening("v", percent=j, on=j, on_since=j, shut_at=j),), asks=True
            ),
            GuardRoom(
                "b", openings=(Opening("r", relay=True, percent=j, on=j, on_since=j, shut_at=j),)
            ),
        ]
        for heating in (False, True):
            st = step(GuardState(), rooms, T0, heating=heating)
            assert isinstance(st, GuardState)
            assert st.sum_pct is not None
            assert math.isfinite(st.sum_pct)
            assert st.sum_pct >= 0.0


def test_the_inputs_are_left_alone_and_the_step_is_repeatable() -> None:
    rooms = [room("a", valve("v", 30), relay("r")), room("b", valve("v", 20))]
    before = repr(rooms)
    prev = step(GuardState(), rooms, T0, heating=True)
    snapshot = repr(prev)
    one = step(prev, rooms, T0 + 100, heating=True)
    two = step(prev, rooms, T0 + 100, heating=True)
    assert one == two
    assert repr(prev) == snapshot
    assert repr(rooms) == before


def test_rooms_may_be_given_as_a_tuple_or_a_list_or_a_generator_of_the_same_result() -> None:
    rooms = [room("a", valve("v", 30)), room("b", valve("w", 25))]
    assert step(GuardState(), tuple(rooms), T0) == step(GuardState(), rooms, T0)


# --- closed-loop runs: the guard's three promises over a day ------------------------------------
#
# Several relay rooms (and, in some runs, valves in percent) with random shares, a fixed seed. VT
# calls whenever a room is on or a valve is open; the caller heats only while the guard does not
# hold. Each step checks, from the model and not from the guard:
#   (a) ``holding`` is never False while not heating with a sum below X;
#   (b) a burn never goes on for W or more below Y once everything was read;
#   (c) each start is at X or above; and the sum the guard reports is the model's own.

STEP_S = 10.0
DAY_STEPS = 8640
EPS = 1e-6


class _Day:
    """A day's rooms: each relay's on/off per 10-second step, each valve's percent."""

    def __init__(
        self,
        seed: int,
        *,
        relays: int,
        cycle_s: int,
        share: tuple[float, float],
        valves: int = 0,
    ) -> None:
        rng = random.Random(seed)
        n = DAY_STEPS + 1
        per_cycle = cycle_s // int(STEP_S)
        self.relay_on: list[list[bool]] = []
        for _ in range(relays):
            offset = rng.randrange(per_cycle)
            on = [False] * (n + 2 * per_cycle)
            k = -1
            while k * per_cycle < n + per_cycle:
                s = rng.uniform(*share)
                length = round(s * per_cycle)
                start = k * per_cycle + offset
                for i in range(start, start + length):
                    if 0 <= i < len(on):
                        on[i] = True
                k += 1
            self.relay_on.append(on[:n])
        self.valve_pct: list[list[float]] = []
        for _ in range(valves):
            values: list[float] = []
            while len(values) < n:
                p = round(rng.choice([0.0, 0.0, rng.uniform(0, 100)]), 1)
                values.extend([p] * rng.randrange(30, 180))
            self.valve_pct.append(values[:n])
        # the start of each relay's present run of "on", seen from the first step (T0)
        self.run_start: list[list[int]] = []
        for on in self.relay_on:
            starts: list[int] = []
            for i, v in enumerate(on):
                starts.append((starts[-1] if i and on[i - 1] else i) if v else -1)
            self.run_start.append(starts)

    def rooms(self, i: int, *, on_since: bool, ask_always: bool = False) -> list[GuardRoom]:
        out: list[GuardRoom] = []
        for r, on in enumerate(self.relay_on):
            since = (
                T0 + self.run_start[r][i] * STEP_S
                if on[i] and on_since and self.run_start[r][i] >= 0
                else None
            )
            out.append(
                room(f"r{r}", relay(f"relay{r}", on[i], on_since=since), asks=on[i] or ask_always)
            )
        for v, values in enumerate(self.valve_pct):
            out.append(
                room(f"v{v}", valve(f"valve{v}", values[i]), asks=values[i] > 0 or ask_always)
            )
        return out

    def calls(self, i: int) -> bool:
        return any(on[i] for on in self.relay_on) or any(v[i] > SHUT_PCT for v in self.valve_pct)

    def expected_sum(self, i: int, opening_s: float) -> float:
        total_ = 0.0
        for r, on in enumerate(self.relay_on):
            if on[i] and (i - self.run_start[r][i]) * STEP_S >= opening_s - EPS:
                total_ += 100.0
        for values in self.valve_pct:
            if values[i] > SHUT_PCT:
                total_ += values[i]
        return total_


def _run_day(
    day: _Day,
    config: GuardConfig,
    opening_s: float,
    *,
    on_since: bool = True,
    start_in_a_burn: bool = False,
) -> tuple[int, int, set[GuardStatus]]:
    """Closed loop for a day; returns the starts with the guard, the starts with no guard and the
    statuses seen. Asserts the three promises at every step."""
    x, y, wait_s = config.start, config.stop, config.wait_min * MIN
    state = GuardState()
    heating = start_in_a_burn and day.calls(0)
    below_run_start: float | None = None
    starts = 0
    plain_starts = 0
    seen: set[GuardStatus] = set()
    previous_call = False
    for i in range(DAY_STEPS):
        t = T0 + i * STEP_S
        if day.calls(i) and not previous_call:
            plain_starts += 1
        previous_call = day.calls(i)
        state = follow_guard(
            state, config, day.rooms(i, on_since=on_since), t, heating=heating, opening_s=opening_s
        )
        seen.add(state.status)
        assert state.sum_pct == pytest.approx(day.expected_sum(i, opening_s)), (i, state)
        # (a) while not heating, below X: holding
        if not heating and state.sum_pct < x - EPS:
            assert state.holding, (i, state)
        if not heating and state.sum_pct >= x - EPS:
            assert not state.holding, (i, state)
        # (b) a burn below Y for W or more, everything read: held
        if heating and state.all_read and state.sum_pct < y - EPS:
            below_run_start = t if below_run_start is None else below_run_start
            if t - below_run_start >= wait_s + STEP_S:
                assert state.holding, (i, state)
        else:
            below_run_start = None
        if heating and state.sum_pct >= y - EPS:
            assert not state.holding, (i, state)
        # the caller: heat while VT calls and the guard does not hold
        will_heat = day.calls(i) and not state.holding
        if will_heat and not heating:
            starts += 1
            # (c) a start only at X or above
            assert state.sum_pct >= x - EPS, (i, state)
        heating = will_heat
    return starts, plain_starts, seen


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
@pytest.mark.parametrize(
    ("cycle_s", "wait_min"),
    [(600, 10), (900, 10), (300, 10), (300, 2), (600, 2)],
)
def test_a_day_of_relay_rooms_keeps_the_three_promises(
    seed: int, cycle_s: int, wait_min: int
) -> None:
    day = _Day(seed, relays=3, cycle_s=cycle_s, share=(0.1, 1.0))
    starts, plain, seen = _run_day(day, cfg(wait_min=wait_min), T_S)
    assert seen <= {FREE, OPENING, HELD, LOCKED}
    assert starts >= 0
    assert plain >= 0


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_a_day_of_relays_found_on_with_no_time_of_their_own_keeps_the_promises(seed: int) -> None:
    day = _Day(seed, relays=4, cycle_s=600, share=(0.2, 1.0))
    _run_day(day, cfg(wait_min=10), T_S, on_since=False)


@pytest.mark.parametrize("seed", [21, 22, 23])
@pytest.mark.parametrize("opening_s", [0.0, 180.0, 300.0, 600.0])
def test_a_day_of_relays_and_valves_in_percent_keeps_the_promises(
    seed: int, opening_s: float
) -> None:
    day = _Day(seed, relays=2, cycle_s=600, share=(0.2, 0.9), valves=3)
    _run_day(day, cfg(wait_min=10), opening_s)
    valves_only = _Day(seed, relays=0, cycle_s=600, share=(0.2, 0.9), valves=4)
    _run_day(valves_only, cfg(wait_min=2), opening_s)


@pytest.mark.parametrize("seed", [31, 32])
def test_a_day_with_other_limits_keeps_the_promises(seed: int) -> None:
    day = _Day(seed, relays=1, cycle_s=600, share=(0.3, 1.0), valves=4)
    _run_day(day, cfg(start=100, stop=50, wait_min=1), 120.0)
    _run_day(day, cfg(start=20, stop=10, wait_min=15), 0.0)


@pytest.mark.parametrize("seed", [41, 42, 43])
def test_a_day_that_starts_in_a_burn_keeps_the_promises(seed: int) -> None:
    """A restart in a burn: the kept heat goes on and is judged once every opening was read."""
    day = _Day(seed, relays=3, cycle_s=600, share=(0.3, 1.0), valves=1)
    _run_day(day, cfg(wait_min=10), T_S, start_in_a_burn=True)


@pytest.mark.parametrize("seed", [51, 52, 53, 54, 55])
@pytest.mark.parametrize("cycle_s", [600, 900])
def test_relays_with_a_ten_minute_wait_add_no_starts_over_a_day(seed: int, cycle_s: int) -> None:
    """The plan's fact 36 for a 10- and a 15-minute cycle, T 3 and W 10 minutes: no more starts
    than with no guard at all (the model's rooms calling alone, the boiler following VT)."""
    day = _Day(seed, relays=3, cycle_s=cycle_s, share=(0.4, 1.0))
    starts, plain, _ = _run_day(day, cfg(wait_min=10), T_S)
    assert starts <= plain


# --- the caller's rule ---------------------------------------------------------------------------


def test_heat_is_off_while_any_hold_status_and_on_only_as_free() -> None:
    """The caller's rule, in one place: ``holding`` is exactly "no heat for the rooms"."""
    for status in GuardStatus:
        held = status in (OPENING, HELD, LOCKED, GuardStatus.SMALL_ROOMS)
        assert GuardState(status=status).holding is held


# --- W9.2: ``open_sum``, the guard's count without the guard's state ----------------------------
#
# Written from the second contract of W9 (section A): the same way of counting as ``follow_guard``
# (shut positions, one device once at its lower reading, ``RoomWay``, unreadable 0), but a valve
# the plugin holds counts at its reading, a device in ``without`` counts nothing, and a valve in
# ``told`` counts the lower of its reading and that number.


def _sum(rooms: Sequence[GuardRoom], now: float = T0, **kw: Any) -> float:
    kw.setdefault("heating", True)
    kw.setdefault("relays_on", None)
    return open_sum(rooms, now, **kw)


@pytest.mark.parametrize(
    "rooms",
    [
        [],
        [room("a", valve("a-v", 40))],
        [room("a", valve("a-v", 40), valve("a-w", 30)), room("b", valve("b-v", 20))],
        [room("a", valve("dev", 40)), room("b", valve("dev", 30))],  # one device, two rooms
        [room("a", valve("a-v", 5)), room("b", valve("b-v", 5.1)), room("c", valve("c-v", 0))],
        [room("a", valve("a-v", 60, shut_at=60)), room("b", valve("b-v", 60.1, shut_at=60))],
        [room("a", valve("a-v", 40), valve("a-w", None)), room("b", valve("b-v", "abc"))],
        [
            room(
                "a", valve("a-v", math.nan), valve("a-w", -1), valve("a-x", 101), valve("a-y", True)
            )
        ],
        [
            room("a", valve("a-v", 40), way=RoomWay.SHUT_SAFETY),
            room("b", valve("b-v", 40), way=RoomWay.SHUT_IDLE, asks=True),
            room("c", valve("c-v", 40), way=RoomWay.OPEN),
        ],
        [room("a", relay("a-r", True), valve("a-v", 25)), room("b", relay("b-r", False))],
    ],
)
@pytest.mark.parametrize("heating", [True, False])
def test_open_sum_counts_as_follow_guard_does(rooms: Sequence[GuardRoom], heating: bool) -> None:
    """One way of counting: with no valve held, the sum is the guard's own, whatever the rooms."""
    state = step(GuardState(), rooms, T0, heating=heating)
    assert state.sum_pct is not None
    assert _sum(rooms, heating=heating, opening_s=T_S, relays_on=state.relays_on) == pytest.approx(
        state.sum_pct
    )


def test_open_sum_of_no_rooms_is_zero() -> None:
    assert _sum([]) == 0.0
    assert _sum([room("a")]) == 0.0


def test_open_sum_adds_valves_and_counts_a_device_two_rooms_name_once() -> None:
    assert _sum([room("a", valve("v1", 20), valve("v2", 20))]) == pytest.approx(40.0)
    rooms = [room("a", valve("dev", 40)), room("b", valve("dev", 25))]
    assert _sum(rooms) == pytest.approx(25.0)  # at the lower reading, once


@pytest.mark.parametrize(
    ("percent", "shut_at", "counts"),
    [
        (5.0, 0.0, 0.0),
        (5.1, 0.0, 5.1),
        (10.0, 10.0, 0.0),
        (10.1, 10.0, 10.1),
        (0.0, 0.0, 0.0),
        (100.0, 0.0, 100.0),
    ],
)
def test_open_sum_shut_positions_count_zero(percent: float, shut_at: float, counts: float) -> None:
    assert _sum([room("a", valve("v", percent, shut_at=shut_at))]) == pytest.approx(counts)


@pytest.mark.parametrize("junk", [None, True, False, "40", "", math.nan, math.inf, -1, 100.5, []])
def test_open_sum_an_unreadable_valve_counts_zero_and_never_raises(junk: Any) -> None:
    assert _sum([room("a", valve("v", junk), valve("w", 30))]) == pytest.approx(30.0)


def test_open_sum_counts_a_valve_the_plugin_holds_at_its_reading() -> None:
    """R10 is for the guard: ``follow_guard`` counts a held valve 0, this counts it as it reads."""
    rooms = [room("a", valve("v", 40, held=True)), room("b", valve("w", 10))]
    assert step(GuardState(), rooms, T0, heating=True).sum_pct == pytest.approx(10.0)
    assert _sum(rooms) == pytest.approx(50.0)
    # a held valve that is shut or unreadable still counts what any other would
    assert _sum([room("a", valve("v", 5, held=True), valve("w", None, held=True))]) == 0.0


def test_open_sum_leaves_out_the_devices_named_in_without() -> None:
    rooms = [room("a", valve("v", 40), valve("w", 20)), room("b", valve("x", 10))]
    assert _sum(rooms, without={"v"}) == pytest.approx(30.0)
    assert _sum(rooms, without={"v", "w", "x"}) == 0.0
    assert _sum(rooms, without={"zzz"}) == pytest.approx(
        70.0
    )  # an unknown device: nothing left out
    assert _sum(rooms, without=()) == pytest.approx(70.0)
    shared = [room("a", valve("dev", 40)), room("b", valve("dev", 25))]
    assert _sum(shared, without=["dev"]) == 0.0  # left out in every room that names it


def test_open_sum_a_valve_in_told_counts_the_lower_of_its_reading_and_that_number() -> None:
    rooms = [room("a", valve("v", 40)), room("b", valve("w", 20))]
    assert _sum(rooms, told={"v": 30.0}) == pytest.approx(50.0)  # VT is about to write 30
    assert _sum(rooms, told={"v": 60.0}) == pytest.approx(60.0)  # never more than it reads
    assert _sum(rooms, told={"v": 40.0}) == pytest.approx(60.0)
    assert _sum(rooms, told={"v": 30.0, "w": 10.0}) == pytest.approx(40.0)
    assert _sum(rooms, told={"zzz": 0.0}) == pytest.approx(60.0)  # not in a room: nothing
    assert _sum(rooms, told=None) == pytest.approx(60.0)
    assert _sum(rooms, told={}) == pytest.approx(60.0)
    assert _sum(rooms, told={"v": 30.0}, without={"v"}) == pytest.approx(20.0)


@pytest.mark.parametrize("junk", [None, "x", math.nan, True, math.inf])
def test_open_sum_an_unusable_told_number_never_raises_and_never_adds(junk: Any) -> None:
    rooms = [room("a", valve("v", 40)), room("b", valve("w", 20))]
    total_ = _sum(rooms, told={"v": junk})
    assert math.isfinite(total_)
    assert 20.0 <= total_ <= 60.0


def test_open_sum_relays_on_none_counts_every_relay_that_is_on_in_full() -> None:
    """``None``: the guard is off and keeps no times, so a relay that is on is a way (R2, R34)."""
    rooms = [
        room("a", relay("r1", True)),
        room("b", relay("r2", True)),
        room("c", relay("r3", False)),
    ]
    assert _sum(rooms, relays_on=None, opening_s=T_S) == pytest.approx(200.0)
    assert _sum([room("a", relay("r", None))], relays_on=None) == 0.0  # unreadable
    assert _sum([room("a", relay("r", "on"))], relays_on=None) == 0.0


@pytest.mark.parametrize(
    ("on_for_s", "counts"),
    [(0.0, 0.0), (179.0, 0.0), (180.0, 100.0), (181.0, 100.0), (3600.0, 100.0)],
)
def test_open_sum_a_relay_counts_once_it_has_been_on_for_the_opening_time(
    on_for_s: float, counts: float
) -> None:
    rooms = [room("a", relay("r", True))]
    assert _sum(rooms, relays_on=[("r", T0 - on_for_s)], opening_s=T_S) == pytest.approx(counts)
    assert _sum(rooms, relays_on=[("r", T0 - on_for_s)], opening_s=0.0) == pytest.approx(100.0)


def test_open_sum_a_relay_that_is_off_or_unreadable_counts_zero_whatever_the_times() -> None:
    times = [("r", T0 - 3600.0)]
    assert _sum([room("a", relay("r", False))], relays_on=times, opening_s=T_S) == 0.0
    assert _sum([room("a", relay("r", None))], relays_on=times, opening_s=T_S) == 0.0


def test_open_sum_a_relay_time_later_than_now_counts_from_now() -> None:
    rooms = [room("a", relay("r", True))]
    assert _sum(rooms, relays_on=[("r", T0 + 500.0)], opening_s=T_S) == 0.0
    assert _sum(rooms, relays_on=[("r", T0 + 500.0)], opening_s=0.0) == pytest.approx(100.0)


def test_open_sum_respects_the_way_to_the_room() -> None:
    """Behind a mixing valve closed for safety nothing counts; one closed as no room claims its
    water counts only before the boiler heats, for a room that asks and VT has started."""
    safe = [room("a", valve("v", 40), way=RoomWay.SHUT_SAFETY)]
    idle = [room("a", valve("v", 40), way=RoomWay.SHUT_IDLE, asks=True)]
    idle_quiet = [room("a", valve("v", 40), way=RoomWay.SHUT_IDLE, asks=False)]
    assert _sum(safe, heating=False) == 0.0
    assert _sum(safe, heating=True) == 0.0
    assert _sum(idle, heating=False) == pytest.approx(40.0)
    assert _sum(idle, heating=True) == 0.0
    assert _sum(idle_quiet, heating=False) == 0.0


def test_open_sum_of_a_valve_held_behind_a_way_that_is_shut_still_counts_zero() -> None:
    held = [room("a", valve("v", 40, held=True), way=RoomWay.SHUT_SAFETY)]
    assert _sum(held) == 0.0


@pytest.mark.parametrize("opening_s", [None, "x", math.nan, math.inf, -5.0, True])
def test_open_sum_with_an_unusable_opening_time_never_raises(opening_s: Any) -> None:
    rooms = [room("a", relay("r", True), valve("v", 30))]
    total_ = open_sum(rooms, T0, heating=True, relays_on=[("r", T0 - 60.0)], opening_s=opening_s)
    assert math.isfinite(total_)
    assert 30.0 <= total_ <= 130.0


@pytest.mark.parametrize("now", [math.nan, math.inf])
def test_open_sum_with_an_unusable_clock_never_raises(now: Any) -> None:
    rooms = [room("a", relay("r", True), valve("v", 30))]
    total_ = open_sum(rooms, now, heating=True, relays_on=[("r", T0)], opening_s=T_S)
    assert isinstance(total_, float)
    assert not math.isnan(total_)


@pytest.mark.parametrize("junk", [None, [("r", "x")], [("r", math.nan)]])
def test_open_sum_unusable_relay_times_never_raise(junk: Any) -> None:
    rooms = [room("a", relay("r", True), valve("v", 30))]
    total_ = open_sum(rooms, T0, heating=True, relays_on=junk, opening_s=T_S)
    assert math.isfinite(total_)
    assert 30.0 <= total_ <= 130.0


# --- rule 6b: everything shut holds at 3 minutes, where W is longer (2027-01-01) ------------------
#
# While it heats, with every device read at the step and shut — a valve at or below its shut
# position, a relay off —, for ``SHUT_HOLD_S`` (3 minutes) without a break, the guard holds, where W
# is longer: "hold heating and alarm" must not hold later than the low-flow alarm comes. A relay
# just switched on is a way, whatever its opening time; a valve the plugin holds open is a way; a
# device whose water does not pass (a closed mixing valve) has no way, so it is shut; a device that
# cannot be read, or that has not been read yet, leaves W alone; with no device at all the rule
# never applies. The moment it began is ``GuardState.shut_since``, kept like ``below_since``.

SHUT_S = 180.0


def hold_after(
    rooms: Sequence[GuardRoom] | Callable[[float], Sequence[GuardRoom]],
    config: GuardConfig = CFG,
    *,
    limit: float = 1300.0,
    **kw: Any,
) -> float | None:
    """A burn followed second by second from T0 (``heating`` throughout): the seconds after T0 at
    which the guard first holds; ``None`` where not within ``limit``."""
    state = GuardState()
    t = 0.0
    while t <= limit:
        state = step(
            state, rooms(t) if callable(rooms) else rooms, T0 + t, heating=True, config=config, **kw
        )
        if state.holding:
            return t
        t += 1.0
    return None


def test_the_shut_hold_is_three_minutes_and_the_state_has_its_moment() -> None:
    from custom_components.vtherm_smart_boiler.core import valve_guard as module

    assert module.SHUT_HOLD_S == SHUT_S
    assert GuardState().shut_since is None


SHUT_DEVICES = [
    pytest.param([valve("v", 0.0)], True, id="valve_0"),
    pytest.param([valve("v", 5.0)], True, id="valve_5"),
    pytest.param([valve("v", 5.1)], False, id="valve_5.1"),
    pytest.param([valve("v", 12.0, shut_at=12.0)], True, id="valve_at_its_closed_position"),
    pytest.param([valve("v", 12.1, shut_at=12.0)], False, id="valve_above_its_closed_position"),
    pytest.param([relay("r", False)], True, id="relay_off"),
    pytest.param([valve("v", 0.0), relay("r", False)], True, id="valve_and_relay_shut"),
    pytest.param([valve("v", 0.0), valve("w", 5.1)], False, id="one_valve_open_a_little"),
    pytest.param([valve("v", 0.0), valve("w", 5.0), relay("r", False)], True, id="three_shut"),
]


@pytest.mark.parametrize("wait", [1, 2, 3, 10, 15])
@pytest.mark.parametrize(("devices", "shut"), SHUT_DEVICES)
def test_everything_shut_holds_at_the_shorter_of_w_and_three_minutes(
    devices: list[Opening], shut: bool, wait: int
) -> None:
    """A burn below Y with everything shut: the hold at min(W, 3 minutes); with a device above its
    shut position (5.1 %) it is W alone, as it was."""
    expected = min(wait * MIN, SHUT_S) if shut else wait * MIN
    assert hold_after([room("a", *devices)], cfg_w(wait)) == expected


def test_the_hold_of_everything_shut_is_a_plain_held_with_its_moment() -> None:
    rooms = [room("a", valve("v", 0.0))]
    config = cfg_w(10)
    st = burning(rooms, config)
    assert (st.status, st.shut_since) == (FREE, T0)
    one_before = step(st, rooms, T0 + SHUT_S - 1, heating=True, config=config)
    assert (one_before.status, one_before.shut_since) == (FREE, T0)
    at = step(one_before, rooms, T0 + SHUT_S, heating=True, config=config)
    assert (at.status, at.holding, at.shut_since) == (HELD, True, T0)
    assert at.below_since == T0  # W's own count runs on beside it


@pytest.mark.parametrize("opening_s", [180.0, 600.0])
def test_a_relay_switched_on_at_two_fifty_nine_is_a_way_and_the_rule_is_not_applied(
    opening_s: float,
) -> None:
    """The relay off for 2:59, then on: a relay that has just been switched on is a way, whatever
    its opening time. With T 3 minutes it counts 100 at 3 minutes more and nothing ever holds; with
    T 10 minutes W alone holds (10 minutes from the start)."""

    def rooms(t: float) -> list[GuardRoom]:
        return [room("a", relay("r", t >= 179.0))]

    st = burning(rooms(0.0), cfg_w(10))
    for t in (60.0, 178.0):
        st = step(st, rooms(t), T0 + t, heating=True, config=cfg_w(10), opening_s=opening_s)
        assert st.shut_since == T0
    st = step(st, rooms(179.0), T0 + 179.0, heating=True, config=cfg_w(10), opening_s=opening_s)
    assert (st.status, st.shut_since) == (FREE, None)
    expected = None if opening_s == 180.0 else 600.0
    assert hold_after(rooms, cfg_w(10), opening_s=opening_s) == expected


@pytest.mark.parametrize("junk", [*JUNK, -5.0, 150.0], ids=repr)
def test_a_valve_that_cannot_be_read_leaves_the_rule_not_applied_and_w_alone(junk: Any) -> None:
    """One valve read at the first step and shut, the other read at 60 %, then the other one gone
    — a number no valve can be, or no number at all: the rule does not apply, W counts as ever (10
    minutes from the first step below Y); nothing raises."""

    def rooms(t: float) -> list[GuardRoom]:
        if t == 0.0:
            return [room("a", valve("v", 0.0)), room("b", valve("w", 60.0))]
        return [room("a", valve("v", 0.0)), room("b", valve("w", junk))]

    st = step(GuardState(), rooms(0.0), T0, heating=True, config=cfg_w(10))
    t = 1.0
    while t <= 700.0:
        st = step(st, rooms(t), T0 + t, heating=True, config=cfg_w(10))
        assert st.shut_since is None, t
        if st.holding:
            break
        t += 1.0
    assert t == 601.0  # W from the first step below Y


@pytest.mark.parametrize("on", [n for n in JUNK if not isinstance(n, bool)], ids=repr)
def test_a_relay_that_cannot_be_read_leaves_the_rule_not_applied_and_w_alone(on: Any) -> None:
    def rooms(t: float) -> list[GuardRoom]:
        if t == 0.0:
            return [room("a", valve("v", 0.0)), room("b", relay("r", True))]
        return [room("a", valve("v", 0.0)), room("b", relay("r", on))]

    st = step(GuardState(), rooms(0.0), T0, heating=True, config=cfg_w(10))
    t = 1.0
    while t <= 700.0:
        st = step(st, rooms(t), T0 + t, heating=True, config=cfg_w(10))
        assert st.shut_since is None, t
        if st.holding:
            break
        t += 1.0
    assert t > SHUT_S  # never at 3 minutes: W alone, as before


@pytest.mark.parametrize(
    "way",
    [
        pytest.param(("valve", 60.0), id="valve_opens_wide"),
        pytest.param(("valve", 5.1), id="valve_opens_a_little"),
        pytest.param(("relay", True), id="relay_switched_on"),
    ],
)
def test_a_break_in_the_shut_starts_the_three_minutes_again(way: tuple[str, Any]) -> None:
    """Shut for 2:50, a way open for one step, shut again: the 3 minutes count from the second
    shutting."""
    kind, value = way

    def devices(t: float) -> list[GuardRoom]:
        broken = t == 170.0
        if kind == "valve":
            return [room("a", valve("v", value if broken else 0.0))]
        return [room("a", relay("r", broken))]

    config = cfg_w(10)
    st = GuardState()
    for t in range(0, 171):
        st = step(st, devices(float(t)), T0 + t, heating=True, config=config)
    assert st.shut_since is None  # the break
    st = step(st, devices(171.0), T0 + 171.0, heating=True, config=config)
    assert st.shut_since == T0 + 171.0
    assert hold_after(devices, config) == 171.0 + SHUT_S


@pytest.mark.parametrize(
    "devices",
    [
        [valve("v", 0.0, held=True)],
        [valve("v", 0.0, held=True), valve("w", 0.0)],
        [valve("v", 100.0, held=True), valve("w", 0.0)],
    ],
    ids=["held_alone", "held_and_shut", "held_and_wide"],
)
def test_a_valve_the_plugin_holds_open_is_a_way_and_the_rule_is_not_applied(
    devices: list[Opening],
) -> None:
    """W9: a valve held open counts 0 in the sum (it is no opening VT asked for) but is no shut
    valve: the rule leaves W alone."""
    assert hold_after([room("a", *devices)], cfg_w(10)) == 600.0


@pytest.mark.parametrize("way", [RoomWay.SHUT_SAFETY, RoomWay.SHUT_IDLE])
@pytest.mark.parametrize(
    "device", [valve("v", 60.0), relay("r", True, on_since=T0 - HOUR)], ids=["valve_60", "relay_on"]
)
def test_a_device_behind_a_closed_mixing_valve_has_no_way_and_counts_as_shut(
    way: RoomWay, device: Opening
) -> None:
    """Rule 10: in a burn a circuit closed for safety — or closed as no room claims its water —
    lets nothing through; a valve at 60 % or a relay on behind it is shut for the water: hold at 3
    minutes."""
    rooms = [room("a", device, way=way)]
    assert hold_after(rooms, cfg_w(10)) == SHUT_S


def test_an_open_circuit_beside_a_closed_one_keeps_the_sum_and_holds_nothing() -> None:
    rooms = [
        room("a", valve("v", 60.0)),
        room("b", valve("w", 60.0), way=RoomWay.SHUT_SAFETY),
    ]
    assert hold_after(rooms, cfg_w(10)) is None


def test_a_device_two_rooms_name_is_shut_where_any_of_its_readings_is() -> None:
    """One valve in two rooms: in one the water does not reach it (a closed circuit), in the other
    it reads 60 % — shut; or the two rooms read it at 0 and at 60 — shut."""
    closed_one = [
        room("a", valve("v", 60.0)),
        room("b", valve("v", 60.0), way=RoomWay.SHUT_SAFETY),
    ]
    assert hold_after(closed_one, cfg_w(10)) == SHUT_S
    disagree = [room("a", valve("v", 0.0)), room("b", valve("v", 60.0))]
    assert hold_after(disagree, cfg_w(10)) == SHUT_S
    agree = [room("a", valve("v", 60.0)), room("b", valve("v", 60.0))]
    assert hold_after(agree, cfg_w(10)) is None


def test_a_room_vt_has_not_started_that_names_no_device_leaves_w_alone() -> None:
    """Rule 9 and 6b: a room VT has not started names no opening — not everything was read yet,
    and its radiator may be open: no shut moment at all, so no hold at 3 minutes. W counts from
    the 10 minutes after which everything is taken as read, and holds 10 minutes later."""
    rooms = [room("a", valve("v", 0.0)), GuardRoom("b", started=False, asks=False)]
    st = burning(rooms, cfg_w(10))
    assert (st.all_read, st.shut_since, st.below_since) == (False, None, None)
    for t in (60.0, 300.0, SHUT_S + 10.0, READ_ALL_S - 1.0, READ_ALL_S + SHUT_S + 10.0):
        st = step(st, rooms, T0 + t, heating=True, config=cfg_w(10))
        assert (st.status, st.shut_since) == (FREE, None)
    assert hold_after(rooms, cfg_w(10)) == READ_ALL_S + 600.0


def test_a_step_that_reads_everything_begins_the_three_minutes_at_once() -> None:
    lost = [room("a", valve("v", 0.0)), room("b", valve("w", None))]
    read = [room("a", valve("v", 0.0)), room("b", valve("w", 0.0))]
    st = burning(lost, cfg_w(10))
    assert st.shut_since is None
    st = step(st, read, T0 + 1.0, heating=True, config=cfg_w(10))
    assert (st.all_read, st.shut_since) == (True, T0 + 1.0)
    one_before = step(st, read, T0 + 1.0 + SHUT_S - 1, heating=True, config=cfg_w(10))
    assert one_before.holding is False
    assert step(one_before, read, T0 + 1.0 + SHUT_S, heating=True, config=cfg_w(10)).holding


def test_not_heating_the_rule_holds_nothing_and_keeps_no_moment() -> None:
    """Not in a burn (VT's call ended, or a start being asked for): the start rule alone — no
    moment kept; in a burn that began again the 3 minutes count from its first step."""
    rooms = [room("a", valve("v", 0.0))]
    st = first(rooms, heating=False, config=cfg_w(10))
    assert (st.status, st.shut_since) == (HELD, None)
    st = step(st, rooms, T0 + 100.0, heating=False, config=cfg_w(10))
    assert st.shut_since is None
    burnt = step(GuardState(), rooms, T0, heating=True, config=cfg_w(10))
    assert burnt.shut_since == T0
    dropped = step(burnt, rooms, T0 + 100.0, heating=False, config=cfg_w(10))
    assert dropped.shut_since is None  # not in a burn: none kept
    again = step(dropped, rooms, T0 + 110.0, heating=True, config=cfg_w(10))
    assert again.shut_since == T0 + 110.0
    assert (
        step(again, rooms, T0 + 110.0 + SHUT_S - 1, heating=True, config=cfg_w(10)).status is FREE
    )
    assert step(again, rooms, T0 + 110.0 + SHUT_S, heating=True, config=cfg_w(10)).status is HELD


def test_the_wait_kept_over_the_step_that_ends_the_burn_while_the_caller_heats_on() -> None:
    """As for W (``below_since``): after the hold the caller may go on giving ``heating``; the
    hold and its moment stay, and a step with no heating drops the moment."""
    rooms = [room("a", valve("v", 0.0))]
    config = cfg_w(10)
    stopped = step(burning(rooms, config), rooms, T0 + SHUT_S, heating=True, config=config)
    assert stopped.holding
    for k in range(1, 30):
        again = step(stopped, rooms, T0 + SHUT_S + 10 * k, heating=True, config=config)
        assert again.holding is True
        assert again.shut_since == stopped.shut_since == T0
        stopped = again
    off = step(stopped, rooms, T0 + 600.0, heating=False, config=config)
    assert off.shut_since is None
    assert off.status is HELD  # and asks for X again


@pytest.mark.parametrize(("opens", "free"), [(60.0, True), (5.1, True), (0.0, False)])
def test_a_way_opening_after_the_hold_lets_heating_go_on_again(opens: float, free: bool) -> None:
    """After the hold at 3 minutes a valve opens in the burn (W 10, so W has not run out): above
    5 % it is no longer shut — free again; still shut, held."""
    config = cfg_w(10)
    shut = [room("a", valve("v", 0.0))]
    stopped = step(burning(shut, config), shut, T0 + SHUT_S, heating=True, config=config)
    assert stopped.holding
    now = step(
        stopped, [room("a", valve("v", opens))], T0 + SHUT_S + 10, heating=True, config=config
    )
    assert (now.status is FREE) is free
    assert (now.shut_since is None) is (opens > SHUT_PCT)


def test_with_no_device_at_all_the_rule_never_applies() -> None:
    """No rooms, or rooms naming no device: W alone — from the 10 minutes before everything can be
    counted as read (rule 9); the moment is never kept."""
    config = cfg_w(10)
    for rooms in ([], [room("a")], [room("a"), room("b")]):
        st = GuardState()
        t = 0.0
        while t <= 1300.0:
            st = step(st, rooms, T0 + t, heating=True, config=config)
            assert st.shut_since is None, (rooms, t)
            if st.holding:
                break
            t += 1.0
        assert t == READ_ALL_S + 600.0, rooms


@pytest.mark.parametrize("wait", [2, 10])
def test_a_plain_head_beside_the_shut_valves_leaves_w_alone(wait: int) -> None:
    """A room that can never tell its opening (a plain head) or names no device: its radiator may
    be open, as the low-flow alarm does not judge such a house either — rule 6b does not apply,
    W counts alone, and the hold is the lock as at W (asking) or a plain hold (not asking)."""
    rooms = [room("a", valve("v", 0.0)), room("p", tells=False)]
    assert hold_after(rooms, cfg_w(wait)) == wait * MIN
    st = step(burning(rooms, cfg_w(wait)), rooms, T0 + wait * MIN, heating=True, config=cfg_w(wait))
    assert (st.status, st.lock_rooms, st.shut_since) == (LOCKED, ("p",), None)
    quiet = [room("a", valve("v", 0.0)), room("p", tells=False, asks=False)]
    assert hold_after(quiet, cfg_w(wait)) == wait * MIN
    none_named = [room("a", valve("v", 0.0)), room("n", asks=False)]
    assert hold_after(none_named, cfg_w(wait)) == wait * MIN


def test_a_way_that_cannot_be_read_locks_the_hold_of_everything_shut() -> None:
    rooms = [room("a", valve("v", 0.0))]
    config = cfg_w(10)
    st = step(
        burning(rooms, config),
        rooms,
        T0 + SHUT_S,
        heating=True,
        config=config,
        unread_ways=("floor",),
    )
    assert (st.status, st.holding) == (LOCKED, True)


def test_a_wait_that_began_later_than_now_counts_from_now_for_the_shut_moment_too() -> None:
    """The clock set back: a moment later than ``now`` counts from ``now`` (never a longer hold)."""
    rooms = [room("a", valve("v", 0.0))]
    config = cfg_w(10)
    ahead = replace(burning(rooms, config), shut_since=T0 + 5 * HOUR)
    now = T0 + 10
    st = step(ahead, rooms, now, heating=True, config=config)
    assert st.shut_since == now
    assert st.status is FREE
    assert step(st, rooms, now + SHUT_S - 1, heating=True, config=config).status is FREE
    assert step(st, rooms, now + SHUT_S, heating=True, config=config).status is HELD


@pytest.mark.parametrize(
    "config",
    [None, GuardConfig(on=False), GuardConfig(wait_min="2"), GuardConfig(start=math.nan)],
    ids=["none", "off", "wait_text", "start_nan"],
)
def test_an_option_that_is_off_or_cannot_be_used_holds_nothing_and_keeps_no_moment(
    config: GuardConfig | None,
) -> None:
    rooms = [room("a", valve("v", 0.0))]
    st = step(GuardState(), rooms, T0, heating=True, config=config)
    st = step(st, rooms, T0 + 2 * SHUT_S, heating=True, config=config)
    assert st.holding is False
    assert st.shut_since is None


def test_the_rule_never_raises_on_junk_in_every_field_of_a_burn() -> None:
    """Whatever a device field holds, in a burn: no exception, and a status that is one of the
    four."""
    for junk in JUNK:
        rooms = [
            room("a", Opening("v", percent=junk, shut_at=junk, held=False)),
            room("b", Opening("r", relay=True, on=junk, on_since=junk)),
        ]
        st = GuardState()
        for t in (0.0, 100.0, SHUT_S, 2 * SHUT_S):
            st = step(st, rooms, T0 + t, heating=True, config=cfg_w(10))
        assert st.status in (FREE, OPENING, HELD, LOCKED)


# --- rule 6b where a bypass or a low-loss header is ticked -------------------------------------
# The water always has a way there and no low-flow warning comes: W alone counts.


@pytest.mark.parametrize("wait", [1, 2, 3, 10, 15])
def test_with_a_bypass_everything_shut_is_held_only_after_w_not_after_three_minutes(
    wait: int,
) -> None:
    rooms = [room("a", valve("v", 0.0)), room("b", relay("r", False))]
    assert hold_after(rooms, cfg_w(wait), bypass=True) == wait * MIN
    assert hold_after(rooms, cfg_w(wait), bypass=False) == min(wait * MIN, SHUT_S)


def test_with_a_bypass_no_shut_moment_is_kept_at_all() -> None:
    rooms = [room("a", valve("v", 0.0))]
    st = GuardState()
    for t in (0.0, 60.0, SHUT_S, 2 * SHUT_S, 590.0):
        st = step(st, rooms, T0 + t, heating=True, config=cfg_w(10), bypass=True)
        assert (st.status, st.shut_since) == (FREE, None)
    st = step(st, rooms, T0 + 600.0, heating=True, config=cfg_w(10), bypass=True)
    assert (st.status, st.shut_since) == (HELD, None)


def test_a_bypass_ticked_while_the_burn_goes_on_ends_the_three_minutes_from_then() -> None:
    """The option changes under a burn: the shut moment kept so far is dropped, not carried on."""
    rooms = [room("a", valve("v", 0.0))]
    config = cfg_w(10)
    st = step(GuardState(), rooms, T0, heating=True, config=config)
    assert st.shut_since == T0
    st = step(st, rooms, T0 + 100.0, heating=True, config=config, bypass=True)
    assert (st.shut_since, st.status) == (None, FREE)
    st = step(st, rooms, T0 + SHUT_S + 10.0, heating=True, config=config, bypass=True)
    assert (st.shut_since, st.status) == (None, FREE)


def test_a_bypass_taken_away_begins_the_three_minutes_only_then() -> None:
    rooms = [room("a", valve("v", 0.0))]
    config = cfg_w(10)
    st = step(GuardState(), rooms, T0, heating=True, config=config, bypass=True)
    st = step(st, rooms, T0 + 400.0, heating=True, config=config, bypass=False)
    assert st.shut_since == T0 + 400.0
    assert step(st, rooms, T0 + 400.0 + SHUT_S - 1, heating=True, config=config).status is FREE
    assert step(st, rooms, T0 + 400.0 + SHUT_S, heating=True, config=config).status is HELD


def test_a_bypass_leaves_every_other_rule_as_it_was() -> None:
    """Below the stop sum for W the guard holds as ever; a sum that reaches the start is free."""
    low = [room("a", valve("v", 10.0))]
    assert hold_after(low, cfg_w(2), bypass=True) == 2 * MIN
    high = [room("a", valve("v", 70.0))]
    assert hold_after(high, cfg_w(2), bypass=True) is None


@pytest.mark.parametrize("bypass", [None, 0, "", "yes", math.nan, [], {}], ids=repr)
def test_a_bypass_that_is_no_bool_never_raises(bypass: Any) -> None:
    rooms = [room("a", valve("v", 0.0))]
    st = GuardState()
    for t in (0.0, SHUT_S, 2 * SHUT_S, 600.0):
        st = step(st, rooms, T0 + t, heating=True, config=cfg_w(10), bypass=bypass)
    assert st.status in (FREE, OPENING, HELD, LOCKED)
