"""I23.5.6 (a): the pure rules of a settings save that carries control — ``core/reload_carry.py``.

Written from ``docs/en/development/plans/plan-0.2.5-i23-5.md`` (R1, R3, decisions D2-D4), not from
the code. Where the plan leaves a name open, the one used here is named at its place and in
``FIELD``: ``CarryFacts``, the plain facts ``carry_refusal`` judges, with one field per condition
of R1 — a different field name is changed in ``FIELD`` only.

A carry is control's level: ``carry_refusal`` returning ``None`` is "the stop makes no hand-back",
anything else is the hand-back as today. Every wrong, missing or mixed-up input must come out as a
refusal, never as a carry and never as a crash.
"""

from __future__ import annotations

import itertools
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.const import CONTROL_TICK_SECONDS
from custom_components.vtherm_smart_boiler.core import reload_carry
from custom_components.vtherm_smart_boiler.core.reload_carry import (
    CARRY_LAPSE_MAX_S,
    CarryFacts,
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

# The plain facts of R1, one field each, in the plan's order. The first column is the plan's
# wording; ``FIELD`` maps it to ``CarryFacts``'s field.
FIELD: dict[str, str] = {
    name: name
    for name in (
        # R1.1
        "controlling",
        "control_on",
        "wish_off",
        "hand_back_only",
        "owed_earlier_route",
        # R1.2
        "heats",
        # R1.3
        "owed",
        "latched",
        "failed",
        "restore_pending",
        "fault_stop",
        "last_write_failed",
        "last_write_age_s",
        "window_s",
        "read_back_reported",
        "read_back_matches",
        # R1.4
        "store_failing",
        # R1.5
        "cap_in_force",
        "mixing_holds",
        # R1.6
        "lapses_by_itself",
        # R1.7
        "options_readable",
        "options_blocked",
        "route_same",
        # R1.8
        "request_exists",
        "same_task",
        "entry_disabled",
        "hass_running",
        "shutdown_begun",
        "step_cancelled",
    )
}

GOOD: dict[str, Any] = {
    "controlling": True,
    "control_on": True,
    "wish_off": False,
    "hand_back_only": False,
    "owed_earlier_route": False,
    "heats": True,
    "owed": False,
    "latched": False,
    "failed": False,
    "restore_pending": False,
    "fault_stop": False,
    "last_write_failed": False,
    "last_write_age_s": 25.0,
    "window_s": 50.0,
    "read_back_reported": True,
    "read_back_matches": True,
    "store_failing": False,
    "cap_in_force": False,
    "mixing_holds": False,
    "lapses_by_itself": True,
    "options_readable": True,
    "options_blocked": False,
    "route_same": True,
    "request_exists": True,
    "same_task": True,
    "entry_disabled": False,
    "hass_running": True,
    "shutdown_begun": False,
    "step_cancelled": False,
}

# Every refusal alone: (id, the facts changed, the R1 condition it belongs to). The order is the
# plan's R1.1-R1.8; the groups' numbers give the documented order of the verdict.
REFUSALS: list[tuple[str, dict[str, Any], int]] = [
    ("not_controlling", {"controlling": False}, 1),
    ("control_off", {"control_on": False}, 1),
    ("wish_off", {"wish_off": True}, 1),
    ("hand_back_only_unit", {"hand_back_only": True}, 1),
    ("earlier_route_owing", {"owed_earlier_route": True}, 1),
    ("last_command_off", {"heats": False}, 2),
    ("last_command_unknown", {"heats": None}, 2),
    ("owed", {"owed": True}, 3),
    ("latched", {"latched": True}, 3),
    ("internal_error", {"failed": True}, 3),
    ("restore_pending", {"restore_pending": True}, 3),
    ("boiler_fault_stop", {"fault_stop": True}, 3),
    ("last_write_failed", {"last_write_failed": True}, 3),
    ("age_negative", {"last_write_age_s": -1.0}, 3),
    ("age_nan", {"last_write_age_s": NAN}, 3),
    ("age_infinite", {"last_write_age_s": INF}, 3),
    ("age_unknown", {"last_write_age_s": None}, 3),
    ("age_at_window", {"last_write_age_s": 50.0}, 3),
    ("age_above_window", {"last_write_age_s": 50.001}, 3),
    ("age_far_above_window", {"last_write_age_s": 3600.0}, 3),
    ("read_back_unavailable", {"read_back_reported": False}, 3),
    ("read_back_other_value", {"read_back_matches": False}, 3),
    ("window_unknown", {"window_s": None}, 3),
    ("window_nan", {"window_s": NAN}, 3),
    ("window_zero", {"window_s": 0.0}, 3),
    ("window_negative", {"window_s": -10.0}, 3),
    ("window_infinite", {"window_s": INF}, 3),
    ("store_failing", {"store_failing": True}, 4),
    ("cap_in_force", {"cap_in_force": True}, 5),
    ("mixing_holds", {"mixing_holds": True}, 5),
    ("not_lapsing", {"lapses_by_itself": False}, 6),
    ("options_unreadable", {"options_readable": False}, 7),
    ("options_blocked", {"options_blocked": True}, 7),
    ("route_changed", {"route_same": False}, 7),
    ("no_request", {"request_exists": False}, 8),
    ("another_task", {"same_task": False}, 8),
    ("entry_disabled", {"entry_disabled": True}, 8),
    ("home_assistant_not_running", {"hass_running": False}, 8),
    ("shutdown_job_begun", {"shutdown_begun": True}, 8),
    ("step_cancelled", {"step_cancelled": True}, 8),
]


def _facts(**changes: Any) -> Any:
    unknown = set(changes) - set(GOOD)
    assert not unknown, unknown
    return CarryFacts(**{FIELD[key]: value for key, value in {**GOOD, **changes}.items()})


def _all_bad() -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for _, changes, _ in REFUSALS:
        for key, value in changes.items():
            merged.setdefault(key, value)
    return merged


def test_the_plan_names_each_condition_once() -> None:
    """The table itself: every fact is judged by at least one refusal, ids are unique."""
    assert len({name for name, _, _ in REFUSALS}) == len(REFUSALS)
    judged = {key for _, changes, _ in REFUSALS for key in changes}
    assert judged == set(GOOD)


def test_every_condition_holding_carries() -> None:
    assert carry_refusal(_facts()) is None


@pytest.mark.parametrize(("name", "changes", "group"), REFUSALS, ids=[r[0] for r in REFUSALS])
def test_each_condition_alone_refuses_the_carry(
    name: str, changes: dict[str, Any], group: int
) -> None:
    """R1.1-R1.8: any one missing, the stop hands back exactly as today — with a named reason."""
    reason = carry_refusal(_facts(**changes))
    assert isinstance(reason, str), name
    assert reason.strip() != ""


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
    for _, changes, group in REFUSALS:
        reasons.setdefault(group, carry_refusal(_facts(**changes)))
    assert sorted(reasons) == list(range(1, 9))
    assert len(set(reasons.values())) == 8


def test_the_same_reason_for_the_same_condition_every_time() -> None:
    for _, changes, _ in REFUSALS:
        assert carry_refusal(_facts(**changes)) == carry_refusal(_facts(**changes))


def test_several_refusals_at_once_name_the_first_by_the_documented_order() -> None:
    """Never none, and the first of R1's order wins: a pair from two numbered conditions gives
    the earlier one's reason."""
    singles = [(g, c) for _, c, g in REFUSALS]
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


def test_everything_wrong_at_once_is_still_a_refusal_with_the_first_reason() -> None:
    reason = carry_refusal(_facts(**_all_bad()))
    assert reason is not None
    assert reason == carry_refusal(_facts(controlling=False))


@pytest.mark.parametrize("age", [-1e-9, -60.0, NAN, INF, -INF, None])
def test_an_age_that_is_not_a_finite_non_negative_number_refuses(age: Any) -> None:
    assert carry_refusal(_facts(last_write_age_s=age)) is not None


def test_a_failed_last_write_refuses_even_when_its_age_is_young() -> None:
    """R1.3: a failed attempt after the last good write — the device may not hold the value."""
    assert carry_refusal(_facts(last_write_failed=True, last_write_age_s=0.0)) is not None


def test_a_read_back_that_shows_another_value_refuses_even_when_everything_else_holds() -> None:
    """A device that lapsed already (A4) is never carried: today's hand-back runs."""
    assert carry_refusal(_facts(read_back_matches=False)) is not None
    assert carry_refusal(_facts(read_back_reported=False, read_back_matches=True)) is not None


def test_the_verdict_never_raises_on_facts_of_the_wrong_type() -> None:
    """Hand-edited or half-built facts: a refusal or a clean carry verdict, no crash — and
    never a carry on an age that is not a number."""
    for bad in ("25", "", b"x", [], {}, object()):
        try:
            reason = carry_refusal(_facts(last_write_age_s=bad))
        except Exception as error:
            pytest.fail(f"raised on age {bad!r}: {error!r}")
        assert reason is not None, bad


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
