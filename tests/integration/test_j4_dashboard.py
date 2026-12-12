"""J4's DB1 (``devenv/j4/vt_dashboard.py``): the plugin in the real VTherm Dashboard of a test
Home Assistant. The scenario runs here as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``): the plugin's real commands, options flow, reload and declaration to VT's
API. Two parts are stand-ins, as the tests have neither: the dashboard — its entry loaded, its
``get_ui_plugins`` answered from what the plugin declared to VT's API, its ``get_thermostats``
from VT's entries — and the browser, which reports each view as the dashboard would show it from
the same state: the plugin loaded while it is declared, the widgets while its entities are
available. DB1 passes on the plugin as it is; it fails where the plugin is not listed, where a
command answers in another shape, and where the browser's console shows an error. Where no browser
runs, it is not run: ``tests/test_j4_dashboard.py``."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import importlib
import sys
from collections.abc import Awaitable, Callable
from typing import Any

import probatio as vol
import pytest
from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import websocket_command
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN, VT_DOMAIN

from .j4_inprocess import InProcessHA, Panels, runner, set_up_api  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401
from .test_dashboard import UiRegistry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DASHBOARD = "vtherm_dashboard"

Browse = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


def dashboard_stand_in(hass: HomeAssistant, registry: UiRegistry) -> None:
    """The VTherm Dashboard as loaded: its entry, and the two commands DB1 asks of it — the
    plugin list from what was declared to VT's API (its native ``core`` first, as the dashboard
    lists it), VT's thermostats from VT's entries, as the dashboard lists them."""
    hass.config.components.add(DASHBOARD)
    MockConfigEntry(
        domain=DASHBOARD, title="VTherm Dashboard", state=ConfigEntryState.LOADED
    ).add_to_hass(hass)

    def entry(plugin_id: str, js_url: str, versions: str, source: str, order: int) -> dict:
        return {
            "id": plugin_id,
            "js_url": js_url,
            "dashboard_version": versions,
            "requires": [],
            "load_after": [],
            "load_before": [],
            "source": source,
            "state": "ready",
            "reason": None,
            "details": {},
            "order": order,
        }

    @websocket_command({vol.Required("type"): f"{DASHBOARD}/get_ui_plugins"})
    @callback
    def get_ui_plugins(
        hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
    ) -> None:
        core = entry(
            "core", "/vtherm_dashboard_static/plugins/core.js?v=0.3.1", "==0.3.1", "native", 0
        )
        installed = [
            entry(plugin_id, url, versions, "installed", order)
            for order, (plugin_id, (url, versions)) in enumerate(registry.plugins.items(), 1)
        ]
        connection.send_result(
            msg["id"], {"dashboard_version": "0.3.1", "plugins": [core, *installed]}
        )

    @websocket_command({vol.Required("type"): f"{DASHBOARD}/get_thermostats"})
    @callback
    def get_thermostats(
        hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
    ) -> None:
        thermostats = [
            {
                "id": found.config_entry_id,
                "name": found.entity_id.removeprefix("climate."),
                "type": "over_switch",
                "read_only": False,
                "device_id": None,
                "climate_entity_id": found.entity_id,
                "area_id": None,
                "area_name": None,
                "floor_name": None,
                "floor_level": None,
            }
            for found in er.async_get(hass).entities.values()
            if found.platform == VT_DOMAIN and found.domain == "climate" and found.config_entry_id
        ]
        connection.send_result(
            msg["id"],
            {"thermostats": thermostats, "has_central_config": False, "central_config_id": None},
        )

    async_register_command(hass, get_ui_plugins)
    async_register_command(hass, get_thermostats)


def vt_entries(hass: HomeAssistant) -> None:
    """Each of VT's climates in a VT config entry of its own, as VT sets a thermostat up: the
    dashboard names a thermostat by that entry."""
    registry = er.async_get(hass)
    for found in list(registry.entities.values()):
        if found.platform == VT_DOMAIN and found.domain == "climate":
            entry = MockConfigEntry(domain=VT_DOMAIN, title=found.entity_id, data={})
            entry.add_to_hass(hass)
            registry.async_update_entity(found.entity_id, config_entry_id=entry.entry_id)


def stand_in_browser(
    hass: HomeAssistant,
    registry: UiRegistry,
    plans: list[dict[str, Any]],
    errors: dict[str, str] | None = None,
) -> Browse:
    """The browser as the dashboard would show each view from Home Assistant's state now: the
    plugin loaded while it is declared to VT's API — its whole definition then —, the widgets
    mounted while one of its entities is available, every other contribution where its view
    shows it, each with the host's props for its hook. ``errors``: a console error in the views of
    that name."""

    async def browse(plan: dict[str, Any]) -> dict[str, Any]:
        if plan.get("probe"):
            return {"browser": True, "views": []}
        plans.append(copy.deepcopy(plan))
        module = sys.modules["vt_dashboard"]
        declared = DOMAIN in registry.plugins
        runs = any(
            found.platform == DOMAIN
            and (state := hass.states.get(found.entity_id)) is not None
            and state.state != "unavailable"
            for found in er.async_get(hass).entities.values()
        )
        views = []
        for view in plan["views"]:
            shown = [c for c in view["expect"] if declared and (runs or c not in module.WIDGETS)]
            mounted = [
                {
                    "id": c,
                    "tag": "x",
                    "failure": None,
                    "rendered": True,
                    "alerts": [],
                    "props": sorted(module.PROPS[module.hook_of(c)]),
                    "language": "2",
                }
                for c in shown
            ]
            error = (errors or {}).get(view["name"])
            views.append(
                {
                    "name": view["name"],
                    "path": view["path"],
                    "width": view["width"],
                    "lang": view["lang"],
                    "location": view["path"],
                    "ready": True,
                    "signed_in": True,
                    "panel": True,
                    "registered": declared,
                    "definition": {h: list(ids) for h, ids in module.CONTRIBUTIONS.items()}
                    if declared
                    else None,
                    "issues": [],
                    "mounted": mounted,
                    "texts": [],
                    "errors": [f"console error: {error}"] if error else [],
                    "blocked": [],
                }
            )
        return {"browser": True, "views": views}

    return browse


async def _db1(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
    *,
    declared: bool = True,
    errors: dict[str, str] | None = None,
    started: Callable[[], None] = lambda: None,
    control_on: bool = False,
) -> tuple[Any, UiRegistry, list[str], list[dict[str, Any]]]:
    """DB1 on the rig with the dashboard's and the browser's stand-ins; ``declared``: whether the
    plugin's declaration reaches VT's API; ``started``: run once the plugin runs; ``control_on``:
    control switched on before DB1 runs."""
    hass = rig.hass
    await set_up_api(hass)
    Panels().install(hass, monkeypatch)
    registry = UiRegistry()
    plugin_dashboard = importlib.import_module(f"custom_components.{DOMAIN}.dashboard")
    monkeypatch.setattr(plugin_dashboard, "_api", lambda _hass: registry if declared else None)
    dashboard_stand_in(hass, registry)
    await start(rig)
    if control_on:
        await rig.switch(True)
        await rig.advance(60)
    vt_entries(hass)
    started()
    ha = await InProcessHA(rig, *admin).open(*clients)
    asked: list[str] = []
    ask = ha.ws_cmd

    async def recorded(payload: dict[str, Any]) -> Any:
        asked.append(payload["type"])
        return await ask(payload)

    monkeypatch.setattr(ha, "ws_cmd", recorded)
    module = runner("vt_dashboard")
    plans: list[dict[str, Any]] = []
    monkeypatch.setattr(module, "browse", stand_in_browser(hass, registry, plans, errors))
    r = sys.modules["run"].Run(ha, await ha.entities())
    await module.DB1(r)
    return r, registry, asked, plans


def failed(r: Any) -> list[str]:
    return [n.removeprefix("FAIL ") for n in r.notes if n.startswith("FAIL")]


async def test_db1_passes_on_the_plugin(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Listed, installed and ready; every command answers as the frontend reads it; the save
    left unanswered is refused, nothing stored; every view at both windows, with every room's;
    after the reload — the declaration withdrawn and made again — listed and mounted again."""
    r, registry, asked, plans = await _db1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, failed(r)
    module = sys.modules["vt_dashboard"]
    zones = [n for n in r.notes if n.startswith("ok   zone for ")]
    assert len(zones) == 3, r.notes  # the rig's three rooms, each a room to the widget
    assert asked.count(f"{DASHBOARD}/get_ui_plugins") == 2  # before and after the reload
    for command in ("alarms", "installation", "settings", "settings/save", "journal"):
        assert f"{DOMAIN}/{command}" in asked, command
    assert asked.count(f"{DOMAIN}/zone") == 3
    # The views: the Overview, the tab's seven pages, three rooms and Configuration, at each
    # window; then the Overview and one room after the reload.
    first, after = plans
    assert [(v["width"], v["lang"]) for v in first["views"]].count((390, "pl")) == 12
    assert len(first["views"]) == 24
    assert [v["expect"] for v in after["views"]] == [list(module.WIDGETS), [module.ROOM_WIDGET]]
    assert "token" not in str(first).lower()  # the token goes in the script's environment only
    assert registry.calls == [("register", DOMAIN), ("unregister", DOMAIN), ("register", DOMAIN)]
    assert any("settings/save with level's form unanswered, refused" in n for n in r.notes)
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED


async def test_db1_never_touches_control_and_reloads_only_with_it_off(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """With control on — a starts measurement running beside it (J4 of 2026-12-10) —, DB1 checks
    everything but the reload, which would hand the boiler back: it is left out and said so, and
    control is still on, never handed back."""
    r, registry, asked, plans = await _db1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        control_on=True,
    )
    assert r.ok, failed(r)
    assert any("not reloaded: control is on" in n for n in r.notes), r.notes
    assert registry.calls == [("register", DOMAIN)]  # no reload: never withdrawn
    assert asked.count(f"{DASHBOARD}/get_ui_plugins") == 1
    assert len(plans) == 1  # the views once, none after a reload
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    assert control is not None
    assert control.enabled
    assert await r.s("control") == "on"


async def test_db1_fails_where_the_plugin_is_not_listed(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The plugin's declaration never reaches VT's API: the dashboard does not list it, and no
    view loads it."""
    r, _registry, _asked, _plans = await _db1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        declared=False,
    )
    assert not r.ok
    lost = failed(r)
    unlisted = "vtherm_smart_boiler is not listed: ['core']"
    assert f'the dashboard lists the plugin: ["{unlisted}"]' in lost, lost
    assert f'after the reload, the dashboard lists the plugin again: ["{unlisted}"]' in lost, lost
    assert any(n.startswith("mounted: the plugin declares every contribution") for n in lost), lost
    # Every view says the dashboard did not load it: 24, and 2 after the reload.
    assert sum("the dashboard did not load the plugin" in n for n in lost) == 26, lost


async def test_db1_fails_where_a_command_answers_another_shape(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """``alarms`` without its check points, and ``zone`` with its circuits as a count: DB1 names
    both. Patched once the plugin runs, in the module Home Assistant runs."""

    def other_shapes() -> None:
        api = sys.modules[f"custom_components.{DOMAIN}.websocket_api"]
        alarms, zone = api.alarms_view, api.zone_view

        def without_checks(*args: Any) -> dict[str, Any]:
            return {k: v for k, v in alarms(*args).items() if k != "checks"}

        def circuits_counted(*args: Any) -> dict[str, Any]:
            answer = zone(*args)
            return {**answer, "circuits": len(answer["circuits"])}

        monkeypatch.setattr(api, "alarms_view", without_checks)
        monkeypatch.setattr(api, "zone_view", circuits_counted)

    r, *_rest = await _db1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        started=other_shapes,
    )
    assert not r.ok
    lost = failed(r)
    assert any(n.startswith("alarms: [\"no list 'checks'\"]") for n in lost), lost
    assert sum(n.startswith("zone for ") and "circuits " in n for n in lost) == 3, lost


async def test_db1_fails_where_the_console_shows_an_error(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A console error in the tab's Burner page: DB1 fails that view, at both windows, and no
    other."""
    error = "TypeError: Cannot set property language of #<BoilerNowWidget> which has only a getter"
    r, *_rest = await _db1(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        errors={"the tab's burner": error},
    )
    assert not r.ok
    lost = failed(r)
    assert lost == [
        f"mounted: the tab's burner at 1280 px (en): ['console error: {error}']",
        f"mounted: the tab's burner at 390 px (pl): ['console error: {error}']",
    ], lost
