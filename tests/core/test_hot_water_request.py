"""I22.1: "heat hot water now" as a request — a press asks, the user's automation acts, the plugin
watches what the boiler does and says so. Refused where the boiler heats no hot water, a request
is on, or the boiler already charges; off once "hot water active" turns on, or after 5 minutes;
never on again after a restart; nothing written to the boiler (the owner's decisions of
2026-12-08)."""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.hot_water_request import (
    LIMIT_S,
    Last,
    Outcome,
    Refusal,
    RequestState,
    at_limit,
    charge_seen,
    cut_by_stop,
    duration_to_charge,
    press,
    refusal,
    restored,
    signal_now,
    state_from_stored,
    state_to_stored,
    until,
)
from custom_components.vtherm_smart_boiler.core.stuck_draw import STUCK_DRAW_S

T = 1_000_000.0


def test_the_owners_limit_is_5_minutes() -> None:
    assert LIMIT_S == 300.0


def test_a_press_turns_the_request_on_and_keeps_the_last_outcome() -> None:
    last = Last(T - 900.0, T - 800.0, Outcome.NO_CHARGE)
    state, refused = press(RequestState(last=last), now=T, heats_hot_water=True, charging=False)
    assert refused is None
    assert state.on
    assert state.asked_at == T
    assert state.last == last
    assert until(state) == T + LIMIT_S


@pytest.mark.parametrize(
    ("heats", "on", "charging", "expected"),
    [
        (False, False, False, Refusal.NO_HOT_WATER),
        (False, True, True, Refusal.NO_HOT_WATER),  # the first reason found
        (True, True, False, Refusal.ALREADY_ON),
        (True, True, True, Refusal.ALREADY_ON),
        (True, False, True, Refusal.CHARGING),
        (True, False, False, None),
        # The hot-water signal unknown — not mapped, unavailable, stale or stuck on past its
        # 2-hour rule: no reason to refuse; the outcome is told at the end.
        (True, False, None, None),
    ],
)
def test_a_press_is_refused_with_its_reason(
    heats: bool, on: bool, charging: bool | None, expected: Refusal | None
) -> None:
    assert refusal(heats_hot_water=heats, on=on, charging=charging) is expected


def test_a_refused_press_changes_nothing() -> None:
    on = RequestState(asked_at=T - 10.0)
    state, refused = press(on, now=T, heats_hot_water=True, charging=False)
    assert refused is Refusal.ALREADY_ON
    assert state is on  # the first request goes on, from its own moment
    idle = RequestState()
    state, refused = press(idle, now=T, heats_hot_water=True, charging=True)
    assert (state, refused) == (idle, Refusal.CHARGING)


def test_the_charge_ends_the_request_with_its_moment() -> None:
    state = charge_seen(RequestState(asked_at=T), T + 70.0)
    assert not state.on
    assert state.asked_at is None
    assert state.last == Last(T, T + 70.0, Outcome.CHARGE_STARTED, T + 70.0)
    assert duration_to_charge(state.last) == 70.0


@pytest.mark.parametrize(
    ("charging", "mapped", "outcome"),
    [
        (False, True, Outcome.NO_CHARGE),  # read off at the limit: no charge
        (None, True, Outcome.UNKNOWN),  # unavailable, stale or stuck at the limit
        (None, False, Outcome.UNKNOWN),  # no hot-water signal at all
        (True, True, Outcome.CHARGE_STARTED),  # seen on only at the limit's look
    ],
)
def test_the_limit_ends_the_request(charging: bool | None, mapped: bool, outcome: Outcome) -> None:
    state = at_limit(RequestState(asked_at=T), T + LIMIT_S, charging=charging, mapped=mapped)
    assert not state.on
    assert state.last is not None
    assert (state.last.asked_at, state.last.ended_at, state.last.outcome) == (
        T,
        T + LIMIT_S,
        outcome,
    )
    expected_charge = T + LIMIT_S if outcome is Outcome.CHARGE_STARTED else None
    assert state.last.charge_at == expected_charge
    assert duration_to_charge(state.last) == (LIMIT_S if expected_charge else None)


def test_ending_a_request_that_is_off_changes_nothing() -> None:
    last = Last(T - 900.0, T - 800.0, Outcome.NO_CHARGE)
    off = RequestState(last=last)
    assert charge_seen(off, T) is off
    assert at_limit(off, T, charging=False, mapped=True) is off
    assert cut_by_stop(off, T) is off


def test_a_stop_cuts_the_request_short() -> None:
    state = cut_by_stop(RequestState(asked_at=T), T + 30.0)
    assert state.last == Last(T, T + 30.0, Outcome.CUT_BY_STOP)
    assert duration_to_charge(state.last) is None


def test_a_request_stored_on_comes_back_off_cut_short_by_a_stop() -> None:
    """A run of Home Assistant cut off (a crash) left the request on in the store: the next start
    never turns it on again — it ended by the limit at the latest."""
    state = restored(RequestState(asked_at=T), T + 3600.0)
    assert not state.on
    assert state.last == Last(T, T + LIMIT_S, Outcome.CUT_BY_STOP)
    soon = restored(RequestState(asked_at=T), T + 40.0)
    assert soon.last == Last(T, T + 40.0, Outcome.CUT_BY_STOP)
    off = RequestState(last=Last(T, T + 9.0, Outcome.CHARGE_STARTED, T + 9.0))
    assert restored(off, T + 50.0) is off


def test_the_clock_moving_back_gives_no_end_before_the_press() -> None:
    """Home Assistant's clock set back during a request: the end, the charge and the time to it
    never fall before the press."""
    state = charge_seen(RequestState(asked_at=T), T - 600.0)
    assert state.last == Last(T, T, Outcome.CHARGE_STARTED, T)
    assert duration_to_charge(state.last) == 0.0
    limit = at_limit(RequestState(asked_at=T), T - 600.0, charging=False, mapped=True)
    assert limit.last is not None
    assert limit.last.ended_at == T
    assert restored(RequestState(asked_at=T), T - 600.0).last == Last(T, T, Outcome.CUT_BY_STOP)
    assert duration_to_charge(Last(T, T, Outcome.CHARGE_STARTED, T - 5.0)) == 0.0


@pytest.mark.parametrize(
    ("reading", "run_start", "expected"),
    [
        (True, T - 60.0, True),
        (True, None, True),  # no history of it yet: the reading itself
        (True, T - STUCK_DRAW_S + 1.0, True),
        (True, T - STUCK_DRAW_S - 1.0, None),  # on past its 2-hour rule: stuck, not known
        (False, T - 3 * STUCK_DRAW_S, False),
        (None, T - 60.0, None),
    ],
)
def test_hot_water_active_within_its_2_hour_rule(
    reading: bool | None, run_start: float | None, expected: bool | None
) -> None:
    assert signal_now(reading, run_start, T) is expected


def test_the_state_stored_and_read_back() -> None:
    for state in (
        RequestState(),
        RequestState(asked_at=T),
        RequestState(last=Last(T, T + 70.0, Outcome.CHARGE_STARTED, T + 70.0)),
        RequestState(asked_at=T + 900.0, last=Last(T, T + LIMIT_S, Outcome.NO_CHARGE)),
    ):
        assert state_from_stored(state_to_stored(state)) == state


@pytest.mark.parametrize(
    "stored",
    [
        None,
        [],
        "on",
        {"asked_at": "soon"},
        {"asked_at": math.nan},
        {"asked_at": math.inf},
        {"asked_at": True},
        {"last": {"asked_at": T, "ended_at": T + 1.0, "outcome": "boiled"}},
        {"last": {"asked_at": T, "outcome": "no_charge"}},
        {"last": {"asked_at": T, "ended_at": "later", "outcome": "no_charge"}},
        {"last": {"asked_at": T, "ended_at": T + 1.0, "outcome": "no_charge", "charge_at": "x"}},
        {"last": {"asked_at": T, "ended_at": T + 1.0, "outcome": "charge_started"}},
        {"last": "no_charge"},
    ],
)
def test_a_store_that_cannot_be_read_is_nothing_on(stored: object) -> None:
    """Wrong types, NaN, a missing time or an outcome no version names: what cannot be read is
    no request on and no outcome — never a request turned on by a damaged store."""
    state = state_from_stored(stored)
    assert not state.on
    assert state.last is None


def test_a_last_outcome_with_a_readable_request_keeps_what_it_can() -> None:
    stored = {"asked_at": T, "last": {"asked_at": T - 1, "ended_at": "x", "outcome": "no_charge"}}
    state = state_from_stored(stored)
    assert state.asked_at == T
    assert state.last is None


def test_a_charge_time_only_with_a_started_charge() -> None:
    """Mixed up: a charge time stored beside another outcome is dropped."""
    stored = {"last": {"asked_at": T, "ended_at": T + 1.0, "outcome": "no_charge", "charge_at": T}}
    last = state_from_stored(stored).last
    assert last == Last(T, T + 1.0, Outcome.NO_CHARGE)


def test_the_last_outcome_as_the_page_reads_it() -> None:
    last = Last(T, T + 70.0, Outcome.CHARGE_STARTED, T + 70.0)
    assert last.view() == {
        "asked_at": T,
        "ended_at": T + 70.0,
        "outcome": "charge_started",
        "charge_at": T + 70.0,
    }
