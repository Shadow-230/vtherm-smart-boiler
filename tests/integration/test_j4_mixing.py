"""I28.6: J4's mixing scenarios (``devenv/j4/mixing.py``, MV1 to MV7) and the instances that carry
a mixing circuit, held against the real plugin and the simulator in-process — nothing connects
anywhere. Each bench is the role's instance as the setup script makes it: the simulator from the
role's own configuration (``devenv/config/standalone.yaml``, drive A; ``entity.yaml``, drive B),
VT's three rooms stood in for by the harness under the bench's names — a room's setpoint the
simulated room's target, its valve the simulator's own, as VT's thermostat would drive it —, the
simulated gateway, and the plugin's entry made through its real config flow by the setup script's
own steps (``setup_instance.sb_gateway``, ``sb_entity``), the base's curve entered as the Boiler
page enters it. VT's own flows are not walked here: they need the real VT under ``vendor/``
(``test_j4_setup.py`` walks them). The runner's ``HA`` is the in-process one
(``j4_inprocess.py``), its waits on the rig's clock. Every scenario passes on the plugin on both
drives, and fails where the plugin goes wrong; the runner's own reading is held to the plugin's
numbers and to wrong, missing and mixed-up input."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml
from homeassistant.core import ServiceCall
from homeassistant.setup import async_setup_component

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .harness import VT_HELPER
from .j4_inprocess import InProcessHA, OverTheNetwork, RigAsyncio, runner, set_up_api  # noqa: F401
from .test_acceptance import Rig, rig, setup_gateway  # noqa: F401
from .test_j4_paths import bench_names

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CONFIG = Path(__file__).resolve().parents[2] / "devenv" / "config"
ROLES = ("standalone", "entity")
DRIVES = {"standalone": "target", "entity": "position"}


def load(role: str) -> dict[str, Any]:
    return dict(yaml.safe_load((CONFIG / f"{role}.yaml").read_text(encoding="utf-8")))


def vt_rooms(rig: Rig) -> None:
    """VT's room setpoints and modes as the runner sets them (``climate.set_temperature``,
    ``climate.set_hvac_mode``), on the simulated rooms: a setpoint is the room's target, which its
    valve follows as VT's would; a mode is the room's own."""
    hass = rig.hass

    def zones_of(call: ServiceCall) -> list[str]:
        target = call.data.get("entity_id") or []
        listed = [target] if isinstance(target, str) else list(target)
        return [e.removeprefix("climate.") for e in listed]

    async def set_temperature(call: ServiceCall) -> None:
        for zone in zones_of(call):
            rig.sim.set_zone_target(zone, float(call.data["temperature"]))
        rig.mirror_zones()

    async def set_hvac_mode(call: ServiceCall) -> None:
        for zone in zones_of(call):
            rig.modes[zone] = str(call.data["hvac_mode"])
        rig.mirror_zones()

    hass.services.async_register("climate", "set_temperature", set_temperature)
    hass.services.async_register("climate", "set_hvac_mode", set_hvac_mode)


async def mixing_bench(
    rig: Rig,
    role: str,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> InProcessHA:
    """The role's instance as the setup script makes it (the module's docstring), with the
    runner's modules loaded, their sleeps on the rig's clock. The clock moves on in steps no
    client reads between, so the WebSocket server's heartbeat would close the runner's connection
    for a pong never read: none here, as in ``j4_inprocess.in_sequence``."""
    from aiohttp.web import WebSocketResponse

    opened = WebSocketResponse.__init__

    def without_heartbeat(self: WebSocketResponse, *args: Any, **kwargs: Any) -> None:
        opened(self, *args, **{**kwargs, "heartbeat": None})

    monkeypatch.setattr(WebSocketResponse, "__init__", without_heartbeat)
    hass = rig.hass
    await set_up_api(hass)
    assert await async_setup_component(hass, "j4_faults", {})
    setup = runner("setup_instance")
    # The harness's VT central boiler switches its own helper.
    monkeypatch.setattr(setup, "VT_HELPER", VT_HELPER)
    monkeypatch.setattr(setup, "BEHAVIOUR", {"vt_boiler_helper": VT_HELPER})
    # The role's simulator, its rooms' valves the simulator's own: VT drives them on the bench.
    sim = load(role)["boiler_sim"] | {"valves": "thermostatic"}
    bench_names(rig)
    assert await async_setup_component(hass, "boiler_sim", {"boiler_sim": sim})
    await hass.async_block_till_done()
    rig.hub = hass.data["boiler_sim"]
    for zone in rig.sim.zones:
        rig.zones.add(zone.zone_id)
    rig.mirror_zones()
    vt_rooms(rig)
    await setup_gateway(hass)
    ha = await OverTheNetwork(rig, *admin).open(*clients)
    steps = setup.sb_entity() if role == "entity" else setup.sb_gateway(role, False)
    await setup.run_flow(ha.rest, DOMAIN, steps)
    await hass.async_block_till_done()
    (rig.entry,) = hass.config_entries.async_entries(DOMAIN)
    # I28: the floor's circuit through the options, once the entry hands the plugin its rooms.
    assert await setup.add_mixing_circuit(ha.rest, rig.entry.entry_id, role, pause=rig.advance)
    await hass.async_block_till_done()
    (rig.entry,) = hass.config_entries.async_entries(DOMAIN)
    await rig.advance(30)
    assert await setup.enter_curve(ha.ws_cmd, role)
    await rig.advance(30)
    (rig.entry,) = hass.config_entries.async_entries(DOMAIN)
    for name in ("run", "mixing"):
        runner(name)
        monkeypatch.setattr(sys.modules[name], "asyncio", RigAsyncio(rig))
    monkeypatch.setitem(sys.modules["run"].BASE_GATEWAY, "vt_boiler_helper", VT_HELPER)
    return ha


@dataclass
class Bench:
    rig: Rig
    ha: InProcessHA
    role: str

    @property
    def run(self) -> Any:
        return sys.modules["run"]

    async def scenario(self, sid: str) -> Any:
        """The scenario between the runner's resets, as its main loop runs it."""
        r = self.run.Run(self.ha, await self.ha.entities())
        await r.reset()
        try:
            await self.run.SCENARIOS[sid](r)
        except self.run.NotRun as reason:
            r.ok = False
            r.notes.append(f"NOT RUN — {reason}")
        await r.zones_enabled()
        await r.reset()
        return r


@pytest.fixture(params=ROLES)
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
    return Bench(rig, ha, role)


def passed(r: Any) -> None:
    assert r.ok, "\n".join(r.notes)


def failed(r: Any) -> list[str]:
    """What failed of a scenario, each check's words before its colon."""
    return [n.removeprefix("FAIL ").split(":")[0] for n in r.notes if n.startswith("FAIL")]


SCENARIOS = ("MV1", "MV2", "MV3", "MV4", "MV5", "MV6", "MV7")


# --- the instances --------------------------------------------------------------------------


async def test_the_setup_script_adds_the_mixing_circuit(bench: Bench) -> None:
    """The role's entry as the setup script's steps make it through the plugin's real flow: the
    radiators' circuit keeps the bedroom and the bath, the floor's circuit behind the valve takes
    the living room with its drive's entity, its curve, 45 °C and the limiter confirmed — the base
    the runner expects (``run.BASE_EXPECT``), and the circuit complete: Control state shows it,
    with no blocker of its own."""
    assert bench.rig.entry is not None
    options = bench.rig.entry.options
    first, floor = options["circuits"]
    assert first["control"] == "unmixed_shared"
    assert sorted(first["zones"]) == ["climate.zone_bath", "climate.zone_bedroom"]
    drive = DRIVES[bench.role]
    key, entity = sys.modules["setup_instance"].MIXING_ENTITIES[drive]
    assert floor["control"] == "mixing_valve"
    assert floor["zones"] == floor["underfloor"] == ["climate.zone_living"]
    assert floor["mixing_drive"] == drive
    assert floor[key] == entity
    assert floor["flow_entity"] == "sensor.boiler_sim_mixed_water"
    assert (floor["max_flow"], floor["floor_limiter"]) == (45.0, True)
    # Its curve from its underfloor room's slope, stored at the save; its shift 0 — stored once the
    # set-up saves the page, which stores each of the page's values (I28.9).
    assert (floor["mixing_target"], floor["mixing_slope"]) == ("curve", 0.5)
    assert floor.get("mixing_shift", 0.0) == 0.0
    run = bench.run
    flat = run.flat_options(dict(options))
    assert {k: flat[k] for k in run.MIXING_BASE} == run.MIXING_BASE
    # The harness's VT central boiler has a helper of its own.
    assert [d for d in run.base_drift(flat) if not d.startswith("vt_boiler_helper")] == []
    assert run.topology_drift(flat, "MV1", bench.role) == []
    r = run.Run(bench.ha, await bench.ha.entities())
    shown = await r.attr("control_state", "mixing_circuits")
    assert [(c["drive"], c["state"]) for c in shown] == [(drive, "off")]
    blockers = await r.attr("control", "blockers") or []
    assert not [b for b in blockers if b.startswith("mixing")], blockers


# --- the scenarios, passing on the real plugin -------------------------------------------------


@pytest.mark.parametrize("sid", SCENARIOS)
async def test_the_scenario_passes_on_the_plugin(bench: Bench, sid: str) -> None:
    passed(await bench.scenario(sid))


@pytest.mark.parametrize(
    ("bench", "sid"),
    [("entity", "U1"), ("entity", "U2"), ("entity", "N1"), ("standalone", "S1")],
    indirect=["bench"],
)
async def test_the_role_s_own_scenarios_still_pass_beside_the_floor(
    bench: Bench, sid: str, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The two roles' own scenarios that run in-process, on the instance with the floor behind
    its valve: U1 and U2 mark underfloor rooms on the radiators' circuit — the living room, which
    is the floor's circuit's now, is left out of that list by the plugin itself —, N1 restarts the
    setpoint's device, S1 hands back to a stand-alone gateway."""
    runner("paths")
    monkeypatch.setattr(sys.modules["paths"], "asyncio", RigAsyncio(bench.rig))
    passed(await bench.scenario(sid))


# --- and failing where the plugin goes wrong -----------------------------------------------------


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv2_fails_where_the_floor_alone_gets_the_radiators_curve(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin that keeps the radiators' curve while only the floor calls."""
    from custom_components.vtherm_smart_boiler.core import controller

    claims = controller._claims

    def curve_always(*args: Any) -> tuple[bool, tuple[str, ...], float | None]:
        _curve, claiming, need = claims(*args)
        return True, claiming, need

    monkeypatch.setattr(controller, "_claims", curve_always)
    r = await bench.scenario("MV2")
    assert "the boiler's water at the floor's need" in failed(r)
    assert "cooler than the radiators' curve" in failed(r)


@pytest.mark.parametrize("bench", ["standalone"], indirect=True)
async def test_mv3_fails_where_the_claim_does_not_hold(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin whose radiators' claim ends a minute after the room's last call."""
    from custom_components.vtherm_smart_boiler.core import controller

    monkeypatch.setattr(controller, "CLAIM_HOLD_S", 60.0)
    r = await bench.scenario("MV3")
    assert "held at the radiators' curve for 20 min" in failed(r)


@pytest.mark.parametrize("bench", ROLES, indirect=True)
async def test_mv4_fails_where_the_valve_is_never_closed_for_heat(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin that watches the mixed water's sensor but never its heat."""
    from custom_components.vtherm_smart_boiler import mixing_drive
    from custom_components.vtherm_smart_boiler.core.mixing import Safety, usable

    def sensor_only(safety: Safety, mixed: float | None, maximum: float, now: float) -> Safety:
        return Safety(lost=usable(mixed) is None)

    monkeypatch.setattr(mixing_drive, "follow_safety", sensor_only)
    r = await bench.scenario("MV4")
    for check in (
        "closed about 60 s after it passed the limit",
        "the drive closed for safety",
        "journaled",
        "the boiler's water capped at the circuit's maximum 45",
    ):
        assert check in failed(r), r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv5_fails_where_a_lost_sensor_leaves_the_valve_open(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin that takes a lost mixed water for its last reading."""
    from custom_components.vtherm_smart_boiler import mixing_drive
    from custom_components.vtherm_smart_boiler.core.mixing import follow_safety

    def last_kept(safety: Any, mixed: float | None, maximum: float, now: float) -> Any:
        return follow_safety(safety, 30.0 if mixed is None else mixed, maximum, now)

    monkeypatch.setattr(mixing_drive, "follow_safety", last_kept)
    r = await bench.scenario("MV5")
    assert "the alarm at once" in failed(r)
    assert "the drive closed for safety" in failed(r)


@pytest.mark.parametrize("bench", ["standalone"], indirect=True)
async def test_mv6_fails_where_a_found_target_comes_back_above_the_maximum(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Drive A: a plugin that puts back the target it found, uncapped."""
    from custom_components.vtherm_smart_boiler import mixing_drive
    from custom_components.vtherm_smart_boiler.core.mixing import TargetDrive

    def uncapped(drive: Any, maximum: float) -> tuple[Any, float | None]:
        return TargetDrive(), drive.found if drive.holding else None

    monkeypatch.setattr(mixing_drive, "hand_back_target", uncapped)
    r = await bench.scenario("MV6")
    assert "the hand-back wrote 45.0" in failed(r)


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv6_fails_where_the_valve_is_left_open(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Drive B: a plugin that lets go of the valve where it stands."""
    from custom_components.vtherm_smart_boiler import mixing_drive
    from custom_components.vtherm_smart_boiler.core.mixing import ValveDrive

    monkeypatch.setattr(mixing_drive, "hand_back_valve", lambda drive: (ValveDrive(), None))
    r = await bench.scenario("MV6")
    assert "the hand-back wrote 0.0" in failed(r)
    assert "the valve left shut" in failed(r)


# --- the runner's own reading ---------------------------------------------------------------------


def test_the_runner_judges_by_the_plugin_s_numbers(runner: Any) -> None:
    """The runner's numbers are the plugin's (``core.mixing``, ``core.controller``) and the
    setup script's circuit (the 45 °C a floor behind a valve the plugin runs is offered)."""
    from custom_components.vtherm_smart_boiler.config_flow import MIXING_FLOOR_MAX_C
    from custom_components.vtherm_smart_boiler.core import controller, mixing

    module = runner("mixing")
    assert module.MARGIN_K == mixing.MIXING_MARGIN_K
    assert (module.OVERHEAT_K, module.OVERHEAT_S) == (mixing.OVERHEAT_K, mixing.OVERHEAT_S)
    assert module.STUCK_S == mixing.STUCK_S
    assert module.CLAIM_HOLD_S == controller.CLAIM_HOLD_S
    setup = sys.modules["setup_instance"]
    assert setup.MIXING_MAX == MIXING_FLOOR_MAX_C
    assert module.HOT_ENOUGH > setup.MIXING_MAX + mixing.OVERHEAT_K


def test_the_runner_reads_only_finite_numbers_and_its_own_writes(runner: Any) -> None:
    """What the scenarios read of a state or an attribute, and of the actions seen: a value that
    is unknown, unavailable, a truth value, not finite or of another shape is no number; a write
    is counted only on its entity, with a value, from the moment asked."""
    from types import SimpleNamespace

    mixing = runner("mixing")
    for raw in (
        None,
        True,
        False,
        "unknown",
        "unavailable",
        "",
        "nan",
        "inf",
        float("nan"),
        [],
        {},
    ):
        assert mixing._number(raw) is None, raw
    assert (mixing._number("29.5"), mixing._number(30)) == (29.5, 30.0)
    target = "number.boiler_sim_mixing_target"
    calls = [
        (9.0, "number", "set_value", {"entity_id": target, "value": 20}),  # before
        (10.0, "number", "set_value", {"entity_id": target, "value": 29.5}),
        (11.0, "number", "set_value", {"entity_id": [target], "value": "x"}),
        (12.0, "number", "set_value", {"entity_id": "number.boiler_sim_mixing_valve", "value": 1}),
        (13.0, "number", "set_value", {"entity_id": target}),
        (14.0, "input_number", "set_value", {"entity_id": target, "value": 31}),
        (15.0, "number", "set_value", {"entity_id": [target], "value": 30}),
    ]
    r = SimpleNamespace(ha=SimpleNamespace(calls=calls))
    assert mixing.writes(r, 10.0, target) == [29.5, 30.0]


def test_the_mixing_scenarios_run_on_the_two_mixing_roles(runner: Any) -> None:
    """MV1 to MV7 run on the stand-alone and the entity instances only, the stand-alone one on its
    own topology; the other scenarios keep their roles."""
    runner("mixing")
    run = sys.modules["run"]
    gateway = {"write_path": "opentherm_gw", "topology": "gateway_standalone"}
    for sid in SCENARIOS:
        assert run.scenario_roles(sid) == {"standalone", "entity"}, sid
        assert run.topology_drift(gateway, sid, "standalone") == []
        assert run.topology_drift({"write_path": "entity"}, sid, "entity") == []
    assert run.scenario_roles("S1") == {"standalone"}
    assert run.scenario_roles("N1") == {"entity"}
    assert run.scenario_roles("M1") == {"gateway"}
    with_thermostat = {"write_path": "opentherm_gw", "topology": "gateway_with_thermostat"}
    assert run.topology_drift(with_thermostat, "B1", "gateway") == []
    assert run.topology_drift(with_thermostat, "MV1", "standalone") != []


def test_the_base_check_finds_the_floor_s_curve_changed(runner: Any) -> None:
    """MV7's fixed target left behind is a changed base: no later scenario runs on it; an entry
    without a mixing circuit is not judged by its keys."""
    run = runner("run")
    floor = {
        "id": "circuit_2",
        "control": "mixing_valve",
        "max_flow": 45.0,
        "mixing_target": "fixed",
        "mixing_temperature": 35.0,
        "floor_limiter": True,
    }
    options = {"control": {"write_path": "entity"}, "circuits": [{"id": "main"}, floor]}
    assert run.base_drift(run.flat_options(options)) == [
        "mixing.mixing_target: 'fixed', the base 'curve'"
    ]
    plain = {"control": {"write_path": "opentherm_gw"}, "circuits": [{"id": "main"}]}
    assert not [k for k in run.flat_options(plain) if k.startswith("mixing.")]


async def test_a_mixing_scenario_is_not_run_without_a_mixing_circuit(runner: Any) -> None:
    """An instance set up before this commit, or of another role: not run, with why."""
    mixing = runner("mixing")
    run = sys.modules["run"]

    class NoCircuit:
        def __init__(self) -> None:
            self.calls: list[Any] = []

        async def state(self, entity_id: str) -> dict[str, Any] | None:
            return {"state": "idle", "attributes": {}} if "control_state" in entity_id else None

    r = run.Run(NoCircuit(), {"control_state": "sensor.smart_boiler_control_state"})
    with pytest.raises(run.NotRun, match="no mixing circuit"):
        await mixing.need_circuit(r)
