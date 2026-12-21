"""The plugin in the VTherm Dashboard (``docs/en/development/plans/plan-vd-vtherm-dashboard.md``,
VD1): declared to VT's API where the dashboard is loaded and the API can take it, with the
dashboard module's address on the plugin's own path — which names the page's module by the very
address the cards load, so the browser runs that module once — and the dashboard versions of
decision 4; once per run; withdrawn at the unload; a refusal logged once and never raised;
nothing at all, and no log, without the dashboard. The tests have no frontend package, so its
functions and the HTTP server are stand-ins here, and VT's API is the ``vtherm_api`` the tests
install (0.9.0, without UI plugins), given ``vtherm_api`` 0.11's registry where a test needs it."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_COMPONENT_LOADED
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from vtherm_api.vtherm_api import VThermAPI

from custom_components.vtherm_smart_boiler import dashboard
from custom_components.vtherm_smart_boiler.const import DOMAIN, VT_DOMAIN
from custom_components.vtherm_smart_boiler.panel import (
    DASHBOARD_MODULE,
    PANEL_MODULE,
    STATIC_URL,
    module_version,
)

from .test_panel import started

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DASHBOARD = "vtherm_dashboard"


class UiRegistry:
    """``vtherm_api``'s registry of the dashboard's plugins, as its code shows it (0.11.0 to
    0.14.1, ``VThermAPI.register_ui_plugin``): the same declaration again changes nothing,
    another one under the same identifier raises ``ValueError`` and keeps the first; an unknown
    identifier is ignored when withdrawn."""

    def __init__(self) -> None:
        self.plugins: dict[str, tuple[str, str]] = {}
        self.calls: list[tuple[str, str]] = []

    def register_ui_plugin(
        self,
        plugin_id: str,
        js_url: str,
        dashboard_version: str,
        *,
        requires: Any = None,
        load_after: Any = None,
        load_before: Any = None,
    ) -> None:
        self.calls.append(("register", plugin_id))
        declared = (js_url, dashboard_version)
        if self.plugins.get(plugin_id, declared) != declared:
            raise ValueError(f"A UI plugin with the identifier '{plugin_id}' is already registered")
        self.plugins[plugin_id] = declared

    def unregister_ui_plugin(self, plugin_id: str) -> None:
        self.calls.append(("unregister", plugin_id))
        self.plugins.pop(plugin_id, None)


@pytest.fixture(autouse=True)
def fresh_api() -> Iterator[None]:
    yield
    VThermAPI.reset_vtherm_api()


@pytest.fixture
def frontend(hass: HomeAssistant) -> Iterator[MagicMock]:
    """Home Assistant's frontend as running; the module the cards load on every page."""
    hass.config.components.add("frontend")
    hass.http = MagicMock()
    hass.http.async_register_static_paths = AsyncMock()
    with (
        patch("homeassistant.components.panel_custom.async_register_panel"),
        patch("homeassistant.components.frontend.async_remove_panel"),
        patch("homeassistant.components.frontend.add_extra_js_url") as add_script,
        patch("homeassistant.components.frontend.remove_extra_js_url"),
    ):
        yield add_script


def vt_api(hass: HomeAssistant, registry: UiRegistry | None) -> VThermAPI:
    """VT set up, its API created; ``registry``: the API takes the dashboard's plugins."""
    hass.config.components.add(VT_DOMAIN)
    api = VThermAPI.get_vtherm_api(hass)
    if registry is not None:
        api.register_ui_plugin = registry.register_ui_plugin  # type: ignore[attr-defined]
        api.unregister_ui_plugin = registry.unregister_ui_plugin  # type: ignore[attr-defined]
    return api


def dashboard_loaded(hass: HomeAssistant) -> None:
    hass.config.components.add(DASHBOARD)


def own_logs(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == dashboard.__name__]


async def test_declared_with_the_dashboard_loaded(hass: HomeAssistant, frontend: MagicMock) -> None:
    """The dashboard's module on the plugin's own path, its address changing with its content;
    its query names the page's module by the version of the address the cards load, so the
    module it imports is the one already running; the whole 0.x line of the dashboard."""
    registry = UiRegistry()
    vt_api(hass, registry)
    dashboard_loaded(hass)
    await started(hass)
    (_hass, cards_url) = frontend.call_args.args
    url, versions = registry.plugins[DOMAIN]
    assert versions == ">=0.3.0-0,<1.0"
    assert url == (
        f"{STATIC_URL}/{DASHBOARD_MODULE}?v={module_version(DASHBOARD_MODULE)}"
        f"&panel={module_version()}"
    )
    assert cards_url == f"{STATIC_URL}/{PANEL_MODULE}?v={module_version()}"
    assert registry.calls == [("register", DOMAIN)]


async def test_nothing_and_no_log_without_the_dashboard(
    hass: HomeAssistant, frontend: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    registry = UiRegistry()
    vt_api(hass, registry)
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert registry.calls == []
    assert own_logs(caplog) == []


async def test_nothing_with_an_api_without_the_dashboards_plugins(
    hass: HomeAssistant,
    frontend: MagicMock,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``vtherm_api`` older than 0.11.0: no method, nothing declared, nothing raised, nothing
    above a debug line. The method is taken away here, so the test holds whatever version is
    installed — the pinned 0.9.0 has none, the early warning's newest has it."""
    api = vt_api(hass, None)
    for owner in type(api).__mro__:  # where the installed version defines it, if it does
        if "register_ui_plugin" in vars(owner):
            monkeypatch.delattr(owner, "register_ui_plugin")
    assert not hasattr(api, "register_ui_plugin")
    dashboard_loaded(hass)
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert [r for r in own_logs(caplog) if r.levelno > logging.DEBUG] == []


async def test_nothing_before_vt_has_its_api(hass: HomeAssistant, frontend: MagicMock) -> None:
    """No bare API is created for the dashboard: ``get_vtherm_api`` would leave VT one."""
    dashboard_loaded(hass)
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.data.get(VT_DOMAIN) is None


async def test_nothing_without_the_frontend(hass: HomeAssistant) -> None:
    """A minimal setup: nothing serves the module, so nothing is declared."""
    registry = UiRegistry()
    vt_api(hass, registry)
    dashboard_loaded(hass)
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert registry.calls == []


async def test_a_dashboard_set_up_later_gets_the_plugin(
    hass: HomeAssistant, frontend: MagicMock
) -> None:
    """The dashboard installed while the plugin runs: declared as it loads, no reload needed;
    another component loading changes nothing."""
    registry = UiRegistry()
    vt_api(hass, registry)
    entry = await started(hass)
    hass.bus.async_fire(EVENT_COMPONENT_LOADED, {"component": "weather"})
    await hass.async_block_till_done()
    assert registry.calls == []
    dashboard_loaded(hass)
    hass.bus.async_fire(EVENT_COMPONENT_LOADED, {"component": DASHBOARD})
    await hass.async_block_till_done()
    assert DOMAIN in registry.plugins
    hass.bus.async_fire(EVENT_COMPONENT_LOADED, {"component": DASHBOARD})
    await hass.async_block_till_done()
    assert registry.calls == [("register", DOMAIN)]  # once per run
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert registry.plugins == {}


async def test_a_setup_retry_declares_once(
    hass: HomeAssistant, frontend: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first setup fails before its end, as a first refresh that cannot compute makes it
    retry: nothing is declared; the retry that succeeds declares once."""
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    from .test_panel import boiler_of
    from .test_setup import entry_for

    registry = UiRegistry()
    vt_api(hass, registry)
    dashboard_loaded(hass)
    original = SmartBoilerCoordinator._compute

    def failing(self: SmartBoilerCoordinator, now: float) -> Any:
        raise RuntimeError("the monitor cannot compute")

    monkeypatch.setattr(SmartBoilerCoordinator, "_compute", failing)
    entry: MockConfigEntry = entry_for(boiler_of(hass))
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert registry.calls == []
    monkeypatch.setattr(SmartBoilerCoordinator, "_compute", original)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert registry.calls == [("register", DOMAIN)]


async def test_a_reload_withdraws_and_declares_again(
    hass: HomeAssistant, frontend: MagicMock
) -> None:
    registry = UiRegistry()
    vt_api(hass, registry)
    dashboard_loaded(hass)
    entry = await started(hass)
    declared = registry.plugins[DOMAIN]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert registry.calls == [("register", DOMAIN), ("unregister", DOMAIN), ("register", DOMAIN)]
    assert registry.plugins == {DOMAIN: declared}


async def test_the_unload_withdraws(hass: HomeAssistant, frontend: MagicMock) -> None:
    """Gone with the entry: withdrawn from the API it was declared to, and a dashboard that loads
    afterwards gets nothing."""
    registry = UiRegistry()
    vt_api(hass, registry)
    dashboard_loaded(hass)
    entry = await started(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.plugins == {}
    hass.bus.async_fire(EVENT_COMPONENT_LOADED, {"component": DASHBOARD})
    await hass.async_block_till_done()
    assert registry.calls == [("register", DOMAIN), ("unregister", DOMAIN)]


async def test_a_refusal_is_logged_once_and_never_raised(
    hass: HomeAssistant, frontend: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    """The same identifier already declared otherwise: the entry runs, one warning in the whole
    run of Home Assistant, and the other declaration is left as it is — never withdrawn."""
    registry = UiRegistry()
    registry.plugins[DOMAIN] = ("/elsewhere.js", ">=0.1")
    vt_api(hass, registry)
    dashboard_loaded(hass)
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await hass.config_entries.async_unload(entry.entry_id)
    warnings = [r for r in own_logs(caplog) if r.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert "already" in warnings[0].getMessage()
    assert registry.plugins == {DOMAIN: ("/elsewhere.js", ">=0.1")}
    assert ("unregister", DOMAIN) not in registry.calls


@pytest.mark.parametrize(
    "how", ["raises", "not_callable", "unreadable", "unregister_raises", "unregister_missing"]
)
async def test_an_api_that_misbehaves_stops_nothing(
    hass: HomeAssistant,
    frontend: MagicMock,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    how: str,
) -> None:
    """VT's API is input too (CLAUDE.md, negative tests): a method that raises something else, a
    method that is not one, an API that cannot even be asked, a withdrawal that raises or is
    missing — the entry runs, through a reload and the unload, with at most one warning."""
    api = vt_api(hass, None)
    calls: list[str] = []
    if how.startswith("unregister"):
        registry = UiRegistry()
        api.register_ui_plugin = registry.register_ui_plugin  # type: ignore[attr-defined]
        if how == "unregister_raises":

            def unregister(_id: str) -> None:
                calls.append("unregister")
                raise RuntimeError("the registry is broken")

            api.unregister_ui_plugin = unregister  # type: ignore[attr-defined]
    elif how == "raises":

        def register(*_args: Any, **_kwargs: Any) -> None:
            calls.append("register")
            raise RuntimeError("the registry is broken")

        api.register_ui_plugin = register  # type: ignore[attr-defined]
        api.unregister_ui_plugin = lambda _id: calls.append("unregister")  # type: ignore[attr-defined]
    elif how == "not_callable":
        api.register_ui_plugin = "not a method"  # type: ignore[attr-defined]
    else:

        def unreadable(self: VThermAPI, name: str) -> Any:
            if name == "register_ui_plugin":
                raise RuntimeError("cannot be asked")
            return object.__getattribute__(self, name)

        monkeypatch.setattr(VThermAPI, "__getattribute__", unreadable)
    dashboard_loaded(hass)
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert len([r for r in own_logs(caplog) if r.levelno >= logging.WARNING]) <= 1
    if how == "raises":
        assert calls == ["register", "register"]  # asked again after the reload, never withdrawn
    elif how == "unregister_raises":
        assert calls == ["unregister", "unregister"]
    else:
        assert calls == []


async def test_an_api_that_cannot_be_got_stops_nothing(
    hass: HomeAssistant, frontend: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VT's API there, but ``get_vtherm_api`` fails: nothing declared, the entry runs."""
    registry = UiRegistry()
    vt_api(hass, registry)
    dashboard_loaded(hass)

    def broken(_hass: HomeAssistant | None = None) -> VThermAPI:
        raise RuntimeError("no API")

    monkeypatch.setattr(VThermAPI, "get_vtherm_api", broken)
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert registry.calls == []
