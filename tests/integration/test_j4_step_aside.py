"""J4's scenarios on restoring control after a step aside (W32), as written, on the runner's ``HA``
in-process (``j4_inprocess.py``) with the simulator — nothing connects anywhere: D9 and D10, another
controller's value held throughout, on a gateway with a thermostat and on a stand-alone one
(``devenv/j4/paths.py``); R4 repeatable within a day, and R20, the repair's button on the relay
path; V12, the button refused while something else keeps control from the boiler
(``devenv/j4/vt_boiler.py``), VT's settings stood in for."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.control import ControlUnit

from .harness import vt_central_settings
from .j4_inprocess import Runs, failed, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401
from .test_j4_paths import bench_names, relay_path

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TOPOLOGIES = ("gateway_with_thermostat", "gateway_standalone")


@pytest.fixture
def bench(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> Any:
    """The scenarios ``sids`` one after another on the instance ``started`` makes."""

    async def run(sids: tuple[str, ...], started: Any, module: str = "paths") -> Runs:
        _ha, done = await in_sequence(
            sids,
            rig,
            runner,
            monkeypatch,
            (hass_client_no_auth, hass_ws_client),
            (hass_admin_user, hass_admin_credential),
            started=started,
            modules=("run", "paths", module) if module != "paths" else ("run", "paths"),
        )
        return done

    return run


def gateway(topology: str) -> Any:
    """Instance 1's gateway, or the stand-alone instance's."""

    async def started(rig: Rig) -> None:
        bench_names(rig)
        sim = {"topology": "standalone"} if topology == "gateway_standalone" else None
        await start(rig, sim=sim, entry_options={"level": "advanced"}, topology=topology)

    return started


@pytest.mark.parametrize("topology", TOPOLOGIES)
async def test_a_value_held_throughout_after_a_step_aside_and_at_a_first_start(
    bench: Any, topology: str
) -> None:
    """D9: aside again after the button and after off and on; D10 after it, from its own clean
    start: only told as ignored. On both gateways."""
    done = await bench(("D9", "D10"), gateway(topology))
    passed(done, "D9")
    passed(done, "D10")


async def test_d9_fails_on_a_plugin_that_forgets_the_step_aside(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What the bench found on 31e4058c: control restored, the value still held, and the plugin
    only told of an ignored command. D9 fails on such a plugin."""
    monkeypatch.setattr(ControlUnit, "_outside_setpoint", lambda _self: None)
    done = await bench(("D9",), gateway("gateway_standalone"))
    # A session whose value shows for a step before it is written over is judged by that alone,
    # so either of the two may still pass.
    assert any("the value still held" in what for what in failed(done, "D9")), done["D9"][1].notes


def rooms_follow(rig: Rig, paths: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The rooms satisfied by lowered setpoints, which only a real VT sees: warm rooms here."""
    called = paths.rooms_call

    async def rooms_call(r: Any, call: bool) -> None:
        await called(r, call)
        if not call:
            for zone, target in paths.ZONES:
                await r.sim("set_room_temperature", zone=zone, temperature=target + 3.0)

    monkeypatch.setattr(paths, "rooms_call", rooms_call)


async def test_r4_runs_twice_a_day_and_r20_restores_the_relays_control(
    rig: Rig, bench: Any, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R4 right after R4 passes: each starts with the day's one answer to spend. R20: the button
    on the relay path."""
    runner("run")
    rooms_follow(rig, runner("paths"), monkeypatch)
    done = await bench(("R4", "R4", "R20"), relay_path)
    passed(done, "R4")
    passed(done, "R20")


async def test_r4_without_its_fresh_memory_fails_the_second_time(
    rig: Rig, bench: Any, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What the bench showed, and why: the day's one answer spent by the first run, the plugin
    steps aside at the second run's first switch. The plugin's rule; the scenario's start was
    wrong."""
    runner("run")

    async def kept(_r: Any) -> None:
        return None

    paths = runner("paths")
    rooms_follow(rig, paths, monkeypatch)
    monkeypatch.setattr(paths, "fresh_control", kept)
    done = await bench(("R4", "R4"), relay_path)
    # Aside at the first switch already: the relay at rest then, nothing left for the second.
    assert "the rest state written once" in failed(done, "R4"), done["R4"][1].notes


async def test_v12_the_button_refused_while_vts_command_is_elsewhere(
    rig: Rig, bench: Any, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V12: refused with the blocker there, nothing written, the repair kept; restored once VT's
    command is back. VT's own form and entries, which only the real VT has, are stood in for."""
    runner("run")
    vt = runner("vt_boiler")

    async def entries(_r: Any) -> tuple[dict[str, str], list[dict[str, str]]]:
        return {"entry_id": "central"}, []

    async def save(_rest: Any, entry_id: str, form: str, changes: dict[str, Any]) -> bool:
        assert (entry_id, form) == ("central", "central_boiler")
        elsewhere = changes == {vt.ON_COMMAND: vt.ELSEWHERE}
        rig.zones.stand_in.entry_infos = vt_central_settings(
            rig.zones.helper, **(changes if elsewhere else {})
        )
        return True

    monkeypatch.setattr(vt, "vt_entries", entries)
    monkeypatch.setattr(vt, "set_vt_fields", save)
    done = await bench(("V12",), gateway("gateway_with_thermostat"), "vt_boiler")
    passed(done, "V12")
    assert "ok   the button refused: abort blocked" in done["V12"][1].notes


def test_the_new_scenarios_run_on_their_instances(runner: Any) -> None:
    runner("run")
    runner("paths")
    vt = runner("vt_boiler")
    run = sys.modules["run"]
    for sid in ("D9", "D10"):
        assert run.scenario_roles(sid) == {"gateway", "standalone"}
        for role, topology in (
            ("gateway", "gateway_with_thermostat"),
            ("standalone", "gateway_standalone"),
        ):
            control = {"write_path": "opentherm_gw", "topology": topology}
            assert run.topology_drift(control, sid, role) == []
    assert run.scenario_roles("R20") == {"relay"}
    assert run.scenario_roles("V12") == {"gateway"}
    assert run.SCENARIOS["V12"] is vt.V12
