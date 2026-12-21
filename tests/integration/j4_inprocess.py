"""J4's runner on an in-process Home Assistant: the runner's ``HA`` (``devenv/j4/lib.py``) with
the same methods, answered by the test's Home Assistant — its REST API through the test client,
its WebSocket API through the test's connection, its services and states directly, the clock moved
by the acceptance ``rig``. So a scenario of the runner runs here as written, on the simulator the
test instances run, and nothing connects anywhere.

Two things are stand-ins: an access token is made for each request — the rig moves the clock past
a token's half hour — and Home Assistant's list of panels (``get_panels``), which the tests'
Home Assistant has no frontend for, answers from the panels the plugin registered through
``panel_custom.async_register_panel``, which ``Panels`` records."""

from __future__ import annotations

import asyncio
import importlib
import sys
import time
import types
from collections.abc import Awaitable, Callable, Iterator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

J4 = Path(__file__).resolve().parents[2] / "devenv" / "j4"
CLIENT_ID = "https://example.com/app"
# The runner's opentherm_gw calls by kind, as ``lib.KINDS`` reads them.
KINDS = {
    "set_control_setpoint": ("setpoint", "temperature"),
    "set_central_heating_ovrd": ("ch", "ch_override"),
    "set_hot_water_ovrd": ("hot_water", "dhw_override"),
    "set_max_modulation": ("max_modulation", "level"),
}


def stand_in_lib() -> types.ModuleType:
    """The runner's ``lib`` reads the test instances' access data when imported: a stand-in
    with its names, connecting nowhere."""
    lib = types.ModuleType("lib")
    lib.__dict__.update(
        CONTAINER="ha-test",
        DEPLOYED_COMMIT="0123456789abcdef0123456789abcdef01234567",
        DIR="",
        HA=object,
        ROLE_ENTITY="input_text.j4_role",
        ROOT=J4.parents[1],
        SIGNALS=(),
        ssh=None,
    )
    return lib


def forget_runner_modules(before: set[str]) -> None:
    """The runner's modules (those loaded from ``devenv/j4``) imported since ``before`` gone from
    sys.modules. The plugin's modules imported on the way stay: taken out, a later test would
    patch a copy Home Assistant no longer runs (P3's negative test after its positive one,
    2026-12-05) — and worse, a package keeps the attribute of the submodule it first imported,
    so ``from .core import heat_now_return`` would give the old copy beside ``from
    .core.heat_now_return import Step`` giving the new one: ``is Step.NAME`` false for the very
    same value, and the old heat-now return wrote twice (Z6 after any other test of
    ``test_j4_tank.py``, 2026-12-21)."""
    for name in set(sys.modules) - before:
        if Path(getattr(sys.modules[name], "__file__", None) or "/").is_relative_to(J4):
            del sys.modules[name]


@pytest.fixture
def runner(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """A loader of the runner's modules from ``devenv/j4``, with the stand-in ``lib``; sys.path
    as it was afterwards, and the runner's modules gone from sys.modules (``forget_runner_modules``,
    which says why the plugin's stay)."""
    monkeypatch.syspath_prepend(str(J4))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", stand_in_lib())
    yield importlib.import_module
    forget_runner_modules(before)


class Panels:
    """Home Assistant's panels as the plugin registers them: ``panel_custom``'s registration
    and the frontend's removal recorded, the list answered as ``get_panels`` gives it."""

    def __init__(self) -> None:
        self.panels: dict[str, dict[str, Any]] = {}

    async def register(self, hass: HomeAssistant, **kwargs: Any) -> None:
        path = kwargs["frontend_url_path"]
        self.panels[path] = {
            "component_name": "custom",
            "url_path": path,
            "title": kwargs.get("sidebar_title"),
            "icon": kwargs.get("sidebar_icon"),
            "require_admin": kwargs.get("require_admin", False),
            "config": kwargs.get("config"),
        }

    def remove(self, hass: HomeAssistant, path: str, **_kwargs: Any) -> None:
        self.panels.pop(path, None)

    def install(self, hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
        """Home Assistant's frontend as running, for the plugin: its panel functions recorded,
        its static paths and extra scripts taken. Before the plugin is set up."""
        from homeassistant.components import frontend, panel_custom

        hass.config.components.add("frontend")
        monkeypatch.setattr(hass.http, "async_register_static_paths", AsyncMock())
        monkeypatch.setattr(panel_custom, "async_register_panel", self.register)
        monkeypatch.setattr(frontend, "async_remove_panel", self.remove)
        monkeypatch.setattr(frontend, "add_extra_js_url", lambda *_a, **_k: None)
        monkeypatch.setattr(frontend, "remove_extra_js_url", lambda *_a, **_k: None)


async def set_up_api(hass: HomeAssistant) -> None:
    """The APIs the runner uses, before the test client starts the web server, whose routes
    then freeze (Home Assistant 2026.10 refuses a view registered after)."""
    for component in ("api", "websocket_api", "config", "repairs", "diagnostics"):
        assert await async_setup_component(hass, component, {})


class InProcessHA:
    """The runner's ``HA``, answered in-process (the module's docstring)."""

    def __init__(
        self,
        rig: Any,
        user: Any,
        credential: Any,
        panels: Panels | None = None,
    ) -> None:
        self.rig = rig
        self.hass: HomeAssistant = rig.hass
        self.user, self.credential = user, credential
        self.panels = panels
        self.gw: list[tuple[float, str, object]] = []
        self.calls: list[tuple[float, str, str, dict]] = []
        self._next_id = 0
        self._client: Any = None
        self._socket: Any = None
        self.hass.bus.async_listen(EVENT_CALL_SERVICE, self._on_call)

    async def open(self, hass_client_no_auth: Any, hass_ws_client: Any) -> InProcessHA:
        self._client = await hass_client_no_auth()
        self._socket = await hass_ws_client(self.hass, access_token=await self._token())
        return self

    async def _token(self) -> str:
        refresh = await self.hass.auth.async_create_refresh_token(
            self.user, CLIENT_ID, credential=self.credential
        )
        return self.hass.auth.async_create_access_token(refresh)

    @callback
    def _on_call(self, event: Event) -> None:
        """Each call logged as Home Assistant fires it, in the event loop: in the order the
        plugin made them. A plain function would run in Home Assistant's executor, each call
        logged later from one of its threads, in any order — on a busy CI runner D4's hand-back
        was logged once as ``CH=1``, ``CS=0``, ``CS=<lowest>``."""
        data = event.data
        # The rig's clock, as the runner's ``time.time()`` reads it: in the executor's threads
        # ``time.time()`` read the real time, not the frozen one, so every call looked later
        # than any moment the runner took (found with D4, C6 and D5 in sequence, I17.4).
        now = dt_util.utcnow().timestamp()
        service_data = dict(data.get("service_data") or {})
        self.calls.append((now, data.get("domain"), data.get("service"), service_data))
        if data.get("domain") == "opentherm_gw" and data.get("service") in KINDS:
            kind, key = KINDS[data["service"]]
            self.gw.append((now, kind, service_data.get(key)))

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        if payload.get("type") == "get_panels" and self.panels is not None:
            return dict(self.panels.panels)
        self._next_id += 1
        await self._socket.send_json({**payload, "id": self._next_id})
        while True:
            reply = await self._socket.receive_json()
            if reply.get("id") == self._next_id and reply.get("type") == "result":
                break
        if not reply.get("success", True):
            raise RuntimeError(f"{payload['type']}: {reply.get('error')}")
        return reply.get("result")

    async def rest(self, method: str, path: str, body: dict | None = None) -> tuple[int, Any]:
        headers = {"Authorization": f"Bearer {await self._token()}"}
        response = await self._client.request(method, path, json=body, headers=headers)
        try:
            return response.status, await response.json()
        except ValueError:
            return response.status, await response.text()

    async def call(self, domain: str, service: str, **data: Any) -> dict | None:
        try:
            await self.hass.services.async_call(
                domain, service, data, blocking=True, context=self.rig.spy.own
            )
        except HomeAssistantError as err:
            return {"error": str(err)}
        await self.hass.async_block_till_done()
        return None

    async def states(self) -> dict[str, dict]:
        return {s.entity_id: s.as_dict() for s in self.hass.states.async_all()}

    async def state(self, entity_id: str) -> dict | None:
        found = self.hass.states.get(entity_id)
        return None if found is None else dict(found.as_dict())

    async def entities(self) -> dict[str, str]:
        return {
            e.translation_key: e.entity_id
            for e in er.async_get(self.hass).entities.values()
            if e.platform == "vtherm_smart_boiler" and e.translation_key
        }

    async def issues(self) -> list[dict]:
        found = await self.ws_cmd({"type": "repairs/list_issues"})
        return [
            i
            for i in found["issues"]
            if i.get("domain") == "vtherm_smart_boiler" and not i.get("dismissed_version")
        ]

    async def entry(self, domain: str, title: str | None = None) -> dict:
        _status, entries = await self.rest("GET", "/api/config/config_entries/entry")
        return next(
            e for e in entries if e["domain"] == domain and (title is None or e["title"] == title)
        )

    async def wait(self, seconds: float) -> None:
        await self.rig.advance(seconds)

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        start = time.time()
        while time.time() - start < within:
            if await predicate():
                return time.time() - start
            await self.rig.advance(poll)
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        return [c for c in self.gw if c[0] >= t and (kind is None or c[1] == kind)]


# --- scenarios one after another, as the runner's main loop runs them -------------------------


class RigAsyncio:
    """``asyncio`` as the runner's modules use it, its sleeps on the rig's clock: on a test
    instance the time passes while the runner waits for an entry to reload."""

    def __init__(self, rig: Any) -> None:
        self._rig = rig

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)

    async def sleep(self, seconds: float) -> None:
        await self._rig.advance(seconds)


class OverTheNetwork(InProcessHA):
    """The runner's ``HA`` whose every action takes a second, as over the network: on the
    frozen clock a moment the runner takes just after an action would be the action's own, and
    what it set off would look later than it (D4's ``t`` after its other controller stops)."""

    async def call(self, domain: str, service: str, **data: Any) -> dict | None:
        result = await super().call(domain, service, **data)
        await self.rig.advance(1.0, step=1.0)
        return result


Runs = dict[str, tuple[float, Any, dict[str, Any]]]


async def in_sequence(
    sids: tuple[str, ...],
    rig: Any,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
    *,
    started: Callable[[Any], Awaitable[None]] | None = None,
    modules: tuple[str, ...] = ("run",),
    ha_class: type[InProcessHA] = OverTheNetwork,
) -> tuple[InProcessHA, Runs]:
    """The scenarios one after another on one instance, each between the runner's resets, as its
    main loop runs them — with when each began, and the control's rewrites the diagnostics show
    after it. ``started``: the rig started as the instance is set up (instance 1's base with
    VT's central boiler on the harness's helper by default); ``modules``: the runner's modules
    whose scenarios run, each with its sleeps on the rig's clock. The clock moves on in steps no
    client reads between, so the WebSocket server's heartbeat would close the runner's
    connection for a pong never read (a real runner reads all the while): none here, as in
    ``test_j4_tank.py``."""
    from aiohttp.web import WebSocketResponse

    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    from .harness import VT_HELPER
    from .test_acceptance import start

    opened = WebSocketResponse.__init__

    def without_heartbeat(self: WebSocketResponse, *args: Any, **kwargs: Any) -> None:
        opened(self, *args, **{**kwargs, "heartbeat": None})

    monkeypatch.setattr(WebSocketResponse, "__init__", without_heartbeat)
    await set_up_api(rig.hass)
    assert await async_setup_component(rig.hass, "j4_faults", {})
    if started is None:
        await start(rig, entry_options={"level": "advanced"})  # as the setup script makes it
    else:
        await started(rig)
    ha = await ha_class(rig, *admin).open(*clients)
    for name in modules:
        runner(name)
        monkeypatch.setattr(sys.modules[name], "asyncio", RigAsyncio(rig))
    run = sys.modules["run"]
    monkeypatch.setitem(run.BASE_GATEWAY, "vt_boiler_helper", VT_HELPER)
    done: Runs = {}
    for sid in sids:
        r = run.Run(ha, await ha.entities())
        await r.reset()
        began = time.time()
        await run.SCENARIOS[sid](r)
        await r.zones_enabled()
        await r.reset()
        assert rig.entry is not None
        shown = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
        done[sid] = (began, r, shown["control"]["rewrites"])
    return ha, done


def passed(done: Runs, sid: str) -> None:
    r = done[sid][1]
    assert r.ok, (sid, r.notes)


def failed(done: Runs, sid: str) -> list[str]:
    """What failed of a scenario, each check's words before its colon."""
    return [
        n.removeprefix("FAIL ").split(":")[0] for n in done[sid][1].notes if n.startswith("FAIL")
    ]
