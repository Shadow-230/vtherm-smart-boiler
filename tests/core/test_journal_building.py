"""W34 (``plan-w34-measured-values.md``, "The journal"): the reset of a measured building value and
its undo are entries of their own — ``building_reset`` and ``building_restored``: when, which value,
what it was, and who: a person, by the Home Assistant user's ID (never a name), or an automation
(no user). Written from the plan and the contract (``building_reset(at, parameter, value, user)``,
``building_restored(at, parameter, user)``, ``Entry.user``), not from the code.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.journal import (
    JOURNAL_DAYS,
    Entry,
    Kind,
    building_reset,
    building_restored,
    entry_from_stored,
    entry_to_stored,
    prune,
)

DAY = 86400.0
LOSS = "loss_coefficient"
THRESHOLD = "heating_threshold"
USER = "0123456789abcdef0123456789abcdef"
BUILDING_KINDS = (Kind.BUILDING_RESET, Kind.BUILDING_RESTORED)


def user_key(stored: dict) -> str:
    """The key the store keeps the user's ID under."""
    return next(key for key, value in stored.items() if value == USER)


def mentions(entry: Entry, parameter: str) -> bool:
    """The entry names its parameter: as its subject or among its reasons."""
    return entry.subject == parameter or parameter in entry.reasons


def test_the_two_kinds_are_of_their_own() -> None:
    assert Kind.BUILDING_RESET.value == "building_reset"
    assert Kind.BUILDING_RESTORED.value == "building_restored"
    assert len({kind.value for kind in Kind}) == len(list(Kind))


@pytest.mark.parametrize("parameter", [LOSS, THRESHOLD])
def test_a_reset_says_when_which_value_what_it_was_and_who(parameter: str) -> None:
    entry = building_reset(1000.0, parameter, 0.25, USER)
    assert entry.kind is Kind.BUILDING_RESET
    assert entry.at == 1000.0
    assert entry.value == 0.25
    assert entry.user == USER
    assert mentions(entry, parameter)


def test_a_reset_by_an_automation_has_no_user() -> None:
    entry = building_reset(1000.0, LOSS, 0.25, None)
    assert entry.user is None
    assert entry.kind is Kind.BUILDING_RESET


def test_a_reset_of_a_value_not_measured_yet_keeps_none_as_what_it_was() -> None:
    """The threshold may be reset while only the default stands, the loss while it is `unknown`:
    the entry says so, with no value."""
    entry = building_reset(1000.0, LOSS, None, USER)
    assert entry.value is None
    assert entry.kind is Kind.BUILDING_RESET


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_a_value_that_is_not_a_number_is_not_kept(value: float) -> None:
    """Negative: whatever the caller held, the journal never keeps a NaN or an endless value — it
    reads back as none, or the entry is left out."""
    entry = building_reset(1000.0, LOSS, value, USER)
    read = entry_from_stored(json.loads(json.dumps(entry_to_stored(entry))))
    if read is not None:
        assert read.value is None or math.isfinite(read.value)


@pytest.mark.parametrize("parameter", [LOSS, THRESHOLD])
def test_an_undo_says_when_which_value_and_who(parameter: str) -> None:
    entry = building_restored(2000.0, parameter, USER)
    assert entry.kind is Kind.BUILDING_RESTORED
    assert entry.at == 2000.0
    assert entry.user == USER
    assert mentions(entry, parameter)
    assert building_restored(2000.0, parameter, None).user is None


def test_the_two_values_and_the_two_kinds_are_told_apart() -> None:
    entries = [
        building_reset(1000.0, LOSS, 0.25, USER),
        building_reset(1000.0, THRESHOLD, 0.25, USER),
        building_restored(1000.0, LOSS, USER),
        building_restored(1000.0, THRESHOLD, USER),
    ]
    assert len({entry_to_stored(e).__repr__() for e in entries}) == 4


def test_an_entry_of_another_kind_has_no_user() -> None:
    assert Entry(1.0, Kind.STARTED).user is None


@pytest.mark.parametrize(
    "entry",
    [
        building_reset(1000.0, LOSS, 0.25, USER),
        building_reset(1000.0, THRESHOLD, 14.5, None),
        building_reset(1000.0, LOSS, None, USER),
        building_restored(2000.0, THRESHOLD, USER),
        building_restored(2000.0, LOSS, None),
    ],
    ids=[
        "reset_loss",
        "reset_threshold_automation",
        "reset_nothing",
        "undo_threshold",
        "undo_auto",
    ],
)
def test_an_entry_survives_the_store_and_json_with_its_user(entry: Entry) -> None:
    stored = entry_to_stored(entry)
    assert entry_from_stored(stored) == entry
    assert entry_from_stored(json.loads(json.dumps(stored))) == entry
    if entry.user is not None:
        assert entry.user in json.dumps(stored)


def test_an_entry_kept_before_the_user_was_has_none() -> None:
    """Stored by an earlier version of the journal: no user key — read as an automation's, the
    entry kept whole."""
    stored = entry_to_stored(building_reset(1000.0, LOSS, 0.25, USER))
    stored = {key: value for key, value in stored.items() if value != USER}
    read = entry_from_stored(stored)
    assert read is not None
    assert read.user is None
    assert read.kind is Kind.BUILDING_RESET


@pytest.mark.parametrize("bad", [7, 1.5, True, [], {}, [USER], math.nan, math.inf], ids=repr)
def test_a_stored_user_that_is_not_a_text_is_never_kept(bad: object) -> None:
    """Negative: an ID of the wrong type reads back as no user, or the entry is left out — never a
    crash and never a number, a flag or a list kept as the ID."""
    stored = entry_to_stored(building_restored(2000.0, LOSS, USER))
    stored[user_key(stored)] = bad
    read = entry_from_stored(stored)
    if read is not None:
        assert read.user is None


@pytest.mark.parametrize("kind", BUILDING_KINDS, ids=lambda kind: kind.value)
@pytest.mark.parametrize("key", ["value", "at"])
@pytest.mark.parametrize("bad", ["warm", math.nan, math.inf, -math.inf, True, [], {}], ids=repr)
def test_a_stored_building_entry_with_a_wrong_figure_never_crashes(
    kind: Kind, key: str, bad: object
) -> None:
    """Negative: read back without the value, or left out — never a crash and never a non-finite
    number, a flag or a text kept."""
    stored = entry_to_stored(Entry(1.0, kind, value=0.25, user=USER)) | {key: bad}
    entry = entry_from_stored(stored)
    if entry is None:
        return
    if key == "value":
        assert entry.value is None
    else:
        assert math.isfinite(entry.at)


def test_a_building_entry_is_pruned_like_any_other() -> None:
    old = building_reset(1.0, LOSS, 0.25, USER)
    kept = building_restored(JOURNAL_DAYS * DAY + 100.0, LOSS, USER)
    assert prune([old, kept], kept.at) == [kept]
    assert prune([replace(old, at=kept.at - DAY), kept], kept.at)[0].user == USER


def test_a_user_id_is_all_the_entry_holds_of_a_person() -> None:
    """The entry keeps the user's ID, never a name: no field of an entry holds a person's name,
    and the stored form carries the ID under one key only."""
    entry = building_reset(1000.0, LOSS, 0.25, USER)
    stored = entry_to_stored(entry)
    assert len([key for key, value in stored.items() if value == USER]) == 1
    assert not any("name" in key for key in stored)
