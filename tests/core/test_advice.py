"""I24 (the owner's decisions of 2026-12-08): the advice repair issues an entry raised, as its
store keeps them — each record read back is checked, the others kept; a store that cannot be
read gives none, and the analyses decide again."""

from __future__ import annotations

import json
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.advice import (
    MAX_ADVICE,
    MAX_TEXT,
    Advice,
    AdviceKind,
    advice_issue_id,
    advice_key_of,
    read_advice,
    retired_issue_ids,
    stored_advice,
)

ENTRY = "01JENTRY"
KINDS = {
    "room_cannot_call": AdviceKind(frozenset({"room_cannot_call"}), subjects=True),
    "lowest_water_suggestion": AdviceKind(
        frozenset({"lowest_water_suggestion", "lowest_water_suggestion_boiler"})
    ),
    "outdoor_sensor_indoor": AdviceKind(frozenset({"outdoor_sensor_indoor"})),
    "outdoor_sensor_indoor_weather": AdviceKind(frozenset({"outdoor_sensor_indoor_weather"})),
    "vt_thermostats_not_counted": AdviceKind(
        frozenset({"vt_thermostats_not_counted"}), fixable=True
    ),
}
ROOM = Advice(
    "room_cannot_call",
    "room_cannot_call",
    {"room": "Bath", "waited": "3.5 h"},
    subject="abc123",
    state={"zone": "climate.bath", "waiting_s": 12600.0, "power_w": 300.0, "devices": 1},
)
LOWEST = Advice("lowest_water_suggestion", "lowest_water_suggestion_boiler", {"value": "38 °C"})


def record(**changed: Any) -> dict[str, Any]:
    """One stored record of ``ROOM``, with ``changed`` over it (``None``: the field left out)."""
    found: dict[str, Any] = stored_advice([ROOM])["issues"][0]
    for name, value in changed.items():
        if value is None:
            found.pop(name, None)
        else:
            found[name] = value
    return found


def test_an_issue_id_carries_its_subject() -> None:
    """One issue per entry, or one per room or circuit: the subject at the end."""
    assert advice_issue_id("dhw_split_suspect", ENTRY) == f"dhw_split_suspect_{ENTRY}"
    assert ROOM.issue_id(ENTRY) == f"room_cannot_call_{ENTRY}_abc123"


def test_the_kind_of_an_issue_id_is_found_for_its_entry_only() -> None:
    """The longest kind first: ``outdoor_sensor_indoor_weather`` is not taken for
    ``outdoor_sensor_indoor``; another entry's issue, or no kind's, gives none."""
    keys = list(KINDS)
    assert advice_key_of(f"outdoor_sensor_indoor_{ENTRY}", ENTRY, keys) == "outdoor_sensor_indoor"
    assert (
        advice_key_of(f"outdoor_sensor_indoor_weather_{ENTRY}", ENTRY, keys)
        == "outdoor_sensor_indoor_weather"
    )
    assert advice_key_of(ROOM.issue_id(ENTRY), ENTRY, keys) == "room_cannot_call"
    assert advice_key_of("room_cannot_call_OTHER_abc123", ENTRY, keys) is None
    assert advice_key_of(f"room_cannot_call_{ENTRY}x", ENTRY, keys) is None
    assert advice_key_of(f"hand_back_owed_{ENTRY}", ENTRY, keys) is None


def test_the_one_issue_for_all_of_a_kind_by_subject_is_retired() -> None:
    """I24.3: a kind now raised per room or circuit had one issue for all before — its ID
    without a subject goes once at the update, with the old shapes named."""
    assert retired_issue_ids(ENTRY, KINDS, ("rooms_cannot_call",)) == {
        f"room_cannot_call_{ENTRY}",
        f"rooms_cannot_call_{ENTRY}",
    }


def test_what_is_stored_reads_back_the_same_through_json() -> None:
    """The store's text, as Home Assistant writes it: every field back as it was."""
    stored = json.loads(json.dumps(stored_advice([ROOM, LOWEST])))
    assert read_advice(stored, KINDS) == (ROOM, LOWEST)


@pytest.mark.parametrize(
    "data",
    [None, [], "issues", 3, {}, {"issues": None}, {"issues": {"a": 1}}, {"issues": "x"}],
    ids=["missing", "a_list", "text", "number", "empty", "none", "a_mapping", "text_list"],
)
def test_a_store_that_is_not_a_list_of_records_gives_none(data: object) -> None:
    assert read_advice(data, KINDS) == ()


@pytest.mark.parametrize(
    "changed",
    [
        {"key": "no_such_kind"},
        {"key": 3},
        {"key": None},
        {"translation_key": "lowest_water_suggestion"},  # not a text of its kind
        {"translation_key": None},
        {"subject": ""},
        {"subject": 7},
        {"subject": "x" * (MAX_TEXT + 1)},
        {"placeholders": ["room", "Bath"]},
        {"placeholders": {"room": 3}},
        {"placeholders": {"": "Bath"}},
        {"placeholders": {"room": "x" * (MAX_TEXT + 1)}},
        {"state": "zone"},
        {"state": {3: "zone"}},
        {"fixable": "yes"},
        {"fixable": 1},
    ],
    ids=lambda changed: "-".join(f"{k}={str(v)[:12]}" for k, v in changed.items()),
)
def test_a_wrong_record_is_left_out_and_the_others_kept(changed: dict[str, Any]) -> None:
    """Wrong type, a kind or text not known, a text too long: that record is left out; the one
    beside it is kept."""
    stored = {"issues": [record(**changed), stored_advice([LOWEST])["issues"][0]]}
    assert read_advice(stored, KINDS) == (LOWEST,)


def test_a_record_not_a_mapping_is_left_out() -> None:
    stored = {"issues": ["room_cannot_call", None, 3, stored_advice([LOWEST])["issues"][0]]}
    assert read_advice(stored, KINDS) == (LOWEST,)


def test_a_kind_by_subject_needs_its_subject_and_another_none() -> None:
    """Mixed up: a room's issue without its room, or a one-issue kind with a subject, is left
    out."""
    without = record(subject=None)
    with_subject = {**stored_advice([LOWEST])["issues"][0], "subject": "abc"}
    assert read_advice({"issues": [without, with_subject]}, KINDS) == ()


def test_a_fixable_kind_is_read_back_fixable_whatever_was_stored() -> None:
    """Whether an issue has a fix flow is its kind's, not the store's."""
    stored = Advice("vt_thermostats_not_counted", "vt_thermostats_not_counted", {"zones": "x"})
    found = read_advice(stored_advice([stored]), KINDS)
    assert [advice.fixable for advice in found] == [True]
    unfixable = {**stored_advice([ROOM])["issues"][0], "fixable": True}
    assert [advice.fixable for advice in read_advice({"issues": [unfixable]}, KINDS)] == [False]


def test_missing_placeholders_and_state_read_as_empty() -> None:
    found = read_advice({"issues": [record(placeholders=None, state=None, fixable=None)]}, KINDS)
    assert found == (Advice(ROOM.key, ROOM.translation_key, {}, ROOM.subject, {}),)


def test_two_records_of_one_issue_keep_the_first() -> None:
    """Duplicated: two records of one kind and subject — the first one stands."""
    later = Advice(ROOM.key, ROOM.translation_key, {"room": "Hall"}, ROOM.subject)
    assert read_advice(stored_advice([ROOM, later]), KINDS) == (ROOM,)


def test_two_rooms_are_two_records() -> None:
    other = Advice(ROOM.key, ROOM.translation_key, {"room": "Bath"}, "def456")
    assert read_advice(stored_advice([ROOM, other]), KINDS) == (ROOM, other)


def test_no_more_than_the_bound_is_read() -> None:
    """A store grown without end — a hand edit, a bug — gives at most ``MAX_ADVICE``."""
    many = [
        Advice(ROOM.key, ROOM.translation_key, {}, f"room{index}")
        for index in range(MAX_ADVICE + 5)
    ]
    found = read_advice(stored_advice(many), KINDS)
    assert len(found) == MAX_ADVICE
    assert found[0].subject == "room0"


def test_a_state_holding_odd_numbers_is_kept_for_its_rule_to_judge() -> None:
    """The state is the rule's to read: a value Home Assistant's JSON wrote as null (NaN, say)
    comes back as it was written; each rule checks its values itself."""
    odd = Advice(ROOM.key, ROOM.translation_key, {}, ROOM.subject, {"waiting_s": None})
    assert read_advice(stored_advice([odd]), KINDS) == (odd,)
