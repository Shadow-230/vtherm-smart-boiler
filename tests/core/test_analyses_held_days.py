"""W61.9 (``plan-w61-enough-flow.md``, "What tells something wrong today, and its cure"; R25): the
hold's time in the learned length of VT's "off" hold (I26), in the long burn without warming, and
in the days the building's fit and the heating threshold rest on.

Written from the plan and the contract, not from the code. ``History.held`` says, for each moment,
``none``, ``idle``, ``held`` (heat wanted), ``opening`` or ``shown``. Every test with the series
empty — or telling nothing — expects exactly today's result.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.building import (
    DayPoint,
    change_point,
    early_building,
    fit_daily_load,
    heating_days,
)
from custom_components.vtherm_smart_boiler.core.daily import (
    DaySummary,
    fit_building,
    fit_points,
    impossible,
    keep_known_control,
)
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.long_run import (
    GAP_S,
    LongRun,
    LongRunClass,
    RoomLook,
    follow_long_run,
)
from custom_components.vtherm_smart_boiler.core.off_hold import (
    Evidence,
    HoldSource,
    evidence,
    target,
)
from custom_components.vtherm_smart_boiler.core.parameters import (
    DEFAULT_CONFIDENCE,
    Estimate,
    Source,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from tests.core.test_building import DEFAULT_15, ENTERED_15, _days
from tests.core.test_daily import _FIT_PARAMETERS, _season, _summaries

H = 3600.0
MIN = 60.0
DAY = 86400.0

SILENT = [
    pytest.param(Series(), id="empty"),
    pytest.param(Series([(0.0, "none")]), id="never_held"),
    pytest.param(Series([(0.0, None)]), id="unknown"),
    pytest.param(Series([(0.0, "bogus")]), id="foreign"),
    pytest.param(Series([(0.0, True)]), id="flag"),
    pytest.param(Series([(0.0, 3.0)]), id="number"),
    pytest.param(Series([(0.0, math.nan)]), id="nan"),
    pytest.param(Series([(10_000 * DAY, "held")]), id="future"),
]


# === I26: the length of VT's "off" hold learned from the helper's offs ======================

NOW = 10 * DAY
OFF_DELAY = 120.0  # VT's activation delay, as the form gave it


def helper_history(called: list[tuple[float, Any]]) -> History:
    """VT's helper as given, the flame burning throughout, hot water known not to run."""
    return History(
        signals={
            Signal.FLAME: Series([(0.0, True)]),
            Signal.DHW_ACTIVE: Series([(0.0, False)]),
        },
        vt_called=Series(called),
    )


def offs(
    gaps: list[float], start: float = NOW - DAY, every: float = H
) -> tuple[list[tuple[float, Any]], list[float]]:
    """VT's helper on, then off 10 min later and on again ``gap`` after (``math.inf``: not for the
    hour), for each gap, an hour apart. Also: the moment of each "off"."""
    points: list[tuple[float, Any]] = []
    moments: list[float] = []
    t = start
    for gap in gaps:
        points += [(t, True), (t + 600.0, False)]
        moments.append(t + 600.0)
        if math.isfinite(gap):
            points.append((t + 600.0 + gap, True))
        t += every
    return points, moments


def held_around(
    history: History, moments: list[float], began: float, ended: float, kind: str = "held"
) -> None:
    """A hold of ``kind`` from ``began`` to ``ended`` seconds from each moment."""
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments:
        samples += [(moment + began, kind), (moment + ended, "none")]
    history.held = Series(samples)


def control_around(
    history: History,
    moments: list[float],
    idle_from: float,
    idle_to: float,
    state: str = "idle",
    other: Any = "heating",
) -> None:
    """Control's recorded state ``state`` (idle: the boiler told not to heat) from ``idle_from`` to
    ``idle_to`` seconds from each moment, ``other`` at any other time."""
    samples: list[tuple[float, Any]] = [(0.0, other)]
    for moment in moments:
        samples += [(moment + idle_from, state), (moment + idle_to, other)]
    history.control_state = Series(samples)


def quiet_before(history: History, moments: list[float], began: float, quiet: float = 60.0) -> None:
    """Control idle for ``quiet`` seconds up to ``began`` seconds after each moment (but not
    before it): the quiet after a burn's end that makes a hold a new call."""
    control_around(history, moments, max(0.0, began - quiet), began + 3000.0)


@pytest.mark.parametrize(
    ("began", "ended", "samples"),
    [
        (-2.0, 100.0, 0),  # the hold began with VT's "off": that "off" was ours
        (5.0, 20.0, 1),  # the hold began just after: still VT's "off", the helper tells its return
        (-500.0, -9.0, 0),  # still held 10 s before it: the hold's own "off"
        (-500.0, -11.0, 1),  # over 11 s before it: VT's own "off"
        (-500.0, -30.0, 1),
        (200.0, 260.0, 1),  # after the helper came back at 150 s: VT's own "off"
    ],
)
def test_an_off_inside_a_hold_and_its_return_is_no_sample(
    began: float, ended: float, samples: int
) -> None:
    """The helper is off because Smart Boiler said no: that is not VT's "off" and its return is
    the hold's end, not VT calling again. Held at any moment from 10 s before the "off" to its
    return: no sample; a hold over before that, or after it: VT's "off" as ever."""
    called, moments = offs([150.0])
    history = helper_history(called)
    held_around(history, moments, began, ended)
    assert evidence(history, OFF_DELAY, NOW).samples == samples


@pytest.mark.parametrize(
    ("began", "returns"),
    [(100.0, 1), (180.0, 1), (181.0, 0), (299.0, 0), (301.0, 0), (400.0, 0)],
    ids=["soon_after", "at_the_window", "a_second_after_it", "299", "301", "long_after"],
)
def test_an_off_with_no_helper_return_is_a_sample_a_hold_within_the_window_is_its_return(
    began: float, returns: int
) -> None:
    """W61.13, finding 1: an "off" of VT's own that the helper never left is one sample; a hold
    of wanted heat that began within ``RETURN_WITHIN_S`` (180 s) after it is the rooms calling
    again — a return —, a later one says nothing: a true stop."""
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, began, began + 120.0)
    quiet_before(history, moments, began, quiet=began)  # control idle from the "off" on
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, returns)


@pytest.mark.parametrize(
    ("kind", "returns"),
    [("held", 1), ("opening", 1), ("shown", 0), ("idle", 0), ("none", 0), ("bogus", 0)],
)
def test_only_a_hold_of_wanted_heat_after_an_off_is_a_return(kind: str, returns: int) -> None:
    """A hold of nothing wanted (idle) is no return; a relay's opening waited for is."""
    called, moments = offs([math.inf])
    history = helper_history(called)
    held_around(history, moments, 60.0, 180.0, kind)
    quiet_before(history, moments, 60.0, quiet=60.0)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, returns)
    if returns:
        assert found.percentile_s == pytest.approx(60.0)


@pytest.mark.parametrize(
    ("helper_back", "hold_at", "expected"),
    [
        (200.0, 40.0, 40.0),  # the hold after 40 s of quiet comes before the helper's 80 s
        (150.0, 20.0, 30.0),  # W61.13: a hold 20 s after the "off" has no quiet before it: no
        # return of its own, the helper's 150 − 120 = 30 s tells (it was 20 s before)
        (150.0, 100.0, 30.0),
        (400.0, 100.0, 100.0),
        (120.0, 100.0, 0.0),
    ],
    ids=[
        "hold_first",
        "hold_without_quiet_is_none",
        "helper_first",
        "helper_never_in_time",
        "delay_swallows_the_helpers_return",
    ],
)
def test_the_earlier_of_the_helpers_return_and_the_first_hold_is_the_return(
    helper_back: float, hold_at: float, expected: float
) -> None:
    """VT's delay (120 s) is left out of the helper's return, not of the hold's. A hold is a
    return only after a quiet (control idle for 30 s or more since the "off")."""
    called, moments = offs([helper_back])
    history = helper_history(called)
    held_around(history, moments, hold_at, hold_at + 30.0)
    quiet_before(history, moments, hold_at, quiet=hold_at)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, 1)
    assert found.percentile_s == pytest.approx(expected)


def test_the_cutoffs_hold_of_wanted_heat_after_an_off_is_a_return_too() -> None:
    called, moments = offs([math.inf])
    history = helper_history(called)
    history.held = Series(
        [(0.0, "none"), (moments[0] + 50.0, "held"), (moments[0] + 400.0, "none")]
    )
    history.outdoor_cutoff = Series(
        [(0.0, False), (moments[0] + 40.0, True), (moments[0] + 400.0, False)]
    )
    control_around(history, moments, 0.0, 400.0)  # idle from the "off": a quiet of 40 s
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (1, 1)


def test_a_relay_house_with_the_limit_learns_the_length_the_same_house_without_it_does() -> None:
    """W61.13, finding 1. 24 "off"s of VT's, the rooms calling again 60 s after each. Without
    the limit the helper is on again then; with it Smart Boiler says no and the helper stays off
    for an hour — the hold begins at that moment. Both learn 60 s from 24 samples and 24 returns;
    before, the second counted none, or no return."""
    plain_called, moments = offs([60.0] * 24, start=NOW - 5 * DAY)
    plain = helper_history(plain_called)
    limited_called, _ = offs([3000.0] * 24, start=NOW - 5 * DAY)
    limited = helper_history(limited_called)
    held_around(limited, moments, 60.0, 3000.0)
    quiet_before(limited, moments, 60.0)
    without = evidence(plain, 0.0, NOW)
    with_limit = evidence(limited, 0.0, NOW)
    assert (without.samples, without.returns) == (24, 24)
    assert (with_limit.samples, with_limit.returns) == (24, 24)
    assert target(with_limit) == target(without) == (60.0, HoldSource.LEARNED)


def test_the_same_house_with_the_limit_where_the_relays_open_first_learns_it_too() -> None:
    """The rooms' call is held back by a relay's opening (R12) first: opening, then held."""
    plain_called, moments = offs([60.0] * 24, start=NOW - 5 * DAY)
    limited_called, _ = offs([3000.0] * 24, start=NOW - 5 * DAY)
    limited = helper_history(limited_called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments:
        samples += [(moment + 60.0, "opening"), (moment + 100.0, "held"), (moment + 3000.0, "none")]
    limited.held = Series(samples)
    quiet_before(limited, moments, 60.0)
    assert target(evidence(limited, 0.0, NOW)) == target(
        evidence(helper_history(plain_called), 0.0, NOW)
    )


def test_an_off_made_by_the_plugins_own_hold_is_still_no_sample_beside_a_learned_return() -> None:
    """Left out is only an "off" the plugin's own hold made: one with a hold begun 2 s before."""
    called, moments = offs([60.0] * 3 + [3000.0] * 2)
    history = helper_history(called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments[3:]:
        samples += [(moment - 2.0, "held"), (moment + 2900.0, "none")]
    history.held = Series(samples)
    found = evidence(history, 0.0, NOW)
    assert (found.samples, found.returns) == (3, 3)


def test_the_outdoor_cutoffs_holds_are_left_out_too() -> None:
    """The cut-off's "no" turns the helper off as the guard's does, so its hold is no sample. In a
    history from before the holds were kept, the helper's "off" was VT's own word: as today."""
    called, moments = offs([150.0, 150.0])
    history = helper_history(called)
    history.outdoor_cutoff = Series(
        [(0.0, False), (moments[0] - 2.0, True), (moments[0] + 100.0, False)]
    )
    assert evidence(history, OFF_DELAY, NOW).samples == 2
    history.held = Series([(0.0, "none"), (moments[0] - 2.0, "held"), (moments[0] + 100.0, "none")])
    assert evidence(history, OFF_DELAY, NOW).samples == 1


def test_only_the_offs_in_a_hold_are_left_out() -> None:
    """Five "off"s, each returning in 150 s with VT's delay of 120 s: the second and the fourth
    were the guard's — three samples, each a return."""
    called, moments = offs([150.0] * 5)
    history = helper_history(called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for index in (1, 3):
        samples += [(moments[index] - 2.0, "held"), (moments[index] + 100.0, "none")]
    history.held = Series(samples)
    found = evidence(history, OFF_DELAY, NOW)
    assert (found.samples, found.returns) == (3, 3)


def test_the_helper_off_by_our_own_no_does_not_dilute_the_learned_length() -> None:
    """24 "off"s of VT's, each back within a minute, and 60 the guard made, each "back" an hour
    later: without the series the returns are under a third of the samples and the hold would be
    cut to the least; with it the returns are what VT did — the length is learned from them."""
    called, moments = offs([60.0] * 24 + [3000.0] * 60, start=NOW - 5 * DAY)
    history = helper_history(called)
    plain_length, plain_source = target(evidence(history, 0.0, NOW))
    assert (plain_length, plain_source) == (30.0, HoldSource.MINIMUM)
    held_around(history, moments[24:], -5.0, 2900.0)
    found = evidence(history, 0.0, NOW)
    assert (found.samples, found.returns) == (24, 24)
    assert target(found) == (60.0, HoldSource.LEARNED)


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_the_evidence_as_it_was(series_: Series[Any]) -> None:
    called, _ = offs([150.0, 40.0, 3000.0, 150.0])
    history = helper_history(called)
    expected = evidence(history, OFF_DELAY, NOW)
    assert expected.samples == 4
    history.held = series_
    assert evidence(history, OFF_DELAY, NOW) == expected


def test_an_unknown_delay_still_tells_nothing_under_a_hold() -> None:
    called, moments = offs([150.0])
    history = helper_history(called)
    held_around(history, moments, 200.0, 260.0)
    assert evidence(history, None, NOW) == Evidence()
    assert evidence(history, math.nan, NOW) == Evidence()


# === the long burn without warming ===========================================================

ROOMS = [
    RoomLook("a", 20.0, 21.0, True),
    RoomLook("b", 19.5, 21.0, True),
    RoomLook("c", 21.0, 21.0, False),
]


def looks(
    state: LongRun,
    first: float,
    count: int,
    *,
    flame: bool | None,
    held: bool = False,
    asking: bool | None = None,
) -> LongRun:
    """A look a minute, ``count`` of them from ``first`` (in minutes), the water at its setpoint
    and two of three rooms short and not warming."""
    extra: dict[str, bool] = {"held": True} if held else {}  # the keyword is new: only when asked
    for index in range(count):
        state = follow_long_run(
            state,
            (first + index) * MIN,
            flame,
            45.0,
            45.0,
            60.0,
            ROOMS,
            asking,
            None,
            None,
            **extra,
        )
    return state


def test_the_plain_run_is_found_after_three_hours() -> None:
    """Reference: three hours of flame, two rooms short and not warming — the water too cool."""
    state = looks(LongRun(), 0, 200, flame=True)
    assert state.found is LongRunClass.WATER_TOO_COOL


def test_a_hold_with_the_flame_off_and_nothing_asking_ends_no_run_and_adds_no_time() -> None:
    """Two hours of burning, 25 min held (the flame off, VT told no, so "nothing asks"), burning
    again: the run goes on and its length is the burning's — 2 h 50 min after 50 more minutes,
    short of three hours; with the held time counted it would have been 3 h 15 min."""
    state = looks(LongRun(), 0, 121, flame=True)
    state = looks(state, 121, 25, flame=False, held=True, asking=False)
    assert state.burning_since is not None
    state = looks(state, 146, 50, flame=True)
    assert state.found is None
    assert state.burning_s == pytest.approx(170 * MIN, abs=2 * MIN)
    state = looks(state, 196, 20, flame=True)
    assert state.found is LongRunClass.WATER_TOO_COOL


def test_without_the_hold_nothing_asking_ends_the_run_as_today() -> None:
    state = looks(LongRun(), 0, 121, flame=True)
    state = looks(state, 121, 1, flame=False, held=False, asking=False)
    assert state.burning_since is None
    assert state.found is None


def test_a_held_look_with_the_flame_on_is_an_ordinary_look() -> None:
    """``held`` with the flame burning changes nothing: the time is burning's."""
    plain = looks(LongRun(), 0, 60, flame=True)
    held = looks(LongRun(), 0, 60, flame=True, held=True)
    assert held == plain


@pytest.mark.parametrize(
    ("held_looks", "alive"),
    [(29, True), (30, True), (31, False), (45, False)],
    ids=["a_minute_under", "exactly_the_gap", "a_minute_over", "long_over"],
)
def test_held_time_over_the_gap_ends_the_run_and_it_begins_anew(
    held_looks: int, alive: bool
) -> None:
    """A run may be held for ``GAP_S`` in all; a minute over, it ends — rooms that cooled through
    a long hold must not be told as "the water too cool"."""
    assert GAP_S == 30 * MIN
    state = looks(LongRun(), 0, 11, flame=True)
    state = looks(state, 11, held_looks, flame=False, held=True, asking=False)
    assert (state.burning_since is not None) is alive


def test_the_run_begins_anew_when_the_flame_comes_back_after_too_long_a_hold() -> None:
    """After 31 min held the run has ended; the burning that follows is a new run, counted from
    its first look — not the old run's three hours."""
    state = looks(LongRun(), 0, 150, flame=True)
    state = looks(state, 150, 31, flame=False, held=True, asking=False)
    assert state.burning_since is None
    state = looks(state, 181, 1, flame=True)
    assert state.burning_since == pytest.approx(181 * MIN)
    assert state.found is None


def test_held_time_adds_up_over_the_holds_of_one_run() -> None:
    """Held 20 min, burning 10, held 12 more: 32 min in all, over the gap — though neither hold
    alone nor the flame's gaps are."""
    state = looks(LongRun(), 0, 11, flame=True)
    state = looks(state, 11, 20, flame=False, held=True, asking=False)
    state = looks(state, 31, 10, flame=True)
    state = looks(state, 41, 10, flame=False, held=True, asking=False)
    assert state.burning_since is not None  # 30 min held in all: the limit, not over it
    state = looks(state, 51, 1, flame=False, held=True, asking=False)
    assert state.burning_since is None  # the 31st minute


def test_a_long_silence_between_two_looks_while_held_counts_as_held() -> None:
    """No look for two hours, then one with the flame off and held: the two hours are held time —
    over the gap, the run ends."""
    state = looks(LongRun(), 0, 11, flame=True)
    state = follow_long_run(
        state, 10 * MIN + 2 * H, False, 45.0, 45.0, 60.0, ROOMS, False, None, None, held=True
    )
    assert state.burning_since is None


def test_the_flame_unknown_or_the_clock_set_back_ends_the_run_though_held() -> None:
    """Negative: the flame not known, or a look dated before the last one, ends the run whatever
    ``held`` says."""
    state = looks(LongRun(), 0, 11, flame=True)
    assert looks(state, 11, 1, flame=None, held=True, asking=False).burning_since is None
    back = follow_long_run(
        state, 5 * MIN, False, 45.0, 45.0, 60.0, ROOMS, False, None, None, held=True
    )
    assert back.burning_since is None


def test_held_does_not_keep_a_run_the_flame_gap_ended_before_the_hold() -> None:
    """The flame off 31 min before the hold, nothing held until then: the run ended as today."""
    state = looks(LongRun(), 0, 11, flame=True)
    state = looks(state, 11, 32, flame=False, held=False, asking=True)
    assert state.burning_since is None
    state = looks(state, 43, 1, flame=False, held=True, asking=False)
    assert state.burning_since is None


# === the building's days =====================================================================


def held_day_series(history: History, days: dict[int, list[tuple[float, float, str]]]) -> None:
    """The guard's holds on the given days, each ``(from, to, kind)`` seconds into the day."""
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for day, spans in sorted(days.items()):
        for begin, end, kind in spans:
            samples += [(day * DAY + begin, kind), (day * DAY + end, "none")]
    history.held = Series(samples)


def one_day(spans: list[tuple[float, float, str]]) -> DaySummary:
    history = _season([4.0])
    held_day_series(history, {0: spans})
    [day] = _summaries(history, 1)
    return day


@pytest.mark.parametrize(
    ("spans", "long"),
    [
        ([(4 * H, 4 * H + 5 * H + 59 * MIN, "held")], False),  # 5 h 59 min
        ([(4 * H, 4 * H + 6 * H + 1.0, "held")], True),  # a second over 6 h
        ([(4 * H, 4 * H + 6 * H + MIN, "held")], True),
        ([(0.0, 3 * H, "held"), (12 * H, 15 * H + MIN, "held")], True),  # in all, two holds
        ([(0.0, 3 * H, "held"), (12 * H, 15 * H, "held")], False),
        ([(0.0, 10 * H, "idle")], False),  # nobody wanted heat
        ([(0.0, 10 * H, "opening")], False),
        ([(0.0, 7 * H, "bogus")], False),
        ([(0.0, 20 * H, "held"), (20 * H, 24 * H, "none")], True),
    ],
    ids=[
        "5h59",
        "6h_and_a_second",
        "6h_and_a_minute",
        "two_holds_in_all",
        "two_holds_6h_exactly",
        "idle",
        "opening",
        "foreign",
        "most_of_the_day",
    ],
)
def test_a_day_held_for_over_six_hours_in_all_while_a_room_asked_is_long_held(
    spans: list[tuple[float, float, str]], long: bool
) -> None:
    day = one_day(spans)
    assert day.held_long is long
    point = day.fit_point
    assert point is not None
    assert point.held_long is long


def test_a_day_without_any_hold_is_not_long_held() -> None:
    [day] = _summaries(_season([4.0]), 1)
    assert day.held_long is False
    assert day.fit_point is not None
    assert day.fit_point.held_long is False


def test_the_cutoffs_own_hours_do_not_make_a_day_long_held() -> None:
    """8 h held, 3 of them the cut-off's own (its series says so): 5 h of the guard's — the day
    is the cut-off's, as W33 left it out, not this rule's."""
    history = _season([4.0])
    held_day_series(history, {0: [(4 * H, 12 * H, "held")]})
    history.outdoor_cutoff = Series([(0.0, False), (5 * H, True), (8 * H, False)])
    [day] = _summaries(history, 1)
    assert day.held_long is False


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_every_day_as_it_was(series_: Series[Any]) -> None:
    history = _season([4.0, 5.0])
    plain = _summaries(history, 2)
    history.held = series_
    assert _summaries(history, 2) == plain


def season_with_long_held_days(outdoors: list[float], days: tuple[int, ...]) -> History:
    history = _season(outdoors)
    held_day_series(history, {day: [(4 * H, 12 * H, "held")] for day in days})
    return history


def test_a_long_held_day_is_left_out_of_the_fit_and_the_fit_is_the_others_alone() -> None:
    """The fit with the long-held days left out equals the fit of the other days alone — not the
    fit with them, nor with their hours removed, which would pull the loss down."""
    outdoors = [-2.0 + 17.0 * d / 29 for d in range(30)]
    days = tuple(range(8, 15))
    history = season_with_long_held_days(outdoors, days)
    with_series = _summaries(history, 30)
    plain = _summaries(season_with_long_held_days(outdoors, ()), 30)
    threshold = Estimate(20.0, Source.DEFAULT, DEFAULT_CONFIDENCE)
    others = [day for d, day in enumerate(plain) if d not in days]
    fit_of_others = fit_building(others, threshold, 40 * DAY)
    assert fit_of_others is not None
    assert fit_building(plain, threshold, 40 * DAY) != fit_of_others  # today they bend it
    assert all(with_series[d].held_long for d in days)
    assert not any(day.held_long for d, day in enumerate(with_series) if d not in days)
    assert fit_building(with_series, threshold, 40 * DAY) == fit_of_others


def test_too_few_days_left_after_the_long_held_days_are_no_fit() -> None:
    """Nine days over a wide spread, three of them long held: six are left, short of the days a
    fit needs — no fit, as with too few days today."""
    outdoors = [-4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0]
    threshold = Estimate(20.0, Source.DEFAULT, DEFAULT_CONFIDENCE)
    plain = _summaries(season_with_long_held_days(outdoors, ()), 9)
    assert fit_building(plain, threshold, 40 * DAY) is not None
    held = _summaries(season_with_long_held_days(outdoors, (2, 5, 7)), 9)
    assert fit_building(held, threshold, 40 * DAY) is None


def test_a_day_held_for_less_than_six_hours_stays_in_the_fit() -> None:
    """A short hold — the ordinary morning's — leaves the day in: the fit has all its days."""
    outdoors = [-2.0 + 17.0 * d / 29 for d in range(30)]
    history = _season(outdoors)
    held_day_series(history, {d: [(4 * H, 4 * H + 5 * H + 59 * MIN, "held")] for d in range(8, 15)})
    plain = _summaries(_season(outdoors), 30)
    threshold = Estimate(20.0, Source.DEFAULT, DEFAULT_CONFIDENCE)
    assert fit_building(_summaries(history, 30), threshold, 40 * DAY) == fit_building(
        plain, threshold, 40 * DAY
    )


# --- the day as stored -------------------------------------------------------------------------


def a_day(**changes: Any) -> DaySummary:
    day = _summaries(_season([4.0]), 1)[0]
    return replace(day, **changes)


def test_the_mark_is_kept_with_the_day_and_read_back() -> None:
    day = a_day(held_long=True)
    assert day.to_dict()["held_long"] is True
    assert DaySummary.from_dict(day.to_dict()).held_long is True
    assert DaySummary.from_dict(day.to_dict()) == day
    assert impossible(day, 2 * DAY) is None  # a true mark makes no day impossible


def test_a_day_stored_before_the_mark_reads_as_not_held() -> None:
    stored = a_day(held_long=True).to_dict()
    del stored["held_long"]
    assert DaySummary.from_dict(stored).held_long is False


@pytest.mark.parametrize("wrong", ["yes", 1, 0, None, [True], {"a": True}, 1.0])
def test_a_stored_mark_that_is_no_true_flag_reads_as_not_held_and_never_drops_the_day(
    wrong: Any,
) -> None:
    """Only ``True`` holds; anything else — the wrong type, missing — reads as not held and the
    day itself is kept."""
    stored = a_day(held_long=True).to_dict() | {"held_long": wrong}
    read = DaySummary.from_dict(stored)
    assert read.held_long is False
    assert read == a_day(held_long=False)


def test_the_mark_of_a_kept_day_survives_a_summary_made_anew_from_less_history() -> None:
    """A day summarised again (other settings) from a history that no longer holds the hold keeps
    the mark its earlier summary found, as it keeps the cut-off's."""
    kept = a_day(held_long=True)
    fresh = a_day(held_long=False)
    assert keep_known_control(fresh, kept).held_long is True
    assert keep_known_control(fresh, a_day(held_long=False)).held_long is False
    assert keep_known_control(fresh, None).held_long is False
    assert keep_known_control(a_day(held_long=True), a_day(held_long=False)).held_long is True


def test_the_two_marks_are_kept_apart() -> None:
    """The cut-off's day and the guard's day are two marks; neither makes the other."""
    day = a_day(held_long=True)
    assert day.cutoff_held is False
    assert a_day(cutoff_held=True).held_long is False
    both = keep_known_control(a_day(), a_day(held_long=True, cutoff_held=True))
    assert (both.held_long, both.cutoff_held) == (True, True)


# --- the building's fit, in each of its places -------------------------------------------------


def long_held() -> list[DayPoint]:
    """Four days with a heavy burn, marked long held (built in a function: the field is new)."""
    return [DayPoint(0.0, 400.0, held_long=True) for _ in range(4)]


def test_the_fit_leaves_a_long_held_day_out_whole() -> None:
    others = _days(0.2, 16.0, [-5, -2, 0, 2, 4, 6, 8, 10, 12, 1, 3, 5])
    fit = fit_daily_load(others, ENTERED_15, 100.0)
    assert fit is not None
    assert fit_daily_load([*others, *long_held()], ENTERED_15, 100.0) == fit
    unmarked = [replace(d, held_long=False) for d in long_held()]
    assert fit_daily_load([*others, *unmarked], ENTERED_15, 100.0) != fit  # they would bend it


def test_the_change_point_does_not_count_a_long_held_day_on_either_side() -> None:
    others = _days(0.2, 16.0, [-5, -2, 0, 2, 4, 6, 8, 10, 12, 14, 18, 20, 22])
    plain = change_point(others, 15.0)
    assert change_point([*others, *long_held()], 15.0) == plain
    unmarked = [replace(d, held_long=False) for d in long_held()]
    assert change_point([*others, *unmarked], 15.0) != plain or plain is None


def test_the_heating_days_of_the_early_values_leave_a_long_held_day_out() -> None:
    days = [DayPoint(2.0, 12.0), DayPoint(5.0, 9.0), DayPoint(3.0, 80.0, held_long=True)]
    assert [d.outdoor_mean for d in heating_days(days, 15.0)] == [2.0, 5.0]
    assert heating_days([DayPoint(3.0, 80.0, held_long=True)], 15.0) == []


def test_the_early_values_do_not_count_a_long_held_day() -> None:
    """Four heating days and one long-held: four counted, as the cut-off's day is not."""
    days = [
        DayPoint(o, 24.0 * 0.25 * max(0.0, 15.0 - o), i * DAY)
        for i, o in enumerate([2.0, 6.0, 10.0, 0.0])
    ]
    days.append(DayPoint(3.0, 80.0, 7 * DAY, held_long=True))
    loss, threshold = early_building(days, DEFAULT_15)
    assert (loss.days, threshold.days) == (4, 4)
    assert (loss.days, threshold.days) == tuple(
        x.days for x in early_building(days[:4], DEFAULT_15)
    )


def test_fit_points_carry_the_mark_and_the_fit_reads_it() -> None:
    history = season_with_long_held_days([4.0, 5.0, 6.0], (1,))
    days = _summaries(history, 3)
    points = fit_points(days)
    assert [p.held_long for p in points] == [False, True, False]
    assert _FIT_PARAMETERS is not None
