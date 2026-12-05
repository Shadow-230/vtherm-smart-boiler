"""J4's P3 (``devenv/j4/sidebar.py``, I14.22; I15.4; 2026-12-05): the setting "Boiler page in the
sidebar", saved alone in the options' "General", takes the page out of the sidebar and puts it
back with control on. The scenario runs here as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``): the plugin's real options flow, with the simulator's gateway, the page's
registrations recorded as Home Assistant's panel list. It passes on the plugin as it is, and
fails where the setting does not take the page away."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

import pytest

from .j4_inprocess import InProcessHA, Panels, runner, set_up_api  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def _p3(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
    started: Callable[[], None] = lambda: None,
) -> tuple[Any, Panels]:
    await set_up_api(rig.hass)
    panels = Panels()
    panels.install(rig.hass, monkeypatch)
    await start(rig)
    started()  # the plugin runs: its modules are the ones Home Assistant runs
    ha = await InProcessHA(rig, *admin, panels=panels).open(*clients)
    sidebar = runner("sidebar")
    r = sys.modules["run"].Run(ha, await ha.entities())
    await sidebar.P3(r)
    return r, panels


async def test_p3_passes_on_the_plugin(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Saved with control on: the page out of the sidebar, then back with its own name and
    icon, for everyone; the entry not reloaded, nothing handed back."""
    r, panels = await _p3(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes
    assert any("the page out of the sidebar: (None, None, None)" in n for n in r.notes)
    page = panels.panels["vtherm-smart-boiler"]
    assert (page["icon"], page["require_admin"]) == ("mdi:water-boiler", False)
    assert rig.entry is not None
    assert rig.entry.options["sidebar_page"] is True  # put back as it was


async def test_p3_fails_where_the_setting_keeps_the_page(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The setting saved off without taking the page away: P3 says so. Patched once the plugin
    runs, in the module Home Assistant runs — whatever an earlier test imported."""

    def keep_the_page() -> None:
        panel = sys.modules["custom_components.vtherm_smart_boiler.panel"]
        monkeypatch.setattr(panel, "async_hide_panel", lambda _hass: None)

    r, _panels = await _p3(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        started=keep_the_page,
    )
    assert not r.ok
    failed = [n for n in r.notes if n.startswith("FAIL")]
    assert any("the page out of the sidebar" in n for n in failed), failed


def test_p3_is_registered_once_for_the_gateway(runner: Any) -> None:
    sidebar = runner("sidebar")
    run = sys.modules["run"]
    assert run.SCENARIOS["P3"] is sidebar.P3
    assert run.scenario_roles("P3") == {"gateway"}
    with pytest.raises(RuntimeError, match="taken twice"):
        sidebar._register()
