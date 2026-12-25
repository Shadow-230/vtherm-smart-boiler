"""L74: J4's scenarios for the circuit the boiler, or its mixer module, mixes itself
(``devenv/j4/second.py``, WD1 to WD5), as written, on the entity instance in-process: the bench of
``test_j4_mixing.py`` — the simulator from the role's own configuration, the plugin set up through
its real flow. Nothing connects anywhere. Each passes on the plugin, and fails where the plugin
goes wrong."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import second_drive

from .j4_inprocess import RigAsyncio, runner  # noqa: F401
from .test_acceptance import Rig, rig  # noqa: F401
from .test_j4_mixing import Bench, failed, mixing_bench, passed

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture
async def bench(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> Bench:
    ha = await mixing_bench(
        rig,
        "entity",
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for name in ("paths", "upgrade", "second"):
        runner(name)
        monkeypatch.setattr(sys.modules[name], "asyncio", RigAsyncio(rig))
    return Bench(rig, ha, "entity")


@pytest.mark.parametrize("sid", ["WD1", "WD2", "WD3", "WD4"])
async def test_the_scenario_passes_and_puts_everything_back(bench: Bench, sid: str) -> None:
    assert bench.rig.entry is not None
    before = dict(bench.rig.entry.options)
    issues = {i["issue_id"] for i in await bench.ha.issues()}
    r = await bench.scenario(sid)
    passed(r)
    (entry,) = bench.rig.hass.config_entries.async_entries("vtherm_smart_boiler")
    assert dict(entry.options) == before
    assert bench.rig.sim.second is None
    assert bench.rig.sim.plant.mixing is not None  # the configuration's own circuit again
    assert {i["issue_id"] for i in await bench.ha.issues()} == issues


def module_shows(monkeypatch: pytest.MonkeyPatch, field: str) -> None:
    """The setpoint entity of circuit 2 shows ``field`` of the simulator's circuit: ``held``, the
    module's own report, as EMS-ESP shows it; or ``written``, what was sent."""
    from custom_components.boiler_sim.number import SecondSetpoint

    monkeypatch.setattr(
        SecondSetpoint, "native_value", property(lambda self: getattr(self.second, field))
    )


async def test_wd5_passes_where_the_entity_shows_the_modules_own_report(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    module_shows(monkeypatch, "held")
    passed(await bench.scenario("WD5"))
    assert bench.rig.sim.second is None


async def test_wd5_is_not_run_where_the_old_value_cannot_be_seen(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It says why, and puts everything back."""
    module_shows(monkeypatch, "written")
    r = await bench.scenario("WD5")
    assert not r.ok
    assert r.notes[-1].startswith("NOT RUN — the simulator's module keeps 40 °C")
    assert bench.rig.sim.second is None


async def test_wd5_fails_where_the_boilers_water_is_not_capped(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin that gives the module back and forgets that it may hold too warm a water."""
    module_shows(monkeypatch, "held")
    monkeypatch.setattr(second_drive.SecondDrive, "capped", property(lambda _self: {}))
    assert "never above it since" in failed(await bench.scenario("WD5"))


async def test_wd1_fails_where_the_hold_is_too_short(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin that holds the water for a minute only after the last call: both circuits."""
    from custom_components.vtherm_smart_boiler.core import water

    monkeypatch.setattr(water, "hold_s", lambda _cycles: 60.0)
    assert failed(await bench.scenario("WD1")) == ["the floor alone", "the radiators alone"]


def test_each_is_the_entity_instances_scenario(runner: Any) -> None:
    runner("second")
    for sid in ("WD1", "WD2", "WD3", "WD4", "WD5"):
        assert sys.modules["run"].scenario_roles(sid) == frozenset({"entity"})
