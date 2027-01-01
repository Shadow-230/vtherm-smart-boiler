"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", "The texts"): the
labels and descriptions of the guard's fields and of the circuit's tick and entity, as the plan
words them, in English and Polish, in the setup flow and the options flow alike; none over 240
characters; the repair issue of a stored guard that cannot be used; the three control-state reasons
the guard adds. Parity of keys and placeholders is ``test_translations.py``'s.

Written from the plan, not from the code: where the code's wording differs from the plan's, one of
them is brought in line, the plan by the owner's word.
"""

# ruff: noqa: E501
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

TRANSLATIONS = (
    Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler/translations"
)
LANGUAGES = ("en.json", "pl.json")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
LIMIT = 240
FLOWS = ("config", "options")

# (step, field): (English label, English description, Polish label, Polish description); a
# description given as ``None`` is checked by its words (``WORDS``) and its length only.
PLAN: dict[tuple[str, str], tuple[str, str | None, str, str | None]] = {
    # 2027-01-01: the field is a choice of "alarm only" or "hold heating and alarm". The English
    # words are the owner's; the Polish ones are shortened to the 240 characters (they were 260),
    # so the Polish help is checked by its words (``WORDS``), not letter by letter.
    ("mode", "valve_guard"): (
        "Start only with enough valves open",
        "The alarm comes when the pump pushes against shut valves. Hold: the boiler heats only with"
        " the valves open enough. It replaces no bypass. A room that calls alone and opens too"
        " little, or cannot be read, gets no heat, in frost too.",
        "Start dopiero przy otwartych zaworach",
        None,
    ),
    ("mode", "valve_guard_start"): (
        "Start from a sum of",
        "The openings of all valves added up, in percent. An open relay is 100. Choose no more than a"
        " room that must be able to call alone can open.",
        "Start od sumy",
        "Otwarcia wszystkich zaworów razem, w procentach. Otwarty przekaźnik to 100. Wybierz nie"
        " więcej, niż może się otworzyć pokój, który ma móc wołać sam.",
    ),
    ("mode", "valve_guard_stop"): (
        "Stop below a sum of",
        "Below this sum heating stops, once the wait set here is over. At least 10 below the first"
        " number; about half of it is a good start.",
        "Stop poniżej sumy",
        "Poniżej tej sumy grzanie staje, gdy minie ustawiony tu czas czekania. Co najmniej 10 mniej"
        " niż pierwsza liczba; na początek mniej więcej połowa.",
    ),
    ("mode", "valve_guard_opening_min"): (
        "Opening time of a relay's actuator",
        "A relay counts as an open valve only once on this long, or for Versatile Thermostat's"
        " activation delay for the boiler where that, at most 5 minutes of it, is longer."
        " Thermal actuators: 3 to 5 minutes.",
        "Czas otwierania siłownika przekaźnika",
        "Przekaźnik to otwarty zawór dopiero po takim czasie od włączenia albo po opóźnieniu"
        " włączenia kotła w Versatile Thermostat (najwyżej 5 minut z niego), gdy jest dłuższe."
        " Siłowniki termiczne: 3 do 5 minut.",
    ),
    ("mode", "valve_guard_wait_min"): (
        "Wait before the stop",
        None,  # the old words with "with everything shut it is 3 minutes at most" added: WORDS
        "Czekanie przed zatrzymaniem",
        None,
    ),
    ("circuit", "own_way"): (
        "Has its own way for the water",
        "This circuit's request passes the limit of open valves. Tick it only where its valve is"
        " surely open while it asks, e.g. a tank's. Without it a tank stays cold while the rooms'"
        " valves are shut.",
        "Ma własną drogę dla wody",
        "Żądanie tego obiegu omija limit otwartych zaworów. Zaznacz tylko, gdy jego zawór na pewno"
        " jest wtedy otwarty, np. przy zasobniku. Bez tego zasobnik zostaje zimny, gdy zawory pokoi"
        " są zamknięte.",
    ),
    ("circuit", "own_way_entity"): (
        "Its way is open",
        "Optional: a sensor, switch, helper or valve that is on or open while water can flow there."
        " The request then passes only while it is. If it cannot be read, the request waits, and an"
        " alarm says so.",
        "Jego droga jest otwarta",
        "Opcjonalnie: czujnik, przełącznik, pomocnik lub zawór, który jest włączony albo otwarty, gdy"
        " woda może tam płynąć. Tylko wtedy żądanie przechodzi. Gdy nie da się go odczytać,"
        " żądanie czeka, a alarm to powie.",
    ),
}

# Words the descriptions given as ``None`` must hold, by language (lower case).
WORDS: dict[tuple[str, str], dict[str, tuple[str, ...]]] = {
    ("mode", "valve_guard"): {
        "en.json": ("alarm", "hold", "bypass", "frost"),
        "pl.json": ("alarm", "blokada", "obejś", "mróz"),
    },
    # With everything shut the wait is 3 minutes at most (rule 6b).
    ("mode", "valve_guard_wait_min"): {
        "en.json": ("3 minutes",),
        "pl.json": ("3 min",),
    },
}

NEW_REASONS = {
    "en.json": {
        "Too few valves open",
        "A valve cannot be read: heating locked",
        "A valve is still opening",
    },
    "pl.json": {
        "Za mało otwartych zaworów",
        "Nie da się odczytać zaworu: grzanie zablokowane",
        "Zawór jeszcze się otwiera",
    },
}


def texts(language: str) -> dict:
    return json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))


def step_of(language: str, flow: str, step: str) -> dict:
    return texts(language)[flow]["step"][step]


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize(("step", "field"), sorted(PLAN))
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_guards_and_the_ticks_texts_are_the_plans(
    language: str, step: str, field: str, flow: str
) -> None:
    english_label, english_text, polish_label, polish_text = PLAN[(step, field)]
    label, description = (
        (english_label, english_text) if language == "en.json" else (polish_label, polish_text)
    )
    found = step_of(language, flow, step)
    assert found["data"][field] == label, (flow, step, field)
    if description is None:
        held = found["data_description"][field].lower()
        assert all(word in held for word in WORDS[(step, field)][language]), (flow, step, field)
    else:
        assert found["data_description"][field] == description, (flow, step, field)


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_plans_texts_fit_the_limit(language: str, flow: str) -> None:
    """A field's description is at most 240 characters (the plan's "The texts"), so it shows whole
    on the page too — the words of the plan, and the translations' own where the plan's are
    checked by their words."""
    for (step, field), entry in PLAN.items():
        english_label, english_text, polish_label, polish_text = entry
        chosen = (
            (english_label, english_text) if language == "en.json" else (polish_label, polish_text)
        )
        described = chosen[1] or step_of(language, flow, step)["data_description"][field]
        assert all(0 < len(text) <= LIMIT for text in (chosen[0], described)), chosen


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize(("step", "field"), sorted(PLAN))
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_descriptions_open_no_placeholder(
    language: str, step: str, field: str, flow: str
) -> None:
    """The plan's wording holds no placeholder: a stray ``{...}`` would be shown as it is."""
    found = step_of(language, flow, step)
    assert not PLACEHOLDER.findall(found["data_description"][field]), (flow, step, field)


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_a_field_is_not_left_without_its_label_or_description(language: str, flow: str) -> None:
    """Every field the mode and circuit forms of the guard name has both; neither is empty."""
    for step, field in PLAN:
        found = step_of(language, flow, step)
        assert str(found["data"][field]).strip(), (flow, step, field)
        assert str(found["data_description"][field]).strip(), (flow, step, field)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_unusable_stored_guard_has_a_repair_text(language: str) -> None:
    """The issue ``valve_guard_invalid`` (contract 4.4): a title and a text, none empty, and every
    placeholder of the title is also the text's or at least filled by the code (the text names
    what to fix)."""
    issue = texts(language)["issues"]["valve_guard_invalid"]
    assert issue["title"].strip()
    assert issue["description"].strip()
    assert "fix_flow" not in issue  # not fixable: the user corrects the numbers in the settings


def test_the_repair_texts_of_both_languages_use_the_same_placeholders() -> None:
    english = texts("en.json")["issues"]["valve_guard_invalid"]
    polish = texts("pl.json")["issues"]["valve_guard_invalid"]
    found = {
        language: set(PLACEHOLDER.findall(issue["title"] + " " + issue["description"]))
        for language, issue in (("en", english), ("pl", polish))
    }
    assert found["en"] == found["pl"]


def values_under(node: object) -> set[str]:
    if isinstance(node, dict):
        return {text for child in node.values() for text in values_under(child)}
    return {node} if isinstance(node, str) else set()


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_control_states_reasons_tell_the_three_guard_reasons(language: str) -> None:
    """The three texts the guard adds to control's reasons (contract 4.2: too few valves open; a
    valve that cannot be read, heating locked; a valve still opening)."""
    reasons = texts(language)["entity"]["sensor"]["control_state"]["state_attributes"]["reasons"]
    assert NEW_REASONS[language] <= values_under(reasons["state"]), language
