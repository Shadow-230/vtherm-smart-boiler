"""L74: J4's scenarios for a setpoint read back other than asked (``devenv/j4/lowest_water.py``), as
written, in-process on the bench of ``test_j4_mixing.py``: WE1 and WE2, the probe, on the entity
instance; WE3, the short zeros, on the stand-alone gateway. Nothing connects anywhere. Each passes
on the plugin, and fails where the plugin goes wrong."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from typing import Any

import pytest

from .j4_inprocess import RigAsyncio, runner  # noqa: F401
from .test_acceptance import Rig, rig  # noqa: F401
from .test_j4_mixing import Bench, failed, mixing_bench, passed

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ROLE = {"WE1": "entity", "WE2": "entity", "WE3": "standalone"}


@pytest.fixture
async def bench(
    request: pytest.FixtureRequest,
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> Bench:
    role = str(request.param)
    ha = await mixing_bench(
        rig,
        role,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for name in ("paths", "upgrade", "lowest_water"):
        runner(name)
        monkeypatch.setattr(sys.modules[name], "asyncio", RigAsyncio(rig))
    return Bench(rig, ha, role)


@pytest.mark.parametrize(
    ("bench", "sid"), [(role, sid) for sid, role in ROLE.items()], indirect=["bench"]
)
async def test_the_scenario_passes_and_puts_everything_back(bench: Bench, sid: str) -> None:
    before = {i["issue_id"] for i in await bench.ha.issues()}
    passed(await bench.scenario(sid))
    assert bench.rig.sim.plant.boiler.lowest_water is None
    assert bench.rig.sim.forced is None
    assert {i["issue_id"] for i in await bench.ha.issues()} == before


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_we1_fails_where_a_small_move_is_tested_too(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler.core import probe

    monkeypatch.setattr(probe, "ACCEPT_K", 0.5)
    assert failed(await bench.scenario("WE1"))[0] == "moved to 46.5 °C"


@pytest.mark.parametrize("bench", ["standalone"], indirect=True)
@pytest.mark.parametrize(
    ("count", "wrong"), [(2, "0 number 3"), (99, "0 number 5")], ids=["too soon", "never"]
)
async def test_we3_fails_where_the_zeros_are_counted_wrong(
    bench: Bench, monkeypatch: pytest.MonkeyPatch, count: int, wrong: str
) -> None:
    """A plugin that judges the second short 0 — control is given back at the third —, or that
    never judges one."""
    from custom_components.vtherm_smart_boiler.core import guards

    monkeypatch.setattr(guards, "ZERO_COUNT", count)
    assert failed(await bench.scenario("WE3"))[0].startswith(wrong)


def test_each_belongs_to_its_instance(runner: Any) -> None:
    runner("lowest_water")
    for sid, role in ROLE.items():
        assert sys.modules["run"].scenario_roles(sid) == frozenset({role})
