"""W32, R6.4 and its fix: a read-back unknown within a 0. Under ``ZERO_GAP_S`` it leaves the two
zeros one 0 whose two minutes run on; ``ZERO_GAP_S`` or more is an outage of the gateway, and the 0
after it has its two minutes afresh — still the same 0 for the hour's count of four. In both the
time after which a value not shown is reported runs on."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.guards import (
    ZERO_COUNT,
    ZERO_GAP_S,
    ZERO_WAIT_S,
    ZERO_WINDOW_S,
    GuardConfig,
    GuardEvent,
    WriteKind,
)

from .test_guards import EXPIRING, HELD
from .test_guards_zero import BOTH, Shows, drive, events, reactions, settled

ZERO_AT = 400.0  # the 0 begins
FIRST = 410.0  # the read-back is unknown from here


def zero_with_a_gap(unknown_s: float, lasts: float = 5000.0) -> Shows:
    """45; 0 from 400 s on for one step, unknown for ``unknown_s`` from 410 s, then 0 again, for
    ``lasts`` seconds from 400 s in all."""

    def shows(t: float) -> float | None:
        if ZERO_AT <= t < FIRST:
            return 0.0
        if FIRST <= t < FIRST + unknown_s:
            return None
        return 0.0 if t < ZERO_AT + lasts else 45.0

    return shows


def test_the_gaps_number() -> None:
    assert ZERO_GAP_S == 60.0
    assert ZERO_GAP_S < ZERO_WAIT_S


@BOTH
@pytest.mark.parametrize("unknown_s", [10.0, 30.0, 50.0], ids=["a_step", "half_a_minute", "50_s"])
def test_a_short_unknown_read_back_leaves_the_zeros_one_with_its_two_minutes_running_on(
    config: GuardConfig, unknown_s: float
) -> None:
    """The 0 began at 400 s: written over once two minutes after it, as if the read-back had
    been known throughout, and counted once."""
    state, results = drive(settled(config), 1500.0, zero_with_a_gap(unknown_s), config)
    rewrites = [t for t, kind in reactions(results) if kind is WriteKind.REWRITE]
    assert len(rewrites) == 1
    assert ZERO_AT + ZERO_WAIT_S <= rewrites[0] <= ZERO_AT + ZERO_WAIT_S + 2 * 10.0
    assert state.zeros == (ZERO_AT,)
    [(_given_back, event)] = events(results)
    assert event is GuardEvent.OUTSIDE_CHANGE


@BOTH
@pytest.mark.parametrize(
    "unknown_s", [ZERO_GAP_S, 100.0, 300.0], ids=["a_minute", "100_s", "5_minutes"]
)
def test_an_unknown_read_back_of_a_minute_or_more_gives_the_zero_after_it_two_minutes_afresh(
    config: GuardConfig, unknown_s: float
) -> None:
    """An outage of the gateway: the 0 it shows as it comes back is not another controller's at
    once. Judged two minutes after the read-back returned, not after the 0 began; still the one 0
    of the hour's count."""
    back_at = FIRST + unknown_s
    state, results = drive(settled(config), back_at + 600.0, zero_with_a_gap(unknown_s), config)
    rewrites = [t for t, kind in reactions(results) if kind is WriteKind.REWRITE]
    assert len(rewrites) == 1
    assert back_at + ZERO_WAIT_S <= rewrites[0] <= back_at + ZERO_WAIT_S + 2 * 10.0
    assert state.zeros == (ZERO_AT,)  # counted once, not once more for the outage


def test_a_zero_that_ends_in_the_outage_costs_nothing() -> None:
    """The gateway restarts (60 s or more unknown) and comes back with the plugin's own value:
    nothing was written over, nothing given back."""
    shows = zero_with_a_gap(120.0, lasts=10.0)  # 0 for one step, then unknown, then 45 again
    for config in (HELD, EXPIRING):
        state, results = drive(settled(config), 900.0, shows, config)
        assert WriteKind.REWRITE not in [kind for _t, kind in reactions(results)]
        assert events(results) == []
        assert state.blocked is None


@pytest.mark.parametrize("unknown_s", [30.0, 100.0], ids=["short", "outage"])
def test_the_time_a_value_not_shown_is_reported_runs_on_through_the_gap(unknown_s: float) -> None:
    """``unshown_since`` — from which "confirmation missing" is told — is the 0's first moment
    in both: an unknown read-back within a 0 does not start it afresh."""
    state = settled(HELD)
    state, _ = drive(state, FIRST - 10.0, zero_with_a_gap(unknown_s), HELD)
    begun = state.unshown_since
    assert begun is not None
    state, _ = drive(
        state, FIRST + unknown_s + 50.0, zero_with_a_gap(unknown_s), HELD, start=FIRST - 0.0
    )
    assert state.unshown_since == begun


def test_a_hot_water_draw_within_a_zero_still_starts_its_time_afresh() -> None:
    """Only the unknown read-back's gap changed: a draw does as it did, the 0 counted once."""
    state, results = drive(
        settled(HELD),
        1500.0,
        zero_with_a_gap(0.0),
        HELD,
        dhw=lambda t: 440.0 <= t < 500.0,
    )
    rewrites = [t for t, kind in reactions(results) if kind is WriteKind.REWRITE]
    assert len(rewrites) == 1
    assert rewrites[0] >= 500.0 + ZERO_WAIT_S
    assert state.zeros == (ZERO_AT,)


def test_unknown_gaps_of_a_minute_or_more_do_not_hide_an_automation_writing_zero_again_and_again() -> (
    None
):
    """Every spell is a gateway outage, and a 0 follows each: they are separate spells and the
    fourth within the hour is judged from its start, as before the outage rule."""
    assert ZERO_COUNT == 4
    starts = tuple(ZERO_AT + 900.0 * i for i in range(ZERO_COUNT))  # 15 minutes apart: one hour

    def shows(t: float) -> float | None:
        for at in starts:
            if at <= t < at + 10.0:
                return 0.0
            if at + 10.0 <= t < at + 80.0:
                return None  # an outage of 70 s inside each
            if at + 80.0 <= t < at + 140.0:
                return 0.0
        return 45.0

    assert starts[-1] - starts[0] < ZERO_WINDOW_S
    state, results = drive(settled(HELD), starts[-1] + 600.0, shows, HELD)
    assert len(state.zeros) == ZERO_COUNT
    rewrites = [t for t, kind in reactions(results) if kind is WriteKind.REWRITE]
    assert len(rewrites) == 1  # the three before it were answered by a resend, not judged
    assert starts[-1] <= rewrites[0] <= starts[-1] + 140.0
