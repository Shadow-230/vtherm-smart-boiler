"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``, W68.1): the counting of the reads
that failed in one run, pure, with no Home Assistant.

Written from the plan, not from the code. A row says where, never whose: the place's code, the
error's class, the plugin's own file and line, how often, the first and the last time. At most 50
rows; a place beyond them still counts and still reads as failing. The count never raises.
"""

from __future__ import annotations

import json
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.failed_reads import ROWS_MAX, FailedReads

ROW_KEYS = {"place", "error", "where", "count", "first", "last"}


def _row(reads: FailedReads, place: str) -> list[dict[str, Any]]:
    return [row for row in reads.told() if row["place"] == place]


# --- the count ---------------------------------------------------------------------------------


def test_nothing_failed_nothing_is_told() -> None:
    reads = FailedReads()
    assert reads.told() == []
    assert dict(reads.counts()) == {}
    assert reads.failing("journal") is False


def test_the_first_failure_of_a_place_is_the_first() -> None:
    reads = FailedReads()
    assert reads.failed("journal", "OSError", "journal.py:12", 100.0) is True
    assert reads.failing("journal") is True
    assert dict(reads.counts()) == {"journal": 1}
    assert reads.told() == [
        {
            "place": "journal",
            "error": "OSError",
            "where": "journal.py:12",
            "count": 1,
            "first": 100.0,
            "last": 100.0,
        }
    ]


def test_the_same_failure_again_is_not_the_first_and_keeps_one_row() -> None:
    reads = FailedReads()
    reads.failed("journal", "OSError", "journal.py:12", 100.0)
    assert reads.failed("journal", "OSError", "journal.py:12", 160.0) is False
    assert reads.failed("journal", "OSError", "journal.py:12", 220.0) is False
    [row] = reads.told()
    assert (row["count"], row["first"], row["last"]) == (3, 100.0, 220.0)
    assert dict(reads.counts()) == {"journal": 3}


def test_a_read_that_worked_makes_the_next_failure_the_first_again_and_keeps_the_count() -> None:
    reads = FailedReads()
    reads.failed("journal", "OSError", "journal.py:12", 100.0)
    reads.failed("journal", "OSError", "journal.py:12", 110.0)
    reads.worked("journal")
    assert reads.failing("journal") is False
    assert reads.failed("journal", "OSError", "journal.py:12", 500.0) is True
    assert reads.failing("journal") is True
    [row] = reads.told()  # the row is the history of the run, not of the last streak
    assert (row["count"], row["first"], row["last"]) == (3, 100.0, 500.0)
    assert dict(reads.counts()) == {"journal": 3}


def test_a_read_that_worked_where_nothing_failed_changes_nothing() -> None:
    reads = FailedReads()
    reads.worked("journal")
    reads.worked("")
    assert reads.told() == []
    assert reads.failing("journal") is False
    assert reads.failed("journal", "OSError", None, 1.0) is True


def test_two_errors_at_one_place_are_two_rows_and_only_the_first_is_first() -> None:
    reads = FailedReads()
    assert reads.failed("history", "OSError", "coordinator.py:10", 1.0) is True
    assert reads.failed("history", "KeyError", "coordinator.py:20", 2.0) is False
    assert reads.failed("history", "OSError", "coordinator.py:10", 3.0) is False
    rows = _row(reads, "history")
    assert sorted((row["error"], row["where"], row["count"]) for row in rows) == [
        ("KeyError", "coordinator.py:20", 1),
        ("OSError", "coordinator.py:10", 2),
    ]
    assert dict(reads.counts()) == {"history": 3}


def test_the_same_error_from_two_lines_is_two_rows() -> None:
    reads = FailedReads()
    reads.failed("journal", "ValueError", "a.py:1", 1.0)
    reads.failed("journal", "ValueError", "a.py:2", 2.0)
    reads.failed("journal", "ValueError", None, 3.0)
    assert len(reads.told()) == 3


def test_two_places_count_and_fail_apart() -> None:
    reads = FailedReads()
    assert reads.failed("journal", "OSError", None, 1.0) is True
    assert reads.failed("advice", "OSError", None, 2.0) is True
    reads.worked("journal")
    assert reads.failing("journal") is False
    assert reads.failing("advice") is True
    assert dict(reads.counts()) == {"journal": 1, "advice": 1}
    assert reads.failed("advice", "OSError", None, 3.0) is False


def test_the_rows_come_by_place() -> None:
    reads = FailedReads()
    for place in ("stored_data", "advice", "journal", "history"):
        reads.failed(place, "OSError", None, 1.0)
    assert [row["place"] for row in reads.told()] == ["advice", "history", "journal", "stored_data"]


def test_the_counts_and_the_rows_are_copies() -> None:
    reads = FailedReads()
    reads.failed("journal", "OSError", "journal.py:1", 1.0)
    told = reads.told()
    told[0]["count"] = 99
    told.append({"place": "made up"})
    counts = dict(reads.counts())
    counts["journal"] = 99
    assert reads.told()[0]["count"] == 1
    assert len(reads.told()) == 1
    assert dict(reads.counts()) == {"journal": 1}


# --- a count the log does not tell ---------------------------------------------------------------


def test_a_count_kept_from_the_log_leaves_the_next_error_of_the_place_first_in_the_log() -> None:
    reads = FailedReads()
    # A caller with a rule of its own for the log: it counts, the log has told nothing.
    assert reads.failed("interface_restarts", "OSError", "a.py:1", 1.0, to_log=False) is True
    assert reads.failing("interface_restarts") is True
    assert dict(reads.counts()) == {"interface_restarts": 1}
    # Another error at the place is still the first the log is to tell.
    assert reads.failed("interface_restarts", "KeyError", "b.py:2", 2.0, to_log=True) is True
    assert reads.failed("interface_restarts", "KeyError", "b.py:2", 3.0, to_log=True) is False
    assert dict(reads.counts()) == {"interface_restarts": 3}
    assert len(_row(reads, "interface_restarts")) == 2


def test_counts_kept_from_the_log_are_all_first_until_the_log_tells_one() -> None:
    reads = FailedReads()
    assert reads.failed("p", "OSError", None, 1.0, to_log=False) is True
    assert reads.failed("p", "OSError", None, 2.0, to_log=False) is True
    assert reads.failed("p", "OSError", None, 3.0, to_log=True) is True
    assert reads.failed("p", "OSError", None, 4.0, to_log=False) is False
    assert reads.failed("p", "OSError", None, 5.0, to_log=True) is False
    assert dict(reads.counts()) == {"p": 5}


def test_a_logged_failure_keeps_the_next_one_out_of_the_log_as_before() -> None:
    reads = FailedReads()
    assert reads.failed("p", "OSError", None, 1.0) is True  # to_log is the default
    assert reads.failed("p", "KeyError", None, 2.0) is False
    assert reads.failed("p", "KeyError", None, 3.0, to_log=True) is False


def test_a_read_that_worked_resets_the_log_as_well_as_the_failing() -> None:
    reads = FailedReads()
    reads.failed("p", "OSError", None, 1.0, to_log=False)
    reads.failed("p", "OSError", None, 2.0, to_log=True)
    reads.worked("p")
    assert reads.failing("p") is False
    assert reads.failed("p", "OSError", None, 3.0, to_log=True) is True  # told again
    reads.worked("p")
    assert reads.failed("p", "OSError", None, 4.0, to_log=False) is True
    assert reads.failed("p", "OSError", None, 5.0, to_log=True) is True  # a kept count told none


@pytest.mark.parametrize("to_log", [True, False])
def test_failing_is_true_after_a_count_either_way(to_log: bool) -> None:
    reads = FailedReads()
    assert reads.failing("p") is False
    reads.failed("p", "OSError", None, 1.0, to_log=to_log)
    assert reads.failing("p") is True
    assert dict(reads.counts()) == {"p": 1}


def test_a_count_kept_from_the_log_at_a_place_beyond_the_rows_still_reads_as_failing() -> None:
    reads = FailedReads()
    for number in range(ROWS_MAX):
        reads.failed(f"place_{number:02d}", "OSError", None, float(number))
    assert reads.failed("late", "OSError", None, 99.0, to_log=False) is True
    assert reads.failing("late") is True
    assert "late" not in {row["place"] for row in reads.told()}
    assert reads.failed("late", "OSError", None, 100.0, to_log=True) is True
    assert reads.failed("late", "OSError", None, 101.0, to_log=True) is False


# --- what is told ------------------------------------------------------------------------------


def test_what_is_told_is_plain_json_and_holds_only_the_plans_keys() -> None:
    reads = FailedReads()
    reads.failed("journal", "OSError", "journal.py:12", 100.0)
    reads.failed("advice", "KeyError", None, 101.5)
    told = reads.told()
    for row in told:
        assert set(row) == ROW_KEYS
        assert isinstance(row["place"], str)
        assert isinstance(row["error"], str)
        assert row["where"] is None or isinstance(row["where"], str)
        assert type(row["count"]) is int
        assert all(isinstance(row[at], float) for at in ("first", "last"))
    assert json.loads(json.dumps(told, allow_nan=False)) == told


# --- the rows' limit ---------------------------------------------------------------------------


def test_the_limit_is_50_rows() -> None:
    assert ROWS_MAX == 50


def test_a_51st_place_has_no_row_but_still_counts_and_reads_as_failing() -> None:
    reads = FailedReads()
    for number in range(ROWS_MAX):
        reads.failed(f"place_{number:02d}", "OSError", None, float(number))
    assert len(reads.told()) == ROWS_MAX
    assert reads.failed("one_too_many", "OSError", None, 99.0) is True  # it is the first there
    assert len(reads.told()) == ROWS_MAX
    assert "one_too_many" not in {row["place"] for row in reads.told()}
    assert reads.failing("one_too_many") is True
    assert dict(reads.counts())["one_too_many"] == 1
    assert reads.failed("one_too_many", "OSError", None, 100.0) is False
    assert dict(reads.counts())["one_too_many"] == 2
    reads.worked("one_too_many")
    assert reads.failing("one_too_many") is False
    assert reads.failed("one_too_many", "OSError", None, 101.0) is True


def test_the_first_rows_are_the_ones_kept() -> None:
    reads = FailedReads()
    for number in range(ROWS_MAX + 5):
        reads.failed(f"place_{number:02d}", "OSError", None, float(number))
    kept = {row["place"] for row in reads.told()}
    assert kept == {f"place_{number:02d}" for number in range(ROWS_MAX)}


def test_a_row_kept_goes_on_counting_when_the_rows_are_full() -> None:
    reads = FailedReads()
    for number in range(ROWS_MAX):
        reads.failed(f"place_{number:02d}", "OSError", None, float(number))
    reads.failed("place_00", "OSError", None, 200.0)
    [row] = _row(reads, "place_00")
    assert (row["count"], row["last"]) == (2, 200.0)


def test_a_new_error_at_a_place_when_the_rows_are_full_has_no_row_and_the_place_counts() -> None:
    reads = FailedReads()
    for number in range(ROWS_MAX):
        reads.failed(f"place_{number:02d}", "OSError", None, float(number))
    assert reads.failed("place_00", "KeyError", "x.py:1", 300.0) is False
    assert len(reads.told()) == ROWS_MAX
    assert dict(reads.counts())["place_00"] == 2
    assert reads.failing("place_00") is True


# --- wrong input -------------------------------------------------------------------------------


@pytest.mark.parametrize("moment", [math.nan, math.inf, -math.inf, -5.0, 0.0, 1e300], ids=str)
def test_a_time_that_cannot_be_right_never_crashes_the_count(moment: float) -> None:
    reads = FailedReads()
    assert reads.failed("journal", "OSError", None, moment) is True
    assert reads.failed("journal", "OSError", None, moment) is False
    assert dict(reads.counts()) == {"journal": 2}
    [row] = reads.told()
    assert row["count"] == 2
    assert set(row) == ROW_KEYS


def test_a_time_that_goes_back_never_crashes_and_does_not_lose_the_count() -> None:
    reads = FailedReads()
    reads.failed("journal", "OSError", None, 500.0)
    reads.failed("journal", "OSError", None, 100.0)  # the clock was set back
    reads.failed("journal", "OSError", None, math.nan)
    [row] = reads.told()
    assert row["count"] == 3
    assert row["first"] == 500.0  # the first time seen is the first told


def test_a_place_or_error_of_any_text_is_kept_as_it_is_and_nothing_crashes() -> None:
    reads = FailedReads()
    for place, error, where in [
        ("", "", ""),
        ("a place with spaces", "Weird-Error", "no/such file.py:0"),
        ("x" * 5000, "y" * 5000, None),
        ("ünïcode", "Ünï", "ü.py:1"),
    ]:
        assert reads.failed(place, error, where, 1.0) is True
    assert len(reads.told()) == 4
    json.dumps(reads.told(), allow_nan=False)
