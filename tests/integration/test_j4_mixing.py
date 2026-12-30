"""I28.6: J4's mixing scenarios (``devenv/j4/mixing.py``, MV1 to MV9) and the instances that carry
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
drives — MV9 (W58) on drive B, the only one it runs on —, and fails where the plugin goes wrong;
the runner's own reading is held to the plugin's numbers and to wrong, missing and mixed-up
input."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import dataclasses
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
    # The page's reads wait on the rig's clock as the runner's do: ``walk.page_view`` sleeps while
    # a save reloads the entry, and a sleep of the real clock left the frozen one standing — the
    # reload never ended and the test hung (CI, 2026-12-12: ``base.py mixing`` 300 s).
    monkeypatch.setattr(sys.modules["walk"], "asyncio", RigAsyncio(rig))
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
    # L52: on the bench control waits for VT to run the calling rooms at full duty through a
    # cycle start, their valves on. Here VT's rooms are the harness's, which call at full duty at
    # once and have no cycle; the simulator's valves are its own, thermostatic: only the duty is
    # waited for (``test_control_waits_for_vt_at_full_duty`` holds the bench's wait).
    mixing = sys.modules["mixing"]

    async def duty_only(r: Any, zones: Any) -> float | None:
        async def full() -> bool:
            shown = await mixing.duties(r, zones)
            return all(duty is None or duty >= mixing.FULL_DUTY for duty, _valve in shown.values())

        return await mixing.until(r, full, mixing.FULL_DUTY_WAIT_S, 5.0)

    monkeypatch.setattr(mixing, "full_duty", duty_only)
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


SCENARIOS = ("MV1", "MV2", "MV3", "MV4", "MV5", "MV6", "MV7", "MV8")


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
    assert floor["return_entity"] == "sensor.boiler_sim_mixing_return"  # I30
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


async def test_a_set_up_run_again_adds_the_circuit_only_where_none_is(bench: Bench) -> None:
    """L53: run again on an entry that has its floor's circuit, the set-up adds none: the circuit
    is read from the real options and found a mixing valve."""
    setup = sys.modules["setup_instance"]
    assert bench.rig.entry is not None
    entry_id = bench.rig.entry.entry_id
    assert await setup.ensure_mixing_circuit(bench.ha.rest, entry_id, bench.role) is False
    assert len(bench.rig.entry.options["circuits"]) == 2
    assert await setup.ensure_mixing_circuit(bench.ha.rest, entry_id, "gateway") is False


async def test_a_circuit_added_on_a_set_up_run_again_stores_its_shift(bench: Bench) -> None:
    """J4 of 2026-12-12 (its point 7): a set-up run again finds the main curve there and saves no
    page, which stored the circuit's shift with it; the circuit it added stores its slope and its
    shift 0.0 as a fresh set-up does, through the page's own save."""
    setup = sys.modules["setup_instance"]
    rig = bench.rig
    assert rig.entry is not None
    circuits = [dict(c) for c in rig.entry.options["circuits"]]
    circuits[1].pop("mixing_shift", None)  # as the circuit's own form stores it
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, "circuits": circuits}
    )
    await rig.advance(30)
    (rig.entry,) = rig.hass.config_entries.async_entries(DOMAIN)
    assert "mixing_shift" not in rig.entry.options["circuits"][1]
    assert await setup.enter_mixing_curve(bench.ha.ws_cmd)
    await rig.advance(30)
    (rig.entry,) = rig.hass.config_entries.async_entries(DOMAIN)
    floor = rig.entry.options["circuits"][1]
    assert (floor["mixing_slope"], floor["mixing_shift"]) == (0.5, 0.0)


async def test_a_floor_put_back_after_its_removal_stores_its_curve_after_the_short_wait(
    bench: Bench,
) -> None:
    """L61: the floor taken off through the options as S3 does (``paths.floor_off``), put back by
    the set-up's add, and the curve stored after only the 15 s ``paths.floor_back`` waits for the
    entry's reload: the page's save is accepted, and the circuit holds slope 0.5 and shift 0.0
    as a fresh set-up stores them."""
    if bench.role != "standalone":
        pytest.skip("S3's floor_back puts the floor back on the stand-alone instance")
    setup = sys.modules["setup_instance"]
    walk = sys.modules["walk"]
    remove = bench.run.REMOVE_CIRCUIT  # options.REMOVE_CIRCUIT, as the runner imports it
    rig = bench.rig
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    assert len(rig.entry.options["circuits"]) == 2
    await walk.save_options(
        bench.ha.rest, entry_id, remove, (setup.MIXING_ITEM,), required=list(remove)
    )
    await rig.hass.async_block_till_done()
    await rig.advance(15)  # the entry reloads (``_circuit_options``)
    (rig.entry,) = rig.hass.config_entries.async_entries(DOMAIN)
    assert [c["id"] for c in rig.entry.options["circuits"]] == ["main"]
    assert await setup.ensure_mixing_circuit(bench.ha.rest, entry_id, bench.role) is True
    await rig.advance(15)  # floor_back's wait, no more
    assert await setup.enter_mixing_curve(bench.ha.ws_cmd) is True
    await rig.advance(30)
    (rig.entry,) = rig.hass.config_entries.async_entries(DOMAIN)
    assert len(rig.entry.options["circuits"]) == 2
    floor = rig.entry.options["circuits"][1]
    assert floor["control"] == "mixing_valve"
    assert (floor["mixing_slope"], floor["mixing_shift"]) == (0.5, 0.0)


def _menu_rest(menu: list[str], control: str | None = None) -> Any:
    """The options' REST as a stand-in: its menu, and the circuit item's form with ``control``."""

    async def rest(method: str, path: str, body: Any) -> tuple[int, dict[str, Any]]:
        if method == "POST" and body and "handler" in body:
            return 200, {"type": "menu", "flow_id": "f", "menu_options": menu}
        if method == "POST":
            schema = [{"name": "control", "default": control}]
            return 200, {"type": "form", "data_schema": schema}
        return 200, {}

    return rest


async def test_a_set_up_that_failed_before_the_circuit_adds_it(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L53: an entry left without the floor's circuit — the first set-up died before its save —
    gets it on the next run; a second circuit of another kind is refused, never doubled."""
    setup = runner("setup_instance")
    added: list[tuple[str, str]] = []

    async def add(rest: Any, entry_id: str, role: str, pause: Any = None) -> bool:
        added.append((entry_id, role))
        return True

    monkeypatch.setattr(setup, "add_mixing_circuit", add)
    without = _menu_rest(["general", "circuit_1", "add_circuit"])
    assert await setup.ensure_mixing_circuit(without, "e", "entity") is True
    assert added == [("e", "entity")]
    with_it = _menu_rest(["general", "circuit_1", "circuit_2"], "mixing_valve")
    assert await setup.ensure_mixing_circuit(with_it, "e", "standalone") is False
    other = _menu_rest(["general", "circuit_1", "circuit_2"], "unmixed_shared")
    with pytest.raises(setup.FlowError, match="no mixing circuit"):
        await setup.ensure_mixing_circuit(other, "e", "standalone")
    assert added == [("e", "entity")]


# --- the scenarios, passing on the real plugin -------------------------------------------------


@pytest.mark.parametrize("sid", SCENARIOS)
async def test_the_scenario_passes_on_the_plugin(bench: Bench, sid: str) -> None:
    passed(await bench.scenario(sid))


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv9_passes_on_the_plugin(bench: Bench) -> None:
    """W58: hot water while the floor heats, the valve wider than its limit as it begins, the
    quicker reopening after it judged too; no hot water left running."""
    r = await bench.scenario("MV9")
    passed(r)
    assert any(note.startswith(f"ok   {REOPENED}") for note in r.notes), r.notes
    assert await r.s(sys.modules["mixing"].DHW_ACTIVE) == "off"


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

    choose = controller._choose_water

    def curve_always(*args: Any, **kwargs: Any) -> Any:
        return dataclasses.replace(choose(*args, **kwargs), main=True)

    monkeypatch.setattr(controller, "_choose_water", curve_always)
    r = await bench.scenario("MV2")
    assert "the boiler's water at the floor's need" in failed(r)
    assert "cooler than the radiators' curve" in failed(r)


@pytest.mark.parametrize("bench", ["standalone"], indirect=True)
async def test_mv3_fails_where_the_hold_is_too_short(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin whose radiators hold the water for a minute only after the room's last call."""
    from custom_components.vtherm_smart_boiler.core import water

    monkeypatch.setattr(water, "hold_s", lambda _cycles: 60.0)
    r = await bench.scenario("MV3")
    assert "held at the radiators' curve for 10 min" in failed(r)


# W58: what MV4 and MV9 say, before the colon.
FALLS = "the plugin's own writes only fall from 3 K over the target until the alarm"
NOT_MADE = "hot water made for 35 min, the boiler's water shown hot"
NOT_OPENED = "nothing opens for 22 min of hot water"
TO_LIMIT = "closed in one write to the limit for that water"
OPENS_AGAIN = "it opens again after 22 min, hot water still on"
NOT_WIDER = "never wider than that water allows, 1.5 times as wide after 22 min"
BY_STEPS = "opened by 5 % a step at most"
RULE_TOLD = "the rule shown in hot water's first 22 min"
RULE_OVER = "no rule of hot water's left after it"
REOPENED = "opened more quickly after hot water"
AT_ONCE, CLOSED = "the setpoint rises at once", "the valve closed in the setpoint's step"


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv3_fails_where_the_water_rises_by_the_ramp(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W58: a plugin that takes the ramp beside a valve that could follow the step."""
    from custom_components.vtherm_smart_boiler.core import controller

    monkeypatch.setattr(controller, "_joins", lambda *_args: False)
    r = await bench.scenario("MV3")
    assert failed(r) == [AT_ONCE, CLOSED], r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
@pytest.mark.parametrize("wrong", ["left_as_today", "closed_too_far"])
async def test_mv3_fails_where_the_valve_is_not_closed_to_its_place(
    bench: Bench, monkeypatch: pytest.MonkeyPatch, wrong: str
) -> None:
    """W58: a plugin that takes the step and leaves the valve to its loop, or closes it to half
    the position it worked out."""
    from custom_components.vtherm_smart_boiler import mixing_drive

    drive_valve = mixing_drive.drive_valve

    def driven(drive: Any, *, step: Any = None, **given: Any) -> tuple[Any, float | None]:
        if wrong == "left_as_today" or step is None:
            return drive_valve(drive, **given)
        after, position = drive_valve(drive, step=step, **given)
        if position is None:
            return after, None
        return dataclasses.replace(after, position=position / 2), position / 2

    monkeypatch.setattr(mixing_drive, "drive_valve", driven)
    r = await bench.scenario("MV3")
    assert failed(r) == [CLOSED], r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv3_fails_where_the_valve_does_not_stand(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W58: a plugin that closes the valve to its place and lets its loop move it on too soon."""
    from custom_components.vtherm_smart_boiler.core import mixing

    monkeypatch.setattr(mixing, "X_HOLD_S", 10.0)
    r = await bench.scenario("MV3")
    assert failed(r) == ["the valve stands there for its two minutes"], r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv3_is_not_run_where_the_flow_swings_up_before_the_call(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The boiler's water warms between the runner's look and the call's control step: the plugin
    rightly takes the ramp, and nothing is told as failed."""
    mixing = sys.modules["mixing"]
    ready = mixing.ready_for_step

    async def then_warmer(r: Any) -> None:
        await ready(r)
        bench.rig.sim.plant.water = 38.0

    monkeypatch.setattr(mixing, "ready_for_step", then_warmer)
    r = await bench.scenario("MV3")
    assert failed(r) == [], r.notes
    assert r.notes[-1].startswith("NOT RUN — the boiler's flow left its place"), r.notes
    assert "flow=3" in r.notes[-1]


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv3_says_why_the_bedroom_never_called(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The boiler's flow never cool enough within the wait: the scenario ends with what it saw,
    the bedroom not called and control off."""
    mixing = sys.modules["mixing"]
    monkeypatch.setattr(mixing, "STEP_FLOW_C", 20.0)
    calls = bench.ha.calls
    with pytest.raises(AssertionError, match=r"never called: within 45 min .* the valve \d"):
        await bench.scenario("MV3")
    called = [
        data["temperature"]
        for _t, domain, service, data in calls
        if (domain, service) == ("climate", "set_temperature")
        and data["entity_id"] == "climate.zone_bedroom"
    ]
    assert called[-1] == mixing.SATISFIED
    r = bench.run.Run(bench.ha, await bench.ha.entities())
    assert await r.s("control") == "off"


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv3_is_not_run_where_the_step_is_too_small(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Under 3 K the plugin does not close the valve: nothing to judge, and said so at once."""
    monkeypatch.setattr(sys.modules["mixing"], "X_MIN_RISE_K", 4.0)
    r = await bench.scenario("MV3")
    assert r.notes[-1].startswith("NOT RUN — the bedroom's call would step the water from 34.6")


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


def _closes_as(monkeypatch: pytest.MonkeyPatch, *, when_it_begins: bool) -> None:
    """The plugin's position drive with W60 taken away: a close written only where the last value
    written was above 0 % — or, ``when_it_begins``, also as a safety close begins, never again."""
    from custom_components.vtherm_smart_boiler.core import mixing

    real = mixing._closed

    def closed(drive: Any, now: float, state: Any, owed: bool = False) -> tuple[Any, float | None]:
        write = not drive.holding or drive.position is None or drive.position > 0
        safety = mixing.DriveState.SAFETY
        if when_it_begins and state is safety and drive.state is not safety:
            write = True
        after, _value = real(drive, now, state, owed)
        written_at = now if write else drive.written_at
        return dataclasses.replace(after, written_at=written_at), 0.0 if write else None

    monkeypatch.setattr(mixing, "_closed", closed)


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv4_fails_where_the_valve_is_told_to_close_only_before_the_alarm(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W60: a plugin whose 0 % all came before the water was too hot — its loop's own while the
    valve was forced open, the idle one before a hand opened the valve. The sound valve then
    stays open and the second stage comes; the scenario closes it before it goes on."""
    _closes_as(monkeypatch, when_it_begins=False)
    r = await bench.scenario("MV4")
    mixing = sys.modules["mixing"]
    sent = mixing.timed_writes(r, 0.0, "number.boiler_sim_mixing_valve")
    opened, forced = [t for t, value in sent if value == 100.0][:2]
    # The sound valve: no close in its whole watch, then the runner's own.
    put_back = next(t for t, value in sent if t > opened and value == 0.0)
    assert opened + mixing.SOUND_S <= put_back < forced
    # The stuck one: the loop's own 0 % while it was forced open, which counts for nothing.
    assert any(value == 0.0 and forced < t < forced + mixing.FORCE_S for t, value in sent)
    for check in (
        "a sound valve told to close once the water was too hot",
        "a sound valve shut within its run",
        "no second stage for a valve that closes",
        "0 % written once the water was too hot",
        "0 % written again about every 60 s while it was too hot",
    ):
        assert check in failed(r), r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv4_fails_where_the_close_is_never_repeated(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W60: a plugin that writes 0 % as the close begins and never again: enough for the sound
    valve, not for the stuck one."""
    _closes_as(monkeypatch, when_it_begins=True)
    r = await bench.scenario("MV4")
    assert failed(r) == ["0 % written again about every 60 s while it was too hot"], r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv4_fails_where_the_plugin_opens_with_the_water_too_warm(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W58: a plugin whose loop opens with the mixed water over 3 K too warm; its safety is
    sound."""
    from custom_components.vtherm_smart_boiler.core import mixing

    real = mixing._loop_output

    def rises(drive: Any, short: float, *given: Any) -> float:
        return min(100.0, drive.output + 5.0) if short < -3.0 else real(drive, short, *given)

    monkeypatch.setattr(mixing, "_loop_output", rises)
    r = await bench.scenario("MV4")
    assert failed(r) == [FALLS], r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv5_fails_where_the_close_was_written_only_before_the_loss(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W60: a plugin that shows the valve's command closed but has written nothing since the
    sensor was lost."""
    from custom_components.vtherm_smart_boiler.core import mixing

    real = mixing._closed

    def silent(drive: Any, now: float, state: Any, owed: bool = False) -> tuple[Any, float | None]:
        after, value = real(drive, now, state, owed)
        return after, None if state is mixing.DriveState.SAFETY else value

    monkeypatch.setattr(mixing, "_closed", silent)
    r = await bench.scenario("MV5")
    assert "the close written after the loss" in failed(r), r.notes
    assert "closed" not in failed(r)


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


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv9_fails_where_the_valve_opens_in_hot_water(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W58: a plugin whose loop goes on opening in hot water: seen in the minute before the
    boiler's water is hot; then the limit holds the valve all the same."""
    from custom_components.vtherm_smart_boiler.core import mixing

    real = mixing._hot_water

    def opens(*args: Any, **given: Any) -> Any:
        return dataclasses.replace(real(*args, **given), only_closes=False)

    monkeypatch.setattr(mixing, "_hot_water", opens)
    r = await bench.scenario("MV9")
    # The last opening may come just before the look that finds the water hot, or just after it.
    assert failed(r) in ([NOT_OPENED], [NOT_OPENED, TO_LIMIT]), r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv9_fails_where_hot_water_sets_no_limit(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W58: a plugin that opens nothing in hot water but leaves the valve where it stood, and
    after the 22 minutes opens it as wide as its loop asks."""
    from custom_components.vtherm_smart_boiler.core import mixing

    monkeypatch.setattr(mixing, "wide_open", lambda _target, _flow: 1000.0)
    r = await bench.scenario("MV9")
    assert failed(r) == [TO_LIMIT, NOT_WIDER], r.notes


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv9_broken_off_leaves_no_hot_water(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A read that fails with the hot water on: it is stopped, and control is off."""
    mixing = sys.modules["mixing"]
    r = bench.run.Run(bench.ha, await bench.ha.entities())

    async def broken(_r: Any) -> Any:
        assert await r.s(mixing.DHW_ACTIVE) == "on"
        raise OSError("the link")

    monkeypatch.setattr(mixing, "draw_look", broken)
    with pytest.raises(OSError, match="the link"):
        await mixing.MV9(r)
    await bench.rig.advance(30)
    assert (await r.s(mixing.DHW_ACTIVE), await r.s("control")) == ("off", "off")


@pytest.mark.parametrize("bench", ["entity"], indirect=True)
async def test_mv9_says_why_no_hot_water_was_made(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The valve never wide enough within the wait: no hot water, what was seen said."""
    monkeypatch.setattr(sys.modules["mixing"], "DRAW_WIDER_PCT", 80.0)
    with pytest.raises(AssertionError, match=r"no hot water made: within 45 min .* the valve \d"):
        await bench.scenario("MV9")
    # None made: only the end's own stop.
    asked = [data for _t, _d, service, data in bench.ha.calls if service == "start_dhw"]
    assert asked == [{"minutes": 0}]


# --- the runner's own reading ---------------------------------------------------------------------


def test_the_runner_judges_by_the_plugin_s_numbers(runner: Any) -> None:
    """The runner's numbers are the plugin's (``core.mixing``, ``core.water``) and the
    setup script's circuit (the 45 °C a floor behind a valve the plugin runs is offered)."""
    from custom_components.vtherm_smart_boiler.config_flow import MIXING_FLOOR_MAX_C
    from custom_components.vtherm_smart_boiler.core import mixing, water
    from custom_components.vtherm_smart_boiler.core.installation import CircuitControl

    module = runner("mixing")
    assert module.EXCESS_K == mixing.EXCESS_FIRST_K[CircuitControl.MIXING_VALVE]
    assert (module.OVERHEAT_K, module.OVERHEAT_S) == (mixing.OVERHEAT_K, mixing.OVERHEAT_S)
    assert (module.STUCK_S, module.VALVE_RUN_S) == (mixing.STUCK_S, mixing.VALVE_RUN_S)
    assert module.CLOSE_REPEAT_S == mixing.CLOSE_REPEAT_S  # W60
    assert module.HOLD_S == water.HOLD_S
    setup = sys.modules["setup_instance"]
    assert setup.MIXING_MAX == MIXING_FLOOR_MAX_C
    assert module.HOT_ENOUGH > setup.MIXING_MAX + mixing.OVERHEAT_K


def test_the_runner_works_the_valves_place_out_as_the_plugin(runner: Any) -> None:
    """W58: X by the runner is the plugin's (``core.mixing.position_for``), with a flow cooler than
    the circuit's water, between, and stuck above the new setpoint; its numbers are the plugin's."""
    from custom_components.vtherm_smart_boiler.core import controller, mixing

    module = runner("mixing")
    for name in (
        "X_MIN_RISE_K",
        "X_RETURN_BELOW_K",
        "X_WATER_ABOVE_K",
        "X_FLOW_RISE_K",
        "X_FLOW_MARGIN_K",
        "X_HOLD_S",
    ):
        assert getattr(module, name) == getattr(mixing, name), name
    assert module.JOIN_BELOW_K == controller.JOIN_BELOW_K
    step = mixing.WaterStep(34.6, 37.9)
    for position in (0.0, 47.7, 100.0):
        for flow in (20.0, 30.6, 34.5, 36.0, 37.6, 50.0):
            assert module.x_position(
                position, flow, target=29.6, previous=step.previous, new=step.setpoint
            ) == pytest.approx(mixing.position_for(position, target=29.6, flow=flow, step=step))


def test_the_runner_works_hot_water_s_limit_out_as_the_plugin(runner: Any) -> None:
    """W58: the limit by the runner is the plugin's (``core.mixing.wide_open``), with water cooler
    than the circuit's, near it and hot; its numbers are the plugin's, and the hot water's flow it
    waits for the valve by is its simulator's."""
    from custom_components.boiler_sim.profiles import BOILERS

    from custom_components.vtherm_smart_boiler.core import mixing

    module = runner("mixing")
    for name in (
        "WATER_SHARE_POWER",
        "HOT_WATER_RISE_K",
        "HOT_WATER_BELIEVED_S",
        "HOT_WATER_TAIL_S",
        "HOT_WATER_WIDER",
        "VALVE_OPEN_STEP_PCT",
        "VALVE_MIN_CHANGE_PCT",
        "REOPEN_S",
        "REOPEN_SHORT_K",
        "CLOSE_IN_PROPORTION_K",
    ):
        assert getattr(module, name) == getattr(mixing, name), name
    assert load("entity")["boiler_sim"]["boiler"] == "condensing_small"
    assert BOILERS["condensing_small"].dhw_flow == module.DRAW_FLOW_C
    for target in (25.0, 29.6, 45.0):
        for flow in (20.0, target, target + 1.0, 40.1, 70.0, 80.0):
            assert module.wide_open(target, flow) == pytest.approx(mixing.wide_open(target, flow))
    # The plan's figures, by hand: 100 · (6 / 45)^0.6 and 100 · (6 / 30)^0.6.
    assert module.wide_open(30.0, 70.0) == pytest.approx(29.9, abs=0.05)
    assert module.wide_open(45.0, 70.0) == pytest.approx(38.1, abs=0.05)
    assert module.wide_open(30.0, 20.0) == 100.0


Written = list[tuple[float, float]]
# MV9's hot water as the plugin holds it, from its start: the limit at 70 °C, then 5 % a step up to
# 1.5 times it; the limit gone, on from there.
GOOD: Written = [
    (81, 29.7),
    (1341, 34.7),
    (1371, 39.7),
    (1401, 44.5),
    (2241, 46.0),
    (2571, 51.0),
]


def _drawn(module: Any, sent: Written, **changed: Any) -> Any:
    """MV9's checks on a made-up hot water of 35 minutes begun at 1000 s with the valve at 41 %,
    looked at every 10 s for 47: ``sent`` at so many seconds in; ``changed``, each a function of a
    look's seconds and its value, in place of what the look read."""

    def value(name: str, t: float, read: Any) -> Any:
        return changed[name](t, read) if name in changed else read

    looks = []
    for t in range(10, 2830, 10):
        hot = 60 < t < 2100
        rule = "hot_water_limit" if t > 80 else "hot_water"
        rule = rule if t < 2220 else "reopening"
        read = {
            "drawn": t < 2100,
            "flow": 70.0 if hot else 34.0,
            "setpoint": 34.6,
            "target": 29.6,
            "mixed": 26.0 if t < 2600 else 29.2,
            "state": "regulating",
            "rule": rule if t < 2600 else "loop",
        }
        looks.append(module.DrawLook(1000.0 + t, **{k: value(k, t, v) for k, v in read.items()}))
    r = sys.modules["run"].Run(None, {})
    module.judge_draw(r, looks, [(1000.0 + t, v) for t, v in sent], 41.0, 1000.0)
    return r


@pytest.mark.parametrize(
    ("sent", "seen"),
    [
        (GOOD, []),
        ([(8, 42.6), *GOOD], []),  # before the plugin could know of the hot water
        ([(35, 42.6), *GOOD], [NOT_OPENED]),
        ([GOOD[0], (1310, 30.5), *GOOD[1:]], [NOT_OPENED, TO_LIMIT]),
        ([(200, 29.7), *GOOD[1:]], [TO_LIMIT]),  # late
        ([(81, 28.5), *GOOD[1:]], [TO_LIMIT, BY_STEPS]),  # too narrow, then up by 6.2 %
        ([(81, 35.0), (111, 29.7), *GOOD[1:]], [TO_LIMIT, NOT_WIDER]),  # by steps
        (GOOD[1:], [TO_LIMIT]),  # the valve left where it stood
        ([GOOD[0], *GOOD[4:]], [OPENS_AGAIN, BY_STEPS]),  # only after the hot water
        ([*GOOD[:4], (1431, 46.0)], [NOT_WIDER]),
        ([*GOOD[:4], (2130, 47.0)], []),  # the hot water over: no limit
        ([GOOD[0], (1341, 39.7), *GOOD[3:]], [BY_STEPS]),
        ([*GOOD, (2700, 60.0)], [BY_STEPS]),
        ([], [TO_LIMIT, OPENS_AGAIN]),
    ],
)
def test_mv9_judges_what_was_written(runner: Any, sent: Written, seen: list[str]) -> None:
    r = _drawn(runner("mixing"), sent)
    assert failed(r) == seen, r.notes


@pytest.mark.parametrize(
    ("changed", "seen"),
    [
        ({"rule": lambda t, rule: "loop" if t < 1300 else rule}, [RULE_TOLD]),
        ({"rule": lambda t, rule: None if t < 1300 else rule}, [RULE_TOLD]),
        ({"rule": lambda t, rule: rule if t < 2220 else "hot_water"}, [RULE_OVER, REOPENED]),
        ({"rule": lambda t, rule: rule if t < 2220 else "loop"}, [REOPENED]),
        # The boiler's water never hot, never a number, or the hot water over too soon or never.
        ({"flow": lambda _t, _flow: 34.0}, [NOT_MADE]),
        ({"flow": lambda _t, _flow: None}, [NOT_MADE]),
        ({"target": lambda _t, _target: None}, [NOT_MADE]),
        ({"drawn": lambda t, _drawn: t < 600}, [NOT_MADE]),
        ({"drawn": lambda _t, _drawn: True}, [NOT_MADE]),
        ({"drawn": lambda _t, _drawn: False}, [NOT_MADE]),
        # Without the setpoint the plugin has no limit in the first 22 minutes: none is judged.
        ({"setpoint": lambda _t, _setpoint: None}, [NOT_MADE]),
        # A look lost here and there changes nothing.
        ({"flow": lambda t, flow: None if t % 300 == 0 else flow}, []),
    ],
)
def test_mv9_judges_what_was_seen(runner: Any, changed: dict[str, Any], seen: list[str]) -> None:
    r = _drawn(runner("mixing"), GOOD, **changed)
    assert failed(r) == seen, r.notes


@pytest.mark.parametrize(
    "changed",
    [
        {"mixed": lambda t, mixed: 28.5 if t > 2100 else mixed},  # not well short
        {"flow": lambda t, flow: 33.0 if t > 2100 else flow},  # the boiler's water not back
        {"mixed": lambda t, mixed: 29.2 if t > 2210 and t % 20 else mixed},  # one look alone
        {"state": lambda t, state: "held" if t > 2100 else state},
    ],
)
def test_mv9_says_where_the_reopening_was_not_judged(runner: Any, changed: dict[str, Any]) -> None:
    changed = {"rule": lambda t, rule: rule if t < 2220 else "loop", **changed}
    r = _drawn(runner("mixing"), GOOD, **changed)
    assert failed(r) == [], r.notes
    assert r.notes[-1].strip().startswith("the rule reopening not checked"), r.notes


async def test_mv9_is_not_run_on_a_controller_s_target(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    mixing = runner("mixing")
    run = sys.modules["run"]
    assert run.scenario_roles("MV9") == {"entity"}

    async def drive_a(_r: Any) -> str:
        return "target"

    monkeypatch.setattr(mixing, "need_circuit", drive_a)
    with pytest.raises(run.NotRun, match="run by its position"):
        await mixing.MV9(run.Run(None, {}))


@pytest.mark.parametrize(
    ("flow", "wanted"),
    [
        (34.5, 37.2),  # 50 · (34.5 − 24.6) / (37.9 − 24.6)
        (50.0, 48.9),  # stuck high: counted 3 K above the setpoint before
        (20.0, 22.6),  # cooler than the circuit's water: its target + 1 K
    ],
)
def test_the_valves_place_by_hand(runner: Any, flow: float, wanted: float) -> None:
    place = runner("mixing").x_position(50.0, flow, target=29.6, previous=34.6, new=37.9)
    assert place == pytest.approx(wanted, abs=0.05)


@pytest.mark.parametrize(
    ("flow", "mixed", "ramp"),
    [
        (34.5, 29.0, False),
        (36.8, 29.0, False),
        (36.9, 29.0, True),  # 1 K below the new setpoint: the ramp
        (39.0, 29.0, True),
        (28.0, 29.0, False),  # 1 K cooler than the mixed water: still a step
        (27.9, 29.0, True),
        (34.5, None, False),
        (None, 29.0, False),  # not known here: judged as a failure, never excused
    ],
)
def test_the_runner_knows_when_the_plugin_takes_the_ramp(
    runner: Any, flow: float | None, mixed: float | None, ramp: bool
) -> None:
    module = runner("mixing")
    assert module.takes_no_step(module.Look(0.0, 50.0, flow, mixed), 37.9) is ramp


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
    assert mixing.timed_writes(r, 10.0, target) == [(10.0, 29.5), (15.0, 30.0)]


def test_the_runner_counts_only_the_closes_of_the_alarm(runner: Any) -> None:
    """W60: a 0 % of the control step the alarm came on in, or later while it lasts: not the
    loop's own of the step before, not another value, not another entity's, not one after the
    alarm; none without an alarm. A repeat that never came is a gap."""
    from types import SimpleNamespace

    mixing = runner("mixing")
    valve = "number.boiler_sim_mixing_valve"

    def write(t: float, value: Any, entity: str = valve) -> tuple[float, str, str, dict[str, Any]]:
        return (t, "number", "set_value", {"entity_id": entity, "value": value})

    calls = [
        write(985.0, 0),  # the loop's own, a control step before the close
        write(995.0, 0),  # the close: the look sees the alarm 5 s later
        write(1001.0, 100),
        write(1002.0, None),
        write(1003.0, 0, "number.boiler_sim_mixing_target"),
        write(1055.0, 0.0),
        write(1300.0, 0),  # the alarm off since 1200
    ]
    watch = mixing.Watch(SimpleNamespace(ha=SimpleNamespace(calls=calls)))
    assert mixing.closes_after(watch.r, watch) == []
    watch.on["alarm_mixed_water_too_hot"] = 1000.0
    watch.cooled_at = 1200.0
    assert mixing.closes_after(watch.r, watch) == [995.0, 1055.0]
    assert mixing.repeat_gaps([995.0, 1055.0], 1120.0) == [60.0]
    assert mixing.repeat_gaps([995.0, 1055.0], 1200.0) == [60.0, 145.0]
    assert mixing.repeat_gaps([995.0], 1200.0) == [205.0]
    assert mixing.repeat_gaps([], 1200.0) == []


def test_the_runner_leaves_its_own_writes_out_of_the_plugin_s(runner: Any) -> None:
    """W58, MV4: from the last value the plugin wrote before the mixed water was far too warm to
    the alarm; not the runner's 100 %, nothing after the alarm, nothing where it never was."""
    from types import SimpleNamespace

    mixing = runner("mixing")
    sent = [(10, 20.0), (20, 25.0), (30, 100), (40, 100), (41, 10.0), (50, 100), (60, 0), (120, 0)]
    calls = [
        (
            float(t),
            "number",
            "set_value",
            {"entity_id": "number.boiler_sim_mixing_valve", "value": v},
        )
        for t, v in sent
    ]
    watch = mixing.Watch(SimpleNamespace(ha=SimpleNamespace(calls=calls)))
    assert mixing.own_writes_over(watch.r, watch) == []
    watch.over_at = 35.0
    assert mixing.own_writes_over(watch.r, watch) == [25.0, 10.0, 0.0, 0.0]
    watch.on["alarm_mixed_water_too_hot"] = 62.0
    assert mixing.own_writes_over(watch.r, watch) == [25.0, 10.0, 0.0]
    watch.over_at = 5.0
    assert mixing.own_writes_over(watch.r, watch) == [20.0, 25.0, 10.0, 0.0]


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


# --- L52 (J4 on qas bdc1a78, 2026-12-10): VT's off part is not judged -------------------------


class _Clock:
    """The runner's clock and its waits on a timeline of the rooms' states, nothing connected:
    ``rooms(t)`` gives each room's duty and valve at ``t``; ``hot(t)`` the mixed water's heat and
    ``alarm`` when the too-hot alarm came on."""

    def __init__(self, rooms: Any = None, hot: Any = None, alarm: float | None = None) -> None:
        self.t = 0.0
        self.rooms = rooms
        self.hot = hot
        self.alarm = alarm
        self.calls: list[Any] = []

    def time(self) -> float:
        return self.t

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        zone = entity_id.removeprefix("climate.")
        duty, _valve = self.rooms(self.t)[zone]
        return {"state": "heat", "attributes": {} if duty is None else {"on_percent": duty}}

    async def until(self, predicate: Any, within: float, poll: float) -> float | None:
        start = self.t
        while self.t - start <= within:
            if await predicate():
                return self.t - start
            self.t += poll
        return None


def _runner_on(clock: _Clock, run: Any) -> Any:
    """A ``Run`` whose states are the clock's: a room's valve, the mixed water, the alarms."""
    from types import SimpleNamespace

    async def s(entity: str) -> str | None:
        if entity.startswith("switch.boiler_sim_"):
            zone = entity.removeprefix("switch.boiler_sim_").removesuffix("_valve")
            return clock.rooms(clock.t)[zone][1]
        if entity == sys.modules["setup_instance"].MIXED_WATER:
            return "52.0" if clock.hot(clock.t) else "44.0"
        if entity == "alarm_mixed_water_too_hot":
            return "on" if clock.alarm is not None and clock.t >= clock.alarm else "off"
        return "off"

    return SimpleNamespace(ha=clock, s=s)


@pytest.mark.parametrize(
    ("timeline", "ready"),
    [
        # The cycle running keeps its 54-s on-part, then VT's next cycle at 300 s runs at full
        # duty: ready 70 s into it — never on the short on-part.
        (lambda t: (1.0, "on" if t < 54 or t >= 300 else "off"), 370.0),
        # Full duty and the valve on from the start: ready after the valve's 70 s.
        (lambda t: (1.0, "on"), 70.0),
        # A climate that shows no duty: the valve alone.
        (lambda t: (None, "on"), 70.0),
        # Below full duty, the valve unavailable, or off: never — the wait ends without.
        (lambda t: (0.6, "on"), None),
        (lambda t: (1.0, "unavailable"), None),
        (lambda t: (1.0, "off"), None),
    ],
)
async def test_control_waits_for_vt_at_full_duty(
    runner: Any, monkeypatch: pytest.MonkeyPatch, timeline: Any, ready: float | None
) -> None:
    from types import SimpleNamespace

    mixing = runner("mixing")
    clock = _Clock(rooms=lambda t: {zone: timeline(t) for zone in ("zone_living", "zone_bath")})
    monkeypatch.setattr(mixing, "time", SimpleNamespace(time=clock.time))
    r = _runner_on(clock, sys.modules["run"])
    assert await mixing.full_duty(r, ["zone_living", "zone_bath"]) == ready


async def test_one_room_short_holds_both(runner: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every calling room must run at full duty: one still in its short on-part holds the start."""
    from types import SimpleNamespace

    mixing = runner("mixing")

    def rooms(t: float) -> dict[str, tuple[float | None, str]]:
        return {
            "zone_living": (1.0, "on"),
            "zone_bath": (1.0, "on" if t < 54 or t >= 200 else "off"),
        }

    clock = _Clock(rooms=rooms)
    monkeypatch.setattr(mixing, "time", SimpleNamespace(time=clock.time))
    assert await mixing.full_duty(_runner_on(clock, None), ["zone_living", "zone_bath"]) == 270.0


async def test_mv4_times_the_trip_from_the_last_unbroken_stretch(
    runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L52: the mixed water past the limit for 54 s, back below in VT's off part, then past it
    again from 400 s, the alarm at 463 s: the trip is 63 s, not 463."""
    from types import SimpleNamespace

    mixing = runner("mixing")
    clock = _Clock(hot=lambda t: t < 54 or t >= 400, alarm=463.0)
    monkeypatch.setattr(mixing, "time", SimpleNamespace(time=clock.time))
    r = _runner_on(clock, None)

    async def circuit(_r: Any) -> dict[str, Any]:
        return {"state": "safety", "safety": "too_hot"}

    monkeypatch.setattr(mixing, "circuit", circuit)
    watch = mixing.Watch(r)
    while clock.t <= 500:
        await watch.look()
        clock.t += 5
    assert watch.hot_at == 400.0
    assert watch.on["alarm_mixed_water_too_hot"] - watch.hot_at == 65.0  # the look 5 s after
    assert mixing._within(watch.on["alarm_mixed_water_too_hot"] - watch.hot_at, 60.0, 60.0)


async def test_base_puts_the_floor_s_circuit_back(bench: Bench, runner: Any) -> None:
    """J4 on qas 284af33: a host stopped inside MV7 leaves the floor fixed and its curve changed;
    ``base.py mixing`` puts back the base the runner expects — its form as MV7's ``finally``
    answers it, its curve as the page saves it — and the base check finds nothing changed. Not on
    an instance of another role, nor while control is on."""
    base = runner("base")
    walk = sys.modules["walk"]
    hass = bench.rig.hass
    assert bench.rig.entry is not None
    entry_id = bench.rig.entry.entry_id
    # Its curve changed on the page while it follows it, then the circuit fixed, as MV7 leaves it.
    view = await walk.page_view(bench.ha.ws_cmd)
    (floor,) = [c for c in view["circuits"] if c["control"] == "mixing_valve"]
    await bench.ha.ws_cmd(
        {
            "type": f"{DOMAIN}/curve/save",
            "circuits": {floor["id"]: {"mixing_slope": 1.2, "mixing_shift": 3.0}},
        }
    )
    await bench.rig.advance(30)
    await walk.save_options(
        bench.ha.rest,
        entry_id,
        {"mixing_target": "fixed", "mixing_temperature": 35.0},
        ("circuit_2",),
        required=["mixing_target"],
    )
    await bench.rig.advance(30)
    run = bench.run
    (bench.rig.entry,) = hass.config_entries.async_entries(DOMAIN)
    drift = [
        d
        for d in run.base_drift(run.flat_options(dict(bench.rig.entry.options)))
        if d.startswith("mixing.")
    ]
    assert drift, "the floor's circuit changed"
    hass.states.async_set("input_text.j4_role", "gateway")
    assert await base.mixing_base(bench.ha) == 1
    hass.states.async_set("input_text.j4_role", bench.role)
    assert await base.mixing_base(bench.ha) == 0
    await bench.rig.advance(30)
    (bench.rig.entry,) = hass.config_entries.async_entries(DOMAIN)
    flat = run.flat_options(dict(bench.rig.entry.options))
    assert {k: flat[k] for k in run.MIXING_BASE} == run.MIXING_BASE
    assert [d for d in run.base_drift(flat) if d.startswith("mixing.")] == []
    # Run again on the base: nothing to save.
    assert await base.mixing_base(bench.ha) == 0


async def test_base_puts_the_floor_s_circuit_back_after_a_host_stopped_inside_mv8(
    bench: Bench, runner: Any
) -> None:
    """A host stopped inside MV8 leaves the target on its curve, a slope of 1.2 stored on the page
    — above 0.6 on a floor, so the form warns once, with no confirmation stored: ``base.py mixing``
    submits the same answers again (the form's own warning) and the page puts the curve back."""
    base = runner("base")
    walk = sys.modules["walk"]
    assert bench.rig.entry is not None
    view = await walk.page_view(bench.ha.ws_cmd)
    (floor,) = [c for c in view["circuits"] if c["control"] == "mixing_valve"]
    await bench.ha.ws_cmd(
        {
            "type": f"{DOMAIN}/curve/save",
            "circuits": {floor["id"]: {"mixing_slope": 1.2, "mixing_shift": 3.0}},
        }
    )
    await bench.rig.advance(30)
    run = bench.run
    (bench.rig.entry,) = bench.rig.hass.config_entries.async_entries(DOMAIN)
    flat = run.flat_options(dict(bench.rig.entry.options))
    assert flat["mixing.mixing_slope"] == 1.2  # stored, and never confirmed
    bench.rig.hass.states.async_set("input_text.j4_role", "gateway")
    assert await base.mixing_base(bench.ha) == 1  # not an instance of this role
    bench.rig.hass.states.async_set("input_text.j4_role", bench.role)
    assert await base.mixing_base(bench.ha) == 0
    await bench.rig.advance(30)
    (bench.rig.entry,) = bench.rig.hass.config_entries.async_entries(DOMAIN)
    flat = run.flat_options(dict(bench.rig.entry.options))
    assert {k: flat[k] for k in run.MIXING_BASE} == run.MIXING_BASE
    assert [d for d in run.base_drift(flat) if d.startswith("mixing.")] == []


def test_base_splits_the_floor_s_base_between_its_form_and_the_page(runner: Any) -> None:
    run = runner("run")
    base = runner("base")
    form, page = base.mixing_changes(run.MIXING_BASE)
    assert page == {"mixing_slope": 0.5, "mixing_shift": 0.0}
    assert form == {"mixing_target": "curve", "max_flow": 45.0, "floor_limiter": True}


async def test_mv8_fails_where_a_save_that_should_be_refused_is_stored(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MV8 tells a curve the plugin stored where it should have refused it: a value inside the
    bounds stands in for one the plugin lets through; the curve is put back all the same."""
    mixing = sys.modules["mixing"]
    monkeypatch.setattr(mixing, "PAGE_REFUSED", ({"mixing_slope": 1.0},))
    r = await bench.scenario("MV8")
    assert failed(r)[:2] == ["refused {'mixing_slope'", "nothing stored by a refusal"], r.notes
    (bench.rig.entry,) = bench.rig.hass.config_entries.async_entries(DOMAIN)
    run = bench.run
    flat = run.flat_options(dict(bench.rig.entry.options))
    assert flat["mixing.mixing_slope"] == 0.5
