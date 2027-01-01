"""W61.13, the second look (``research/2026-12-31-plan-w61/fixes-5-second-look.md``, point 3): a
hold of the plugin's right after VT's "off" is no return of the call.

A hold — or a relay's opening, or the cut-off's — counts as "the rooms called again" only where
the plugin neither heated nor kept wanted heat back for a while between VT's "off" and the hold:
control's recorded state was ``idle`` with no wanted hold for at least ``QUIET_LEAST_S`` (30 s). A
hold that begins as the burn ends goes on with a call that never ended: the helper alone tells, as
in a house without the limit. Where control's state is not recorded, the helper alone tells.

Written from the plan and the fixes' list, not from the code.
"""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.controller import ControlMode
from custom_components.vtherm_smart_boiler.core.history import CONTROL_IDLE, QUIET_LEAST_S, History
from custom_components.vtherm_smart_boiler.core.off_hold import HoldSource, evidence, target
from custom_components.vtherm_smart_boiler.core.series import Series

from .test_analyses_held_days import (
    NOW,
    OFF_DELAY,
    control_around,
    held_around,
    helper_history,
    offs,
    quiet_before,
)


def test_the_quiet_is_thirty_seconds_and_the_idle_state_is_controls() -> None:
    assert QUIET_LEAST_S == 30.0
    assert CONTROL_IDLE == ControlMode.IDLE.value


# --- the outcome the fix is about --------------------------------------------------------------


def test_a_hold_as_the_burn_ends_is_no_return_the_length_is_the_house_without_the_limits() -> None:
    """Helper off at t, heating on to t + 125 s, then held — thirty times. Without the limit the
    helper would stay off too (the rooms did not call again): 30 samples, no return. With it the
    same: the hold is the call that never ended, not a return."""
    plain_called, moments = offs([math.inf] * 30, start=NOW - 5 * 86400.0)
    plain = helper_history(plain_called)
    limited_called, _ = offs([3000.0] * 30, start=NOW - 5 * 86400.0)
    limited = helper_history(limited_called)
    held_around(limited, moments, 125.0, 3000.0)
    control_around(limited, moments, 125.0, 3000.0)  # heating to 125 s, then idle, held
    without = evidence(plain, OFF_DELAY, NOW)
    with_limit = evidence(limited, OFF_DELAY, NOW)
    assert (without.samples, without.returns) == (30, 0)
    assert with_limit == without
    assert target(with_limit) == target(without)
    assert target(with_limit)[1] is not HoldSource.LEARNED  # no return: nothing to learn from


def test_a_burn_ending_and_the_rooms_calling_again_after_a_quiet_is_a_return_of_180_s() -> None:
    """Heat ends at t + 120, nobody asks, held and wanted from t + 180: a return of 180 s."""
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 180.0, 400.0)
    control_around(history, moments, 120.0, 3000.0)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, 1)
    assert found.percentile_s == pytest.approx(180.0)


def test_with_no_holds_at_all_the_evidence_is_the_same_to_the_last_number() -> None:
    """The limit never on: control's state may be recorded, the evidence is what it was without
    it — whatever control's state says."""
    called, moments = offs([150.0, 40.0, 3000.0, 150.0, math.inf])
    bare = evidence(helper_history(called), OFF_DELAY, NOW)
    assert bare.samples == 5
    for state in ("idle", "heating", "fault", None):
        history = helper_history(called)
        control_around(history, moments, 0.0, 3000.0, state=state, other=state)
        assert evidence(history, OFF_DELAY, NOW) == bare
        history.held = Series([(0.0, "none")])  # told, but never held
        assert evidence(history, OFF_DELAY, NOW) == bare


# --- the edge of the quiet --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("quiet", "returns"), [(0.0, 0), (29.0, 0), (29.999, 0), (30.0, 1), (31.0, 1), (90.0, 1)]
)
def test_a_quiet_of_thirty_seconds_or_more_before_the_hold_makes_it_a_return(
    quiet: float, returns: int
) -> None:
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 100.0, 300.0)
    if quiet:
        control_around(history, moments, 100.0 - quiet, 3000.0)
    else:
        control_around(history, moments, 100.0, 3000.0)  # idle only from the hold on
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, returns)
    if returns:
        assert found.percentile_s == pytest.approx(100.0)


def test_the_quiet_counts_from_the_off_not_from_before_it() -> None:
    """The window of the return begins at VT's "off": idle before it is no quiet in it. A hold 20 s
    after the "off" is none though control was idle for an hour before."""
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 20.0, 300.0)
    control_around(history, moments, -3600.0, 3000.0)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, 0)


def test_a_quiet_broken_by_heating_counts_only_its_last_stretch() -> None:
    """Idle 50 s, heating 10 s, idle 25 s, then held: the quiet before the hold is 25 s, none."""
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 85.0, 300.0)
    samples: list[tuple[float, Any]] = [(0.0, "heating")]
    for moment in moments:
        samples += [
            (moment, "idle"),
            (moment + 50.0, "heating"),
            (moment + 60.0, "idle"),
            (moment + 3000.0, "heating"),
        ]
    history.control_state = Series(samples)
    assert evidence(history, OFF_DELAY, NOW).returns == 0
    # the same with the hold 5 s later: a last stretch of 30 s is a quiet
    held_around(history, moments, 90.0, 300.0)
    assert evidence(history, OFF_DELAY, NOW).returns == 1


def test_a_quiet_kept_by_an_idle_hold_of_nothing_wanted_is_still_a_quiet() -> None:
    """The plugin's hold of nothing wanted (idle) is no wanted heat kept back."""
    called, moments = offs([math.inf])
    history = helper_history(called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments:
        samples += [(moment + 10.0, "idle"), (moment + 70.0, "held"), (moment + 300.0, "none")]
    history.held = Series(samples)
    control_around(history, moments, 0.0, 3000.0)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, 1)
    assert found.percentile_s == pytest.approx(70.0)


# --- control's state missing or anything else ---------------------------------------------------


@pytest.mark.parametrize(
    ("state", "returns"),
    [
        ("idle", 1),
        ("heating", 0),
        ("fault", 0),
        ("boiler_fault", 0),
        ("handed_back", 0),
        ("waiting_data", 0),
        ("disabled", 0),
        ("not_allowed", 0),
        ("fallback", 0),
        ("IDLE", 0),
        ("", 0),
        ("bogus", 0),
        (None, 0),
        (True, 0),
        (3.0, 0),
        (math.nan, 0),
    ],
    ids=repr,
)
def test_only_control_recorded_idle_makes_a_quiet(state: Any, returns: int) -> None:
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 100.0, 300.0)
    control_around(history, moments, 0.0, 3000.0, state=state)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, returns)


def test_control_state_not_recorded_the_helper_alone_tells() -> None:
    """The series empty: a hold after the "off" is no return, the helper's own return is. Only
    a return of the helper is left — as in a history from before the state was recorded."""
    called, moments = offs([math.inf, 150.0])
    history = helper_history(called)
    held_around(history, moments, 100.0, 300.0)
    assert len(history.control_state.times_between(0.0, NOW + 1)) == 0
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (2, 1)
    assert found.percentile_s == pytest.approx(30.0)  # the helper's 150 s less VT's 120 s


def test_control_state_unknown_for_a_while_breaks_the_quiet() -> None:
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 100.0, 300.0)
    samples: list[tuple[float, Any]] = [(0.0, "idle")]
    for moment in moments:
        samples += [(moment + 60.0, None), (moment + 80.0, "idle")]  # a gap of 20 s before 100
    history.control_state = Series(samples)
    assert evidence(history, OFF_DELAY, NOW).returns == 0  # idle again for only 20 s


# --- a hold that is always there ----------------------------------------------------------------


def test_a_lock_that_is_always_wanted_is_no_return() -> None:
    """A hold begun as the burn ended and kept for an hour (a lock that always asks): no return
    at all, and the off still a sample where it began after VT's "off"."""
    called, moments = offs([3000.0] * 3)
    history = helper_history(called)
    held_around(history, moments, 5.0, 3000.0)
    control_around(history, moments, 5.0, 3000.0)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (3, 0)


def test_a_tank_that_asks_again_every_few_seconds_is_no_return() -> None:
    """A tank without the tick that always asks: the hold ends and begins again within seconds —
    a quiet of 20 s between the holds, never 30."""
    called, moments = offs([3000.0] * 3)
    history = helper_history(called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments:
        for began in (5.0, 60.0, 115.0, 170.0):
            samples += [(moment + began, "held"), (moment + began + 35.0, "none")]
    history.held = Series(samples)
    control_around(history, moments, 5.0, 3000.0)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (3, 0)


def test_a_second_hold_in_the_window_after_a_quiet_is_the_return() -> None:
    """The first hold (5 s after the "off") is none; a second one 80 s after it, after a quiet of
    60 s, is the rooms calling again."""
    called, moments = offs([math.inf])
    history = helper_history(called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments:
        samples += [
            (moment + 5.0, "held"),
            (moment + 20.0, "none"),
            (moment + 80.0, "held"),
            (moment + 200.0, "none"),
        ]
    history.held = Series(samples)
    control_around(history, moments, 5.0, 3000.0)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, 1)
    assert found.percentile_s == pytest.approx(80.0)


def test_a_relays_opening_and_the_cutoff_after_a_quiet_are_returns_too_and_not_without_one() -> (
    None
):
    called, moments = offs([math.inf])
    for kind in ("opening", "held"):
        quiet = helper_history(called)
        held_around(quiet, moments, 90.0, 300.0, kind)
        control_around(quiet, moments, 0.0, 3000.0)
        assert evidence(quiet, OFF_DELAY, NOW).returns == 1, kind
        hurried = helper_history(called)
        held_around(hurried, moments, 10.0, 300.0, kind)
        control_around(hurried, moments, 0.0, 3000.0)
        assert evidence(hurried, OFF_DELAY, NOW).returns == 0, kind
    cutoff = helper_history(called)
    cutoff.held = Series([(0.0, "none"), (moments[0] + 10.0, "held"), (moments[0] + 300.0, "none")])
    cutoff.outdoor_cutoff = Series(
        [(0.0, False), (moments[0] + 10.0, True), (moments[0] + 300.0, False)]
    )
    control_around(cutoff, moments, 0.0, 3000.0)
    assert evidence(cutoff, OFF_DELAY, NOW).returns == 0  # the cut-off as the burn ends: none


# --- the history's own answer -------------------------------------------------------------------


def a_told_hold(start: float = 100.0) -> History:
    history = History()
    history.held = Series([(0.0, "none"), (start, "held"), (start + 100.0, "none")])
    history.control_state = Series([(0.0, "idle")])
    return history


def test_the_history_gives_the_moment_the_call_was_kept_back_again_after_a_quiet() -> None:
    history = a_told_hold()
    assert history.wanted_held_again(0.0, 300.0) == pytest.approx(100.0)
    assert history.wanted_held_again(60.0, 300.0) == pytest.approx(100.0)  # 40 s of quiet
    assert history.wanted_held_again(71.0, 300.0) is None  # 29 s
    assert history.wanted_held_again(70.0, 300.0) == pytest.approx(100.0)  # exactly 30 s
    assert history.wanted_held_again(0.0, 100.0) is None  # the hold is outside the window


def test_the_history_gives_none_where_no_hold_is_told_or_control_is_not_known() -> None:
    history = History()
    history.control_state = Series([(0.0, "idle")])
    assert history.wanted_held_again(0.0, 300.0) is None  # no series of holds
    history = a_told_hold()
    history.control_state = Series()
    assert history.wanted_held_again(0.0, 300.0) is None
    history.control_state = Series([(0.0, None)])
    assert history.wanted_held_again(0.0, 300.0) is None
    assert a_told_hold().wanted_held_again(300.0, 0.0) is None  # reversed window
    assert a_told_hold().wanted_held_again(math.nan, 300.0) is None


def test_the_old_name_is_gone() -> None:
    assert not hasattr(History, "wanted_held_from")


def test_the_quiet_helper_of_these_tests_builds_a_quiet_before_each_hold() -> None:
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 100.0, 300.0)
    quiet_before(history, moments, 100.0, quiet=60.0)
    assert evidence(history, OFF_DELAY, NOW).returns == 1
