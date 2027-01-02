"""The Boiler page's files (``docs/en/development/plans/plan-i10-boiler-page.md``, I10.1): the built
page and its licenses ship with the plugin; its texts exist in every language with the same keys;
the sidebar title is read from them; and the page's packages are the ones the user consented to, at
exact versions (CLAUDE.md)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from custom_components.vtherm_smart_boiler.dashboard import PLUGIN_ID
from custom_components.vtherm_smart_boiler.panel import (
    DASHBOARD_MODULE,
    FRONTEND_DIR,
    PANEL_ELEMENT,
    PANEL_MODULE,
    SIDEBAR_TITLE,
    TRANSLATIONS_DIR,
    module_version,
    page_texts,
)

ROOT = Path(__file__).parent.parent
PACKAGE = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
# The user's consents of 2026-11-18: these packages and what they depend on, nothing else —
# Playwright for the page's screenshots only; and of 2026-12-06 (plan-vd-vtherm-dashboard.md,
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
    assert "@vtherm/dashboard-sdk 0.5.2 (Apache-2.0)" in licenses
    assert "Apache License" in licenses
    assert "Copyright 2026 Remi BONNET" in licenses


def test_the_dashboard_module_ships_with_the_plugin() -> None:
    """plan-vd-vtherm-dashboard.md, VD2: the module the plugin declares to the VTherm Dashboard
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


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_page_is_named_smart_boiler_in_every_language(language: str) -> None:
    """The owner's decision of 2026-12-08: the sidebar's title, the page's heading, the VTherm
    Dashboard's tab and its settings' title are the plugin's name in every language."""
    assert SIDEBAR_TITLE == "Smart Boiler"
    found = texts(language)
    for key in ("panel.title", "dashboard.tab.title", "dashboard.config.title"):
        assert found[key] == SIDEBAR_TITLE, key


def test_the_page_uses_only_the_consented_packages_at_exact_versions() -> None:
    direct = {**PACKAGE.get("dependencies", {}), **PACKAGE.get("devDependencies", {})}
    assert set(direct) == CONSENTED
    for name, version in direct.items():
        assert version[0].isdigit(), f"{name} {version}: an exact version"
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
    root = lock["packages"][""]
    assert {**root.get("dependencies", {}), **root.get("devDependencies", {})} == direct


def test_the_page_texts_are_read_in_home_assistants_language(tmp_path: Path, monkeypatch) -> None:
    """``plan-m-mcp.md``, M2: the AI assistants' tools tell their codes in the page's own texts,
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
def test_every_reason_a_hot_water_request_is_refused_is_told_on_the_page(language: str) -> None:
    """I22.3: the tile says why a press of "Heat hot water now" is refused, for every reason the
    plugin gives (the page's key: agent B's, aligned at the merge)."""
    from custom_components.vtherm_smart_boiler.core.hot_water_request import Refusal

    found = texts(language)
    for refusal in Refusal:
        assert found[f"hot_water.request_refusal.{refusal.value}"].strip(), refusal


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


def test_the_page_knows_every_kind_the_journal_keeps() -> None:
    """Every kind the plugin's journal keeps is one the page knows and puts in a group — so no
    entry the plugin writes is shown as an unknown kind (as the AI tools' words are checked for
    every kind in ``tests/integration/test_llm.py``)."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    page = (ROOT / "frontend" / "src" / "journal.ts").read_text(encoding="utf-8")
    for kind in Kind:
        assert f'| "{kind.value}"' in page, kind
        assert f'{kind.value}: "' in page, kind


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_journal_tells_heating_held_through_vts_delay(language: str) -> None:
    """I23.2: the journal's entry for heating held through VT's activation delay has its title,
    and the page knows the kind and puts it with the heat call."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    assert texts(language)[f"journal.{Kind.DELAY_HOLD.value}"].strip()
    page = (ROOT / "frontend" / "src" / "journal.ts").read_text(encoding="utf-8")
    assert f'| "{Kind.DELAY_HOLD.value}"' in page
    assert f'{Kind.DELAY_HOLD.value}: "call"' in page


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_journal_tells_a_hand_back_not_confirmed_at_the_stop(language: str) -> None:
    """The stop's own hand-back that its device did not show before the stop has its own title,
    never "handed back"; the page knows the kind, puts it with control and marks it."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    kind = Kind.HAND_BACK_UNCONFIRMED.value
    found = texts(language)
    assert found[f"journal.{kind}"].strip()
    assert found[f"journal.{kind}"] != found[f"journal.{Kind.HANDED_BACK.value}"]
    page = (ROOT / "frontend" / "src" / "journal.ts").read_text(encoding="utf-8")
    assert f'| "{kind}"' in page
    assert f'{kind}: "control"' in page
    view = (ROOT / "frontend" / "src" / "journal-view.ts").read_text(encoding="utf-8")
    assert f".marker.{kind} {{" in view


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_journal_tells_the_hold_of_vts_off_moving(language: str) -> None:
    """I26.2: the journal's entry for the hold of VT's "off" moving has its title and its words
    for "was" and every rule the hold follows; the page knows the kind and puts it with
    control."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind
    from custom_components.vtherm_smart_boiler.core.off_hold import HoldSource

    found = texts(language)
    kind = Kind.VT_OFF_HOLD.value
    for key in (kind, f"{kind}_plain", f"{kind}_was", *(f"{kind}_{s.value}" for s in HoldSource)):
        assert found[f"journal.{key}"].strip(), key
    page = (ROOT / "frontend" / "src" / "journal.ts").read_text(encoding="utf-8")
    assert f'| "{kind}"' in page
    assert f'{kind}: "control"' in page
    view = (ROOT / "frontend" / "src" / "journal-view.ts").read_text(encoding="utf-8")
    assert f'case "{kind}":' in view


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_journal_tells_a_valve_held_open_and_every_cause_that_ends_it(language: str) -> None:
    """W9 (R41): the journal's two entries of a valve held open for the boiler's pump have their
    titles, one put with control each, and every cause that can end a hold has words of its own —
    no two the same. Only a cause for which a hold never begins (R33 to R35) needs none; a cause
    added to ``Cause`` fails here until it has its words or is named among those."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind
    from custom_components.vtherm_smart_boiler.core.valve_hold import Cause

    never_begun = {
        Cause.NOT_REGULATION,
        Cause.NOT_CLOSING,
        Cause.STILL_CLOSING,
        Cause.FIRST_WRITING,
        Cause.NO_READING,
        Cause.OUT_OF_RANGE,
        Cause.NEARLY_SHUT,
        Cause.NO_RUN,
        Cause.NOT_STORED,
    }
    found = texts(language)
    page = (ROOT / "frontend" / "src" / "journal.ts").read_text(encoding="utf-8")
    for kind in (Kind.VALVE_HOLD.value, Kind.VALVE_HOLD_END.value):
        assert found[f"journal.{kind}"].strip(), kind
        assert f'{kind}: "control"' in page, kind
    prefix = f"journal.{Kind.VALVE_HOLD_END.value}_"
    told = {key.removeprefix(prefix): words for key, words in found.items() if prefix in key}
    assert set(told) == {cause.value for cause in Cause if cause not in never_begun}
    assert all(words.strip() for words in told.values())
    assert len(set(told.values())) == len(told)
    assert not [cause for cause, words in told.items() if "{" in words or "_" in words]


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_page_tells_every_mixing_valve_state_and_its_journal(language: str) -> None:
    """I28.5: every state a mixing valve's drive can be in and every cause of its safety close
    has the page's words, and the page knows them, and how the valve is driven; the journal's
    entries for the circuit's target and the safety close have their titles, and the page knows
    the two kinds, the target with the water, the close with control."""
    from custom_components.vtherm_smart_boiler.core.installation import MixingDrive
    from custom_components.vtherm_smart_boiler.core.journal import Kind
    from custom_components.vtherm_smart_boiler.core.mixing import DriveState, SafetyCause

    found = texts(language)
    for state in DriveState:
        assert found[f"mixing.state_{state.value}"].strip(), state
    for cause in SafetyCause:
        assert found[f"mixing.safety_{cause.value}"].strip(), cause
        assert found[f"journal.mixing_closed_{cause.value}"].strip(), cause
    for key in ("first", "plain", "detail"):
        assert found[f"journal.mixing_target_{key}"].strip(), key
    page = (ROOT / "frontend" / "src" / "mixing.ts").read_text(encoding="utf-8")
    for code in (*DriveState, *SafetyCause, *MixingDrive):
        assert f'"{code.value}"' in page, code
    journal = (ROOT / "frontend" / "src" / "journal.ts").read_text(encoding="utf-8")
    view = (ROOT / "frontend" / "src" / "journal-view.ts").read_text(encoding="utf-8")
    for kind, group in ((Kind.MIXING_TARGET, "water"), (Kind.MIXING_CLOSED, "control")):
        assert found[f"journal.{kind.value}"].strip(), kind
        assert f'| "{kind.value}"' in journal
        assert f'{kind.value}: "{group}"' in journal
        assert f'case "{kind.value}":' in view
    # The AI assistants' tools read an entry's words by its kind and cause, filling only the value
    # and the one before (``llm.py``): the circuit is put first by a text of its own.
    for key in ("mixing_target", "mixing_target_first", "mixing_target_plain", "mixing_closed"):
        leftover = re.sub(r"\{(value|previous)\}", "", found[f"journal.{key}"])
        assert "{" not in leftover, key
    assert found["journal.mixing_circuit"].count("{circuit}") == 1


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_journal_does_not_say_the_mixing_valve_closed(language: str) -> None:
    """W41 (after the code's critique): the entry tells that a safety close was asked for, not
    that the valve closed — the plugin cannot know it did, and the sensor may be lost. Neither
    the entry's title nor its causes say "closed"."""
    found = texts(language)
    closed = {"en": r"\bclosed\b", "pl": r"zamkni[ęe]t(y|a|e|o)"}[language]
    for key in (
        "journal.mixing_closed",
        "journal.mixing_closed_too_hot",
        "journal.mixing_closed_sensor_lost",
    ):
        text = found[key]
        assert text.strip(), key
        assert not re.search(closed, text, re.IGNORECASE), (key, text)


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_thermostat_widget_tells_every_window_and_every_kind_of_thermostat(
    language: str,
) -> None:
    """plan-vd-vtherm-dashboard.md, VD5: the thermostat widget has words for every window state the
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
