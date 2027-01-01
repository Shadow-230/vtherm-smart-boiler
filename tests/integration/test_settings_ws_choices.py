"""W67, the page's save with ``offered``: which fields count as a list of ticks. A field whose
selector takes several but whose options are no list, and a field with no ``select`` at all, are
no list of ticks: a save naming them in ``offered`` leaves their answers as they are.

Written from the plan: only a select that takes several, with a list of options, is a list of
ticks; anything else is left as the page answered it (a selector then refuses what it must).
"""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import settings_ws


@pytest.mark.parametrize(
    "item",
    [
        {"name": "f", "selector": {"select": {"multiple": True, "options": "climate.a"}}},
        {"name": "f", "selector": {"select": {"multiple": True, "options": None}}},
        {"name": "f", "selector": {"select": {"multiple": True}}},
        {"name": "f", "selector": {"select": {"multiple": True, "options": {"a": 1}}}},
        {"name": "f", "selector": {"select": {"multiple": False, "options": ["a"]}}},
        {"name": "f", "selector": {"select": {"options": ["a"]}}},
        {"name": "f", "selector": {"select": "not a mapping"}},
        {"name": "f", "selector": {"entity": {"multiple": True}}},
        {"name": "f", "selector": "not a mapping"},
        {"name": "f", "selector": None},
        {"name": "f"},
    ],
    ids=repr,
)
def test_a_field_that_is_no_list_of_ticks_has_no_choices(item: dict[str, Any]) -> None:
    assert settings_ws._choices(item) is None


def test_a_select_that_takes_several_gives_its_choices_as_text() -> None:
    item = {
        "name": "f",
        "selector": {
            "select": {
                "multiple": True,
                "options": [{"value": "climate.a", "label": "A"}, "climate.b", 7],
            }
        },
    }
    assert settings_ws._choices(item) == ["climate.a", "climate.b", "7"]


@pytest.mark.parametrize(
    "selector",
    [
        {"select": {"multiple": True, "options": "climate.a"}},
        {"entity": {"multiple": True}},
        {"select": {"options": ["climate.a", "climate.b"]}},
    ],
    ids=repr,
)
def test_a_save_with_offered_leaves_the_answer_to_such_a_field_as_it_is(
    monkeypatch: pytest.MonkeyPatch, selector: dict[str, Any]
) -> None:
    fields = [{"name": "rooms", "selector": selector}]
    monkeypatch.setattr(settings_ws, "serialized_fields", lambda _schema: fields)
    monkeypatch.setattr(settings_ws, "form_values", lambda _schema: {"rooms": ["climate.a"]})
    answers = {"rooms": ["climate.b", "climate.gone"], "other": 1}
    found = settings_ws._with_fresh_choices(
        dict(answers), {"data_schema": object()}, {"rooms": ["climate.a", "climate.b"]}
    )
    assert found == answers
    shown = settings_ws._with_fresh_choices(
        dict(answers), {"data_schema": object()}, {"rooms": ["climate.a"]}, drop_gone=True
    )
    assert shown == answers
