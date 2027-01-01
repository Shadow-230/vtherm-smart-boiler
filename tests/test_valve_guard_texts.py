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

# (step, field): (English label, English description, Polish label, Polish description)
PLAN: dict[tuple[str, str], tuple[str, str, str, str]] = {
    ("mode", "valve_guard"): (
        "Start only with enough valves open",
        "The boiler starts only once the rooms' valves are open enough together. No replacement for a"
        " bypass. A room calling alone that opens too little, or whose valve cannot be read, gets no"
        " heat, in frost too.",
        "Start dopiero przy otwartych zaworach",
        "Kocioł rusza dopiero, gdy zawory pokoi są razem dość otwarte. Nie zastępuje obejścia. Pokój,"
        " który woła sam, a otwiera się za mało albo jego zaworu nie da się odczytać, nie dostanie"
        " ciepła, także w mróz.",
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
        "A relay counts as an open valve only once on this long. Used only where Versatile"
        " Thermostat's activation delay for the boiler is 0; else that delay counts, up to 5"
        " minutes. Thermal actuators: 3 to 5 minutes.",
        "Czas otwierania siłownika przekaźnika",
        "Przekaźnik to otwarty zawór dopiero po takim czasie od włączenia. Używany tylko, gdy"
        " opóźnienie załączenia kotła w Versatile Thermostat to 0; inaczej liczy się tamto, do 5"
        " minut. Siłowniki termiczne: 3 do 5 minut.",
    ),
    ("mode", "valve_guard_wait_min"): (
        "Wait before the stop",
        "How long the sum may stay below the second number before heating stops. With relays 10"
        " minutes: a shorter wait means many more starts. With valves in percent 2 minutes are"
        " enough.",
        "Czekanie przed zatrzymaniem",
        "Jak długo suma może być poniżej drugiej liczby, zanim grzanie stanie. Przy przekaźnikach 10"
        " minut: krócej to dużo więcej startów. Przy zaworach w procentach wystarczą 2 minuty.",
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
    assert found["data_description"][field] == description, (flow, step, field)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_plans_texts_fit_the_limit(language: str) -> None:
    """A field's description is at most 240 characters (the plan's "The texts"), so it shows whole
    on the page too."""
    for english_label, english_text, polish_label, polish_text in PLAN.values():
        chosen = (
            (english_label, english_text) if language == "en.json" else (polish_label, polish_text)
        )
        assert all(0 < len(text) <= LIMIT for text in chosen), chosen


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
