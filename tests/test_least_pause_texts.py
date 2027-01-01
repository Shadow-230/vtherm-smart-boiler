"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", "The texts"; the
contract ``research/2026-12-31-plan-w61/contract-pause.md``, B): the labels and descriptions of the
least pause's two fields as the plan words them, in English and Polish, in the setup flow and the
options flow alike; none over 240 characters; the refusal's text and the repair issue of a stored
pause that cannot be used, with their placeholders; the states' texts of ``least_pause`` wherever
``valves_too_closed`` has one. Parity of keys and placeholders is ``test_translations.py``'s.

Written from the plan and the contract, not from the code. The tick's texts are the plan's, word
for word; the length's the contract gives in substance: that it counts from the end of heating,
that a tank and frost calls wait too, and that longer means fewer starts and rooms that wait
longer.
"""

# ruff: noqa: E501
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

TRANSLATIONS = (
    Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler/translations"
)
LANGUAGES = ("en.json", "pl.json")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
LIMIT = 240
FLOWS = ("config", "options")

TICK = (
    "Least pause after heating",
    "After heating stops the boiler waits this long. For boilers that start often, with relays or"
    " floor heating. Rooms wait longer, in frost too; fan convectors cool in minutes.",
    "Najkrótsza przerwa po grzaniu",
    "Po zatrzymaniu grzania kocioł czeka tyle minut. Dla kotłów, które często startują, przy"
    " przekaźnikach lub podłogówce. Pokoje czekają dłużej, także w mróz; klimakonwektory stygną w"
    " parę minut.",
)
LENGTH_LABELS = {"en.json": "How long the pause lasts", "pl.json": "Długość przerwy"}


def texts(language: str) -> dict[str, Any]:
    return json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))


def step_of(language: str, flow: str, step: str) -> dict[str, Any]:
    return texts(language)[flow]["step"][step]


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_ticks_texts_are_the_plans(language: str, flow: str) -> None:
    label, description = (TICK[0], TICK[1]) if language == "en.json" else (TICK[2], TICK[3])
    found = step_of(language, flow, "mode")
    assert found["data"]["least_pause"] == label
    assert found["data_description"]["least_pause"] == description


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_lengths_label_is_the_contracts(language: str, flow: str) -> None:
    found = step_of(language, flow, "mode")
    assert found["data"]["least_pause_min"] == LENGTH_LABELS[language]


@pytest.mark.parametrize("flow", FLOWS)
def test_the_lengths_description_says_what_the_contract_asks_for(flow: str) -> None:
    """It counts from the end of heating; a tank and frost calls wait too; longer means fewer
    starts and rooms that wait longer; the bounds."""
    text = step_of("en.json", flow, "mode")["data_description"]["least_pause_min"].lower()
    assert "heating stops" in text or "end of heating" in text
    assert "tank" in text
    assert "frost" in text
    assert "fewer starts" in text
    assert "wait" in text
    assert "3" in text
    assert "10" in text


@pytest.mark.parametrize("flow", FLOWS)
def test_the_lengths_description_in_polish_is_another_text_not_the_english_one(flow: str) -> None:
    english = step_of("en.json", flow, "mode")["data_description"]["least_pause_min"]
    polish = step_of("pl.json", flow, "mode")["data_description"]["least_pause_min"]
    assert polish.strip()
    assert polish != english
    assert not PLACEHOLDER.findall(polish)
    assert re.search(r"[ąćęłńóśźż]", polish), polish  # Polish, not a copy of the English


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("field", ["least_pause", "least_pause_min"])
@pytest.mark.parametrize("language", LANGUAGES)
def test_a_field_is_not_left_without_its_label_or_description_and_fits_the_limit(
    language: str, field: str, flow: str
) -> None:
    found = step_of(language, flow, "mode")
    label, description = str(found["data"][field]), str(found["data_description"][field])
    assert label.strip()
    assert description.strip()
    assert len(description) <= LIMIT, (flow, field, len(description))
    assert len(label) <= 80
    assert not PLACEHOLDER.findall(description), "a stray {…} would be shown as it is"
    assert not PLACEHOLDER.findall(label)


def test_the_setup_and_the_options_say_the_same_of_each_field() -> None:
    for language in LANGUAGES:
        for field in ("least_pause", "least_pause_min"):
            setup = step_of(language, "config", "mode")
            options = step_of(language, "options", "mode")
            assert setup["data"][field] == options["data"][field], (language, field)
            assert setup["data_description"][field] == options["data_description"][field]


# --- the refusal and the repair issue -----------------------------------------------------------------


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_refusal_has_a_text_with_the_two_bounds(language: str, flow: str) -> None:
    text = texts(language)[flow]["error"]["least_pause_out_of_range"]
    assert text.strip()
    assert set(PLACEHOLDER.findall(text)) == {"pause_min", "pause_max"}


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_unusable_stored_pause_has_a_repair_text(language: str) -> None:
    """The issue ``least_pause_invalid``: a title and a text, none empty, the text naming what is
    stored — the switch and the minutes — and not fixable by a flow: the user corrects them in the
    settings."""
    issue = texts(language)["issues"]["least_pause_invalid"]
    assert issue["title"].strip()
    assert issue["description"].strip()
    assert "fix_flow" not in issue
    assert not PLACEHOLDER.findall(issue["title"])
    assert set(PLACEHOLDER.findall(issue["description"])) == {"switch", "minutes"}


def test_the_repair_text_is_polish_in_polish() -> None:
    english = texts("en.json")["issues"]["least_pause_invalid"]
    polish = texts("pl.json")["issues"]["least_pause_invalid"]
    assert polish["title"] != english["title"]
    assert polish["description"] != english["description"]


# --- the states -------------------------------------------------------------------------------------


def _lists_with(node: Any, key: str, path: str = "") -> list[tuple[str, dict[str, Any]]]:
    """Every dict under ``node`` that has ``key``, with where it sits."""
    found: list[tuple[str, dict[str, Any]]] = []
    if isinstance(node, dict):
        if key in node and isinstance(node[key], str):
            found.append((path, node))
        for name, child in node.items():
            found.extend(_lists_with(child, key, f"{path}.{name}"))
    return found


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_list_of_states_that_has_valves_too_closed_has_least_pause(language: str) -> None:
    """Control state, Heat call, Gives no heat and Heating held's ``reason``: each names the
    pause wherever it names the limit."""
    places = _lists_with(texts(language)["entity"], "valves_too_closed")
    assert len(places) >= 4, [where for where, _ in places]
    for where, states in places:
        assert states.get("least_pause", "").strip(), (language, where)
        assert not PLACEHOLDER.findall(states["least_pause"]), (language, where)
        assert states["least_pause"] != states["valves_too_closed"], (language, where)


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_list_of_causes_that_has_the_limits_has_the_pauses(language: str) -> None:
    """Frequent starts: the cause ``pauses`` has its short text and its advice wherever the limit's
    ``holds`` has one, so no raw key is shown."""
    places = _lists_with(texts(language)["entity"], "holds")
    assert len(places) >= 2, [where for where, _ in places]
    for where, states in places:
        assert states.get("pauses", "").strip(), (language, where)
        assert states["pauses"] != states["holds"], (language, where)


def test_the_pauses_state_text_is_the_contracts_in_english() -> None:
    """ "Least pause after heating: the boiler waits", in the style of its neighbours."""
    places = _lists_with(texts("en.json")["entity"], "valves_too_closed")
    spoken = {states["least_pause"] for _where, states in places}
    assert "Least pause after heating: the boiler waits" in spoken
    for text in spoken:
        assert "least pause" in text.lower()


def test_the_pauses_state_texts_in_polish_are_not_english() -> None:
    english = {
        where: states["least_pause"]
        for where, states in _lists_with(texts("en.json")["entity"], "valves_too_closed")
    }
    polish = {
        where: states["least_pause"]
        for where, states in _lists_with(texts("pl.json")["entity"], "valves_too_closed")
    }
    assert english.keys() == polish.keys()
    for where, text in polish.items():
        assert text != english[where], where
        assert "least pause" not in text.lower(), where


def test_the_same_places_hold_both_languages_least_pause_keys() -> None:
    """Where one language tells the pause, the other does too: no place is left with a raw key."""
    english = {where for where, s in _lists_with(texts("en.json")["entity"], "least_pause")}
    polish = {where for where, s in _lists_with(texts("pl.json")["entity"], "least_pause")}
    assert english == polish
    assert english  # there are places


@pytest.mark.parametrize("language", LANGUAGES)
def test_no_state_text_of_the_pause_is_left_over_the_limit_of_a_line(language: str) -> None:
    for where, states in _lists_with(texts(language)["entity"], "least_pause"):
        assert 0 < len(states["least_pause"]) <= 120, (language, where)
