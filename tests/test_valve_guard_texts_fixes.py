"""W61.13 (``docs/en/development/plans/plan-w61-enough-flow.md``, the fixes after the critique of
the settings, the entities and the alarm): the words of the refusals and the repairs the fixes
added or changed, in English and Polish. Parity of keys and placeholders is
``test_translations.py``'s.

Written from the plan and the fixes' list, not from the code."""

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
PLACEHOLDER = re.compile(r"\{(\w+)\}")
FORM_NAME = {
    "en": "Start only with enough valves open",
    "pl": "Start dopiero przy otwartych zaworach",
}


def texts(language: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(
        (TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8")
    )
    return found


def repair(language: str, key: str) -> str:
    """A repair issue's words of the confirming step (the button's window)."""
    issue = texts(language)["issues"][key]
    description: str = issue["fix_flow"]["step"]["confirm"]["description"]
    return description


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("key", ["valves_never_told", "valves_never_told_frost"])
def test_the_repair_for_rooms_that_never_tell_names_no_battery_and_no_radio_link(
    language: str, key: str
) -> None:
    """These rooms have a plain head: no battery or radio link is the matter, and a repair that
    sent the user to look for one would send him the wrong way."""
    issue = texts(language)["issues"][key]
    words = json.dumps(issue, ensure_ascii=False).lower()
    for word in ("battery", "radio", "bateri", "radiow"):
        assert word not in words, (language, key, word)
    assert issue["title"].strip()
    assert "{rooms}" in repair(language, key)
    assert "{sum}" in repair(language, key)
    assert "{limit}" in repair(language, key)


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("key", ["valves_never_told", "valves_never_told_frost"])
def test_the_repair_for_rooms_that_never_tell_says_how_heat_comes_and_names_the_option(
    language: str, key: str
) -> None:
    text = repair(language, key)
    assert FORM_NAME[language] in text  # the option is named as the form names it
    # No placeholder is left that the issue's own values do not give.
    assert set(PLACEHOLDER.findall(text)) <= {"rooms", "sum", "limit"}


def test_the_frost_repair_for_rooms_that_never_tell_says_to_act_now() -> None:
    assert "Act now" in repair("en", "valves_never_told_frost")
    assert "pipes may freeze" in repair("en", "valves_never_told_frost")
    assert "Act now" not in repair("en", "valves_never_told")
    assert "Zadziałaj teraz" in repair("pl", "valves_never_told_frost")
    assert "Zadziałaj teraz" not in repair("pl", "valves_never_told")


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("key", ["valves_not_known", "valves_not_known_frost"])
def test_the_repair_for_a_device_says_heating_comes_back_by_itself_once_it_can_be_read(
    language: str, key: str
) -> None:
    text = repair(language, key)
    if language == "en":
        assert (
            "Once it can be read and the valves are open enough, heating comes back by itself"
            in text
        )
    else:
        assert "grzanie wróci samo" in text or "grzanie samo wróci" in text
    assert FORM_NAME[language] in text


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize(
    "key",
    ["valve_guard_invalid", "valves_not_known", "valves_not_known_frost", "valve_opening_lost"],
)
def test_a_repair_that_names_the_option_names_it_as_the_form_does(language: str, key: str) -> None:
    issue = texts(language)["issues"][key]
    words = json.dumps(issue, ensure_ascii=False)
    for other in ("Start only with enough valves open", "Start dopiero przy otwartych zaworach"):
        if other != FORM_NAME[language]:
            assert other not in words, (language, key)
    # Where it is named at all, the form's own name is what stands there.
    named = re.findall(r"[“„]([^”“]*zawor[^”“]*|[^”“]*valves open[^”“]*)[”“]", words)
    assert all(name == FORM_NAME[language] for name in named), (language, key, named)


def test_the_note_on_the_field_says_it_counts_where_vts_delay_is_not_longer() -> None:
    """The decision of the opening time (the longer of VT's delay and the field): the note that
    shows the field says so where VT's delay is not longer, or not known."""
    notes = texts("en")["selector"]["mode_note"]["options"]["guard_note_time_own"]
    assert notes == (
        "A relay counts as open once on for {minutes} min, as set here: VT's activation delay for"
        " the boiler, of which at most 5 min count, is not longer or not known."
    )
    polish = texts("pl")["selector"]["mode_note"]["options"]["guard_note_time_own"]
    assert polish == (
        "Przekaźnik liczy się jako otwarty, gdy jest włączony przez {minutes} min, jak ustawiono"
        " tutaj: opóźnienie włączenia kotła w VT, z którego liczy się najwyżej 5 min, nie jest"
        " dłuższe albo nie jest znane."
    )


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("flow", ["config", "options"])
def test_the_cutoffs_band_text_says_vt_before_version_14_may_learn_from_cycles_with_no_heat(
    language: str, flow: str
) -> None:
    band = texts(language)[flow]["step"]["mode"]["data_description"]["outdoor_cutoff_band"]
    assert ("VT before version 14" if language == "en" else "VT przed wersją 14") in band
    assert "{cutoff_band_default}" in band
    # A newer VT that is not told of the hold learns from cold cycles too.
    assert ("not told of it" if language == "en" else "któremu tego nie przekazano") in band
    if language == "pl":
        assert "Gdy odcięcie wstrzymuje grzanie" in band
        assert "Gdy odcięcie działa" not in band
