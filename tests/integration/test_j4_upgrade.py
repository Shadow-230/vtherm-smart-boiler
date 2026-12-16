"""J4's upgrade scenarios Y1 and Y2 (``devenv/j4/upgrade.py``): the plugin's entry started as
beta.1 and beta.2 stored it, through the test-only ``j4_faults`` as on a test instance, the
plugin's migrations run by Home Assistant at the start. The scenarios run here as written, on the
runner's ``HA`` in-process (``j4_inprocess.py``) with the simulator's gateway, and pass; the
instance's own entry is back after each. The fixtures' shapes and the keys the checks expect gone
are held against the plugin's own (``devenv/j4/upgrade_stores.py``)."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import sys
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from .harness import VT_HELPER
from .j4_inprocess import InProcessHA, runner, set_up_api  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def _scenario(
    sid: str,
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    """The scenario on the simulator's gateway — VT's central boiler on the harness's helper —
    with the options it found and those it left."""
    await set_up_api(rig.hass)
    assert await async_setup_component(rig.hass, "j4_faults", {})
    await start(rig, sim={"wall_thermostat": "opentherm"})
    assert rig.entry is not None
    found = copy.deepcopy(dict(rig.entry.options))
    ha = await InProcessHA(rig, *admin).open(*clients)
    upgrade = runner("upgrade")
    monkeypatch.setattr(upgrade, "HELPER", VT_HELPER)
    r = sys.modules["run"].Run(ha, await ha.entities())
    await getattr(upgrade, sid)(r)
    (entry,) = rig.hass.config_entries.async_entries("vtherm_smart_boiler")
    return r, found, copy.deepcopy(dict(entry.options))


@pytest.mark.parametrize("sid", ["Y1", "Y2"])
async def test_the_upgrade_scenarios_pass_on_the_plugin(
    sid: str,
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    r, found, left = await _scenario(
        sid,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes
    passed = [n for n in r.notes if n.startswith("ok")]
    current = sys.modules["upgrade_stores"].CURRENT_MINOR
    assert any(f"migrated to minor {current}" in n for n in passed)
    assert any("never colder at the cold end" in n for n in passed)
    assert left == found  # the instance's own entry back
    (entry,) = rig.hass.config_entries.async_entries("vtherm_smart_boiler")
    assert entry.minor_version == sys.modules["upgrade_stores"].CURRENT_MINOR
    leftover = "number.smart_boiler_hot_water_setpoint"
    assert er.async_get(rig.hass).async_get(leftover) is None  # the leftover gone with it
    assert rig.hass.states.get(leftover) is None


def _cap_issues(rig: Rig) -> list[str]:
    """Every cap warning in the issue registry — an ignored one included (the registry keeps it)."""
    from homeassistant.helpers import issue_registry as ir

    return [
        issue_id
        for (_domain, issue_id) in ir.async_get(rig.hass).issues
        if issue_id.startswith("modulation_cap_not_released")
    ]


@pytest.mark.parametrize("sid", ["Y1", "Y2"])
async def test_a_scenario_leaves_no_cap_warning_behind_and_y1_runs_twice_in_a_row(
    sid: str,
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """W18-D2 (b): Y1 brings about the one-time warning, and its clean-up (``restore_entry``)
    deletes it — not ignores it: no ``modulation_cap_not_released_<entry>`` is in the registry
    after, ignored ones included. So Y1 passes a second time in a row, which sees the warning up
    again; Y2 (no cap) leaves none and sees none, whichever run came before."""
    r, _found, _left = await _scenario(
        sid,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes
    assert _cap_issues(rig) == []
    # The same scenario again on the same instance, over a connection of its own (the first
    # one's socket is closed by then).
    ha = await InProcessHA(rig, hass_admin_user, hass_admin_credential).open(
        hass_client_no_auth, hass_ws_client
    )
    again = sys.modules["run"].Run(ha, await ha.entities())
    await getattr(runner("upgrade"), sid)(again)
    assert again.ok, again.notes
    assert _cap_issues(rig) == []
    if sid == "Y1":
        for run in (r, again):  # seen up at each run
            raised = [n for n in run.notes if n.startswith("ok") and "one-time cap warning" in n]
            assert len(raised) == 1, run.notes


def test_the_checks_know_what_the_plugin_migrates_away(runner: Any) -> None:
    from custom_components.vtherm_smart_boiler import RETIRED_HEAT_NOW_OPTION
    from custom_components.vtherm_smart_boiler.config import MONITOR_REMOVED
    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow
    from custom_components.vtherm_smart_boiler.control_config import MODULATION_CAP_REMOVED

    stores = runner("upgrade_stores")
    assert stores.MONITOR_REMOVED == MONITOR_REMOVED
    assert stores.CAP_REMOVED == MODULATION_CAP_REMOVED
    assert stores.CURRENT_MINOR == SmartBoilerConfigFlow.MINOR_VERSION
    assert stores.HEAT_NOW_SIGNAL == RETIRED_HEAT_NOW_OPTION


def test_the_old_curve_is_the_betas() -> None:
    """The runner's frozen copy of the betas' curve is the plugin's ``HeatingCurve`` with the
    values both stored, within their lowest and highest water."""
    import importlib.util
    from pathlib import Path

    from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve

    path = Path(__file__).resolve().parents[2] / "devenv" / "j4" / "upgrade_stores.py"
    spec = importlib.util.spec_from_file_location("j4_upgrade_stores", path)
    assert spec is not None
    assert spec.loader is not None
    stores = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stores)
    old = HeatingCurve(**stores.OLD_CURVE)
    for step in range(91):
        outdoor = -25.0 + 0.5 * step
        expected = min(max(old.flow(outdoor), stores.HARD_MIN), stores.HIGHEST)
        assert stores.old_flow(outdoor) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("gap", "where", "found"),
    [
        (0.0, -20.0, False),
        (-0.3, -20.0, True),  # colder at the cold end
        (+0.8, 0.0, False),
        (-1.2, 0.0, True),  # beyond 1 K in the heating range
        (+1.5, 20.0, False),  # above +15 °C: noted, not judged
    ],
)
def test_the_curve_check(runner: Any, gap: float, where: float, found: bool) -> None:
    stores = runner("upgrade_stores")
    points = [[t, stores.old_flow(t) + (gap if t == where else 0.0)] for t in (-20.0, 0.0, 20.0)]
    assert bool(stores.curve_problems(points)) is found


def test_the_migrated_options_check_finds_a_step_not_taken(runner: Any) -> None:
    stores = runner("upgrade_stores")
    unmigrated = stores.beta1_options()
    found = stores.migrated_problems(unmigrated, beta=1)
    assert "the building's values kept" in found
    assert any(p.startswith("the curve:") for p in found)
    assert any(p.startswith("the monitor keeps") for p in found)
    assert any(p.startswith("control keeps") for p in found)
    assert any(p.startswith("the flue-gas limits") for p in found)
    assert "the Boiler page in the sidebar: None" in found  # 2026-12-05 (32)
    signals = {**unmigrated["signals"], stores.HEAT_NOW_SIGNAL: "script.heat_now"}
    found = stores.migrated_problems({**unmigrated, "signals": signals}, beta=1)
    assert "the signals keep dhw_heat_now" in found  # I22.4 (33)
    assert stores.migrated_problems({**stores.beta2_options(), "hot_water": {}}, beta=2)


def test_the_upgrade_scenarios_are_registered_for_the_gateway(runner: Any) -> None:
    upgrade = runner("upgrade")
    run = sys.modules["run"]
    assert run.SCENARIOS["Y1"] is upgrade.Y1
    assert run.SCENARIOS["Y2"] is upgrade.Y2
    for sid in ("Y1", "Y2"):
        assert run.scenario_roles(sid) == {"gateway"}
