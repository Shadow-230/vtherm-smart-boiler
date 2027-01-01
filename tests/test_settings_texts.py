"""I15.5 (the owner's decision 9, 2026-11-30): the settings' texts are short — a field says what
it does and what a wrong value risks, a form what it is for; the detail is in the user guide,
which both menus link."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from custom_components.vtherm_smart_boiler.config_flow import (
    GUIDE_CIRCUITS,
    GUIDE_SECTIONS,
    guide_link,
)

ROOT = Path(__file__).resolve().parents[1]
TRANSLATIONS = ROOT / "custom_components/vtherm_smart_boiler/translations"
LANGUAGES = sorted(path.name for path in TRANSLATIONS.glob("*.json"))
SOURCE = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
FLOWS = ("config", "options")

# A field's description in English, at most; a longer one is named here with why it needs more.
FIELD_TEXT_MAX = 240
LONGER: dict[str, str] = {
    # W55 (the owner's word, 2026-12-26): the circuit's water says in one more sentence where the
    # fall's own rate is set; the fall's own field needs no entry — its text is within the limit.
    "water_choice": "the pointer to the fall's rate, set under “Boiler water temperature”",
}
# A form's own text after its state line: at most two sentences (the menus, which also say what
# their save does and link the guide, are left out).
MENUS = {("config", "menu"), ("options", "init")}
SENTENCE_END = re.compile(r"[.!?](?:\s|$)")


def _texts(language: str) -> dict:
    return json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))


def test_every_field_description_is_short() -> None:
    found = sorted(
        f"{flow}.{step}.{field}: {len(text)}"
        for flow in FLOWS
        for step, texts in SOURCE[flow]["step"].items()
        for field, text in texts.get("data_description", {}).items()
        if len(text) > FIELD_TEXT_MAX and field not in LONGER
    )
    assert found == []


@pytest.mark.parametrize("flow", FLOWS)
def test_the_fall_rate_description_is_within_the_limit_with_no_entry_of_its_own(flow: str) -> None:
    """W55: the field's text is short enough that no ``LONGER`` entry excuses it; it names the
    risk both ways (too high, too low) and says that empty is the ramp's rate."""
    assert "fall_k_per_min" not in LONGER
    text = SOURCE[flow]["step"]["control_curve"]["data_description"]["fall_k_per_min"]
    assert 0 < len(text) <= FIELD_TEXT_MAX
    assert "{" not in text  # no placeholder: the plugin's usual value is not told in it
    assert "ramp" in text.lower()  # empty: as Setpoint ramp


@pytest.mark.parametrize("flow", FLOWS)
def test_the_water_choice_pointer_to_the_fall_is_the_one_long_text(flow: str) -> None:
    """The circuit's water text is the one the pointer made longer: it is excused in ``LONGER``,
    and without the pointer it is within the limit."""
    text = SOURCE[flow]["step"]["circuit"]["data_description"]["water_choice"]
    pointer = (
        "How fast the water falls after a warmer circuit is set by “Floor curve ramp” under "
        "“Boiler water temperature”."
    )
    assert pointer in text
    assert len(text.replace(pointer, "").strip()) <= FIELD_TEXT_MAX


def test_a_too_long_field_description_is_found() -> None:
    """The check above reads every field: one made longer is named."""
    texts = json.loads(json.dumps(SOURCE))
    texts["options"]["step"]["heating"]["data_description"]["flame"] = "x" * 241
    found = [
        field
        for step in texts["options"]["step"].values()
        for field, text in step.get("data_description", {}).items()
        if len(text) > FIELD_TEXT_MAX and field not in LONGER
    ]
    assert found == ["flame"]


def test_every_form_says_in_two_sentences_what_it_is_for() -> None:
    for flow in FLOWS:
        for step, texts in SOURCE[flow]["step"].items():
            if (flow, step) in MENUS or "description" not in texts:
                continue
            own = texts["description"].removeprefix("{now}").split("\n\n{hint}")[0]
            assert len(SENTENCE_END.findall(own)) <= 2, (flow, step)


@pytest.mark.parametrize("flow", FLOWS)
def test_the_tab_rooms_and_limits_is_short_with_no_excuse(flow: str) -> None:
    """W67: both fields' descriptions are within the limit, the placeholders' names counted,
    with no entry of ``LONGER`` to excuse them; the tab says in two sentences what it is for."""
    step = SOURCE[flow]["step"]["room_limits"]
    for field in ("valve_guard_small_rooms", "valve_guard_frost_rooms"):
        assert field not in LONGER
        assert 0 < len(step["data_description"][field]) <= FIELD_TEXT_MAX, field
    assert 1 <= len(SENTENCE_END.findall(step["description"])) <= 2


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_options_forms_open_with_the_state_now(language: str) -> None:
    """I15.4's state line stays first wherever the options had it; the setup has none."""
    texts = _texts(language)
    for step, form in texts["options"]["step"].items():
        own = SOURCE["options"]["step"][step].get("description", "")
        if own.startswith("{now}"):
            assert form["description"].startswith("{now}"), (language, step)
    for step, form in texts["config"]["step"].items():
        assert "{now}" not in form.get("description", ""), (language, step)


def _anchor(heading: str) -> str:
    """The anchor GitHub gives a Markdown heading."""
    text = heading.lstrip("#").strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


@pytest.mark.parametrize("language", sorted(GUIDE_SECTIONS))
def test_the_menus_link_the_guides_settings(language: str) -> None:
    """Both menus link the guide's "Options and risks", in Home Assistant's language where the
    guide has one, else in English; the anchor is the guide's own heading."""
    guide = (ROOT / "docs" / language / "user-guide/user-guide.md").read_text(encoding="utf-8")
    headings = {_anchor(line) for line in guide.splitlines() if line.startswith("## ")}
    anchor = GUIDE_SECTIONS[language]
    assert anchor in headings
    assert guide_link(language).endswith(f"/docs/{language}/user-guide/user-guide.md#{anchor}")
    assert guide_link(f"{language}-XX") == guide_link(language)


def test_a_language_without_a_guide_links_the_english_one() -> None:
    assert guide_link("de") == guide_link("en")


@pytest.mark.parametrize("language", sorted(GUIDE_CIRCUITS))
def test_the_waters_repairs_link_the_guides_circuits(language: str) -> None:
    """The anchor is the guide's own heading, in Home Assistant's language or in English."""
    guide = (ROOT / "docs" / language / "user-guide/user-guide.md").read_text(encoding="utf-8")
    headings = {_anchor(line) for line in guide.splitlines() if line.startswith("### ")}
    assert GUIDE_CIRCUITS[language] in headings
    assert guide_link(language, GUIDE_CIRCUITS).endswith(f"#{GUIDE_CIRCUITS[language]}")
    assert guide_link("de", GUIDE_CIRCUITS) == guide_link("en", GUIDE_CIRCUITS)


@pytest.mark.parametrize("language", LANGUAGES)
def test_both_menus_link_the_guide(language: str) -> None:
    texts = _texts(language)
    for flow, step in MENUS:
        assert "]({guide})" in texts[flow]["step"][step]["description"], (language, flow)
