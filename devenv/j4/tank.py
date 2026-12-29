"""J4's scenarios for the hot-water request (I22) and the boiler's ignition counts (I14.14,
#301), on the stand-alone gateway's instance: its simulator has a hot-water tank
(``devenv/config/standalone.yaml``) and its plugin entry maps it (``setup_instance.py``,
``TANK_SIGNALS``).

"Heat hot water now" asks; the user's own automation acts; the plugin watches "hot water active"
and turns the request off once the boiler charges, or after 5 minutes, writing nothing to the
boiler, and tells every end by its event ``vtherm_smart_boiler_hot_water_request_ended`` (I25.1).
The bench's own automations (``standalone.yaml``, ``j4_hot_water_request_raise`` and
``j4_hot_water_request_put_back``) stand for the user's, as the user guide's example has them
(I25.2): while the runner switches them on (``input_boolean.j4_answer_request``), the raise sets
the normal setpoint (``input_number.j4_hot_water_normal``, 50 °C) plus 6 °C through
``number.boiler_sim_dhw_setpoint`` when the request turns on, and the put-back writes the normal
setpoint while no request is on — at the plugin's event, at Home Assistant's start, and after 10
minutes above it. A third automation keeps each end the event told, for the runner
(``input_text.j4_hot_water_request_ended``). The tank rests at 47 °C under the boiler's setpoint of
50 °C and switch-on difference of 5 K, so the raise makes the boiler charge at once, unless the
simulator holds the charge off (the boiler's hot-water timer outside its program). The simulator
keeps the setpoint as a gateway keeps ``SW=`` and counts and logs each write
(``sensor.boiler_sim_persistent_writes``): the scenarios count the writes there, through a
restart too.

- Z1: a request answered by the automation, the charge, the request off; Z2: no answer, so the
  request off at the limit, nothing written; Z3 and Z4: a clean restart and a crash (decision 15)
  during a request, the normal setpoint put back after it (L51). Each checks the end the event
  told.
- Z5 and Z6: an upgrade from a version with the built-in "heat now" (I14.21), its store still
  owing the setpoint it raised — put back once, or, where the boiler does not confirm it, a
  repair naming the value.
- Z7 and Z8 read the unstable-ignition alarm's count from the plugin's diagnostics, and the
  counts' recorded history for their preconditions: Z8, the week's warning, needs Z7's rises 1
  to 7 days old — run it a day after Z7.

Each request scenario starts from the tank's base and the plugin's request and old "heat now"
stores emptied (``j4_faults.restart_with_stores``), so no request or outcome of an earlier one
is left.

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/tank.py ID... (N: a stand-alone instance)
"""

from __future__ import annotations

import asyncio
import contextlib
import shlex
import sys
import time
from collections.abc import Sequence
from datetime import datetime
from itertools import pairwise
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import lib
import upgrade_stores as stores
from page_checks import ignition_problems
from run import DIAGNOSIS_LINES, SCENARIOS, NotRun, Run, history, main

PLUGIN = "vtherm_smart_boiler"
FAULTS = "j4_faults"
SERVICE = "heat_hot_water_now"
REQUEST = "hot_water_request"  # the binary sensor's translation key
BUTTON = "heat_hot_water_now"  # the button's
NUMBER = "number.boiler_sim_dhw_setpoint"
CONFIRMED = "sensor.otgw_sim_boiler_dhw_setpoint"  # ID 56, as the gateway shows it
TEMPERATURE = "sensor.otgw_sim_boiler_dhw_temp"  # ID 26
ACTIVE = "binary_sensor.boiler_sim_dhw_active"
FAILED = "sensor.otgw_sim_boiler_unsuccessful_burner_starts"  # ID 113
LOSSES = "sensor.otgw_sim_boiler_flame_signal_too_low"  # ID 114
COUNTS = "sensor.boiler_sim_persistent_writes"
# The bench's automations (standalone.yaml): their switch, where they read the request's entity
# and the normal setpoint, and where the third keeps the end the plugin's event told.
ANSWER = "input_boolean.j4_answer_request"
REQUEST_ENTITY = "input_text.j4_hot_water_request"
NORMAL = "input_number.j4_hot_water_normal"
TOLD = "input_text.j4_hot_water_request_ended"
ENDED_EVENT = f"{PLUGIN}_hot_water_request_ended"  # the plugin's event (I25.1)
# The tank's base: the boiler's own setpoint and switch-on difference, and the tank below the
# setpoint but above its start point (45 °C), so no charge runs until the setpoint is raised.
SETPOINT = 50.0
DIFFERENCE = 5.0
RESTING = 47.0
# The automation's raise (standalone.yaml; tests/integration/test_j4_tank.py holds it there): the
# normal setpoint plus 6 °C, past the tank plus the difference, so the boiler charges at once; the
# number's maximum, 65 °C, lies above it.
STEP = 6.0
RAISED = SETPOINT + STEP
# The plugin's own numbers (``core.hot_water_request``, ``core.heat_now_return``; the in-process
# test holds them to it): the request goes off after 5 min without a charge; the old run's return
# is confirmed within 2 min, else a repair names the value.
LIMIT_S = 300.0
CONFIRM_WAIT_S = 120.0
SEEN_S = 60.0  # the automation's write, the boiler's charge and the plugin's look, at most
START_S = 120.0  # the entry runs again, and its first look is made, within this after its start
OWED_ISSUE = "heat_now_return_owed_"  # the repair that names the value to set by hand
HEAT_NOW_SIGNAL = stores.HEAT_NOW_SIGNAL  # the retired "heat now" script or button (minor 33)
OLD_MINOR = 32  # the last options version with that field (33 took it away)
OLD_SCRIPT = "script.j4_heat_now"  # what an earlier version's entry held there; never run
# The plugin's lines a failed scenario's diagnosis keeps: the request on and off, and the old
# run's return, to the millisecond.
REQUEST_LOG = "Hot water: heat-now request|heat now is gone|Putting .* back to|is back at"
# The ignition counts: more than 2 rises on either in a day is the alarm; rises on 2 or more of
# the last 7 days, the warning (``core.alarms``, I14.14); the gateway shows them 0 from its reset
# for its own 10 s and its poll's 60 s.
COUNTER_LIMIT = 2
DAY = 24 * 3600.0
WEEK_DAYS = 7
KEPT_DAYS = 8  # the days the plugin keeps of the signals
OPENING_ZERO_S = 3600.0  # a count known for less from a 0 on: what it comes to is no rise
GATEWAY_BACK_S = 10.0 + 60.0 + 30.0
JUDGED_S = 120.0  # the plugin's alarms judged again


# --- what the scenarios read ------------------------------------------------------------------


def _number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _near(value: Any, target: Any, within: float = 1.0) -> bool:
    return _number(value) and _number(target) and abs(value - target) <= within


async def request(r: Run) -> dict[str, Any]:
    """The Boiler page's hot-water tile (``vtherm_smart_boiler/hot_water_request``)."""
    return dict(await r.ha.ws_cmd({"type": f"{PLUGIN}/hot_water_request"}) or {})


async def press_on_page(r: Run) -> dict[str, Any]:
    """A press as the Boiler page makes it, an administrator's: why refused, with the tile."""
    return dict(await r.ha.ws_cmd({"type": f"{PLUGIN}/hot_water_request/start"}) or {})


async def act(r: Run, domain: str, service: str, **data: Any) -> str | None:
    """An action called: ``None`` once it went through — Home Assistant answers with its
    context —, else its error, with the translation key it named."""
    answer = await r.ha.call(domain, service, **data)
    error = (answer or {}).get("error")
    return None if error is None else str(error)


async def ask(r: Run) -> str | None:
    """A press through the action, as an automation makes it — no field: ``None`` once the
    request is on, else its refusal."""
    return await act(r, PLUGIN, SERVICE)


async def press_button(r: Run) -> str | None:
    """A press of the plugin's button "Heat hot water now", as a person or an automation makes
    it."""
    return await act(r, "button", "press", entity_id=r.ent[BUTTON])


async def request_off(r: Run) -> bool:
    return (await request(r)).get("on") is False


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


async def written(r: Run, count: int) -> list[float]:
    return [v for _t, v in await writes_after(r, count)]


async def journal(r: Run, since: float) -> list[dict[str, Any]]:
    """The plugin's journal from ``since`` (the instance's clock), oldest first."""
    found = await r.ha.ws_cmd({"type": f"{PLUGIN}/journal", "since": since})
    return list((found or {}).get("entries") or [])


def request_entries(entries: Sequence[dict[str, Any]], asked: float) -> tuple[Any, Any]:
    """The journal's entry for the press at ``asked`` and the one for its end."""
    pressed = next(
        (e for e in entries if e.get("kind") == "hot_water_request" and _near(e.get("at"), asked)),
        None,
    )
    ended = next(
        (
            e
            for e in entries
            if e.get("kind") == "hot_water_request_end" and _near(e.get("since"), asked)
        ),
        None,
    )
    return pressed, ended


async def owed_issue(r: Run) -> dict[str, Any] | None:
    """The repair that names the hot-water setpoint to set by hand, while it is raised."""
    return next(
        (i for i in await r.ha.issues() if str(i.get("issue_id", "")).startswith(OWED_ISSUE)),
        None,
    )


async def no_owed_issue(r: Run) -> bool:
    return await owed_issue(r) is None


async def stored_entry(r: Run) -> dict[str, Any]:
    """The plugin's entry as stored now: version, minor version, options (``j4_faults``)."""
    d = await r.ha.ws_cmd(
        {
            "type": "call_service",
            "domain": FAULTS,
            "service": "stored_entry",
            "return_response": True,
        }
    )
    return (d or {}).get("response") or {}


async def answering(r: Run, on: bool) -> None:
    """The bench's automations answer the request, or not."""
    await act(r, "input_boolean", "turn_on" if on else "turn_off", entity_id=ANSWER)


def told_end(value: Any) -> tuple[str, float | None]:
    """The end the plugin's event told, as the bench keeps it (``TOLD``: "<outcome>
    <asked_at>", ISO 8601): its outcome, and when it was asked (Unix seconds) or ``None``."""
    outcome, _sep, asked = str(value or "").strip().partition(" ")
    try:
        return outcome, datetime.fromisoformat(asked).timestamp()
    except ValueError:
        return outcome, None


async def told(r: Run, asked: float, outcome: str) -> None:
    """The plugin's event told the end of the request asked at ``asked``, with ``outcome``
    (I25.1)."""

    async def seen() -> bool:
        found, at = told_end(await r.s(TOLD))
        return found == outcome and _near(at, asked, 0.01)

    found = await r.ha.until(seen, SEEN_S, 1)
    r.check(found is not None, f"the event told the end, {outcome}: {await r.s(TOLD)}")


# --- the tank's base ---------------------------------------------------------------------------


async def tank_base(r: Run, *, held: bool) -> None:
    """The tank at its base — the charge ``held`` or not, the confirmation following, the
    boiler's setpoint and difference its own, the tank resting —, the bench's automation not
    answering, and the plugin's request and old "heat now" stores emptied, the entry started
    again on them (j4_faults). NOT RUN without the tank or this commit's configuration."""
    if await r.ha.state(NUMBER) is None:
        raise NotRun(
            f"no {NUMBER}: deploy the instance with this commit's standalone configuration"
        )
    for helper in (ANSWER, REQUEST_ENTITY, NORMAL, TOLD):
        if await r.ha.state(helper) is None:
            raise NotRun(
                f"no {helper}: deploy the instance with this commit's standalone configuration"
            )
    await answering(r, False)
    await act(r, "input_number", "set_value", entity_id=NORMAL, value=SETPOINT)
    await r.sim("hold_dhw_charge", held=held)
    await r.sim("freeze_dhw_setpoint", frozen=False)
    await r.sim("set_tank", setpoint=SETPOINT, difference=DIFFERENCE, temperature=RESTING)
    failed = await act(
        r, FAULTS, "restart_with_stores", hot_water_request_removed=True, heat_now_removed=True
    )
    if failed is not None:
        raise NotRun(f"the plugin's stores could not be emptied (j4_faults): {failed}")
    await r.ha.wait(30)  # the entry starts again
    r.ent.update(await r.ha.entities())


async def request_base(r: Run, *, held: bool) -> float:
    """``tank_base``, and the request there and off, with no outcome kept; the bench's
    automation told the request's entity. NOT RUN where this version of the plugin has no
    request. Returns the simulator's write count."""
    await tank_base(r, held=held)
    try:
        view = await request(r)
    except RuntimeError as err:
        raise NotRun(f"the plugin has no hot-water request: deploy this commit ({err})") from err
    if not view.get("available") or REQUEST not in r.ent or BUTTON not in r.ent:
        raise NotRun(f"the hot-water request is not there on this instance: {view}")
    r.check(
        view.get("on") is False and view.get("last") is None and view.get("refusal") is None,
        f"no request at the start, a press taken: {view}",
    )
    await act(r, "input_text", "set_value", entity_id=REQUEST_ENTITY, value=r.ent[REQUEST])
    await act(r, "input_text", "set_value", entity_id=TOLD, value="")
    count, _log = await tank_writes(r)
    return count


async def tank_after(r: Run) -> None:
    """The scenario's changes undone, also when it stopped half-way."""
    with contextlib.suppress(Exception):
        await answering(r, False)
        await r.sim("hold_dhw_charge", held=False)
        await r.sim("freeze_dhw_setpoint", frozen=False)
        await r.sim("set_tank", setpoint=SETPOINT, difference=DIFFERENCE, temperature=RESTING)


async def pressed(r: Run, how: str) -> float | None:
    """A press — by the button or the action — taken at once: the request on, the sensor on
    with when it was asked, until the limit after the press. When it was asked (the instance's
    clock), or ``None``."""
    refused = await (press_button(r) if how == "button" else ask(r))
    view = await request(r)
    asked = view.get("asked_at")
    shown = await r.st(REQUEST)
    r.check(
        refused is None
        and view.get("on") is True
        and _number(asked)
        and _near(view.get("until"), (asked or 0) + LIMIT_S)
        and shown["state"] == "on"
        and shown["attributes"].get("asked_at") is not None,
        f"the {how} made the request at once: {refused}, {view}, the sensor {shown['state']}",
    )
    return float(asked) if _number(asked) else None


async def ended_as(r: Run, asked: float, outcome: str) -> dict[str, Any]:
    """The last request — the one asked at ``asked`` — ended with ``outcome``, the sensor off
    and saying so; how it ended."""
    view = await request(r)
    last = view.get("last") or {}
    shown = await r.st(REQUEST)
    r.check(
        view.get("on") is False
        and last.get("outcome") == outcome
        and _near(last.get("asked_at"), asked, 0.01)
        and shown["state"] == "off"
        and shown["attributes"].get("last_outcome") == outcome,
        f"the request off, {outcome}: {view}, the sensor {shown['state']} "
        f"{shown['attributes'].get('last_outcome')}",
    )
    return last


# --- the hot-water request -----------------------------------------------------------------------


async def Z1(r: Run):
    """the hot-water request answered by the bench's automations (I22, I25): the button turns it
    on at once, the sensor on with when it was asked and until 5 min after; a second press
    refused, already on; the automation raises the tank's setpoint to the normal one plus the
    step; once the boiler may charge it does, and the plugin turns the request off at the
    charge's start, "charge started", and tells it by its event; a press while it charges
    refused; the put-back, on the event, writes the normal setpoint and the charge stops there;
    only the automations' two writes; the press and its end journaled; no repair issue"""
    try:
        count = await request_base(r, held=True)  # the boiler's timer holds the charge first
        await answering(r, True)
        asked = await pressed(r, "button")
        if asked is None:
            return
        error = str(await ask(r))
        r.check("hot_water_request_already_on" in error, f"a second press refused: {error}")
        raised = await r.ha.until(lambda: shows(r, NUMBER, RAISED), SEEN_S, 1)
        r.check(
            raised is not None and (await request(r)).get("on") is True,
            f"the automation raised the setpoint to {RAISED} °C, the request still on",
        )
        await r.sim("hold_dhw_charge", held=False)  # the boiler may charge now
        charging = await r.ha.until(lambda: is_state(r, ACTIVE, "on"), SEEN_S, 1)
        r.check(charging is not None, "the boiler charges")
        off = await r.ha.until(lambda: request_off(r), SEEN_S, 1)
        r.check(off is not None, "the plugin turned the request off at the charge")
        last = await ended_as(r, asked, "charge_started")
        await told(r, asked, "charge_started")
        charge = last.get("charge_at")
        r.check(
            _number(charge) and asked <= charge <= asked + LIMIT_S,
            f"the charge's start named: {charge}",
        )
        if await is_state(r, ACTIVE, "on"):
            page = await press_on_page(r)
            r.check(page.get("refused") == "charging", f"a press while it charges: {page}")
        back = await r.ha.until(lambda: shows(r, CONFIRMED, SETPOINT), SEEN_S, 1)
        r.check(back is not None, f"the put-back wrote the normal {SETPOINT} °C, confirmed")
        ended = await r.ha.until(lambda: is_state(r, ACTIVE, "off"), 900, 10)
        temperature = float(await r.s(TEMPERATURE) or "nan")
        r.check(
            ended is not None and SETPOINT - 0.5 <= temperature < SETPOINT + 1.0,
            f"charged to the setpoint put back only: {temperature} °C",
        )
        r.check(
            await written(r, count) == [RAISED, SETPOINT],
            f"the automations' two writes and no other: {await writes_after(r, count)}",
        )
        press, end = request_entries(await journal(r, asked - 1), asked)
        duration = None if not _number(charge) else round(charge - asked)
        r.check(
            press is not None
            and end is not None
            and end.get("cause") == "charge_started"
            and end.get("duration") == duration,
            f"journaled: the press {press}, its end {end}",
        )
        r.check(await owed_issue(r) is None, "no repair issue")
    finally:
        await tank_after(r)


async def Z2(r: Run):
    """the hot-water request with no automation answering it (I22): an old automation's call
    with the entry's ID refused, nothing asked; the action turns it on; a press on the page
    refused, already on; nothing is written to the tank and the boiler never charges; 5 min
    after the press the plugin turns it off, "no charge", and tells it by its event; journaled
    without a time to the charge; a press is taken again"""
    try:
        count = await request_base(r, held=False)
        entry = await r.ha.entry(PLUGIN)
        error = str(await act(r, PLUGIN, SERVICE, config_entry_id=entry["entry_id"]))
        r.check(
            "config_entry_id" in error and (await request(r)).get("on") is False,
            f"an old automation's call with the entry's ID refused, nothing asked: {error}",
        )
        asked = await pressed(r, "action")
        if asked is None:
            return
        page = await press_on_page(r)
        r.check(
            page.get("refused") == "already_on" and page.get("on") is True,
            f"a press on the page refused, already on: {page.get('refused')}",
        )
        off = await r.ha.until(lambda: request_off(r), LIMIT_S + 60, 5)
        r.check(off is not None, f"the request off within {LIMIT_S + 60:g} s")
        last = await ended_as(r, asked, "no_charge")
        ended = last.get("ended_at")
        r.check(
            _number(ended) and LIMIT_S - 1 <= ended - asked <= LIMIT_S + 15,
            f"off at the limit, {LIMIT_S:g} s after the press: "
            f"{None if not _number(ended) else round(ended - asked)} s",
        )
        r.check(last.get("charge_at") is None, f"no charge named: {last.get('charge_at')}")
        await told(r, asked, "no_charge")
        states = [state for when, state in await history(r, ACTIVE, asked) if when >= asked]
        r.check("on" not in states, f"the boiler never charged: {states}")
        r.check(await written(r, count) == [], "nothing written to the tank")
        _press, end = request_entries(await journal(r, asked - 1), asked)
        r.check(
            end is not None and end.get("cause") == "no_charge" and "duration" not in end,
            f"its end journaled, no time to a charge: {end}",
        )
        r.check((await request(r)).get("refusal") is None, "a press is taken again")
    finally:
        await tank_after(r)


async def cut_short(r: Run, restart) -> None:
    """A request on — answered, its charge held off — when Home Assistant restarts by
    ``restart``: it comes back off, cut short by a stop that came by the limit at the latest,
    journaled, its end told by the event; it does not come on again; the bench's put-back, as the
    user guide's (I25.2), writes the normal setpoint once — on the event, or at Home Assistant's
    start (L51)."""
    count = await request_base(r, held=True)
    await answering(r, True)
    asked = await pressed(r, "button")
    if asked is None:
        return
    raised = await r.ha.until(lambda: shows(r, NUMBER, RAISED), SEEN_S, 1)
    r.check(
        raised is not None and (await request(r)).get("on") is True,
        f"the automation raised the setpoint to {RAISED} °C, the charge held, the request on",
    )
    await restart(r)
    last = await ended_as(r, asked, "cut_by_stop")
    ended = last.get("ended_at")
    r.check(
        _number(ended) and asked <= ended <= asked + LIMIT_S and last.get("charge_at") is None,
        f"cut short by the stop, by the limit at the latest: "
        f"{None if not _number(ended) else round(ended - asked)} s after the press",
    )
    _press, end = request_entries(await journal(r, asked - 1), asked)
    r.check(end is not None and end.get("cause") == "cut_by_stop", f"journaled: {end}")
    await told(r, asked, "cut_by_stop")
    back = await r.ha.until(lambda: shows(r, NUMBER, SETPOINT), START_S, 5)
    r.check(
        back is not None, f"the put-back wrote the normal {SETPOINT} °C once the request was off"
    )
    await r.ha.wait(60)
    r.check((await request(r)).get("on") is False, "the request does not come on again")
    r.check(
        await written(r, count) == [RAISED, SETPOINT],
        f"the raise and one put-back, no more: {await writes_after(r, count)}",
    )


async def Z3(r: Run):
    """a clean restart of Home Assistant during a request (I22): the stop ends it, cut short,
    journaled, told by the event; after the start it is off, "cut short by a stop", and stays
    off; the bench's put-back writes the normal setpoint once"""
    try:
        await cut_short(r, restart_clean)
    finally:
        await tank_after(r)


async def Z4(r: Run):
    """a crash (docker kill, decision 15) during a request (I22): no stop, so the store keeps
    it on; the start turns it off, cut short by a stop that came by the limit at the latest,
    journaled after the start and told by the event; it stays off; the bench's put-back, as the
    user guide's, writes the normal setpoint once, though the request never went from on to off
    (L51)"""
    if not can_kill():
        raise NotRun("TEST_HA_DIR for this instance is not in devenv/local.env")
    try:
        await cut_short(r, restart_killed)
    finally:
        await tank_after(r)


# --- what the removed built-in "heat now" still owed -------------------------------------------


def owed_store() -> dict[str, Any]:
    """The old "heat now" store (I14.21) as a run cut off left it: the tank's setpoint raised
    from 50 °C to 56 °C through the user's entity, its return not made."""
    return {
        "runs": [time.time() - 60.0],
        "pending": {
            "entity_id": NUMBER,
            "original": SETPOINT,
            "raised": RAISED,
            "original_c": SETPOINT,
            "raised_c": RAISED,
            "unit": "°C",
            "tries": 0,
        },
        "ended_at": None,
    }


async def raised_by_old_run(r: Run) -> int:
    """The tank's setpoint at the old run's raise, confirmed by the boiler; the simulator's write
    count before it."""
    count, _log = await tank_writes(r)
    await act(r, "number", "set_value", entity_id=NUMBER, value=RAISED)
    raised = await r.ha.until(lambda: shows(r, CONFIRMED, RAISED), SEEN_S, 2)
    r.check(raised is not None, f"the setpoint at the old run's raise, {RAISED} °C, confirmed")
    return count


async def Z5(r: Run):
    """an upgrade from a version with the built-in "heat now" (I22.4): the entry started as
    options minor 32 with a "heat now" script among its signals, the old store owing 50 °C and
    the setpoint still at the raise; the migration drops the script's field; the start writes 50
    °C back once, the boiler confirms it, and nothing more is written; no repair issue, no
    request made"""
    try:
        await tank_base(r, held=True)
        options = dict((await stored_entry(r)).get("options") or {})
        if not options:
            raise NotRun("j4_faults offers no stored_entry: deploy this commit's")
        options["signals"] = {**(options.get("signals") or {}), HEAT_NOW_SIGNAL: OLD_SCRIPT}
        count = await raised_by_old_run(r)
        failed = await act(
            r,
            FAULTS,
            "restart_with_stores",
            options=options,
            minor_version=OLD_MINOR,
            heat_now=owed_store(),
            hot_water_request_removed=True,
        )
        if failed is not None:
            raise NotRun(f"the entry could not be started as stored before (j4_faults): {failed}")
        back = await r.ha.until(lambda: shows(r, CONFIRMED, SETPOINT), START_S, 5)
        r.check(back is not None, f"the start put {SETPOINT} °C back, confirmed")
        await r.ha.wait(60)
        r.check(
            await written(r, count) == [RAISED, SETPOINT],
            f"the old run's raise, then one write back and no more: {await writes_after(r, count)}",
        )
        stored = await stored_entry(r)
        signals = (stored.get("options") or {}).get("signals") or {}
        r.check(
            stored.get("minor_version") == stores.CURRENT_MINOR and HEAT_NOW_SIGNAL not in signals,
            f"migrated to minor {stores.CURRENT_MINOR} without the script's field: "
            f"{stored.get('minor_version')}, {signals.get(HEAT_NOW_SIGNAL)}",
        )
        r.check(await owed_issue(r) is None, "no repair issue")
        r.ent.update(await r.ha.entities())
        view = await request(r)
        r.check(view.get("on") is False and view.get("last") is None, f"no request: {view}")
    finally:
        with contextlib.suppress(Exception):
            await act(r, FAULTS, "restore_entry")
            await r.ha.wait(30)
        await tank_after(r)


async def Z6(r: Run):
    """an upgrade with the old "heat now" store owing 50 °C while the boiler keeps confirming
    the raise (ID 56 frozen): the start writes 50 °C back once; unconfirmed within 2 min, a
    repair names the value to set by hand; nothing more is written; once the boiler confirms 50
    °C, the repair goes, still with one write"""
    try:
        await tank_base(r, held=True)
        count = await raised_by_old_run(r)
        await r.sim("freeze_dhw_setpoint")  # the boiler keeps confirming the raise
        failed = await act(
            r, FAULTS, "restart_with_stores", heat_now=owed_store(), hot_water_request_removed=True
        )
        if failed is not None:
            raise NotRun(f"the old store could not be set (j4_faults): {failed}")

        async def put_back() -> bool:
            return SETPOINT in await written(r, count)

        wrote = await r.ha.until(put_back, START_S, 5)
        r.check(wrote is not None, f"the start wrote {SETPOINT} °C back")
        await r.ha.until(lambda: owed_issue_there(r), CONFIRM_WAIT_S + 60, 10)
        issue = await owed_issue(r) or {}
        named = issue.get("translation_placeholders") or {}
        r.check(
            named.get("value") == f"{SETPOINT:g} °C" and bool(named.get("entity")),
            f"the repair names the value to set by hand: {issue.get('issue_id')}, {named}",
        )
        await r.ha.wait(180)
        r.check(
            await written(r, count) == [RAISED, SETPOINT],
            f"one write back and no more: {await writes_after(r, count)}",
        )
        await r.sim("freeze_dhw_setpoint", frozen=False)  # the boiler confirms 50 °C now
        gone = await r.ha.until(lambda: no_owed_issue(r), SEEN_S, 5)
        r.check(gone is not None, "seen back: the repair gone")
        r.check(await written(r, count) == [RAISED, SETPOINT], "still one write back")
    finally:
        await tank_after(r)


async def owed_issue_there(r: Run) -> bool:
    return await owed_issue(r) is not None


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
    """Home Assistant killed and started again (as B6): no stop, no shutdown job. The entities'
    restore states are saved first: Home Assistant writes them only every 15 minutes and at its
    stop, so the bench's own helpers — the switch that lets its automations answer, the request's
    entity they read — come back as they stood, as a user's automation has no switch. The plugin
    keeps nothing there: its request is in its own store."""
    failed = await act(r, "homeassistant", "save_persistent_states")
    if failed is not None:
        raise RuntimeError(f"the restore states could not be saved before the kill: {failed}")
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
    (``core.alarms``): a step up between known values; a fall counts nothing. ``mark`` is the
    count reached that still stands and ``stood`` the last one above 0: a value read back up to
    either or above counts only what lies above it; a rise that stays below both is a count
    started again, which forgets the mark."""
    return _followed(states)[0]


def standing(states: Sequence[tuple[float, str]]) -> int:
    """The count that still stands after those states (``rises``): a value above it rose by what
    lies above it; 0 where none is known."""
    return int(_followed(states)[1])


def just_begun(states: Sequence[tuple[float, str]], now: float) -> bool:
    """All that is known of the count is a 0 shorter than ``OPENING_ZERO_S``, or nothing: the
    plugin takes the count it comes to for its first one, not for a rise."""
    known = [(when, state) for when, state in states if state.replace(".", "", 1).isdigit()]
    if any(float(state) > 0 for _when, state in known):
        return False
    return not known or now - known[0][0] < OPENING_ZERO_S


def _followed(states: Sequence[tuple[float, str]]) -> tuple[list[tuple[float, float]], float]:
    known = []
    for when, state in states:
        with contextlib.suppress(ValueError):
            known.append((when, float(state)))
    found: list[tuple[float, float]] = []
    mark = stood = known[0][1] if known else 0.0
    for (_at, before), (at, after) in pairwise(known):
        if before > 0:
            stood = before
        if after <= before:
            continue
        rise = after - max(count for count in (before, mark, stood) if count <= after)
        if rise > 0:
            found.append((at, rise))
        mark = after
    if known and known[-1][1] > 0:
        stood = known[-1][1]
    return found, max(mark, stood)


async def count_rises(r: Run, days: float) -> list[tuple[float, float]]:
    """The counts' rises over the last ``days``, as recorded."""
    since = time.time() - days * DAY
    found: list[tuple[float, float]] = []
    for entity in (FAILED, LOSSES):
        found += [(at, rise) for at, rise in rises(await history(r, entity, since)) if at >= since]
    return sorted(found)


async def standing_count(r: Run, entity: str) -> int:
    """The count that still stands for the plugin, which follows it over the days it keeps. NOT
    RUN where the count is known for too short a time."""
    now = time.time()
    states = await history(r, entity, now - KEPT_DAYS * DAY)
    if just_begun(states, now):
        raise NotRun(f"{entity} is known for under an hour: its first rise would not count")
    return standing(states)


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
    alarm (more than 2 on either count in a day), and the page's card has the same counts
    (W29.8); the gateway's 0 after its own reset and a reset at the boiler count nothing; a rise
    after the reset counts again"""
    await counts_mapped(r)
    recent = await count_rises(r, 1)
    if recent:
        raise NotRun(
            f"the counts rose in the last 24 h ({recent}): the day's count would not start at none"
        )
    # A count read back up to where it stood before a reset is no rise (a gateway shows 0 for a
    # moment), so the first faults are counted from above the count that stands, whatever it is.
    failed, losses = await standing_count(r, FAILED), await standing_count(r, LOSSES)
    r.note(f"the counts that stand before: {failed} failed starts, {losses} flame losses")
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
    await r.sim("ignition_faults", failed_starts=failed + 2)
    await r.sim("ignition_faults", flame_losses=losses + 1)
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
    # W29.8: the same counts as the page's card shows them.
    answer = await r.ha.ws_cmd({"type": "vtherm_smart_boiler/gateway"})
    problems = ignition_problems(
        answer,
        {"failed_ignitions": 3, "flame_losses": 1},
        {"failed_ignitions": failed + 3, "flame_losses": losses + 1},
    )
    r.check(not problems, f"the card's counts: {problems or 'as set'}")
    await r.sim("reset_gateway")
    await r.ha.wait(GATEWAY_BACK_S)
    seen = await ignition(r)
    r.check(
        await r.s(FAILED) == str(failed + 3) and seen["value"] == COUNTER_LIMIT + 1,
        f"the gateway's 0 after its reset, then {failed + 3} again, counts nothing: {seen}",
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
# L29: the request's scenarios keep the plugin's own lines on a failure.
DIAGNOSIS_LINES.update({f.__name__: REQUEST_LOG for f in (Z1, Z2, Z3, Z4, Z5, Z6)})


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
