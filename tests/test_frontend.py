"""The Boiler page's files (``docs/en/development/plans/plan-0.2-i10.md``, I10.1): the built page
and its licenses ship with the plugin; its texts exist in every language with the same keys; the
sidebar title is read from them; and the page's packages are the ones the user consented to, at
exact versions (CLAUDE.md)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.vtherm_smart_boiler.dashboard import PLUGIN_ID
from custom_components.vtherm_smart_boiler.panel import (
    DASHBOARD_MODULE,
    FALLBACK_TITLE,
    FRONTEND_DIR,
    PANEL_ELEMENT,
    PANEL_MODULE,
    TRANSLATIONS_DIR,
    module_version,
    page_texts,
    sidebar_title,
)

ROOT = Path(__file__).parent.parent
PACKAGE = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
# The user's consents of 2026-11-18: these packages and what they depend on, nothing else —
# Playwright for the page's screenshots only; and of 2026-12-06 (plan-vtherm-dashboard.md,
# decision 5): the VTherm Dashboard's SDK, and happy-dom for the tests that draw through its
# fake dashboard.
CONSENTED = {
    "lit",
    "typescript",
    "vite",
    "vitest",
    "playwright",
    "@vtherm/dashboard-sdk",
    "happy-dom",
}
DASHBOARD_SOURCE = ROOT / "frontend" / "src" / "dashboard"


def flatten(texts: dict, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in texts.items():
        if isinstance(value, dict):
            out.update(flatten(value, f"{prefix}{key}."))
        else:
            out[f"{prefix}{key}"] = value
    return out


def texts(language: str) -> dict[str, str]:
    return flatten(json.loads((TRANSLATIONS_DIR / f"{language}.json").read_text("utf-8")))


def test_the_built_page_ships_with_the_plugin() -> None:
    module = (FRONTEND_DIR / PANEL_MODULE).read_text(encoding="utf-8")
    assert f'"{PANEL_ELEMENT}"' in module  # the element the sidebar asks for
    assert len(module_version()) == 12


def test_the_bundled_packages_licenses_ship_with_it() -> None:
    licenses = (FRONTEND_DIR / "THIRD_PARTY_LICENSES.txt").read_text(encoding="utf-8")
    assert "lit 3.3.3 (BSD-3-Clause)" in licenses
    assert "Redistribution and use in source and binary forms" in licenses
    # The dashboard's SDK, Apache-2.0: its license and the NOTICE it asks to keep (4(d)).
    assert "@vtherm/dashboard-sdk 0.3.0 (Apache-2.0)" in licenses
    assert "Apache License" in licenses
    assert "Copyright 2026 Remi BONNET" in licenses


def test_the_dashboard_module_ships_with_the_plugin() -> None:
    """plan-vtherm-dashboard.md, VD2: the module the plugin declares to the VTherm Dashboard
    (``dashboard.py``) ships beside the page's; it registers under the plugin's identifier, names
    the page's module — the one the cards load — and the element the page's module defines for
    it."""
    module = (FRONTEND_DIR / DASHBOARD_MODULE).read_text(encoding="utf-8")
    page = (FRONTEND_DIR / PANEL_MODULE).read_text(encoding="utf-8")
    tags = (DASHBOARD_SOURCE / "tags.ts").read_text(encoding="utf-8")
    start = (DASHBOARD_SOURCE / "start.ts").read_text(encoding="utf-8")
    assert f'export const PLUGIN_ID = "{PLUGIN_ID}";' in tags
    assert f'export const MAIN_MODULE = "{PANEL_MODULE}";' in start
    assert f'"{PLUGIN_ID}"' in module
    assert PANEL_MODULE in module
    # The overview page (VD2) and the thermostat widget (VD5).
    for tag in ("vtherm-smart-boiler-dashboard-overview", "vtherm-smart-boiler-dashboard-room"):
        assert tag in tags
        assert tag in module
        assert tag in page
    assert len(module_version(DASHBOARD_MODULE)) == 12
    assert module_version(DASHBOARD_MODULE) != module_version()


def test_the_page_has_english_and_polish() -> None:
    assert sorted(p.stem for p in TRANSLATIONS_DIR.glob("*.json")) == ["en", "pl"]


@pytest.mark.parametrize("language", ["pl"])
def test_same_keys_in_every_language(language: str) -> None:
    source, other = texts("en"), texts(language)
    assert sorted(other) == sorted(source)
    assert all(value.strip() for value in other.values())


def test_the_sidebar_title_is_in_home_assistants_language() -> None:
    assert sidebar_title("pl") == "Kocioł"
    assert sidebar_title("pl-PL") == "Kocioł"
    assert sidebar_title("en") == "Boiler"
    assert sidebar_title("de") == "Boiler"  # no German: English
    assert FALLBACK_TITLE == texts("en")["panel.title"]


def test_the_page_uses_only_the_consented_packages_at_exact_versions() -> None:
    direct = {**PACKAGE.get("dependencies", {}), **PACKAGE.get("devDependencies", {})}
    assert set(direct) == CONSENTED
    for name, version in direct.items():
        assert version[0].isdigit(), f"{name} {version}: an exact version"
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
    root = lock["packages"][""]
    assert {**root.get("dependencies", {}), **root.get("devDependencies", {})} == direct


def test_an_unreadable_translation_falls_back(tmp_path: Path, monkeypatch) -> None:
    """A file that is not JSON, not an object, or has no title is passed over; with none left
    the fixed English title stands."""
    from custom_components.vtherm_smart_boiler import panel

    (tmp_path / "pl.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "fr.json").write_text("[]", encoding="utf-8")
    (tmp_path / "en.json").write_text('{"panel": {"title": "  "}}', encoding="utf-8")
    monkeypatch.setattr(panel, "TRANSLATIONS_DIR", tmp_path)
    assert panel.sidebar_title("pl") == FALLBACK_TITLE
    assert panel.sidebar_title("fr") == FALLBACK_TITLE
    (tmp_path / "en.json").write_text('{"panel": {"title": "Boiler room"}}', encoding="utf-8")
    assert panel.sidebar_title("pl") == "Boiler room"


def test_the_page_texts_are_read_in_home_assistants_language(tmp_path: Path, monkeypatch) -> None:
    """``plan-mcp.md``, M2: the AI assistants' tools tell their codes in the page's own texts,
    in Home Assistant's language — "pl-PL" as "pl", English under every language, an unknown one
    in English; by dotted key, as the page looks them up. A text missing, blank, or in a file
    that cannot be read is English's."""
    from custom_components.vtherm_smart_boiler import panel

    assert page_texts("pl") == texts("pl")
    assert page_texts("pl-PL") == texts("pl")
    assert page_texts("de") == page_texts("en") == texts("en")
    (tmp_path / "en.json").write_text(
        '{"panel": {"title": "Boiler", "loading": "Loading"}, "n": 1}', encoding="utf-8"
    )
    (tmp_path / "pl.json").write_text('{"panel": {"title": "  "}}', encoding="utf-8")
    (tmp_path / "fr.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(panel, "TRANSLATIONS_DIR", tmp_path)
    assert panel.page_texts("pl") == {"panel.title": "Boiler", "panel.loading": "Loading"}
    assert panel.page_texts("fr") == panel.page_texts("en")


@pytest.mark.parametrize("language", ["en", "pl"])
def test_each_number_the_page_changes_says_what_it_does(language: str) -> None:
    """I14.12 (the owner's decision 8, notes 12 and 18): every number the page changes has its
    label and a short text on what it does and what it risks, in every language."""
    from custom_components.vtherm_smart_boiler.config_flow import PAGE_KEYS

    found = texts(language)
    for key in PAGE_KEYS:
        assert found[f"curve.param.{key}"].strip(), key
        assert len(found[f"curve.help.{key}"]) > 60, key


def test_the_curves_texts_say_what_moves_and_what_it_costs() -> None:
    """SB-12 (I14.9, I14.11), now on the page: too steep a curve wastes gas; N18: the shift says
    what it moves and where; N30: the VT tile's one sentence, shown at a device threshold of 1
    only (the owner, 2026-12-04), and a threshold of 0 read as off, as VT reads it."""
    found = texts("en")
    assert "Too steep wastes gas" in found["curve.help.slope"]
    assert "same amount at every outdoor temperature" in found["curve.help.shift"]
    assert "a single valve held slightly open" in found["vt_thresholds.hint_one"]
    assert "a threshold of 0 is off" in found["vt_thresholds.hint"]


def test_a_missing_page_gets_a_version_anyway(tmp_path: Path, monkeypatch) -> None:
    from custom_components.vtherm_smart_boiler import panel

    monkeypatch.setattr(panel, "FRONTEND_DIR", tmp_path)
    assert panel.module_version() == "missing"


@pytest.mark.parametrize("language", ["en", "pl"])
def test_every_reason_heat_now_is_refused_is_told_on_the_page(language: str) -> None:
    """I14.21: the tile says why the built-in "heat now" cannot run, for every reason the plugin
    gives."""
    from custom_components.vtherm_smart_boiler.core.heat_now import Refusal

    found = texts(language)
    for refusal in Refusal:
        assert found[f"hot_water.heat_now_refusal.{refusal.value}"].strip(), refusal


@pytest.mark.parametrize("language", ["en", "pl"])
def test_every_window_the_plugin_refuses_is_told_on_the_page(language: str) -> None:
    """I18.1: the page tells in its own words why the plugin refuses a range — for every code the
    ``burns`` command refuses a window with, and for no other."""
    from custom_components.vtherm_smart_boiler.websocket_api import WINDOW_REFUSALS

    found = texts(language)
    told = {key.removeprefix("range.refused.") for key in found if key.startswith("range.refused.")}
    assert told == set(WINDOW_REFUSALS)
    for code in WINDOW_REFUSALS:
        assert found[f"range.refused.{code}"].strip(), code
    page = (ROOT / "frontend" / "src" / "range.ts").read_text(encoding="utf-8")
    assert all(f'"{code}"' in page for code in WINDOW_REFUSALS)


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_journal_tells_every_alarm_cause_and_end(language: str) -> None:
    """I20.5: every alarm the journal can name has its own text for a start without a finding;
    every start's and stop's cause and every end's reason has its words."""
    from custom_components.vtherm_smart_boiler.control import ControlAlarm
    from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind
    from custom_components.vtherm_smart_boiler.core.journal import Cause, Ended

    found = texts(language)
    subjects = [f"alarm_{kind.value}" for kind in (*AlarmKind, *ControlAlarm)]
    for subject in (*subjects, "long_burn", "rooms_keep_calling", "outdoor_sensor_problem"):
        assert found[f"journal.about_{subject}"].strip(), subject
    for cause in Cause:
        assert found[f"journal.started_{cause.value}"].strip(), cause
    for cause in (Cause.HOME_ASSISTANT, Cause.RELOAD, Cause.SETTINGS, Cause.DISABLED):
        assert found[f"journal.stopped_{cause.value}"].strip(), cause
    for ended in Ended:
        assert found[f"journal.ended_{ended.value}"].strip(), ended


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_thermostat_widget_tells_every_window_and_every_kind_of_thermostat(
    language: str,
) -> None:
    """plan-vtherm-dashboard.md, VD5: the thermostat widget has words for every window state the
    ``zone`` command gives, and for each thermostat it shows that is no room — one VT's central
    boiler leaves out (naming VT's own setting), one left out on purpose, and a parent."""
    from custom_components.vtherm_smart_boiler.vtherm_link import ThermostatRole
    from custom_components.vtherm_smart_boiler.websocket_api import WINDOW_STATES

    found = texts(language)
    widget = "dashboard.widget.room"
    for state in WINDOW_STATES:
        assert found[f"{widget}.window_{state}"].strip(), state
    for role in (ThermostatRole.OUTSIDE, ThermostatRole.PARENT):
        assert found[f"{widget}.{role.value}"].strip(), role
    assert found[f"{widget}.outside_on_purpose"].strip()
    assert "{names}" in found[f"{widget}.parent"]
    # VT's own label for the setting, the same in VT 10.4.0 to 12.0.0-beta1 and in the
    # dashboard's own forms (English there, as the dashboard has no Polish).
    assert "Used by central boiler" in found[f"{widget}.outside"]
    page = (ROOT / "frontend" / "src" / "dashboard-room.ts").read_text(encoding="utf-8")
    assert all(f'"{state}"' in page for state in WINDOW_STATES)
