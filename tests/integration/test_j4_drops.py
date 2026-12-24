"""J4's D4, C6 and D5 (``devenv/j4/run.py``) in sequence, as instance 1 ran them in the full J4 on
``qas`` 9924a54 (O2, ``plan-i17-after-j4.md`` I17.4): each between the runner's own resets, as
written, on the runner's ``HA`` in-process (``j4_inprocess.py``) with the simulator's gateway —
nothing connects anywhere.

D4's other controller spends the day's one rewrite, which the plugin keeps across sessions and
restarts for its day (decision 6; ``core/guards.py``, ``for_new_session``). D5 drops the override
three times: the first is a lost command, resent; the second within the hour is another
controller's, rewritten once; the third steps aside. After D4 the day's rewrite is spent, so D5's
second drop steps aside at once — the plugin's rule, and what instance 1 showed. C6 adds nothing
to it. So D5 starts from a fresh control memory (``forget_control_memory``) and passes after D4
and C6 as on its own.

I17.5: C5, the setpoint sent again as the gateway comes back from its reset (L35); D1 and D2 by
night, the wall thermostat set to call (L34)."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import Callable
from datetime import datetime
from itertools import pairwise
from types import SimpleNamespace
from typing import Any, cast

import pytest
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .j4_inprocess import InProcessHA, Runs, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import CH_ENABLED, START, Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

LOWEST = 20.0  # instance 1's lowest water: the hand-back's first value (the runner's ``SAFE``)


async def _in_sequence(
    sids: tuple[str, ...],
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> tuple[InProcessHA, Runs]:
    """The scenarios one after another on instance 1's base (``j4_inprocess.in_sequence``)."""
    return await in_sequence(sids, rig, runner, monkeypatch, clients, admin)


def _rewritten_during(done: Runs, sid: str, until: float) -> bool:
    """The setpoint's one rewrite, as the diagnostics show it after ``sid``, made during it."""
    rewrite = done[sid][2]["setpoint"]
    if rewrite is None:
        return False
    used = dt_util.parse_datetime(rewrite["used_at"])
    assert used is not None
    return done[sid][0] <= used.timestamp() < until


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
        passed(done, sid)
    # D5's session, from its first command to its step aside (the hand-back's lowest water).
    sent = ha.since(done["D5"][0])
    aside = next(t for t, k, v in sent if k == "setpoint" and v == LOWEST)
    for kind in ("setpoint", "ch"):
        times = [t for t, k, _v in sent if k == kind and t < aside]
        gaps = [b - a for a, b in pairwise(times)]
        assert gaps, kind
        assert max(gaps) <= 40.0, (kind, max(gaps))


async def test_the_runner_s_log_keeps_the_order_of_the_calls(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The gateway's commands logged as Home Assistant fires them: at once, in their order,
    whatever its executor does. A listener Home Assistant runs in its executor logs each one
    later, from several threads, in any order — D4's hand-back ``CS=<lowest>``, ``CH=1``,
    ``CS=0`` was logged once as ``CH=1``, ``CS=0``, ``CS=<lowest>`` on a busy CI runner, and its
    "last three" check failed with the plugin's own order right. Here the executor runs its jobs
    only afterwards, the last first, as a busy machine may."""
    ha = InProcessHA(cast(Any, SimpleNamespace(hass=hass)), None, None)
    held: list[tuple[asyncio.Future[Any], Callable[[], Any]]] = []

    def later(_executor: Any, func: Callable[..., Any], *args: Any) -> asyncio.Future[Any]:
        future = hass.loop.create_future()
        held.append((future, lambda: func(*args)))
        return future

    with monkeypatch.context() as patched:
        patched.setattr(hass.loop, "run_in_executor", later)
        for service, data in (
            ("set_control_setpoint", {"temperature": LOWEST}),
            ("set_central_heating_ovrd", {"ch_override": True}),
            ("set_control_setpoint", {"temperature": 0}),
        ):
            hass.bus.async_fire(
                EVENT_CALL_SERVICE,
                {"domain": "opentherm_gw", "service": service, "service_data": data},
            )
    for future, job in reversed(held):
        future.set_result(job())
    assert [(k, v) for _t, k, v in ha.gw] == [("setpoint", LOWEST), ("ch", True), ("setpoint", 0)]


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
    passed(done, "D4")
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
        passed(done, sid)
    assert _rewritten_during(done, "D4", done["D3"][0])
    assert _rewritten_during(done, "D3", done["D6"][0])
    assert _rewritten_during(done, "D6", time.time())
    assert done["D6"][2]["setpoint"]["spent"] is True


# --- L35 (I17.5): C5, the setpoint sent again as the gateway comes back -------------------------

READ_S = 0.5  # a state read's way back over the network


class _SlowReads(InProcessHA):
    """The runner's ``HA`` whose actions take a second and whose state reads come back half a
    second after Home Assistant read them, as over the network."""

    async def call(self, domain: str, service: str, **data: Any) -> dict | None:
        result = await super().call(domain, service, **data)
        await self.rig.advance(1.0, step=1.0)
        return result

    async def state(self, entity_id: str) -> dict | None:
        found = await super().state(entity_id)
        await self.rig.advance(READ_S, step=READ_S)
        return found


def _read_back_after_the_resend(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """The order the bench showed (09:07:02): the plugin's resend first, the runner's read that
    finds the gateway's read-back known after it. The plugin sends at its next 10-s step once
    the gateway is back, which here may fall in the same second or up to a step later: the
    runner sees the read-back known only once the plugin has sent to the gateway back."""
    from custom_components.boiler_sim.simulation import GATEWAY_RESET_S

    run = sys.modules["run"]
    known = run._read_back_known

    async def after_the_resend(r: Any) -> bool:
        resets = [t for t, kind, _v in rig.gateway() if kind == "reset"]
        back = resets[-1] + GATEWAY_RESET_S if resets else None
        resent = back is not None and any(t >= back for t, _k, _v in rig.gateway("setpoint"))
        return resent and bool(await known(r))

    monkeypatch.setattr(run, "_read_back_known", after_the_resend)


async def _c5(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> Any:
    """C5 on instance 1's base, its reads over the network; the run, with its notes."""
    _ha, done = await in_sequence(
        ("C5",), rig, runner, monkeypatch, clients, admin, ha_class=_SlowReads
    )
    return done["C5"][1]


async def test_c5_on_the_gateway_reset(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """C5 as written: the gateway reset, the setpoint sent again within a control step of its
    return, the override held again, no hand-back, no alarm."""
    r = await _c5(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes


async def test_c5_counts_a_resend_made_before_the_read_back_is_seen(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L35 (J4 on qas 9924a54): the plugin sent the lost setpoint again before the runner's read
    found the gateway's read-back known. C5 counts the sends from the last read that still found
    it unknown, so it finds that resend — before the read — and passes."""
    runner("run")
    _read_back_after_the_resend(rig, monkeypatch)
    r = await _c5(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes
    (shown,) = [n for n in r.notes if n.startswith("ok   the gateway back")]
    assert "; sent again -" in shown, shown


async def test_c5_counted_from_the_read_misses_that_resend(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """What the bench showed, and why: counted from the read that found the gateway back, as
    before, that resend is missed and the next is the keep-alive's, 30 s on — "sent again within
    12 s" fails, though the plugin sent it at once."""
    runner("run")
    _read_back_after_the_resend(rig, monkeypatch)
    run = sys.modules["run"]
    found = run._read_back_again

    async def from_the_read(r: Any, within: float) -> tuple[float, float | None]:
        _gone, back = await found(r, within)
        return (back if back is not None else time.time()), back

    monkeypatch.setattr(run, "_read_back_again", from_the_read)
    r = await _c5(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    (fail,) = [n for n in r.notes if n.startswith("FAIL")]
    assert fail.startswith("FAIL the gateway back"), r.notes
    assert "sent again 2" in fail or "sent again 3" in fail, r.notes  # the keep-alive's


# --- L34 (I17.5): D1 and D2 by night ------------------------------------------------------------

NIGHT = START.replace(hour=23)  # the wall thermostat's program at 17 °C: it does not call
SWITCH = START.replace(hour=21, minute=55)  # five minutes before its program's switch to 17 °C


async def _with_the_wall(
    at: datetime,
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
    sids: tuple[str, ...] = ("D1", "D2"),
) -> Runs:
    """D1 then D2 (or ``sids``) on instance 1's base with its OpenTherm wall thermostat (its
    program 21 °C by day, 17 °C by night) and the gateway's read-back of heating enabled,
    starting at ``at``."""
    rig.freezer.move_to(at)

    async def started(rig: Rig) -> None:
        await start(
            rig,
            sim={"wall_thermostat": "opentherm"},
            entry_options={"level": "advanced"},
            ch_confirmed_entity=CH_ENABLED,
            alarm_reactions={"write_ignored": "info"},
        )

    _ha, done = await in_sequence(sids, rig, runner, monkeypatch, clients, admin, started=started)
    return done


@pytest.mark.parametrize("at", [NIGHT, SWITCH], ids=["night", "across_the_switch"])
async def test_d1_and_d2_by_night_with_the_wall_thermostat_calling(
    at: datetime,
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L34 (J4 on qas 9924a54): every write dropped (D1) or ignored (D2), the boiler heats on
    the wall thermostat's own call. D1 and D2 set it to call, held through its program's
    switches: both pass by night and across the switch to the night's 17 °C, and the thermostat
    is back on its program after."""
    done = await _with_the_wall(
        at,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for sid in ("D1", "D2"):
        passed(done, sid)
    wall = rig.sim.wall
    assert wall is not None
    assert (wall.manual, wall.held) == (None, False)


QUIET_HOURS = {  # D4's quiet hour, about 10 minutes after its start, runs over the switch
    "over_the_evening_switch": START.replace(hour=21, minute=20),
    "over_the_morning_switch": START.replace(hour=5, minute=20),
}


@pytest.mark.parametrize("at", QUIET_HOURS.values(), ids=list(QUIET_HOURS))
async def test_d4_returns_whatever_the_wall_thermostats_program_does(
    at: datetime,
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """J4 of 2026-12-24: D4 sets the wall thermostat to call, held through its program's
    switches, so its request stays what it was before the session and control returns after the
    quiet hour; the thermostat is back on its program after."""
    done = await _with_the_wall(
        at,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        ("D4",),
    )
    passed(done, "D4")
    wall = rig.sim.wall
    assert wall is not None
    assert (wall.manual, wall.held) == (None, False)


async def test_d4_over_the_evening_switch_on_the_program_does_not_return(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """What the bench showed, and why: the wall thermostat called before the session and is let
    onto its program in the quiet hour. Its request falls to the idle water; with its own
    setpoint not picked that is no hand-back state the plugin knows, so control stays aside."""
    runner("run")
    run = sys.modules["run"]

    async def day_program(r: Any) -> None:
        await r.sim("set_wall_setpoint", temperature=run.WALL_CALLING)  # until the next switch

    monkeypatch.setattr(run, "wall_calling", day_program)
    done = await _with_the_wall(
        QUIET_HOURS["over_the_evening_switch"],
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        ("D4",),
    )
    failed = [n for n in done["D4"][1].notes if n.startswith("FAIL")]
    assert len(failed) == 1, failed
    assert failed[0].startswith("FAIL a new session: handed_back"), failed


async def test_d1_and_d2_by_night_on_the_program_hand_back(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """What the bench showed, and why: the wall thermostat left on its program, by night it does
    not call; "heating on" is never taken, and decision 4 of 0.2.3 hands back — as designed."""
    runner("run")
    run = sys.modules["run"]

    async def on_its_program(r: Any) -> None:
        return None

    monkeypatch.setattr(run, "wall_calling", on_its_program)
    done = await _with_the_wall(
        NIGHT,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for sid in ("D1", "D2"):
        failed = [n for n in done[sid][1].notes if n.startswith("FAIL")]
        assert any(n.startswith("FAIL not handed back") for n in failed), (sid, failed)


async def test_d7_by_night_with_the_wall_thermostat_calling(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L44 (J4 on qas 69ece67): D7 refuses ID 1, so the boiler heats only on the wall
    thermostat's own call — which its night program does not make: the plugin handed back by
    decision 4, as designed, and "not another controller" failed. D7 now holds the thermostat
    calling, as D1 and D2 do (L34), and puts its program back after."""
    done = await _with_the_wall(
        NIGHT,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        sids=("D7",),
    )
    passed(done, "D7")
    wall = rig.sim.wall
    assert wall is not None
    assert (wall.manual, wall.held) == (None, False)


# --- L43: the clean state after C3 (J4 on qas 69ece67) -------------------------------------------


def _bench_signals() -> tuple[str, ...]:
    """The signals the runner's reset puts back on the bench (``lib.SIGNALS``): the stand-in
    ``lib`` holds none, so a reset here would leave C3's lost link as it is."""
    import ast
    from pathlib import Path

    tree = ast.parse((Path(__file__).resolve().parents[2] / "devenv/j4/lib.py").read_text())
    (found,) = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "SIGNALS" for t in node.targets)
    ]
    signals = ast.literal_eval(found)
    assert "gateway_all" in signals
    return tuple(signals)


async def test_d1_after_c1_and_c3_starts_clean(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L43 (J4 on qas 69ece67): C3 ends with the gateway's whole link lost and its hand-back
    owed. The reset put the signals back and waited 20 s; D1 then met the owed release inside
    its run, and control took the boiler only after the link had been fresh for 10 min (I13.2:
    C1 and C3 within the hour), past D1's fixed look. The clean state now waits — read before
    control is switched off, which hides the link — until the boiler's data have been fresh for
    that long and no hand-back is owed: D1 passes after C1 and C3, by day as on the bench."""
    rig.freezer.move_to(START.replace(hour=10))

    async def started(rig: Rig) -> None:
        await start(
            rig,
            sim={"wall_thermostat": "opentherm"},
            entry_options={"level": "advanced"},
            ch_confirmed_entity=CH_ENABLED,
            alarm_reactions={"write_ignored": "info"},
        )

    run = runner("run")
    monkeypatch.setattr(run, "SIGNALS", _bench_signals())
    _ha, done = await in_sequence(
        ("C1", "C3", "D1"),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        started=started,
    )
    for sid in ("C1", "C3", "D1"):
        passed(done, sid)
    (waited,) = [n for n in done["C3"][1].notes if "the clean state waited" in n]
    assert "fresh" in waited, waited
