"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``, "Texts"): the words of the
tab "Rooms and limits", English and Polish, exactly as the plan gives them: the menu item, the step,
the two fields, the sentence for no rooms, the label the assistants and the journal show for the
stored list, the page's sentence for lifted limits, and the last sentence of the limit's own
description.

Written from the plan, not from the code. Parity of keys and placeholders is
``test_translations.py``'s; the page's use of its sentence is checked by its own tests.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler"
LANGUAGES = ("en", "pl")
FLOWS = ("config", "options")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
LIMIT = 240
STEP = "room_limits"
FROST_ROOMS, FROST_KEPT = "valve_guard_frost_rooms", "valve_guard_frost_kept"
SMALL_ROOMS = "valve_guard_small_rooms"

TITLE = {"en": "Rooms and limits", "pl": "Pokoje i limity"}
DESCRIPTION = {
    "en": "How each room counts for the limit of open valves (“Start only with enough valves open” "
    "in “Control mode”). The boiler still heats only when Versatile Thermostat calls.",
    "pl": "Jak pokoje liczą się w limicie otwartych zaworów („Start dopiero przy otwartych "
    "zaworach” w „Trybie sterowania”). Kocioł nadal grzeje tylko wtedy, gdy woła Versatile "
    "Thermostat.",
}
FROST_LABEL = {
    "en": "Ignore the limits below {frost}",
    "pl": "Nie respektuj limitów poniżej {frost}",
}
FROST_HELP = {
    "en": "All rooms at first. While such a room asks for heat below {frost}, until it is "
    "{release}, the boiler may heat with too few valves open: it may get hot and start often. "
    "Untick rooms that are always cold or kept at frost protection.",
    "pl": "Na początku wszystkie. Gdy taki pokój prosi o ciepło poniżej {frost}, aż będzie miał "
    "{release}, kocioł może grzać przy zbyt małym otwarciu zaworów: przegrzewać się i często "
    "startować. Odznacz pokoje stale zimne lub na ochronie przed mrozem.",
}
NO_ROOMS = {
    "en": "Versatile Thermostat names no rooms now. Open this again in a moment.",
    "pl": "Versatile Thermostat nie podaje teraz pokoi. Otwórz to okno ponownie za chwilę.",
}
SMALL_LABEL = {
    "en": "Rooms too small to heat alone",
    "pl": "Pokoje za małe na samodzielne grzanie",
}
SMALL_HELP = {
    "en": "For small rooms, such as a bathroom. Alone they do not start the boiler: they wait until"
    " other rooms' valves are open, for hours on mild days, and get no heat while the others"
    " are off. Not for a room that often calls alone.",
    "pl": "Dla małych pokoi, np. łazienki. Same nie uruchomią kotła: czekają na zawory innych"
    " pokoi, w łagodne dni godzinami, a gdy inne są wyłączone, nie dostaną ciepła. Nie dla"
    " pokoju, który często woła sam.",
}
KEPT_LABEL = {
    "en": "Rooms that keep the limits near freezing",
    "pl": "Pokoje, w których limity obowiązują także blisko zamarzania",
}
LIFTED = {
    "en": "{sum} % open. The limits do not hold now: near freezing ({rooms}).",
    "pl": "Otwarcie: {sum} %. Limity teraz nie obowiązują: blisko zamarzania ({rooms}).",
}
GUARD_LAST = {
    "en": "With the hold, a room calling alone that opens too little or cannot be read stays cold; "
    "near freezing see “Rooms and limits”.",
    "pl": "Z blokadą pokój, który woła sam, a otwiera się za mało lub nie da się odczytać, nie "
    "dostanie ciepła; wyjątek: „Pokoje i limity”.",
}


def texts(language: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(
        (COMPONENT / "translations" / f"{language}.json").read_text(encoding="utf-8")
    )
    return found


def page(language: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(
        (COMPONENT / "frontend/translations" / f"{language}.json").read_text(encoding="utf-8")
    )
    return found


def step_of(language: str, flow: str) -> dict[str, Any]:
    found: dict[str, Any] = texts(language)[flow]["step"][STEP]
    return found


def menus(language: str, flow: str) -> list[dict[str, str]]:
    """The menus of a flow that list its control items (the one with "Control mode")."""
    steps = texts(language)[flow]["step"].values()
    return [step["menu_options"] for step in steps if "mode" in step.get("menu_options", {})]


def strings(node: Any) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [text for child in node.values() for text in strings(child)]
    return []


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_menu_item_and_the_step_are_named_rooms_and_limits(language: str, flow: str) -> None:
    found = menus(language, flow)
    assert found, (language, flow)
    for menu in found:
        assert menu[STEP] == TITLE[language]
    assert step_of(language, flow)["title"] == TITLE[language]
    # an options step's description begins with the placeholder {now} (what the step holds at the
    # moment; the setup has none); the sentence for "no rooms now" is put in at its end, by the
    # placeholder {no_rooms}
    now = "{now}" if flow == "options" else ""
    assert step_of(language, flow)["description"] == now + DESCRIPTION[language] + "{no_rooms}"


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_two_fields_say_the_plans_words(language: str, flow: str) -> None:
    step = step_of(language, flow)
    assert step["data"][FROST_ROOMS] == FROST_LABEL[language]
    assert step["data_description"][FROST_ROOMS] == FROST_HELP[language]
    assert step["data"][SMALL_ROOMS] == SMALL_LABEL[language]
    assert step["data_description"][SMALL_ROOMS] == SMALL_HELP[language]
    for key in (FROST_ROOMS, SMALL_ROOMS):
        assert len(step["data_description"][key]) <= LIMIT, key  # the placeholders' names counted


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_only_the_frost_field_has_placeholders_the_two_temperatures(
    language: str, flow: str
) -> None:
    step = step_of(language, flow)
    assert not PLACEHOLDER.findall(step["data_description"][SMALL_ROOMS])
    assert set(PLACEHOLDER.findall(step["data_description"][FROST_ROOMS])) == {"frost", "release"}
    assert set(PLACEHOLDER.findall(step["data"][FROST_ROOMS])) == {"frost"}
    found = PLACEHOLDER.findall(step["description"])
    assert found == (["now", "no_rooms"] if flow == "options" else ["no_rooms"])


@pytest.mark.parametrize("language", LANGUAGES)
def test_no_word_of_the_tab_promises_protection_from_freezing(language: str) -> None:
    """The owner, 2027-01-01: VT calls, the plugin gives heat or not. It speaks of no preset and no
    pipes, and calls nothing a protection of the plugin's own."""
    everything = " ".join(strings(step_of(language, "options"))).lower()
    for word in ("preset", "pipe", "rury"):
        assert word not in everything, word
    for word in ("protects", "protected", "guarantee", "chroni ", "zabezpiecza", "gwarantuje"):
        assert word not in everything, word


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_sentence_for_no_rooms_is_in_the_tab_in_both_flows(language: str) -> None:
    for flow in FLOWS:
        assert "{no_rooms}" in step_of(language, flow)["description"], flow
    notes = texts(language)["selector"]["mode_note"]["options"]
    assert notes["room_limits_no_rooms"] == NO_ROOMS[language]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_stored_list_has_the_label_the_assistants_and_the_journal_show(language: str) -> None:
    """A key no form field has: the options flow's tab has it in ``data`` for them alone."""
    assert step_of(language, "options")["data"][FROST_KEPT] == KEPT_LABEL[language]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_page_has_its_sentence_for_lifted_limits(language: str) -> None:
    assert page(language)["checks"]["valves_lifted"] == LIFTED[language]
    assert set(PLACEHOLDER.findall(LIFTED[language])) == {"sum", "rooms"}


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_limits_own_description_ends_by_pointing_at_the_tab(language: str, flow: str) -> None:
    said = texts(language)[flow]["step"]["mode"]["data_description"]["valve_guard"]
    assert said.endswith(GUARD_LAST[language])
    assert "in frost too" not in said
    assert "też w mróz" not in said


@pytest.mark.parametrize("language", LANGUAGES)
def test_no_text_of_the_limit_says_any_more_that_frost_calls_are_held_too(language: str) -> None:
    """Near freezing the limits may be lifted, so a sentence that they always hold "in frost too"
    is no longer true: not in the settings, the repairs or the page."""
    old = {"en": ("in frost too", "frost calls are held"), "pl": ("też w mróz", "także w mróz")}
    # The least pause's own text says its rooms wait longer "in frost too": that is the pause
    # (it stays, plan F5), not the limit of open valves.
    options = texts(language)["options"]
    for flow_step in options["step"].values():
        flow_step.get("data_description", {}).pop("least_pause", None)
    everything = strings(options) + strings(texts(language)["issues"])
    everything += strings(page(language))
    for text in everything:
        for phrase in old[language]:
            assert phrase not in text.lower(), text[:80]


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_control_mode_has_neither_of_w66s_two_fields_any_more(language: str, flow: str) -> None:
    mode = texts(language)[flow]["step"]["mode"]
    for key in (SMALL_ROOMS, "valve_guard_small_frost"):
        assert key not in mode["data"], key
        assert key not in mode["data_description"], key
    assert "small_frost" not in " ".join(strings(mode))
    assert "small_release" not in " ".join(strings(mode))
