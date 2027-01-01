"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``, "Texts") as W67 changed it
(``docs/en/development/plans/plan-w67-limits-near-freezing.md``): the words of a room too small to
heat alone, English and Polish. The list's field and its words moved to the tab "Rooms and limits"
(``test_room_limits_texts.py`` has them); the tick near freezing is gone, with its words. What is
left here: the refusal, the code in every list that names the limit's reasons, and that nothing of
the tick remains in any text.

Written from the plan, not from the code. Parity of keys and placeholders is
``test_translations.py``'s; the page's words are checked by its own tests.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

TRANSLATIONS = (
    Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler/translations"
)
LANGUAGES = ("en", "pl")
FLOWS = ("config", "options")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
LIST, TICK = "valve_guard_small_rooms", "valve_guard_small_frost"
CODE = "small_rooms_wait"

REFUSED = {
    "en": "Leave out at least one room that tells how far its valves are open: otherwise heating"
    " would never start.",
    "pl": "Zostaw poza listą co najmniej jeden pokój, który podaje otwarcie zaworów: inaczej"
    " grzanie nigdy by nie ruszyło.",
}
WAITS = {
    "en": "A room too small to heat alone waits for other rooms",
    "pl": "Pokój za mały na samodzielne grzanie czeka na inne",
}


def texts(language: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(
        (TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8")
    )
    return found


def lists_with(node: Any, key: str, path: str = "") -> dict[str, dict[str, Any]]:
    """Every list of states under ``node`` that has ``key``, by where it sits."""
    found: dict[str, dict[str, Any]] = {}
    if isinstance(node, dict):
        if isinstance(node.get(key), str):
            found[path] = node
        for name, child in node.items():
            found |= lists_with(child, key, f"{path}.{name}")
    return found


def strings(node: Any, path: str = "") -> dict[str, str]:
    found: dict[str, str] = {}
    if isinstance(node, str):
        found[path] = node
    elif isinstance(node, dict):
        for name, child in node.items():
            found |= strings(child, f"{path}.{name}")
    return found


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_refusal_says_what_to_do(language: str, flow: str) -> None:
    assert texts(language)[flow]["error"]["valve_guard_small_rooms_never"] == REFUSED[language]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_list_that_names_the_limits_reason_names_the_small_rooms(language: str) -> None:
    """A list left out would show a raw code: the control's reasons and the three sensors."""
    entity = texts(language)["entity"]
    places = lists_with(entity, "valves_too_closed")
    assert len(places) >= 4, sorted(places)
    for where, states in places.items():
        assert states.get(CODE) == WAITS[language], where
    assert set(lists_with(entity, CODE)) == set(places)


@pytest.mark.parametrize("language", LANGUAGES)
def test_nothing_of_the_tick_near_freezing_is_left_in_any_text(language: str) -> None:
    """The owner, 2027-01-01: one switch for each room in the new tab instead. Neither its key,
    its two placeholders, nor its label is left in the translations or in the page's words."""
    for where, text in strings(texts(language)).items():
        assert TICK not in where, where
        assert not {"small_frost", "small_release"} & set(PLACEHOLDER.findall(text)), where
        assert "Ignore the mark near freezing" not in text, where
        assert "Ignoruj oznaczenie blisko zamarzania" not in text, where
    page = json.loads(
        (TRANSLATIONS.parent / "frontend/translations" / f"{language}.json").read_text(
            encoding="utf-8"
        )
    )
    for where, text in strings(page).items():
        assert "Ignore the mark near freezing" not in text, where
        assert "Ignoruj oznaczenie blisko zamarzania" not in text, where


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_small_rooms_own_field_is_in_the_tab_and_no_longer_in_control_mode(
    language: str,
) -> None:
    options = texts(language)["options"]["step"]
    assert LIST in options["room_limits"]["data"]
    assert LIST in options["room_limits"]["data_description"]
    assert LIST not in options["mode"]["data"]
    assert LIST not in options["mode"]["data_description"]
