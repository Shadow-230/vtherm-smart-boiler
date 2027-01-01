"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``, "Texts"): the words of a room too
small to heat alone, English and Polish, as the plan gives them — and the tick's as the owner
changed them on 2027-01-01 (no promise of a frost protection of the plugin's own).

Written from the plan, not from the code: the two fields at setup and in the settings, the refusal,
the code in every list that names the limit's, the repair's second text. Parity of keys and
placeholders is ``test_translations.py``'s; the page's words are checked by its own tests.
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
LANGUAGES = ("en", "pl")
FLOWS = ("config", "options")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
LIMIT = 240
LIST, TICK = "valve_guard_small_rooms", "valve_guard_small_frost"
CODE = "small_rooms_wait"

# (language, field): (label, description).
FIELDS = {
    ("en", LIST): (
        "Rooms too small to heat alone",
        "For small rooms, such as a bathroom. Alone they do not start the boiler: they wait until"
        " other rooms' valves are open, for hours on mild days, and get no heat while the others"
        " are off. Not for a room that often calls alone.",
    ),
    ("pl", LIST): (
        "Pokoje za małe na samodzielne grzanie",
        "Dla małych pokoi, np. łazienki. Same nie uruchomią kotła: czekają na zawory innych pokoi,"
        " w łagodne dni godzinami, a gdy inne są wyłączone, nie dostaną ciepła. Nie dla pokoju,"
        " który często woła sam.",
    ),
    ("en", TICK): (
        "Ignore the mark near freezing",
        "On at first. While VT calls for heat and the room is below {small_frost}, until it is"
        " {small_release}, or has had no reading for an hour, it counts as any other room. Off:"
        " near freezing VT's call waits too. Frost protection stays with VT.",
    ),
    ("pl", TICK): (
        "Ignoruj oznaczenie blisko zamarzania",
        "Na początku włączone. Gdy VT woła o ciepło, a pokój ma poniżej {small_frost} (aż do"
        " {small_release}) albo od godziny nie ma odczytu, liczy się jak inne. Wyłączone:"
        " wezwanie VT czeka też blisko zamarzania. O ochronę przed mrozem dba VT.",
    ),
}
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
REPAIR = {
    "en": (
        "Rooms have waited long for heat: one too small to heat alone waits for others",
        "{rooms}: {short} or more below the set temperature, or a room whose thermometer cannot be"
        " trusted. The limit of open valves has kept heating off for long: {small_wait} or more for"
        " a room too small to heat alone, an hour or more for any other. Too small to heat"
        " alone by your setting: {small}. Such a room gets heat only while other rooms' valves are"
        " open too, and none while those rooms are off. Let it wait, or take it off the list “Rooms"
        " too small to heat alone” in “Control mode”: then it may start the boiler alone. If other"
        " rooms are named here too, check that their valves can be read, choose a lower “Start from"
        " a sum of” (now {limit} %), or let them open further in Versatile Thermostat. Lower the sum"
        " only as far as the water still has a way, such as a bypass. This notice goes once the"
        " rooms get heat.",
    ),
    "pl": (
        "Pokoje długo czekają na ciepło: pokój za mały na samodzielne grzanie czeka na inne",
        "{rooms}: co najmniej {short} poniżej zadanej temperatury albo pokój, którego termometrowi"
        " nie można ufać. Limit otwartych zaworów długo wstrzymuje grzanie: pokój za mały na"
        " samodzielne grzanie czeka co najmniej {small_wait}, każdy inny co najmniej godzinę."
        " Według ustawień za"
        " małe na samodzielne grzanie: {small}. Taki pokój dostaje ciepło tylko wtedy, gdy otwarte"
        " są też zawory innych pokoi, a gdy tamte są wyłączone, nie dostaje go wcale. Niech poczeka"
        " albo usuń go z listy „Pokoje za małe na samodzielne grzanie” w „Trybie sterowania”: wtedy"
        " będzie mógł sam uruchomić kocioł. Jeśli są tu też inne pokoje, sprawdź, czy ich zawory da"
        " się odczytać, obniż „Start od sumy” (teraz {limit} %) albo pozwól im otworzyć się szerzej"
        " w Versatile Thermostat. Obniżaj sumę tylko tak, by woda nadal miała którędy płynąć, np."
        " obejściem. To powiadomienie zniknie, gdy pokoje dostaną ciepło.",
    ),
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


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize(("language", "field"), sorted(FIELDS))
def test_the_two_fields_say_the_plans_words(language: str, field: str, flow: str) -> None:
    label, description = FIELDS[language, field]
    mode = texts(language)[flow]["step"]["mode"]
    assert mode["data"][field] == label
    assert mode["data_description"][field] == description
    assert len(description) <= LIMIT  # the placeholders' names counted


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_only_the_tick_has_placeholders_the_two_temperatures(language: str, flow: str) -> None:
    described = texts(language)[flow]["step"]["mode"]["data_description"]
    assert not PLACEHOLDER.findall(described[LIST])
    assert PLACEHOLDER.findall(described[TICK]) == ["small_frost", "small_release"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_tick_promises_no_frost_protection_of_its_own(language: str) -> None:
    """The owner, 2027-01-01: VT calls, the plugin gives heat or not. The words say whose the
    protection is, and speak of no preset and no pipes."""
    said = texts(language)["options"]["step"]["mode"]["data_description"][TICK]
    last = {
        "en": "Frost protection stays with VT.",
        "pl": "O ochronę przed mrozem dba VT.",
    }[language]
    assert said.endswith(last)
    for word in ("preset", "pipe", "rury"):
        assert word not in said.lower()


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
def test_the_long_hold_has_a_second_text_for_a_small_room(language: str) -> None:
    """Its own title and text; not fixable by a button; today's text stays beside it."""
    issues = texts(language)["issues"]
    found = issues["rooms_held_long_small"]
    assert (found["title"], found["description"]) == REPAIR[language]
    assert "fix_flow" not in found
    assert set(PLACEHOLDER.findall(found["description"])) == {
        "rooms",
        "short",
        "small",
        "small_wait",
        "limit",
    }
    assert not PLACEHOLDER.findall(found["title"])
    assert "{small}" not in issues["rooms_held_long"]["description"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_repair_names_the_settings_as_the_form_does(language: str) -> None:
    """What it sends the user to is there under that very name."""
    found = texts(language)
    said = found["issues"]["rooms_held_long_small"]["description"]
    labels = found["options"]["step"]["mode"]["data"]
    quotes = {"en": "“{}”", "pl": "„{}”"}[language]
    for field in (LIST, "valve_guard_start"):
        assert quotes.format(labels[field]) in said
