"""T3 of the device templates: the shipped files are read once per run at the setup, in an
executor; a file that fails its check is left out and raises a repair issue; nothing else
changes — nothing uses the templates yet."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import device_template_loader as loader
from custom_components.vtherm_smart_boiler.const import DOMAIN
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
    assert loaded.control_modes("opentherm_gw") == ("monitor",)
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
    for route in ("opentherm_gw", "otgw_mqtt", "ems_esp"):
        assert loaded.control_modes(route) == ("monitor",)
    assert sorted(_template_issues(hass)) == [f"{loader.ISSUE}_ems_esp", f"{loader.ISSUE}_otgw"]
