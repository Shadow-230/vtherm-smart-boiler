"""J4's scenarios for the built-in "heat now" (I14.21) and the boiler's ignition counts (I14.14,
#301), on the stand-alone gateway's instance: its simulator has a hot-water tank
(``devenv/config/standalone.yaml``) and its plugin entry maps it (``setup_instance.py``,
``TANK_SIGNALS``).

The tank rests at 47 °C under the boiler's setpoint of 50 °C and switch-on difference of 5 K,
which the simulator shows as EMS-ESP does ("hysteresis on", −5 K): a run raises the setpoint to
56 °C through ``number.boiler_sim_dhw_setpoint``, the boiler confirms it on the gateway's "Hot water
setpoint" (ID 56) and charges at once, and the run puts 50 °C back. The simulator keeps the
setpoint as a gateway keeps ``SW=`` — stored at each write, so it comes back through a restart
and a crash —, and counts and logs each write (``sensor.boiler_sim_persistent_writes``'s
``dhw_setpoint_writes`` and ``dhw_setpoint_log``): the scenarios count the plugin's writes there,
through a restart too.

Each heat-now scenario starts from the tank's base and the plugin's heat-now store holding no run
(``j4_faults.restart_with_stores``), so the day's limit and the cooldown of an earlier scenario
hold none back; Z3 starts from four runs already made. Z5 restarts Home Assistant cleanly, Z6
kills it (decision 15) — both while a run waits for a charge the simulator holds off. Z1, Z4, Z5
and Z6 time the raise (L29): the runner reads it for up to 90 s, and checks apart that it was
written within the plugin's write timeout of the ask, naming the delay. Z7 and Z8
read the unstable-ignition alarm's count from the plugin's diagnostics, and the counts' recorded
history for their preconditions: Z8, the week's warning, needs Z7's rises 1 to 7 days old — run
it a day after Z7.

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/tank.py ID... (N: a stand-alone instance)
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import shlex
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any
from zoneinfo import ZoneInfo

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import lib
from run import DIAGNOSIS_LINES, SCENARIOS, NotRun, Run, history, main

PLUGIN = "vtherm_smart_boiler"
SERVICE = "heat_hot_water_now"
NUMBER = "number.boiler_sim_dhw_setpoint"
CONFIRMED = "sensor.otgw_sim_boiler_dhw_setpoint"  # ID 56, as the gateway shows it
TEMPERATURE = "sensor.otgw_sim_boiler_dhw_temp"  # ID 26
ACTIVE = "binary_sensor.boiler_sim_dhw_active"
FAILED = "sensor.otgw_sim_boiler_unsuccessful_burner_starts"  # ID 113
LOSSES = "sensor.otgw_sim_boiler_flame_signal_too_low"  # ID 114
COUNTS = "sensor.boiler_sim_persistent_writes"
ISSUE = "heat_now_not_returned"
# The tank's base: the boiler's own setpoint and switch-on difference, and the tank below the
# setpoint but above its start point (45 °C), so no charge runs and a run may start.
SETPOINT = 50.0
DIFFERENCE = 5.0
RESTING = 47.0
RAISED = SETPOINT + DIFFERENCE + 1.0  # the owner's raise: + the difference + 1 K, on a 1 K grid
# The plugin's own numbers (``core.heat_now``; tests/integration/test_j4_tank.py holds them to
# it): 5 runs in 24 hours, 30 min after the last one ended, a charge awaited 3 min and 15 s more,
# a return tried 3 times 3 min apart, each confirmed within 2 min.
RUNS_PER_DAY = 5
DAY = 24 * 3600.0
COOLDOWN_S = 1800.0
WAIT_FOR_CHARGE_S = 180.0
PAUSE_S = 15.0
RETURN_TRIES = 3
RETURN_DELAY_S = 180.0
CONFIRM_WAIT_S = 120.0
# A start's return waits up to one delay where the setpoint entity was not there yet.
START_RETURN_S = RETURN_DELAY_S + CONFIRM_WAIT_S + 60.0
# L29 (J4 on qas 65d4f8d, Z6): the runner reads the raise on the entity for up to 90 s — its wait
# is no finding —, and the raise's write must come within 10 s of the ask, its delay a finding of
# its own. The 10 s are the plugin's write timeout (``transport/writers.py`` WRITE_TIMEOUT_S, which
# ``heat_now.async_write`` uses): the run's first step is the write, at once, and a write still
# unanswered after 10 s counts as failed — the run never reads "waiting" then. A raise written
# later is not the run's write going through in time. The plugin's "Heat now:" log lines are kept
# in a failed heat-now scenario's diagnosis, to the millisecond.
RAISE_WAIT_S = 90.0
RAISE_WITHIN_S = 10.0
HEAT_NOW_LOG = "Heat now:|heat-now run"
# The ignition counts: more than 2 rises on either in a day is the alarm; rises on 2 or more of
# the last 7 days, the warning (``core.alarms``, I14.14); the gateway shows them 0 from its reset
# for its own 10 s and its poll's 60 s.
COUNTER_LIMIT = 2
WEEK_DAYS = 7
GATEWAY_BACK_S = 10.0 + 60.0 + 30.0
JUDGED_S = 120.0  # the plugin's alarms judged again


# --- what the scenarios read ------------------------------------------------------------------


async def heat_now(r: Run) -> dict[str, Any]:
    """The Boiler page's "heat now" tile (``vtherm_smart_boiler/heat_now``)."""
    return dict(await r.ha.ws_cmd({"type": f"{PLUGIN}/heat_now"}) or {})


async def start_on_page(r: Run) -> dict[str, Any]:
    """A run asked as the Boiler page asks it, an administrator's: why not, with the tile."""
    return dict(await r.ha.ws_cmd({"type": f"{PLUGIN}/heat_now/start"}) or {})


async def act(r: Run, domain: str, service: str, **data: Any) -> str | None:
    """An action called: ``None`` once it went through — Home Assistant answers with its
    context —, else its error, with the translation key and placeholders it named."""
    answer = await r.ha.call(domain, service, **data)
    error = (answer or {}).get("error")
    return None if error is None else str(error)


async def ask(r: Run) -> str | None:
    """A run asked through the action, as an automation asks it: ``None`` once it has started,
    else its refusal."""
    entry = await r.ha.entry(PLUGIN)
    return await act(r, PLUGIN, SERVICE, config_entry_id=entry["entry_id"])


@dataclass(frozen=True)
class Asked:
    """A run asked through the action, timed (L29): ``sent`` and ``answered`` on the runner's
    clock; ``accepted``, when the plugin took the run, on the instance's — the tile's
    ``run.started_at``, ``None`` where no run is pending."""

    refused: str | None
    sent: float
    answered: float
    accepted: float | None


async def ask_timed(r: Run) -> Asked:
    """``ask``, with when it was sent and answered, and when the plugin took the run."""
    entry = await r.ha.entry(PLUGIN)
    sent = time.time()
    refused = await act(r, PLUGIN, SERVICE, config_entry_id=entry["entry_id"])
    answered = time.time()
    accepted = ((await heat_now(r)).get("run") or {}).get("started_at")
    return Asked(
        refused, sent, answered, float(accepted) if isinstance(accepted, int | float) else None
    )


def called(r: Run, since: float, domain: str, service: str, **data: Any) -> float | None:
    """When Home Assistant fired the first call of ``domain.service`` with ``data`` since
    ``since``, as the runner's subscription to its calls saw it (the runner's clock)."""
    return next(
        (
            at
            for at, d, s, given in r.ha.calls
            if at >= since
            and (d, s) == (domain, service)
            and all(given.get(k) == v for k, v in data.items())
        ),
        None,
    )


def _is_raise(value: float) -> bool:
    return abs(value - RAISED) < 0.05


async def check_raise_in_time(r: Run, asked: Asked, count: int) -> None:
    """L29: the raise written within ``RAISE_WITHIN_S`` of the ask — as the simulator logged it
    after the plugin took the run (the instance's clock), and as Home Assistant fired its call
    after the runner's ask (the runner's clock) —, apart from the runner's wait: a late raise
    fails here, with its delay and when the action was dispatched, the raise called and the ask
    answered. The raise is looked for in the simulator's log for up to ``RAISE_WAIT_S``."""

    async def logged() -> bool:
        return any(_is_raise(v) for _t, v in await writes_after(r, count))

    await r.ha.until(logged, RAISE_WAIT_S, 1)
    written = next((t for t, v in await writes_after(r, count) if _is_raise(v)), None)
    taken = None if written is None or asked.accepted is None else written - asked.accepted
    dispatched = called(r, asked.sent, PLUGIN, SERVICE)
    raised = called(r, asked.sent, "number", "set_value", entity_id=NUMBER, value=RAISED)

    def after_ask(at: float | None) -> str:
        return "not seen" if at is None else f"+{at - asked.sent:.1f} s"

    delays = [d for d in (taken, None if raised is None else raised - asked.sent) if d is not None]
    r.check(
        bool(delays) and max(delays) <= RAISE_WITHIN_S,
        f"the raise written in time (at most {RAISE_WITHIN_S:g} s): "
        f"{'not logged' if taken is None else f'{taken:.1f} s'} after the plugin took the run "
        f"(the simulator's log {written}, taken at {asked.accepted}); after the ask, the action "
        f"dispatched {after_ask(dispatched)}, the raise called {after_ask(raised)}, the ask "
        f"answered {after_ask(asked.answered)}",
    )


async def phase_is(r: Run, phase: str) -> bool:
    return (await heat_now(r)).get("phase") == phase


async def shows(r: Run, entity_id: str, value: float) -> bool:
    state = await r.s(entity_id)
    try:
        return abs(float(state) - value) < 0.05
    except TypeError, ValueError:
        return False


async def is_state(r: Run, entity_id: str, state: str) -> bool:
    return await r.s(entity_id) == state


async def tank_writes(r: Run) -> tuple[int, list[tuple[float, float]]]:
    """The tank's setpoint writes the simulator counted, and its last ones logged, (time on the
    instance's clock, value): through restarts too."""
    attributes = (await r.st(COUNTS))["attributes"]
    log = [(float(t), float(v)) for t, v in attributes.get("dhw_setpoint_log") or []]
    return int(attributes.get("dhw_setpoint_writes") or 0), log


async def writes_after(r: Run, count: int) -> list[tuple[float, float]]:
    """The writes since the simulator had counted ``count``."""
    now, log = await tank_writes(r)
    return log[-(now - count) :] if now > count else []


async def hhmm(r: Run, at: float) -> str:
    """``at`` as the plugin names it in a refusal: HH:MM in Home Assistant's time zone."""
    _status, config = await r.ha.rest("GET", "/api/config")
    zone = ZoneInfo(str((config or {}).get("time_zone") or "UTC"))
    return dt.datetime.fromtimestamp(at, zone).strftime("%H:%M")


async def issue_ids(r: Run) -> list[str]:
    return [i["issue_id"] for i in await r.ha.issues()]


async def wait_until(r: Run, at: float) -> None:
    await r.ha.wait(max(0.0, at - time.time()))


# --- the tank's base, and one run --------------------------------------------------------------


async def tank_base(r: Run, runs: Sequence[float] = (), ended_at: float | None = None) -> None:
    """The tank at its base — no charge held, the confirmation following, the boiler's setpoint
    and difference its own, the tank resting — and the plugin's heat-now store holding ``runs``
    and no run to finish, the entry started again on it (j4_faults). NOT RUN without the tank."""
    if await r.ha.state(NUMBER) is None:
        raise NotRun(
            f"no {NUMBER}: deploy the instance with this commit's standalone configuration"
        )
    await r.sim("hold_dhw_charge", held=False)
    await r.sim("freeze_dhw_setpoint", frozen=False)
    await r.sim("set_tank", setpoint=SETPOINT, difference=DIFFERENCE, temperature=RESTING)
    stored = {"runs": list(runs), "pending": None, "ended_at": ended_at}
    failed = await act(r, "j4_faults", "restart_with_stores", heat_now=stored)
    if failed is not None:
        raise NotRun(f"the heat-now store could not be set (j4_faults): {failed}")
    await r.ha.wait(30)  # the entry starts again
    r.ent.update(await r.ha.entities())
    view = await heat_now(r)
    if not view.get("available"):
        raise NotRun(f'"heat now" is not available on this instance: {view.get("refusal")}')


async def tank_after(r: Run) -> None:
    """The scenario's changes undone, also when it stopped half-way."""
    with contextlib.suppress(Exception):
        await r.sim("hold_dhw_charge", held=False)
        await r.sim("freeze_dhw_setpoint", frozen=False)
        await r.sim("set_tank", setpoint=SETPOINT, difference=DIFFERENCE, temperature=RESTING)


async def offered(r: Run) -> dict[str, Any]:
    """The tile before a run: offered, with the owner's raise from the boiler's own difference."""
    view = await heat_now(r)
    plan = view.get("plan") or {}
    r.check(
        view.get("refusal") is None
        and plan.get("original") == SETPOINT
        and plan.get("raised") == RAISED
        and view.get("difference") == {"kelvin": DIFFERENCE, "source": "entity"},
        f"offered: refusal {view.get('refusal')}, plan {plan}, difference {view.get('difference')}",
    )
    return view


async def one_run(r: Run) -> None:
    """A run started through the action and followed to its end; the charge it started ends."""
    refused = await ask(r)
    r.check(refused is None, f"the run started: {refused}")
    done = await r.ha.until(lambda: phase_is(r, "done"), WAIT_FOR_CHARGE_S + 240, 5)
    view = await heat_now(r)
    r.check(done is not None, f"the run ended: {view.get('phase')}, {view.get('outcome')}")
    await r.ha.until(lambda: is_state(r, ACTIVE, "off"), 900, 10)


# --- heat now ----------------------------------------------------------------------------------


async def Z1(r: Run):
    """heat now, a normal run (I14.21): the setpoint raised by the boiler's switch-on difference +
    1 K through the user's entity, confirmed, the charge started at once; the setpoint put back
    within the 15 s after it and confirmed; the charge on to the original setpoint only; two
    writes and no more, one run counted, hot water's on/off never written, no issue"""
    try:
        await tank_base(r)
        await offered(r)
        count, _log = await tank_writes(r)
        enable_writes = (await r.st(COUNTS))["attributes"].get("dhw_enable_writes")
        asked = await ask_timed(r)
        r.check(asked.refused is None, f"the action started the run: {asked.refused}")
        raised = await r.ha.until(lambda: shows(r, CONFIRMED, RAISED), RAISE_WAIT_S, 1)
        r.check(
            raised is not None,
            f"the boiler confirmed the raise to {RAISED} °C "
            f"({'not' if raised is None else round(raised)} s after the answer)",
        )
        await check_raise_in_time(r, asked, count)
        charging = await r.ha.until(lambda: is_state(r, ACTIVE, "on"), 60, 1)
        r.check(charging is not None, "the charge started")
        back = await r.ha.until(lambda: shows(r, CONFIRMED, SETPOINT), CONFIRM_WAIT_S, 2)
        r.check(back is not None, f"the setpoint back at {SETPOINT} °C, confirmed")
        done = await r.ha.until(lambda: phase_is(r, "done"), 60, 2)
        view = await heat_now(r)
        outcome = view.get("outcome") or {}
        r.check(
            done is not None
            and outcome.get("started") is True
            and outcome.get("raise_confirmed") is True
            and outcome.get("left") is False
            and outcome.get("recovered") is False
            and outcome.get("original") == SETPOINT,
            f"ended: {view.get('phase')}, {outcome}",
        )
        r.check(view.get("runs_left") == RUNS_PER_DAY - 1, f"runs left: {view.get('runs_left')}")
        ended = await r.ha.until(lambda: is_state(r, ACTIVE, "off"), 900, 10)
        temperature = float(await r.s(TEMPERATURE) or "nan")
        r.check(
            ended is not None and SETPOINT - 0.5 <= temperature < SETPOINT + 1.0,
            f"charged on to the original setpoint only: {temperature} °C",
        )
        writes = await writes_after(r, count)
        r.check(
            [v for _t, v in writes] == [RAISED, SETPOINT],
            f"two writes, the raise and its return: {writes}",
        )
        if len(writes) == 2:
            gap = writes[1][0] - writes[0][0]
            r.check(PAUSE_S <= gap <= PAUSE_S + 45, f"put back {round(gap)} s after the raise")
        r.check(
            (await r.st(COUNTS))["attributes"].get("dhw_enable_writes") == enable_writes,
            "hot water's on/off never written",
        )
        r.check(not any(i.startswith(ISSUE) for i in await issue_ids(r)), "no repair issue")
    finally:
        await tank_after(r)


async def Z2(r: Run):
    """heat now's cooldown: a second run within 30 min of the last one's end is refused — by
    the action and by the Boiler page — naming when it is possible again, the end + 30 min, and
    writing nothing; a minute before that still refused; after it, a run starts"""
    try:
        await tank_base(r)
        await offered(r)
        await one_run(r)
        view = await heat_now(r)
        ended = (view.get("outcome") or {}).get("at")
        possible = view.get("possible_at")
        r.check(
            isinstance(ended, int | float)
            and isinstance(possible, int | float)
            and abs(possible - ended - COOLDOWN_S) < 1,
            f"possible again at the end + 30 min: ended {ended}, possible {possible}",
        )
        if not isinstance(possible, int | float):
            return
        await r.sim("set_tank", temperature=RESTING)  # below the setpoint again
        count, _log = await tank_writes(r)
        error = str(await ask(r))
        at = await hhmm(r, possible)
        r.check(
            "heat_now_cooldown" in error and "'minutes': '30'" in error and at in error,
            f"the action refused it, possible again at {at}: {error}",
        )
        page = await start_on_page(r)
        r.check(
            page.get("refused") == "cooldown" and page.get("possible_at") == possible,
            f"the page refused it: {page.get('refused')}, {page.get('possible_at')}",
        )
        await wait_until(r, possible - 60)
        error = str(await ask(r))
        r.check("heat_now_cooldown" in error, f"a minute before, still refused: {error}")
        r.check(await writes_after(r, count) == [], "nothing written while refused")
        await wait_until(r, possible + 15)
        await r.sim("set_tank", temperature=RESTING)
        await one_run(r)
        view = await heat_now(r)
        r.check(
            view.get("runs_left") == RUNS_PER_DAY - 2,
            f"after the cooldown a second run: {view.get('runs_left')} left",
        )
    finally:
        await tank_after(r)


async def Z3(r: Run):
    """heat now's limit: four runs in the last 24 h and their cooldown over — a fifth runs; the
    sixth is refused by the action and the page, naming the limit and when a run is possible
    again, the oldest run + 24 h, and writing nothing"""
    now = time.time()
    runs = [now - hours * 3600 for hours in (4.0, 3.0, 2.0, 1.0)]
    try:
        await tank_base(r, runs, ended_at=now - 3000)
        view = await offered(r)
        r.check(view.get("runs_left") == 1, f"one run left: {view.get('runs_left')}")
        await one_run(r)
        await r.sim("set_tank", temperature=RESTING)
        count, _log = await tank_writes(r)
        view = await heat_now(r)
        possible = runs[0] + DAY
        r.check(
            view.get("runs_left") == 0
            and view.get("refusal") == "limit"
            and abs(float(view.get("possible_at") or 0) - possible) < 1,
            f"none left: {view.get('runs_left')}, {view.get('refusal')}, {view.get('possible_at')}",
        )
        error = str(await ask(r))
        at = await hhmm(r, possible)
        r.check(
            "heat_now_limit" in error and f"'limit': '{RUNS_PER_DAY}'" in error and at in error,
            f"the action refused the sixth, possible again at {at}: {error}",
        )
        page = await start_on_page(r)
        r.check(page.get("refused") == "limit", f"the page refused it: {page.get('refused')}")
        await r.ha.wait(30)
        r.check(await writes_after(r, count) == [], "nothing written for the sixth")
    finally:
        await tank_after(r)


async def Z4(r: Run):
    """heat now with the boiler's confirmation frozen after the raise (ID 56 no longer
    following): the return tried 3 times, 3 min apart, then nothing more written — no fourth
    write; the repair issue names the value; the tile "not returned" and a new run refused "not
    back"; once the boiler confirms the value again, the run ends and the issue goes"""
    try:
        await tank_base(r)
        await offered(r)
        count, _log = await tank_writes(r)
        await r.sim("freeze_dhw_setpoint", after_writes=1)  # the raise confirmed, then frozen
        asked = await ask_timed(r)
        r.check(asked.refused is None, f"the run started: {asked.refused}")
        await check_raise_in_time(r, asked, count)
        limit = RETURN_TRIES * RETURN_DELAY_S + CONFIRM_WAIT_S + 120
        gave_up = await r.ha.until(lambda: phase_is(r, "not_returned"), limit, 10)
        writes = await writes_after(r, count)
        r.check(
            gave_up is not None and [v for _t, v in writes] == [RAISED] + [SETPOINT] * 3,
            f"the raise and three returns, then given up: {writes}",
        )
        gaps = [round(b[0] - a[0]) for a, b in pairwise(writes[1:])]
        r.check(
            len(gaps) == RETURN_TRIES - 1 and all(abs(g - RETURN_DELAY_S) <= 15 for g in gaps),
            f"the tries 3 min apart: {gaps} s",
        )
        r.check(any(i.startswith(ISSUE) for i in await issue_ids(r)), "the repair issue")
        error = str(await ask(r))
        r.check("heat_now_not_back" in error, f"a new run refused, not back: {error}")
        page = await start_on_page(r)
        r.check(page.get("refused") == "not_back", f"the page: {page.get('refused')}")
        made, _log = await tank_writes(r)
        await r.ha.wait(RETURN_DELAY_S + CONFIRM_WAIT_S + 60)
        r.check((await tank_writes(r))[0] == made, "no fourth write")
        await r.sim("freeze_dhw_setpoint", frozen=False)  # the boiler confirms 50 °C again
        seen = await r.ha.until(lambda: phase_is(r, "done"), 60, 2)
        outcome = (await heat_now(r)).get("outcome") or {}
        r.check(
            seen is not None and outcome.get("seen_back") is True,
            f"seen back, the run ended: {outcome}",
        )
        r.check(not any(i.startswith(ISSUE) for i in await issue_ids(r)), "the issue gone")
        r.check((await tank_writes(r))[0] == made, "still nothing written")
    finally:
        await tank_after(r)


async def held_run(r: Run) -> int:
    """A run that waits for a charge the boiler holds off: the setpoint raised and left so for
    up to 3 min; the writes counted before it. The entity read for up to ``RAISE_WAIT_S``, the
    raise's own delay checked apart (L29)."""
    await offered(r)
    count, _log = await tank_writes(r)
    await r.sim("hold_dhw_charge", held=True)
    asked = await ask_timed(r)
    r.check(asked.refused is None, f"the run started: {asked.refused}")
    raised = await r.ha.until(lambda: shows(r, NUMBER, RAISED), RAISE_WAIT_S, 1)
    # L42 (J4 on qas 69ece67, Z6): the simulator shows the raise before it stores it, and the
    # plugin turns to "waiting" only once its write has returned — the raise can show while the
    # phase is still "raising". The charge held, "waiting" lasts: awaited a few seconds at most,
    # then the tile read once — the phase judged is the phase printed.
    if raised is not None:
        await r.ha.until(lambda: phase_is(r, "waiting"), RAISE_WITHIN_S, 1)
    phase = (await heat_now(r)).get("phase")
    r.check(
        raised is not None and phase == "waiting",
        f"raised to {RAISED} °C ({'not' if raised is None else round(raised)} s after the "
        f"answer), waiting for the charge: {phase}",
    )
    await check_raise_in_time(r, asked, count)
    await r.ha.wait(5)  # the simulator has stored the raise
    return count


async def recovered(r: Run, count: int, expected: list[float]) -> None:
    """After the restart: the run cut short ended as recovered, the setpoint at the original,
    confirmed, only the ``expected`` writes since ``count`` — nothing more a while later — and
    no issue."""
    done = await r.ha.until(lambda: phase_is(r, "done"), START_RETURN_S, 5)
    view = await heat_now(r)
    outcome = view.get("outcome") or {}
    r.check(
        done is not None and outcome.get("recovered") is True,
        f"the run ended at the start: {view.get('phase')}, {outcome}",
    )
    r.check(
        await shows(r, NUMBER, SETPOINT) and await shows(r, CONFIRMED, SETPOINT),
        f"the setpoint back at {SETPOINT} °C and confirmed: {await r.s(NUMBER)}, "
        f"{await r.s(CONFIRMED)}",
    )
    await r.ha.wait(60)
    writes = await writes_after(r, count)
    r.check([v for _t, v in writes] == expected, f"the writes: {writes}, expected {expected}")
    r.check(not any(i.startswith(ISSUE) for i in await issue_ids(r)), "no repair issue")


async def Z5(r: Run):
    """heat now cut short by a clean restart of Home Assistant while it waits for the charge:
    the stop's job puts the setpoint back before Home Assistant goes, the gateway keeps it, and
    the start finds it back — nothing more written —, the run ended as recovered, no issue"""
    try:
        await tank_base(r)
        count = await held_run(r)
        await restart_clean(r)
        restored = (await r.st(COUNTS))["attributes"].get("dhw_setpoint_restored")
        r.check(restored == SETPOINT, f"the gateway came back with the original: {restored}")
        await recovered(r, count, [RAISED, SETPOINT])
    finally:
        await tank_after(r)


async def Z6(r: Run):
    """heat now cut short by a crash (docker kill, decision 15) while it waits for the charge:
    no stop, so the gateway keeps the raise through it; the start's write puts the setpoint back
    and the boiler confirms it — one write —, the run ended as recovered, no issue"""
    if not can_kill():
        raise NotRun("TEST_HA_DIR for this instance is not in devenv/local.env")
    try:
        await tank_base(r)
        count = await held_run(r)
        await restart_killed(r)
        restored = (await r.st(COUNTS))["attributes"].get("dhw_setpoint_restored")
        r.check(restored == RAISED, f"the gateway came back with the raise kept: {restored}")
        await recovered(r, count, [RAISED, SETPOINT])
    finally:
        await tank_after(r)


# --- restarts (replaced in-process: tests/integration/test_j4_tank.py) -------------------------


def can_kill() -> bool:
    return bool(getattr(lib, "DIR", ""))


async def _back(r: Run) -> None:
    """The runner's connection opened again once Home Assistant runs; its record of the calls
    before is kept."""
    from restart import wait_running

    with contextlib.suppress(Exception):
        await r.ha.__aexit__(None, None, None)
    up = await wait_running()
    if up is None:
        raise RuntimeError("Home Assistant did not come back")
    await r.ha.__aenter__()
    r.note(f"Home Assistant back in {round(up)} s")
    await r.ha.wait(30)
    r.ent.update(await r.ha.entities())


async def restart_clean(r: Run) -> None:
    """A clean restart (as B3): Home Assistant's stop runs the plugin's shutdown jobs."""
    from setup_instance import wait_down

    await r.ha.call("homeassistant", "restart")
    if await wait_down() is None:
        raise RuntimeError("Home Assistant did not go down for its restart")
    await _back(r)


async def restart_killed(r: Run) -> None:
    """Home Assistant killed and started again (as B6): no stop, no shutdown job."""
    command = (
        f"docker kill {lib.CONTAINER}; sleep 5; cd {shlex.quote(lib.DIR)} "
        "&& docker compose start homeassistant 2>&1 | tail -1"
    )
    out = await asyncio.to_thread(lib.ssh, command)
    r.note(f"kill/start: {out.strip()}")
    await _back(r)


# --- the ignition counts -----------------------------------------------------------------------


def rises(states: Sequence[tuple[float, str]]) -> list[tuple[float, float]]:
    """Each rise of a count over its recorded states, as the plugin counts them
    (``core.alarms``): a step up between known values; a fall counts nothing, and a value read
    back up to the highest before the fall counts only what lies above it."""
    known = []
    for when, state in states:
        with contextlib.suppress(ValueError):
            known.append((when, float(state)))
    found: list[tuple[float, float]] = []
    high = known[0][1] if known else 0.0
    for (_at, before), (at, after) in pairwise(known):
        if after > before:
            rise = after - high if before < high <= after else after - before
            if rise > 0:
                found.append((at, rise))
        high = max(high, after)
    return found


async def count_rises(r: Run, days: float) -> list[tuple[float, float]]:
    """The counts' rises over the last ``days``, as recorded."""
    since = time.time() - days * DAY
    found: list[tuple[float, float]] = []
    for entity in (FAILED, LOSSES):
        found += [(at, rise) for at, rise in rises(await history(r, entity, since)) if at >= since]
    return sorted(found)


async def ignition(r: Run) -> dict[str, Any]:
    """The unstable-ignition alarm: its entity's state, level and basis, and the count it
    judged, from the plugin's diagnostics."""
    shown = await r.st("alarm_unstable_ignition")
    entry = await r.ha.entry(PLUGIN)
    _status, found = await r.ha.rest("GET", f"/api/diagnostics/config_entry/{entry['entry_id']}")
    alarm = (((found or {}).get("data") or {}).get("alarms") or {}).get("unstable_ignition") or {}
    attributes = shown["attributes"]
    return {
        "state": shown["state"],
        "level": attributes.get("level"),
        "basis": attributes.get("basis"),
        "value": alarm.get("value"),
    }


async def counts_mapped(r: Run) -> None:
    """NOT RUN where the counts are not mapped, or the alarm is not there."""
    signals = (await r.st("signal_problems"))["attributes"].get("signals") or {}
    if "alarm_unstable_ignition" not in r.ent or "not_mapped" in (
        signals.get("failed_ignitions", "not_mapped"),
        signals.get("flame_losses", "not_mapped"),
    ):
        raise NotRun(
            "the ignition counts are not mapped: set the instance up with setup_instance.py"
        )


async def _judged(r: Run, check) -> dict[str, Any] | None:
    async def holds() -> bool:
        return bool(check(await ignition(r)))

    await r.ha.until(holds, JUDGED_S, 5)
    return await ignition(r)


async def Z7(r: Run):
    """the boiler's ignition counts (IDs 113, 114): a true 0 read as 0 from the gateway (#301);
    two failed starts and a flame loss in a day raise nothing; a third failed start raises the
    alarm (more than 2 on either count in a day); the gateway's 0 after its own reset and a reset
    at the boiler count nothing; a rise after the reset counts again"""
    await counts_mapped(r)
    recent = await count_rises(r, 1)
    if recent:
        raise NotRun(
            f"the counts rose in the last 24 h ({recent}): the day's count would not start at none"
        )
    await r.sim("reset_ignition_counters")
    await r.ha.wait(30)
    signals = (await r.st("signal_problems"))["attributes"].get("signals") or {}
    r.check(
        await r.s(FAILED) == "0"
        and await r.s(LOSSES) == "0"
        and signals.get("failed_ignitions") == "ok"
        and signals.get("flame_losses") == "ok",
        f"a true 0 read as 0 from the gateway (#301): {await r.s(FAILED)}, {await r.s(LOSSES)}, "
        f"{signals.get('failed_ignitions')}, {signals.get('flame_losses')}",
    )
    await r.sim("ignition_faults", failed_starts=2)
    await r.sim("ignition_faults", flame_losses=1)
    seen = await _judged(r, lambda a: a["value"] == COUNTER_LIMIT)
    r.check(
        seen is not None and seen["value"] == COUNTER_LIMIT and seen["level"] != "alarm",
        f"2 failed starts and a flame loss: no alarm: {seen}",
    )
    await r.sim("ignition_faults", failed_starts=1)
    seen = await _judged(r, lambda a: a["level"] == "alarm")
    r.check(
        seen is not None
        and seen["state"] == "on"
        and seen["level"] == "alarm"
        and seen["basis"] == "last_day"
        and seen["value"] == COUNTER_LIMIT + 1,
        f"a third failed start: the alarm: {seen}",
    )
    await r.sim("reset_gateway")
    await r.ha.wait(GATEWAY_BACK_S)
    seen = await ignition(r)
    r.check(
        await r.s(FAILED) == "3" and seen["value"] == COUNTER_LIMIT + 1,
        f"the gateway's 0 after its reset, then 3 again, counts nothing: {seen}",
    )
    await r.sim("reset_ignition_counters")
    await r.ha.wait(60)
    seen = await ignition(r)
    r.check(
        await r.s(FAILED) == "0" and seen["value"] == COUNTER_LIMIT + 1 and seen["state"] == "on",
        f"a reset at the boiler counts nothing; the day's rises stand: {seen}",
    )
    await r.sim("ignition_faults", failed_starts=1)
    seen = await _judged(r, lambda a: a["value"] == COUNTER_LIMIT + 2)
    r.check(
        seen is not None and seen["value"] == COUNTER_LIMIT + 2,
        f"a rise after the reset counts again: {seen}",
    )


async def Z8(r: Run):
    """the ignition counts' week warning, a day after Z7: with the counts risen on one earlier
    day of the last 7 and not in the last 24 h, nothing is on; one failed start now — rises on 2
    days — raises the warning, not the alarm"""
    await counts_mapped(r)
    now = time.time()
    found = await count_rises(r, WEEK_DAYS)
    days = {int((now - at) // DAY) for at, _rise in found}
    if len(days) != 1 or 0 in days:
        raise NotRun(
            f"the counts rose on days {sorted(days)} back of the last 7: Z8 needs one earlier day "
            "and none in the last 24 h — run Z7, then Z8 a day later"
        )
    before = await ignition(r)
    r.check(before["state"] == "off", f"nothing on before: {before}")
    await r.sim("ignition_faults", failed_starts=1)
    seen = await _judged(r, lambda a: a["level"] == "warning")
    r.check(
        seen is not None
        and seen["state"] == "on"
        and seen["level"] == "warning"
        and seen["basis"] == "week"
        and seen["value"] == 2,
        f"rises on 2 of the last 7 days: the warning: {seen}",
    )


SCENARIOS.update({f.__name__: f for f in (Z1, Z2, Z3, Z4, Z5, Z6, Z7, Z8)})
# L29: the scenarios that wait for the raise keep the plugin's heat-now lines on a failure.
DIAGNOSIS_LINES.update({f.__name__: HEAT_NOW_LOG for f in (Z1, Z4, Z5, Z6)})


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
