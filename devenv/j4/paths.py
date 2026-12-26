"""J4's scenarios on the relay path, the entity path and a stand-alone gateway (test instances
deployed with ``--config relay``, ``entity`` and ``standalone``; docs/en/testing/reports/README.md).

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/paths.py ID... — the same runner as
run.py (its clean state, its results file), with the commands to the relay and the entities
captured from Home Assistant's service calls as run.py captures the gateway's.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import sys
import time
from itertools import pairwise
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import CONTAINER, ssh
from options import REMOVE_CIRCUIT, VT_HELPER
from run import (
    _NO_PLUGIN_DELAY,
    DIAGNOSIS_LINES,
    LOWEST,
    SCENARIO_ROLES,
    SCENARIOS,
    TRACE,
    ZONES,
    NotRun,
    Run,
    _circuit_options,
    _handed_back,
    _latch_issue,
    _restore_control,
    _setpoint_rewrite,
    diagnosis_log,
    forget_control_memory,
    kept_through_save,
    main,
    page_slope,
    period_path,
)
from setup_instance import MIXING_ITEM, ensure_mixing_circuit, enter_mixing_curve
from vt_boiler import PROFILE_LOCKOUT_S, delay_hold, delay_start
from walk import options_shown, save_options

RELAY = "switch.boiler_sim_relay"
SETPOINT = "number.boiler_sim_flow_setpoint"
CH_SWITCH = "switch.boiler_sim_ch_enable"
EXTERNAL = "switch.boiler_sim_external_control"
# The relay rule judges no other state within its confirmation window (RELAY_CONFIRM_S, 120 s) of
# a send — a resend, a rewrite included — so an event comes this long after the last send, as in
# the in-process tests.
PAST_CONFIRM_S = 130


def _targets(data: dict[str, Any]) -> list[str]:
    target = data.get("entity_id") or []
    return [target] if isinstance(target, str) else list(target)


def relay_cmds(r: Run, since: float) -> list[bool]:
    """Every on/off the plugin sent the relay since ``since``."""
    return [
        service == "turn_on"
        for t, domain, service, data in r.ha.calls
        if t >= since
        and domain == "switch"
        and service in ("turn_on", "turn_off")
        and RELAY in _targets(data)
    ]


def relay_on_times(r: Run, since: float) -> list[float]:
    """The time, on the runner's clock, of every "on" the plugin sent the relay since ``since``."""
    return [
        t
        for t, domain, service, data in r.ha.calls
        if t >= since and domain == "switch" and service == "turn_on" and RELAY in _targets(data)
    ]


def entity_cmds(r: Run, since: float) -> list[tuple[str, object]]:
    """Every write to the setpoint entity, the heating switch and the external-control switch."""
    out: list[tuple[str, object]] = []
    for t, domain, service, data in r.ha.calls:
        if t < since:
            continue
        targets = _targets(data)
        if domain == "number" and service == "set_value" and SETPOINT in targets:
            out.append(("setpoint", float(data.get("value"))))
        elif domain == "switch" and service in ("turn_on", "turn_off"):
            if CH_SWITCH in targets:
                out.append(("ch", service == "turn_on"))
            elif EXTERNAL in targets:
                out.append(("external", service == "turn_on"))
    return out


# The menu item each form belongs to (I8): the control device opens the relay's or the entity's
# form; every other form is its own item.
ITEM_OF = {
    "control_entity": "control",
    "control_relay": "control",
    "control_relay_from_vt": "control",
    "circuit": "circuit_1",
}


async def options_walk(r: Run, answers: dict[str, Any], strict: bool = True) -> dict[str, Any]:
    """The plugin's options saved again with the given changes, by form (``control_relay``,
    ``control_entity``, ``control_behaviour``, ``circuit`` …): each form's item opened, answered
    with what it shows and the changes it asks (walk.py), then saved. Returns the last answer
    of the flow. ``strict``: a change no form asks, a form that refuses its answer, or a flow
    that does not save, raises — so a restore that did not happen (a hand-back still owed
    blocks changing how it is made) stops the scenario loudly instead of leaving the instance
    changed; a scenario whose point is the refusal passes ``strict=False`` and reads
    ``errors``."""
    changes = {key: value for form in answers.values() for key, value in form.items()}
    items = list(dict.fromkeys(ITEM_OF.get(form, form) for form in answers))
    required = [k for k, v in changes.items() if v is not None] if strict else []
    entry = await r.ha.entry("vtherm_smart_boiler")
    d = await save_options(
        r.ha.rest,
        entry["entry_id"],
        changes,
        items,
        required=required,
        strict=strict,
        note=r.note,
        page=r.ha.ws_cmd,  # I14.12: the curve's and the pace's numbers, the page's
    )
    if d.get("errors"):
        return d
    await asyncio.sleep(15)  # the entry reloads
    r.ent.update(await r.ha.entities())
    return d


async def rooms_call(r: Run, call: bool) -> None:
    """The rooms all calling (3 K below their setpoints) or all satisfied (setpoints lowered)."""
    for zone, target in ZONES:
        if call:
            await r.sim("set_room_temperature", zone=zone, temperature=target - 3.0)
            await r.ha.call(
                "climate", "set_temperature", entity_id=f"climate.{zone}", temperature=target
            )
        else:
            await r.ha.call(
                "climate", "set_temperature", entity_id=f"climate.{zone}", temperature=15.0
            )


async def relay_is(r: Run, on: bool) -> bool:
    return await r.s(RELAY) == ("on" if on else "off")


# --- the relay path (instance 6, --config relay) ----------------------------------------------


async def R1(r: Run):
    """the relay follows VT's zones: on at once, off once VT's "off" has held the plugin's hold in
    force — 2 minutes by default (I12.23, I17.1, I26.2) — or sooner, where the burner went out
    meanwhile (I26.1)"""
    t = time.time()
    await rooms_call(r, True)
    await r.switch(True)
    # VT acts on a call at its own cycle, up to several minutes: the relay is timed from the
    # valves, which VT opens and closes, not from the call (L9, J4 of 2026-10-14).
    opened = await r.ha.until(lambda: _any_valve(r), 420, 1)
    on = await r.ha.until(lambda: relay_is(r, True), 60, 1)
    r.check(
        opened is not None and on is not None,
        f"relay on with a valve open ({on and round(on)} s after it; the valve "
        f"{opened and round(opened)} s after the call)",
    )
    await rooms_call(r, False)
    closed = await r.ha.until(lambda: _no_valve(r), 420, 1)
    hold = await r.vt_off_hold()  # I26.2: the hold in force, not the default
    off = await r.ha.until(lambda: relay_is(r, False), hold + 60, 1)
    r.check(
        closed is not None and off is not None,
        f"relay off once the valves close ({off and round(off)} s after; the valves "
        f"{closed and round(closed)} s after the rooms were satisfied)",
    )
    await rooms_call(r, True)
    opened = await r.ha.until(lambda: _any_valve(r), 420, 1)
    on = await r.ha.until(lambda: relay_is(r, True), 60, 1)
    r.check(
        opened is not None and on is not None,
        f"relay on again with a valve open ({on and round(on)} s after it)",
    )
    r.note(f"relay commands: {relay_cmds(r, t)}")


async def _no_valve(r: Run) -> bool:
    return not await _any_valve(r)


async def R2(r: Run):
    """the relay restarts, seen unavailable: the command again at once, counted, no alarm"""
    # On for good first, as R9-R17 (J4 of 2026-11-18: switched on during a short VT pulse,
    # the relay was rightly off again at the restart, with nothing to send).
    await relay_on_under_control(r)
    await r.ha.wait(PAST_CONFIRM_S)
    t = time.time()
    await r.sim("relay_restart", reported=True)
    back = await r.ha.until(lambda: relay_is(r, True), 90, 1)
    r.check(back is not None, f"on again {back and round(back)} s after the restart")
    r.check(True in relay_cmds(r, t), f"sent again: {relay_cmds(r, t)}")
    r.check(await r.alarms_on() == [], f"alarms {await r.alarms_on()}")
    r.check(await r.s("control_state") != "handed_back", f"state {await r.s('control_state')}")


async def R3(r: Run):
    """the relay restarts unseen, found off while commanded on: the command again"""
    # On for good first, as R9-R17 (J4 of 2026-11-18: switched on during a short VT pulse,
    # the relay was rightly off again at the restart, with nothing to send).
    await relay_on_under_control(r)
    await r.ha.wait(PAST_CONFIRM_S)
    t = time.time()
    await r.sim("relay_restart", reported=False)
    back = await r.ha.until(lambda: relay_is(r, True), 90, 1)
    r.check(
        back is not None and True in relay_cmds(r, t),
        f"on again {back and round(back)} s after: {relay_cmds(r, t)}",
    )
    r.check(await r.s("control_state") != "handed_back", f"state {await r.s('control_state')}")


async def R4(r: Run):
    """the relay switched by an automation while available: written back once, then the plugin
    steps aside — from a fresh control memory, as the day's one answer an earlier run spent would
    leave none to make"""
    await _relay_aside(r)


async def _relay_aside(r: Run) -> None:
    """R4's steps, which R20 begins with: the relay switched twice, written back once, then left
    alone, the automation's "on" on it."""
    await fresh_control(r)
    await rooms_call(r, False)
    await r.switch(True)
    await r.ha.until(lambda: relay_is(r, False), 400, 1)
    # The start on the fresh memory counts as a trace of an outage for five minutes: a change in
    # it is a lost command, not another controller's.
    await r.ha.wait(TRACE)
    t = time.time()
    await r.sim("relay_switch", on=True)
    back = await r.ha.until(lambda: relay_is(r, False), 60, 1)
    r.check(
        back is not None, f"written back off {back and round(back)} s after: {relay_cmds(r, t)}"
    )
    await r.ha.wait(PAST_CONFIRM_S)
    t2 = time.time()
    await r.sim("relay_switch", on=True)
    aside = await r.ha.until(lambda: _control_state(r, "handed_back"), 60, 1)
    st = await r.st("control_state")
    r.note(
        f"after the second: {st['state']}, latched {st['attributes'].get('latched_by')}, commands {relay_cmds(r, t2)}, relay {await r.s(RELAY)}"
    )
    r.check(aside is not None, f"stepped aside {aside and round(aside)} s after the second")
    r.check(relay_cmds(r, t2) == [False], f"the rest state written once: {relay_cmds(r, t2)}")
    await r.sim("relay_switch", on=True)  # the automation again
    await r.ha.wait(120)
    r.check(relay_cmds(r, t2) == [False], "the relay left alone after the step aside")
    r.check(await relay_is(r, True), "the automation's value kept")


async def R20(r: Run):
    """the relay's step aside ended by the repair's button: the relay off again, the repair gone;
    the automation again: aside at once, no second answer that day, the repair back; the button
    once more, and the rooms' call switches the relay on"""
    await _relay_aside(r)
    t = time.time()
    answer = await _restore_control(r, await _latch_issue(r))
    r.check(answer == "create_entry", f"control restored from the repair: {answer}")
    off = await r.ha.until(lambda: relay_is(r, False), 60, 1)
    r.check(off is not None, f"no room calls: the relay off again: {relay_cmds(r, t)}")
    r.check(await _latch_issue(r) is None, "the repair is gone")
    st = await r.st("control_state")
    r.check(
        st["state"] != "handed_back" and st["attributes"].get("latched_by") == [],
        f"a new session: {st['state']}",
    )
    await r.ha.wait(PAST_CONFIRM_S)
    t = time.time()
    await r.sim("relay_switch", on=True)
    aside = await r.ha.until(lambda: _control_state(r, "handed_back"), 60, 1)
    r.check(aside is not None, f"the automation again: aside {aside and round(aside)} s after")
    await r.ha.wait(60)
    r.check(relay_cmds(r, t) == [False], f"the rest state alone written: {relay_cmds(r, t)}")
    r.check(await _latch_issue(r) is not None, "the repair is back")
    t = time.time()
    answer = await _restore_control(r, await _latch_issue(r))
    r.check(answer == "create_entry", f"control restored once more: {answer}")
    await relay_on_under_control(r)
    r.check(True in relay_cmds(r, t), f"the rooms call: the relay on: {relay_cmds(r, t)}")


async def _control_state(r: Run, state: str) -> bool:
    return await r.s("control_state") == state


async def R5(r: Run):
    """the relay loses its Wi-Fi for 8 min: nothing written meanwhile, an alarm after 5 min, the command again on return"""
    await rooms_call(r, True)
    await r.switch(True)
    await r.ha.until(lambda: relay_is(r, True), 120, 1)
    await r.ha.wait(30)
    t = time.time()
    await r.sim("relay_wifi_loss", minutes=8)
    await rooms_call(r, False)
    await r.ha.wait(240)
    r.check(await r.alarms_on() == [], f"no alarm in 4 min: {await r.alarms_on()}")
    await r.ha.wait(90)
    alarms = await r.alarms_on()
    r.check(bool(alarms), f"an alarm after 5 min: {alarms}")
    r.note(f"issues {[i['issue_id'] for i in await r.ha.issues()]}")
    r.check(
        await r.s("control_state") != "handed_back",
        f"not handed back: {await r.s('control_state')}",
    )
    await r.ha.wait(200)
    off = await r.ha.until(lambda: relay_is(r, False), 120, 1)
    r.check(off is not None, f"back: the command (off) at once — {relay_cmds(r, t)}")


async def R6(r: Run):
    """the plugin's own activation delay of 120 s on the relay path, gone since I12.8: R18 runs
    VT's"""
    raise NotRun(f"{_NO_PLUGIN_DELAY}; R18 runs VT's delay on the relay path")
    d = await options_walk(r, {"control_behaviour": {"activation_delay_s": 120}})
    r.note(f"options {d.get('type')} {d.get('errors')}")
    try:
        await rooms_call(r, False)
        await r.switch(True)
        await r.ha.until(lambda: relay_is(r, False), 400, 1)
        await r.ha.wait(20)
        await rooms_call(r, True)
        opened = await r.ha.until(lambda: _any_valve(r), 400, 1)
        t = time.time()
        on = await r.ha.until(lambda: relay_is(r, True), 300, 1)
        waited = None if on is None else round(time.time() - t)
        r.check(
            waited is not None and waited >= 115,
            f"the relay on {waited} s after the first valve opened ({opened and round(opened)} s after the call)",
        )
    finally:
        await r.switch(False)
        await r.ha.wait(10)
        await options_walk(r, {"control_behaviour": {"activation_delay_s": 0}})


async def _any_valve(r: Run) -> bool:
    return any([await r.s(f"switch.boiler_sim_{zone}_valve") == "on" for zone, _t in ZONES])


async def R7(r: Run):
    """a planned restart (the entry reloaded) while VT calls: the rest state at the stop, the last
    command again at once"""
    # L33 (J4 on qas 9924a54): the reload must fall while VT calls. Once the rooms call, VT's
    # valves may give a short pulse — they closed 51–57 s after the call on the bench — or none
    # until its next cycle, and the relay was never on before the reload. The relay is on for
    # good first, and on with VT calling just before the reload.
    await relay_on_under_control(r)
    calling = await r.s(VT_HELPER)
    on = await relay_is(r, True)
    r.check(
        calling == "on" and on,
        f"VT calling and the relay on before the reload: VT {calling}, relay {on}",
    )
    entry = await r.ha.entry("vtherm_smart_boiler")
    t = time.time()
    await r.ha.rest("POST", f"/api/config/config_entries/entry/{entry['entry_id']}/reload")
    await r.ha.wait(30)
    c = relay_cmds(r, t)
    r.check(c[:1] == [False] and True in c, f"off at the stop, then on again: {c}")
    r.check(await relay_is(r, True), "on")


async def R8(r: Run):
    """the relay path without the separate-contact tick: control blocked, nothing reaches the relay"""
    d = await options_walk(r, {"control_relay": {"relay_is_separate_contact": False}}, strict=False)
    if d.get("errors"):
        r.check(True, f"refused where it is entered: {d['errors']}")
    else:
        t = time.time()
        res = await r.switch(True, refusal_ok=True)
        await r.ha.wait(60)
        r.check(
            await r.s("control") == "off" and relay_cmds(r, t) == [],
            f"refused, nothing to the relay; {res}, blockers {await r.attr('control', 'blockers')}",
        )
    await options_walk(r, {"control_relay": {"relay_is_separate_contact": True}})


# --- the relay's own settings (instance 6, the simulator's relay_setup and set_lockout) --------

# condensing_small's restart lockout: ``vt_boiler.PROFILE_LOCKOUT_S`` (V7 puts it back too).


async def fresh_control(r: Run) -> None:
    """The plugin's control memory wiped — the day's one rewrite and the untraced restarts it
    keeps across sessions — so a scenario does not inherit an earlier one's (as for D5)."""
    if await r.s("control") == "on":
        await r.switch(False)
        await r.ha.wait(10)
    await r.ha.call(
        "j4_faults",
        "restart_with_stores",
        main={"monitoring_since": 0.0, "control": {}, "control_store": 1},
        control={},
    )
    await r.ha.wait(30)
    r.ent.update(await r.ha.entities())


async def relay_setup(r: Run, declared: dict[str, Any], **relay: Any) -> None:
    """The simulated relay given its own settings, and the plugin's relay options declaring
    ``declared``; the control memory fresh."""
    await r.sim("relay_setup", **relay)
    d = await options_walk(r, {"control_relay": declared})
    if d.get("errors"):
        raise RuntimeError(f"relay options not saved: {d['errors']}")
    await fresh_control(r)


async def relay_defaults(r: Run) -> None:
    """Back to instance 6's relay: no timer, off after a power cut, its state reported."""
    if await r.s("control") == "on":
        await r.switch(False)
        await r.ha.wait(10)
    await r.sim(
        "relay_setup",
        start_up="off",
        off_timer_min=0,
        timer_restarts_on_repeat=True,
        assumed_state=False,
    )
    await r.sim("set_lockout", seconds=PROFILE_LOCKOUT_S)
    await options_walk(
        r,
        {
            "control_relay": {
                "relay_power_on_state": "off",
                "relay_off_timer": "none",
                "relay_repeat_s": None,
            }
        },
    )


async def relay_offs(r: Run, since: float) -> int:
    """How often the relay went from on to off since ``since``, as the recorder kept it."""
    _s, h = await r.ha.rest("GET", period_path(RELAY, since, time.time() + 60))
    states = [x["state"] for x in (h[0] if h else [])]
    return sum(1 for a, b in pairwise(states) if a == "on" and b == "off")


async def relay_on_under_control(r: Run) -> None:
    await rooms_call(r, True)
    await r.switch(True)
    # VT opens the valves at its next cycle — up to its cycle length, 5 min — after the call;
    # a cycle that began before it may still give a short pulse. A whole cycle later the rooms,
    # 3 K below their setpoints, keep the valves open: the relay is on for good.
    for _ in range(2):
        on = await r.ha.until(lambda: relay_is(r, True), 400, 1)
        if on is None:
            raise RuntimeError("the relay did not come on under control")
        await r.ha.wait(330)
    if not await relay_is(r, True):
        raise RuntimeError("the relay did not stay on under control")


async def _issue(r: Run, key: str) -> dict[str, Any] | None:
    return next(
        (i for i in await r.ha.issues() if i["issue_id"].startswith(key)),
        None,
    )


async def R9(r: Run):
    """a declared 10-min switch-off timer that an "on" restarts (Tasmota): renewed, never lapses"""
    try:
        await relay_setup(
            r,
            {"relay_off_timer": "minutes", "relay_off_timer_min": 10},
            off_timer_min=10,
            timer_restarts_on_repeat=True,
        )
        await relay_on_under_control(r)
        t = time.time()
        await r.ha.wait(1800)
        c = relay_cmds(r, t)
        offs = await relay_offs(r, t)
        r.check(c.count(False) == 0 and c.count(True) >= 5, f"renewed, never off: {c}")
        r.check(offs == 0, f"its timer never lapsed ({offs} switch-offs)")
        r.check(await r.alarms_on() == [], f"alarms {await r.alarms_on()}")
        r.check(await r.s("control_state") == "heating", f"state {await r.s('control_state')}")
        r.check(await _issue(r, "relay_timer_seen") is None, "declared: nothing to ask")
    finally:
        await relay_defaults(r)


async def R10(r: Run):
    """a declared 11-min timer that runs from the first "on" (a Shelly's auto-off): each lapse
    answered at once, never counted. 11, not 10: a lapse at a multiple of the 5-min renewal
    comes with one, and the renewal hides it from Home Assistant (PB-25)"""
    try:
        await relay_setup(
            r,
            {"relay_off_timer": "minutes", "relay_off_timer_min": 11},
            off_timer_min=11,
            timer_restarts_on_repeat=False,
        )
        await relay_on_under_control(r)
        t = time.time()
        await r.ha.wait(1800)
        offs = await relay_offs(r, t)
        r.check(offs >= 2, f"its timer lapsed {offs} times in 30 min")
        r.check(await relay_is(r, True), "on, each lapse answered")
        r.check(await r.alarms_on() == [], f"alarms {await r.alarms_on()}")
        r.check(await r.s("control_state") == "heating", f"state {await r.s('control_state')}")
        r.note(f"commands {relay_cmds(r, t)}")
    finally:
        await relay_defaults(r)


async def R11(r: Run):
    """the timer declared "I don't know", the relay's own 10-min timer restarted by "on": kept on
    by the repeats; "off" not repeated"""
    try:
        await relay_setup(
            r, {"relay_off_timer": "unknown"}, off_timer_min=10, timer_restarts_on_repeat=True
        )
        await relay_on_under_control(r)
        t = time.time()
        await r.ha.wait(1800)
        offs = await relay_offs(r, t)
        times = [
            x
            for x, domain, service, data in r.ha.calls
            if x >= t and service == "turn_on" and RELAY in _targets(data)
        ]
        gaps = [round(b - a) for a, b in pairwise(times)]
        r.check(offs == 0, f"never lapsed ({offs} switch-offs); repeats {gaps} s apart")
        r.check(bool(gaps) and max(gaps) <= 310, "repeated at least every 5 min")
        await rooms_call(r, False)
        t2 = time.time()
        await r.ha.wait(1200)
        c = relay_cmds(r, t2)
        r.check(c.count(False) == 1 and c[-1:] == [False], f"off once, not repeated: {c}")
    finally:
        await relay_defaults(r)


async def R12(r: Run):
    """the relay's state after a power cut (seen 10 s unavailable): the command again where it
    differs, nothing where it matches"""
    try:
        for start_up, commanded, sent in (
            ("off", True, [True]),
            ("on", False, [False]),
            ("last", True, []),
            ("last", False, []),
        ):
            await relay_setup(r, {"relay_power_on_state": "unknown"}, start_up=start_up)
            await rooms_call(r, commanded)
            await r.switch(True)
            await r.ha.until(lambda c=commanded: relay_is(r, c), 400, 1)
            await r.ha.wait(PAST_CONFIRM_S)
            t = time.time()
            await r.sim("relay_restart", reported=True)
            await r.ha.wait(40)
            c = relay_cmds(r, t)
            r.check(
                c == sent and await relay_is(r, commanded),
                f"{start_up}, commanded {'on' if commanded else 'off'}: sent {c}, relay {await r.s(RELAY)}",
            )
            await r.switch(False)
            await r.ha.wait(10)
    finally:
        await relay_defaults(r)


async def R13(r: Run):
    """an optimistic relay entity (assumed_state): controlled without confirmation, the command
    repeated blindly, an unseen restart undone within the repeat"""
    try:
        await relay_setup(r, {}, assumed_state=True)
        await relay_on_under_control(r)
        await r.ha.wait(20)
        conf = await r.attr("control", "confirmation")
        check = await r.attr("control_state", "relay_check")
        r.check(
            conf == "controlled_without_confirmation" and check == "unverified",
            f"shown: {conf}, relay check {check}",
        )
        t = time.time()
        await r.sim("relay_restart", reported=False)
        back = await r.ha.until(lambda: relay_is(r, True), 330, 2)
        r.check(
            back is not None,
            f"the blind repeat put it back ({back and round(back)} s): {relay_cmds(r, t)}",
        )
        await rooms_call(r, False)
        t2 = time.time()
        hold = await r.vt_off_hold()  # I26.2: the hold in force
        await r.ha.wait(630 + hold)  # 660 s with the 30-s hold: VT, the hold, two repeats
        c = relay_cmds(r, t2)
        r.check(c[-3:] == [False, False, False], f'"off" repeated too: {c}')
        r.check(await r.s("alarm_outside_change") == "off", "no outside change")
    finally:
        await relay_defaults(r)


async def R14(r: Run):
    """a 20-min restart lockout against the 30-min proof of heat: the burner waits it out, no
    "boiler not responding" alarm"""
    try:
        await r.sim("set_lockout", seconds=1200)
        await fresh_control(r)
        await relay_on_under_control(r)
        fired = await r.ha.until(lambda: _flame(r, True), 600, 5)
        r.check(fired is not None, f"the burner fires under control ({fired and round(fired)} s)")
        await rooms_call(r, False)
        await r.ha.until(lambda: relay_is(r, False), 600, 2)
        await r.ha.until(lambda: _flame(r, False), 120, 2)
        await r.ha.wait(60)
        await rooms_call(r, True)
        await r.ha.until(lambda: relay_is(r, True), 600, 2)
        t = time.time()
        alarm_seen = False
        fired_after = None
        while time.time() - t < 1800:
            if fired_after is None and await _flame(r, True):
                fired_after = time.time() - t
            if await r.s("alarm_boiler_not_responding") == "on":
                alarm_seen = True
            await r.ha.wait(10)
        r.check(
            fired_after is not None,
            f"fired {fired_after and round(fired_after / 60, 1)} min after the relay",
        )
        r.check(not alarm_seen, "no 'boiler not responding' within the 30 min")
        r.check(
            await r.attr("control_state", "boiler_heats") == "heats",
            f"boiler heats: {await r.attr('control_state', 'boiler_heats')}",
        )
    finally:
        await relay_defaults(r)


async def _flame(r: Run, on: bool) -> bool:
    return await r.s("binary_sensor.boiler_sim_flame") == ("on" if on else "off")


async def R15(r: Run):
    """an "inching" relay switching itself off 2 min after each "on", the timer "I don't know":
    each counted, the fourth steps aside, the latch issue names it"""
    try:
        await relay_setup(
            r,
            {"relay_off_timer": "unknown", "relay_rest_state": "off"},
            off_timer_min=2,
            timer_restarts_on_repeat=False,
        )
        # Not relay_on_under_control: this relay never stays on — it is the point.
        await rooms_call(r, True)
        await r.switch(True)
        on = await r.ha.until(lambda: relay_is(r, True), 400, 1)
        r.check(on is not None, f"the relay on under control ({on and round(on)} s)")
        aside = await r.ha.until(lambda: _control_state(r, "handed_back"), 1500, 5)
        r.check(
            aside is not None, f"stepped aside {aside and round(aside / 60, 1)} min into control"
        )
        await r.ha.wait(30)
        found = await _issue(r, "control_latched")
        r.check(
            found is not None
            and found.get("translation_key") == "control_latched_relay_short_timer_off"
            and (found.get("translation_placeholders") or {}).get("minutes") == "2",
            f"the latch issue: {found and (found.get('translation_key'), found.get('translation_placeholders'))}",
        )
        t = time.time()
        await r.ha.wait(600)
        r.check(relay_cmds(r, t) == [], f"left alone: {relay_cmds(r, t)}")
    finally:
        await relay_defaults(r)


async def R16(r: Run):
    """an undeclared 11-min timer that runs from the first "on": recognised at its second lapse,
    heating goes on, a warning asks to declare it"""
    try:
        await relay_setup(
            r, {"relay_off_timer": "unknown"}, off_timer_min=11, timer_restarts_on_repeat=False
        )
        await relay_on_under_control(r)
        t = time.time()
        found = None
        while time.time() - t < 2700 and found is None:
            await r.ha.wait(60)
            found = await _issue(r, "relay_timer_seen")
        offs = await relay_offs(r, t)
        r.check(
            found is not None
            and found.get("severity") == "warning"
            and (found.get("translation_placeholders") or {}).get("minutes") == "11",
            f"recognised after {offs} lapses: {found and (found.get('severity'), found.get('translation_placeholders'))}",
        )
        await r.ha.wait(900)
        r.check(
            await r.s("control_state") == "heating",
            f"heating goes on: {await r.s('control_state')}",
        )
        r.check(await r.s("alarm_outside_change") == "off", "no outside change")
    finally:
        await relay_defaults(r)


async def R17(r: Run):
    """every zone unknown on the relay path with the own-room-controller tick: the rest state
    "on" hands the boiler back to its own controller, "off" switches heating off"""
    try:
        for rest, back in (("on", True), ("off", False)):
            await relay_setup(r, {"relay_rest_state": rest, "own_room_controller": True})
            await relay_on_under_control(r)
            entries = await _zones_unknown(r, 11.5)
            st = await r.st("control_state")
            issue = await _issue(r, "no_zone_known")
            r.check(
                st["state"] == ("handed_back" if back else "idle")
                and await relay_is(r, back)
                and issue is not None
                and issue.get("translation_key")
                == ("no_zone_known_handed_back" if back else "no_zone_known_off"),
                f"rest {rest}: {st['state']}, relay {await r.s(RELAY)}, issue {issue and issue.get('translation_key')}",
            )
            await _zones_back(r, entries)
            await r.switch(False)
            await r.ha.wait(10)
    finally:
        await options_walk(
            r, {"control_relay": {"relay_rest_state": "off", "own_room_controller": False}}
        )
        await relay_defaults(r)


async def R18(r: Run):
    """VT's own activation delay of 120 s on the relay path (I12.8), the plugin not heating: the
    rooms calling wait it, the relay off while VT waits, then on — V3 on the gateway
    (``vt_boiler.py`` ``delay_start``; L58, J4 on qas 67dc3dee: R18 ran the plugin's own delay,
    gone since I12.8)"""
    await delay_start(r, lambda t: relay_on_times(r, t))


async def R19(r: Run):
    """VT's activation delay while the plugin heats, on the relay path (I23): VT's "off" at a
    cycle's boundary, then its wait of 120 s once the rooms call again — the relay held on through
    both, never off between, the reason ``activation_delay_held``, "Heat call" on, the journal's
    hold; then VT's "on", awaited through VT's fresh delays up to the cap (W47). Put back: VT's
    threshold as it was, its delay 0 (``vt_boiler.py`` ``delay_hold``, V6's on the gateway)"""
    await delay_hold(r, lambda t: [on for on in relay_cmds(r, t) if not on])


# --- the entity path (instance 7, --config entity) ---------------------------------------------


async def N1(r: Run):
    """a held device restarts (out of reach 20 s, its values lost): sent again once back, no alarm"""
    await rooms_call(r, True)
    await r.switch(True)
    await r.ha.wait(120)
    t = time.time()
    await r.sim("restart_device", seconds=20)
    await r.ha.wait(60)
    c = entity_cmds(r, t)
    r.check(
        any(k == "setpoint" for k, _v in c) and any(k == "ch" for k, _v in c),
        f"setpoint and heating switch sent again: {c}",
    )
    r.check(
        [a for a in await r.alarms_on() if a in ("alarm_outside_change", "alarm_write_ignored")]
        == [],
        f"alarms {await r.alarms_on()}",
    )
    r.check(await r.s("control_state") != "handed_back", f"state {await r.s('control_state')}")


async def N2(r: Run):
    """the device restarting at a hand-back (its entities away 90 s): shown failed, kept, made once it is back"""
    await rooms_call(r, True)
    await r.switch(True)
    await r.ha.wait(120)
    await r.sim("restart_device", seconds=90)
    await r.ha.wait(5)
    t = time.time()
    await r.switch(False)
    await r.ha.wait(10)
    r.check(
        await r.s("alarm_hand_back_failed") == "on",
        "hand-back failed alarm while the device is away",
    )
    made = await r.ha.until(lambda: _handed(r, t), 240, 5)
    c = entity_cmds(r, t)
    r.check(made is not None, f"the hand-back made once back: {c}")
    # A held device on its own control reads back the boiler's own value, not the hand-back
    # value: judged at the retry checks after the write, two a minute apart (the K4 question in
    # the in-process test), and the alarm clears then.
    await r.ha.wait(150)
    r.note(f"confirmation {await r.attr('control_state', 'hand_back_confirmation')}")
    r.check(await r.s("alarm_hand_back_failed") == "off", "alarm cleared after the retry checks")


async def _handed(r: Run, since: float) -> bool:
    return ("setpoint", 0.0) in entity_cmds(r, since)


async def N6(r: Run):
    """the setpoint entity alone away at a hand-back, the device holding its value (the
    in-process test's case): shown failed, kept, the lowest and the hand-back value once it is back"""
    await rooms_call(r, True)
    await r.switch(True)
    await r.ha.wait(120)
    await r.sim("fail_signal", signal="flow_setpoint")
    await r.ha.wait(5)
    t = time.time()
    await r.switch(False)
    await r.ha.wait(10)
    r.check(
        await r.s("alarm_hand_back_failed") == "on",
        "hand-back failed alarm while the entity is away",
    )
    await r.ha.wait(120)
    r.check(("setpoint", 0.0) not in entity_cmds(r, t), "nothing written to it meanwhile")
    await r.sim("fail_signal", signal="flow_setpoint", failed=False)
    t2 = time.time()
    await r.ha.wait(80)
    sp = [v for k, v in entity_cmds(r, t2) if k == "setpoint"]
    r.check(sp[-1:] == [0.0], f"the hand-back made once back: {entity_cmds(r, t2)}")
    await r.ha.wait(130)
    r.note(
        f"after the retry checks: alarm {await r.s('alarm_hand_back_failed')}, confirmation {await r.attr('control_state', 'hand_back_confirmation')}"
    )
    r.check(await r.s("alarm_hand_back_failed") == "off", "alarm cleared")


async def N7(r: Run):
    """a switch that enables external control as the hand-back: on with control, off at the
    hand-back, on again with control"""
    try:
        d = await options_walk(
            r,
            {
                "control_entity": {
                    "hand_back": "switch",
                    "hand_back_entity": EXTERNAL,
                    "hand_back_entity_write_type": "held",
                }
            },
        )
        if d.get("errors"):
            raise RuntimeError(f"options not saved: {d['errors']}")
        await rooms_call(r, True)
        t = time.time()
        await r.switch(True)
        on = await r.ha.until(lambda: _is(r, EXTERNAL, "on"), 90, 1)
        r.check(on is not None, f"external control on with control ({on and round(on)} s)")
        await r.ha.wait(30)
        await r.switch(False)
        off = await r.ha.until(lambda: _is(r, EXTERNAL, "off"), 60, 1)
        r.check(off is not None, f"off at the hand-back ({off and round(off)} s)")
        await r.ha.wait(30)
        r.check(await r.s("alarm_hand_back_failed") == "off", "the hand-back confirmed")
        r.note(f"writes {entity_cmds(r, t)}")
        await r.switch(True)
        again = await r.ha.until(lambda: _is(r, EXTERNAL, "on"), 60, 1)
        r.check(again is not None, f"on again with control ({again and round(again)} s)")
    finally:
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        await options_walk(r, {"control_entity": {"hand_back": "value", "hand_back_value": 0}})
        await r.ha.call("switch", "turn_on", entity_id=EXTERNAL)


async def _is(r: Run, entity_id: str, state: str) -> bool:
    return await r.s(entity_id) == state


async def N8(r: Run):
    """a timeout hand-back on an expiring setpoint: the lowest, then nothing — the device's own
    timeout releases it; a device that keeps the value after all: the alarm"""
    try:
        await r.sim("set_write_type", write_type="expiring")
        d = await options_walk(
            r,
            {"control_entity": {"write_type": "expiring", "hand_back": "timeout"}},
        )
        if d.get("errors"):
            raise RuntimeError(f"options not saved: {d['errors']}")
        await rooms_call(r, True)
        await r.switch(True)
        await r.ha.wait(120)
        t = time.time()
        await r.ha.wait(60)
        kept = [v for k, v in entity_cmds(r, t) if k == "setpoint"]
        r.check(len(kept) >= 1, f"kept alive while controlling: {kept}")
        t = time.time()
        await r.switch(False)
        await r.ha.wait(300)
        sp = [v for k, v in entity_cmds(r, t) if k == "setpoint"]
        r.check(sp == [20.0], f"the lowest, then nothing: {sp}")
        r.check(await r.s("alarm_hand_back_failed") == "off", "released by its timeout: no alarm")
        r.note(f"control state {await r.s('control_state')}")
        # The device keeps the value after all (declared expiring, held in fact).
        await r.sim("set_write_type", write_type="held")
        await r.switch(True)
        await r.ha.wait(120)
        t = time.time()
        await r.switch(False)
        alarm = await r.ha.until(lambda: _is(r, "alarm_hand_back_failed", "on"), 420, 5)
        r.check(
            alarm is not None and 200 <= alarm <= 330,
            f"not released: the alarm {alarm and round(alarm)} s after the hand-back (its timeout + 3 min)",
        )
        sp = [v for k, v in entity_cmds(r, t) if k == "setpoint"]
        r.check(sp == [20.0], f"nothing written again: {sp}")
    finally:
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        # The second part leaves a hand-back owed (the device kept the value), and an owed
        # hand-back blocks changing how it is made: the device lets the value lapse as declared,
        # the plugin sees the release, and only then are the base options put back.
        await r.sim("set_write_type", write_type="expiring")
        # The value the device holds was taken as held: the new write type does not make it
        # lapse. The boiler drops the override, as an expiring device would at its timeout.
        await r.sim("drop_override")
        restore = {
            "control_entity": {"write_type": "held", "hand_back": "value", "hand_back_value": 0}
        }
        t = time.time()
        while True:  # the owed hand-back settles within minutes; until then the form refuses
            try:
                await options_walk(r, restore)
                break
            except RuntimeError as err:
                if "hand_back_pending" not in str(err) or time.time() - t > 1200:
                    raise
                await r.ha.wait(60)
        r.note(
            f"the base restored {round(time.time() - t)} s after the owed hand-back began to settle"
        )
        await r.sim("set_write_type", write_type="held")


# --- T9: the entity instance as a device file describes its device ------------------------------
#
# A mode of the entity instance, not an instance of its own: the simulator follows one of the
# plugin's device files in place (``boiler_sim.set_device``), and the entry is set up for that
# device through the same forms (the options' "Boiler connection", "Boiler interface" and the
# control device). Each scenario puts the instance's base back at its end, also when it stops
# half-way (``_back_to_base``).

EMS_ESP_FILE = "ems_esp"  # the plugin's device_templates/ems_esp.yaml
ESPHOME_FILE = "esphome_opentherm"  # the plugin's device_templates/esphome_opentherm.yaml
# What the ESPHome-like device starts from after a restart: its user's own setting (the user
# guide's sample sets one), which no file holds — any value the plugin would not write.
ESPHOME_INITIAL = 15.0
READ_BACK = "sensor.boiler_sim_ch_setpoint"
CH_ACTIVE = "binary_sensor.boiler_sim_ch_active"
FLAME = "binary_sensor.boiler_sim_flame"
# The entity instance's base, as setup_instance.py makes it (connection "another entity").
BASE_ENTITY = {
    "connection": {"connection": "other_entity"},
    "interface": {},
    "control_entity": {
        "write_type": "held",
        "ch_entity": CH_SWITCH,
        "ch_write_type": "held",
        "hand_back": "value",
        "hand_back_value": 0,
        "hand_back_value_effect": "own_control",
        "own_room_controller": False,
    },
}
SETTLE_LIMIT_S = 1200  # an owed hand-back settles within minutes; until then the form refuses


def setpoint_writes(r: Run, since: float) -> list[tuple[float, float]]:
    """Every write to the setpoint entity since ``since``, with its time."""
    return [
        (t, float(data.get("value")))
        for t, domain, service, data in r.ha.calls
        if t >= since
        and domain == "number"
        and service == "set_value"
        and SETPOINT in _targets(data)
    ]


def _longest_gap(times: list[float], until: float) -> float | None:
    """The longest time without a write, from the first one to ``until``."""
    if not times:
        return None
    return max(b - a for a, b in pairwise([*times, until]))


async def _device_file(r: Run, device: str, **data: Any) -> dict[str, Any]:
    """The simulator's device as the plugin's file ``device`` describes it, and what its
    setpoint entity then shows of it; not run where the simulator cannot follow the file."""
    res = await r.sim("set_device", device=device, **data)
    shown = (await r.st(SETPOINT))["attributes"]
    if (isinstance(res, dict) and "error" in res) or shown.get("device") != device:
        raise NotRun(f"the simulator does not follow {device}.yaml: {res}, shows {shown}")
    r.note(f"the simulator follows {device}.yaml: {shown}")
    return shown


async def _connected_as(r: Run, connection: str, control: dict[str, Any]) -> None:
    """The entry set up for ``connection`` through its forms: "Boiler connection", "Boiler
    interface" with what it shows, and the control device with ``control`` — a write type the
    connection fixes is not asked there, and the device's wins over the one stored."""
    d = await options_walk(
        r,
        {"connection": {"connection": connection}, "interface": {}, "control_entity": control},
    )
    if d.get("errors"):
        raise RuntimeError(f"options not saved: {d['errors']}")
    entry = await r.ha.entry("vtherm_smart_boiler")
    r.note(f"the entry set up as {connection}: {entry.get('state')}")


async def _back_to_base(r: Run) -> None:
    """The instance's base again: control off, the entry back on "another entity" with the base's
    answers — once an owed hand-back has settled, which until then blocks the change (N8) —,
    then the simulator's own device."""
    try:
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        t = time.time()
        while True:
            try:
                await options_walk(r, BASE_ENTITY)
                break
            except RuntimeError as err:
                if "hand_back_pending" not in str(err) or time.time() - t > SETTLE_LIMIT_S:
                    raise
                await r.ha.wait(60)
        r.note(f"the base restored {round(time.time() - t)} s after the scenario")
    finally:
        await r.sim("set_device")


async def _lapsed_within(r: Run, seconds: float) -> float | None:
    """Seconds until the simulator's override is no longer in force; ``None`` if it holds."""
    return await r.ha.until(lambda: _no_override(r), seconds, 2)


async def _no_override(r: Run) -> bool:
    return not await r.override()


async def _watch(r: Run, seconds: float) -> dict[str, int]:
    """The simulator watched every 5 s for ``seconds``: how often its override was not in force,
    the boiler asked for heat, and its flame burnt."""
    seen = {"no_override": 0, "heating": 0, "flame": 0, "looks": 0}
    start = time.time()
    while time.time() - start < seconds:
        seen["looks"] += 1
        seen["no_override"] += not await r.override()
        seen["heating"] += await r.s(CH_ACTIVE) == "on"
        seen["flame"] += await r.s(FLAME) == "on"
        await r.ha.wait(5)
    return seen


async def _written(r: Run, since: float, value: float) -> bool:
    return any(v == value for _t, v in setpoint_writes(r, since))


async def N9(r: Run):
    """EMS-ESP's lapsing setpoint (T9): the simulator follows ems_esp.yaml — the setpoint lapses
    at the file's time, "off" is its setpoint 0 — and the entry is set up as EMS-ESP through the
    forms, no heating switch, the hand-back by timeout. Control keeps the setpoint alive (no
    lapse while it holds it), writes "off" as 0 and repeats it while VT asks for no heat, and
    hands back by letting the setpoint lapse within the file's time"""
    try:
        shown = await _device_file(r, EMS_ESP_FILE)
        lapse, off = float(shown["expires_after_s"]), float(shown["off_setpoint"])
        # The base's "held" setpoint gives way to the expiring type EMS-ESP's file fixes.
        await _connected_as(r, "ems_esp", {"ch_entity": None, "hand_back": "timeout"})
        await rooms_call(r, True)
        t_on = time.time()
        await r.switch(True)
        taken = await r.ha.until(r.override, 180, 2)
        r.check(taken is not None, f"the setpoint taken ({taken and round(taken)} s)")
        await r.ha.wait(60)
        t = time.time()
        seen = await _watch(r, 300)
        writes = [w for w, _v in setpoint_writes(r, t)]
        gap = _longest_gap(writes, time.time())
        r.check(
            seen["no_override"] == 0 and gap is not None and gap < lapse,
            f"kept alive while control holds it: {len(writes)} writes in 5 min, the longest "
            f"gap {gap and round(gap)} s, the file's lapse {lapse:g} s; not in force at "
            f"{seen['no_override']} of {seen['looks']} looks",
        )
        await rooms_call(r, False)
        t = time.time()
        hold = await r.vt_off_hold()  # I26.2: the hold in force
        got = await r.ha.until(lambda: _written(r, t, off), hold + 600, 5)
        r.check(
            got is not None,
            f'"off" written as {off:g} once VT asks for no heat ({got and round(got)} s)',
        )
        await r.ha.wait(30)
        t = time.time()
        seen = await _watch(r, 300)
        values = [v for _w, v in setpoint_writes(r, t)]
        gap = _longest_gap([w for w, _v in setpoint_writes(r, t)], time.time())
        r.check(
            set(values) == {off} and gap is not None and gap < lapse,
            f'"off" repeated as {off:g}, never lapsing: {len(values)} writes {sorted(set(values))} in 5 min, the longest gap {gap and round(gap)} s',
        )
        r.check(
            seen["no_override"] == 0 and seen["heating"] == 0 and seen["flame"] == 0,
            f"no heat while it is repeated: {seen}, the read-back {await r.s(READ_BACK)}",
        )
        r.check(
            not [c for c in entity_cmds(r, t_on) if c[0] == "ch"],
            f"no heating switch written: {[c for c in entity_cmds(r, t_on) if c[0] == 'ch']}",
        )
        t = time.time()
        await r.switch(False)
        t_off = time.time()
        lapsed = await _lapsed_within(r, lapse + 90)
        gone = None if lapsed is None else t_off + lapsed
        sp = setpoint_writes(r, t)
        values = [v for _w, v in sp]
        # A keep-alive may still go out while the switch-off is saved: the hand-back's own write
        # is the lowest, once, and the last.
        lowest_at = next((w for w, v in sp if v == LOWEST), None)
        r.check(
            values[-1:] == [LOWEST]
            and values.count(LOWEST) == 1
            and gone is not None
            and lowest_at is not None
            and gone - lowest_at <= lapse + 20,
            f"handed back by the lapse: {values} since the switch-off, the override gone {gone and lowest_at and round(gone - lowest_at)} s after the lowest (the file's {lapse:g} s)",
        )
        await r.ha.wait(240)
        r.check(
            [v for _w, v in setpoint_writes(r, t)] == values,
            f"nothing written after: {[v for _w, v in setpoint_writes(r, t)]}",
        )
        r.check(
            await r.s("alarm_hand_back_failed") == "off" and not await r.override(),
            f"released, no alarm: control state {await r.s('control_state')}",
        )
    finally:
        await _back_to_base(r)


async def _ch_written(r: Run, since: float, on: bool) -> bool:
    return ("ch", on) in entity_cmds(r, since)


# L41 (J4 on qas 69ece67): where a hand-back stands once it no longer waits — confirmed by a
# separate read-back, or unverified where the written entity is its own read-back, as on the
# simulator's entity path (``core/hand_back.py``, ``CheckSource.SELF``): N10 never asks that it
# is confirmed.
HAND_BACK_SETTLED = frozenset({"confirmed", "unverified"})


def hand_back_settled(confirmation: object) -> bool:
    """Whether the control state's ``hand_back_confirmation`` shows the hand-back made and no
    longer waiting on the entity path — not waiting, not failing, not taken by another."""
    return confirmation in HAND_BACK_SETTLED


async def _back(r: Run, entity_id: str) -> bool:
    return await r.s(entity_id) not in (None, "unavailable")


async def N10(r: Run):
    """ESPHome's held setpoint (T9): the simulator follows esphome_opentherm.yaml — the setpoint
    and the heating switch held until the device restarts, then back at its initial value — and
    the entry is set up as ESPHome through the forms, its safe start ticked, the hand-back by
    value. After the device's restart control writes its setpoint again — no alarm —, "off" goes
    by the heating switch and never as 0 while control holds the boiler, and it is handed back
    by value with no alarm — shown unverified, as one entity, written and read back, cannot
    confirm it (L41)"""
    try:
        await _device_file(r, ESPHOME_FILE, initial_setpoint=ESPHOME_INITIAL)
        await _connected_as(r, "esphome", {"esphome_safe_start": True})
        await rooms_call(r, True)
        t_on = time.time()
        await r.switch(True)
        taken = await r.ha.until(r.override, 180, 2)
        r.check(taken is not None, f"the setpoint taken ({taken and round(taken)} s)")
        await r.ha.wait(120)
        t = time.time()
        await r.sim("restart_device", seconds=20)
        back = await r.ha.until(lambda: _back(r, SETPOINT), 90, 1)
        t_back = time.time()
        r.note(f"the device back {back and round(back)} s after its restart: {await r.s(SETPOINT)}")
        await r.ha.wait(60)
        c = entity_cmds(r, t_back - 2)
        sp = setpoint_writes(r, t_back - 2)
        r.check(
            back is not None
            and any(k == "setpoint" for k, _v in c)
            and any(k == "ch" for k, _v in c),
            f"setpoint and heating switch written again once it is back: {c}",
        )
        read_back = await r.s(READ_BACK)
        r.check(
            bool(sp)
            and read_back not in (None, "unknown", "unavailable")
            and float(read_back) == sp[-1][1] != ESPHOME_INITIAL,
            f"the plugin's {sp[-1][1] if sp else None} in force again, not the device's initial {ESPHOME_INITIAL:g}: the read-back {read_back}",
        )
        r.check(
            [a for a in await r.alarms_on() if a in ("alarm_outside_change", "alarm_write_ignored")]
            == [],
            f"alarms {await r.alarms_on()}",
        )
        r.check(await r.s("control_state") != "handed_back", f"state {await r.s('control_state')}")
        r.note(f"writes since the restart: {entity_cmds(r, t)}")
        await rooms_call(r, False)
        hold = await r.vt_off_hold()  # I26.2: the hold in force
        off = await r.ha.until(lambda: _ch_written(r, t_on, False), hold + 600, 5)
        await r.ha.wait(60)
        r.check(
            off is not None and ("setpoint", 0.0) not in entity_cmds(r, t_on),
            f'"off" by the heating switch ({off and round(off)} s), never 0 while control holds the boiler: {sorted({v for k, v in entity_cmds(r, t_on) if k == "setpoint"})}',
        )
        t = time.time()
        await r.switch(False)
        handed = await r.ha.until(lambda: _handed(r, t), 60, 1)
        await r.ha.wait(150)  # judged at the retry checks after the write (N2)
        r.check(
            handed is not None and not await r.override(),
            f"handed back by value: {entity_cmds(r, t)}, the override {'in force' if await r.override() else 'released'}",
        )
        shown = await r.attr("control_state", "hand_back_confirmation")
        r.check(
            await r.s("alarm_hand_back_failed") == "off" and hand_back_settled(shown),
            f"no hand-back alarm, the hand-back no longer waiting: {shown} (on one entity "
            "unverified, by design: L41)",
        )
    finally:
        await _back_to_base(r)


async def first_circuit_rooms(r: Run) -> set[str] | None:
    """The rooms the first circuit's form lists — ``None`` where it is the only circuit and takes
    every room (I12.11), so its form asks none."""
    entry = await r.ha.entry("vtherm_smart_boiler")
    shown = await options_shown(r.ha.rest, entry["entry_id"], ITEM_OF["circuit"])
    rooms = (shown or {}).get("zones")
    return None if rooms is None else {str(room) for room in rooms}


async def U1(r: Run, outdoor: float = -5.0, emitters: tuple[str, ...] = ("underfloor",) * 3):
    """underfloor heating on an unmixed loop, the circuit's maximum 40 °C below what the curve
    asks at −5 °C: every setpoint held at the maximum, said so; the measured flow over it by
    the boiler's stop hysteresis at most; the too-hot alarm (45 °C, pre-filled) stays off — the
    curve's outdoor mean starting at the scenario's temperature"""
    # I28: on the entity instance the living room is the floor's, behind its mixing valve, on a
    # circuit of its own — the first circuit's list offers only the rooms it feeds.
    own = await first_circuit_rooms(r)
    underfloor = [
        f"climate.{zone}"
        for (zone, _t), e in zip(ZONES, emitters, strict=True)
        if e == "underfloor" and (own is None or f"climate.{zone}" in own)
    ]
    if own is not None:
        r.note(f"the first circuit's rooms {sorted(own)}: underfloor {underfloor}")
    try:
        # The circuit lists its underfloor rooms (I8 F2); the only circuit's list offers every
        # room VT counts for its central boiler (I12.11).
        await options_walk(r, {"circuit": {"max_flow": 40, "underfloor": underfloor}})
        await r.sim("set_outdoor", temperature=outdoor)
        # L32 (J4 on qas 9924a54): the curve follows the lower of the outdoor temperature and its
        # mean, kept across reloads (I12.22) and over 12 h for an underfloor circuit (I13.8): U2
        # at +5 °C after U1 at −5 °C still read 2.0–2.4 °C, and the water rightly stopped at the
        # maximum. The control memory is forgotten with the outdoor temperature already set, so
        # the mean starts there, whatever ran before.
        await forget_control_memory(r)
        await rooms_call(r, True)
        await r.switch(True)
        t = time.time()
        flows: list[float] = []
        capped = False
        while time.time() - t < 6000:  # 100 min
            await r.ha.wait(300)
            flow = await r.s("sensor.boiler_sim_flow")
            with contextlib.suppress(TypeError, ValueError):
                flows.append(float(flow))
            capped = capped or "limit_circuit_max" in (
                await r.attr("control_state", "reasons") or []
            )
        sp = [v for k, v in entity_cmds(r, t) if k == "setpoint"]
        alarm = await r.st("alarm_circuit_too_hot")
        mean = await r.attr("curve_outdoor", "mean")
        r.check(
            isinstance(mean, int | float) and abs(mean - outdoor) <= 0.5,
            f"the curve's outdoor mean at the scenario's {outdoor} °C: {mean}",
        )
        r.check(
            bool(sp) and max(sp) <= 40.0,
            f"setpoints within the maximum: max {max(sp, default=None)}",
        )
        r.check(capped is (outdoor < 0), f"the maximum said so: {capped}")
        r.check(
            bool(flows) and max(flows) <= 45.0,
            f"measured flow at most 45: max {max(flows, default=None)}",
        )
        r.check(
            alarm["state"] == "off"
            and alarm["attributes"].get("limit") == 45.0
            and alarm["attributes"].get("reason") is None,
            f"too-hot alarm off, judged: {alarm['state']}, limit {alarm['attributes'].get('limit')}, reason {alarm['attributes'].get('reason')}",
        )
    finally:
        if await r.s("control") == "on":
            await r.switch(False)
            await r.ha.wait(10)
        await r.sim("set_outdoor", temperature=3.0)
        await options_walk(
            r,
            {
                # Without a maximum the circuit keeps no too-hot alarm (I15.4: "Faults and
                # safety" asks it).
                "circuit": {"max_flow": None, "underfloor": []}
            },
        )


async def U2(r: Run):
    """underfloor sharing the unmixed loop with a radiator at +5 °C: the curve below the
    maximum, nothing held back; the flow and the alarm as in U1"""
    await U1(r, outdoor=5.0, emitters=("underfloor", "underfloor", "radiator"))


async def N3(r: Run):
    """a setpoint the boiler stores, or might (persistent, unknown): control never writes it"""
    for write_type in ("persistent", "unknown"):
        d = await options_walk(r, {"control_entity": {"write_type": write_type}}, strict=False)
        if d.get("errors"):
            r.check(True, f"{write_type}: refused where it is entered: {d['errors']}")
            continue
        t = time.time()
        res = await r.switch(True, refusal_ok=True)
        await r.ha.wait(60)
        r.check(
            await r.s("control") == "off"
            and not [c for c in entity_cmds(r, t) if c[0] == "setpoint"],
            f"{write_type}: refused, never written; {res}, blockers {await r.attr('control', 'blockers')}",
        )
    await options_walk(r, {"control_entity": {"write_type": "held"}})


async def N4(r: Run):
    """without a heating switch control is refused (a low setpoint is not "off")"""
    d = await options_walk(
        r, {"control_entity": {"ch_entity": None, "ch_write_type": "unknown"}}, strict=False
    )
    if d.get("errors"):
        r.check(True, f"refused where it is entered: {d['errors']}")
    else:
        t = time.time()
        res = await r.switch(True, refusal_ok=True)
        await r.ha.wait(60)
        r.check(
            await r.s("control") == "off" and entity_cmds(r, t) == [],
            f"refused, nothing written; {res}, blockers {await r.attr('control', 'blockers')}",
        )
    await options_walk(r, {"control_entity": {"ch_entity": CH_SWITCH, "ch_write_type": "held"}})


async def _zones_unknown(r: Run, minutes: float) -> list[dict[str, Any]]:
    entries = [await r.ha.entry("versatile_thermostat", z) for z, _t in ZONES]
    for e in entries:
        await r.ha.ws_cmd(
            {"type": "config_entries/disable", "entry_id": e["entry_id"], "disabled_by": "user"}
        )
    await r.ha.wait(minutes * 60)
    return entries


async def _zones_back(r: Run, entries: list[dict[str, Any]]) -> None:
    for e in entries:
        await r.ha.ws_cmd(
            {"type": "config_entries/disable", "entry_id": e["entry_id"], "disabled_by": None}
        )
    await r.ha.wait(45)
    await r.zones()


async def N5(r: Run):
    """every zone unknown on the entity path, with and without the own-room-controller tick"""
    for tick in (True, False):
        await options_walk(r, {"control_entity": {"own_room_controller": tick}})
        await rooms_call(r, True)
        await r.switch(True)
        await r.ha.wait(60)
        t = time.time()
        entries = await _zones_unknown(r, 11.5)
        st = await r.st("control_state")
        c = entity_cmds(r, t)
        r.note(f"tick {tick}: {st['state']} {st['attributes'].get('reasons')}, writes {c[-4:]}")
        if tick:
            r.check(
                st["state"] == "handed_back" and ("setpoint", 0.0) in c,
                "with the tick: handed back to the boiler's own controller",
            )
        else:
            r.check(
                st["state"] != "handed_back" and ("setpoint", 0.0) not in c,
                "without it: no hand-back, heating off",
            )
        await _zones_back(r, entries)
        await r.switch(False)
        await r.ha.wait(10)
    await options_walk(r, {"control_entity": {"own_room_controller": False}})


async def N12(r: Run):
    """a curve saved on a held entity still hands back, as before: the value hand-back sent and
    journaled, no save kept (I23.5: only a route that lapses by itself keeps control)"""
    await rooms_call(r, True)
    await r.switch(True)
    await r.ha.wait(60)
    slope = await page_slope(r)
    t = time.time()
    try:
        await options_walk(r, {"control_curve": {"slope": round(slope + 0.02, 2)}})
        await r.ha.wait(30)
        c = entity_cmds(r, t)
        r.check(("setpoint", 0.0) in c, f"the save handed back (setpoint 0 sent): {c[-6:]}")
        kinds = await r.journal(t)
        r.check(
            "handed_back" in kinds and "kept_at_save" not in kinds,
            f"the journal since the save: {kinds}",
        )
    finally:
        await options_walk(r, {"control_curve": {"slope": slope}})


# --- a stand-alone gateway (instance 8, --config standalone) -----------------------------------

STANDALONE_ROLE = "standalone"  # setup_instance.MIXING_ROLES: its floor's circuit
# S4: the floor's drive regulating — its target written, the valve held — awaited this long once
# the boiler heats; the plugin's log line for a save that hands back, and the held valve's reason
# in it (``core/reload_carry.py`` ``Refusal.MIXING_HOLDING``).
FLOOR_HELD_S = 300
SAVE_HANDS_BACK = "The settings save hands the boiler back"
HELD_VALVE = "mixing_holding"


async def S1(r: Run):
    """a stand-alone gateway: the hand-back stops heating, as the control switch says"""
    r.check(
        await r.attr("control", "hand_back_effect") == "heating_stops",
        f"the switch says: {await r.attr('control', 'hand_back_effect')}",
    )
    await rooms_call(r, True)
    await r.switch(True)
    got = await r.ha.until(lambda: _ch_active(r, True), 300, 2)
    r.check(got is not None, f"the boiler heats under control ({got and round(got)} s)")
    await r.switch(False)
    stopped = await r.ha.until(lambda: _ch_active(r, False), 60, 1)
    r.check(
        stopped is not None, f"heating stops after the hand-back ({stopped and round(stopped)} s)"
    )


async def S3(r: Run):
    """a curve saved on a stand-alone gateway keeps control through the reload: the override
    held, no hand-back, the boiler not stopped (I23.5). The floor's circuit behind its mixing
    valve (``setup_instance.MIXING_ROLES``) is taken off for the run and put back after, control
    off first: the valve's drive holds while control holds the boiler, and a held valve refuses
    the carry by design (I23.5, the held valve; S4 shows that refusal; L57, J4 on qas 67dc3dee)"""
    floor = await floor_off(r)
    try:
        await rooms_call(r, True)
        await r.switch(True)
        got = await r.ha.until(lambda: _ch_active(r, True), 300, 2)
        r.check(got is not None, f"the boiler heats under control ({got and round(got)} s)")
        slope = await page_slope(r)
        try:
            await kept_through_save(
                r,
                lambda: options_walk(r, {"control_curve": {"slope": round(slope + 0.02, 2)}}),
            )
        finally:
            await options_walk(r, {"control_curve": {"slope": slope}})
    finally:
        if floor:
            await floor_back(r)


async def S4(r: Run):
    """a curve saved on a stand-alone gateway whose floor valve the plugin holds still hands
    back, as before: a held valve refuses the carry (I23.5, the held valve; L57, J4 on qas
    67dc3dee). The floor's drive regulating first, up to 300 s (failed, and nothing saved, where
    it never does); then setpoint 0 sent within 30 s, the journal's ``handed_back`` and no
    ``kept_at_save``, and the plugin's log naming the held valve (``mixing_holding``) as the
    save's reason"""
    if await floor_shown(r) is None:
        raise NotRun("no floor circuit behind a mixing valve here (setup_instance.MIXING_ROLES)")
    await rooms_call(r, True)
    await r.switch(True)
    got = await r.ha.until(lambda: _ch_active(r, True), 300, 2)
    r.check(got is not None, f"the boiler heats under control ({got and round(got)} s)")
    # The valve's drive holds only once control has written its target (``regulating``): a save
    # before then would show another refusal, or none.
    held = await r.ha.until(lambda: floor_regulating(r), FLOOR_HELD_S, 5)
    if not r.check(held is not None, f"the floor's valve held first: {await floor_drive(r)}"):
        return
    slope = await page_slope(r)
    t = time.time()
    try:
        await options_walk(r, {"control_curve": {"slope": round(slope + 0.02, 2)}})
        await r.ha.wait(30)
        sent = r.cmds(t)
        r.check(("setpoint", 0) in sent, f"the save handed back (setpoint 0 sent): {sent[-6:]}")
        kinds = await r.journal(t)
        r.check(
            "handed_back" in kinds and "kept_at_save" not in kinds,
            f"the journal since the save: {kinds}",
        )
        why = await save_refusals(t)
        r.check(
            any(HELD_VALVE in line for line in why),
            f"the plugin's reason, the floor's valve held ({HELD_VALVE}): {why[-2:]}",
        )
        r.note(f"control {await r.s('control')}, {await r.s('control_state')} after the save")
    finally:
        await options_walk(r, {"control_curve": {"slope": slope}})


async def floor_drive(r: Run) -> dict[str, Any]:
    """The floor's drive as Control state shows it (``mixing_circuits``; the stand-alone instance
    has one mixing circuit); empty without one, or where it is not shown as a mapping."""
    shown = await r.attr("control_state", "mixing_circuits") or []
    first = shown[0] if isinstance(shown, list) and shown else None
    return dict(first) if isinstance(first, dict) else {}


async def floor_state(r: Run) -> object:
    return (await floor_drive(r)).get("state")


async def floor_regulating(r: Run) -> bool:
    """The drive regulating with its last write through: the state is set before the write, and
    the target held only once it succeeds (``mixing_drive.py``; ``drive_failed`` otherwise)."""
    drive = await floor_drive(r)
    return drive.get("state") == "regulating" and not drive.get("drive_failed")


async def save_refusals(since: float) -> list[str]:
    """The plugin's log lines since ``since`` (the runner's clock, a few seconds of slack) that
    say why a settings save handed the boiler back (I23.5; ``__init__.py``, ``control.py``)."""
    when = dt.datetime.fromtimestamp(since - 5, dt.UTC)
    logs = await asyncio.to_thread(ssh, diagnosis_log(when, CONTAINER, SAVE_HANDS_BACK))
    return [line.strip() for line in logs.splitlines() if SAVE_HANDS_BACK in line]


async def floor_shown(r: Run) -> dict[str, Any] | None:
    """The floor's circuit's form (``setup_instance.MIXING_ITEM``) where it is a mixing valve's;
    None where the entry has no such item. Another kind of circuit there raises: S3 and S4 must
    not take it for the floor's."""
    entry_id = (await r.ha.entry("vtherm_smart_boiler"))["entry_id"]
    form = await options_shown(r.ha.rest, entry_id, MIXING_ITEM)
    if form is not None and form.get("control") != "mixing_valve":
        raise RuntimeError(f"{MIXING_ITEM} is no mixing circuit: {form.get('control')}")
    return form


async def floor_off(r: Run) -> bool:
    """The floor's circuit taken off through the options, as a user removes it; True where there
    was one to take off."""
    if await floor_shown(r) is None:
        return False
    await _circuit_options(r, REMOVE_CIRCUIT, MIXING_ITEM)  # raises where it is not saved
    return True


async def floor_back(r: Run) -> None:
    """The floor's circuit put back as the instance's set-up stores it, control switched off
    first and its hand-back let finish (``base.py mixing`` asks the same): added, then its curve
    stored through the Boiler page — the add stores no shift (L61, J4 on qas 46eb16c2: the base
    line held ``mixing.mixing_shift`` 0.0 before S3 and none after). A curve not stored raises."""
    if await r.s("control") == "on":
        await r.switch(False)
        await r.ha.wait(10)
    entry_id = (await r.ha.entry("vtherm_smart_boiler"))["entry_id"]
    await ensure_mixing_circuit(r.ha.rest, entry_id, STANDALONE_ROLE)
    await r.ha.wait(15)  # the entry reloads after the add (as ``_circuit_options`` waits)
    if not await enter_mixing_curve(r.ha.ws_cmd):
        raise RuntimeError("the floor's circuit is back, its curve not stored as the set-up does")


async def _ch_active(r: Run, on: bool) -> bool:
    return await r.s("binary_sensor.boiler_sim_ch_active") == ("on" if on else "off")


async def S2(r: Run):
    """every zone unknown with a stand-alone gateway: held through recognition, then heating off, no hand-back"""
    await rooms_call(r, True)
    await r.switch(True)
    await r.ha.wait(60)
    t = time.time()
    entries = await _zones_unknown(r, 11.5)
    st = await r.st("control_state")
    sp = r.cmds(t, "setpoint")
    ch = r.cmds(t, "ch")
    r.check(
        st["state"] == "idle" and ch and ch[-1][1] is False,
        f"heating off: {st['state']}, CH {ch[-1:]}",
    )
    r.check(0 not in [v for _k, v in sp], f"no hand-back: {sp[-3:]}")
    await _zones_back(r, entries)


# --- another controller that never lets go (a gateway of either kind) --------------------------

HELD = 62.0  # what the other controller holds: above anything the curve asks for in the base
# Three sends of 120 s, each a control step late at most, and the look of 10 s.
ASIDE_AGAIN_S = 480
# A release the read-back does not show yet is sent once more: past it, nothing is written.
RELEASED_S = 120


async def D9(r: Run):
    """another controller that holds its value throughout: control restored — by the repair's
    button, then by off and on — steps aside again: in about 6 minutes where the plugin's value
    never shows, sooner where it shows and is written over; with the repair back and nothing fought; the other gone, it heats again"""
    await forget_control_memory(r)
    try:
        await rooms_call(r, True)
        await r.switch(True)
        await r.ha.wait(TRACE)
        await r.sim("force_setpoint", value=HELD)
        got = await r.ha.until(lambda: _handed_back(r), 300, 10)
        r.check(got is not None, f"stepped aside after {got and round(got)} s")
        spent = await _setpoint_rewrite(r)
        for how in ("the button", "off and on"):
            t = time.time()
            if how == "the button":
                answer = await _restore_control(r, await _latch_issue(r))
                r.check(answer == "create_entry", f"control restored from the repair: {answer}")
            else:
                await r.switch(False)
                await r.switch(True)
            r.check(not await _handed_back(r), f"{how}: a new session")
            got = await r.ha.until(lambda: _handed_back(r), ASIDE_AGAIN_S, 10)
            st = await r.st("control_state")
            r.check(
                got is not None and st["attributes"].get("latched_by") == ["outside_change"],
                f"{how}, the value still held: aside again after {got and round(got)} s: "
                f"{st['state']} {st['attributes'].get('latched_by')}",
            )
            r.check(
                r.cmds(t)[-2:] == [("ch", True), ("setpoint", 0)],
                f"{how}: the whole hand-back last: {r.cmds(t)[-3:]}",
            )
            r.check(await _latch_issue(r) is not None, f"{how}: the repair is back")
            await r.ha.wait(RELEASED_S)
            t = time.time()
            await r.ha.wait(300)
            r.check(r.cmds(t) == [], f"{how}: no fight: {r.cmds(t)}")
        after = await _setpoint_rewrite(r)
        r.check(spent is not None and after == spent, f"one rewrite that day: {spent}, {after}")
        await r.sim("force_setpoint")
        await r.ha.wait(30)
        answer = await _restore_control(r, await _latch_issue(r))
        await r.ha.wait(ASIDE_AGAIN_S)
        st = await r.st("control_state")
        r.check(
            answer == "create_entry"
            and await r.override()
            and st["state"] in ("heating", "idle")
            and st["attributes"].get("latched_by") == [],
            f"the other controller gone: {answer}, {st['state']}, the override held",
        )
        r.check(await _latch_issue(r) is None, "and the repair gone")
    finally:
        await r.sim("force_setpoint")


async def D10(r: Run):
    """a value another controller holds since before control's first start: "the boiler ignores a
    command" and nothing more — no step aside, no latch, the setpoint not sent again (an ordinary
    start; D9 is the start after a step aside)"""
    await forget_control_memory(r)
    try:
        await r.sim("force_setpoint", value=HELD)
        await rooms_call(r, True)
        await r.ha.wait(TRACE)  # the plugin's own start is a trace: no send in it counts
        t = time.time()
        await r.switch(True)
        got = await r.ha.until(lambda: _alarm_on(r, "alarm_write_ignored"), ASIDE_AGAIN_S, 10)
        r.check(got is not None, f"told as ignored after {got and round(got)} s")
        sent = len(r.cmds(t, "setpoint"))
        await r.ha.wait(ASIDE_AGAIN_S)
        st = await r.st("control_state")
        r.check(
            st["state"] != "handed_back" and st["attributes"].get("latched_by") == [],
            f"no step aside: {st['state']} {st['attributes'].get('latched_by')}",
        )
        r.check(await r.s("alarm_outside_change") == "off", "not told as another controller")
        r.check(await _latch_issue(r) is None, "no repair to restore control")
        r.check(
            len(r.cmds(t, "setpoint")) == sent, f"the setpoint not sent again: {r.cmds(t)[-3:]}"
        )
    finally:
        await r.sim("force_setpoint")


async def _alarm_on(r: Run, key: str) -> bool:
    return await r.s(key) == "on"


# Both run on a gateway with a thermostat and on a stand-alone one, whose step aside stops heating.
SCENARIO_ROLES.update({sid: frozenset({"gateway", "standalone"}) for sid in ("D9", "D10")})

# A failed S3 or S4 keeps the plugin's reason for a save that handed back.
DIAGNOSIS_LINES.update({"S3": SAVE_HANDS_BACK, "S4": SAVE_HANDS_BACK})

SCENARIOS.update(
    {
        f.__name__: f
        for f in (
            *(
                R1,
                R2,
                R3,
                R4,
                R5,
                R6,
                R7,
                R8,
                R9,
                R10,
                R11,
                R12,
                R13,
                R14,
                R15,
                R16,
                R17,
                R18,
                R19,
                R20,
            ),
            *(N1, N2, N3, N4, N5, N6, N7, N8, N9, N10, N12, U1, U2),
            *(S1, S2, S3, S4),
            *(D9, D10),
        )
    }
)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
