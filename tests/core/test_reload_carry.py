"""I23.5.6 (a): the pure rules of a settings save that carries control — ``core/reload_carry.py``.

Written from ``docs/en/development/plans/plan-i23-5-settings-save.md`` (R1, R3, decisions D2-D4),
aligned afterwards with the code's interface: ``CarryFacts`` holds the plain facts ``carry_refusal``
judges, one field per condition of R1 (the read-back as values: what it reported, what the last
write gave, the tolerance), and ``carry_refusal`` returns a ``Refusal`` (a ``StrEnum``) in the
documented order of its members, or ``None``.

A carry is control's level: ``carry_refusal`` returning ``None`` is "the stop makes no hand-back",
anything else is the hand-back as today. Every wrong, missing or mixed-up input must come out as a
refusal, never as a carry and never as a crash.
"""

from __future__ import annotations

import dataclasses
import itertools
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.const import CONTROL_TICK_SECONDS
from custom_components.vtherm_smart_boiler.core import reload_carry
from custom_components.vtherm_smart_boiler.core.hand_back import RELEASE_TOLERANCE_K
from custom_components.vtherm_smart_boiler.core.reload_carry import (
    CARRY_LAPSE_MAX_S,
    CarryFacts,
    Refusal,
    carry_fresh,
    carry_refusal,
    carry_taken,
    carry_window_s,
)

NAN = float("nan")
INF = float("inf")


# --- the window -----------------------------------------------------------------------------


def test_the_longest_lapse_a_carry_trusts_is_a_minute() -> None:
    """Facts 24 and 25: the OTGW and EMS-ESP lapse within a minute; nothing longer is carried."""
    assert CARRY_LAPSE_MAX_S == 60.0
    assert CONTROL_TICK_SECONDS == 10  # the plan's figures (50 s, 20 s) rest on a 10 s step


@pytest.mark.parametrize(
    ("lapse", "window"),
    [
        (60.0, 50.0),  # the OTGW's and EMS-ESP's own lapse: 50 s
        (30.0, 20.0),  # a route with a 30 s lapse
        (11.0, 1.0),  # just above one step: a window of a second still counts
        (60, 50.0),  # an integer, as a file's number may come
    ],
)
def test_the_window_is_the_lapse_less_one_control_step(lapse: float, window: float) -> None:
    assert carry_window_s(lapse, CONTROL_TICK_SECONDS) == pytest.approx(window)


@pytest.mark.parametrize("lapse", [10.0, 9.9, 5.0, 0.0, -1.0, -60.0])
def test_a_lapse_of_one_step_or_less_leaves_no_window(lapse: float) -> None:
    """``W <= 0``: no carry — the new run could not write before the boiler lets go."""
    assert carry_window_s(lapse, CONTROL_TICK_SECONDS) is None


@pytest.mark.parametrize("lapse", [60.001, 61.0, 120.0, 300.0, 3600.0])
def test_a_lapse_above_a_minute_is_not_carried(lapse: float) -> None:
    """A device whose own timeout is minutes would keep the plugin's water for that long."""
    assert carry_window_s(lapse, CONTROL_TICK_SECONDS) is None


@pytest.mark.parametrize("lapse", [None, NAN, INF, -INF, "60", True])
def test_a_lapse_not_known_or_not_a_number_is_not_carried(lapse: Any) -> None:
    assert carry_window_s(lapse, CONTROL_TICK_SECONDS) is None


@pytest.mark.parametrize("step", [-10.0, -1.0, NAN, INF, -INF, None])
def test_a_wrong_control_step_never_widens_the_window(step: Any) -> None:
    """A negative step would give a window longer than the lapse itself."""
    assert carry_window_s(60.0, step) is None


def test_the_window_is_never_longer_than_the_lapse_less_the_step() -> None:
    for lapse in (10.5, 20.0, 30.0, 45.0, 59.9, 60.0):
        window = carry_window_s(lapse, CONTROL_TICK_SECONDS)
        assert window is not None
        assert 0 < window <= CARRY_LAPSE_MAX_S - CONTROL_TICK_SECONDS
        assert window == pytest.approx(lapse - CONTROL_TICK_SECONDS)


# --- the new run: freshness ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("age", "fresh"),
    [
        (0.0, True),  # a run that starts as the old one stops
        (1.0, True),
        (49.999, True),  # just under a 50 s window
        (50.0, False),  # at the window: the device may already have let go
        (50.001, False),
        (60.0, False),
        (600.0, False),
    ],
)
def test_the_carry_is_fresh_only_below_the_window(age: float, fresh: bool) -> None:
    """D2 (a): the boundary pinned on both sides."""
    t0 = 1000.0
    assert carry_fresh(t0, t0 + age, 50.0) is fresh


def test_a_30_second_lapse_is_stale_at_20_seconds() -> None:
    window = carry_window_s(30.0, CONTROL_TICK_SECONDS)
    assert window == pytest.approx(20.0)
    assert carry_fresh(0.0, 19.9, window) is True
    assert carry_fresh(0.0, 20.0, window) is False
    assert carry_fresh(0.0, 25.0, window) is False


@pytest.mark.parametrize("now", [999.0, 0.0, -5000.0])
def test_a_clock_that_ran_backwards_is_not_fresh(now: float) -> None:
    """A negative age proves nothing about the device: refused, never taken as young."""
    assert carry_fresh(1000.0, now, 50.0) is False


@pytest.mark.parametrize(
    ("t0", "now", "window"),
    [
        (NAN, 10.0, 50.0),
        (0.0, NAN, 50.0),
        (0.0, 10.0, NAN),
        (INF, 10.0, 50.0),
        (-INF, 10.0, 50.0),
        (0.0, INF, 50.0),
        (0.0, 10.0, INF),  # an unbounded window would carry for ever
        (0.0, 10.0, 0.0),  # a window of 0 holds nothing
        (0.0, 10.0, -50.0),
        (None, 10.0, 50.0),  # no carry's time
        (0.0, None, 50.0),
        (0.0, 10.0, None),  # no window: the route does not lapse
    ],
)
def test_freshness_of_wrong_missing_or_non_finite_times_is_refused(
    t0: Any, now: Any, window: Any
) -> None:
    assert carry_fresh(t0, now, window) is False


def test_freshness_counts_from_the_write_before_the_final_keep_alive() -> None:
    """D3 (a): the carry is dated from the last write that went through, not from the final
    keep-alive the old run adds as it lets go. A keep-alive that went out 40 s after that write
    must not make a run at 55 s look young: the device was last surely written 55 s ago."""
    window = 50.0
    last_write, final_keep_alive, new_run = 0.0, 40.0, 55.0
    assert carry_fresh(last_write, new_run, window) is False
    # Dated from the keep-alive (rejected option c) it would pass: the case this pins.
    assert carry_fresh(final_keep_alive, new_run, window) is True
    # And within the window from the write, the carry stands.
    assert carry_fresh(last_write, 45.0, window) is True


# --- the new run: the acceptance -------------------------------------------------------------

ROUTE = ("opentherm_gw", "gw", None, None, "sensor.cs", None)


def _taken(**changes: Any) -> bool:
    given: dict[str, Any] = {
        "t0": 100.0,
        "now": 120.0,
        "window_s": 50.0,
        "route_then": ROUTE,
        "route_now": ROUTE,
        "lapses_now": True,
        "held": True,
        "heats": True,
    }
    given.update(changes)
    return carry_taken(**given)


def test_a_fresh_carry_on_the_same_route_that_still_lapses_is_taken() -> None:
    assert _taken() is True


@pytest.mark.parametrize(
    ("age", "taken"), [(0.0, True), (49.9, True), (50.0, False), (51.0, False)]
)
def test_the_carry_is_taken_below_the_window_only(age: float, taken: bool) -> None:
    assert _taken(now=100.0 + age) is taken


def test_a_carry_of_a_30_second_lapse_is_not_taken_at_20_seconds() -> None:
    window = carry_window_s(30.0, CONTROL_TICK_SECONDS)
    assert _taken(window_s=window, now=119.0) is True
    assert _taken(window_s=window, now=120.0) is False


@pytest.mark.parametrize("now", [99.0, -1.0])
def test_a_negative_age_is_not_taken(now: float) -> None:
    assert _taken(now=now) is False


@pytest.mark.parametrize(
    "changes",
    [
        {"t0": NAN},
        {"now": NAN},
        {"window_s": NAN},
        {"t0": INF},
        {"now": INF},
        {"window_s": INF},
        {"window_s": 0.0},
        {"window_s": -50.0},
        {"t0": None},
        {"now": None},
        {"window_s": None},
    ],
)
def test_wrong_or_missing_times_are_not_taken(changes: dict[str, Any]) -> None:
    assert _taken(**changes) is False


def test_a_carry_is_taken_back_only_on_the_same_route() -> None:
    """R3.2: each part of the route changed alone — and swapped — refuses."""
    for index in range(len(ROUTE)):
        other = list(ROUTE)
        other[index] = "changed"
        assert _taken(route_now=tuple(other)) is False
        assert _taken(route_then=tuple(other)) is False  # swapped: the same verdict
    assert _taken(route_now=("entity", *ROUTE[1:])) is False


def test_two_missing_routes_are_not_the_same_route() -> None:
    """Nothing equal to nothing proves no route: never a carry."""
    assert _taken(route_then=None, route_now=None) is False
    assert _taken(route_then=None) is False
    assert _taken(route_now=None) is False
    assert _taken(route_then=(), route_now=()) is False


def test_a_carry_is_not_taken_where_the_options_no_longer_lapse() -> None:
    assert _taken(lapses_now=False) is False
    assert _taken(lapses_now=None) is False


@pytest.mark.parametrize("held", [False, None])
def test_a_carry_is_not_taken_where_the_store_does_not_hold_the_boiler(held: Any) -> None:
    assert _taken(held=held) is False


@pytest.mark.parametrize("heats", [False, None])
def test_a_carry_is_not_taken_where_the_last_command_does_not_heat_or_is_missing(
    heats: Any,
) -> None:
    """D4: a save while control holds "off" hands back; a missing command is never read as heat."""
    assert _taken(heats=heats) is False


def test_every_condition_of_the_acceptance_is_needed_and_none_is_enough_alone() -> None:
    bad = {
        "t0": None,
        "window_s": 0.0,
        "route_now": ("other",),
        "lapses_now": False,
        "held": False,
        "heats": False,
    }
    for key, value in bad.items():
        assert _taken(**{key: value}) is False, key
    assert _taken(**bad) is False


# --- the stop: the verdict --------------------------------------------------------------------

# The plain facts of R1, one field of ``CarryFacts`` each, in the plan's order (R1.1-R1.8). The
# read-back of R1.3 is values, not a flag: ``read_back`` as reported (``None``: unavailable),
# ``last_written`` the value the last write gave, ``tolerance_k`` what "shows it" allows.
GOOD: dict[str, Any] = {
    # R1.1
    "controlling": True,
    "enabled": True,
    "next_wish_off": False,
    "hand_back_only": False,
    "earlier_route": False,
    # R1.2
    "heats": True,
    # R1.3
    "owed": False,
    "latched": False,
    "failed": False,
    "restore_pending": False,
    "fault_stop": False,
    # W32 (Q2): no probe runs and the read-back holds none of its values
    "probe_held": False,
    "last_write_failed": False,
    "last_write_age_s": 25.0,
    "window_s": 50.0,
    "read_back": 50.0,
    "last_written": 50.0,
    "tolerance_k": RELEASE_TOLERANCE_K,
    # R1.4
    "store_failing": False,
    # R1.5 (W18: no legacy modulation cap among them)
    "mixing_holding": False,
    # R1.6
    "lapses": True,
    # R1.7
    "saved_readable": True,
    "saved_blocked": False,
    "route_same": True,
    # R1.8
    "requested": True,
    "same_task": True,
    "disabled": False,
    "running": True,
    "shutdown_begun": False,
    "step_cancelled": False,
}

# Every refusal alone: (id, the facts changed, the R1 condition it belongs to, the reason named).
# The groups' numbers give the documented order of the verdict (R1.1-R1.8); inside a group the
# order is the enum's.
REFUSALS: list[tuple[str, dict[str, Any], int, Refusal]] = [
    ("not_controlling", {"controlling": False}, 1, Refusal.NOT_CONTROLLING),
    ("control_off", {"enabled": False}, 1, Refusal.CONTROL_OFF),
    ("wish_off", {"next_wish_off": True}, 1, Refusal.NEXT_WISH_OFF),
    ("hand_back_only_unit", {"hand_back_only": True}, 1, Refusal.HAND_BACK_ONLY),
    ("earlier_route_owing", {"earlier_route": True}, 1, Refusal.EARLIER_ROUTE),
    ("last_command_off", {"heats": False}, 2, Refusal.NOT_HEATING),
    ("last_command_unknown", {"heats": None}, 2, Refusal.NOT_HEATING),
    ("owed", {"owed": True}, 3, Refusal.OWED),
    ("latched", {"latched": True}, 3, Refusal.LATCHED),
    ("internal_error", {"failed": True}, 3, Refusal.FAILED),
    ("restore_pending", {"restore_pending": True}, 3, Refusal.RESTORE_PENDING),
    ("boiler_fault_stop", {"fault_stop": True}, 3, Refusal.FAULT_STOP),
    # W32: the boiler may hold a probe's warmer value, not the request a carry would repeat
    ("probe_may_be_held", {"probe_held": True}, 3, Refusal.PROBE_HELD),
    ("last_write_failed", {"last_write_failed": True}, 3, Refusal.LAST_WRITE_FAILED),
    ("age_negative", {"last_write_age_s": -1.0}, 3, Refusal.LAST_WRITE_AGE),
    ("age_nan", {"last_write_age_s": NAN}, 3, Refusal.LAST_WRITE_AGE),
    ("age_infinite", {"last_write_age_s": INF}, 3, Refusal.LAST_WRITE_AGE),
    ("age_unknown", {"last_write_age_s": None}, 3, Refusal.LAST_WRITE_AGE),
    ("age_at_window", {"last_write_age_s": 50.0}, 3, Refusal.LAST_WRITE_OLD),
    ("age_above_window", {"last_write_age_s": 50.001}, 3, Refusal.LAST_WRITE_OLD),
    ("age_far_above_window", {"last_write_age_s": 3600.0}, 3, Refusal.LAST_WRITE_OLD),
    ("read_back_unavailable", {"read_back": None}, 3, Refusal.READ_BACK_UNAVAILABLE),
    ("read_back_nan", {"read_back": NAN}, 3, Refusal.READ_BACK_UNAVAILABLE),
    ("read_back_infinite", {"read_back": INF}, 3, Refusal.READ_BACK_UNAVAILABLE),
    ("last_written_unknown", {"last_written": None}, 3, Refusal.READ_BACK_UNAVAILABLE),
    ("last_written_nan", {"last_written": NAN}, 3, Refusal.READ_BACK_UNAVAILABLE),
    ("read_back_other_value", {"read_back": 60.0}, 3, Refusal.READ_BACK_DIFFERS),
    ("read_back_zero", {"read_back": 0.0}, 3, Refusal.READ_BACK_DIFFERS),  # a reset gateway
    (
        "read_back_just_above_tolerance",
        {"read_back": 50.0 + RELEASE_TOLERANCE_K + 0.001},
        3,
        Refusal.READ_BACK_DIFFERS,
    ),
    (
        "read_back_just_below_tolerance",
        {"read_back": 50.0 - RELEASE_TOLERANCE_K - 0.001},
        3,
        Refusal.READ_BACK_DIFFERS,
    ),
    ("tolerance_negative", {"tolerance_k": -0.5}, 3, Refusal.READ_BACK_DIFFERS),
    ("tolerance_nan", {"tolerance_k": NAN}, 3, Refusal.READ_BACK_DIFFERS),
    ("tolerance_unknown", {"tolerance_k": None}, 3, Refusal.READ_BACK_DIFFERS),
    ("window_unknown", {"window_s": None}, 3, Refusal.NO_WINDOW),
    ("window_nan", {"window_s": NAN}, 3, Refusal.NO_WINDOW),
    ("window_zero", {"window_s": 0.0}, 3, Refusal.NO_WINDOW),
    ("window_negative", {"window_s": -10.0}, 3, Refusal.NO_WINDOW),
    ("window_infinite", {"window_s": INF}, 3, Refusal.NO_WINDOW),
    ("store_failing", {"store_failing": True}, 4, Refusal.STORE_FAILING),
    ("mixing_holding", {"mixing_holding": True}, 5, Refusal.MIXING_HOLDING),
    ("not_lapsing", {"lapses": False}, 6, Refusal.NOT_LAPSING),
    ("options_unreadable", {"saved_readable": False}, 7, Refusal.SAVED_UNREADABLE),
    ("options_blocked", {"saved_blocked": True}, 7, Refusal.SAVED_BLOCKED),
    ("route_changed", {"route_same": False}, 7, Refusal.ROUTE_CHANGED),
    ("no_request", {"requested": False}, 8, Refusal.NO_REQUEST),
    ("another_task", {"same_task": False}, 8, Refusal.ANOTHER_TASK),
    ("entry_disabled", {"disabled": True}, 8, Refusal.DISABLED),
    ("home_assistant_not_running", {"running": False}, 8, Refusal.NOT_RUNNING),
    ("shutdown_job_begun", {"shutdown_begun": True}, 8, Refusal.SHUTDOWN_BEGUN),
    ("step_cancelled", {"step_cancelled": True}, 8, Refusal.STEP_CANCELLED),
]


def _facts(**changes: Any) -> Any:
    unknown = set(changes) - set(GOOD)
    assert not unknown, unknown
    return CarryFacts(**{**GOOD, **changes})


def _all_bad() -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for _, changes, _, _ in REFUSALS:
        for key, value in changes.items():
            merged.setdefault(key, value)
    return merged


def _order(reason: Refusal) -> int:
    return list(Refusal).index(reason)


def test_the_plan_names_each_condition_once() -> None:
    """The table itself: every field of ``CarryFacts`` is given in the good case and judged by at
    least one refusal, ids are unique, and no field is judged without being a field."""
    fields = {field.name for field in dataclasses.fields(CarryFacts)}
    assert set(GOOD) == fields
    assert len({name for name, _, _, _ in REFUSALS}) == len(REFUSALS)
    judged = {key for _, changes, _, _ in REFUSALS for key in changes}
    assert judged == fields


def test_every_reason_of_the_enum_is_named_by_a_refusal() -> None:
    """Every ``Refusal`` member is reached by some facts: none is dead, none is missing here."""
    assert {reason for _, _, _, reason in REFUSALS} == set(Refusal)


def test_the_groups_follow_the_enums_order() -> None:
    """The documented order is R1.1 to R1.8: the reasons' groups never go back in the enum."""
    groups = [(group, _order(reason)) for _, _, group, reason in REFUSALS]
    for (g1, o1), (g2, o2) in itertools.pairwise(sorted(set(groups), key=lambda p: p[1])):
        assert g1 <= g2, (g1, g2)
        assert o1 < o2


def test_every_condition_holding_carries() -> None:
    assert carry_refusal(_facts()) is None


@pytest.mark.parametrize(
    ("name", "changes", "group", "expected"), REFUSALS, ids=[r[0] for r in REFUSALS]
)
def test_each_condition_alone_refuses_the_carry(
    name: str, changes: dict[str, Any], group: int, expected: Refusal
) -> None:
    """R1.1-R1.8: any one missing, the stop hands back exactly as today — with a named reason."""
    reason = carry_refusal(_facts(**changes))
    assert isinstance(reason, str), name
    assert reason.strip() != ""
    assert reason is expected, name


def test_the_age_just_below_the_window_still_carries() -> None:
    """The boundary of R1.3 on its good side, with the window's own value."""
    assert carry_refusal(_facts(last_write_age_s=49.999)) is None
    assert carry_refusal(_facts(last_write_age_s=0.0)) is None
    assert carry_refusal(_facts(last_write_age_s=0)) is None


def test_the_age_is_judged_against_the_routes_own_window() -> None:
    """A 30 s lapse has a 20 s window: an age fine on a 60 s route refuses there."""
    assert carry_refusal(_facts(last_write_age_s=25.0, window_s=50.0)) is None
    assert carry_refusal(_facts(last_write_age_s=25.0, window_s=20.0)) is not None
    assert carry_refusal(_facts(last_write_age_s=19.9, window_s=20.0)) is None
    assert carry_refusal(_facts(last_write_age_s=20.0, window_s=20.0)) is not None


def test_each_numbered_condition_has_a_reason_of_its_own() -> None:
    """The reasons name which condition refused: one example of each of R1.1-R1.8 differ."""
    reasons = {}
    for _, changes, group, _ in REFUSALS:
        reasons.setdefault(group, carry_refusal(_facts(**changes)))
    assert sorted(reasons) == list(range(1, 9))
    assert len(set(reasons.values())) == 8


def test_the_same_reason_for_the_same_condition_every_time() -> None:
    for _, changes, _, _ in REFUSALS:
        assert carry_refusal(_facts(**changes)) == carry_refusal(_facts(**changes))


def test_several_refusals_at_once_name_the_first_by_the_documented_order() -> None:
    """Never none, and the first of R1's order wins: a pair from two numbered conditions gives
    the earlier one's reason."""
    singles = [(g, c) for _, c, g, _ in REFUSALS]
    checked = 0
    for (g1, c1), (g2, c2) in itertools.combinations(singles, 2):
        if g1 == g2:
            continue
        reason = carry_refusal(_facts(**{**c2, **c1}))
        assert reason is not None
        assert reason == carry_refusal(_facts(**c1)), (c1, c2)
        assert reason == carry_refusal(_facts(**{**c1, **c2})), (c1, c2)  # whatever the order given
        checked += 1
    assert checked > 100


def test_two_refusals_at_once_name_the_one_first_in_the_enums_order() -> None:
    """Inside a group too: of two refusals on different facts the verdict is the member that
    comes first in ``Refusal``, whichever way the facts are given."""
    checked = 0
    for (_, c1, _, r1), (_, c2, _, r2) in itertools.combinations(REFUSALS, 2):
        if set(c1) & set(c2):
            continue  # two values of one fact cannot hold together
        want = min(r1, r2, key=_order)
        assert carry_refusal(_facts(**c1, **c2)) is want, (c1, c2)
        assert carry_refusal(_facts(**c2, **c1)) is want, (c1, c2)
        checked += 1
    assert checked > 500


def test_everything_wrong_at_once_is_still_a_refusal_with_the_first_reason() -> None:
    reason = carry_refusal(_facts(**_all_bad()))
    assert reason is not None
    assert reason is Refusal.NOT_CONTROLLING
    assert reason == carry_refusal(_facts(controlling=False))
    assert _order(reason) == 0


@pytest.mark.parametrize("age", [-1e-9, -60.0, NAN, INF, -INF, None])
def test_an_age_that_is_not_a_finite_non_negative_number_refuses(age: Any) -> None:
    assert carry_refusal(_facts(last_write_age_s=age)) is not None


def test_a_failed_last_write_refuses_even_when_its_age_is_young() -> None:
    """R1.3: a failed attempt after the last good write — the device may not hold the value."""
    assert carry_refusal(_facts(last_write_failed=True, last_write_age_s=0.0)) is not None


def test_a_read_back_that_shows_another_value_refuses_even_when_everything_else_holds() -> None:
    """A device that lapsed already (A4) is never carried: today's hand-back runs."""
    assert carry_refusal(_facts(read_back=60.0)) is Refusal.READ_BACK_DIFFERS
    assert carry_refusal(_facts(read_back=None)) is Refusal.READ_BACK_UNAVAILABLE
    assert carry_refusal(_facts(last_written=None)) is Refusal.READ_BACK_UNAVAILABLE


def test_the_read_back_shows_the_value_within_the_tolerance_only() -> None:
    """The boundary pinned on both sides: exactly at the tolerance still shows it, just beyond
    does not — above and below the value written, with the real tolerance and a smaller one."""
    tolerance = RELEASE_TOLERANCE_K
    assert tolerance > 0
    for written in (50.0, 35.5, 80.0):
        for shown, carries in (
            (written, True),
            (written + tolerance, True),
            (written - tolerance, True),
            (written + tolerance + 0.01, False),
            (written - tolerance - 0.01, False),
            (written + 2 * tolerance, False),
        ):
            facts = _facts(read_back=shown, last_written=written, tolerance_k=tolerance)
            assert (carry_refusal(facts) is None) is carries, (written, shown)
    # a smaller tolerance (a binary-exact one) moves the boundary with it
    assert carry_refusal(_facts(read_back=50.25, tolerance_k=0.25)) is None
    assert carry_refusal(_facts(read_back=49.75, tolerance_k=0.25)) is None
    assert carry_refusal(_facts(read_back=50.26, tolerance_k=0.25)) is Refusal.READ_BACK_DIFFERS
    assert carry_refusal(_facts(read_back=49.74, tolerance_k=0.25)) is Refusal.READ_BACK_DIFFERS
    # no tolerance: only the very value shows it
    assert carry_refusal(_facts(read_back=50.0, tolerance_k=0.0)) is None
    assert carry_refusal(_facts(read_back=50.01, tolerance_k=0.0)) is Refusal.READ_BACK_DIFFERS


def test_a_read_back_that_shows_what_it_was_given_is_not_a_witness_without_a_value() -> None:
    """Unavailable is told from "another value": the first is a hand-back owed, the second a
    lapse already — but both refuse, whatever the age."""
    for age in (0.0, 25.0, 49.0):
        assert carry_refusal(_facts(last_write_age_s=age, read_back=None)) is not None
        assert carry_refusal(_facts(last_write_age_s=age, read_back=NAN)) is not None
        assert carry_refusal(_facts(last_write_age_s=age, read_back=0.0)) is not None


def test_the_verdict_never_raises_on_facts_of_the_wrong_type() -> None:
    """Hand-edited or half-built facts: a refusal or a clean carry verdict, no crash — and
    never a carry on an age that is not a number."""
    for bad in ("25", "", b"x", [], {}, object()):
        try:
            reason = carry_refusal(_facts(last_write_age_s=bad))
        except Exception as error:
            pytest.fail(f"raised on age {bad!r}: {error!r}")
        assert reason is not None, bad


@pytest.mark.parametrize("key", ["read_back", "last_written", "tolerance_k", "window_s"])
def test_the_verdict_never_raises_nor_carries_on_a_wrong_type_number(key: str) -> None:
    """A text, a flag-like or a container where a number belongs: refused, no crash."""
    for bad in ("25", "", b"x", [], {}, object()):
        try:
            reason = carry_refusal(_facts(**{key: bad}))
        except Exception as error:
            pytest.fail(f"raised on {key} {bad!r}: {error!r}")
        assert reason is not None, (key, bad)


def test_the_module_names_what_the_plan_names() -> None:
    for name in (
        "carry_window_s",
        "carry_refusal",
        "carry_taken",
        "carry_fresh",
        "CARRY_LAPSE_MAX_S",
    ):
        assert hasattr(reload_carry, name), name
    assert math.isfinite(reload_carry.CARRY_LAPSE_MAX_S)


def test_no_legacy_modulation_cap_condition_is_left() -> None:
    """W18: the release code went, and R1.5's refusal for "a legacy cap in force" with it: no
    reason and no fact of that name — a stored flag alone never refuses a carry."""
    assert not hasattr(Refusal, "CAP_IN_FORCE")
    assert "cap_in_force" not in {field.name for field in dataclasses.fields(CarryFacts)}
    assert all("cap" not in reason.value for reason in Refusal)
