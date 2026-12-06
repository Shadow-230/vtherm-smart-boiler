"""The device templates in Home Assistant: the shipped files are read once per run, in an
executor; a file that fails its check is left out and raises a repair issue (T3). What each
connection can do comes from them (T4): the setup, the setup and options forms and an entry's
migration read them before anything looks it up; a connection no checked file gives monitors
only (control's side: ``test_control.py``)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import device_template_loader as loader
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import (
    Connection,
    ControlMode,
    connection_abilities,
    connection_modes,
    offered_connections,
    use_device_files,
)
from custom_components.vtherm_smart_boiler.core import device_template as dt
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler
from .test_setup import entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def _template_issues(hass: HomeAssistant) -> dict[str, ir.IssueEntry]:
    issues = ir.async_get(hass).issues
    return {
        issue_id: issue
        for (domain, issue_id), issue in issues.items()
        if domain == DOMAIN and issue_id.startswith(loader.ISSUE)
    }


async def test_the_files_are_read_once_at_setup(hass: HomeAssistant) -> None:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    loaded = hass.data[loader.DATA_KEY]
    assert len(loaded.templates) == 7
    assert loaded.broken == ()
    assert _template_issues(hass) == {}
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.data[loader.DATA_KEY] is loaded  # read once per run


async def test_a_failing_read_does_not_stop_the_setup(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fails(_hass: HomeAssistant) -> None:
        raise RuntimeError("no files")

    monkeypatch.setattr(loader, "async_device_templates", fails)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED


async def test_a_broken_file_raises_a_repair_issue(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    folder = tmp_path / "device_templates"
    folder.mkdir()
    (folder / "relay.yaml").write_text(
        (loader.FOLDER / "relay.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    otgw = (loader.FOLDER / "otgw.yaml").read_text(encoding="utf-8")
    (folder / "otgw.yaml").write_text(otgw.replace("min_c: 8", "max_c: 90"), encoding="utf-8")
    read = loader.load_templates
    monkeypatch.setattr(loader, "load_templates", lambda: read(folder))
    loaded = await loader.async_device_templates(hass)
    assert [t.id for t in loaded.templates] == ["relay"]
    assert list(loaded.abilities()) == [Connection.RELAY]
    # T4: what the code looks up is the read's — the gateway monitors only.
    assert connection_modes(Connection.OPENTHERM_GW) == (ControlMode.MONITOR,)
    assert connection_modes(Connection.RELAY) == (ControlMode.ON_OFF, ControlMode.MONITOR)
    issues = _template_issues(hass)
    assert list(issues) == [f"{loader.ISSUE}_otgw"]
    issue = issues[f"{loader.ISSUE}_otgw"]
    assert issue.translation_key == loader.ISSUE
    assert issue.severity is ir.IssueSeverity.ERROR
    assert not issue.is_persistent
    assert issue.translation_placeholders is not None
    assert issue.translation_placeholders["file"] == "otgw.yaml"
    assert "max_c" in issue.translation_placeholders["problem"]
    assert len(issue.translation_placeholders["problem"]) <= loader.PROBLEM_LENGTH
    assert await loader.async_device_templates(hass) is loaded


async def test_a_route_through_a_cloud_is_refused(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A route that controls through an integration whose manifest says "cloud" leaves its
    file out; an integration Home Assistant does not know counts as local."""
    import homeassistant.loader as ha_loader

    async def integration(_hass: HomeAssistant, domain: str) -> Any:
        if domain == "esphome":
            raise ha_loader.IntegrationNotFound(domain)
        return SimpleNamespace(iot_class="cloud_polling" if domain == "mqtt" else "local_push")

    monkeypatch.setattr(ha_loader, "async_get_integration", integration)
    loaded = await loader.async_device_templates(hass)
    assert sorted(t.id for t in loaded.templates) == [
        "boiler_module", "esphome_opentherm", "other_entity", "read_only", "relay",
    ]  # fmt: skip
    assert sorted((b.name, b.problem.split(":")[0]) for b in loaded.broken) == [
        ("ems_esp.yaml", dt.CLOUD_ROUTE_CONTROLS),
        ("otgw.yaml", dt.CLOUD_ROUTE_CONTROLS),
    ]
    for connection in (Connection.OPENTHERM_GW, Connection.OTGW_MQTT, Connection.EMS_ESP):
        assert connection not in loaded.abilities()
        assert connection_abilities(connection) is None  # it monitors only
    assert sorted(_template_issues(hass)) == [f"{loader.ISSUE}_ems_esp", f"{loader.ISSUE}_otgw"]


def _all_read() -> bool:
    return all(connection_abilities(connection) is not None for connection in offered_connections())


async def test_the_setup_reads_the_files_before_the_options(hass: HomeAssistant) -> None:
    """T4: before the run reads its files, every connection monitors only; the setup reads them
    first."""
    use_device_files({})
    assert connection_modes(Connection.OPENTHERM_GW) == (ControlMode.MONITOR,)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    await setup(hass, entry_for(boiler))
    assert _all_read()


async def test_the_setup_form_reads_the_files_first(hass: HomeAssistant) -> None:
    """T4: a first setup, before any entry has run — the form reads the files before it asks
    anything."""
    use_device_files({})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["step_id"] == "connection"
    assert _all_read()


async def test_the_options_form_reads_the_files_first(hass: HomeAssistant) -> None:
    """T4: the options form reads them too, where nothing has in this run (its setup failed
    before, say)."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    hass.data.pop(loader.DATA_KEY)
    use_device_files({})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    assert _all_read()
    assert loader.DATA_KEY in hass.data


async def test_a_read_that_fails_leaves_every_connection_monitoring(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T4: whatever fails in the read, no connection controls without a checked file, and the
    repair issue names the folder; a later use reads again."""

    async def fails(_hass: HomeAssistant) -> None:
        raise RuntimeError("no files")

    monkeypatch.setattr(loader, "async_device_templates", fails)
    assert await loader.async_read_device_files(hass) is loader.NOTHING_READ
    assert all(connection_abilities(connection) is None for connection in offered_connections())
    assert list(_template_issues(hass)) == [f"{loader.ISSUE}_device_templates"]
    monkeypatch.undo()
    loaded = await loader.async_read_device_files(hass)
    assert len(loaded.templates) == 7
    assert _all_read()


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_issue_says_the_connections_stay_at_monitoring(language: str) -> None:
    """T4: the repair issue no longer says that nothing changes — the file's connections stay
    at monitoring only until a plugin update fixes it."""
    path = loader.FOLDER.parent / "translations" / f"{language}.json"
    issue = json.loads(path.read_text(encoding="utf-8"))["issues"][loader.ISSUE]
    words = {
        "en": ("monitoring only", "plugin update", "handed the boiler back"),
        "pl": ("monitorowaniu", "aktualizacja wtyczki", "oddało kocioł"),
    }[language]
    assert all(word in issue["description"] for word in words)
    assert "{file}" in issue["description"]
    assert "{problem}" in issue["description"]
