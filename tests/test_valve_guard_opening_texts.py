"""W61, the opening time of a relay's actuator: the longer of VT's activation delay (at most 5
minutes of it) and the field (``research/2026-12-31-plan-w61/fixes-8-opening-time.md``, the owner's
choice 1b): the three notes that tell which time counts, the one short-time note, and the field's
help, in English and Polish.

Written from the decision, not from the code. Parity of keys and placeholders is
``test_translations.py``'s; the field's help is also in ``test_valve_guard_texts.py``.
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

NOTES = {
    "en": {
        "guard_note_time_vt": "A relay counts as open once on for {minutes} min: VT's activation delay for the boiler is longer than the time set here. At most 5 min of it count.",
        "guard_note_time_own": "A relay counts as open once on for {minutes} min, as set here: VT's activation delay for the boiler, of which at most 5 min count, is not longer or not known.",
        "guard_note_time_short": "Under 2 minutes this protects little with relays: thermal actuators need 3 to 5.",
        "guard_note_wait_short": "With relays and this opening time a wait under {minutes} minutes brings many more starts.",
    },
    "pl": {
        "guard_note_time_vt": "Przekaźnik liczy się jako otwarty, gdy jest włączony przez {minutes} min: opóźnienie włączenia kotła w VT jest dłuższe niż czas ustawiony tutaj. Liczy się go najwyżej 5 min.",
        "guard_note_time_own": "Przekaźnik liczy się jako otwarty, gdy jest włączony przez {minutes} min, jak ustawiono tutaj: opóźnienie włączenia kotła w VT, z którego liczy się najwyżej 5 min, nie jest dłuższe albo nie jest znane.",
        "guard_note_time_short": "Poniżej 2 minut to mało chroni przy przekaźnikach: siłowniki termiczne potrzebują 3 do 5.",
        "guard_note_wait_short": "Przy przekaźnikach i tym czasie otwierania czekanie krótsze niż {minutes} minut daje dużo więcej startów.",
    },
}
HELP = {
    "en": "A relay counts as an open valve only once on this long, or for Versatile Thermostat's activation delay for the boiler where that, at most 5 minutes of it, is longer. Thermal actuators: 3 to 5 minutes.",
    "pl": "Przekaźnik to otwarty zawór dopiero po takim czasie od włączenia albo po opóźnieniu włączenia kotła w Versatile Thermostat (najwyżej 5 minut z niego), gdy jest dłuższe. Siłowniki termiczne: 3 do 5 minut.",
}
RENAMED_AWAY = "guard_note_time_vt_short"


def texts(language: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(
        (TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8")
    )
    return found


def options_of(language: str) -> dict[str, str]:
    found: dict[str, str] = texts(language)["selector"]["mode_note"]["options"]
    return found


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("key", sorted(NOTES["en"]))
def test_the_opening_time_notes_are_the_decisions_words(language: str, key: str) -> None:
    assert options_of(language)[key] == NOTES[language][key]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_short_time_note_is_not_tied_to_vts_delay_by_its_key(language: str) -> None:
    """Renamed: the time that counts may come from either side, so the note is no longer VT's."""
    assert RENAMED_AWAY not in options_of(language)
    assert "guard_note_time_short" in options_of(language)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_two_time_notes_fill_one_placeholder_and_the_short_one_none(language: str) -> None:
    found = options_of(language)
    assert PLACEHOLDER.findall(found["guard_note_time_vt"]) == ["minutes"]
    assert PLACEHOLDER.findall(found["guard_note_time_own"]) == ["minutes"]
    assert PLACEHOLDER.findall(found["guard_note_time_short"]) == []
    assert PLACEHOLDER.findall(found["guard_note_wait_short"]) == ["minutes"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_both_time_notes_name_the_five_minute_cap_of_vts_delay(language: str) -> None:
    """The "own" note is true also where VT's delay is longer but capped at 5 minutes: it says
    the cap too, so no one reads "VT's is not longer" against a 10-minute delay."""
    found = options_of(language)
    assert "5 min" in found["guard_note_time_vt"]
    assert "5 min" in found["guard_note_time_own"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_wait_note_says_the_wait_depends_on_the_opening_time(language: str) -> None:
    text = options_of(language)["guard_note_wait_short"]
    words = ("opening time", "czasie otwierania")[language == "pl"]
    assert words in text
    assert "{minutes}" in text


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_two_time_notes_differ_in_who_sets_the_time(language: str) -> None:
    """One says the time is the field's ("set here" / "ustawiono tutaj"), the other that VT's
    delay is the longer: never one sentence for both cases."""
    found = options_of(language)
    assert found["guard_note_time_vt"] != found["guard_note_time_own"]
    own_marker, vt_marker = (
        ("as set here", "longer than") if language == "en" else ("jak ustawiono", "dłuższe niż")
    )
    assert own_marker in found["guard_note_time_own"]
    assert own_marker not in found["guard_note_time_vt"]
    assert vt_marker in found["guard_note_time_vt"]


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_fields_help_is_the_decisions_in_both_flows(language: str, flow: str) -> None:
    help_text = texts(language)[flow]["step"]["mode"]["data_description"]["valve_guard_opening_min"]
    assert help_text == HELP[language]
    assert 0 < len(help_text) <= 240


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_fields_help_no_longer_says_it_is_used_only_where_vts_delay_is_zero(
    language: str,
) -> None:
    for flow in FLOWS:
        help_text = texts(language)[flow]["step"]["mode"]["data_description"][
            "valve_guard_opening_min"
        ]
        assert "is 0" not in help_text
        assert "to 0" not in help_text
        assert "Used only" not in help_text
        assert "Używany tylko" not in help_text


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_field_keeps_its_label_in_both_flows(language: str) -> None:
    label = {
        "en": "Opening time of a relay's actuator",
        "pl": "Czas otwierania siłownika przekaźnika",
    }[language]
    for flow in FLOWS:
        assert texts(language)[flow]["step"]["mode"]["data"]["valve_guard_opening_min"] == label
