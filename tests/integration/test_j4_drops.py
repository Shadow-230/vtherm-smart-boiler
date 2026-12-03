"""J4's D4, C6 and D5 (``devenv/j4/run.py``) in sequence, as instance 1 ran them in the full J4 on
``qas`` 9924a54 (O2, ``plan-0.2-i17.md`` I17.4): each between the runner's own resets, as written,
on the runner's ``HA`` in-process (``j4_inprocess.py``) with the simulator's gateway — nothing
connects anywhere.

D4's other controller spends the day's one rewrite, which the plugin keeps across sessions and
restarts for its day (decision 6; ``core/guards.py``, ``for_new_session``). D5 drops the override
three times: the first is a lost command, resent; the second within the hour is another
controller's, rewritten once; the third steps aside. After D4 the day's rewrite is spent, so D5's
second drop steps aside at once — the plugin's rule, and what instance 1 showed. C6 adds nothing
to it. So D5 starts from a fresh control memory (``forget_control_memory``) and passes after D4
and C6 as on its own."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import asyncio
import sys
import time
from itertools import pairwise
from typing import Any

import pytest
from aiohttp.web import WebSocketResponse
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .harness import VT_HELPER
from .j4_inprocess import InProcessHA, runner, set_up_api  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

LOWEST = 20.0  # instance 1's lowest water: the hand-back's first value (the runner's ``SAFE``)


class _RigAsyncio:
    """``asyncio`` as the runner's ``run`` uses it, its sleeps on the rig's clock: on a test
    instance the time passes while the runner waits for an entry to reload."""

    def __init__(self, rig: Rig) -> None:
        self._rig = rig

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)

    async def sleep(self, seconds: float) -> None:
        await self._rig.advance(seconds)


class _OverTheNetwork(InProcessHA):
    """The runner's ``HA`` whose every action takes a second, as over the network: on the
    frozen clock a moment the runner takes just after an action would be the action's own, and
    what it set off would look later than it (D4's ``t`` after its other controller stops)."""

    async def call(self, domain: str, service: str, **data: Any) -> dict | None:
        result = await super().call(domain, service, **data)
        await self.rig.advance(1.0, step=1.0)
        return result


Runs = dict[str, tuple[float, Any, dict[str, Any]]]


async def _in_sequence(
    sids: tuple[str, ...],
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> tuple[InProcessHA, Runs]:
    """The scenarios one after another on one instance, each between the runner's resets, as its
    main loop runs them — with when each began, and the day's rewrites the diagnostics show after
    it; instance 1's base with VT's central boiler on the harness's helper. The clock moves on in
    steps no client reads between, so the WebSocket
    server's heartbeat would close the runner's connection for a pong never read (a real runner
    reads all the while): none here, as in ``test_j4_tank.py``."""
    opened = WebSocketResponse.__init__

    def without_heartbeat(self: WebSocketResponse, *args: Any, **kwargs: Any) -> None:
        opened(self, *args, **{**kwargs, "heartbeat": None})

    monkeypatch.setattr(WebSocketResponse, "__init__", without_heartbeat)
    await set_up_api(rig.hass)
    assert await async_setup_component(rig.hass, "j4_faults", {})
    await start(rig, entry_options={"level": "advanced"})  # as the setup script makes it
    ha = await _OverTheNetwork(rig, *admin).open(*clients)
    runner("run")
    run = sys.modules["run"]
    monkeypatch.setitem(run.BASE_GATEWAY, "vt_boiler_helper", VT_HELPER)
    monkeypatch.setattr(run, "asyncio", _RigAsyncio(rig))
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


def _rewritten_during(done: Runs, sid: str, until: float) -> bool:
    """The setpoint's one rewrite, as the diagnostics show it after ``sid``, made during it."""
    rewrite = done[sid][2]["setpoint"]
    if rewrite is None:
        return False
    used = dt_util.parse_datetime(rewrite["used_at"])
    assert used is not None
    return done[sid][0] <= used.timestamp() < until


def _passed(done: Runs, sid: str) -> None:
    r = done[sid][1]
    assert r.ok, (sid, r.notes)


async def test_d5_after_d4_and_c6_counts_its_own_drops(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """O2 fixed in the pack: D4 steps aside from its other controller and comes back after a
    quiet hour, C6 holds the outdoor reading and stands in for it, and D5 passes — resent, then
    rewritten, and only the third drop within the hour steps aside. After the first drop the two
    overrides' repeats fall 10 s apart (the heating sent with the recovered setpoint, outside
    its own guard's clock): each still goes every 30 s, so neither lapses."""
    ha, done = await _in_sequence(
        ("D4", "C6", "D5"),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for sid in ("D4", "C6", "D5"):
        _passed(done, sid)
    # D5's session, from its first command to its step aside (the hand-back's lowest water).
    sent = ha.since(done["D5"][0])
    aside = next(t for t, k, v in sent if k == "setpoint" and v == LOWEST)
    for kind in ("setpoint", "ch"):
        times = [t for t, k, _v in sent if k == kind and t < aside]
        gaps = [b - a for a, b in pairwise(times)]
        assert gaps, kind
        assert max(gaps) <= 40.0, (kind, max(gaps))


async def test_d5_inherits_the_day_s_rewrite_d4_spent(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """What instance 1 showed, and why: D5 without its fresh control memory, after D4, steps
    aside at its second drop — the first resent, the second judged another controller's with
    the day's one rewrite already spent by D4, so stepped aside at once, latched, and not
    fought. The plugin keeps to its rule; only the scenario's start was wrong."""
    runner("run")

    async def kept(r: Any) -> None:
        return None

    monkeypatch.setattr(sys.modules["run"], "forget_control_memory", kept)
    _ha, done = await _in_sequence(
        ("D4", "D5"),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    _passed(done, "D4")
    notes = done["D5"][1].notes
    failed = [n for n in notes if n.startswith("FAIL")]
    assert [n.split(":")[0] for n in failed] == [
        "FAIL resent within 12 s",  # the second drop: the hand-back, not a rewrite
        "FAIL state handed_back",
        "FAIL no outside change yet",
    ], notes
    assert "ok   stepped aside: handed_back ['outside_change']" in notes
    assert "ok   no fight" in notes


async def test_d3_and_d6_after_d4_each_make_their_own_rewrite(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """D3 and D6 start from a fresh control memory too: after D4 has spent the day's rewrite,
    each still writes again once before it steps aside — the diagnostics show the rewrite made
    during it — and passes."""
    _ha, done = await _in_sequence(
        ("D4", "D3", "D6"),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for sid in ("D4", "D3", "D6"):
        _passed(done, sid)
    assert _rewritten_during(done, "D4", done["D3"][0])
    assert _rewritten_during(done, "D3", done["D6"][0])
    assert _rewritten_during(done, "D6", time.time())
    assert done["D6"][2]["setpoint"]["spent"] is True
