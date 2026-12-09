"""I22.2: the journal notes each hot-water request at the press, and its end — the outcome as its
cause, the press as ``since`` and the seconds to the charge's start as ``duration`` (none without
a charge)."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.hot_water_request import Last, Outcome
from custom_components.vtherm_smart_boiler.core.journal import (
    Entry,
    Kind,
    entry_from_stored,
    entry_to_stored,
    hot_water_request_ended,
    hot_water_requested,
)

T = 1_000_000.0


def test_the_press_is_journaled() -> None:
    entry = hot_water_requested(T)
    assert entry == Entry(T, Kind.HOT_WATER_REQUEST)
    assert entry_to_stored(entry) == {"at": T, "kind": "hot_water_request"}


def test_a_charge_that_started_is_journaled_with_the_time_to_it() -> None:
    entry = hot_water_request_ended(Last(T, T + 70.5, Outcome.CHARGE_STARTED, T + 70.5))
    assert entry == Entry(
        T + 70.5, Kind.HOT_WATER_REQUEST_END, cause="charge_started", since=T, duration=70.5
    )
    assert entry_to_stored(entry) == {
        "at": T + 70.5,
        "kind": "hot_water_request_end",
        "cause": "charge_started",
        "since": T,
        "duration": 70,
    }


@pytest.mark.parametrize("outcome", [Outcome.NO_CHARGE, Outcome.UNKNOWN, Outcome.CUT_BY_STOP])
def test_an_end_without_a_charge_has_no_duration(outcome: Outcome) -> None:
    entry = hot_water_request_ended(Last(T, T + 300.0, outcome))
    assert (entry.kind, entry.cause, entry.since, entry.duration) == (
        Kind.HOT_WATER_REQUEST_END,
        outcome.value,
        T,
        None,
    )
    assert "duration" not in entry_to_stored(entry)


def test_the_entries_read_back() -> None:
    for entry in (
        hot_water_requested(T),
        hot_water_request_ended(Last(T, T + 70.0, Outcome.CHARGE_STARTED, T + 70.0)),
        hot_water_request_ended(Last(T, T + 300.0, Outcome.NO_CHARGE)),
    ):
        assert entry_from_stored(entry_to_stored(entry)) == entry


def test_a_request_found_on_at_a_start_is_journaled_when_found() -> None:
    """A request the last run left on (Home Assistant cut off) ended by the limit at the latest;
    its end is journaled at the start that finds it, after the start's own entry, never before
    it in the journal's order."""
    last = Last(T, T + 300.0, Outcome.CUT_BY_STOP)
    entry = hot_water_request_ended(last, at=T + 7200.0)
    assert (entry.at, entry.cause, entry.since, entry.duration) == (
        T + 7200.0,
        "cut_by_stop",
        T,
        None,
    )
