"""J4's hot-water request and ignition-count scenarios (``devenv/j4/tank.py``, Z1 to Z8) held
against the real plugin, VT and the simulator in-process: the stand-alone role set up by the setup
script through the real flows (``setup_instance.py``, with the simulator's tank), the bench's
automation that answers the request as ``standalone.yaml`` has it, and the runner's ``HA`` replaced
by one on this Home Assistant — its WebSocket API for the plugin's commands and the actions, its
clock moved on for the runner's waits. Home Assistant's restarts are made here as they reach the
plugin and the simulator: the entry stopped — with the stop's end of a request, or, for a crash,
without it — the simulator started again from what it stored, and the entry started again. So a
change to the plugin or the simulator that the scenarios would fail on fails here first, with no
test Home Assistant; and each scenario finds what it is there to find.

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
            {
                "issue_id": issue.issue_id,
                "domain": issue.domain,
                "translation_placeholders": dict(issue.translation_placeholders or {}),
            }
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
        stopped — a request on ended by the stop and stored so, unless it crashed —, the
        simulator started again from what it stored, the entry started again."""
        from custom_components.boiler_sim import sim_config
        from custom_components.boiler_sim.simulation import Simulation

        from custom_components.vtherm_smart_boiler.hot_water_request import HotWaterRequest

        entry_id = self.entry.entry_id
        original = HotWaterRequest.async_stop
        if crash:

            async def cut_off(self: HotWaterRequest) -> None:
                self._stopped = True  # nothing ended, journaled or stored: the process is gone
                self._unfollow()

            HotWaterRequest.async_stop = cut_off  # type: ignore[method-assign]
        try:
            assert await self.hass.config_entries.async_unload(entry_id)
        finally:
            HotWaterRequest.async_stop = original  # type: ignore[method-assign]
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
    with the fault injector the request's scenarios start from and the bench's automation that
    answers the request."""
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
    assert await async_setup_component(hass, "input_text", {"input_text": config["input_text"]})
    assert await async_setup_component(hass, "boiler_sim", {"boiler_sim": config["boiler_sim"]})
    assert await async_setup_component(hass, "j4_faults", {})
    for domain in ("versatile_thermostat", DOMAIN):
        assert await async_setup_component(hass, domain, {})
    assert await async_setup_component(hass, "automation", {"automation": config["automation"]})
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
    signal and both counts mapped as the scenarios read them; the hot-water request there, off,
    a press taken."""
    _run, tank, setup = j4
    options = bench.entry.options
    assert options["boiler"]["type"] == "single_tank"
    for key, entity in setup.TANK_SIGNALS.items():
        assert options["signals"][key] == entity, key
    assert "dhw_heat_now" not in options["signals"]
    assert setup.TANK_SIGNALS["dhw_setpoint_control"] == tank.NUMBER
    assert setup.TANK_SIGNALS["dhw_setpoint"] == tank.CONFIRMED
    assert setup.TANK_SIGNALS["failed_ignitions"] == tank.FAILED
    assert setup.TANK_SIGNALS["flame_losses"] == tank.LOSSES
    view = await tank.request(bench.runner())
    assert view["available"] is True
    assert view["on"] is False
    assert view["refusal"] is None


def _writes(bench: Bench) -> list[float]:
    """The values written to the tank's setpoint entity, by anyone, in order — an automation's
    call names its target as a list, the plugin's and the runner's as the entity alone."""

    def targets(entity: Any) -> list[str]:
        return [entity] if isinstance(entity, str) else list(entity or [])

    return [
        c[3]["value"]
        for c in bench.ha.calls
        if c[1:3] == ("number", "set_value") and bench.tank.NUMBER in targets(c[3].get("entity_id"))
    ]


async def test_z1_a_request_answered(bench: Bench) -> None:
    r = await bench.scenario("Z1")
    _passed(r)
    assert _writes(bench) == [56.0, 50.0]  # the bench's automation's, and only them


async def test_z2_no_answer_off_at_the_limit(bench: Bench) -> None:
    r = await bench.scenario("Z2")
    _passed(r)
    assert _writes(bench) == []  # the plugin writes nothing to the boiler


async def test_z3_a_clean_restart(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    async def restart(r: Any) -> None:
        await bench.restart(crash=False)

    monkeypatch.setattr(bench.tank, "restart_clean", restart)
    _passed(await bench.scenario("Z3"))


async def test_z4_a_crash(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    async def restart(r: Any) -> None:
        await bench.restart(crash=True)

    monkeypatch.setattr(bench.tank, "restart_killed", restart)
    _passed(await bench.scenario("Z4"))


async def test_z5_an_upgrade_puts_the_setpoint_back(bench: Bench) -> None:
    r = await bench.scenario("Z5")
    _passed(r)
    assert _writes(bench) == [56.0, 50.0]  # the old run's raise, the start's write back
    assert "dhw_heat_now" not in bench.entry.options["signals"]  # the instance's own, back


async def test_z6_an_upgrade_names_the_value(bench: Bench) -> None:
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


async def test_z1_fails_when_the_charge_does_not_end_the_request(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plugin no longer turns the request off at the charge: Z1 fails there."""
    from custom_components.vtherm_smart_boiler.core import hot_water_request as law

    monkeypatch.setattr(law, "charge_seen", lambda state, now: state)
    r = await bench.scenario("Z1")
    assert not r.ok
    assert any(n.startswith("FAIL the plugin turned the request off") for n in r.notes), r.notes


async def test_z2_fails_on_another_limit(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    """A limit other than 5 minutes: Z2 fails on when the request went off."""
    from custom_components.vtherm_smart_boiler.core import hot_water_request as law

    monkeypatch.setattr(law, "LIMIT_S", 240.0)
    r = await bench.scenario("Z2")
    assert not r.ok
    assert any(n.startswith("FAIL off at the limit") for n in r.notes), r.notes


async def test_z4_fails_where_a_crash_leaves_the_request_on(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A start that takes a request left on as it was: Z4 fails, the request not cut short."""
    from custom_components.vtherm_smart_boiler.core import hot_water_request as law

    monkeypatch.setattr(law, "restored", lambda state, now: state)

    async def restart(r: Any) -> None:
        await bench.restart(crash=True)

    monkeypatch.setattr(bench.tank, "restart_killed", restart)
    r = await bench.scenario("Z4")
    assert not r.ok
    assert any(n.startswith("FAIL the request off, cut_by_stop") for n in r.notes), r.notes


async def test_z6_fails_on_a_second_write(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    """A start that writes the old run's value again while the boiler does not confirm it: Z6
    fails on the second write."""
    from custom_components.vtherm_smart_boiler.core import heat_now_return as law
    from custom_components.vtherm_smart_boiler.core.heat_now_return import Step

    step = law.step

    def again(control: float | None, confirmed: float | None, owed: Any) -> Step:
        found = step(control, confirmed, owed)
        return Step.WRITE if found is Step.NAME else found

    monkeypatch.setattr(law, "step", again)
    r = await bench.scenario("Z6")
    assert not r.ok
    assert any(n.startswith("FAIL one write back and no more") for n in r.notes), r.notes


def test_a_failed_request_scenario_keeps_the_plugins_request_lines(j4: Any) -> None:
    """L29: Z1 to Z6 keep the plugin's own lines for the request and the old run's return in
    their diagnosis, besides its warnings and errors; the other scenarios keep these alone. The
    expression finds the lines the plugin writes."""
    import re
    from datetime import UTC

    run, tank, _setup = j4
    assert {sid for sid, kept in run.DIAGNOSIS_LINES.items() if kept == tank.REQUEST_LOG} == {
        "Z1",
        "Z2",
        "Z3",
        "Z4",
        "Z5",
        "Z6",
    }
    since = datetime(2026, 12, 8, 20, 2, 5, tzinfo=UTC)
    kept = run.diagnosis_log(since, "ha-test-6", run.DIAGNOSIS_LINES.get("Z1"))
    assert kept == (
        "docker logs --since 2026-12-08T20:02:05Z ha-test-6 2>&1 | grep -a vtherm_smart_boiler"
        f" | grep -a -E 'WARNING|ERROR|{tank.REQUEST_LOG}' | cut -c1-240 | tail -40"
    )
    plain = run.diagnosis_log(since, "ha-test-6", run.DIAGNOSIS_LINES.get("Z7"))
    assert plain.endswith("| grep -a -E 'WARNING|ERROR' | cut -c1-240 | tail -12")
    for line in (
        "Hot water: heat-now request on, until 1765224125.0 at the latest",
        "Hot water: heat-now request off (charge_started)",
        "The built-in heat now is gone: putting number.x back to 50.0 where it is still raised",
        "Putting number.x back to 50.0, once",
        "number.x is back at 50.0",
    ):
        assert re.search(tank.REQUEST_LOG, line), line
    assert "'" not in tank.REQUEST_LOG  # inside the shell's single quotes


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
    tank's base, are held to them here; the bench's automation raises and puts back the values
    the runner expects, through the tank's entity, while the runner's switch is on."""
    from custom_components.boiler_sim.simulation import GATEWAY_PRESSURE_POLL_S, GATEWAY_RESET_S

    from custom_components.vtherm_smart_boiler import heat_now_return
    from custom_components.vtherm_smart_boiler.core import alarms
    from custom_components.vtherm_smart_boiler.core import heat_now_return as owed
    from custom_components.vtherm_smart_boiler.core import hot_water_request as law
    from custom_components.vtherm_smart_boiler.hot_water_request import SERVICE

    _run, tank, _setup = j4
    assert tank.SERVICE == SERVICE
    assert tank.LIMIT_S == law.LIMIT_S
    assert tank.SEEN_S < tank.LIMIT_S  # a charge seen well before the limit
    assert tank.CONFIRM_WAIT_S == owed.CONFIRM_WAIT_S
    assert tank.OWED_ISSUE == f"{heat_now_return.ISSUE}_"
    assert tank.OLD_MINOR == 32
    assert tank.COUNTER_LIMIT == alarms.COUNTER_RISES_PER_DAY
    assert tank.WEEK_DAYS == alarms.COUNTER_WEEK_DAYS
    assert tank.GATEWAY_BACK_S > GATEWAY_RESET_S + GATEWAY_PRESSURE_POLL_S
    documents = {
        path.stem: yaml.safe_load(path.read_text()) for path in (DEVENV / "config").glob("*.yaml")
    }
    configs = {name: document["boiler_sim"] for name, document in documents.items()}
    assert [name for name, conf in configs.items() if "tank" in conf] == ["standalone"]
    base = configs["standalone"]["tank"]
    assert (base["setpoint"], base["difference"]) == (tank.SETPOINT, tank.DIFFERENCE)
    assert base["setpoint"] - base["difference"] < tank.RESTING < base["setpoint"]
    # The raise starts a charge at once from the tank's rest.
    assert tank.RAISED - tank.DIFFERENCE > tank.RESTING
    standalone = documents["standalone"]
    (answer,) = [a for a in standalone["automation"] if a["id"] == "j4_hot_water_request"]
    assert answer["conditions"] == [{"condition": "state", "entity_id": tank.ANSWER, "state": "on"}]
    assert [t["id"] for t in answer["triggers"]] == ["raise", "restore"]
    assert all(tank.REQUEST_ENTITY in t["value_template"] for t in answer["triggers"])
    (action,) = answer["actions"]
    assert action["target"] == {"entity_id": tank.NUMBER}
    assert action["data"]["value"] == (
        f"{{{{ {tank.RAISED:g} if trigger.id == 'raise' else {tank.SETPOINT:g} }}}}"
    )
    assert tank.ANSWER.removeprefix("input_boolean.") in standalone["input_boolean"]
    assert tank.REQUEST_ENTITY.removeprefix("input_text.") in standalone["input_text"]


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
