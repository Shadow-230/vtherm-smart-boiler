"""J4's P3 (``devenv/j4/sidebar.py``, I14.22): the Boiler page's sidebar settings saved with
control on. The scenario runs here as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``): through the plugin's real options flow over Home Assistant's REST API, with
the simulator's gateway, the page's registrations recorded as Home Assistant's panel list. It
passes on the plugin as it is, and fails where a save of these settings reloads the entry."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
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
) -> tuple[Any, Panels]:
    await set_up_api(rig.hass)
    panels = Panels()
    panels.install(rig.hass, monkeypatch)
    await start(rig)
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
    """Saved with control on: the page listed with the new title, icon and audience, the entry
    not reloaded, nothing handed back; back to the defaults the same way, the options keeping
    nothing of them."""
    r, panels = await _p3(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes
    assert any("the page as saved: ('J4 Boiler', 'mdi:fire', True)" in n for n in r.notes)
    assert rig.entry is not None
    assert "sidebar" not in rig.entry.options
    assert panels.panels["vtherm-smart-boiler"]["require_admin"] is False


async def test_p3_fails_where_the_save_reloads_the_entry(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The sidebar settings no longer among the options saved without a reload: the save
    reloads the entry, which hands the boiler back — P3 says so."""
    from custom_components.vtherm_smart_boiler import const

    monkeypatch.setattr(const, "NOT_RELOADED", frozenset({const.LEVEL}))
    r, _panels = await _p3(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert not r.ok
    failed = [n for n in r.notes if n.startswith("FAIL")]
    assert any("saved: no reload, no hand-back in the journal" in n for n in failed), failed
    assert any("saved: nothing handed back" in n for n in failed), failed


def test_p3_is_registered_once_for_the_gateway(runner: Any) -> None:
    sidebar = runner("sidebar")
    run = sys.modules["run"]
    assert run.SCENARIOS["P3"] is sidebar.P3
    assert run.scenario_roles("P3") == {"gateway"}
    with pytest.raises(RuntimeError, match="taken twice"):
        sidebar._register()
