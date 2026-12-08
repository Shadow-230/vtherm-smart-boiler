"""I22.4: what the removed built-in "heat now" still owes — the first start of the new version
puts a hot-water setpoint the old run left raised back once, where the user's entity still shows
it raised, and checks it against the boiler's confirmed setpoint; otherwise a repair names the
value to set by hand."""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.heat_now_return import (
    CONFIRM_WAIT_S,
    ISSUE_AFTER_S,
    RETURN_TRIES,
    TOLERANCE_K,
    Owed,
    Step,
    back,
    owed_to_stored,
    read_owed,
    step,
)

RECORD = {
    "entity_id": "number.dhw_setpoint",
    "original": 55.0,
    "raised": 61.0,
    "original_c": 55.0,
    "raised_c": 61.0,
    "unit": "°C",
    "started_at": 1_000_000.0,
    "tries": 1,
}
OWED = Owed("number.dhw_setpoint", 55.0, 61.0, 55.0, 61.0, "°C", tries=1)


def test_the_old_runs_values() -> None:
    """The old run's own: 0.5 K and 2 minutes to confirm, 3 tries in all; its issue after 5
    minutes."""
    assert (TOLERANCE_K, CONFIRM_WAIT_S, RETURN_TRIES, ISSUE_AFTER_S) == (0.5, 120.0, 3, 300.0)


def test_the_record_read_and_stored_back() -> None:
    owed, readable = read_owed({"runs": [1.0], "pending": RECORD, "ended_at": None})
    assert (owed, readable) == (OWED, True)
    stored = owed_to_stored(OWED)
    assert read_owed({"pending": stored}) == (OWED, True)
    written = read_owed({"pending": {**stored, "written": True}})[0]
    assert written is not None
    assert written.written
    assert read_owed({"pending": owed_to_stored(written)})[0] == written
    # Not a flag: counted as made — nothing more is written, the repair names the value.
    unsure = read_owed({"pending": {**stored, "written": "yes"}})[0]
    assert unsure is not None
    assert unsure.written


@pytest.mark.parametrize("data", [{"runs": [], "pending": None}, {"runs": []}, {}])
def test_a_store_that_owes_nothing(data: object) -> None:
    assert read_owed(data) == (None, True)


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        "pending",
        {"pending": "number.dhw_setpoint"},
        {"pending": {**RECORD, "entity_id": ""}},
        {"pending": {**RECORD, "entity_id": 5}},
        {"pending": {**RECORD, "original": "fifty-five"}},
        {"pending": {**RECORD, "raised_c": math.nan}},
        {"pending": {**RECORD, "original_c": math.inf}},
        {"pending": {**RECORD, "original": True}},
        {"pending": {k: v for k, v in RECORD.items() if k != "raised"}},
    ],
)
def test_a_store_that_cannot_be_read(data: object) -> None:
    """Wrong types, NaN, a missing value: nothing can be put back from it — it cannot be read."""
    assert read_owed(data) == (None, False)


@pytest.mark.parametrize(
    ("tries", "expected"), [(None, 0), (-2, 0), ("x", 0), (math.nan, 0), (2.0, 2), (7, 7)]
)
def test_a_record_without_a_readable_count_starts_from_none(tries: object, expected: int) -> None:
    """0.2.3-beta.2's records have no count; one that cannot be read counts none."""
    owed, readable = read_owed({"pending": {**RECORD, "tries": tries}})
    assert readable
    assert owed is not None
    assert owed.tries == expected


def test_a_unit_that_is_no_text_is_not_known() -> None:
    owed = read_owed({"pending": {**RECORD, "unit": 5}})[0]
    assert owed is not None
    assert owed.unit is None


@pytest.mark.parametrize(
    ("control", "confirmed", "expected"),
    [
        (61.0, 61.0, Step.WRITE),  # still raised: put back once
        (61.2, None, Step.WRITE),  # within 0.5 K; the boiler's not known
        (55.0, 61.0, Step.WRITE),  # the entity shows it back, the boiler still holds the raise
        (55.0, 55.0, Step.DONE),
        (55.4, None, Step.DONE),
        (48.0, 61.0, Step.LEFT),  # the user set another value since: left as set
        (None, 61.0, Step.WAIT),  # the entity away: looked at again when it comes back
        (None, None, Step.WAIT),
    ],
)
def test_what_a_start_does_with_what_it_finds(
    control: float | None, confirmed: float | None, expected: Step
) -> None:
    assert step(control, confirmed, OWED) is expected


def test_no_write_left_names_the_value() -> None:
    """The one write made — at this version's first start — or the old run's 3 tries spent:
    nothing more is written; the repair names the value."""
    written = Owed("number.dhw_setpoint", 55.0, 61.0, 55.0, 61.0, "°C", tries=1, written=True)
    spent = Owed("number.dhw_setpoint", 55.0, 61.0, 55.0, 61.0, "°C", tries=RETURN_TRIES)
    for owed in (written, spent):
        assert step(61.0, 61.0, owed) is Step.NAME
        assert step(55.0, 61.0, owed) is Step.NAME
        assert step(55.0, 55.0, owed) is Step.DONE  # seen back: nothing owed any more
        assert step(48.0, 48.0, owed) is Step.LEFT
        assert step(None, 61.0, owed) is Step.WAIT


@pytest.mark.parametrize(
    ("control", "confirmed", "mapped", "expected"),
    [
        (55.0, 55.2, True, True),
        (55.0, 61.0, True, False),  # the boiler has not taken it
        (55.0, None, True, False),  # the boiler's confirmation not known
        (55.0, None, False, True),  # no confirmed setpoint picked: the entity tells
        (61.0, None, False, False),
        (None, None, False, False),
    ],
)
def test_back_is_the_boilers_confirmation(
    control: float | None, confirmed: float | None, mapped: bool, expected: bool
) -> None:
    assert back(control, confirmed, 55.0, confirmed_mapped=mapped) is expected
