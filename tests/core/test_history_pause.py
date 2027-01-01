"""W4 (``plan-w61-enough-flow.md``, "What tells something wrong today, and its cure"; R13, R17,
R19; contract ``research/2026-12-31-plan-w61/contract-pause.md``, A; the critique's fixes,
``research/2026-12-31-plan-w61/fixes-6-pause.md``, points 1 to 3): what the history, the starts,
the breaks and the unstable-ignition alarm make of the least pause after heating.

The pause's kind in ``History.held`` is ``pause``: wanted heat kept back by the pause, to its very
end — also in its last moments, when "Heating held" no longer shows it. While nobody wanted heat
the kind is ``idle``, as for any hold. Written from the plan, the contract and the fixes' list, not
from the code.

Three outcomes come from the critique's fixes:

- 1. A return of VT's call inside a pause after an idle step counts at once — the idle step proves
  that nobody called — with no 30 s of quiet asked for (``History.wanted_held_again``); the 30 s
  stay for a hold that begins as the burn ends.
- 2. A pause never marks a burn as ended by a hold (``History.ended_by_hold``): only the limit of
  open valves (or the cut-off) holding at the step that ended it does.
- 3. A start after a hold that began with the limit ending the burn, or whose last part is the
  limit's, is ``hold``; ``pause`` only after a burn that something else ended.
"""

from __future__ import annotations

import copy
import json
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import unstable_ignition
from custom_components.vtherm_smart_boiler.core.cycles import BurnKind
from custom_components.vtherm_smart_boiler.core.history import (
    HELD_WANTED,
    KEPT_BACK,
    History,
    HoldKind,
    hold_kind,
    holds_any,
)
from custom_components.vtherm_smart_boiler.core.history_store import (
    history_from_named,
    history_from_stored,
    history_to_stored,
    named_series,
)
from custom_components.vtherm_smart_boiler.core.off_hold import HoldSource, evidence, target
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.starts import (
    Cause,
    Start,
    StartSplit,
    Trigger,
    classify_starts,
    look_at_starts,
    split_starts,
    starts_cause,
)

from .test_analyses_held import SILENT, breaks_house, counted, hold_series, short_burns, the_breaks
from .test_analyses_held_days import (
    NOW as DAYS_NOW,
)
from .test_analyses_held_days import (
    OFF_DELAY,
    control_around,
    helper_history,
    offs,
)
from .test_starts_hold import (
    FIRST_END,
    LINK_S,
    NOW,
    T0,
    burn,
    held_series,
    last_start,
    plain_trigger,
)

B = 10_000.0
DAY = 86400.0
H = 3600.0
MIN = 60.0
IDLE, HELD, PAUSE, NONE, OPENING, SHOWN = (
    HoldKind.IDLE,
    HoldKind.HELD,
    HoldKind.PAUSE,
    HoldKind.NONE,
    HoldKind.OPENING,
    HoldKind.SHOWN,
)


def at_b(*samples: tuple[float, Any]) -> Series[Any]:
    """The ``held`` series, each sample ``(seconds after B, value)``."""
    return Series([(B + t, value) for t, value in samples])


# --- the kind: one place makes it -----------------------------------------------------------------


def test_the_pause_is_a_kind_of_its_own_with_its_text() -> None:
    assert HoldKind.PAUSE.value == "pause"
    assert HoldKind("pause") is HoldKind.PAUSE
    assert HoldKind.PAUSE == "pause"  # a text series holds the plain texts
    assert {kind.value for kind in HoldKind} == {
        "none",
        "idle",
        "held",
        "opening",
        "pause",
        "small",  # W66
        "shown",
        "shown_pause",  # the same, read back from the recorder (fix 6)
        "shown_small",
    }


def test_the_pause_keeps_wanted_heat_back_and_is_a_hold_of_wanted_heat() -> None:
    """Like a hold of the limit: the pause's wanted heat is in the holds that kept heat back, and
    in the holds of wanted heat; idle kept none back and nothing in either."""
    assert HoldKind.PAUSE in KEPT_BACK
    assert HoldKind.PAUSE in HELD_WANTED
    assert HoldKind.HELD in HELD_WANTED
    assert HoldKind.OPENING in KEPT_BACK
    assert HoldKind.OPENING not in HELD_WANTED
    for kind in (HoldKind.NONE, HoldKind.IDLE, HoldKind.SHOWN):
        assert kind not in HELD_WANTED
    assert HoldKind.IDLE not in KEPT_BACK


@pytest.mark.parametrize(
    ("held", "wanted", "opening", "pausing", "kind"),
    [
        (True, True, False, True, PAUSE),  # the pause, wanted heat kept back
        (True, False, False, True, IDLE),  # nobody wanted heat: idle, as any hold
        (False, True, False, True, PAUSE),  # the last moments: "Heating held" is off, heat waits
        (False, False, False, True, IDLE),
        (True, True, True, True, PAUSE),  # before a relay's opening and the limit's hold
        (True, True, False, False, HELD),  # no pause: as before
        (False, True, True, False, OPENING),
        (False, True, False, False, NONE),
        (None, True, False, True, None),  # not known stays not known, never a guessed kind
        (None, False, False, True, None),
    ],
)
def test_the_kind_of_a_step_with_the_pause(
    held: bool | None, wanted: bool, opening: bool, pausing: bool, kind: HoldKind | None
) -> None:
    assert hold_kind(held, wanted, opening, pausing) is kind


@pytest.mark.parametrize(
    ("held", "wanted", "opening"),
    [(h, w, o) for h in (True, False, None) for w in (True, False) for o in (True, False)],
)
def test_without_a_pause_the_kind_is_what_it_was(
    held: bool | None, wanted: bool, opening: bool
) -> None:
    """The fourth argument is optional: every call of the limit's and the cut-off's is unchanged."""
    assert hold_kind(held, wanted, opening) is hold_kind(held, wanted, opening, False)


# --- what the series says, with the pause ---------------------------------------------------------


def test_a_pause_recorded_is_the_pause_at_its_moment_and_until_the_next() -> None:
    history = History(held=at_b((0, NONE), (100, PAUSE), (200, NONE)))
    assert history.hold_at(B + 99) is NONE
    assert history.hold_at(B + 100) is PAUSE
    assert history.hold_at(B + 199) is PAUSE
    assert history.hold_at(B + 200) is NONE
    assert history.holds_told is True
    assert holds_any(PAUSE) is True


def test_a_pause_is_a_hold_whoever_wanted_heat_but_takes_no_minutes_of_heat_from_a_day() -> None:
    history = History(held=at_b((0, NONE), (100, PAUSE), (200, IDLE), (300, NONE)))
    assert [history.held_back(B + t) for t in (50, 150, 250, 350)] == [False, True, True, False]
    # The seconds of wanted heat a day is left out for (the heat loss): none, the pause being a
    # part of each start; the limit's hold in the same place counts.
    assert history.held_wanted_s(B, B + 400) == 0.0
    limit = History(held=at_b((0, NONE), (100, HoldKind.HELD), (200, IDLE), (300, NONE)))
    assert limit.held_wanted_s(B, B + 400) == pytest.approx(100.0)
    assert history.kept_back_within(B + 100, B + 200) is True
    assert (
        History(held=at_b((0, NONE), (100, IDLE), (200, NONE))).kept_back_within(B, B + 400)
        is False
    )


def test_no_heat_was_asked_in_a_pause_whatever_the_helper_says() -> None:
    """VT's call in a pause is no heat asked: the plugin said no. The helper on, off or unknown."""
    history = History(
        vt_called=Series([(B, True), (B + 300, None), (B + 400, False)]),
        held=at_b((0, NONE), (100, PAUSE), (450, NONE)),
    )
    asked = history.heat_asked()
    assert asked.value_at(B + 50) is True
    assert asked.value_at(B + 150) is False
    assert asked.value_at(B + 350) is False
    assert asked.value_at(B + 420) is False
    assert asked.value_at(B + 500) is False  # the helper off outside it: plain off


def test_a_pause_over_a_window_is_seen_as_a_series() -> None:
    history = History(held=at_b((0, NONE), (100, IDLE), (150, PAUSE), (400, NONE)))
    found = history.holds(B, B + 500)
    assert [found.value_at(B + t) for t in (50, 120, 200, 450)] == [NONE, IDLE, PAUSE, NONE]


def test_a_pause_is_not_the_cutoffs_and_the_cutoff_overrules_it_where_both_stand() -> None:
    """The cut-off's own series has its own rules: wanted heat kept back in it is the cut-off's
    where the helper was on or the limit held, never for a pause alone."""
    cutoff = Series([(B, False), (B + 100, True), (B + 200, False)])
    for kind, kept in ((PAUSE, 0.0), (HoldKind.HELD, 300.0)):
        history = History(held=at_b((0, kind), (400, NONE)), outdoor_cutoff=cutoff)
        assert history.held_wanted_s(B, B + 400) == pytest.approx(kept)


@pytest.mark.parametrize("series", SILENT)
def test_a_series_that_tells_nothing_leaves_everything_as_it_was(series: Series[Any]) -> None:
    history = History(held=series)
    assert history.held_wanted_s(B, B + 1000) == 0.0
    assert history.ended_by_hold(B, B + 100) is False
    assert history.wanted_held_again(B, B + 1000) is None


# --- the store -----------------------------------------------------------------------------------

STORE_NOW = 1_800_000_000.0
FINGERPRINT = {
    "format": "x",
    "plugin": "0.3.3",
    "unitless": "°C",
    "series": {},
}


def _fingerprint() -> dict[str, Any]:
    from .test_history_held import _fingerprint as held_fingerprint

    return held_fingerprint()


def test_the_pause_round_trips_through_the_store_as_text() -> None:
    start = STORE_NOW - 3 * DAY
    history = History(
        vt_called=Series([(start, True)]),
        held=Series(
            [
                (start, "none"),
                (start + 300, "pause"),
                (start + 600, "idle"),
                (start + 700, "pause"),
                (start + 900, "none"),
            ]
        ),
    )
    stored = history_to_stored(named_series(history), _fingerprint(), int(STORE_NOW) - 600, 1_000)
    assert stored is not None
    assert "pause" in stored["codes"]["held"]
    read = history_from_stored(
        json.loads(json.dumps(stored)), _fingerprint(), STORE_NOW, STORE_NOW - 8 * DAY
    )
    assert read.reason is None
    back = history_from_named(read.series or {}, [])
    assert [(s.t, s.value) for s in back.held] == [(s.t, s.value) for s in history.held]
    assert back.hold_at(start + 400) is PAUSE


def test_a_foreign_text_is_no_pause() -> None:
    for value in ("Pause", "PAUSE", "pausing", "least_pause", "", None, True, 1, math.nan):
        history = History(held=at_b((0, NONE), (100, value), (200, NONE)))
        assert history.hold_at(B + 150) is None, value
        assert history.held_back(B + 150) is False


# --- fix 2: a pause never ends a burn ------------------------------------------------------------


def ended(*samples: tuple[float, Any], start: float = -1000.0, end: float = 0.0) -> bool:
    """Whether the burn ``[start, end]`` (seconds after B) was ended by a hold, for the series
    (``none`` long before)."""
    history = History(held=at_b((-5000, NONE), *samples))
    return history.ended_by_hold(B + start, B + end)


def test_a_pause_right_as_the_burn_ends_is_no_hold_that_ended_it() -> None:
    """Fix 2: VT's "off" ends the burn, beside Zone Boiler Demand while one room still calls below
    VT's threshold: the burn is VT's. The pause follows it at once with heat wanted — no hold
    ended it."""
    assert ended((-1, PAUSE)) is False
    assert ended((0, PAUSE)) is False
    assert ended((-100, PAUSE)) is False
    assert ended((5, PAUSE)) is False


def test_a_pause_after_an_idle_step_is_no_hold_that_ended_the_burn() -> None:
    """VT's "off" at the burn's end, nobody calls for a step, then somebody calls in the pause."""
    assert ended((-1, IDLE), (20, PAUSE)) is False
    assert ended((0, IDLE), (45, PAUSE)) is False


def test_the_limit_ending_the_burn_is_a_hold_that_ended_it_also_where_the_pause_follows() -> None:
    """Fix 2: the step at which the limit ends a burn is recorded as the limit's (``held``); the
    pause's kind follows from the next one — the burn is still told as ended by the limit."""
    assert ended((-1, HELD)) is True
    assert ended((-1, HELD), (9, PAUSE)) is True
    assert ended((-1, HELD), (9, PAUSE), (300, NONE)) is True
    assert ended((0, HELD), (10, PAUSE)) is True


def test_a_pause_that_follows_a_hold_of_the_limit_is_not_the_end_of_another_burn() -> None:
    """The limit held before the burn began, then the burn, then VT's "off" and a pause: the old
    hold ended no burn of this one."""
    assert ended((-900, HELD), (-800, NONE), (-1, IDLE), (20, PAUSE), start=-700) is False


@pytest.mark.parametrize("kind", [IDLE, NONE])
def test_an_idle_hold_or_nothing_before_a_pause_ends_no_burn(kind: HoldKind) -> None:
    assert ended((-1, kind), (20, PAUSE)) is False


def test_the_history_gives_the_question_for_a_pause_only_series_too() -> None:
    history = History(held=at_b((-5000, NONE), (-1, PAUSE)))
    asks = history.tells_ended()
    assert asks is not None
    assert asks(B - 1000, B) is False


def test_the_unstable_ignition_alarm_counts_a_burn_a_pause_follows_as_the_boilers_own() -> None:
    """Twelve short burns, each followed by a pause from its end: none was ended by a hold, as
    without the series — the alarm counts all twelve. The limit's stop at the end of one leaves
    that one out."""
    burns = short_burns(12)
    held = [(0.0, "none")]
    for one in burns:
        held += [(one.burn.end, "pause"), (one.burn.end + 5.0, "none")]
    history = History(held=Series(held))
    plain = unstable_ignition(burns, DAY, ended_by_hold=History().ended_by_hold)
    assert plain.value == 12
    with_pause = unstable_ignition(burns, DAY, ended_by_hold=history.ended_by_hold)
    assert with_pause.value == 12
    limit = [(0.0, "none"), (burns[5].burn.end - 1.0, "held"), (burns[5].burn.end + 5.0, "pause")]
    limit += [(burns[5].burn.end + 200.0, "none")]
    limited = History(held=Series(limit))
    assert unstable_ignition(burns, DAY, ended_by_hold=limited.ended_by_hold).value == 11


# --- the breaks --------------------------------------------------------------------------------


def test_a_pause_as_the_burn_ends_leaves_the_break_as_it_is_without_it() -> None:
    """Fix 2's outcome: VT's "off" ends the burn, a room still calling: the burn is VT's, counted
    in the breaks as without the pause, a short gap in the call."""
    vt = Series([(0.0, True), (H, False), (H + 300.0, True)])
    plain = breaks_house()
    plain.vt_called = vt
    paused = breaks_house(hold_series((H, "pause"), (H + 300.0, "none")))
    paused.vt_called = vt
    assert the_breaks(paused) == the_breaks(plain)
    assert sum(band.short_gap for band in the_breaks(paused).bands) == 1


def test_a_flame_out_in_a_pause_is_no_cycling_of_the_boiler_though_the_helper_says_on() -> None:
    """Something but VT turned heating off (a circuit that stopped asking, say): the plugin's own
    stop, so never the boiler lighting again by itself under the call."""
    paused = breaks_house(hold_series((H, "pause"), (H + 300.0, "none")))
    bands = the_breaks(paused).bands
    assert sum(band.cycling_at_setpoint + band.cycling_rooms_short for band in bands) == 0
    assert sum(band.total for band in bands) == 1


def test_the_limit_ending_the_burn_leaves_the_break_out_as_without_the_pause() -> None:
    limit_only = breaks_house(hold_series((H - 30.0, "held"), (9 * H - 60.0, "none")))
    limit_then_pause = breaks_house(
        hold_series((H - 30.0, "held"), (H + 10.0, "pause"), (H + 300.0, "none"))
    )
    assert counted(limit_only) == 0
    assert counted(limit_then_pause) == counted(limit_only)


def test_idle_in_a_pause_changes_nothing_in_the_breaks() -> None:
    vt = Series([(0.0, True), (H, False), (H + 300.0, True)])  # nobody called: that is idle
    plain = breaks_house()
    plain.vt_called = vt
    idle = breaks_house(hold_series((H, "idle"), (H + 300.0, "none")))
    idle.vt_called = vt
    assert the_breaks(idle) == the_breaks(plain)


# --- fix 1: a quick return inside a pause is a return ---------------------------------------------


def a_pause_after_off(idle_s: float, *, control_idle_from: float = 0.0) -> History:
    """VT's helper on, off at t = 100 (control idle from then), the pause told from the "off": idle
    for ``idle_s`` seconds, then the pause to 300 s; heating before 100."""
    history = History()
    history.held = Series(
        [(0.0, "none"), (100.0, "idle"), (100.0 + idle_s, "pause"), (400.0, "none")]
    )
    history.control_state = Series([(0.0, "heating"), (100.0 + control_idle_from, "idle")])
    return history


def test_a_call_in_the_pause_after_an_idle_step_is_a_return_at_once() -> None:
    """Fix 1: VT's "off" ends the burn at 100, the pause's kind is idle for 20 s (nobody called),
    then somebody calls: that moment is the return, with no 30 s of quiet asked for."""
    history = a_pause_after_off(20.0)
    assert history.wanted_held_again(100.0, 500.0) == pytest.approx(120.0)
    assert history.wanted_held_again(90.0, 500.0) == pytest.approx(120.0)


@pytest.mark.parametrize("idle_s", [1.0, 5.0, 20.0, 29.0, 30.0, 31.0, 100.0])
def test_the_length_of_the_idle_step_does_not_matter_for_the_return(idle_s: float) -> None:
    history = a_pause_after_off(idle_s)
    assert history.wanted_held_again(100.0, 500.0) == pytest.approx(100.0 + idle_s)


def test_a_pause_that_begins_as_the_burn_ends_is_no_return() -> None:
    """The 30 s stay for a hold that begins as the burn ends: the call that never ended."""
    history = History()
    history.held = Series([(0.0, "none"), (100.0, "pause"), (400.0, "none")])
    history.control_state = Series([(0.0, "heating"), (100.0, "idle")])
    assert history.wanted_held_again(100.0, 500.0) is None
    assert history.wanted_held_again(90.0, 500.0) is None


def test_a_limits_hold_after_a_short_idle_still_wants_its_quiet() -> None:
    """Only the pause's idle step proves that nobody called; the limit's holds are as they were."""
    history = History()
    history.held = Series([(0.0, "none"), (100.0, "idle"), (120.0, "held"), (400.0, "none")])
    history.control_state = Series([(0.0, "heating"), (100.0, "idle")])
    assert history.wanted_held_again(100.0, 500.0) is None


def test_a_pause_return_needs_control_to_have_stopped() -> None:
    """Idle with control still heating is no stop: no return, and no crash."""
    history = History()
    history.held = Series([(0.0, "none"), (100.0, "idle"), (120.0, "pause"), (400.0, "none")])
    history.control_state = Series([(0.0, "heating")])
    assert history.wanted_held_again(100.0, 500.0) is None
    history.control_state = Series()
    assert history.wanted_held_again(100.0, 500.0) is None
    history.control_state = Series([(0.0, None)])
    assert history.wanted_held_again(100.0, 500.0) is None


def test_thirty_quick_returns_in_pauses_are_thirty_returns_of_20_seconds_as_without_the_pause() -> (
    None
):
    """Fix 1's outcome: VT's delay 120 s, VT's "off" at t, the next room calls at t + 20 s, pause
    of 5 minutes, thirty times: thirty returns of 20 s, as in the same house without the pause —
    so the hold learned stays as it would be without it."""
    start = DAYS_NOW - 5 * DAY
    plain_called, _ = offs([20.0 + OFF_DELAY] * 30, start=start)
    plain = evidence(helper_history(plain_called), OFF_DELAY, DAYS_NOW)
    called, moments = offs([math.inf] * 30, start=start)  # the helper stays off: our "no"
    history = helper_history(called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments:
        samples += [(moment, "idle"), (moment + 20.0, "pause"), (moment + 300.0, "none")]
    history.held = Series(samples)
    control_around(history, moments, 0.0, 3000.0)
    found = evidence(history, OFF_DELAY, DAYS_NOW)
    assert (plain.samples, plain.returns, plain.percentile_s) == (30, 30, 20.0)
    assert (found.samples, found.returns, found.percentile_s) == (30, 30, 20.0)
    assert target(found) == target(plain)
    assert target(found)[1] is HoldSource.LEARNED


def test_a_pause_as_the_burn_ends_is_no_return_in_the_learned_length() -> None:
    """A pause with wanted heat from the very step of VT's "off": nothing learned of VT's call."""
    called, moments = offs([math.inf] * 30, start=DAYS_NOW - 5 * DAY)
    history = helper_history(called)
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    for moment in moments:
        samples += [(moment + 125.0, "pause"), (moment + 300.0, "none")]
    history.held = Series(samples)
    control_around(history, moments, 125.0, 3000.0)
    found = evidence(history, OFF_DELAY, DAYS_NOW)
    assert found.returns == 0
    assert target(found)[1] is not HoldSource.LEARNED


# --- the starts ----------------------------------------------------------------------------------

PAUSE_END = FIRST_END + 300.0


def after_a_pause(
    *kinds: tuple[float, str],
    flame_after: float = 60.0,
    helper: bool = True,
    delay_s: float | None = 120.0,
) -> tuple[Start, Trigger]:
    """VT calls from 5 minutes in; the burn of the 10th to the 20th minute ends at ``FIRST_END``;
    the hold series as given (seconds after ``FIRST_END``); the next burn ``flame_after`` after the
    last sample. The start it gets, and the trigger the same history gives without the series."""
    last = max(t for t, _ in kinds)
    history = History(
        vt_called=Series(
            [(T0, False), (T0 + 5 * MIN, True), (FIRST_END, False), (FIRST_END + 20.0, helper)]
        )
    )
    history.held = held_series(*[(FIRST_END + t, kind) for t, kind in kinds])
    burns = [
        burn(T0 + 10 * MIN, FIRST_END),
        burn(FIRST_END + last + flame_after, FIRST_END + last + flame_after + 600.0),
    ]
    found = last_start(history, burns, delay_s=delay_s)
    return found, plain_trigger(history, burns, delay_s=delay_s)


def test_the_new_names_are_the_plans() -> None:
    assert Trigger.PAUSE.value == "pause"
    assert Cause.PAUSES.value == "pauses"
    assert StartSplit().pause == 0


def test_a_start_after_the_pause_vt_ended_the_burn_before_is_the_pauses() -> None:
    """VT's "off" ended the burn, nobody called for 20 s, then wanted heat waited 280 s in the
    pause; the flame came a minute after it. Not "VT called": the pause made the wait."""
    found, plain = after_a_pause((0.0, "idle"), (20.0, "pause"), (300.0, "none"))
    assert found.trigger is Trigger.PAUSE
    assert found.pause_s == pytest.approx(found.at - FIRST_END)
    assert found.at == pytest.approx(PAUSE_END + 60.0)
    assert plain is not Trigger.PAUSE  # without the series nothing can tell it


def test_the_pause_must_have_kept_wanted_heat_back_for_two_minutes() -> None:
    """119 s of wanted heat in the pause is an ordinary start (VT's call, which came when the
    pause let go); 120 s tells it."""
    for wanted_s, trigger in ((119.0, False), (120.0, True), (121.0, True), (280.0, True)):
        found, _plain = after_a_pause((0.0, "idle"), (300.0 - wanted_s, "pause"), (300.0, "none"))
        assert (found.trigger is Trigger.PAUSE) is trigger, wanted_s
        if not trigger:
            assert found.trigger is Trigger.CALL
            assert found.call_at == pytest.approx(PAUSE_END)


def test_a_pause_nobody_wanted_heat_in_tells_no_start() -> None:
    found, _plain = after_a_pause((0.0, "idle"), (300.0, "none"))
    assert found.trigger not in (Trigger.PAUSE, Trigger.HOLD)


def test_the_limit_ending_the_burn_before_the_pause_names_the_limit_not_the_pause() -> None:
    """Fix 3: the limit ended the burn (``held`` at that step), the pause followed from the next
    one: the start after it is the hold's — the limit's short wait is named, not VT."""
    found, plain = after_a_pause((-1.0, "held"), (9.0, "pause"), (300.0, "none"))
    assert found.trigger is Trigger.HOLD
    assert plain is not Trigger.HOLD


def test_a_hold_whose_last_part_is_the_limits_is_the_holds() -> None:
    """The pause first, VT's "off" before it, then the limit holds on after it: the start is the
    limit's, told from there."""
    found, _plain = after_a_pause((0.0, "idle"), (20.0, "pause"), (300.0, "held"), (600.0, "none"))
    assert found.trigger is Trigger.HOLD


def test_the_pause_and_the_limit_over_two_minutes_each_tell_the_limit() -> None:
    found, _plain = after_a_pause((-1.0, "held"), (150.0, "pause"), (300.0, "none"))
    assert found.trigger is Trigger.HOLD


def test_a_start_after_a_pause_far_from_the_flame_is_not_the_pauses() -> None:
    """The flame came an hour after the pause ended: not told to it."""
    found, _plain = after_a_pause(
        (0.0, "idle"), (20.0, "pause"), (300.0, "none"), flame_after=3600.0
    )
    assert found.trigger is not Trigger.PAUSE


@pytest.mark.parametrize(
    ("flame_after", "told"),
    [(0.0, True), (299.0, True), (300.0, True), (301.0, False)],
)
def test_the_flame_must_follow_within_the_link_of_the_pauses_end(
    flame_after: float, told: bool
) -> None:
    found, _plain = after_a_pause(
        (0.0, "idle"), (20.0, "pause"), (300.0, "none"), flame_after=flame_after, delay_s=0.0
    )
    assert (found.trigger is Trigger.PAUSE) is told


def test_hot_water_that_ended_after_the_pause_keeps_the_start_hot_waters() -> None:
    history = History(
        vt_called=Series([(T0, False), (T0 + 5 * MIN, True), (FIRST_END, False)]),
    )
    history.held = held_series(
        (FIRST_END, "idle"), (FIRST_END + 20.0, "pause"), (PAUSE_END, "none")
    )
    burns = [
        burn(T0 + 10 * MIN, FIRST_END),
        burn(PAUSE_END + 30.0, PAUSE_END + 150.0, BurnKind.DHW),
        burn(PAUSE_END + 200.0, PAUSE_END + 800.0),
    ]
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOT_WATER


def test_the_interface_restart_does_not_take_a_start_from_the_pause() -> None:
    history = History(vt_called=Series([(T0, False), (T0 + 5 * MIN, True), (FIRST_END, False)]))
    history.held = held_series(
        (FIRST_END, "idle"), (FIRST_END + 20.0, "pause"), (PAUSE_END, "none")
    )
    history.interface_restarts = (FIRST_END,)
    burns = [burn(T0 + 10 * MIN, FIRST_END), burn(PAUSE_END + 60.0, PAUSE_END + 660.0)]
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.PAUSE


@pytest.mark.parametrize("series", SILENT)
def test_a_series_that_tells_nothing_leaves_the_start_as_it_was(series: Series[Any]) -> None:
    history = History(vt_called=Series([(T0, False), (T0 + 5 * MIN, True), (FIRST_END, False)]))
    burns = [burn(T0 + 10 * MIN, FIRST_END), burn(PAUSE_END + 60.0, PAUSE_END + 660.0)]
    expected = classify_starts(history, burns, T0, NOW, LINK_S, delay_s=120.0)
    history.held = series
    assert classify_starts(history, burns, T0, NOW, LINK_S, delay_s=120.0) == expected


# --- the split and the cause ---------------------------------------------------------------------


def test_the_split_counts_the_pause_starts_and_adds_them_up() -> None:
    starts = [
        Start(T0, Trigger.PAUSE, pause_s=300.0),
        Start(T0 + 1, Trigger.PAUSE, pause_s=310.0),
        Start(T0 + 2, Trigger.HOLD, pause_s=2000.0),
        Start(T0 + 3, Trigger.UNKNOWN),
    ]
    split = split_starts(starts, 600.0)
    assert (split.pause, split.hold, split.unknown) == (2, 1, 1)
    assert split.total == 4
    assert split + split == StartSplit(unknown=2, hold=2, pause=4)
    assert StartSplit(call=1).total == 1  # a split built in order reads as before
    assert StartSplit(pause=3).total == 3


def test_the_split_kept_with_its_pauses_and_read_back() -> None:
    split = StartSplit(5, 2, 1, 0, 3, 1, 4, 6)
    assert split.pause == 6
    assert split.hold == 4
    assert split.to_dict()["pause"] == 6
    assert StartSplit.from_dict(split.to_dict()) == split
    assert StartSplit.from_dict(json.loads(json.dumps(split.to_dict()))) == split


def test_a_split_kept_before_the_pauses_were_counted_reads_them_as_none() -> None:
    older = {k: v for k, v in StartSplit(5, 2, 1, 0, 3, 1, 4, 6).to_dict().items() if k != "pause"}
    assert StartSplit.from_dict(older) == StartSplit(5, 2, 1, 0, 3, 1, 4)
    assert StartSplit.from_dict(older).pause == 0


@pytest.mark.parametrize("wrong", ["many", None, [1], {"a": 1}])
def test_a_wrong_count_of_pauses_is_broken_not_a_crash(wrong: object) -> None:
    stored = StartSplit(5, 2, 1, 0, 3, 1, 4, 6).to_dict() | {"pause": wrong}
    with pytest.raises((TypeError, ValueError)):
        StartSplit.from_dict(stored)


def test_pauses_dominating_name_the_pause_not_vts_setup() -> None:
    """Most starts after the pause: the cause is the pauses — not VT's thresholds, whose advice
    would not help; half is no majority; the limit's own holds keep their word."""
    assert starts_cause(StartSplit(call=2, restart=1, pause=4), None) is Cause.PAUSES
    assert starts_cause(StartSplit(call=2, restart=1, pause=4), True) is Cause.PAUSES
    assert starts_cause(StartSplit(call=2, pause=2), None) is Cause.MIXED
    assert starts_cause(StartSplit(call=3, short_calls=3, pause=2), None) is Cause.VT_SETUP
    assert starts_cause(StartSplit(call=1, hold=5, pause=1), None) is Cause.HOLDS
    assert starts_cause(StartSplit(), None) is None


def test_a_swinging_house_with_pauses_is_told_the_pauses() -> None:
    """A house whose burns VT's "off" ends, and the boiler waits the pause each time, the flame
    a minute after it: each start after the pause is the pause's — the cause the pauses. The same
    hours without the series read as VT's calls."""
    history = History()
    called: list[tuple[float, bool]] = [(T0, False)]
    held: list[tuple[float, str]] = [(T0, "none")]
    burns = []
    t = T0 + 10 * MIN
    for _ in range(6):
        called.append((t - 2 * MIN, True))
        end = t + 15 * MIN
        burns.append(burn(t, end))
        called.append((end, False))
        called.append((end + 25.0, True))
        held += [(end, "idle"), (end + 20.0, "pause"), (end + 300.0, "none")]
        t = end + 300.0 + 60.0
    history.vt_called = Series(called)
    plain = classify_starts(history, burns, T0, t, LINK_S, delay_s=120.0)
    history.held = Series(held)
    found = classify_starts(history, burns, T0, t, LINK_S, delay_s=120.0)
    assert [s.trigger for s in found[1:]] == [Trigger.PAUSE] * 5
    assert Trigger.PAUSE not in {s.trigger for s in plain}
    look = look_at_starts(found, t, 12 * H, None)
    assert look.split.pause == 5
    assert look.cause is Cause.PAUSES
    assert look_at_starts(plain, t, 12 * H, None).split.pause == 0


def test_the_same_swings_ended_by_the_limit_are_told_the_holds() -> None:
    """Fix 3 as a house: the limit ends each burn (its ``held`` at that step), the pause follows
    from the next: the cause is the limit's holds, the pauses it brings are not blamed."""
    history = History()
    called: list[tuple[float, bool]] = [(T0, False)]
    held: list[tuple[float, str]] = [(T0, "none")]
    burns = []
    t = T0 + 10 * MIN
    for _ in range(6):
        called.append((t - 2 * MIN, True))
        end = t + 15 * MIN
        burns.append(burn(t, end))
        called.append((end - 1.0, False))
        held += [(end - 1.0, "held"), (end + 9.0, "pause"), (end + 300.0, "none")]
        called.append((end + 330.0, True))
        t = end + 600.0
    history.vt_called = Series(called)
    history.held = Series(held)
    found = classify_starts(history, burns, T0, t, LINK_S, delay_s=120.0)
    assert [s.trigger for s in found[1:]] == [Trigger.HOLD] * 5
    look = look_at_starts(found, t, 12 * H, None)
    assert (look.split.hold, look.split.pause) == (5, 0)
    assert look.cause is Cause.HOLDS


def test_a_copy_of_the_history_is_unchanged_by_the_questions() -> None:
    """Asking does not change the series (no side effect)."""
    history = History(held=at_b((0, NONE), (100, IDLE), (120, PAUSE), (400, NONE)))
    before = copy.deepcopy([(s.t, s.value) for s in history.held])
    history.ended_by_hold(B, B + 100)
    history.wanted_held_again(B, B + 500)
    history.held_wanted_s(B, B + 500)
    assert [(s.t, s.value) for s in history.held] == before
