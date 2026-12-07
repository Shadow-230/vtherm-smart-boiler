"""J4's "heat now" and ignition-count scenarios (``devenv/j4/tank.py``, Z1 to Z8) held against the
real plugin, VT and the simulator in-process: the stand-alone role set up by the setup script
through the real flows (``setup_instance.py``, with the simulator's tank), and the runner's ``HA``
replaced by one on this Home Assistant — its WebSocket API for the plugin's commands and the
actions, its clock moved on for the runner's waits. Home Assistant's restarts are made here as
they reach the plugin and the simulator: the entry stopped — with the stop's return, or, for a
crash, without it — the simulator started again from what it stored, and the entry started
again. So a change to the plugin or the simulator that the scenarios would fail on fails here
first, with no test Home Assistant; and each scenario finds what it is there to find.

The runner's ``lib.py`` reads the test instances' access data when imported, so a stand-in takes
its place, as in ``tests/test_j4_q5.py``: nothing connects anywhere."""

from __future__ import annotations

import asyncio
import importlib
import json
import sys
import types
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml
from homeassistant.const import EVENT_CALL_SERVICE, EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.json import JSONEncoder
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_j4_setup import _rest

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DEVENV = Path(__file__).resolve().parents[2] / "devenv"


@pytest.fixture
def j4(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any, Any]]:
    """The runner's ``run``, ``tank`` and ``setup_instance`` modules, loaded with a stand-in
    ``lib``; sys.path and sys.modules as they were afterwards."""
    lib = types.ModuleType("lib")
    lib.__dict__.update(
        CONTAINER="ha-test",
        DIR="/opt/ha-test",
        HA=object,
        ROLE_ENTITY="input_text.j4_role",
        ROOT=DEVENV.parent,
        SIGNALS=(),
        ssh=None,
    )
    monkeypatch.syspath_prepend(str(DEVENV / "j4"))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", lib)
    tank = importlib.import_module("tank")
    setup = importlib.import_module("setup_instance")
    yield sys.modules["run"], tank, setup
    for name in set(sys.modules) - before:
        del sys.modules[name]


def _plain(value: Any) -> Any:
    """What the WebSocket and REST APIs would give: JSON."""
    return json.loads(json.dumps(value, cls=JSONEncoder))


class InProcessHA:
    """The runner's ``HA`` (``devenv/j4/lib.py``) on this Home Assistant: commands and actions
    over its WebSocket API, states and the registries read directly, the recorder's history from
    the state changes seen since the test began, the plugin's diagnostics from its own code, and
    each wait the clock moved on."""

    def __init__(self, hass: HomeAssistant, ws: Any, freezer: Any) -> None:
        self.hass, self.ws, self.freezer = hass, ws, freezer
        self.gw: list[tuple[float, str, object]] = []
        self.calls: list[tuple[float, str, str, dict[str, Any]]] = []
        self.changes: dict[str, list[tuple[float, str]]] = {}
        self._id = 0
        for entity_id, state in ((s.entity_id, s) for s in hass.states.async_all()):
            self.changes[entity_id] = [(state.last_changed.timestamp(), state.state)]
        hass.bus.async_listen(EVENT_CALL_SERVICE, self._called)
        hass.bus.async_listen(EVENT_STATE_CHANGED, self._changed)

    def _called(self, event: Event[Any]) -> None:
        data = event.data
        self.calls.append(
            (
                dt_util.utcnow().timestamp(),
                data["domain"],
                data["service"],
                dict(data["service_data"]),
            )
        )

    def _changed(self, event: Event[Any]) -> None:
        new = event.data["new_state"]
        if new is not None:
            self.changes.setdefault(new.entity_id, []).append(
                (new.last_changed.timestamp(), new.state)
            )

    async def __aenter__(self) -> InProcessHA:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        self._id += 1
        await self.ws.send_json({**payload, "id": self._id})
        while True:
            reply = await self.ws.receive_json()
            if reply.get("id") == self._id and reply.get("type") == "result":
                break
        await settle(self.hass)
        if not reply.get("success", True):
            raise RuntimeError(f"{payload['type']}: {reply.get('error')}")
        return reply.get("result")

    async def call(self, domain: str, service: str, **data: Any) -> dict[str, Any] | None:
        try:
            return await self.ws_cmd(
                {"type": "call_service", "domain": domain, "service": service, "service_data": data}
            )
        except RuntimeError as err:
            return {"error": str(err)}

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        found = self.hass.states.get(entity_id)
        return None if found is None else _plain(found.as_dict())

    async def states(self) -> dict[str, dict[str, Any]]:
        return {s.entity_id: _plain(s.as_dict()) for s in self.hass.states.async_all()}

    async def entities(self) -> dict[str, str]:
        registry = er.async_get(self.hass)
        return {
            e.translation_key: e.entity_id
            for e in registry.entities.values()
            if e.platform == DOMAIN and e.translation_key
        }

    async def issues(self) -> list[dict[str, Any]]:
        return [
            {"issue_id": issue.issue_id, "domain": issue.domain}
            for issue in ir.async_get(self.hass).issues.values()
            if issue.domain == DOMAIN and issue.active and not issue.dismissed_version
        ]

    async def entry(self, domain: str, title: str | None = None) -> dict[str, Any]:
        found = next(
            e
            for e in self.hass.config_entries.async_entries(domain)
            if title is None or e.title == title
        )
        return {"entry_id": found.entry_id, "domain": domain, "title": found.title}

    async def rest(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        assert method == "GET", (method, path)
        url = urlsplit(path)
        if url.path == "/api/config":
            return 200, {"time_zone": self.hass.config.time_zone, "state": "RUNNING"}
        if url.path.startswith("/api/history/period/"):
            since = datetime.fromisoformat(url.path.rsplit("/", 1)[1]).timestamp()
            query = parse_qs(url.query)
            entity_id = query["filter_entity_id"][0]
            # Home Assistant's history API: with no end time, one day from the start (L31).
            end = (
                datetime.fromisoformat(query["end_time"][0]).timestamp()
                if "end_time" in query
                else since + 24 * 3600
            )
            seen = self.changes.get(entity_id, [])
            before = [c for c in seen if c[0] <= since][-1:]
            rows = [*before, *(c for c in seen if since < c[0] < end)]
            return 200, [
                [
                    {"state": state, "last_changed": dt_util.utc_from_timestamp(at).isoformat()}
                    for at, state in rows
                ]
            ]
        if url.path.startswith("/api/diagnostics/config_entry/"):
            from custom_components.vtherm_smart_boiler.diagnostics import (
                async_get_config_entry_diagnostics,
            )

            entry = self.hass.config_entries.async_get_entry(url.path.rsplit("/", 1)[1])
            assert entry is not None
            return 200, {"data": _plain(await async_get_config_entry_diagnostics(self.hass, entry))}
        raise AssertionError(f"the scenarios ask nothing else: {path}")

    async def wait(self, seconds: float) -> None:
        step = 5.0 if seconds <= 900 else 30.0 if seconds <= 2 * 3600 else 300.0
        left = seconds
        while left > 0:
            tick = min(step, left)
            self.freezer.tick(tick)
            async_fire_time_changed(self.hass)
            await settle(self.hass)
            left -= tick

    async def until(
        self, predicate: Callable[[], Awaitable[bool]], within: float, poll: float = 2.0
    ) -> float | None:
        start = dt_util.utcnow().timestamp()
        while (now := dt_util.utcnow().timestamp()) - start < within:
            if await predicate():
                return now - start
            await self.wait(poll)
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        return [c for c in self.gw if c[0] >= t and (kind is None or c[1] == kind)]


async def settle(hass: HomeAssistant) -> None:
    """Let the plugin's background work go on: a run waits on state changes and the clock."""
    for _ in range(3):
        await hass.async_block_till_done()
        await asyncio.sleep(0)


@dataclass
class Bench:
    hass: HomeAssistant
    ha: InProcessHA
    run: Any
    tank: Any
    conf: dict[str, Any]

    def runner(self) -> Any:
        return self.run.Run(self.ha, {})

    async def scenario(self, sid: str) -> Any:
        r = self.run.Run(self.ha, await self.ha.entities())
        await self.run.SCENARIOS[sid](r)
        return r

    @property
    def entry(self) -> Any:
        (found,) = self.hass.config_entries.async_entries(DOMAIN)
        return found

    async def restart(self, *, crash: bool) -> None:
        """Home Assistant restarted, as it reaches the plugin and the simulator: the entry
        stopped — the stop's return made, unless it crashed —, the simulator started again from
        what it stored, the entry started again."""
        from custom_components.boiler_sim import sim_config
        from custom_components.boiler_sim.simulation import Simulation

        from custom_components.vtherm_smart_boiler.heat_now import HeatNow

        entry_id = self.entry.entry_id
        original = HeatNow._async_return_at_stop
        if crash:

            async def none(self: HeatNow, timeout_s: float) -> None:
                return None

            HeatNow._async_return_at_stop = none  # type: ignore[method-assign]
        try:
            assert await self.hass.config_entries.async_unload(entry_id)
        finally:
            HeatNow._async_return_at_stop = original  # type: ignore[method-assign]
        await settle(self.hass)
        hub = self.hass.data["boiler_sim"]
        hub.sim = Simulation(sim_config(self.conf), dt_util.utcnow().timestamp())
        hub.sim.restore(await hub.memory.async_load())
        hub.refresh()
        assert await self.hass.config_entries.async_setup(entry_id)
        await settle(self.hass)


@pytest.fixture
async def bench(
    hass: HomeAssistant,
    hass_client: Any,
    hass_ws_client: Any,
    freezer: Any,
    j4: tuple[Any, Any, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> Bench:
    """The stand-alone instance as the setup script makes it (devenv/config/standalone.yaml),
    with the fault injector the heat-now scenarios start from."""
    from aiohttp.web import WebSocketResponse
    from custom_components.boiler_sim import CONFIG_SCHEMA
    from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

    run, tank, setup = j4
    # The clock stays where the test began: the API client's token was made then. It moves on in
    # steps no client reads between, so the WebSocket server's heartbeat would close the runner's
    # connection for a pong never read (a real runner reads all the while): none here.
    opened = WebSocketResponse.__init__

    def without_heartbeat(self: WebSocketResponse, *args: Any, **kwargs: Any) -> None:
        opened(self, *args, **{**kwargs, "heartbeat": None})

    monkeypatch.setattr(WebSocketResponse, "__init__", without_heartbeat)
    VersatileThermostatAPI.get_vtherm_api(hass)
    config = yaml.safe_load((DEVENV / "config" / "standalone.yaml").read_text())
    assert await async_setup_component(
        hass, "input_boolean", {"input_boolean": config["input_boolean"]}
    )
    assert await async_setup_component(hass, "boiler_sim", {"boiler_sim": config["boiler_sim"]})
    assert await async_setup_component(hass, "j4_faults", {})
    for domain in ("versatile_thermostat", DOMAIN):
        assert await async_setup_component(hass, domain, {})
    await hass.async_block_till_done()
    rest = await _rest(hass, hass_client)

    async def state(entity_id: str) -> dict[str, Any] | None:
        found = hass.states.get(entity_id)
        return None if found is None else {"state": found.state}

    made = await setup.set_up(rest, state, "standalone")
    assert made[-1] == "Smart Boiler: standalone"
    await settle(hass)
    ws = await hass_ws_client(hass)
    conf = CONFIG_SCHEMA({"boiler_sim": config["boiler_sim"]})["boiler_sim"]
    ha = InProcessHA(hass, ws, freezer)
    await ha.wait(60)
    return Bench(hass, ha, run, tank, conf)


def _passed(r: Any) -> None:
    assert r.ok, "\n".join(r.notes)


# --- the scenarios, passing on the real plugin -------------------------------------------------


async def test_the_role_maps_the_tank_and_the_counts(bench: Bench, j4: Any) -> None:
    """The setup script's stand-alone entry: a single-function boiler with a tank, every tank
    signal and both counts mapped as the scenarios read them; "heat now" offered."""
    _run, tank, setup = j4
    options = bench.entry.options
    assert options["boiler"]["type"] == "single_tank"
    for key, entity in setup.TANK_SIGNALS.items():
        assert options["signals"][key] == entity, key
    assert setup.TANK_SIGNALS["dhw_setpoint_control"] == tank.NUMBER
    assert setup.TANK_SIGNALS["dhw_setpoint"] == tank.CONFIRMED
    assert setup.TANK_SIGNALS["failed_ignitions"] == tank.FAILED
    assert setup.TANK_SIGNALS["flame_losses"] == tank.LOSSES
    view = await tank.heat_now(bench.runner())
    assert view["available"] is True
    assert view["refusal"] is None


async def test_z1_a_normal_run(bench: Bench) -> None:
    r = await bench.scenario("Z1")
    _passed(r)
    raised = [c for c in bench.ha.calls if c[1:3] == ("number", "set_value")]
    assert [c[3]["value"] for c in raised] == [56.0, 50.0]  # the plugin's writes, and only them


async def test_z2_the_cooldown(bench: Bench) -> None:
    _passed(await bench.scenario("Z2"))


async def test_z3_the_limit(bench: Bench) -> None:
    _passed(await bench.scenario("Z3"))


async def test_z4_the_confirmation_frozen(bench: Bench) -> None:
    _passed(await bench.scenario("Z4"))


async def test_z5_a_clean_restart(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    async def restart(r: Any) -> None:
        await bench.restart(crash=False)

    monkeypatch.setattr(bench.tank, "restart_clean", restart)
    _passed(await bench.scenario("Z5"))


async def test_z6_a_crash(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    async def restart(r: Any) -> None:
        await bench.restart(crash=True)

    monkeypatch.setattr(bench.tank, "restart_killed", restart)
    _passed(await bench.scenario("Z6"))


async def test_z7_then_z8_a_day_later(bench: Bench) -> None:
    """The counts' alarm, then a day later the week's warning; Z8 before that is not run, nor
    Z7 again within the day."""
    with pytest.raises(bench.run.NotRun, match="run Z7"):
        await bench.scenario("Z8")
    _passed(await bench.scenario("Z7"))
    with pytest.raises(bench.run.NotRun, match="last 24 h"):
        await bench.scenario("Z7")
    await bench.ha.wait(25 * 3600)
    _passed(await bench.scenario("Z8"))


# --- and finding what they are there to find ----------------------------------------------------


async def test_z1_fails_when_the_setpoint_is_not_put_back(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler.heat_now import HeatNow

    async def kept(self: HeatNow, *, recovered: bool) -> None:
        return None

    monkeypatch.setattr(HeatNow, "_async_return", kept)
    r = await bench.scenario("Z1")
    assert not r.ok
    assert any(n.startswith("FAIL the setpoint back") for n in r.notes), r.notes


async def test_z4_fails_on_a_fourth_try(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    from custom_components.vtherm_smart_boiler.core import heat_now as law

    monkeypatch.setattr(law, "RETURN_TRIES", 4)
    r = await bench.scenario("Z4")
    assert not r.ok
    assert any(n.startswith("FAIL the raise and three returns") for n in r.notes), r.notes


async def test_z6_finds_a_late_raise_apart_from_its_wait(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L29 (J4 on qas 65d4f8d): the raise written 30 s after the run was taken. The runner's
    90-s wait reads it — no failure of its own —, and the raise's delay fails alone, with the
    times of the action's dispatch, the raise's call and the answer."""
    from homeassistant.core import callback
    from homeassistant.helpers.event import async_call_later

    from custom_components.vtherm_smart_boiler.heat_now import HeatNow, Pending

    run = HeatNow._async_run

    async def late(self: HeatNow, pending: Pending) -> None:
        due = asyncio.Event()

        @callback
        def now(_at: datetime) -> None:
            due.set()

        async_call_later(self._hass, 30, now)
        await due.wait()
        await run(self, pending)

    monkeypatch.setattr(HeatNow, "_async_run", late)

    async def restart(r: Any) -> None:
        await bench.restart(crash=True)

    monkeypatch.setattr(bench.tank, "restart_killed", restart)
    r = await bench.scenario("Z6")
    failed = [n for n in r.notes if n.startswith("FAIL ")]
    assert len(failed) == 1, r.notes
    assert failed[0].startswith("FAIL the raise written in time (at most 10 s): 30.0 s after"), (
        failed
    )
    assert "the action dispatched +0.0 s, the raise called +30.0 s" in failed[0], failed
    assert any(n.startswith("ok   raised to 56.0 °C (30 s after the answer)") for n in r.notes)


async def test_the_raise_is_written_before_the_action_answers(
    bench: Bench, caplog: pytest.LogCaptureFixture
) -> None:
    """The bound L29's check holds the raise to rests on this: the run's first step is the
    write, started at once, so the simulator has logged the raise once the action has answered
    — the clock not moved, nothing else run —, at the time the plugin took the run; and the
    plugin's line for it is one the diagnosis keeps."""
    import logging
    import re

    caplog.set_level(logging.INFO, logger="custom_components.vtherm_smart_boiler")
    r = bench.runner()
    await bench.tank.tank_base(r)
    tank = bench.hass.data["boiler_sim"].sim.tank
    count = tank.write_count
    await bench.hass.services.async_call(
        DOMAIN, bench.tank.SERVICE, {"config_entry_id": bench.entry.entry_id}, blocking=True
    )
    pending = bench.entry.runtime_data.heat_now.pending
    assert tank.write_count == count + 1
    assert tank.writes[-1] == (pending.started_at, bench.tank.RAISED)
    raising = [rec.getMessage() for rec in caplog.records if "raising" in rec.getMessage()]
    assert len(raising) == 1
    assert re.search(bench.tank.HEAT_NOW_LOG, raising[0])
    assert await bench.ha.until(lambda: bench.tank.phase_is(r, "done"), 600, 5) is not None


def test_a_failed_heat_now_scenario_keeps_the_plugins_heat_now_lines(j4: Any) -> None:
    """L29: Z1, Z4, Z5 and Z6 keep the plugin's "Heat now:" lines in their diagnosis, besides
    its warnings and errors; the other scenarios keep these alone."""
    from datetime import UTC

    run, tank, _setup = j4
    assert {sid for sid, kept in run.DIAGNOSIS_LINES.items() if kept == tank.HEAT_NOW_LOG} == {
        "Z1",
        "Z4",
        "Z5",
        "Z6",
    }
    since = datetime(2026, 11, 30, 20, 2, 5, tzinfo=UTC)
    kept = run.diagnosis_log(since, "ha-test-6", run.DIAGNOSIS_LINES.get("Z6"))
    assert kept == (
        "docker logs --since 2026-11-30T20:02:05Z ha-test-6 2>&1 | grep -a vtherm_smart_boiler"
        " | grep -a -E 'WARNING|ERROR|Heat now:|heat-now run' | cut -c1-240 | tail -40"
    )
    plain = run.diagnosis_log(since, "ha-test-6", run.DIAGNOSIS_LINES.get("Z7"))
    assert plain.endswith("| grep -a -E 'WARNING|ERROR' | cut -c1-240 | tail -12")


async def test_z7_fails_where_a_gateways_true_0_is_unknown(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#301 undone — the counts' 0 from a gateway read as unknown — and Z7 fails: the signal is
    not sound at 0, and the first rise from 0 is not counted."""
    from dataclasses import replace

    from custom_components.vtherm_smart_boiler.core import signals as core_signals
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    specs = dict(core_signals.SIGNAL_SPECS)
    for signal in (Signal.FAILED_IGNITIONS, Signal.FLAME_LOSSES):
        specs[signal] = replace(specs[signal], gateway_zero_unknown=True)
    monkeypatch.setattr(core_signals, "SIGNAL_SPECS", specs)
    import custom_components.vtherm_smart_boiler.units as units

    monkeypatch.setattr(units, "SIGNAL_SPECS", specs)
    r = await bench.scenario("Z7")
    assert not r.ok
    assert any(n.startswith("FAIL a true 0 read as 0") for n in r.notes), r.notes


# --- without Home Assistant -----------------------------------------------------------------


class _Waits:
    """The runner's ``HA`` for ``held_run`` alone, on a clock only its waits move."""

    def __init__(self) -> None:
        self.elapsed = 0.0

    async def call(self, *_args: Any, **_data: Any) -> None:
        return None

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        began = self.elapsed
        while self.elapsed - began < within:
            if await predicate():
                return self.elapsed - began
            self.elapsed += poll
        return None

    async def wait(self, seconds: float) -> None:
        self.elapsed += seconds


async def _held_run(tank: Any, run: Any, phases: list[str], monkeypatch: Any) -> Any:
    """``held_run`` with the raise shown at once and the tile's phase read in turn from
    ``phases`` (the last one kept)."""

    async def view(_r: Any) -> dict[str, Any]:
        return {"phase": phases.pop(0) if len(phases) > 1 else phases[0]}

    async def nothing(*_args: Any, **_data: Any) -> None:
        return None

    async def no_writes(_r: Any) -> tuple[int, list[tuple[float, float]]]:
        return 0, []

    async def asked(_r: Any) -> Any:
        return tank.Asked(None, 0.0, 0.0, None)

    async def raised(_r: Any, _entity: str, _value: float) -> bool:
        return True

    for name, stand_in in (
        ("heat_now", view),
        ("offered", nothing),
        ("tank_writes", no_writes),
        ("ask_timed", asked),
        ("shows", raised),
        ("check_raise_in_time", nothing),
    ):
        monkeypatch.setattr(tank, name, stand_in)
    r = run.Run(_Waits(), {})
    await tank.held_run(r)
    return r


async def test_held_run_waits_for_the_phase_the_raise_comes_before(
    j4: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L42 (J4 on qas 69ece67, Z6): the simulator shows the raised setpoint before it stores
    it, and the plugin turns to "waiting" only once its write has returned
    (``heat_now._async_run``), so the raise can show while the phase is still "raising". With
    the charge held, "waiting" lasts: ``held_run`` waits for it, a few seconds at most, then
    reads the tile once — the phase judged is the phase printed."""
    run, tank, _setup = j4
    r = await _held_run(tank, run, ["raising", "raising", "waiting"], monkeypatch)
    (judged,) = [n for n in r.notes if "waiting for the charge" in n]
    assert judged.startswith("ok   raised to 56.0 °C"), judged
    assert judged.endswith("waiting for the charge: waiting"), judged


async def test_held_run_fails_on_a_phase_that_never_waits(
    j4: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, tank, _setup = j4
    r = await _held_run(tank, run, ["raising"], monkeypatch)
    (judged,) = [n for n in r.notes if "waiting for the charge" in n]
    assert judged.startswith("FAIL raised to 56.0 °C"), judged
    assert judged.endswith("waiting for the charge: raising"), judged
    assert r.ha.elapsed <= tank.RAISE_WITHIN_S + 5  # bounded, then the run's own 5 s


def test_the_scenarios_run_on_the_tanks_instance(j4: Any) -> None:
    run, tank, setup = j4
    for sid in ("Z1", "Z2", "Z3", "Z4", "Z5", "Z6", "Z7", "Z8"):
        assert run.SCENARIOS[sid] is getattr(tank, sid)
        assert run.scenario_roles(sid) == {setup.TANK_ROLE}
        assert (
            run.topology_drift(
                {"write_path": "opentherm_gw", "topology": "gateway_standalone"}, sid
            )
            == []
        )


def test_the_runners_numbers_are_the_plugins_and_the_simulators(j4: Any) -> None:
    """The runner reads none of the plugin's code: its copies of the plugin's numbers, and the
    tank's base, are held to them here."""
    from custom_components.boiler_sim.simulation import GATEWAY_PRESSURE_POLL_S, GATEWAY_RESET_S

    from custom_components.vtherm_smart_boiler.core import alarms
    from custom_components.vtherm_smart_boiler.core import heat_now as law
    from custom_components.vtherm_smart_boiler.heat_now import SERVICE
    from custom_components.vtherm_smart_boiler.transport.writers import WRITE_TIMEOUT_S

    _run, tank, _setup = j4
    assert tank.SERVICE == SERVICE
    # L29: the raise's bound is the plugin's write timeout; the runner reads the raise while the
    # held run still waits for its charge.
    assert tank.RAISE_WITHIN_S == WRITE_TIMEOUT_S
    assert tank.RAISE_WITHIN_S < tank.RAISE_WAIT_S < law.WAIT_FOR_CHARGE_S
    assert tank.RUNS_PER_DAY == law.RUNS_PER_DAY
    assert tank.DAY == law.WINDOW_S
    assert tank.COOLDOWN_S == law.COOLDOWN_S
    assert tank.WAIT_FOR_CHARGE_S == law.WAIT_FOR_CHARGE_S
    assert tank.PAUSE_S == law.PAUSE_S
    assert tank.RETURN_TRIES == law.RETURN_TRIES
    assert tank.RETURN_DELAY_S == law.RETURN_DELAY_S
    assert tank.CONFIRM_WAIT_S == law.CONFIRM_WAIT_S
    assert tank.RAISED == law.raise_target(tank.SETPOINT, tank.DIFFERENCE)
    assert tank.COUNTER_LIMIT == alarms.COUNTER_RISES_PER_DAY
    assert tank.WEEK_DAYS == alarms.COUNTER_WEEK_DAYS
    assert tank.GATEWAY_BACK_S > GATEWAY_RESET_S + GATEWAY_PRESSURE_POLL_S
    configs = {
        path.stem: yaml.safe_load(path.read_text())["boiler_sim"]
        for path in (DEVENV / "config").glob("*.yaml")
    }
    assert [name for name, conf in configs.items() if "tank" in conf] == ["standalone"]
    base = configs["standalone"]["tank"]
    assert (base["setpoint"], base["difference"]) == (tank.SETPOINT, tank.DIFFERENCE)
    assert base["setpoint"] - base["difference"] < tank.RESTING < base["setpoint"]


@pytest.mark.parametrize(
    ("states", "found"),
    [
        pytest.param([(1, "0"), (2, "2"), (3, "3")], [(2, 2.0), (3, 1.0)], id="rises"),
        pytest.param([(1, "3"), (2, "0"), (3, "1")], [(3, 1.0)], id="a_reset_then_a_rise"),
        pytest.param(
            [(1, "3"), (2, "unavailable"), (3, "0"), (4, "3")], [], id="a_gateways_0_then_back"
        ),
        pytest.param([(1, "3"), (2, "0"), (3, "5")], [(3, 2.0)], id="back_and_above"),
        pytest.param([], [], id="none"),
    ],
)
def test_the_preconditions_count_rises_as_the_plugin(
    j4: Any, states: list[tuple[float, str]], found: list[tuple[float, float]]
) -> None:
    """Z7 and Z8 read the counts' recorded history for their preconditions: a rise counted as
    the plugin counts it (``core.alarms._rises``), so a reset or a gateway's 0 is none."""
    from custom_components.vtherm_smart_boiler.core.alarms import _rises
    from custom_components.vtherm_smart_boiler.core.history import Series

    _run, tank, _setup = j4
    assert tank.rises(states) == found

    def known(state: str) -> float | None:
        try:
            return float(state)
        except ValueError:
            return None

    if states:
        series = Series([(float(at), known(state)) for at, state in states])
        assert _rises(series, 0.0, 10.0) == found
